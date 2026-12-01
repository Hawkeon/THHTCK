# Auditable ETL (Phase 2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an auditability layer on top of the working ETL pipeline: lineage trace, DQ scorecard with trend report, deterministic chaos flags, schema-drift detection, and a one-command acceptance harness that regenerates real evidence.

**Architecture:** Purely additive. New read-only module `etl/trace.py`; `etl/dq.py` gains scorecard dimensions and a markdown renderer; `etl/extract.py` gains a source-schema drift check; `etl/pipeline.py` gains an isolated `chaos` branch that never runs on the normal path; `etl/__main__.py` gains `trace`, `dq-trend`, and `run --chaos`; `scripts/acceptance.py` orchestrates real runs and writes evidence files. The frozen contract set (models, config loader, db, logging, errors, warehouse DDL) is untouched; the only contract-text change is one new reject code `INVALID_SCHEMA` in `docs/contracts.md` §9 plus decision-log ADRs.

**Tech Stack:** Python 3.12, PyMySQL, pytest, PyYAML. Shared MySQL container `etl_mysql` (127.0.0.1:3306, `etl`/`etl_password`, schemas `payment_db` + `edu_dw`).

**Spec:** `docs/superpowers/specs/2026-12-01-auditable-etl-design.md`

## Global Constraints

- Frozen files, never modified: `etl/models.py`, `etl/config.py`, `etl/db.py`, `etl/logging.py`, `etl/errors.py`, `sql/warehouse/01_schema.sql`. `docs/contracts.md` gets exactly one added row in §9 (`INVALID_SCHEMA`); `docs/decision-log.md` gets ADR entries.
- Because `etl/config.py` is frozen and its `Settings` dataclass has no field for new config, each module that needs new config values reads `config/etl.yaml` itself through a tiny local helper (path = `$ETL_CONFIG` or `config/etl.yaml`), with safe defaults when a section is missing. No shared new config module (avoids cross-worker merge conflicts).
- `config/etl.yaml` is NOT frozen; PM seeds both new sections before workers start. Workers never edit it.
- Parameterized SQL only. No `except: pass`, no secrets, never truncate tables, never `docker compose down/up` or volume resets inside tests or the pipeline (only `scripts/acceptance.py --reset` may, and only when the flag is explicit).
- Every number in evidence comes from a real run; the harness parses exit codes / DB / artifacts, never log-guessing.
- Python 3.12; tests run as `python -m pytest tests -q`.
- Shared MySQL is used concurrently by up to three workers: tests must use unique batch ids and delete only their own rows; chaos `target_down` is simulated at the load boundary (see Task C1 assumption) because source and target share one host/port in `DbSettings`.

## Review Focus

1. Chaos flags must not alter the normal path — a run without `--chaos` must behave byte-identically to today (same batch counts, same artifacts).
2. Trace is strictly read-only — total row counts of `etl_batch`, `etl_reject`, `stg_*`, `dim_sinh_vien`, `fact_thanh_toan` unchanged after any trace call.
3. Scorecard with empty/zero input must yield `null` dimensions and still be JSON-serializable (no ZeroDivisionError, no NaN).
4. Drift check must NOT fire on the current schema (table has auto column `id` — expected list includes it; comparing full column sets both ways).
5. `scripts/acceptance.py --dry-run` must touch nothing (no DB, no subprocess, no files written).

---

## Task 0: PM setup (before any worker starts)

**Files:**
- Modify: `config/etl.yaml`
- Modify: `docs/contracts.md` §9 (one row)

**Steps:**

- [ ] **Step 0.1: Seed both config sections** (append to `config/etl.yaml`):

```yaml
source:
  expected_columns:
    - id
    - ma_giao_dich
    - ma_sinh_vien
    - so_tien
    - ngay_thanh_toan
    - hoc_ky
    - trang_thai
    - updated_at

dq:
  warn_below: 0.90
  fail_below: 0.75
```

- [ ] **Step 0.2: Add `INVALID_SCHEMA` to `docs/contracts.md` §9** after `INVALID_HEADER`:

```markdown
| `INVALID_SCHEMA` | Fatal | Schema bảng nguồn lệch danh sách cột kỳ vọng (`source.expected_columns`) | Dừng batch |
```

