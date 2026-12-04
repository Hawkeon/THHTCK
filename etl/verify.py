"""Post-load integrity verification. Read-only by contract.

``verify`` inspects the warehouse after a load and answers one question: does
the target still agree with what the batch said it wrote? It only issues
``SELECT`` statements (no INSERT/UPDATE/DELETE/DDL, no temp tables), so it is
safe to run against a live warehouse at any time.

Checks:

1. ``orphan_facts``: no fact row in the whole table points at a missing
   ``dim_sinh_vien.student_sk`` (the real FK relationship).
2. ``fact_count_reconciliation``: the batch's fact rows match the number of
   payments the batch accepted, read from ``counts.json`` in the batch's
   artifact directory.
3. ``duplicate_business_keys``: ``fact_thanh_toan.ma_giao_dich`` is unique
   and ``dim_sinh_vien`` has exactly one open version per ``ma_sv`` (closed
   history rows are expected under SCD2, so only ``is_current = 1`` rows are
   grouped).
4. ``batch_checksum``: a deterministic SHA-256 over the batch's loaded keys
   and amounts matches the baseline recorded at load time, so replaying the
   same batch yields the same value and a tampered amount is detected.
5. ``dim_coverage``: every student referenced by the batch's facts resolves to
   a ``dim_sinh_vien`` row (batch-scoped companion to check 1).

The checksum baseline is written by the pipeline (``write_checksum_baseline``)
into ``artifacts/run_<batch_id>/verify_baseline.json``. ``verify`` never writes
it; a missing baseline makes check 4 fail rather than silently pass.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymysql

from .config import Settings, get_settings
from .db import target_connection
from .errors import LoadError
from .logging import get_logger

logger = get_logger(__name__)

BASELINE_FILENAME = "verify_baseline.json"
CHECKSUM_ALGORITHM = "sha256"

CHECK_ORPHAN_FACTS = "orphan_facts"
CHECK_FACT_COUNT = "fact_count_reconciliation"
CHECK_DUPLICATE_KEYS = "duplicate_business_keys"
CHECK_CHECKSUM = "batch_checksum"
CHECK_DIM_COVERAGE = "dim_coverage"
CHECK_BATCH_EXISTS = "batch_exists"

_ORPHAN_FACTS_SQL = """
    SELECT COUNT(*) AS n
    FROM fact_thanh_toan f
    LEFT JOIN dim_sinh_vien d ON d.student_sk = f.student_sk
    WHERE d.student_sk IS NULL
"""

_BATCH_FACT_COUNT_SQL = """
    SELECT COUNT(*) AS n
    FROM fact_thanh_toan
    WHERE etl_batch_id = %s
"""

_BATCH_ORPHAN_FACTS_SQL = """
    SELECT COUNT(*) AS n
    FROM fact_thanh_toan f
    LEFT JOIN dim_sinh_vien d ON d.student_sk = f.student_sk
    WHERE f.etl_batch_id = %s AND d.student_sk IS NULL
"""

_DUPLICATE_STUDENT_KEYS_SQL = """
    SELECT ma_sv AS business_key, COUNT(*) AS n
    FROM dim_sinh_vien
    WHERE is_current = 1
    GROUP BY ma_sv
    HAVING COUNT(*) > 1
    ORDER BY ma_sv
    LIMIT 5
"""

_DUPLICATE_PAYMENT_KEYS_SQL = """
    SELECT ma_giao_dich AS business_key, COUNT(*) AS n
    FROM fact_thanh_toan
    GROUP BY ma_giao_dich
    HAVING COUNT(*) > 1
    ORDER BY ma_giao_dich
    LIMIT 5
"""

_BATCH_CHECKSUM_ROWS_SQL = """
    SELECT f.ma_giao_dich AS ma_giao_dich,
           d.ma_sv AS ma_sv,
           f.so_tien AS so_tien
    FROM fact_thanh_toan f
    LEFT JOIN dim_sinh_vien d ON d.student_sk = f.student_sk
    WHERE f.etl_batch_id = %s
    ORDER BY f.ma_giao_dich, f.payment_sk
