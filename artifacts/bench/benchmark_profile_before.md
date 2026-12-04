# ETL benchmark

- Generated: 2026-12-04T03:39:18+00:00
- Command: `python scripts/benchmark.py --rows 10000 --students 300 --seed 42`
- Schemas: `payment_db_bench` -> `edu_dw_bench` (isolated)
- Pipeline exit code: 0
- Wall time: 11.679 s
- Peak RSS: 68.2 MiB

## Input volume

| Source | Generated rows | Extracted | Valid | Rejected |
|---|---:|---:|---:|---:|
| Students (CSV) | 313 | 313 | 300 | 13 |
| Payments (MySQL) | 10002 | 10002 | 9975 | 27 |

## Stage timings

| Stage | Seconds | Rows | Rows/sec | Share |
|---|---:|---:|---:|---:|
| setup_and_create_batch | 0.045 |  | - | 0.4% |
| extract_students | 0.057 | 313 | 5,449 | 0.5% |
| extract_payments | 0.906 | 10,002 | 11,039 | 8.1% |
| transform_students | 0.053 | 313 | 5,851 | 0.5% |
| known_student_ids | 0.006 |  | - | 0.1% |
| transform_payments | 0.942 | 10,002 | 10,619 | 8.5% |
| load_rejects | 0.048 | 40 | 827 | 0.4% |
| load | 9.023 | 10,275 | 1,139 | 81.1% |
| stale_rejects_read | 0.008 | 0 | - | 0.1% |
| dq_report_and_artifacts | 0.008 | 40 | 5,107 | 0.1% |
| update_batch_counts | 0.012 |  | - | 0.1% |
| finish_batch | 0.011 |  | - | 0.1% |

## Throughput

- Input rows: 10,315
- Overall: 883 rows/sec
- Load stage: 10,275 rows, 1,139 rows/sec

