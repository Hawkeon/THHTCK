# Acceptance report — Auditable ETL (phase 2 C)

- Generated: 2026-12-01 16:02:16
- Exit code: 0
- MySQL: 127.0.0.1:3306 (shared instance)
- DB pre-state: dim_sinh_vien=51, fact_thanh_toan=47, stg_sinh_vien=8580, stg_thanh_toan=8580, etl_reject=13355
- Run artifacts (temporary, this harness invocation): `C:\Users\Admin\AppData\Local\Temp\etl_acceptance_oqg3jc2r\artifacts`
- Summary: 12 PASS, 0 FAIL, 0 SKIP

Exit code 0 means every mandatory row passed; SKIP rows are not counted as PASS.

| Code | Scenario | Result | Evidence | Command |
|---|---|---|---|---|
| T01 | Full pytest suite green | PASS | 296 passed in 27.82s | `python -m pytest tests -q` |
| T02 | DB pre-state recorded (dim/fact counts) | PASS | dim=51 fact=47 stg_sv=8580 stg_tt=8580 rejects=13355 | `SELECT COUNT(*)` |
| T03 | Clean run 1 loads rows | PASS | exit=0 batch=9b3bd50b-ef51-48e5-93f0-b094bd9b5575 status=SUCCESS inserted=0 updated=0 skipped=98; DB pre-loaded, inserted=0 expected | `python -m etl run` |
| T04 | Run 2 idempotent (inserted=0, totals unchanged) | PASS | exit=0 batch=ef64db98-3517-4bf4-9270-8401d6278a8a status=SUCCESS inserted=0 updated=0 skipped=98; inserted_run2=0; dim 51->51, fact 47->47 | `python -m etl run` |
| T05 | Chaos target_down fails cleanly | PASS | exit=1 batch=8fe66d43-097c-4ea1-b5cc-1085cd5d5a47 status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=target_down | `python -m etl run --chaos target_down` |
| T06 | Chaos bad_header fails cleanly | PASS | exit=1 batch=6208149b-1bbd-4573-94d5-85ccb9a8abba status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=bad_header; error=INVALID_HEADER: expected ['ma_sv', 'ho_ten', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at'], got ['ma_sv', 'ten_sai', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at']; stg_sinh_vien 8760->8760 | `python -m etl run --chaos bad_header` |
| T07 | Chaos mid_load fails cleanly | PASS | exit=1 batch=524a22e0-05cf-4c96-b959-7e3c3ac7ff8e status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=mid_load | `python -m etl run --chaos mid_load` |
| T08 | trace --ma-sv SV005 | PASS | exit=0 lines=509 first=Trace student SV005 | `python -m etl trace --ma-sv SV005` |
| T09 | trace --ma-giao-dich GD000005 | PASS | exit=0 lines=251 first=Trace payment GD000005 | `python -m etl trace --ma-giao-dich GD000005` |
| T10 | Run 1 dq_report has 5 dimensions + details | PASS | dimensions=['completeness', 'consistency', 'timeliness', 'uniqueness', 'validity'] details=['completeness', 'consistency', 'timeliness', 'uniqueness', 'validity'] | `read artifacts dq_report.json` |
| T11 | dq-trend --last 5 prints >=2 rows | PASS | exit=0 table_rows=2 | `python -m etl dq-trend --last 5` |
| T12 | Schema drift tests pass | PASS | 7 passed in 0.18s | `python -m pytest tests/test_schema_drift.py` |

## Artifact reconciliation

Run 1 batch `9b3bd50b-ef51-48e5-93f0-b094bd9b5575`:

| Check | Value |
|---|---|
| `etl_batch.rejected` (transform + load-time stale) | 120 |
| transform rejects (`counts.json`, stage-scoped) | 22 |
| `etl_reject` rows for the batch | 120 (including 98 `STALE_RECORD`) |
| `rejects.csv` data rows (header excluded) | 120 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 98 |
| consistency / flag | 0.9833 / none |
| batch = etl_reject = rejects.csv data rows | yes |
| etl_reject STALE = dq STALE | yes |

Run 2 (replay) batch `ef64db98-3517-4bf4-9270-8401d6278a8a`:

| Check | Value |
|---|---|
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