- [ ] **Step 0.3: Commit** `config: seed source.expected_columns and dq thresholds; contracts: add INVALID_SCHEMA (phase 2)`.

---

## Task A1: Schema drift detection

**Files:**
- Modify: `etl/extract.py`
- Test: `tests/test_schema_drift.py`

**Interfaces:**
- Produces:
  - `verify_source_schema(settings: Settings | None = None) -> list[str]` — returns actual column names in ordinal order; raises `ExtractError("INVALID_SCHEMA: ...")` listing missing and unexpected columns.
  - `_expected_source_columns(settings: Settings) -> list[str]` — reads `source.expected_columns` from the yaml; falls back to `list(PAYMENT_SOURCE_COLUMNS)` when absent.
- Consumes: `source_connection` from `etl.db` (already imported in extract.py).

**Behavior:** `extract_payments()` calls `verify_source_schema(settings)` as its FIRST statement — before reading any row, before writing the landing file, before any staging insert. Missing OR extra column (set difference both ways) raises fatal `ExtractError` starting with `INVALID_SCHEMA:`.

- [ ] **Step 1: Write failing tests**

```python
# tests/test_schema_drift.py
"""Spec §5.4: drift on source thanh_toan -> ExtractError INVALID_SCHEMA, no staging write."""
from __future__ import annotations

from contextlib import contextmanager

import pytest

import etl.extract as extract_module
from etl.config import get_settings
from etl.errors import ExtractError

EXPECTED = ["id", "ma_giao_dich", "ma_sinh_vien", "so_tien",
            "ngay_thanh_toan", "hoc_ky", "trang_thai", "updated_at"]


class _FakeCursor:
    def __init__(self, columns):
        self._columns = columns

    def execute(self, sql, params=None):
        self.sql = sql
        self.params = params

    def fetchall(self):
        return [{"column_name": name} for name in self._columns]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeConnection:
    def __init__(self, columns):
        self._columns = columns

    def cursor(self):
        return _FakeCursor(self._columns)


@contextmanager
def _fake_source(columns):
    yield _FakeConnection(columns)


def _patch(monkeypatch, columns):
    monkeypatch.setattr(
        extract_module, "source_connection", lambda settings: _fake_source(columns)
    )


def test_matching_schema_passes(monkeypatch):
    _patch(monkeypatch, EXPECTED)
    assert extract_module.verify_source_schema(get_settings()) == EXPECTED


def test_missing_column_raises_invalid_schema(monkeypatch):
    _patch(monkeypatch, [c for c in EXPECTED if c != "hoc_ky"])
    with pytest.raises(ExtractError, match="INVALID_SCHEMA"):
        extract_module.verify_source_schema(get_settings())


def test_extra_column_raises_invalid_schema(monkeypatch):
    _patch(monkeypatch, EXPECTED + ["ghi_chu"])
    with pytest.raises(ExtractError, match="INVALID_SCHEMA.*ghi_chu"):
        extract_module.verify_source_schema(get_settings())


def test_drift_check_runs_before_landing_and_staging(monkeypatch, tmp_path):
    settings = get_settings()
    patched = dataclasses.replace(
        settings,
        paths=dataclasses.replace(
            settings.paths, artifacts_dir=tmp_path / "artifacts"
        ),
    )
    _patch(monkeypatch, [c for c in EXPECTED if c != "id"])
    with pytest.raises(ExtractError, match="INVALID_SCHEMA"):
        extract_module.extract_payments("drift-test-batch", patched)
    # drift must raise before the landing file is written for this batch
    assert not (tmp_path / "artifacts" / "run_drift-test-batch").exists()
```

with a top-level `import dataclasses` in the test file. The point of the last test: drift raises before `_write_payments_jsonl` and before any INSERT.

- [ ] **Step 2: Run tests, verify they fail** — `python -m pytest tests/test_schema_drift.py -q` → FAIL with `AttributeError: module 'etl.extract' has no attribute 'verify_source_schema'`.

- [ ] **Step 3: Implement in `etl/extract.py`**

