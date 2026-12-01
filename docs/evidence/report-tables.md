# Report tables — Auditable ETL (phase 2 C)

Generated 2026-12-01 16:02:16. Every number below comes from the recorded run.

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
| run 1 | 9b3bd50b-ef51-48e5-93f0-b094bd9b5575 | SUCCESS | 0 | 0 | 98 |
| run 2 | ef64db98-3517-4bf4-9270-8401d6278a8a | SUCCESS | 0 | 0 | 98 |

## DQ scorecard (run 1)

| dimension | value |
|---|---|
| completeness | 0.915 |
| validity | 0.8167 |
| uniqueness | 0.9667 |
| consistency | 0.9833 |
| timeliness | 0.9833 |

## Replay artifact reconciliation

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
