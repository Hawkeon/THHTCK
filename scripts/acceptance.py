"""One-command acceptance harness (spec 5.5).

Usage::

    python scripts/acceptance.py --dry-run
    python scripts/acceptance.py
    python scripts/acceptance.py --reset      # owner's clean demo only

The harness runs the real pipeline as subprocesses against the configured
MySQL instance, parses exit codes / DB state / artifact JSON (never log text)
and writes ``docs/evidence/acceptance-report.md`` and
``docs/evidence/report-tables.md``.

Exit code is 0 only when every mandatory row (T01-T09, plus T10-T12 when the
corresponding stream A/B feature is present in the checkout) is PASS. SKIP
rows are listed separately and do not count as PASS. T13-T16 are mandatory:
counts, stale audit, FULL artifact integrity, and verified runtime configuration.

T03-T07 use per-run artifacts under ``docs/evidence/runs/`` so every batch id
cited by the report keeps files behind it after the harness exits. The batch
id is the ``run_<uuid>`` directory name created by that subprocess. T11 uses
the same directory and must see the current run 1 and run 2 batch ids.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.config import load_settings  # noqa: E402  (path setup above)
from etl.db import target_connection  # noqa: E402
from etl.errors import ConfigError  # noqa: E402
from scripts.acceptance_reset import reset_and_verify  # noqa: E402
from scripts.acceptance_evidence import inspect_run, reconciliation_results  # noqa: E402
from scripts.acceptance_runtime import SUBPROCESS_ENV, runtime_environment, safe_message, validate_config, verify_runtime  # noqa: E402

EVIDENCE_DIR = PROJECT_ROOT / "docs" / "evidence"
RUNS_DIR = EVIDENCE_DIR / "runs"
REPORT_PATH = EVIDENCE_DIR / "acceptance-report.md"
TABLES_PATH = EVIDENCE_DIR / "report-tables.md"
DRIFT_TEST = PROJECT_ROOT / "tests" / "test_schema_drift.py"
SCORECARD_TEST = PROJECT_ROOT / "tests" / "test_dq_scorecard.py"

DIMENSION_KEYS = (
    "completeness",
    "validity",
    "uniqueness",
    "consistency",
    "timeliness",
)

PLAN: tuple[tuple[str, str, str], ...] = (
    ("T01", "Full pytest suite green", "python -m pytest tests -q"),
    ("T02", "DB pre-state recorded (dim/fact counts)", "SELECT COUNT(*)"),
    ("T03", "Clean run 1 loads rows", "python -m etl run"),
    ("T04", "Run 2 idempotent (inserted=0, totals unchanged)", "python -m etl run"),
    ("T05", "Chaos target_down fails cleanly", "python -m etl run --chaos target_down"),
    ("T06", "Chaos bad_header -> INVALID_HEADER", "python -m etl run --chaos bad_header"),
    ("T07", "Chaos mid_load rolls back", "python -m etl run --chaos mid_load"),
    ("T08", "trace --ma-sv SV005", "python -m etl trace --ma-sv SV005"),
    ("T09", "trace --ma-giao-dich GD000005", "python -m etl trace --ma-giao-dich GD000005"),
    ("T10", "Run 1 dq_report has 5 dimensions + details", "read artifacts dq_report.json"),
    (
        "T11",
        "dq-trend --last 5 lists current run 1 + run 2 batch ids",
        "python -m etl dq-trend --last 5",
    ),
    ("T12", "Schema drift tests pass", "python -m pytest tests/test_schema_drift.py"),
    ("T13", "Both FULL runs reconcile counts and reject contents", "compare artifacts with audit rows"),
    ("T14", "Both FULL runs reconcile load-time stale audit", "compare DQ stale with etl_reject"),
    ("T15", "Both FULL runs have valid artifacts bound to their audit batch", "validate FULL-run evidence"),
    ("T16", "Runtime configuration reaches the specified test instance", "verify actual MySQL sockets and schemas"),
)

RESET_WARNING = "WARNING: --reset requires an explicit --reset-manifest for an exclusively owned disposable Compose QA; verified resources are destroyed."


@dataclass
class Result:
    code: str
    description: str
    status: str = "SKIP"
    evidence: str = ""
    command: str = ""
    mandatory: bool = True


def _run(
    cmd: list[str], timeout: int = 1800
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=SUBPROCESS_ENV.get(),
    )


def _tail(text: str, limit: int = 800) -> str:
    stripped = (text or "").strip()
    return stripped[-limit:] if len(stripped) > limit else stripped


def _one_line(text: str, limit: int = 300) -> str:
    return " ".join(safe_message(text or "").split())[:limit]


def _load_json(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


def _counts(settings: Any) -> dict[str, int]:
    tables = (
        "dim_sinh_vien",
        "fact_thanh_toan",
        "stg_sinh_vien",
        "stg_thanh_toan",
        "etl_reject",
    )
    counts: dict[str, int] = {}
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for table in tables:  # constant whitelist, never user input
                cursor.execute(f"SELECT COUNT(*) AS n FROM {table}")
                counts[table] = int(cursor.fetchone()["n"])
    return counts


def _batch(settings: Any, batch_id: str) -> dict[str, Any] | None:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM etl_batch WHERE batch_id = %s", (batch_id,)
            )
            return cursor.fetchone()


def _run_dirs(artifacts_dir: Path) -> set[Path]:
    if not artifacts_dir.exists():
        return set()
    return set(artifacts_dir.glob("run_*"))


def _newest_new_dir(artifacts_dir: Path, before: set[Path]) -> Path | None:
    new = list(_run_dirs(artifacts_dir) - before)
    if not new:
        return None
    return max(new, key=lambda path: path.stat().st_mtime_ns)


def _write_temp_config(
    source: Path, artifacts_dir: Path, tmp_dir: Path
) -> Path:
    raw = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    paths = dict(raw.get("paths") or {})
    paths["artifacts_dir"] = str(artifacts_dir)
    paths["student_csv"] = str(load_settings(source).paths.student_csv)
    raw["paths"] = paths
    target = tmp_dir / "etl.yaml"
    target.write_text(
        yaml.safe_dump(raw, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return target


def _pipeline(
    args: list[str],
    artifacts_dir: Path,
    temp_config: Path,
    settings: Any,
) -> tuple[subprocess.CompletedProcess[str], Path | None, dict[str, Any] | None, dict[str, Any] | None]:
    before = _run_dirs(artifacts_dir)
    result = _run(
        [sys.executable, "-m", "etl", "run", "--config", str(temp_config), *args]
    )
    run_dir = _newest_new_dir(artifacts_dir, before)
    counts = _load_json(run_dir / "counts.json") if run_dir else None
    batch = None
    if run_dir is not None:
        batch = _batch(settings, run_dir.name[len("run_"):])
    return result, run_dir, counts, batch


def _inserted(counts: dict[str, Any] | None) -> int | None:
    if not counts or "load" not in counts:
        return None
    try:
        load = counts["load"]
        return int(load["students"]["inserted"]) + int(
            load["payments"]["inserted"]
        )
    except (KeyError, TypeError, ValueError):
        return None


def _batch_evidence(
    exit_code: int, run_dir: Path | None, batch: dict[str, Any] | None
) -> str:
    batch_id = run_dir.name[len("run_"):] if run_dir else "none"
    status = batch["status"] if batch else "missing"
    return (
        f"exit={exit_code} batch={batch_id} status={status} "
        f"inserted={batch['inserted'] if batch else 'n/a'} "
        f"updated={batch['updated'] if batch else 'n/a'} "
        f"skipped={batch['skipped'] if batch else 'n/a'}"
    )


def _fmt(value: Any) -> str:
    return "n/a" if value is None else str(value)


def _reject_counts(settings: Any, batch_id: str) -> tuple[int, int]:
    """Return (etl_reject rows, STALE_RECORD rows) for one batch."""
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_reject WHERE batch_id = %s",
                (batch_id,),
            )
            total = int(cursor.fetchone()["n"])
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_reject "
                "WHERE batch_id = %s AND rule_code = 'STALE_RECORD'",
                (batch_id,),
            )
            stale = int(cursor.fetchone()["n"])
    return total, stale


def _csv_data_rows(path: Path | None) -> int | None:
    """Count data rows in rejects.csv (header excluded)."""
    if path is None or not path.exists():
        return None
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            rows = sum(1 for _ in csv.reader(handle))
    except (OSError, csv.Error):
        return None
    return max(rows - 1, 0)


def _transform_rejects(counts: dict[str, Any] | None) -> int | None:
    if not counts:
        return None
    try:
        return int(counts["students"]["rejected"]) + int(
            counts["payments"]["rejected"]
        )
    except (KeyError, TypeError, ValueError):
        return None


def _reconciliation(
    settings: Any,
    run_dir: Path | None,
    batch: dict[str, Any] | None,
    counts: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Re-read files and compare their content with the actual audit batch."""
    rows = []
    if run_dir is not None and batch is not None:
        with target_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT source,row_no,raw_record,rule_code,reason,disposition "
                    "FROM etl_reject WHERE batch_id=%s ORDER BY reject_id",
                    (batch["batch_id"],),
                )
                rows = list(cursor.fetchall())
    return inspect_run(run_dir, batch, counts, rows)


