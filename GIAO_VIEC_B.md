# PHIẾU GIAO VIỆC — B
## Vai trò: Transform & Data Quality Engineer
### Chủ đề 02 — ETL đồng bộ và chuẩn hóa dữ liệu

> **File nền:** đọc `NEN_CHUNG.md` trước. Repo đã có sẵn hạ tầng, DDL, contract, config và CLI skeleton; bạn không dựng lại.
> **Đọc thêm:** `README.md`, `docs/contracts.md`, `etl/models.py`, `etl/errors.py`, `etl/rules.py`, `etl/transform.py`, `etl/dq.py`.
> **Không cần đọc** các tài liệu kế hoạch khác; file này + `docs/contracts.md` là đủ để làm.

---

## 1. Mục tiêu

Bạn dựng **tầng transform và data quality**:

- Đọc dữ liệu thô từ `stg_sinh_vien`, `stg_thanh_toan`.
- Chuẩn hóa mã sinh viên, mã giao dịch, ngày, tiền, email, tên, học kỳ, trạng thái.
- Validate, dedup, phát hiện orphan.
- Trả về:
  - Danh sách canonical records.
  - Danh sách reject/superseded/skipped.
  - DQ report.

**Sau khi bạn xong:** C chỉ cần lấy canonical + reject để load, không cần biết dữ liệu nguồn trông thế nào.

---

## 2. Nền đã có sẵn trong repo

| Thành phần | Trạng thái | Ghi chú |
|---|---|---|
| `edu_dw.stg_sinh_vien` | Có | A đổ 60 dòng thô |
| `edu_dw.stg_thanh_toan` | Có | A đổ 60 dòng thô |
| `etl/models.py` | Có | `StudentCanonical`, `PaymentCanonical`, `RejectRecord`, `TransformResult` |
| `etl/errors.py` | Có | `RuleError(code, reason)` |
| `etl/config.py` | Có | `get_settings()`, `load_settings()` |
| `etl/db.py` | Có | `target_connection`, `transaction` |
| `etl/rules.py` | Stub | Các hàm chuẩn hóa |
| `etl/transform.py` | Stub | 2 hàm transform |
| `etl/dq.py` | Stub | `build_dq_report`, `rejects_to_rows` |
| `docs/contracts.md` | Có | Rule, mã lỗi, signature |

> Bạn **không** sửa `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py`, `etl/extract.py`, `etl/load.py`.

---

## 3. Sản phẩm phải bàn giao

| ID | Sản phẩm | Nội dung bắt buộc |
|---|---|---|
| B01 | `docs/mapping.md` | Bảng trường nguồn → đích, kiểu, rule, bắt buộc, xử lý lỗi |
| B02 | `etl/rules.py` | Hàm thuần: `normalize_student_id`, `normalize_payment_id`, `parse_date`, `normalize_money`, `normalize_email`, `normalize_name`, `normalize_semester`, `normalize_status` |
| B03 | Validation | Kiểm tra bắt buộc, regex, miền giá trị; raise `RuleError(code, reason)` |
| B04 | Dedup | Sort `source_updated_at DESC, row_no DESC`; giữ bản đầu; bản còn lại `DUPLICATE/SUPERSEDED` |
| B05 | `etl/transform.py` | `transform_students`; trả `TransformResult` đã `finalize()` |
| B06 | `etl/transform.py` | `transform_payments(batch_id, known_student_ids)`; orphan check |
| B07 | `etl/dq.py` | `build_dq_report`, `rejects_to_rows` |
| B08 | `tests/test_rules.py` | 30+ case; mỗi rule + mỗi mã reject có ít nhất 1 case |
| B09 | `tests/test_transform.py` | Dedup, stale, orphan, thiếu trường, trùng giao dịch |
| B10 | `docs/quy-tac-du-lieu.md` | Rule + ví dụ before/after + lý do reject/warning |
| B11 | Evidence | Bảng before/after, mẫu reject, DQ report |

---

## 4. Thứ tự thi công

### Bước 1 — Viết mapping (B01)

Mỗi trường phải có:

| Nguồn | Trường nguồn | Trường đích | Kiểu | Rule | Bắt buộc | Khi lỗi |
|---|---|---|---|---|---|---|
| CSV | `ma_sv` | `ma_sv` | string | Chuẩn hóa `SV###` | Có | Reject |
| CSV | `ho_ten` | `ho_ten` | string | Trim, gộp space | Có | Reject |
| CSV | `ngay_sinh` | `ngay_sinh` | date | Parse 3 format | Có | Reject |
| CSV | `email` | `email` | string | Lowercase, regex | Không | NULL + warning |
| MySQL | `ma_giao_dich` | `ma_giao_dich` | string | Chuẩn hóa `GD######` | Có | Reject |
| MySQL | `so_tien` | `so_tien` | int | Bỏ dấu, >0, <=1e9 | Có | Reject |
| MySQL | `hoc_ky` | `hoc_ky` | string | `YYYY-HK#` | Có | Reject |
| MySQL | `trang_thai` | `trang_thai` | string | 3 giá trị | Có | Reject |

### Bước 2 — Viết rule thuần (B02, B03)

- Không đọc DB trong `rules.py`.
- Input là string/giá trị thô; output là giá trị chuẩn.
- Raise `RuleError` với mã cố định.
- Thêm `parse_datetime` nếu cần cho `updated_at` (được phép thêm helper trong `rules.py`).

Ví dụ behavior:

```python
normalize_student_id(" sv-1 ") == "SV001"
normalize_student_id("SV01A")  # raises RuleError("INVALID_STUDENT_ID", ...)
parse_date("31/02/2024", formats)  # raises RuleError("INVALID_DATE", ...)
normalize_money("1.500.000") == 1_500_000
normalize_money("-500000")  # raises RuleError("INVALID_AMOUNT", ...)
normalize_email(" A@B.COM ") == "a@b.com"
normalize_semester("HK2-2025") == "2025-HK2"
normalize_status("success") == "SUCCESS"
```

### Bước 3 — Dedup (B04)

- Không dùng `set` đơn thuần.
- Sort theo `source_updated_at DESC, row_no DESC`.
- Giữ bản đầu; các bản còn lại tạo `RejectRecord`:
  - `rule_code="DUPLICATE"`
  - `disposition="SUPERSEDED"`
  - `reason` ghi rõ bản được giữ (`kept row_no=...`).
- Nếu `source_updated_at` null, dùng `row_no`; ghi rõ trong lý do.

### Bước 4 — Transform sinh viên (B05)

1. `settings = settings or get_settings()`.
2. Query `stg_sinh_vien` theo `batch_id`.
3. Với mỗi dòng:
   - Tạo raw dict từ các cột `_raw`.
   - Kiểm tra trường bắt buộc.
   - Gọi rule chuẩn hóa.
   - Tạo `StudentCanonical`.
   - Nếu `RuleError` → `RejectRecord(source="CSV", disposition="REJECTED")`.
4. Dedup theo `ma_sv`.
5. Trả `TransformResult(...).finalize()`.

**Lưu ý:** `input_count` là số dòng staging, không phải số dòng valid.

### Bước 5 — Transform thanh toán (B06)

1. Query `stg_thanh_toan` theo `batch_id`.
2. Chuẩn hóa/validate tương tự.
3. Orphan check:
   - Nếu `ma_sv` không nằm trong `known_student_ids` → reject `ORPHAN_STUDENT`.
4. Dedup theo `ma_giao_dich`.
5. Trả `TransformResult`.

`known_student_ids` do C truyền vào, gồm:
- Sinh viên valid của batch hiện tại.
- Sinh viên đã có trong `dim_sinh_vien`.

### Bước 6 — DQ report (B07)

`build_dq_report` trả dict JSON-serializable:

```json
{
  "students": {"input": 60, "valid": 50, "rejected": 10},
  "payments": {"input": 60, "valid": 50, "rejected": 10},
  "reconciliation": {
    "students_ok": true,
    "payments_ok": true
  },
  "reject_by_code": {
    "INVALID_DATE": 4,
    "DUPLICATE": 8,
    "ORPHAN_STUDENT": 2
  },
  "load": {
    "students": {"inserted": 50, "updated": 0, "skipped": 0},
    "payments": {"inserted": 50, "updated": 0, "skipped": 0}
  }
}
```

`rejects_to_rows` trả list dict để C ghi `rejects.csv`.

### Bước 7 — Viết test (B08, B09)

**`test_rules.py`:** bảng 30+ case, gồm:

