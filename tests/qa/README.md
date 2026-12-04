# QA — contract-first test suite

Independent tests for the ETL contracts, originally written **before** streams
A/B/C landed. Every assertion comes from the specification only:

- `docs/contracts.md` — primary source of truth (sections cited per test)
- `NEN_CHUNG.md` §5 — contract summary
- `GIAO_VIEC_A.md` / `GIAO_VIEC_B.md` / `GIAO_VIEC_C.md` — acceptance criteria
- `sql/warehouse/01_schema.sql` — target DDL
- `README.md` §8 — data conventions

No test imports private helpers or inspects implementation internals. Tests
assert on public return values and on database state read after the call.

> **Status: green on merged `dev`.** 69 collected, 69 passed. The original
> stub baseline was 67 failed / 2 passed; the failures were expected
> `NotImplementedError`s until streams A/B/C merged.

## How to run

```powershell
# dedicated test instance, credentials and both schemas already configured
$env:ETL_TEST_ISOLATED = "1"
# whole QA suite
python -m pytest tests/qa -q

# collection only
python -m pytest tests/qa --collect-only -q

# only the pure rule/DQ tests (no DB needed)
python -m pytest tests/qa -q -m "not integration"
```

Integration tests require an exclusively owned test MySQL instance; configure
host, port and credentials through the environment and set `ETL_TEST_ISOLATED=1`.
The root fixture locks and snapshots both schemas, then restores their data
after each DB test, including existing values and audit lineage. Do not point
this suite at the demo database. Pure tests have a connection tripwire. See
README §7.7 for the commands and ownership requirement.

Unit-style MySQL tests create a unique batch id with the `qa-` prefix
(`qa-` + 32 hex chars = 35 chars, because `etl_batch.batch_id` is `CHAR(36)`)
and delete only the rows they created in teardown: staging rows for that batch,
`etl_reject`/`etl_batch` rows for that batch, and `dim_sinh_vien` /
`fact_thanh_toan` rows whose business keys were derived from that batch id.

Pipeline tests do not guess their batch id from a timestamp window. They
monkeypatch `etl.pipeline.uuid.uuid4` (`tests/qa/conftest.py:patch_pipeline_batch_ids`)
to a fixed UUID per run, assert on exactly that `etl_batch` row, and clean up by
the same id. Their dim/fact cleanup deletes rows attributed to those batch ids
only when the business key did not exist before the test, so shared seed data
updated by an idempotent run survives. `artifacts/run_<batch_id>` directories
are removed too. The outer isolation fixture also restores pre-existing rows
modified by those helpers, so cleanup cannot leak changes into another test.

## Test inventory

| File | Tests | Covers |
|---|---|---|
| `test_contract_extract.py` | 10 | `extract_students` / `extract_payments`: staging columns §4, return counts, raw values untouched, `INVALID_HEADER`, empty file, BOM, wrong delimiter, `INVALID_ENCODING`, missing file, landing files §11, source DB down (`DB_UNAVAILABLE`, no hang) |
| `test_contract_rules.py` | 35 | Every rule in §10.1 and every rule-level reject code: `normalize_student_id`, `normalize_payment_id`, `parse_date`, `normalize_money`, `normalize_email` (warning → `None`), `normalize_name`, `normalize_semester`, `normalize_status` |
| `test_contract_transform.py` | 11 | `TransformResult` invariant/`finalize`, dedup §10.2 (newest wins, tie → higher `row_no`), null `updated_at` → `MISSING_REQUIRED_FIELD` (§10.5), `ORPHAN_STUDENT`, `FUTURE_DATE`, balanced counts, determinism, `build_dq_report`, `rejects_to_rows` |
| `test_contract_load.py` | 10 | Insert / identical rerun / newer update / stale + equal skip, null-vs-null skip, payment without student → `LoadError`, fact→dim FK, reject survives rollback, `get_existing_student_ids` |
| `test_contract_pipeline.py` | 3 | `run()` twice (second `inserted=0`, second batch writes no dim/fact rows), injected `LoadError` → batch `FAILED` + rollback, unexpected error → batch `FAILED` row, statuses restricted to RUNNING/SUCCESS/FAILED; batch ids pinned per test |

### Reject-code coverage (`docs/contracts.md` §9)

