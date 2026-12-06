"""Post-load integrity verification. Read-only by contract.

``verify`` inspects the warehouse after a load and answers one question: does
the target still agree with what the batch said it wrote? It only issues
``SELECT`` statements (no INSERT/UPDATE/DELETE/DDL, no temp tables), so it is
safe to run against a live warehouse at any time.

Checks:

1. ``orphan_facts``: no fact row in the whole table points at a missing
   ``dim_sinh_vien.student_sk`` (the real FK relationship).
2. ``fact_count_reconciliation``: every payment the batch accepted still
   resolves to a fact row. A row re-owned by a newer batch (its
   ``etl_batch_id`` moved) is attributable but outside this batch's writable
   scope; a key with no fact row at all is a deletion and fails.
3. ``duplicate_business_keys``: ``fact_thanh_toan.ma_giao_dich`` is unique
   and ``dim_sinh_vien`` has exactly one open version per ``ma_sv`` (closed
   history rows are expected under SCD2, so only ``is_current = 1`` rows are
   grouped).
4. ``batch_checksum``: a deterministic SHA-256 over the canonical payments
   the batch accepted matches the still-owned fact rows. The baseline is the
   pre-load canonical payment list, never a re-read of ``fact_thanh_toan``,
   so a tampered amount is detected and replaying the same input yields the
   same digest. Rows re-owned by a newer batch are excluded from both sides.
5. ``dim_coverage``: every student referenced by the batch's facts resolves to
   a ``dim_sinh_vien`` row (batch-scoped companion to check 1).

The checksum baseline is written by the pipeline (``write_checksum_baseline``)
into ``artifacts/run_<batch_id>/verify_baseline.json`` before the load, from
the pre-load canonical valid payments. ``verify`` never writes it; a missing
baseline makes check 4 fail rather than silently pass.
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

_CURRENT_CHECKSUM_ROWS_SQL = """
    SELECT f.ma_giao_dich AS ma_giao_dich,
           d.ma_sv AS ma_sv,
           f.so_tien AS so_tien,
           f.etl_batch_id AS etl_batch_id
    FROM fact_thanh_toan f
    LEFT JOIN dim_sinh_vien d ON d.student_sk = f.student_sk
    WHERE f.ma_giao_dich IN ({placeholders})
    ORDER BY f.ma_giao_dich, f.payment_sk
"""

_BATCH_EXISTS_SQL = "SELECT batch_id FROM etl_batch WHERE batch_id = %s"

# A failed chaos run must never be picked as "the latest batch"; only a
# completed SUCCESS batch is a valid verification target.
_LATEST_BATCH_SQL = """
    SELECT batch_id
    FROM etl_batch
    WHERE status = 'SUCCESS'
    ORDER BY started_at DESC, batch_id DESC
    LIMIT 1
"""

_KEY_CHUNK = 1000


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


def _canonical_baseline_rows(payments: list[Any]) -> list[dict[str, Any]]:
    """Canonical key/student/amount rows from the pre-load valid payments.

    Later duplicates of a business key are collapsed the same way the load
    applies them (the last occurrence wins).
    """
    by_key: dict[str, dict[str, Any]] = {}
    for payment in payments:
        by_key[str(payment.ma_giao_dich)] = {
            "ma_giao_dich": str(payment.ma_giao_dich),
            "ma_sv": str(payment.ma_sv),
            "so_tien": int(payment.so_tien),
        }
    return [by_key[key] for key in sorted(by_key)]


def _write_baseline(
    path: Path,
    batch_id: str,
    rows: list[dict[str, Any]],
    row_count: int,
    checksum: str,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "batch_id": batch_id,
        "algorithm": CHECKSUM_ALGORITHM,
        "row_count": row_count,
        "checksum": checksum,
        "rows": rows,
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def write_checksum_baseline(
    batch_id: str,
    artifacts_dir: Path,
    settings: Settings | None = None,
    payments: list[Any] | None = None,
) -> Path:
    """Record the canonical payment set a later ``verify`` run must reproduce.

    The pipeline passes the pre-load canonical ``valid_payments`` so the
    baseline describes the batch's accepted input, not a second read of
    ``fact_thanh_toan`` (which would compare the loaded table with itself).
    Without ``payments`` the historical behaviour is kept: derive the rows
    from the batch's currently owned fact rows. This remains the only writer
    of the baseline; ``verify`` itself never writes.
    """
    path = baseline_path(batch_id, artifacts_dir)
    if payments is not None:
        rows = _canonical_baseline_rows(payments)
        return _write_baseline(
            path, batch_id, rows, len(rows), _checksum_rows(rows)
        )

    result = compute_batch_checksum(batch_id, settings)
    resolved = settings or get_settings()
    with target_connection(resolved) as connection:
        rows = _fetch_all(connection, _BATCH_CHECKSUM_ROWS_SQL, (batch_id,))
    return _write_baseline(
        path,
        batch_id,
        [
            {
                "ma_giao_dich": str(row.get("ma_giao_dich") or ""),
                "ma_sv": str(row.get("ma_sv") or ""),
                "so_tien": row.get("so_tien"),
            }
            for row in rows
        ],
        result.row_count,
        result.checksum,
    )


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


def _baseline_rows(baseline: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Return the baseline's canonical rows, or None for a legacy baseline."""
    rows = baseline.get("rows")
    if not isinstance(rows, list):
        return None
    normalized: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict) or "ma_giao_dich" not in row:
            return None
        normalized.append(
            {
                "ma_giao_dich": str(row.get("ma_giao_dich") or ""),
                "ma_sv": str(row.get("ma_sv") or ""),
                "so_tien": row.get("so_tien"),
            }
        )
    return sorted(normalized, key=lambda row: row["ma_giao_dich"])


