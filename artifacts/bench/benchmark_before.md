# ETL benchmark

- Generated: 2026-12-04T04:09:11+00:00
- Command: `python scripts/benchmark.py --rows 100000 --students 999 --seed 42`
- Schemas: `payment_db_bench` -> `edu_dw_bench` (isolated)
- Pipeline exit code: 0
- Wall time: 114.807 s
- Peak RSS: 316.3 MiB

## Input volume

| Source | Generated rows | Extracted | Valid | Rejected |
|---|---:|---:|---:|---:|
| Students (CSV) | 1018 | 1018 | 999 | 19 |
| Payments (MySQL) | 100020 | 100020 | 99757 | 263 |

## Stage timings

| Stage | Seconds | Rows | Rows/sec | Share |
|---|---:|---:|---:|---:|
| setup_and_create_batch | 0.026 |  | - | 0.0% |
| extract_students | 0.124 | 1,018 | 8,236 | 0.1% |
| extract_payments | 5.552 | 100,020 | 18,015 | 4.9% |
| transform_students | 0.050 | 1,018 | 20,175 | 0.0% |
| known_student_ids | 0.008 |  | - | 0.0% |
| transform_payments | 4.201 | 100,020 | 23,811 | 3.7% |
| load_rejects | 0.154 | 282 | 1,831 | 0.1% |
| load | 103.972 | 100,756 | 969 | 91.0% |
| stale_rejects_read | 0.007 | 0 | - | 0.0% |
| dq_report_and_artifacts | 0.024 | 282 | 11,542 | 0.0% |
| update_batch_counts | 0.065 |  | - | 0.1% |
| finish_batch | 0.023 |  | - | 0.0% |

## Throughput

- Input rows: 101,038
- Overall: 880 rows/sec
- Load stage: 100,756 rows, 969 rows/sec