| Code | Level | Triggering test |
|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | `test_contract_transform.py::test_missing_required_ma_sv_is_rejected`, `::test_null_updated_at_is_missing_required_field` |
| `INVALID_STUDENT_ID` | Reject | `test_contract_rules.py::test_normalize_student_id_rejects_invalid_values` |
| `INVALID_PAYMENT_ID` | Reject | `test_contract_rules.py::test_normalize_payment_id_rejects_invalid_values` |
| `INVALID_DATE` | Reject | `test_contract_rules.py::test_parse_date_rejects_invalid_values` |
| `FUTURE_DATE` | Reject | `test_contract_transform.py::test_future_payment_date_is_rejected` |
| `INVALID_AMOUNT` | Reject | `test_contract_rules.py::test_normalize_money_rejects_invalid_values` |
| `INVALID_SEMESTER` | Reject | `test_contract_rules.py::test_normalize_semester_rejects_invalid_values` |
| `INVALID_STATUS` | Reject | `test_contract_rules.py::test_normalize_status_rejects_unknown_value` |
| `INVALID_EMAIL` | Warning | `test_contract_rules.py::test_normalize_email_invalid_returns_none_warning` |
| `DUPLICATE` | Superseded | `test_contract_transform.py::test_dedup_keeps_newest_source_updated_at` (+ tie case) |
| `STALE_RECORD` | Skipped | `test_contract_load.py::test_stale_incoming_is_skipped_and_logged` |
| `ORPHAN_STUDENT` | Reject | `test_contract_transform.py::test_payment_for_unknown_student_is_orphan` |
| `INVALID_HEADER` | Fatal | `test_contract_extract.py::test_extract_students_wrong_header_raises_and_inserts_nothing` |
| `INVALID_ENCODING` | Fatal | `test_contract_extract.py::test_extract_students_unreadable_encoding_is_fatal` (+ missing CSV) |
| `DB_UNAVAILABLE` | Fatal | `test_contract_extract.py::test_extract_payments_source_down_fails_fast` |
| `UNKNOWN_ERROR` | Fatal | `test_contract_pipeline.py::test_unexpected_error_still_records_failed_batch` |

### Work-order DoD mapping

- **A** — `test_contract_extract.py` covers A07 (header, empty, BOM, delimiter,
  DB down, happy path), A DoD bullets for raw staging rows, no partial insert on
  bad header, clear DB-down error without hanging, and landing files.
- **B** — `test_contract_rules.py` covers B08 (30+ cases, every rule and
  rule-level reject code); `test_contract_transform.py` covers B09 (dedup,
  orphan, missing field, duplicate) and the DoD bullets
  `input_count = valid_count + reject_count` and deterministic dedup.
- **C** — `test_contract_load.py` covers C06 (insert/update/skip, stale, FK,
  reject); `test_contract_pipeline.py` covers C07 (second run `inserted=0`,
  totals unchanged) and C08 (patched load error → `FAILED` + rollback), plus the
  lifecycle rule that a batch row exists for every run.

## Assumptions and ambiguities

Each item is checked against the merged implementation (streams A/B/C) and
tagged **RESOLVED** (with how) or **OPEN** (with why it stays open). Items
marked **conflict** are places where the documents disagreed.

- **A-01 — batch id length. RESOLVED.** The task suggested `qa-<uuid>`, but
  `etl_batch.batch_id` is `CHAR(36)` and `qa-<uuid>` is 39 chars. The pipeline
  emits a standard 36-char UUID; test-owned ids use `qa-` + 32 hex (35 chars).
  Both fit the column.
- **A-02 — `updated_at` required vs null tie-break (conflict). RESOLVED in
  favour of §10.5.** `updated_at` is a required CSV field, so a null value is
  rejected with `MISSING_REQUIRED_FIELD` before dedup runs. The implementation
  checks `_STUDENT_REQUIRED`/`_PAYMENT_REQUIRED` first, and
  `test_null_updated_at_is_missing_required_field` now asserts two rejects and
  zero valid rows. The §10.2 null tie-break clause remains defensive
  documentation for an unreachable state; the dedup code still implements it.
- **A-03 — `FUTURE_DATE` scope. RESOLVED.** The implementation applies
  `ensure_not_future` to both `ngay_sinh` and `ngay_thanh_toan`; the test
  covers the payment date, and the birth-date path needs no separate test.
- **A-04 — empty `ma_sv` has two codes by layer. RESOLVED.** At the rule layer
  `normalize_student_id("")` raises `INVALID_STUDENT_ID`; at the transform
  layer the required-field check runs first and yields
  `MISSING_REQUIRED_FIELD`. Both tests pass against the merged code.