def _fetch_current_rows(
    connection: Any, keys: list[str]
) -> list[dict[str, Any]]:
    """Read current fact rows for the baseline keys, in bounded chunks."""
    rows: list[dict[str, Any]] = []
    for start in range(0, len(keys), _KEY_CHUNK):
        chunk = keys[start : start + _KEY_CHUNK]
        placeholders = ", ".join(["%s"] * len(chunk))
        rows.extend(
            _fetch_all(
                connection,
                _CURRENT_CHECKSUM_ROWS_SQL.format(placeholders=placeholders),
                tuple(chunk),
            )
        )
    return rows


def _baseline_scope(
    connection: Any,
    batch_id: str,
    baseline_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """Split baseline keys into still-owned, re-owned and deleted.

    A fact row whose ``etl_batch_id`` moved to a newer batch is outside what
    this batch can still prove: that newer batch owns the current values. The
    older batch's verifiable scope is therefore its still-owned rows. A
    baseline key with no fact row at all is a deletion and stays a failure.
    """
    keys = [row["ma_giao_dich"] for row in baseline_rows]
    current = _fetch_current_rows(connection, keys)
    by_key: dict[str, list[dict[str, Any]]] = {}
    for row in current:
        by_key.setdefault(str(row.get("ma_giao_dich") or ""), []).append(row)

    owned: list[dict[str, Any]] = []
    reowned: list[str] = []
    missing: list[str] = []
    for key in keys:
        matches = by_key.get(key, [])
        batch_rows = [
            row
            for row in matches
            if str(row.get("etl_batch_id") or "") == batch_id
        ]
        if batch_rows:
            owned.extend(batch_rows)
        elif matches:
            reowned.append(key)
        else:
            missing.append(key)
    return owned, reowned, missing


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

    baseline = _read_baseline(batch_id, artifacts_dir)
    baseline_rows = _baseline_rows(baseline) if baseline is not None else None
    if baseline_rows is not None:
        owned, reowned, missing = _baseline_scope(
            connection, batch_id, baseline_rows
        )
        attributable = len(owned) + len(reowned)
        passed = (
            not missing
            and attributable == len(baseline_rows)
            and actual == len(owned)
            and len(baseline_rows) >= expected
        )
        return CheckResult(
            name=CHECK_FACT_COUNT,
            passed=passed,
            expected=len(baseline_rows),
            actual=attributable,
            detail=(
                "every accepted canonical payment must resolve to a fact row; "
                f"owned={len(owned)}, re-owned by another batch={len(reowned)}, "
                f"missing={len(missing)}, load wrote={expected}"
            ),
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
    baseline = _read_baseline(batch_id, artifacts_dir)
    if baseline is None:
        rows = _fetch_all(connection, _BATCH_CHECKSUM_ROWS_SQL, (batch_id,))
        actual = _checksum_rows(rows)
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

    canonical_rows = _baseline_rows(baseline)
    if canonical_rows is not None:
        # Compare the batch's still-owned rows against the exact same keys in
        # the pre-load baseline. Keys re-owned by a newer batch are outside
        # this batch's verifiable scope; keys with no fact row at all are
        # deletions and fail. A tampered amount on a still-owned row changes
        # the digest.
        owned, reowned, missing = _baseline_scope(
            connection, batch_id, canonical_rows
        )
        owned_keys = {str(row.get("ma_giao_dich") or "") for row in owned}
        expected_rows = [
            row
            for row in canonical_rows
            if row["ma_giao_dich"] in owned_keys
        ]
        expected = _checksum_rows(expected_rows)
        actual = _checksum_rows(owned)
        baseline_count = _as_int(baseline.get("row_count"), default=-1)
        passed = (
            not missing
            and len(owned) == len(expected_rows)
            and actual == expected
            and baseline_count == len(canonical_rows)
        )
        detail = (
            f"{CHECKSUM_ALGORITHM} over {len(owned)} still-owned fact row(s), "
            f"ordered by ma_giao_dich; baseline keys={len(canonical_rows)}, "
            f"re-owned={len(reowned)}, missing={len(missing)}"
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

    # Legacy baseline without canonical rows: reproduce the historical
    # table-against-itself comparison for batches written before this format.
    rows = _fetch_all(connection, _BATCH_CHECKSUM_ROWS_SQL, (batch_id,))
    actual = _checksum_rows(rows)
    expected = str(baseline.get("checksum") or "")
    baseline_count = _as_int(baseline.get("row_count"), default=-1)
    passed = actual == expected and baseline_count == len(rows)
    detail = (
        f"{CHECKSUM_ALGORITHM} over {len(rows)} loaded fact row(s), ordered by "
        f"ma_giao_dich; baseline row_count={baseline_count}"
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

    ``batch_id=None`` verifies the most recent SUCCESS batch in ``etl_batch``
    (FAILED/RUNNING rows are never selected).

    Batch-scoped checks use "what this batch can still prove": a fact row whose
    ``etl_batch_id`` was taken over by a newer batch is excluded from both the
    checksum and the count of rows this batch still owns, but the baseline key
    must still exist in the table. Deleted keys and tampered amounts in
    still-owned rows fail.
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