def _run_link(batch_id: str) -> str:
    """Relative markdown link from the evidence report to one run directory."""
    return f"runs/run_{batch_id}/"


def _trend_covers_batches(
    text: str, batch_ids: tuple[str | None, ...]
) -> bool:
    """True when the trend table mentions every current batch id we expect."""
    expected = [batch_id for batch_id in batch_ids if batch_id]
    return bool(expected) and all(batch_id in text for batch_id in expected)


def _reconciliation_lines(
    rec: dict[str, Any] | None, *, label: str
) -> list[str]:
    if rec is None:
        return [
            f"{label}: no artifact reconciliation (run batch or artifacts missing).",
            "",
        ]
    link = _run_link(rec["batch_id"])
    return [
        f"{label} batch `{rec['batch_id']}` ([artifact files]({link})):",
        "",
        "| Check | Value |",
        "|---|---|",
        f"| Artifact directory | [`{link}`]({link}) |",
        f"| `etl_batch.rejected` (transform + load-time stale) | {rec['batch_rejected']} |",
        f"| transform rejects (`counts.json`, stage-scoped) | {_fmt(rec['transform_rejects'])} |",
        f"| `etl_reject` rows for the batch | {rec['reject_total']} "
        f"(including {rec['stale_total']} `STALE_RECORD`) |",
        f"| `rejects.csv` data rows (header excluded) | {_fmt(rec['csv_data_rows'])} |",
        f"| `dq_report.reject_by_code[\"STALE_RECORD\"]` | {_fmt(rec['dq_stale'])} |",
        f"| consistency / flag | {_fmt(rec['consistency'])} / "
        f"{rec['consistency_flag'] or 'none'} |",
        f"| batch = etl_reject = rejects.csv data rows | "
        f"{'yes' if rec['counts_ok'] else 'no'} |",
        f"| etl_reject STALE = dq STALE | "
        f"{'yes' if rec['stale_ok'] else 'no'} |",
        "",
    ]