- **A-05 — `rejects_to_rows` keys. RESOLVED.** The implementation returns
  `source`, `row_no`, `rule_code`, `reason`, `disposition`, `raw`; the test
  asserts the fields the contract named plus JSON serializability.
- **A-06 — unreadable encoding. RESOLVED.** `extract_students` wraps
  `UnicodeDecodeError` in `ExtractError("INVALID_ENCODING: ...")`; no raw
  decode error leaks.
- **A-07 — missing CSV path. RESOLVED.** An unreadable path is wrapped as
  `ExtractError` with the same `INVALID_ENCODING` marker.
- **A-08 — empty file / wrong delimiter codes. RESOLVED.** The implementation
  reports `INVALID_HEADER` for both; the tests stay deliberately looser and
  require only an `ExtractError` plus zero inserted rows.
- **A-09 — DB-down exception type. RESOLVED.** `extract_payments` translates
  `ConfigError` into `ExtractError("DB_UNAVAILABLE: ...")`; the test still
  accepts either class and enforces the no-hang time bound.
- **A-10 — which `row_no` a superseded reject carries. RESOLVED.** The reject
  carries the superseded row's `row_no`, and the reason reads
  `... kept row_no=N, source_updated_at=...; superseded row_no=M (...)`.
- **A-11 — null-vs-null load. RESOLVED.** `_is_stale` returns True when the
  incoming timestamp is None; the loader counts a skip and writes
  `STALE_RECORD`/`SKIPPED`. (Durability is covered by N-01, now resolved.)
- **A-12 — DQ report shape (conflict). RESOLVED in favour of GIAO_VIEC_B
  step 6.** `build_dq_report` returns `students`, `payments`,
  `reconciliation`, `reject_by_code`, `warnings`, `load` — the B step 6
  contract, not the `counts.json` sketch in §11.
- **A-13 — reconciliation booleans. RESOLVED.** Flags are computed as
  `input == valid + rejected` and are `True` for the fixtures.
- **A-14 — batch row when the target DB is down (conflict). OPEN.** §7 says
  the batch row must exist even when the pipeline fails, but `create_batch`
  itself needs the target DB, so no row can physically exist when the target
  is unreachable. Not asserted at pipeline level; `DB_UNAVAILABLE` is covered
  by the extract test. Resolving it needs a spec or infrastructure change, not
  a test change.
- **A-15 — attributing pipeline runs. RESOLVED.** `run()` still returns only
  `0`/`1`, but tests now pin `uuid.uuid4` through `etl.pipeline` and assert on
  that exact batch id, so neither time windows nor foreign sessions matter.
- **A-16 — payment extract happy path. RESOLVED.** Stream A's source schema is
  present in the merged environment and the test executes without skipping; the
  skip guard stays for fresh environments.
- **A-17 — `normalize_email(None)`. RESOLVED.** The merged rule returns `None`
  for `None` input. It stays unasserted because the contract still does not
  define the behavior; the implementation merely settles it.
- **A-18 — `INVALID_EMAIL` warning channel. RESOLVED.** The transform records
  warnings in `TransformResult.warnings` and the DQ report exposes a
  `warnings` section; the rule test keeps asserting the `None` return.
- **A-19 — CHAR padding. RESOLVED.** Standard UUID batch ids are exactly 36
  chars and `qa-` ids are 35; retrieval never pads, and no test depends on it.

### Implementation discrepancies

- **N-01 — stale rejects can be rolled back. RESOLVED.** `docs/contracts.md` §7
  says rejects are written on a separate/autocommit connection so they survive
  a load rollback. `load_students`/`load_payments` now collect their
  `STALE_RECORD`/`SKIPPED` rejects and persist them through `load_rejects` on
  a connection the load owns, after the dim/fact transaction work, so the rows
  survive a rollback of the caller's transaction (decision D21). The pipeline
  reads them back with `get_stale_rejects` after commit, so
  `etl_batch.rejected`, `etl_reject`, `rejects.csv` and
  `dq_report.reject_by_code` all include them (`counts.json` stays
  stage-scoped). Covered by `tests/test_stale_artifacts.py`.

## Notes

- The suite was written against stubs first (red by design); with streams A/B/C
  merged it runs green unchanged.
- The suite never truncates or drops a table (forbidden by `NEN_CHUNG.md` §6.3)
  and never deletes rows it did not create.
- `tests/qa/conftest.py` is helpers and fixtures only; `pytest_configure`
  registers the `integration` marker there, so `pytest.ini` is untouched.
