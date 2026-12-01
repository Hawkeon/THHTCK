# Evidence — transform run (stream B)

- Thời điểm chạy: `2026-12-01T04:47:03+00:00`
- Batch fixture: `556d84aa-1333-4226-85ae-538118638e0c`
- Nguồn: fixture do B tự tạo trong `edu_dw.stg_*` (staging của stream A trống tại thời điểm chạy).
- Fixture đã được xóa khỏi staging sau khi chụp evidence; các file trong thư mục này là output thật của lần chạy.
- Load (dim/fact) không chạy trong evidence này — thuộc stream C; `load` trong DQ report = 0.

## Counts

| Nguồn | input | valid | rejected | duplicate |
|---|---|---|---|---|
| students | 14 | 6 | 8 | 2 |
| payments | 14 | 4 | 10 | 1 |

## Reconciliation

- `students_ok = true`
- `payments_ok = true`

## Reject theo mã

| Mã | Số lượng |
|---|---|
| `DUPLICATE` | 3 |
| `FUTURE_DATE` | 2 |
| `INVALID_AMOUNT` | 2 |
| `INVALID_DATE` | 2 |
| `INVALID_PAYMENT_ID` | 1 |
| `INVALID_SEMESTER` | 1 |
| `INVALID_STATUS` | 1 |
| `INVALID_STUDENT_ID` | 1 |
| `INVALID_VALUE` | 1 |
| `MISSING_REQUIRED_FIELD` | 3 |
| `ORPHAN_STUDENT` | 1 |

## Warning

- `INVALID_EMAIL`: 1 (dòng vẫn valid, email = NULL)

## File

- `before_after.md` — bảng raw → canonical/reject
- `rejects.csv` — toàn bộ RejectRecord
- `dq_report.json` — DQ report đầy đủ
- `canonical_students.json`, `canonical_payments.json` — canonical records thật

## Lệnh test

```bash
python -m pytest tests/test_rules.py tests/test_transform.py -q
```
