# Report tables — Auditable ETL (phase 2 C)

Generated 2026-12-01 15:19:54. Every number below comes from the recorded run.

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
| T10 | Run 1 dq_report has 5 dimensions + details | PASS |
| T11 | dq-trend --last 5 prints >=2 rows | PASS |
| T12 | Schema drift tests pass | PASS |

## Run counts

| Run | batch_id | status | inserted | updated | skipped |
|---|---|---|---|---|---|
| run 1 | cd4018bb-0dfe-4153-9109-2a3089729432 | SUCCESS | 0 | 0 | 98 |
| run 2 | e4854de5-d44e-4f74-9657-b59bb3e45022 | SUCCESS | 0 | 0 | 98 |

## DQ scorecard (run 1)

| dimension | value |
|---|---|
| completeness | 0.915 |
| validity | 0.8167 |
| uniqueness | 0.9667 |
| consistency | 0.9833 |
| timeliness | 0.9833 |

## Replay artifact reconciliation (post bug-fix audit)

Replay batch `e4854de5-d44e-4f74-9657-b59bb3e45022`, recorded above.

| Check | Value |
|---|---|
| `etl_batch.rejected` | 120 |
| transform rejects (`counts.json`) | 22 |
| `etl_reject` rows for the batch | 120 (98 `STALE_RECORD`) |
| `rejects.csv` lines including header | 121 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 98 |
| consistency / flag | 0.9833 / none |

Load-time `STALE_RECORD` rows now reach `rejects.csv`, `dq_report.reject_by_code` and `etl_batch.rejected`, matching `etl_reject`. See `acceptance-report.md`.
