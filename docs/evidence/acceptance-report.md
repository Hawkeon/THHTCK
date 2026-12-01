# Acceptance report — Auditable ETL (phase 2 C)

- Generated: 2026-12-01 15:19:54
- Exit code: 0
- MySQL: 127.0.0.1:3306 (shared instance)
- DB pre-state: dim_sinh_vien=51, fact_thanh_toan=47, stg_sinh_vien=7140, stg_thanh_toan=7140, etl_reject=10957
- Run artifacts (temporary, this harness invocation): `C:\Users\Admin\AppData\Local\Temp\etl_acceptance_7aiuyvi7\artifacts`
- Summary: 12 PASS, 0 FAIL, 0 SKIP

Exit code 0 means every mandatory row passed; SKIP rows are not counted as PASS.

| Code | Scenario | Result | Evidence | Command |
|---|---|---|---|---|
| T01 | Full pytest suite green | PASS | 296 passed in 23.08s | `python -m pytest tests -q` |
| T02 | DB pre-state recorded (dim/fact counts) | PASS | dim=51 fact=47 stg_sv=7140 stg_tt=7140 rejects=10957 | `SELECT COUNT(*)` |
| T03 | Clean run 1 loads rows | PASS | exit=0 batch=cd4018bb-0dfe-4153-9109-2a3089729432 status=SUCCESS inserted=0 updated=0 skipped=98; DB pre-loaded, inserted=0 expected | `python -m etl run` |
| T04 | Run 2 idempotent (inserted=0, totals unchanged) | PASS | exit=0 batch=e4854de5-d44e-4f74-9657-b59bb3e45022 status=SUCCESS inserted=0 updated=0 skipped=98; inserted_run2=0; dim 51->51, fact 47->47 | `python -m etl run` |
| T05 | Chaos target_down fails cleanly | PASS | exit=1 batch=b31ee096-c3a0-41b6-98c0-024c89adf6ab status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=target_down | `python -m etl run --chaos target_down` |
| T06 | Chaos bad_header fails cleanly | PASS | exit=1 batch=260e1abb-7c66-412b-a613-fa50dc710dab status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=bad_header; error=INVALID_HEADER: expected ['ma_sv', 'ho_ten', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at'], got ['ma_sv', 'ten_sai', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at']; stg_sinh_vien 7320->7320 | `python -m etl run --chaos bad_header` |
| T07 | Chaos mid_load fails cleanly | PASS | exit=1 batch=288d51ba-0a46-46e3-ad1d-6150bf910a3f status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=mid_load | `python -m etl run --chaos mid_load` |
| T08 | trace --ma-sv SV005 | PASS | exit=0 lines=423 first=Trace student SV005 | `python -m etl trace --ma-sv SV005` |
| T09 | trace --ma-giao-dich GD000005 | PASS | exit=0 lines=211 first=Trace payment GD000005 | `python -m etl trace --ma-giao-dich GD000005` |
| T10 | Run 1 dq_report has 5 dimensions + details | PASS | dimensions=['completeness', 'consistency', 'timeliness', 'uniqueness', 'validity'] details=['completeness', 'consistency', 'timeliness', 'uniqueness', 'validity'] | `read artifacts dq_report.json` |
| T11 | dq-trend --last 5 prints >=2 rows | PASS | exit=0 table_rows=2 | `python -m etl dq-trend --last 5` |
| T12 | Schema drift tests pass | PASS | 7 passed in 0.16s | `python -m pytest tests/test_schema_drift.py` |

## Replay artifact reconciliation (post bug-fix audit)

Verified on the recorded replay batch `e4854de5-d44e-4f74-9657-b59bb3e45022` (DB queries plus the artifacts under the temporary run directory):

| Check | Value |
|---|---|
| `etl_batch.rejected` (transform + load-time stale) | 120 |
| transform rejects (`counts.json`: students 9 + payments 13) | 22 |
| `etl_reject` rows for the batch (all `STALE_RECORD`) | 120 (98) |
| `rejects.csv` lines including header | 121 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 98 |
| `dq_report` consistency / flag | 0.9833 / none |
| reconciliation flags | students_ok=True, payments_ok=True |

`etl_batch.rejected`, `etl_reject` and `rejects.csv` agree on every successful batch; `counts.json` keeps its stage-scoped semantics (contracts §11). On the replay, consistency no longer fails: only the 2 `ORPHAN_STUDENT` rejects count against 120 input.

## Streams present

- T10/T11: stream B (`etl/dq.py` dimensions + `render_dq_trend`) is merged; both rows PASS and are mandatory.
- T12: stream A (`tests/test_schema_drift.py`) is merged; the row PASS and is mandatory.
