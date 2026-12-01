# Acceptance report — Auditable ETL (phase 2 C)

- Generated: 2026-12-01 13:50:50
- Exit code: 0
- MySQL: 127.0.0.1:3306 (shared instance)
- DB pre-state: dim_sinh_vien=51, fact_thanh_toan=47, stg_sinh_vien=5220, stg_thanh_toan=5220, etl_reject=7853
- Run artifacts (temporary, this harness invocation): `C:\Users\Admin\AppData\Local\Temp\etl_acceptance_4hu7qqqy\artifacts`
- Summary: 9 PASS, 0 FAIL, 3 SKIP

Exit code 0 means every mandatory row passed; SKIP rows are not counted as PASS.

| Code | Scenario | Result | Evidence | Command |
|---|---|---|---|---|
| T01 | Full pytest suite green | PASS | 267 passed in 20.86s | `python -m pytest tests -q` |
| T02 | DB pre-state recorded (dim/fact counts) | PASS | dim=51 fact=47 stg_sv=5220 stg_tt=5220 rejects=7853 | `SELECT COUNT(*)` |
| T03 | Clean run 1 loads rows | PASS | exit=0 batch=40a0054d-f470-4d0d-979a-8ef0fa40ea33 status=SUCCESS inserted=0 updated=0 skipped=98; DB pre-loaded, inserted=0 expected | `python -m etl run` |
| T04 | Run 2 idempotent (inserted=0, totals unchanged) | PASS | exit=0 batch=ca561a5b-02d2-4cc7-94d4-f652df85e401 status=SUCCESS inserted=0 updated=0 skipped=98; inserted_run2=0; dim 51->51, fact 47->47 | `python -m etl run` |
| T05 | Chaos target_down fails cleanly | PASS | exit=1 batch=445e3273-77d6-4549-ad35-afc3ac9db33c status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=target_down | `python -m etl run --chaos target_down` |
| T06 | Chaos bad_header fails cleanly | PASS | exit=1 batch=182ca8da-2f6e-43bc-be0c-16eab96b2d5f status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=bad_header; error=INVALID_HEADER: expected ['ma_sv', 'ho_ten', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at'], got ['ma_sv', 'ten_sai', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at']; stg_sinh_vien 5400->5400 | `python -m etl run --chaos bad_header` |
| T07 | Chaos mid_load fails cleanly | PASS | exit=1 batch=99d2982f-2e74-4ede-b861-8694e2acc202 status=FAILED inserted=0 updated=0 skipped=0; dim 51->51, fact 47->47, counts.json chaos=mid_load | `python -m etl run --chaos mid_load` |
| T08 | trace --ma-sv SV005 | PASS | exit=0 lines=309 first=Trace student SV005 | `python -m etl trace --ma-sv SV005` |
| T09 | trace --ma-giao-dich GD000005 | PASS | exit=0 lines=156 first=Trace payment GD000005 | `python -m etl trace --ma-giao-dich GD000005` |
| T10 | Run 1 dq_report has 5 dimensions + details | SKIP | stream B (tests/test_dq_scorecard.py) not merged in this branch | `read artifacts dq_report.json` |
| T11 | dq-trend --last 5 prints >=2 rows | SKIP | stream B (etl.dq.render_dq_trend) not merged in this branch | `python -m etl dq-trend --last 5` |
| T12 | Schema drift tests pass | SKIP | stream A (tests/test_schema_drift.py) not merged in this branch | `python -m pytest tests/test_schema_drift.py` |

## STALE_RECORD artifact gap (known defect, PM-noted)

Load-time `STALE_RECORD`/`SKIPPED` rejects are inserted inside the dim/fact transaction in `etl/load.py`, while `dq_report.reject_by_code` and `rejects.csv` are built by `etl/pipeline.py` from transform-stage rejects only. `etl_reject` therefore contains more rows than those two artifacts. This branch does not compare the two counts; the gap is covered by the follow-up fix across `etl/extract.py`, `etl/load.py` and `etl/pipeline.py` after the three streams merge. Acceptance evidence will be regenerated on merged `dev` after that fix.

## Pending after merge

- T10/T11 require stream B (`etl/dq.py` dimensions + `render_dq_trend`).
- T12 requires stream A (`tests/test_schema_drift.py`).
- Rows listed as SKIP above become mandatory once their stream is merged.