RECONCILIATION_NOTE = (
    "Load-time `STALE_RECORD` rows are written on their own autocommit "
    "connection and re-read after the load transaction commits, so "
    "`etl_batch.rejected`, `etl_reject` and `rejects.csv` include them; "
    "`counts.json` keeps stage-scoped transform counts (contracts §11)."
)


def _chaos_case(
    code: str,
    mode: str,
    artifacts_dir: Path,
    temp_config: Path,
    settings: Any,
) -> Result:
    before = _counts(settings)
    result, run_dir, counts, batch = _pipeline(
        ["--chaos", mode], artifacts_dir, temp_config, settings
    )
    after = _counts(settings)

    unchanged = (
        before["dim_sinh_vien"] == after["dim_sinh_vien"]
        and before["fact_thanh_toan"] == after["fact_thanh_toan"]
    )
    failed = batch is not None and batch["status"] == "FAILED"
    chaos_artifact = bool(counts and counts.get("chaos") == mode)
    extra_ok = True
    if mode == "bad_header":
        extra_ok = (
            "INVALID_HEADER" in (batch or {}).get("error_message", "")
            and before["stg_sinh_vien"] == after["stg_sinh_vien"]
        )

    ok = result.returncode == 1 and failed and unchanged and chaos_artifact and extra_ok
    evidence = (
        f"{_batch_evidence(result.returncode, run_dir, batch)}; "
        f"dim {before['dim_sinh_vien']}->{after['dim_sinh_vien']}, "
        f"fact {before['fact_thanh_toan']}->{after['fact_thanh_toan']}, "
        f"counts.json chaos={counts.get('chaos') if counts else None}"
    )
    if mode == "bad_header":
        evidence += (
            f"; error={_one_line((batch or {}).get('error_message') or '')}; "
            f"stg_sinh_vien {before['stg_sinh_vien']}->{after['stg_sinh_vien']}"
        )
    return Result(
        code,
        f"Chaos {mode} fails cleanly",
        "PASS" if ok else "FAIL",
        evidence,
        f"python -m etl run --chaos {mode}",
    )


