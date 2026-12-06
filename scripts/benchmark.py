"""Deterministic scale/performance harness for the ETL pipeline.

The harness generates seeded synthetic sources, loads them into **isolated**
``*_bench`` schemas, runs the real pipeline (``python -m etl run``) end to end,
and records wall time per stage, rows/sec and peak RSS. Results are written as
JSON plus a Markdown table under ``artifacts/bench``.

Safety rules enforced by the script:

- the source and target schemas must end in ``_bench`` and must not be the
  shared ``payment_db`` / ``edu_dw`` schemas;
- every run recreates those schemas from ``sql/source`` and ``sql/warehouse``;
- ``--cleanup`` drops them again after the run and removes generated fixtures
  (the benchmark JSON/Markdown stay).

Usage::

    python scripts/benchmark.py --rows 100000 --label after
    python scripts/benchmark.py --cleanup-only
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

import pymysql
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.gen_mock_data import (  # noqa: E402
    SEED,
    STUDENT_HEADER,
    _iso_dt,
    _payment_id_variant,
    _student_ref_variant,
    _valid_payment_row,
    _valid_student_row,
    build_student_rows,
)

DEFAULT_SOURCE_DB = "payment_db_bench"
DEFAULT_TARGET_DB = "edu_dw_bench"
SHARED_SCHEMAS = frozenset({"payment_db", "edu_dw"})

MAX_STUDENTS = 999  # StudentCanonical.ma_sv is pinned to ^SV\d{3}$
MAX_PAYMENTS = 999_999  # PaymentCanonical.ma_giao_dich is pinned to ^GD\d{6}$
INSERT_CHUNK = 5_000

DEFAULT_ROWS = 100_000
DEFAULT_LABEL = "default"


# ---------------------------------------------------------------------------
# Synthetic data (seeded, deterministic)
# ---------------------------------------------------------------------------


def build_students(count: int, seed: int) -> list[dict[str, str]]:
    """Return ``count`` base students plus the usual duplicate rows.

    Reuses ``scripts/gen_mock_data.py`` so clean/dirty values keep the same
    shapes as the demo fixture. Student ids are capped at ``SV999`` by the
    canonical model contract.
    """
    if not 1 <= count <= MAX_STUDENTS:
        raise ValueError(f"--students must be between 1 and {MAX_STUDENTS}")

    random.seed(seed)
    base = build_student_rows()
    # First 50 rows are the valid base; ``base[50:]`` holds the demo duplicate
    # and dirty rows. Add a valid row for every id 51..count so every student
    # referenced by a payment exists (the dirty fixtures for SV051..SV055 are
    # superseded/rejected by the transform, never become the only row).
    rows = [*base[:50], *(_valid_student_row(i) for i in range(51, count + 1)), *base[50:]]

    # One duplicate per hundred students: same canonical key, newer timestamp.
    for index in range(100, count + 1, 100):
        duplicate = _valid_student_row(index)
        duplicate["ma_sv"] = f"SV{index:03d}"
        duplicate["updated_at"] = _iso_dt(
            datetime(2025, 6, 1, 9, 0) + timedelta(hours=index)
        )
        rows.append(duplicate)
    return rows


def _payment_dirty_kind(index: int) -> str | None:
    """Deterministic dirty-row schedule; every ~1000th payment is invalid."""
    if index % 1000 == 0:
        return "negative_amount"
    if index % 2000 == 1001:
        return "bad_date"
    if index % 3000 == 1002:
        return "bad_status"
    if index % 4000 == 1003:
        return "orphan"
    if index % 5000 == 1004:
        return "missing_amount"
    if index % 7000 == 1005:
        return "bad_payment_id"
    return None


def _apply_dirty(kind: str, row: dict[str, str]) -> dict[str, str]:
    if kind == "negative_amount":
        row["so_tien"] = "-500000"
    elif kind == "bad_date":
        row["ngay_thanh_toan"] = "31/02/2025"
    elif kind == "bad_status":
        row["trang_thai"] = "DONE"
    elif kind == "orphan":
        row["ma_sinh_vien"] = "SV000"
    elif kind == "missing_amount":
        row["so_tien"] = ""
    elif kind == "bad_payment_id":
        row["ma_giao_dich"] = "GD12A"
    return row


def build_payments(rows: int, students: int, seed: int) -> list[dict[str, str]]:
    """Return ``rows`` payment rows plus deterministic duplicate extras."""
    if not 1 <= rows <= MAX_PAYMENTS:
        raise ValueError(f"--rows must be between 1 and {MAX_PAYMENTS}")

    random.seed(seed + 1)
    payments: list[dict[str, str]] = []
    for index in range(1, rows + 1):
        row = _valid_payment_row(index)
        row["ma_sinh_vien"] = _student_ref_variant(((index - 1) % students) + 1)
        kind = _payment_dirty_kind(index)
        payments.append(_apply_dirty(kind, row) if kind else row)

    # Consistent duplicates: same canonical payment id, newer timestamp.
    # Source rows use the ``index % 5000 == 499`` residue, which never matches
    # the dirty-row schedule above, so each duplicate is a valid record that
    # exercises the transform's dedup (keep newest) instead of a rule.
    for source_index in range(2499, rows + 1, 5000):
        duplicate = dict(payments[source_index - 1])
        duplicate["ma_giao_dich"] = f"GD{source_index:06d}"
        duplicate["updated_at"] = _iso_dt(
            datetime.strptime(
                payments[source_index - 1]["updated_at"], "%Y-%m-%d %H:%M:%S"
            )
            + timedelta(days=1)
        )
        payments.append(duplicate)
    return payments


def write_students_csv(rows: Sequence[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=STUDENT_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_payments_csv(rows: Sequence[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(rows[0].keys()) if rows else [], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


# ---------------------------------------------------------------------------
# Isolated schema bootstrap
# ---------------------------------------------------------------------------


def _validate_schema_name(name: str, option: str) -> str:
    if name in SHARED_SCHEMAS:
        raise ValueError(
            f"{option}={name!r} is a shared schema; refusing to benchmark it"
        )
    if not name.endswith("_bench"):
        raise ValueError(f"{option}={name!r} must end in '_bench'")
    if re.fullmatch(r"[A-Za-z0-9_]+", name) is None:
        raise ValueError(f"{option}={name!r} must be a simple identifier")
    return name


def _quote_identifier(name: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_]+", name) is None:
        raise ValueError(f"Unsafe SQL identifier: {name!r}")
    return f"`{name}`"


def _quote_string(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "''") + "'"


def _split_statements(script: str) -> list[str]:
    """Split a simple DDL file on semicolons (no procedures in this repo)."""
    statements: list[str] = []
    buffer: list[str] = []
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        buffer.append(line)
        if stripped.endswith(";"):
            statement = "\n".join(buffer).strip().rstrip(";").strip()
            if statement:
                statements.append(statement)
            buffer = []
    tail = "\n".join(buffer).strip().rstrip(";").strip()
    if tail:
        statements.append(tail)
    return statements


def _render_schema(script: str, source_db: str, target_db: str) -> str:
    script = re.sub(r"\bpayment_db\b", source_db, script)
    return re.sub(r"\bedu_dw\b", target_db, script)


def _connect(settings: Any, database: str | None = None, user: str | None = None,
             password: str | None = None) -> pymysql.connections.Connection:
    return pymysql.connect(
        host=settings.db.host,
        port=settings.db.port,
        user=user or settings.db.user,
        password=password or settings.db.password,
        database=database,
        charset="utf8mb4",
        autocommit=True,
        connect_timeout=5,
    )


def _admin_connection(settings: Any, args: argparse.Namespace) -> pymysql.connections.Connection:
    password = args.admin_password or os.getenv("MYSQL_ROOT_PASSWORD", "root_password")
    try:
        return _connect(settings, user=args.admin_user, password=password)
    except pymysql.MySQLError as exc:
        raise SystemExit(
            f"Cannot connect as admin user {args.admin_user!r} to bootstrap the "
            f"bench schemas: {exc}. Pass --admin-user/--admin-password or set "
            "MYSQL_ROOT_PASSWORD."
        ) from exc


def create_schemas(
    settings: Any,
    args: argparse.Namespace,
    source_db: str,
    target_db: str,
) -> None:
    source_sql = _render_schema(
        (PROJECT_ROOT / "sql" / "source" / "01_schema.sql").read_text(encoding="utf-8"),
        source_db,
        target_db,
    )
    warehouse_sql = _render_schema(
        (PROJECT_ROOT / "sql" / "warehouse" / "01_schema.sql").read_text(encoding="utf-8"),
        source_db,
        target_db,
    )

    with _admin_connection(settings, args) as admin:
        with admin.cursor() as cursor:
            for name in (source_db, target_db):
                cursor.execute(f"DROP DATABASE IF EXISTS {_quote_identifier(name)}")
                cursor.execute(
                    f"CREATE DATABASE {_quote_identifier(name)} "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            for statement in _split_statements(source_sql):
                cursor.execute(statement)
            for statement in _split_statements(warehouse_sql):
                cursor.execute(statement)
            grant = (
                f"GRANT ALL PRIVILEGES ON {_quote_identifier(source_db)}.* "
                f"TO {_quote_string(settings.db.user)}@'%'"
            )
            cursor.execute(grant)
            cursor.execute(
                f"GRANT ALL PRIVILEGES ON {_quote_identifier(target_db)}.* "
                f"TO {_quote_string(settings.db.user)}@'%'"
            )
            cursor.execute("FLUSH PRIVILEGES")


def drop_schemas(settings: Any, args: argparse.Namespace,
                 source_db: str, target_db: str) -> None:
    with _admin_connection(settings, args) as admin:
        with admin.cursor() as cursor:
            for name in (target_db, source_db):
                cursor.execute(f"DROP DATABASE IF EXISTS {_quote_identifier(name)}")


def load_source_payments(
    settings: Any,
    source_db: str,
    rows: Sequence[dict[str, str]],
) -> None:
    sql = """
        INSERT INTO thanh_toan
            (ma_giao_dich, ma_sinh_vien, so_tien, ngay_thanh_toan,
             hoc_ky, trang_thai, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """
    columns = (
        "ma_giao_dich",
        "ma_sinh_vien",
        "so_tien",
        "ngay_thanh_toan",
        "hoc_ky",
        "trang_thai",
        "updated_at",
    )
    with _connect(settings, database=source_db) as connection:
        with connection.cursor() as cursor:
            for start in range(0, len(rows), INSERT_CHUNK):
                chunk = rows[start : start + INSERT_CHUNK]
                cursor.executemany(
                    sql, [tuple(row[column] for column in columns) for row in chunk]
                )


# ---------------------------------------------------------------------------
# Benchmark execution
# ---------------------------------------------------------------------------


class PeakRss:
    """Sample the child process RSS in a background thread via psutil."""

    def __init__(self, pid: int, interval: float = 0.05) -> None:
        self._pid = pid
        self._interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.peak_bytes = 0

    def start(self) -> "PeakRss":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def _run(self) -> None:
        import psutil  # imported lazily so --cleanup-only works without it

        try:
            process = psutil.Process(self._pid)
        except psutil.Error:
            return
        while not self._stop.is_set():
            try:
                rss = process.memory_info().rss
            except psutil.Error:
                break
            self.peak_bytes = max(self.peak_bytes, rss)
            self._stop.wait(self._interval)


def _latest_run_dir(pipeline_dir: Path) -> Path | None:
    runs = sorted(
        (path for path in pipeline_dir.glob("run_*") if path.is_dir()),
        key=lambda path: path.stat().st_mtime,
    )
    return runs[-1] if runs else None


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _stage_rows_per_sec(stages: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for stage in stages:
        seconds = float(stage.get("seconds") or 0.0)
        rows = stage.get("rows")
        enriched.append(
            {
                "stage": stage.get("stage"),
                "seconds": seconds,
                "rows": rows,
                "rows_per_sec": (rows / seconds) if rows and seconds > 0 else None,
            }
        )
    return enriched


def _render_markdown(result: dict[str, Any]) -> str:
    config = result["config"]
    counts = result.get("counts") or {}
    lines = [
        "# ETL benchmark",
        "",
        f"- Generated: {result['generated_at']}",
        f"- Command: `python scripts/benchmark.py --rows {config['rows']} "
        f"--students {config['students']} --seed {config['seed']}`",
        f"- Schemas: `{config['source_db']}` -> `{config['target_db']}` (isolated)",
        f"- Pipeline exit code: {result['pipeline_exit_code']}",
        f"- Wall time: {result['wall_seconds']:.3f} s",
        f"- Peak RSS: {result['memory']['peak_rss_mib']:.1f} MiB",
        "",
        "## Input volume",
        "",
        "| Source | Generated rows | Extracted | Valid | Rejected |",
        "|---|---:|---:|---:|---:|",
        f"| Students (CSV) | {config['student_rows']} | "
        f"{counts.get('students', {}).get('input', 0)} | "
        f"{counts.get('students', {}).get('valid', 0)} | "
        f"{counts.get('students', {}).get('rejected', 0)} |",
        f"| Payments (MySQL) | {config['payment_rows']} | "
        f"{counts.get('payments', {}).get('input', 0)} | "
        f"{counts.get('payments', {}).get('valid', 0)} | "
        f"{counts.get('payments', {}).get('rejected', 0)} |",
        "",
        "## Stage timings",
        "",
        "| Stage | Seconds | Rows | Rows/sec | Share |",
        "|---|---:|---:|---:|---:|",
    ]
    total_seconds = sum(stage["seconds"] for stage in result["stages"]) or 1.0
    for stage in result["stages"]:
        rows = "" if stage["rows"] is None else f"{stage['rows']:,}"
        rate = (
            "-"
            if stage["rows_per_sec"] is None
            else f"{stage['rows_per_sec']:,.0f}"
        )
        lines.append(
            f"| {stage['stage']} | {stage['seconds']:.3f} | {rows} | {rate} | "
            f"{stage['seconds'] / total_seconds * 100:.1f}% |"
        )
    throughput = result["throughput"]
    lines.extend(
        [
            "",
            "## Throughput",
            "",
            f"- Input rows: {throughput['input_rows']:,}",
            f"- Overall: {throughput['input_rows_per_sec']:,.0f} rows/sec",
            f"- Load stage: {throughput['load_rows']:,} rows, "
            f"{throughput['load_rows_per_sec']:,.0f} rows/sec",
            "",
        ]
    )
    return "\n".join(lines)


def _display_path(path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def _artifact_paths(out_dir: Path, label: str) -> tuple[Path, Path]:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", label) or DEFAULT_LABEL
    return out_dir / f"benchmark_{safe}.json", out_dir / f"benchmark_{safe}.md"


def _write_outputs(out_dir: Path, label: str, result: dict[str, Any]) -> tuple[Path, Path]:
    json_path, markdown_path = _artifact_paths(out_dir, label)
    json_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown = _render_markdown(result)
    markdown_path.write_text(markdown + "\n", encoding="utf-8")
    # A stable "latest" copy is convenient for reports and CI uploads.
    (out_dir / "benchmark.json").write_text(
        json_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    (out_dir / "benchmark.md").write_text(markdown + "\n", encoding="utf-8")
    return json_path, markdown_path


def _pipeline_env(
    settings: Any,
    source_db: str,
    target_db: str,
    timings_path: Path,
) -> dict[str, str]:
    env = os.environ.copy()
    # Explicit values win over .env (load_dotenv uses override=False).
    env.update(
        {
            "MYSQL_HOST": settings.db.host,
            "MYSQL_PORT": str(settings.db.port),
            "MYSQL_USER": settings.db.user,
            "MYSQL_PASSWORD": settings.db.password,
            "SOURCE_DB": source_db,
            "TARGET_DB": target_db,
            "ETL_STAGE_TIMINGS": str(timings_path),
            "PYTHONUNBUFFERED": "1",
        }
    )
    return env


def _write_bench_config(
    generated_dir: Path,
    student_csv: Path,
    pipeline_artifacts: Path,
) -> Path:
    base = yaml.safe_load(
        (PROJECT_ROOT / "config" / "etl.yaml").read_text(encoding="utf-8")
    )
    base["paths"] = {
        "student_csv": str(student_csv),
        "artifacts_dir": str(pipeline_artifacts),
    }
    generated_dir.mkdir(parents=True, exist_ok=True)
    config_path = generated_dir / "bench_config.yaml"
    config_path.write_text(
        yaml.safe_dump(base, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return config_path


def run_benchmark(args: argparse.Namespace) -> int:
    from etl.config import load_settings

    source_db = _validate_schema_name(args.source_db, "--source-db")
    target_db = _validate_schema_name(args.target_db, "--target-db")
    if source_db == target_db:
        raise SystemExit("--source-db and --target-db must differ")

    settings = load_settings(PROJECT_ROOT / "config" / "etl.yaml")

    rows = args.rows
    students = args.students if args.students is not None else min(
        MAX_STUDENTS, max(60, rows)
    )

    out_dir = Path(args.artifacts_dir)
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    out_dir = out_dir.resolve()
    generated_dir = out_dir / "generated"
    pipeline_dir = out_dir / "pipeline"
    if generated_dir.exists():
        shutil.rmtree(generated_dir)
    if pipeline_dir.exists():
        shutil.rmtree(pipeline_dir)
    generated_dir.mkdir(parents=True, exist_ok=True)
    pipeline_dir.mkdir(parents=True, exist_ok=True)

    print(
        f"Generating seed={args.seed} payments={rows:,} students={students:,} ...",
        flush=True,
    )
    student_rows = build_students(students, args.seed)
    payment_rows = build_payments(rows, students, args.seed)
    student_csv = generated_dir / "data" / "students.csv"
    payment_csv = generated_dir / "data" / "payments.csv"
    write_students_csv(student_rows, student_csv)
    write_payments_csv(payment_rows, payment_csv)

    print(f"Creating isolated schemas {source_db}/{target_db} ...", flush=True)
    create_schemas(settings, args, source_db, target_db)
    try:
        print(f"Loading {len(payment_rows):,} source payment rows ...", flush=True)
        load_source_payments(settings, source_db, payment_rows)
        config_path = _write_bench_config(generated_dir, student_csv, pipeline_dir)
        timings_path = generated_dir / "stage_timings.json"
        env = _pipeline_env(settings, source_db, target_db, timings_path)

        command = [sys.executable, "-m", "etl", "run", "--config", str(config_path)]
        profile_path: Path | None = None
        if args.profile:
            profile_path = out_dir / f"profile_{args.label}.prof"
            command = [
                sys.executable,
                "-m",
                "cProfile",
                "-o",
                str(profile_path),
                "-m",
                "etl",
                "run",
                "--config",
                str(config_path),
            ]

        log_path = generated_dir / "pipeline.log"
        print(f"Running pipeline: {' '.join(command[:4])} ...", flush=True)
        started = time.perf_counter()
        with log_path.open("wb") as log_handle:
            process = subprocess.Popen(
                command,
                cwd=PROJECT_ROOT,
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
            )
            sampler = PeakRss(process.pid).start()
            try:
                exit_code = process.wait()
            finally:
                wall_seconds = time.perf_counter() - started
                sampler.stop()
    finally:
        if args.cleanup and not args.cleanup_only:
            print("Dropping isolated schemas ...", flush=True)
            drop_schemas(settings, args, source_db, target_db)

    stages = _stage_rows_per_sec(
        _read_json(timings_path).get("stages", []) if timings_path.exists() else []
    )
    run_dir = _latest_run_dir(pipeline_dir)
    counts = _read_json(run_dir / "counts.json") if run_dir else {}

    input_rows = (
        counts.get("students", {}).get("input", 0)
        + counts.get("payments", {}).get("input", 0)
    )
    load_stage = next((stage for stage in stages if stage["stage"] == "load"), None)
    load_rows = int((load_stage or {}).get("rows") or 0)

    result: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": {
            "rows": rows,
            "students": students,
            "seed": args.seed,
            "source_db": source_db,
            "target_db": target_db,
            "payment_rows": len(payment_rows),
            "student_rows": len(student_rows),
            "python": sys.version.split()[0],
        },
        "pipeline_exit_code": exit_code,
        "wall_seconds": round(wall_seconds, 6),
        "stages": stages,
        "throughput": {
            "input_rows": input_rows,
            "input_rows_per_sec": (input_rows / wall_seconds) if wall_seconds else 0.0,
            "load_rows": load_rows,
            "load_rows_per_sec": (
                load_rows / load_stage["seconds"]
                if load_stage and load_stage["seconds"]
                else 0.0
            ),
        },
        "memory": {
            "peak_rss_bytes": sampler.peak_bytes,
            "peak_rss_mib": round(sampler.peak_bytes / (1024 * 1024), 2),
        },
        "counts": counts,
        "pipeline_run_dir": _display_path(run_dir),
        "profile": _display_path(profile_path),
    }
    json_path, markdown_path = _write_outputs(out_dir, args.label, result)

    failure_tail = ""
    if exit_code != 0 and log_path.exists():
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        failure_tail = "\n".join(log_text.splitlines()[-20:])

    if args.cleanup:
        shutil.rmtree(generated_dir, ignore_errors=True)
        shutil.rmtree(pipeline_dir, ignore_errors=True)

    print(f"Wrote {json_path}")
    print(f"Wrote {markdown_path}")
    if exit_code != 0:
        print("Pipeline failed; last log lines:", file=sys.stderr)
        print(failure_tail, file=sys.stderr)
        return 1
    return 0


def cleanup_only(args: argparse.Namespace) -> int:
    from etl.config import load_settings

    source_db = _validate_schema_name(args.source_db, "--source-db")
    target_db = _validate_schema_name(args.target_db, "--target-db")
    settings = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    drop_schemas(settings, args, source_db, target_db)
    out_dir = Path(args.artifacts_dir)
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    out_dir = out_dir.resolve()
    shutil.rmtree(out_dir / "generated", ignore_errors=True)
    shutil.rmtree(out_dir / "pipeline", ignore_errors=True)
    print(f"Dropped {source_db}/{target_db} and generated fixtures.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic scale/performance harness for the ETL pipeline"
    )
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS,
                        help="payment source rows (default: 100000)")
    parser.add_argument("--students", type=int, default=None,
                        help="student rows; default min(999, max(60, rows))")
    parser.add_argument("--seed", type=int, default=SEED,
                        help=f"synthetic data seed (default: {SEED})")
    parser.add_argument("--label", default=DEFAULT_LABEL,
                        help="artifact name suffix (default: default)")
    parser.add_argument("--source-db", default=DEFAULT_SOURCE_DB)
    parser.add_argument("--target-db", default=DEFAULT_TARGET_DB)
    parser.add_argument("--artifacts-dir", default=str(PROJECT_ROOT / "artifacts" / "bench"))
    parser.add_argument("--admin-user", default="root",
                        help="MySQL user used only to create/drop bench schemas")
    parser.add_argument("--admin-password", default=None,
                        help="admin password; defaults to MYSQL_ROOT_PASSWORD or root_password")
    parser.add_argument("--profile", action="store_true",
                        help="also run the pipeline under cProfile")
    parser.add_argument("--cleanup", action="store_true",
                        help="drop the isolated schemas after the run")
    parser.add_argument("--cleanup-only", action="store_true",
                        help="drop schemas and generated fixtures, then exit")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cleanup_only:
        return cleanup_only(args)
    return run_benchmark(args)


if __name__ == "__main__":
    raise SystemExit(main())
