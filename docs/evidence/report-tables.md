# Report tables — Auditable ETL (phase 2 C)

Generated 2026-12-01 13:50:50. Every number below comes from the recorded run.

## Test matrix (T01-T12)

| Code | Scenario | Result |
|---|---|---|
| T01 | Full pytest suite green | PASS |
| T02 | DB pre-state recorded (dim/fact counts) | PASS |
| T03 | Clean run 1 loads rows | PASS |
| T04 | Run 2 idempotent (inserted=0, totals unchanged) | PASS |
| T05 | Chaos target_down fails cleanly | PASS |
| T06 | Chaos bad_header fails cleanly | PASS |
| T07 | Chaos mid_load fails cleanly | PASS |
| T08 | trace --ma-sv SV005 | PASS |
| T09 | trace --ma-giao-dich GD000005 | PASS |
| T10 | Run 1 dq_report has 5 dimensions + details | SKIP |
| T11 | dq-trend --last 5 prints >=2 rows | SKIP |
| T12 | Schema drift tests pass | SKIP |

## Run counts

| Run | batch_id | status | inserted | updated | skipped |
|---|---|---|---|---|---|
| run 1 | 40a0054d-f470-4d0d-979a-8ef0fa40ea33 | SUCCESS | 0 | 0 | 98 |
| run 2 | ca561a5b-02d2-4cc7-94d4-f652df85e401 | SUCCESS | 0 | 0 | 98 |

## DQ scorecard (run 1)

Pending: `dq_report.json` has no `dimensions` yet (stream B not merged in this branch).

## Known defect

Load-time `STALE_RECORD` rows exist only in `etl_reject`; they are absent from `dq_report.reject_by_code` and `rejects.csv` until the follow-up fix (PM-noted) lands. See `acceptance-report.md`.