def _markdown_rows(text: str) -> int:
    rows = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        if set(stripped) <= set("|-: "):
            continue
        rows += 1
    return max(rows - 1, 0)  # minus header row


def _probe(command: str) -> subprocess.CompletedProcess[str]:
    return _run([sys.executable, "-c", command], timeout=120)


def run_acceptance(config_arg: str | None, reset: bool, reset_manifest: str | None = None) -> int:
    source_config = Path(config_arg or os.getenv("ETL_CONFIG") or PROJECT_ROOT / "config" / "etl.yaml")
    if not source_config.is_absolute():
        source_config = PROJECT_ROOT / source_config
    try:
        validate_config(source_config)
        settings = load_settings(source_config)
        if settings.batch_mode != 'full':
            raise ConfigError('Acceptance T03/T04 require batch.mode=full; incremental slices have a separate contract')
        with runtime_environment(settings, source_config):
            runtime = reset_and_verify(settings, reset_manifest) if reset else verify_runtime(settings)
    except Exception as exc:
        results = [Result("T16", "Runtime configuration reaches the specified test instance", "FAIL", safe_message(exc), "verify actual MySQL sockets and schemas")]
        pre = {table: None for table in ("dim_sinh_vien", "fact_thanh_toan", "stg_sinh_vien", "stg_thanh_toan", "etl_reject")}
        pre["_host"] = "unverified; no ETL or pytest executed"
        _write_reports(results=results, pre=pre, run1=None, run2=None, run1_dir=None, dq1=None, exit_code=1, recon1=None, recon2=None)
        _print_summary(results, 1)
        return 1
    # Keep upstream's persistent run layout. Publication is a separate action.
    artifacts_dir = RUNS_DIR
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    # The generated config is disposable; only the artifacts are evidence.
    tmp_dir = Path(tempfile.mkdtemp(prefix="etl_acceptance_"))
    temp_config = _write_temp_config(source_config, artifacts_dir, tmp_dir)

    with runtime_environment(settings, temp_config):
        return _execute_acceptance(settings, artifacts_dir, temp_config, runtime)


