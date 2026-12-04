# ETL benchmark

- Generated: 2026-12-04T04:09:44+00:00
- Command: `python scripts/benchmark.py --rows 100000 --students 999 --seed 42`
- Schemas: `payment_db_bench` -> `edu_dw_bench` (isolated)
- Pipeline exit code: 0
- Wall time: 18.849 s
- Peak RSS: 314.9 MiB

## Input volume

| Source | Generated rows | Extracted | Valid | Rejected |
|---|---:|---:|---:|---:|
| Students (CSV) | 1018 | 1018 | 999 | 19 |
| Payments (MySQL) | 100020 | 100020 | 99757 | 263 |

## Stage timings

| Stage | Seconds | Rows | Rows/sec | Share |
|---|---:|---:|---:|---:|
| setup_and_create_batch | 0.046 |  | - | 0.3% |
| extract_students | 0.444 | 1,018 | 2,293 | 2.5% |
| extract_payments | 6.045 | 100,020 | 16,546 | 33.9% |
| transform_students | 0.068 | 1,018 | 14,892 | 0.4% |
| known_student_ids | 0.008 |  | - | 0.0% |
| transform_payments | 6.229 | 100,020 | 16,058 | 34.9% |
| load_rejects | 0.264 | 282 | 1,069 | 1.5% |
| load | 4.623 | 100,756 | 21,794 | 25.9% |
| stale_rejects_read | 0.030 | 0 | - | 0.2% |
| dq_report_and_artifacts | 0.022 | 282 | 12,863 | 0.1% |
| update_batch_counts | 0.051 |  | - | 0.3% |
| finish_batch | 0.022 |  | - | 0.1% |

## Throughput

- Input rows: 101,038
- Overall: 5,360 rows/sec
- Load stage: 100,756 rows, 21,794 rows/sec

