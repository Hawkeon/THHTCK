# Acceptance report — Auditable ETL (phase 2 C)

- Generated: 2026-12-06 15:45:34
- Exit code: 0
- MySQL: 127.0.0.1:3306
- Effective config: C:\Users\Admin\AppData\Local\Temp\etl_acceptance_pwj7w9c3\etl.yaml
- DB pre-state: dim_sinh_vien=0, fact_thanh_toan=0, stg_sinh_vien=0, stg_thanh_toan=0, etl_reject=0
- Run artifacts (persistent, stored locally; Git commit status not asserted): [`docs/evidence/runs/`](runs/) — each batch id in this report links to its own `runs/run_<batch_id>/` directory.
- Summary: 16 PASS, 0 FAIL, 0 SKIP

Exit code 0 means every mandatory row passed; SKIP rows are not counted as PASS.

| Code | Scenario | Result | Evidence | Command |
|---|---|---|---|---|
| T16 | Runtime configuration reaches the specified test instance | PASS | {"endpoint": "127.0.0.1:3306", "connections": [{"schema": "payment_db_rpt2", "server_uuid": "8d615fe5-ed3b-11f1-8366-52112fb4b83b", "peer_host": "127.0.0.1", "peer_port": 3306}, {"schema": "edu_dw_rpt2", "server_uuid": "8d615fe5-ed3b-11f1-8366-52112fb4b83b", "peer_host": "127.0.0.1", "peer_port": 3306}]} | `verify actual MySQL sockets and schemas` |
| T01 | Full pytest suite green | PASS | 482 passed, 1 skipped in 105.44s (0:01:45) | `python -m pytest tests -q` |
| T02 | DB pre-state recorded (dim/fact counts) | PASS | dim=0 fact=0 stg_sv=0 stg_tt=0 rejects=0 | `SELECT COUNT(*)` |
| T03 | Clean run 1 loads rows | PASS | exit=0 batch=60ee5eb3-0c52-4327-922a-812c74fb6f5b status=SUCCESS inserted=98 updated=0 skipped=0 | `python -m etl run` |
| T04 | Run 2 idempotent (inserted=0, totals unchanged) | PASS | exit=0 batch=ccfc0996-c720-4aa2-b126-b5c87ac29ceb status=SUCCESS inserted=0 updated=0 skipped=98; inserted_run2=0; dim 51->51, fact 47->47 | `python -m etl run` |
| T13 | Both FULL runs reconcile counts and reject contents | PASS | run 1: PASS; run 2: PASS | `compare FULL-run artifacts with audit rows` |
| T14 | Both FULL runs reconcile load-time stale audit | PASS | run 1: PASS; run 2: PASS | `compare FULL-run artifacts with audit rows` |
| T15 | Both FULL runs have valid artifacts bound to their audit batch | PASS | run 1: PASS; run 2: PASS | `compare FULL-run artifacts with audit rows` |
| T05 | Chaos target_down fails cleanly | PASS | exit=1 batch=ae4d9784-f892-47b1-832b-7277732deec6 status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=target_down | `python -m etl run --chaos target_down` |
| T06 | Chaos bad_header fails cleanly | PASS | exit=1 batch=89518343-33ff-44e9-8e13-388fcd6e8066 status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=bad_header; error=INVALID_HEADER: expected ['ma_sv', 'ho_ten', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at'], got ['ma_sv', 'ten_sai', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at']; stg_sinh_vien 180->180 | `python -m etl run --chaos bad_header` |
| T07 | Chaos mid_load fails cleanly | PASS | exit=1 batch=f1486c78-a02b-4ff9-898f-627ac1971747 status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=mid_load | `python -m etl run --chaos mid_load` |
| T08 | trace --ma-sv SV005 | PASS | exit=0 lines=11 first=Trace student SV005 | `python -m etl trace --ma-sv SV005` |
| T09 | trace --ma-giao-dich GD000005 | PASS | exit=0 lines=6 first=Trace payment GD000005 | `python -m etl trace --ma-giao-dich GD000005` |
| T10 | Run 1 dq_report has 5 dimensions + details | PASS | dimensions=['completeness', 'consistency', 'timeliness', 'uniqueness', 'validity'] details=['completeness', 'consistency', 'timeliness', 'uniqueness', 'validity'] | `read artifacts dq_report.json` |
| T11 | dq-trend --last 5 lists current run 1 + run 2 batch ids | PASS | exit=0 table_rows=5 run1=60ee5eb3-0c52-4327-922a-812c74fb6f5b present=yes; run2=ccfc0996-c720-4aa2-b126-b5c87ac29ceb present=yes | `python -m etl dq-trend --last 5` |
| T12 | Schema drift tests pass | PASS | 7 passed in 0.31s | `python -m pytest tests/test_schema_drift.py` |

## Artifact reconciliation

Run 1 batch `60ee5eb3-0c52-4327-922a-812c74fb6f5b` ([artifact files](runs/run_60ee5eb3-0c52-4327-922a-812c74fb6f5b/)):

| Check | Value |
|---|---|
| Artifact directory | [`runs/run_60ee5eb3-0c52-4327-922a-812c74fb6f5b/`](runs/run_60ee5eb3-0c52-4327-922a-812c74fb6f5b/) |
| `etl_batch.rejected` (transform + load-time stale) | 22 |
| transform rejects (`counts.json`, stage-scoped) | 22 |
| `etl_reject` rows for the batch | 22 (including 0 `STALE_RECORD`) |
| `rejects.csv` data rows (header excluded) | 22 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 0 |
| consistency / flag | 0.9833 / none |
| batch = etl_reject = rejects.csv data rows | yes |
| etl_reject STALE = dq STALE | yes |

Run 2 (replay) batch `ccfc0996-c720-4aa2-b126-b5c87ac29ceb` ([artifact files](runs/run_ccfc0996-c720-4aa2-b126-b5c87ac29ceb/)):

| Check | Value |
|---|---|
| Artifact directory | [`runs/run_ccfc0996-c720-4aa2-b126-b5c87ac29ceb/`](runs/run_ccfc0996-c720-4aa2-b126-b5c87ac29ceb/) |
| `etl_batch.rejected` (transform + load-time stale) | 120 |
| transform rejects (`counts.json`, stage-scoped) | 22 |
| `etl_reject` rows for the batch | 120 (including 98 `STALE_RECORD`) |
| `rejects.csv` data rows (header excluded) | 120 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 98 |
| consistency / flag | 0.9833 / none |
| batch = etl_reject = rejects.csv data rows | yes |
| etl_reject STALE = dq STALE | yes |

Load-time `STALE_RECORD` rows are written on their own autocommit connection and re-read after the load transaction commits, so `etl_batch.rejected`, `etl_reject` and `rejects.csv` include them; `counts.json` keeps stage-scoped transform counts (contracts §11).

## Feature coverage

- T10/T11 are run when `etl/dq.py` provides the scorecard and `render_dq_trend`; otherwise they report SKIP.
- T12 is run when `tests/test_schema_drift.py` is present; otherwise it reports SKIP.
- SKIP rows never count as PASS and are not mandatory.
