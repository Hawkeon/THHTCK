# Evidence — Stream A (Source & Extract)

Collected on 2026-12-01 against the shared MySQL container `etl_mysql`
(`127.0.0.1:3306`, schema `payment_db` + `edu_dw`). Every file below is raw
output from a real command run, not an estimate.

| File | Produced by |
|---|---|
| `source_count.txt` | `docker exec etl_mysql mysql ... -e "SELECT COUNT(*) ... payment_db.thanh_toan"` |
| `generator_determinism.txt` | `sha256sum` before/after re-running `python scripts/gen_mock_data.py` |
| `extract_success.txt` | `PYTHONPATH=. python artifacts/run_extract_sample.py` with `etl.logging` at INFO |
| `landing_files.txt` | `ls -l`, `wc -l`, `head`, `sha256sum` on `artifacts/run_<batch>/landing/` |
| `staging_count.txt` | `SELECT COUNT(*) ... GROUP BY batch_id` on both staging tables |
| `extract_errors.txt` | Real `ExtractError` for a bad-header CSV and for a DB-down settings override (port 1) |
| `pytest_extract.txt` | `python -m pytest tests/test_extract.py -q` |

Key numbers from these runs:

- Source `payment_db.thanh_toan`: **60** rows.
- Sample batch `a0000000-1111-4aaa-8aaa-000000000001`:
  `stg_sinh_vien` = **60**, `stg_thanh_toan` = **60**.
- Landing: `students.csv` = 61 lines (header + 60), `payments.jsonl` = 60 lines.
- `students.csv` landing hash equals the source CSV hash
  (`1d51c22811e1fd6bbed1d6031065d1b8381d584a11a336ff387ab1676d8c06e5`).
- Tests: **9 passed**; the suite uses unique `batch_id`s and deletes only the
  rows it created, so staging stays at the sample batch counts.

Note: the sample batch rows are intentionally left in staging for streams B/C.
`artifacts/` is git-ignored; the landing files themselves live only on the
machine that ran the extract, while this folder records their real listing.