```python
import os
import yaml
from .config import PROJECT_ROOT

def _config_path() -> Path:
    return Path(os.getenv("ETL_CONFIG", str(PROJECT_ROOT / "config" / "etl.yaml")))

def _expected_source_columns(settings: Settings) -> list[str]:
    try:
        raw = yaml.safe_load(_config_path().read_text(encoding="utf-8")) or {}
        columns = (raw.get("source") or {}).get("expected_columns")
    except (OSError, yaml.YAMLError):
        columns = None
    if not columns:
        return list(PAYMENT_SOURCE_COLUMNS)
    return [str(c) for c in columns]

def verify_source_schema(settings: Settings | None = None) -> list[str]:
    settings = _resolve_settings(settings)
    expected = _expected_source_columns(settings)
    try:
        with source_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY ordinal_position
                    """,
                    (settings.db.source_db, "thanh_toan"),
                )
                actual = [row["column_name"] if isinstance(row, dict) else row[0]
                          for row in cursor.fetchall()]
    except ConfigError as exc:
        raise ExtractError(f"DB_UNAVAILABLE: {exc}") from exc
    except pymysql.MySQLError as exc:
        raise ExtractError(
            f"DB_UNAVAILABLE: cannot read information_schema: {exc}"
        ) from exc

    missing = [c for c in expected if c not in actual]
    unexpected = [c for c in actual if c not in expected]
    if missing or unexpected:
        raise ExtractError(
            "INVALID_SCHEMA: expected {e}, missing {m}, unexpected {u}".format(
                e=expected, m=missing, u=unexpected
            )
        )
    return actual
```

Call site: first line of `extract_payments` body, before `_fetch_payment_records`:

```python
    settings = _resolve_settings(settings)
    logger = get_logger(__name__)
    verify_source_schema(settings)
```

- [ ] **Step 4: Run tests** — `python -m pytest tests/test_schema_drift.py -q` → PASS. Then full non-chaos suite still green: `python -m pytest tests -q --ignore=tests/qa` (needs MySQL). One integration test worth adding: `verify_source_schema()` against the real container passes and returns the 8 columns (mark `@pytest.mark.integration`).

- [ ] **Step 5: Commit** `feat(extract): schema drift check with INVALID_SCHEMA (5.4)`.

**Assumptions (record in file docstring):** comparison is set-based both ways; `id` is in the expected list so the auto column does not false-positive; drift check raises before landing/staging writes; query is read-only `information_schema`.

---

## Task B1: DQ scorecard

**Files:**
- Modify: `etl/dq.py`
- Test: `tests/test_dq_scorecard.py`

**Interfaces:**
- Produces: `build_dq_report(students, payments, load_stats) -> dict` keeps its exact current signature and existing keys, and ADDS:
  - `"dimensions": {"completeness": float|None, "validity": ..., "uniqueness": ..., "consistency": ..., "timeliness": ...}` (rounded 4dp; `None` when denominator is 0)
  - `"dimension_details": {name: {"numerator": int, "denominator": int}}`
  - `"thresholds": {"warn_below": float|None, "fail_below": float|None}`
  - `"flags": {name: "warn"|"fail"|None}` — flag only, never blocks load.
- Consumes: `TransformResult.rejects`, `LoadStats` via the existing `_load_section`/`load_stats` arg (skipped count available at `load_stats["students"]["skipped"] + load_stats["payments"]["skipped"]`).