def _execute_acceptance(settings, artifacts_dir, temp_config, runtime) -> int:

    results: list[Result] = [Result("T16", "Runtime configuration reaches the specified test instance", "PASS", json.dumps(runtime), "verify actual MySQL sockets and schemas")]

    # T01 — pytest exit code only.
    pytest_result = _run([sys.executable, "-m", "pytest", "tests", "-q"])
    results.append(
        Result(
            "T01",
            "Full pytest suite green",
            "PASS" if pytest_result.returncode == 0 else "FAIL",
            _one_line(pytest_result.stdout.splitlines()[-1] if pytest_result.stdout.strip() else pytest_result.stderr),
            "python -m pytest tests -q",
        )
    )

    # T02 — pre-state snapshot.
    pre = _counts(settings)
    pre["_host"] = runtime["endpoint"]
    pre["_runtime"] = runtime
    pre["_config"] = str(temp_config)
    results.append(
        Result(
            "T02",
            "DB pre-state recorded (dim/fact counts)",
            "PASS",
            f"dim={pre['dim_sinh_vien']} fact={pre['fact_thanh_toan']} "
            f"stg_sv={pre['stg_sinh_vien']} stg_tt={pre['stg_thanh_toan']} "
            f"rejects={pre['etl_reject']}",
            "SELECT COUNT(*)",
        )
    )
    preloaded = pre["dim_sinh_vien"] > 0 and pre["fact_thanh_toan"] > 0

    # T03 — run 1.
    run1, dir1, counts1, batch1 = _pipeline([], artifacts_dir, temp_config, settings)
    inserted1 = _inserted(counts1)
    run1_ok = (
        run1.returncode == 0
        and batch1 is not None
        and batch1["status"] == "SUCCESS"
        and inserted1 is not None
        and (inserted1 > 0 or preloaded)
    )
    evidence1 = _batch_evidence(run1.returncode, dir1, batch1)
    if inserted1 == 0 and preloaded:
        evidence1 += "; DB pre-loaded, inserted=0 expected"
    results.append(
        Result(
            "T03",
            "Clean run 1 loads rows",
            "PASS" if run1_ok else "FAIL",
            evidence1,
            "python -m etl run",
        )
    )
    after_run1 = _counts(settings)

    # T04 — run 2 idempotent.
    run2, dir2, counts2, batch2 = _pipeline([], artifacts_dir, temp_config, settings)
    after_run2 = _counts(settings)
    inserted2 = _inserted(counts2)
    run2_ok = (
        run2.returncode == 0
        and batch2 is not None
        and batch2["status"] == "SUCCESS"
        and inserted2 == 0
        and after_run2["dim_sinh_vien"] == after_run1["dim_sinh_vien"]
        and after_run2["fact_thanh_toan"] == after_run1["fact_thanh_toan"]
    )
    results.append(
        Result(
            "T04",
            "Run 2 idempotent (inserted=0, totals unchanged)",
            "PASS" if run2_ok else "FAIL",
            f"{_batch_evidence(run2.returncode, dir2, batch2)}; "
            f"inserted_run2={inserted2}; dim "
            f"{after_run1['dim_sinh_vien']}->{after_run2['dim_sinh_vien']}, "
            f"fact {after_run1['fact_thanh_toan']}->{after_run2['fact_thanh_toan']}",
            "python -m etl run",
        )
    )

    recon1 = _reconciliation(settings, dir1, batch1, counts1)
    recon2 = _reconciliation(settings, dir2, batch2, counts2)
    results.extend(reconciliation_results((recon1, recon2), Result))

    # T05-T07 — chaos.
    chaos_rows = [
        ("T05", "target_down"),
        ("T06", "bad_header"),
        ("T07", "mid_load"),
    ]
    for code, mode in chaos_rows:
        results.append(
            _chaos_case(code, mode, artifacts_dir, temp_config, settings)
        )

    # T08 / T09 — trace.
    for code, flag, key in (
        ("T08", "--ma-sv", "SV005"),
        ("T09", "--ma-giao-dich", "GD000005"),
    ):
        trace = _run(
            [sys.executable, "-m", "etl", "trace", flag, key, "--config", str(temp_config)]
        )
        ok = trace.returncode == 0 and key in trace.stdout
        results.append(
            Result(
                code,
                f"trace {flag} {key}",
                "PASS" if ok else "FAIL",
                f"exit={trace.returncode} lines={len(trace.stdout.splitlines())} "
                f"first={_one_line(trace.stdout.splitlines()[0] if trace.stdout else '')}",
                f"python -m etl trace {flag} {key}",
            )
        )

    # T10 — DQ scorecard artifact; SKIP until stream B is merged.
    dq1 = _load_json(dir1 / "dq_report.json") if dir1 else None
    b_merged = SCORECARD_TEST.exists()
    if not b_merged:
        results.append(
            Result(
                "T10",
                "Run 1 dq_report has 5 dimensions + details",
                "SKIP",
                "stream B (tests/test_dq_scorecard.py) not merged in this branch",
                "read artifacts dq_report.json",
                mandatory=False,
            )
        )
    else:
        dimensions = (dq1 or {}).get("dimensions") or {}
        details = (dq1 or {}).get("dimension_details") or {}
        ok = isinstance(dimensions, dict) and isinstance(details, dict) and set(DIMENSION_KEYS).issubset(dimensions) and all(
            key in details for key in DIMENSION_KEYS
        )
        results.append(
            Result(
                "T10",
                "Run 1 dq_report has 5 dimensions + details",
                "PASS" if ok else "FAIL",
                f"dimensions={sorted(dimensions) if isinstance(dimensions, dict) else 'invalid'} details={sorted(details) if isinstance(details, dict) else 'invalid'}",
                "read artifacts dq_report.json",
            )
        )

    # T11 — dq-trend; SKIP until stream B ships the renderer.
    probe = _probe("from etl.dq import render_dq_trend")
    if probe.returncode != 0:
        results.append(
            Result(
                "T11",
                "dq-trend --last 5 lists current run 1 + run 2 batch ids",
                "SKIP",
                "stream B (etl.dq.render_dq_trend) not merged in this branch",
                "python -m etl dq-trend --last 5",
                mandatory=False,
            )
        )
    else:
        trend = _run(
            [
                sys.executable,
                "-m",
                "etl",
                "dq-trend",
                "--last",
                "5",
                "--config",
                str(temp_config),
            ]
        )
        rows = _markdown_rows(trend.stdout)
        current_batches = (
            dir1.name.removeprefix("run_") if dir1 else None,
            dir2.name.removeprefix("run_") if dir2 else None,
        )
        covers_current = _trend_covers_batches(trend.stdout, current_batches)
        ok = trend.returncode == 0 and rows >= 2 and covers_current
        results.append(
            Result(
                "T11",
                "dq-trend --last 5 lists current run 1 + run 2 batch ids",
                "PASS" if ok else "FAIL",
                f"exit={trend.returncode} table_rows={rows} "
                f"run1={current_batches[0] or 'none'} "
                f"present={'yes' if current_batches[0] and current_batches[0] in trend.stdout else 'no'}; "
                f"run2={current_batches[1] or 'none'} "
                f"present={'yes' if current_batches[1] and current_batches[1] in trend.stdout else 'no'}",
                "python -m etl dq-trend --last 5",
            )
        )

    # T12 — drift tests; SKIP until stream A is merged.
    if not DRIFT_TEST.exists():
        results.append(
            Result(
                "T12",
                "Schema drift tests pass",
                "SKIP",
                "stream A (tests/test_schema_drift.py) not merged in this branch",
                "python -m pytest tests/test_schema_drift.py",
                mandatory=False,
            )
        )
    else:
        drift = _run(
            [sys.executable, "-m", "pytest", "tests/test_schema_drift.py", "-q"]
        )
        results.append(
            Result(
                "T12",
                "Schema drift tests pass",
                "PASS" if drift.returncode == 0 else "FAIL",
                _one_line(
                    drift.stdout.splitlines()[-1]
                    if drift.stdout.strip()
                    else drift.stderr
                ),
                "python -m pytest tests/test_schema_drift.py",
            )
        )

    blocking = [row for row in results if row.mandatory and row.status != "PASS"]
    exit_code = 0 if not blocking else 1
    _write_reports(
        results=results,
        pre=pre,
        run1=batch1,
        run2=batch2,
        run1_dir=dir1,
        dq1=dq1,
        exit_code=exit_code,
        recon1=recon1,
        recon2=recon2,
    )
    _print_summary(results, exit_code)
    return exit_code