"""

_BATCH_EXISTS_SQL = "SELECT batch_id FROM etl_batch WHERE batch_id = %s"

_LATEST_BATCH_SQL = """
    SELECT batch_id
    FROM etl_batch
    ORDER BY started_at DESC, batch_id DESC
    LIMIT 1
"""


@dataclass(frozen=True)
class CheckResult:
    """One named assertion and its outcome."""

    name: str
    passed: bool
    expected: Any
    actual: Any
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "expected": self.expected,
            "actual": self.actual,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class VerificationReport:
    """Result of every check for one batch."""

    batch_id: str | None
    checks: tuple[CheckResult, ...]
    checksum: str | None = None

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(check.passed for check in self.checks)

    @property
    def failures(self) -> tuple[CheckResult, ...]:
        return tuple(check for check in self.checks if not check.passed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "passed": self.passed,
            "checksum": self.checksum,
            "checksum_algorithm": CHECKSUM_ALGORITHM,
            "checks": [check.to_dict() for check in self.checks],
        }


@dataclass(frozen=True)
class BatchChecksum:
    """Deterministic digest over a batch's loaded keys and amounts."""

    checksum: str
    row_count: int
    algorithm: str = CHECKSUM_ALGORITHM

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "row_count": self.row_count,
            "checksum": self.checksum,
        }


def _scalar(connection: Any, sql: str, params: tuple[Any, ...] = ()) -> int:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        row = cursor.fetchone()
    return int(row["n"]) if row is not None else 0


def _fetch_all(
    connection: Any, sql: str, params: tuple[Any, ...] = ()
) -> list[dict[str, Any]]:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return list(cursor.fetchall())


def _checksum_rows(rows: list[dict[str, Any]]) -> str:
    """Hash canonical ``key|student|amount`` lines in a stable order.

    The batch id and surrogate ``student_sk`` are deliberately excluded: a
    replay into a clean target gets fresh surrogate keys but must produce the
    same digest for the same business data.
    """
    digest = hashlib.sha256()
    digest.update(f"{len(rows)}\n".encode("utf-8"))
    for row in rows:
        ma_giao_dich = str(row.get("ma_giao_dich") or "")
        ma_sv = str(row.get("ma_sv") or "")
        so_tien = str(row.get("so_tien") or "")
        digest.update(f"{ma_giao_dich}\t{ma_sv}\t{so_tien}\n".encode("utf-8"))
    return digest.hexdigest()


def compute_batch_checksum(
    batch_id: str, settings: Settings | None = None
) -> BatchChecksum:
    """Compute the deterministic checksum for one batch (read-only)."""
    resolved = settings or get_settings()
    try:
        with target_connection(resolved) as connection:
            rows = _fetch_all(connection, _BATCH_CHECKSUM_ROWS_SQL, (batch_id,))
    except pymysql.MySQLError as exc:
        raise LoadError(
            f"Failed to read checksum rows for batch {batch_id}: {exc}"
        ) from exc
    return BatchChecksum(checksum=_checksum_rows(rows), row_count=len(rows))


def baseline_path(batch_id: str, artifacts_dir: Path) -> Path:
    """Location of the checksum baseline written at load time."""
    return artifacts_dir / f"run_{batch_id}" / BASELINE_FILENAME