**Formulas (spec §5.2, literal):**
- completeness = 1 − (optional null cells) / (3 × valid students); optional cells = `email`, `lop`, `khoa` over `students.valid`; no valid students → `None`.
- validity = (valid_students + valid_payments) / (input_students + input_payments); total input 0 → `None`.
- uniqueness = 1 − (#rejects `DUPLICATE` across both results) / total input.
- consistency = 1 − (#rejects `ORPHAN_STUDENT` + load skipped total) / total input.
- timeliness = 1 − (#rejects `FUTURE_DATE`) / total input. **Assumption:** the "stale vs config threshold" half of timeliness is represented by load `skipped` (already in consistency); no extra age-threshold config is invented — documented in the docstring.

Thresholds read from yaml `dq.warn_below` / `dq.fail_below` (None when absent). Flag: value is not None and `< fail_below` → `"fail"`; else `< warn_below` → `"warn"`; else `None`.

- [ ] **Step 1: Write failing tests**

```python
# tests/test_dq_scorecard.py
"""Spec 5.2: five DQ dimensions + details + threshold flags, additive to the report."""
from __future__ import annotations

import json
from datetime import datetime

from etl.dq import build_dq_report
from etl.models import (
    LoadStats, PaymentCanonical, RejectRecord, StudentCanonical, TransformResult,
)


def _student(ma_sv="SV001", email=None):
    return StudentCanonical(
        ma_sv=ma_sv, ho_ten="A", ngay_sinh=datetime(2004, 3, 15).date(),
        email=email, lop="KTPM1", khoa="CNTT",
        source_updated_at=datetime(2025, 1, 1),
    )


def _reject(code, disposition="REJECTED"):
    return RejectRecord(source="CSV", raw={}, rule_code=code,
                        reason="test", disposition=disposition, row_no=1)


def _result(valid, rejects=(), input_count=None):
    r = TransformResult()
    r.valid = list(valid)
    r.rejects = list(rejects)
    r.input_count = input_count if input_count is not None else len(r.valid) + len(r.rejects)
    r.finalize()
    return r


def test_dimensions_present_and_formulas():
    students = _result([_student("SV001"), _student("SV002", email=None)],
                       [_reject("DUPLICATE", "SUPERSEDED")])
    payments = _result([], [_reject("ORPHAN_STUDENT")])
    report = build_dq_report(students, payments, {"students": LoadStats(skipped=3)})
    dims = report["dimensions"]
    assert set(dims) == {"completeness", "validity", "uniqueness",
                         "consistency", "timeliness"}
    # completeness: 1 null email of 6 optional cells -> 5/6
    assert dims["completeness"] == round(5 / 6, 4)
    # validity: 2 valid of 4 input
    assert dims["validity"] == 0.5
    # uniqueness: 1 duplicate of 4 input
    assert dims["uniqueness"] == 0.75
    # consistency: (1 orphan + 3 skipped) / 4
    assert dims["consistency"] == 0.0
    # timeliness: no FUTURE_DATE of 4 input
    assert dims["timeliness"] == 1.0
    assert report["dimension_details"]["uniqueness"] == {"numerator": 1, "denominator": 4}
    json.dumps(report)  # JSON-serializable


def test_empty_input_gives_null_dimensions():
    empty = _result([], [], input_count=0)
    report = build_dq_report(empty, empty, {})
    assert report["dimensions"]["validity"] is None
    assert report["dimensions"]["completeness"] is None
    json.dumps(report)


def test_threshold_flags():
    students = _result([_student("SV001")], [_reject("DUPLICATE", "SUPERSEDED")])
    report = build_dq_report(students, _result([], [], input_count=0), {})
    assert report["thresholds"]["warn_below"] is not None
    assert report["flags"]["uniqueness"] == "fail"  # 0.5 < fail_below 0.75
    assert report["flags"]["timeliness"] is None    # 1.0 above warn


def test_existing_keys_unchanged():
    students = _result([_student()])
    report = build_dq_report(students, _result([], [], input_count=0), {})
    for key in ("students", "payments", "reconciliation", "reject_by_code",
                "warnings", "load"):
        assert key in report
```

Threshold test needs the yaml seeded (Task 0) — with `warn_below: 0.90`, `fail_below: 0.75`.

- [ ] **Step 2: Run, verify fail** (missing keys).

- [ ] **Step 3: Implement in `etl/dq.py`** — add `_dq_thresholds()`, `_dimensions_and_details()`, `_flags()`, call them from `build_dq_report`, extend the returned dict. Read yaml exactly like Task A1's `_config_path` helper (duplicate the 8-line helper locally; do not import from extract).

- [ ] **Step 4: Run** `python -m pytest tests/test_dq_scorecard.py -q` → PASS; then `python -m pytest tests -q --ignore=tests/qa` stays green (report shape is additive; QA suite asserts only presence of old keys).

- [ ] **Step 5: Commit** `feat(dq): five-dimension scorecard with threshold flags (5.2)`.

---

## Task B2: dq-trend renderer

**Files:**
- Modify: `etl/dq.py`
- Test: `tests/test_dq_scorecard.py` (append)

**Interfaces:**
- Produces: `render_dq_trend(reports_dir: Path, last: int | None = None) -> str` — globs `run_*/dq_report.json`, sorts by directory mtime ascending, keeps the last N, returns a markdown table:

```markdown
| batch | completeness | validity | uniqueness | consistency | timeliness |
|---|---|---|---|---|---|
| 50c2… | 0.93 | 0.83 | 1.0 | 1.0 | 1.0 |
```

Values rendered `—` when `None`. Files that are unreadable or lack `dimensions` are skipped silently; no reports → returns `"No dq_report.json found under <dir>"`. The CLI layer (Task C2) prints it.

- [ ] **Step 1: Test** — create `tmp_path/run_a/dq_report.json` and `run_b/dq_report.json` with distinct dimensions; assert both rows present in order and `last=1` keeps only the newer; assert a corrupt json file is skipped and a missing dir returns the "No … found" line.

- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement** (`json`, `Path`, sorting by `path.stat().st_mtime`).
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dq): dq-trend markdown renderer (5.2)`.

---

## Task C1: Chaos flags

**Files:**
- Modify: `etl/pipeline.py`, `etl/__main__.py`
- Create: `data/chaos/bad_header.csv`
- Test: `tests/test_chaos.py`

**Interfaces:**
- Produces: `run(settings: Settings | None = None, dry_run: bool = False, chaos: str | None = None) -> int`, `CHAOS_MODES = ("target_down", "source_down", "bad_header", "mid_load")`.
- Consumes: everything `run` already uses; CLI passes `args.chaos`.

**Behavior per mode (spec §5.3), all guarded by `if chaos:` so the normal path is untouched:**

- `source_down` — before `extract_payments`, build `chaos_settings = dataclasses.replace(resolved, db=dataclasses.replace(resolved.db, source_db="payment_db_chaos_missing"))` and call `extract_payments(batch_id, chaos_settings)`. Real `Unknown database` → `ExtractError DB_UNAVAILABLE`; target (`edu_dw`) untouched, so the batch row exists and ends `FAILED`. **Assumption:** the spec says "wrong port", but `DbSettings` shares one host/port for source and target, so a bad port would also kill the batch row write; an unknown source schema is the faithful equivalent.
- Rejects lookup uses the real `etl_reject` column names: `raw_record` (TEXT), `row_no`, `rule_code`, `reason`, `disposition`, `source`, `batch_id`.
- `bad_header` — call `extract_students(batch_id, dataclasses.replace(resolved, paths=dataclasses.replace(resolved.paths, student_csv=PROJECT_ROOT/"data/chaos/bad_header.csv")))`. Fixture: header `ma_sv,ten_sai,ngay_sinh,email,lop,khoa,updated_at` + one data row. Real `INVALID_HEADER` → batch `FAILED`, zero staging rows.
- `target_down` — **Assumption:** simulated at the load boundary (same shared-port reason): after transform + `load_rejects` (so rejects demonstrably survive), `raise LoadError("DB_UNAVAILABLE: chaos target_down (simulated outage at load boundary)")` before opening the dim/fact transaction. Batch `FAILED`, dim/fact counts unchanged, transform rejects already durable. (True port-down behavior is covered by the existing T09 test: no batch row is even possible.)
- `mid_load` — inside the existing transaction block, after `load_students` succeeds and before `load_payments`: `raise LoadError("chaos mid_load: injected failure after students, before payments")`. Both tables roll back; batch `FAILED`.
- Chaos mode is logged at start (`logger.info("Chaos scenario: %s", chaos)`) and included in `counts.json` as `"chaos": chaos` on success; on the failure path, after `finish_batch(FAILED)`, write `counts.json` with `{"chaos": chaos, "status": "FAILED"}` so the artifact exists for the harness.
- CLI: `run_parser.add_argument("--chaos", choices=CHAOS_MODES, default=None)`.

- [ ] **Step 1: Tests** (`tests/test_chaos.py`, all `@pytest.mark.integration`, unique batch attribution via `monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: fixed_uuid)` — same technique as tests/qa after this phase):

```python
import uuid

import etl.pipeline as pipeline
from etl.batch import get_batch

def _counts(connection):
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS n FROM dim_sinh_vien")
        dim = cursor.fetchone()["n"]
        cursor.execute("SELECT COUNT(*) AS n FROM fact_thanh_toan")
        fact = cursor.fetchone()["n"]
    return dim, fact

@pytest.mark.integration
@pytest.mark.parametrize("mode", ["target_down", "source_down", "bad_header", "mid_load"])
def test_chaos_mode_marks_failed_and_preserves_counts(db, settings, mode, monkeypatch):
    before = _counts(db)
    fixed = uuid.UUID("11111111-1111-4111-8111-111111111111")
    monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: fixed)
    assert pipeline.run(settings, chaos=mode) == 1
    batch = get_batch(str(fixed), settings)
    assert batch["status"] == "FAILED"
    assert _counts(db) == before  # both dim and fact unchanged
    # bad_header inserts nothing; other modes insert staging rows only —
    # the spec asserts dim/fact counts.