def _write_reports(
    *,
    results: list[Result],
    pre: dict[str, int],
    run1: dict[str, Any] | None,
    run2: dict[str, Any] | None,
    run1_dir: Path | None,
    dq1: dict[str, Any] | None,
    exit_code: int,
    recon1: dict[str, Any] | None,
    recon2: dict[str, Any] | None,
) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    counts = {status: sum(1 for row in results if row.status == status) for status in ("PASS", "FAIL", "SKIP")}

    lines = [
        "# Acceptance report — Auditable ETL (phase 2 C)",
        "",
        f"- Generated: {generated}",
        f"- Exit code: {exit_code}",
        f"- MySQL: {pre.get('_host', 'unverified')}",
        f"- Effective config: {pre.get('_config', 'not created')}",
        f"- DB pre-state: dim_sinh_vien={pre['dim_sinh_vien']}, "
        f"fact_thanh_toan={pre['fact_thanh_toan']}, "
        f"stg_sinh_vien={pre['stg_sinh_vien']}, "
        f"stg_thanh_toan={pre['stg_thanh_toan']}, etl_reject={pre['etl_reject']}",
        "- Run artifacts (persistent, stored locally; Git commit status not asserted): "
        "[`docs/evidence/runs/`](runs/) — each batch id in this report "
        "links to its own `runs/run_<batch_id>/` directory.",
        f"- Summary: {counts['PASS']} PASS, {counts['FAIL']} FAIL, {counts['SKIP']} SKIP",
        "",
        "Exit code 0 means every mandatory row passed; SKIP rows are not counted as PASS.",
        "",
        "| Code | Scenario | Result | Evidence | Command |",
        "|---|---|---|---|---|",
    ]
    for row in results:
        lines.append(
            f"| {row.code} | {row.description} | {row.status} | "
            f"{_escape(row.evidence)} | `{row.command}` |"
        )

    lines.extend(["", "## Artifact reconciliation", ""])
    lines.extend(_reconciliation_lines(recon1, label="Run 1"))
    lines.extend(_reconciliation_lines(recon2, label="Run 2 (replay)"))
    lines.extend([RECONCILIATION_NOTE, ""])
    lines.extend(
        [
            "## Feature coverage",
            "",
            "- T10/T11 are run when `etl/dq.py` provides the scorecard and "
            "`render_dq_trend`; otherwise they report SKIP.",
            "- T12 is run when `tests/test_schema_drift.py` is present; otherwise "
            "it reports SKIP.",
            "- SKIP rows never count as PASS and are not mandatory.",
            "",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    table_lines = [
        "# Report tables — Auditable ETL (phase 2 C)",
        "",
        f"Generated {generated}. Every number below comes from the recorded run.",
        "",
            "## Test matrix (T01-T16)",
        "",
        "| Code | Scenario | Result |",
        "|---|---|---|",
    ]
    for row in results:
        table_lines.append(f"| {row.code} | {row.description} | {row.status} |")

    table_lines.extend(
        [
            "",
            "## Run counts",
            "",
            "| Run | batch_id | status | inserted | updated | skipped |",
            "|---|---|---|---|---|---|",
        ]
    )
    for label, batch in (("run 1", run1), ("run 2", run2)):
        if batch is None:
            table_lines.append(f"| {label} | missing | missing | - | - | - |")
            continue
        table_lines.append(
            f"| {label} | {batch['batch_id']} | {batch['status']} | "
            f"{batch['inserted']} | {batch['updated']} | {batch['skipped']} |"
        )

    table_lines.extend(
        [
            "",
            "## DQ scorecard (run 1)",
            "",
        ]
    )
    dimensions = (dq1 or {}).get("dimensions")
    if dimensions:
        table_lines.append("| dimension | value |")
        table_lines.append("|---|---|")
        for key in DIMENSION_KEYS:
            value = dimensions.get(key)
            table_lines.append(f"| {key} | {value if value is not None else '—'} |")
    else:
        table_lines.append(
            "No `dimensions` in `dq_report.json`; T10 reports FAIL."
        )

    table_lines.extend(
        [
            "",
            "## Replay artifact reconciliation",
            "",
        ]
    )
    table_lines.extend(_reconciliation_lines(recon2, label="Run 2 (replay)"))
    table_lines.extend([RECONCILIATION_NOTE, ""])
    TABLES_PATH.write_text("\n".join(table_lines), encoding="utf-8")


def _escape(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def _print_summary(results: list[Result], exit_code: int) -> None:
    print("Acceptance results")
    for row in results:
        print(f"{row.code} {row.status:4} {row.description} — {_one_line(row.evidence, 160)}")
    print(f"Exit code: {exit_code}")
    print(f"Report: {REPORT_PATH}")
    print(f"Tables: {TABLES_PATH}")


def print_dry_run() -> None:
    print("Acceptance plan (dry run): no DB, no subprocess, no files written.")
    print()
    print("| Code | Scenario | Command |")
    print("|---|---|---|")
    for code, description, command in PLAN:
        print(f"| {code} | {description} | `{command}` |")
    print()
    print(RESET_WARNING)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python scripts/acceptance.py",
        description="Regenerate acceptance evidence (spec 5.5)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the plan only; touch nothing",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="DESTRUCTIVE: docker compose down -v + up -d --wait first",
    )
    parser.add_argument("--config", default=None, help="Path to config/etl.yaml")
    parser.add_argument("--reset-manifest", default=None, help="Operator-approved disposable QA inventory; mandatory with --reset")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.dry_run:
        print_dry_run()
        return 0
    try:
        return run_acceptance(args.config, args.reset, args.reset_manifest)
    except Exception as exc:  # noqa: BLE001 - report, never a bare traceback
        print(f"Acceptance harness failed: {safe_message(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