def write_checksum_baseline(
    batch_id: str,
    artifacts_dir: Path,
    settings: Settings | None = None,
) -> Path:
    """Record the checksum a later ``verify`` run must reproduce.

    Called by the pipeline after the load commits. This is the only writer of
    the baseline; ``verify`` itself never writes.
    """
    result = compute_batch_checksum(batch_id, settings)
    path = baseline_path(batch_id, artifacts_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"batch_id": batch_id, **result.to_dict()}
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def _read_baseline(batch_id: str, artifacts_dir: Path) -> dict[str, Any] | None:
    path = baseline_path(batch_id, artifacts_dir)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def _read_counts(batch_id: str, artifacts_dir: Path) -> dict[str, Any] | None:
    path = artifacts_dir / f"run_{batch_id}" / "counts.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _check_orphan_facts(connection: Any) -> CheckResult:
    orphans = _scalar(connection, _ORPHAN_FACTS_SQL)
    return CheckResult(
        name=CHECK_ORPHAN_FACTS,
        passed=orphans == 0,
        expected=0,
        actual=orphans,
        detail="fact rows whose student_sk has no dim_sinh_vien row",
    )


def _check_fact_count(
    connection: Any,
    batch_id: str,
    artifacts_dir: Path,
) -> CheckResult:
    actual = _scalar(connection, _BATCH_FACT_COUNT_SQL, (batch_id,))
    counts = _read_counts(batch_id, artifacts_dir)
    if counts is None:
        return CheckResult(
            name=CHECK_FACT_COUNT,
            passed=False,
            expected=None,
            actual=actual,
            detail=f"counts.json not found for batch {batch_id}",
        )

    payments = counts.get("payments") or {}
    load_payments = (counts.get("load") or {}).get("payments") or {}
    valid = _as_int(payments.get("valid"))
    rejected = _as_int(payments.get("rejected"))
    skipped = _as_int(load_payments.get("skipped"))

    if load_payments:
        expected = _as_int(load_payments.get("inserted")) + _as_int(
            load_payments.get("updated")
        )
        detail = (
            "loaded fact rows (inserted+updated) must equal payments accepted "
            f"by the batch (valid={valid} - rejects={rejected} - "
            f"stale skipped={skipped})"
        )
    else:
        expected = valid - rejected
        detail = (
            "loaded fact rows must equal transform-valid minus rejects "
            f"(valid={valid}, rejected={rejected}); counts.json has no load "
            "section"
        )

    passed = actual == expected and expected >= 0
    return CheckResult(
        name=CHECK_FACT_COUNT,
        passed=passed,
        expected=expected,
        actual=actual,
        detail=detail,
    )


def _check_duplicates(connection: Any) -> CheckResult:
    student_dupes = _fetch_all(connection, _DUPLICATE_STUDENT_KEYS_SQL)
    payment_dupes = _fetch_all(connection, _DUPLICATE_PAYMENT_KEYS_SQL)
    examples = [
        f"dim_sinh_vien.ma_sv={row['business_key']} x{row['n']}"
        for row in student_dupes
    ] + [
        f"fact_thanh_toan.ma_giao_dich={row['business_key']} x{row['n']}"
        for row in payment_dupes
    ]
    duplicate_groups = len(student_dupes) + len(payment_dupes)
    return CheckResult(
        name=CHECK_DUPLICATE_KEYS,
        passed=duplicate_groups == 0,
        expected=0,
        actual=duplicate_groups,
        detail="; ".join(examples) if examples else "no duplicate business keys",
    )


def _check_checksum(
    connection: Any,
    batch_id: str,
    artifacts_dir: Path,
) -> tuple[CheckResult, str | None]:
    rows = _fetch_all(connection, _BATCH_CHECKSUM_ROWS_SQL, (batch_id,))
    actual = _checksum_rows(rows)
    baseline = _read_baseline(batch_id, artifacts_dir)
    if baseline is None:
        return (
            CheckResult(
                name=CHECK_CHECKSUM,
                passed=False,
                expected=None,
                actual=actual,
                detail=(
                    f"missing {BASELINE_FILENAME} for batch {batch_id}; "
                    "cannot prove the loaded amounts are unchanged"
                ),
            ),
            actual,
        )

    expected = str(baseline.get("checksum") or "")
    baseline_rows = _as_int(baseline.get("row_count"), default=-1)
    passed = actual == expected and baseline_rows == len(rows)
    detail = (
        f"{CHECKSUM_ALGORITHM} over {len(rows)} loaded fact row(s), ordered by "
        "ma_giao_dich; baseline row_count="
        f"{baseline_rows}"
    )
    return (
        CheckResult(
            name=CHECK_CHECKSUM,
            passed=passed,
            expected=expected,
            actual=actual,
            detail=detail,
        ),
        actual,
    )