```

The `db` fixture: follow the existing pattern in `tests/test_idempotency.py` (a `pymysql` connection to `edu_dw` from `load_settings()`).

Plus: `test_normal_run_unaffected` — `pipeline.run(settings)` with no chaos writes `"chaos"` nowhere / behaves as before (exit 0); `test_counts_json_records_chaos` — after a target_down run, `artifacts/run_<fixed>/counts.json` exists and contains `"chaos": "target_down"`. Cleanup: delete own `etl_batch`/`etl_reject`/`stg_*` rows and artifacts dir in teardown, like existing integration tests.

- [ ] **Step 2: Run, verify fail** (`unexpected keyword argument 'chaos'`).
- [ ] **Step 3: Implement** as above.
- [ ] **Step 4: Run** `python -m pytest tests/test_chaos.py -q` → PASS; then `python -m pytest tests -q --ignore=tests/qa` green.
- [ ] **Step 5: Commit** `feat(pipeline): deterministic chaos flags with guarded branch (5.3)`.

---

## Task C2: Lineage trace + CLI wiring (trace, dq-trend)

**Files:**
- Create: `etl/trace.py`
- Modify: `etl/__main__.py`
- Test: `tests/test_trace.py`

**Interfaces:**
- Produces:
  - `trace_student(ma_sv: str, settings: Settings | None = None) -> dict`
  - `trace_payment(ma_giao_dich: str, settings: Settings | None = None) -> dict`
  - `render_trace_text(result: dict) -> str`, `render_trace_json(result: dict) -> str`
- Result dict (fixed schema, used by `--json` and tests):

```python
{
  "key": "SV005",                # normalized key
  "type": "student" | "payment",
  "found": bool,                 # any staging/reject/target hit OR batch mention
  "staging": [{"batch_id": str, "row_no": int, "raw": dict}, ...],
  "rejects": [{"batch_id": str, "rule_code": str, "disposition": str,
               "row_no": int|None, "reason": str}, ...],
  "target": {"table": "dim_sinh_vien"|"fact_thanh_toan",
             "row": {...}|None, "batch": {"status": ..., "run_mode": ...,
             "started_at": ..., "finished_at": ...}|None},
}
```

**Behavior:** normalize the input key with `etl.rules.normalize_student_id` / `normalize_payment_id` — `RuleError` propagates as a clean CLI error (exit 1). One `target_connection` (edu_dw, read-only SELECTs). Staging scan: `SELECT batch_id, row_no, ma_sv_raw, ... FROM stg_sinh_vien` (all batches), normalize each raw value in Python, keep matches (record `raw` = the row's raw columns). Rejects: `SELECT batch_id, row_no, rule_code, disposition, reason, raw_json FROM etl_reject` — normalize the key candidates inside `raw_json` (`ma_sv_raw` / `ma_giao_dich_raw`, falling back to any string value) and match. Target: lookup dim/fact by natural key; join `etl_batch` on `etl_batch_id` when a row exists. `found = bool(staging or rejects or target row)`. Text output: one line per staging hit (batch, row_no), one per reject (code, disposition), one for target row + batch (status, run_mode, timestamps), or `"không tìm thấy <key>"`.

CLI in `__main__.py`:

```python
trace_parser = subparsers.add_parser("trace", help="Trace one record across batches")
group = trace_parser.add_mutually_exclusive_group(required=True)
group.add_argument("--ma-sv", dest="ma_sv")
group.add_argument("--ma-giao-dich", dest="ma_giao_dich")
trace_parser.add_argument("--json", action="store_true")
trace_parser.add_argument("--config", default=None)

