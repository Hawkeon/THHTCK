# QA — contract-first test suite

Independent tests for the ETL contracts, written **before** streams A/B/C land.
Every assertion comes from the specification only:

- `docs/contracts.md` — primary source of truth (sections cited per test)
- `NEN_CHUNG.md` §5 — contract summary
- `GIAO_VIEC_A.md` / `GIAO_VIEC_B.md` / `GIAO_VIEC_C.md` — acceptance criteria
- `sql/warehouse/01_schema.sql` — target DDL
- `README.md` §8 — data conventions

No test imports private helpers or inspects implementation internals. Tests
assert on public return values and on database state read after the call.

> **This suite is red by design until streams A/B/C merge into `dev`.**
> On the current stub baseline (`dev` + this branch): 69 collected,
> 67 failed, 2 passed. The two passes are the already-implemented foundation
> pieces (`TransformResult.finalize`, and the fact→dim foreign key in the DDL).

## How to run

```powershell
# whole suite (MySQL-dependent tests skip with a message if the container is down)
python -m pytest tests/qa -q

# collection only
python -m pytest tests/qa --collect-only -q

# only the pure rule/DQ tests (no DB needed)
python -m pytest tests/qa -q -m "not integration"
```

Integration tests assume the shared container `etl_mysql` on `127.0.0.1:3306`
with the documented `etl` user (the values already in `config/etl.yaml` /
`.env` defaults). If either schema is unreachable the test **skips** with an
actionable message; it never hangs. Connection values are read through
`load_settings()`, so this suite hardcodes no credentials.

Every MySQL test creates a unique batch id with the `qa-` prefix
(`qa-` + 32 hex chars = 35 chars, because `etl_batch.batch_id` is `CHAR(36)`)
and deletes only the rows it created in teardown: staging rows for that batch,
`etl_reject`/`etl_batch` rows for that batch, and `dim_sinh_vien` /
`fact_thanh_toan` rows whose business keys were derived from that batch id.
`artifacts/run_<batch_id>` directories created by pipeline tests are removed too.

## Test inventory

| File | Tests | Covers |
|---|---|---|
| `test_contract_extract.py` | 10 | `extract_students` / `extract_payments`: staging columns §4, return counts, raw values untouched, `INVALID_HEADER`, empty file, BOM, wrong delimiter, `INVALID_ENCODING`, missing file, landing files §11, source DB down (`DB_UNAVAILABLE`, no hang) |
| `test_contract_rules.py` | 35 | Every rule in §10.1 and every rule-level reject code: `normalize_student_id`, `normalize_payment_id`, `parse_date`, `normalize_money`, `normalize_email` (warning → `None`), `normalize_name`, `normalize_semester`, `normalize_status` |
| `test_contract_transform.py` | 11 | `TransformResult` invariant/`finalize`, dedup §10.2 (newest wins, tie → higher `row_no`, null → `row_no`), `MISSING_REQUIRED_FIELD`, `ORPHAN_STUDENT`, `FUTURE_DATE`, balanced counts, determinism, `build_dq_report`, `rejects_to_rows` |
| `test_contract_load.py` | 10 | Insert / identical rerun / newer update / stale + equal skip, null-vs-null skip, payment without student → `LoadError`, fact→dim FK, reject survives rollback, `get_existing_student_ids` |
| `test_contract_pipeline.py` | 3 | `run()` twice (second `inserted=0`, dim/fact totals unchanged), injected `LoadError` → batch `FAILED` + rollback, unexpected error → batch `FAILED` row, statuses restricted to RUNNING/SUCCESS/FAILED |

### Reject-code coverage (`docs/contracts.md` §9)

| Code | Level | Triggering test |
|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | `test_contract_transform.py::test_missing_required_ma_sv_is_rejected` |
| `INVALID_STUDENT_ID` | Reject | `test_contract_rules.py::test_normalize_student_id_rejects_invalid_values` |
| `INVALID_PAYMENT_ID` | Reject | `test_contract_rules.py::test_normalize_payment_id_rejects_invalid_values` |
| `INVALID_DATE` | Reject | `test_contract_rules.py::test_parse_date_rejects_invalid_values` |
| `FUTURE_DATE` | Reject | `test_contract_transform.py::test_future_payment_date_is_rejected` |
| `INVALID_AMOUNT` | Reject | `test_contract_rules.py::test_normalize_money_rejects_invalid_values` |
| `INVALID_SEMESTER` | Reject | `test_contract_rules.py::test_normalize_semester_rejects_invalid_values` |
| `INVALID_STATUS` | Reject | `test_contract_rules.py::test_normalize_status_rejects_unknown_value` |
| `INVALID_EMAIL` | Warning | `test_contract_rules.py::test_normalize_email_invalid_returns_none_warning` |
| `DUPLICATE` | Superseded | `test_contract_transform.py::test_dedup_keeps_newest_source_updated_at` (+ tie/null cases) |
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

Places where the specification required a literal reading are recorded here.
Items marked **conflict** are places where the documents disagree with each
other; they are reported, not silently resolved by reading implementation code.

- **A-01 — batch id length.** The task suggested `qa-<uuid>`, but
  `etl_batch.batch_id` is `CHAR(36)` and `qa-<uuid>` is 39 chars. Literal DDL
  wins: the suite uses `qa-` + 32 hex chars (35 chars).