def _check_dim_coverage(connection: Any, batch_id: str) -> CheckResult:
    missing = _scalar(connection, _BATCH_ORPHAN_FACTS_SQL, (batch_id,))
    return CheckResult(
        name=CHECK_DIM_COVERAGE,
        passed=missing == 0,
        expected=0,
        actual=missing,
        detail="students referenced by this batch's facts without a dim row",
    )


def _missing_batch_report(batch_id: str | None) -> VerificationReport:
    return VerificationReport(
        batch_id=batch_id,
        checks=(
            CheckResult(
                name=CHECK_BATCH_EXISTS,
                passed=False,
                expected=True,
                actual=False,
                detail=(
                    f"batch {batch_id!r} was not found in etl_batch"
                    if batch_id
                    else "no batch found in etl_batch"
                ),
            ),
        ),
    )


def _resolve_batch_id(connection: Any, batch_id: str | None) -> str | None:
    if batch_id is not None:
        rows = _fetch_all(connection, _BATCH_EXISTS_SQL, (batch_id,))
        return batch_id if rows else None

    rows = _fetch_all(connection, _LATEST_BATCH_SQL)
    return str(rows[0]["batch_id"]) if rows else None


def verify_batch(
    batch_id: str | None = None,
    settings: Settings | None = None,
) -> VerificationReport:
    """Run every read-only integrity check for one batch.

    ``batch_id=None`` verifies the most recent batch in ``etl_batch``.
    """
    resolved = settings or get_settings()
    artifacts_dir = resolved.paths.artifacts_dir

    try:
        with target_connection(resolved) as connection:
            resolved_batch_id = _resolve_batch_id(connection, batch_id)
            if resolved_batch_id is None:
                return _missing_batch_report(batch_id)

            checks = [
                _check_orphan_facts(connection),
                _check_fact_count(connection, resolved_batch_id, artifacts_dir),
                _check_duplicates(connection),
            ]
            checksum_check, checksum = _check_checksum(
                connection, resolved_batch_id, artifacts_dir
            )
            checks.append(checksum_check)
            checks.append(_check_dim_coverage(connection, resolved_batch_id))
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to verify batch {batch_id}: {exc}") from exc

    report = VerificationReport(
        batch_id=resolved_batch_id,
        checks=tuple(checks),
        checksum=checksum,
    )
    logger.info(
        "Verification batch=%s result=%s checks=%s",
        resolved_batch_id,
        "PASS" if report.passed else "FAIL",
        ",".join(
            f"{check.name}={'PASS' if check.passed else 'FAIL'}"
            for check in report.checks
        ),
    )
    return report


def render_verify_text(report: VerificationReport) -> str:
    """Human-readable PASS/FAIL block, one line per check."""
    lines = [f"Verification for batch {report.batch_id or '<none>'}"]
    for check in report.checks:
        status = "PASS" if check.passed else "FAIL"
        line = f"{status} {check.name}: expected={check.expected} actual={check.actual}"
        if check.detail:
            line += f" ({check.detail})"
        lines.append(line)
    if report.checksum is not None:
        lines.append(f"checksum({CHECKSUM_ALGORITHM})={report.checksum}")
    lines.append("RESULT: PASS" if report.passed else "RESULT: FAIL")
    return "\n".join(lines)


def render_verify_json(report: VerificationReport) -> str:
    """Machine-readable report (``--json``)."""
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