trend_parser = subparsers.add_parser("dq-trend", help="Markdown DQ table across batches")
trend_parser.add_argument("--last", type=int, default=None)
trend_parser.add_argument("--config", default=None)
```

`main()`: trace → `result = trace_student(...) if args.ma_sv else trace_payment(...)`; print `render_trace_json` / `render_trace_text`; return `0 if result["found"] else 1`. dq-trend → `settings = load_settings(args.config); print(render_dq_trend(settings.paths.artifacts_dir, args.last)); return 0`.

- [ ] **Step 1: Tests** — unit: renderers on synthetic dicts (text contains key lines; json round-trips and has exactly the top-level keys above). Integration: insert 2 staging rows for a `trace-<uuid>`-style batch (one canonical `SV101`), one reject row (`DUPLICATE` naming kept row), one dim row after a real load… simplest: insert dim row directly via SQL with `etl_batch_id` pointing to a batch the test creates; assert chain contents, `found` True for known key, False for `SV999`; read-only check: `SELECT COUNT(*)` of the five tables before/after a trace is identical (Review Focus #2).
- [ ] **Step 2: Run, verify fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `python -m pytest tests/test_trace.py -q` → PASS; manual smoke `python -m etl trace --ma-sv SV005` and `--ma-giao-dich GD000005` against the live DB, plus `--json`; `python -m etl dq-trend --last 5`.
- [ ] **Step 5: Commit** `feat(trace): read-only lineage trace + dq-trend CLI (5.1, 5.2)`.

---

## Task C3: Acceptance harness

**Files:**
- Create: `scripts/acceptance.py`
- Test: `tests/test_acceptance_dryrun.py` (small; the harness itself is validated by running it)

**Interfaces:**
- CLI: `python scripts/acceptance.py [--dry-run] [--reset] [--config PATH]`
- Produces: `docs/evidence/acceptance-report.md`, `docs/evidence/report-tables.md`; exit 0 only when every mandatory scenario PASS (SKIP listed separately, not PASS).

**T01–T12 mapping (harness rows):**

| Code | Scenario | Source of truth |
|---|---|---|
| T01 | Full pytest suite green | `pytest -q` exit code |
| T02 | DB pre-state recorded (dim/fact counts) | SQL before anything |
| T03 | Clean run 1 loads rows (inserted>0 unless DB pre-loaded) | `counts.json` + SQL |
| T04 | Run 2 idempotent: `inserted=0`, totals unchanged | `counts.json` + SQL |
| T05 | Chaos `target_down`: exit 1, batch FAILED, counts unchanged | exit code + SQL |
| T06 | Chaos `bad_header`: exit 1, batch FAILED `INVALID_HEADER`, staging unchanged | exit code + SQL |
| T07 | Chaos `mid_load`: exit 1, batch FAILED, counts unchanged | exit code + SQL |
| T08 | `trace --ma-sv SV005` exit 0 and mentions the key | stdout + exit code |
| T09 | `trace --ma-giao-dich GD000005` exit 0 | stdout + exit code |
| T10 | `dq_report.json` of run 1 has 5 dimensions + details | artifact JSON |
| T11 | `dq-trend --last 5` prints a markdown table with ≥2 rows | stdout |
| T12 | Schema drift tests pass (`tests/test_schema_drift.py`) | pytest exit code |

**Steps in code:** (1) `--dry-run` → print the plan table and the `--reset` warning, no DB, no subprocess, no writes, exit 0. (2) `--reset` only if flag: run `docker compose down -v` + `up -d --wait` (subprocess, cwd repo root). (3) pytest. (4) pre-state SQL via PyMySQL using `etl.config.load_settings`. (5) run1/run2/chaos as subprocesses `[sys.executable, "-m", "etl", "run", ...]`, capturing exit codes; identify each run's batch id from the newest `etl_batch` row created after the run started (SQL `started_at >= t0`), never from log text. (6) trace + dq-trend subprocesses. (7) write both markdown files with real values; mismatch → FAIL row. (8) exit 0 iff all T01–T12 PASS.

- [ ] **Step 1: Dry-run test** — subprocess call `[sys.executable, "scripts/acceptance.py", "--dry-run"]` → exit 0, stdout contains `T01`..`T12`, and no files under `docs/evidence/` were created (check dir mtime / pre-listed files).
- [ ] **Step 2: Implement.**
- [ ] **Step 3: Run** `--dry-run` manually; then a full run at merge time (Task PM1 — that run *is* the deliverable evidence; expect T03 PASS with the already-loaded DB noted as `inserted=0` pre-state, T04 PASS).
- [ ] **Step 4: Commit** `feat(acceptance): one-command evidence harness (5.5)`.

---

## Task C4: Docs pack

**Files:**
- Modify: `docs/decision-log.md` (ADRs), `README.md` (Auditable ETL section)
- Create: `docs/architecture.md`

**Content:**
- `docs/architecture.md`: Mermaid flowchart (extract → staging → transform → rejects/load → dim/fact → artifacts), ERD for the 6 tables, sequence diagram for the two-run idempotency proof. Reuse in the report.
- `docs/decision-log.md`: add under section 5 — **D17** `INVALID_SCHEMA` (fatal drift, why fatal, scope), **D18** trace read-only + JSON schema frozen for tests, **D19** chaos guard (isolated branch, target_down simulated at load boundary because of shared port), **D20** DQ thresholds warn-only, no load blocking.
- `README.md`: new "Auditable ETL" section: the three demo commands (`trace`, `run --chaos target_down`, `scripts/acceptance.py`), one paragraph each, exit codes.

- [ ] **Step 1: Write docs** (no tests; reviewed by the merge gate).
- [ ] **Step 2: Commit** `docs: auditable-etl architecture, ADRs, README section (5.6)`.

---

## Task PM1: Merge + final acceptance

**Steps:**

- [ ] Merge order `feat/A-drift` → `dev`, then `feat/B-scorecard`, then `feat/C-audit`; after each merge run `python -m pytest tests -q`.
- [ ] Run `python scripts/acceptance.py` once on merged dev; inspect both evidence files; every number must match SQL/artifacts of that run.
- [ ] Optional final clean demo (only on owner's word): `python scripts/acceptance.py --reset`.
- [ ] Update items, report to owner with evidence paths and any FAIL/SKIP rows.

---

## Worker dispatch mapping (Orca)

| Worker | Tasks | Branch | Files owned | Forbidden |
|---|---|---|---|---|
| A (drift) | Task A1 | `feat/A-drift` from `dev` | `etl/extract.py`, `tests/test_schema_drift.py` | everything else |
| B (scorecard) | B1, B2 | `feat/B-scorecard` from `dev` | `etl/dq.py`, `tests/test_dq_scorecard.py` | `etl/__main__.py` (C wires the CLI) |
| C (audit) | C1–C4 | `feat/C-audit` from `dev` | `etl/pipeline.py`, `etl/trace.py`, `etl/__main__.py`, `tests/test_chaos.py`, `tests/test_trace.py`, `tests/test_acceptance_dryrun.py`, `data/chaos/bad_header.csv`, `scripts/acceptance.py`, `docs/decision-log.md`, `docs/architecture.md`, `README.md` | A/B files |
| PM | Task 0, PM1 | `dev` | `config/etl.yaml`, `docs/contracts.md` §9 | — |

All three branches touch disjoint files; `config/etl.yaml` and `docs/contracts.md` are PM-seeded before dispatch so no worker edits them. Shared MySQL: workers must not reset volumes; unique batch prefixes; the QA suite (`tests/qa`) must stay green after every merge.