- **A-02 — `updated_at` required vs null `source_updated_at` (conflict).**
  §10.5 lists `updated_at` as a CSV required field, while §10.2 defines a
  tie-break for null `source_updated_at`. The dedup test writes staging rows
  with `updated_at_raw = NULL` and expects them to reach dedup (kept = higher
  `row_no`, reason names it). An implementation that instead rejects these rows
  as `MISSING_REQUIRED_FIELD` will fail that test; the conflict is intentional
  and reported.
- **A-03 — `FUTURE_DATE` scope.** §9 says only "Ngày > hôm nay". The test
  applies it to `ngay_thanh_toan` (the payment business date). A future birth
  date is not tested because the contract does not say whether `FUTURE_DATE`
  covers `ngay_sinh`.
- **A-04 — empty `ma_sv` has two codes by layer.** At the rule layer
  `normalize_student_id("")` must raise `INVALID_STUDENT_ID` (GIAO_VIEC_B
  step 7). At the transform layer an empty required `ma_sv` must become
  `MISSING_REQUIRED_FIELD` (A mock-data table; required check runs before
  normalization in GIAO_VIEC_B step 4). Both tests encode exactly that split.
- **A-05 — `rejects_to_rows` keys.** The contract only says "list of dicts".
  The test asserts JSON serializability and that each dict carries the
  `RejectRecord` fields `rule_code` and `disposition`.
- **A-06 — unreadable encoding.** §9 requires fatal `INVALID_ENCODING`, but
  GIAO_VIEC_A step 5 only says "open with `utf-8-sig`". The test writes invalid
  UTF-8 and expects `ExtractError` whose message contains `INVALID_ENCODING`;
  a leaked `UnicodeDecodeError` fails the test.
- **A-07 — missing CSV path.** Read as "file cannot be read" (§9
  `INVALID_ENCODING`), expected to surface as `ExtractError`.
- **A-08 — empty file / wrong delimiter codes.** GIAO_VIEC_A's A07 table names
  no code for these; the tests require only an `ExtractError` and zero inserted
  rows, matching that table.
- **A-09 — DB-down exception type.** A07 accepts `ConfigError` or
  `ExtractError`; `etl/db.py` raises `ConfigError` and A step 6.5 says
  `ExtractError("DB_UNAVAILABLE: ...")`. The test accepts either and requires
  the `DB_UNAVAILABLE` marker only when the exception is an `ExtractError`,
  plus a 15-second upper bound to prove it does not hang.
- **A-10 — which `row_no` a superseded reject carries.** §10.2 does not say.
  The test expects the reject's `row_no` to be the superseded row and its
  `reason` to name the kept row (`kept row_no=...`, GIAO_VIEC_B B04).
- **A-11 — null-vs-null load.** GIAO_VIEC_C step 3 says both `None` → skip and
  §10.3 says newer-or-equal → skip + `STALE_RECORD`/`SKIPPED`; the test asserts
  both the skip count and the reject row.
- **A-12 — DQ report shape.** `docs/contracts.md` §11 shows `counts.json`;
  GIAO_VIEC_B step 6 shows `dq_report.json` with `reconciliation` and
  `reject_by_code`. The test follows the B step 6 example, which is the
  `build_dq_report` contract.
- **A-13 — reconciliation booleans.** Read as `true` when
  `input == valid + rejected`; the constructed fixtures satisfy that, so the
  test asserts `True`.
- **A-14 — batch row when the target DB is down (conflict).** §7 says "Batch
  row phải tồn tại kể cả khi pipeline lỗi", but `create_batch` itself needs
  the target DB, so no row can exist when the target is unreachable. This
  scenario is not asserted at pipeline level; `DB_UNAVAILABLE` is covered by
  the extract test instead, and C's own DoD only demands a clear error there.
- **A-15 — attributing pipeline runs.** `run()` returns only `0`/`1`, not the
  batch id. The tests capture `etl_batch` rows created after a timestamp taken
  just before the run and use set difference for the second run. Because the
  Docker container is shared with other worktrees, a concurrent pipeline run
  inside the same window can make the "exactly one new batch" assertion fail;
  rerun in isolation if that happens.
- **A-16 — payment extract happy path.** `extract_payments` staging/landing
  assertions skip when `payment_db.thanh_toan` is absent or empty, because the
  QA worktree ships without stream A's source schema. This is an environment
  prerequisite, not a relaxed assertion.
- **A-17 — `normalize_email(None)`.** The signature accepts `str | None`, but
  neither §10.1 nor GIAO_VIEC_B states the expected `None` behavior, so it is
  not asserted.
- **A-18 — `INVALID_EMAIL` warning channel.** The rule function has no warning
  channel; the test asserts only that it returns `None` (contracts §9: keep the
  row, set email NULL). Transform-level DQ warning counting is not asserted
  because no contract field defines it.
- **A-19 — CHAR padding.** `batch_id` is `CHAR(36)`; MySQL strips trailing
  spaces on retrieval, so comparisons use the 35-char value unchanged. No test
  depends on padding.

## Notes

- Tests deliberately fail against `NotImplementedError` stubs; that is the
  point of writing them before the implementation lands.
- The suite never truncates or drops a table (forbidden by `NEN_CHUNG.md` §6.3)
  and never deletes rows it did not create.
- `tests/qa/conftest.py` is helpers and fixtures only; `pytest_configure`
  registers the `integration` marker there, so `pytest.ini` is untouched.