- `" sv-1 "`, `"SV_001"`, `"1"` → `SV001`.
- `"SV01A"`, `""`, `None` → lỗi.
- `15/03/2004`, `2004-03-15`, `15-03-2004` → `2004-03-15`.
- `31/02/2024`, `abc` → lỗi.
- `1.500.000`, `1,500,000`, `1500000` → `1500000`.
- `-1`, `0`, `abc`, `2.000.000.000` → lỗi.
- ` A@B.COM ` → `a@b.com`; `abc@` → `None` + warning.
- `HK1-2025`, `2025-HK1` → `2025-HK1`; `HK1-25` → lỗi.
- `success`, `PENDING`, `DONE` → 2 case đầu hợp lệ, case cuối lỗi.
- Tên có nhiều khoảng trắng, tiếng Việt có dấu.

**`test_transform.py`:**

- Insert fixture vào staging với `batch_id` test.
- Test dedup: 2 dòng cùng `ma_sv` → 1 valid + 1 reject.
- Test orphan: payment `SV999` → reject.
- Test invalid: ngày sai, tiền âm, thiếu trường.
- Test `input_count = valid_count + reject_count`.
- Dọn dữ liệu test sau khi chạy.

> Nếu test transform cần MySQL, ghi rõ trong README/test: chạy `docker compose up -d` trước. Có thể đánh dấu `@pytest.mark.integration`.

### Bước 8 — Tài liệu + evidence (B10, B11)

- `docs/quy-tac-du-lieu.md`: mỗi rule có before/after.
- `docs/evidence/transform/`: ảnh reject, DQ report, bảng count.

---

## 5. Lệnh kiểm tra

```powershell
# Nếu cần DB
docker compose up -d

# Test rule thuần
pytest tests/test_rules.py -q

# Test transform (cần staging có dữ liệu)
pytest tests/test_transform.py -q
```

Kiểm tra nhanh dữ liệu staging:

```powershell
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) FROM edu_dw.stg_sinh_vien; SELECT COUNT(*) FROM edu_dw.stg_thanh_toan;"
```

---

## 6. Definition of Done

- [ ] `pytest tests/test_rules.py tests/test_transform.py` pass.
- [ ] Mỗi rule trong `mapping.md` có ít nhất 1 test.
- [ ] Mỗi mã reject trong `docs/contracts.md` mục 9 có ít nhất 1 test.
- [ ] `input_count = valid_count + reject_count`.
- [ ] Không có bản ghi nào bị mất mà không có reject log.
- [ ] Dedup deterministic: chạy 2 lần cho cùng kết quả.
- [ ] C chạy được `transform_*` mà không cần sửa code B.
- [ ] PR được review.
- [ ] Evidence trong `docs/evidence/transform/`.

---

## 7. Không được làm

- Không sửa dữ liệu nguồn hoặc staging.
- Không ghi vào `dim_sinh_vien`, `fact_thanh_toan`.
- Không tự thêm rule ngoài `docs/mapping.md` mà không báo nhóm.
- Không nuốt lỗi bằng `except: pass`.
- Không tự “đoán” dữ liệu sai; chỉ chuẩn hóa biến thể xác định.
- Không đọc trực tiếp CSV/MySQL nguồn; chỉ đọc staging.
- Không sửa `models.py`, DDL, config/db mà không báo nhóm.

---

## 8. Bàn giao cho C

Gửi C:

```text
transform_students / transform_payments đã chạy.
TransformResult: valid + rejects + counts.
RejectRecord: source, raw, rule_code, reason, disposition, row_no.
build_dq_report trả dict; rejects_to_rows trả list dict.
Lệnh test: ...
Các case lỗi đã có: ...
```

C sẽ dùng:
- `transform_students(batch_id)`.
- `load.get_existing_student_ids()` + valid students → `known_student_ids`.
- `transform_payments(batch_id, known_student_ids)`.
- `load_rejects`, `load_students`, `load_payments`.
- `build_dq_report`, `rejects_to_rows`.

---

## 9. Câu hỏi phải trả lời được

1. Vì sao chọn rule chuẩn hóa này?
2. Dedup giữ bản nào, tie-breaker ra sao?
3. Reject / Warning / Fatal khác nhau thế nào?
4. Vì sao không tự sửa dữ liệu sai?
5. Đo chất lượng dữ liệu bằng những chiều nào?

---

## 10. Mốc thời gian

| Mốc | Việc | Hạn |
|---|---|---|
| M1 | B01 + review mock data của A | Cuối tuần 1 |
| M2 | B02–B09: rule, transform, test | Cuối tuần 2 |
| M3 | B07, B10, B11: DQ, tài liệu, evidence | Tuần 3 |
| M4 | Viết phần báo cáo + demo reject/DQ | Tuần 4 |

> Khi bị block quá 30 phút: gửi nhóm lỗi + file + lệnh đã chạy. Không tự đổi contract.
