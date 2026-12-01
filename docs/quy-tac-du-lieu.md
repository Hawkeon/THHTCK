# QUY TẮC DỮ LIỆU — STREAM B

> Tài liệu giải thích **vì sao** tầng transform chuẩn hóa/loại dòng như hiện tại.
> Mapping trường: `docs/mapping.md`. Contract gốc: `docs/contracts.md`.

---

## 1. Nguyên tắc

1. **Chỉ chuẩn hóa biến thể xác định.** Không đoán dữ liệu sai, không tự sửa
   giá trị không có quy tắc rõ ràng.
2. **Mọi dòng bị loại đều có `RejectRecord`.** Gồm raw data, `rule_code`,
   `reason`, `disposition`, `row_no`.
3. **Warning không làm mất dòng.** Email sai → giữ dòng, `email = NULL`, đếm ở
   DQ report.
4. **Không đọc nguồn ngoài staging.** `etl/rules.py` là hàm thuần, không DB;
   `etl/transform.py` chỉ SELECT từ `stg_sinh_vien` / `stg_thanh_toan`.
5. **Bất biến:** `input_count = valid_count + reject_count`.

---

## 2. Rule chuẩn hóa — before / after

### 2.1. Mã sinh viên

Rule: trim, upper, bỏ khoảng trắng/`-`/`_`; phần số được pad 3 và gắn `SV`.

| Before | After | Ghi chú |
|---|---|---|
| `" sv-1 "` | `SV001` | Bỏ space + `-`, pad 3 |
| `"SV_001"` | `SV001` | Bỏ `_` |
| `"1"` | `SV001` | Chỉ có số → thêm `SV`, pad 3 |
| `"sv001"` | `SV001` | Upper |
| `"SV01A"` | reject `INVALID_STUDENT_ID` | Còn chữ sau chuẩn hóa |
| `"SV0001"` | reject `INVALID_STUDENT_ID` | 4 chữ số, không khớp `^SV\d{3}$` |
| `""` / `NULL` | reject `INVALID_STUDENT_ID` | Không có giá trị để chuẩn hóa |

Lý do: business key `ma_sv` phải khớp `^SV\d{3}$` trước khi vào
`dim_sinh_vien`; chuẩn hóa biến thể có quy tắc rõ ràng giúp giảm reject oan.

### 2.2. Mã giao dịch

Rule: như mã sinh viên nhưng prefix `GD`, pad 6.

| Before | After |
|---|---|
| `"gd 1"` | `GD000001` |
| `"GD_000001"` | `GD000001` |
| `"000001"` | `GD000001` |
| `"GD12A"` | reject `INVALID_PAYMENT_ID` |
| `"GD1234567"` | reject `INVALID_PAYMENT_ID` |

### 2.3. Ngày

Rule: thử lần lượt `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`. Ngày không tồn tại
hoặc không parse được → reject. `ngay_sinh` và `ngay_thanh_toan` > hôm nay →
`FUTURE_DATE`.

| Before | After | Ghi chú |
|---|---|---|
| `15/03/2004` | `2004-03-15` | Format 1 |
| `2004-03-15` | `2004-03-15` | Format 2 |
| `15-03-2004` | `2004-03-15` | Format 3 |
| `29/02/2024` | `2024-02-29` | Năm nhuận hợp lệ |
| `31/02/2024` | reject `INVALID_DATE` | Ngày không tồn tại |
| `29/02/2023` | reject `INVALID_DATE` | Không phải năm nhuận |
| `01/01/2099` | reject `FUTURE_DATE` | Ngày tương lai |

`updated_at` dùng `parse_datetime`: chấp nhận thêm `YYYY-MM-DD HH:MM:SS`,
ISO `T`, microseconds, hậu tố `Z`; date-only được hiểu là 00:00:00. Timezone
bị bỏ để so sánh dedup luôn nhất quán.

Lý do không tự sửa `31/02` thành `28/02`: đó là đoán dữ liệu, che mất lỗi
nguồn. Reject để người vận hành sửa nguồn.

### 2.4. Tiền

Rule: bỏ `.`, `,`, khoảng trắng; chỉ giữ chữ số; parse int;
`0 < so_tien <= 1_000_000_000`.

| Before | After | Ghi chú |
|---|---|---|
| `1.500.000` | `1500000` | Dấu `.` là phân cách nghìn |
| `1,500,000` | `1500000` | Dấu `,` là phân cách nghìn |
| `1 500 000` | `1500000` | Bỏ khoảng trắng |
| `1500000` | `1500000` | Đã chuẩn |
| `-500000` | reject `INVALID_AMOUNT` | Số âm |
| `0` | reject `INVALID_AMOUNT` | Phải > 0 |
| `2.000.000.000` | reject `INVALID_AMOUNT` | Vượt 1e9 |
| `abc` | reject `INVALID_AMOUNT` | Không phải số |

Lý do: `fact_thanh_toan.so_tien` là `BIGINT` và có CHECK `so_tien > 0`; chặn
sớm ở transform để lỗi dữ liệu không làm fail transaction load.

### 2.5. Email

Rule: trim, lowercase, regex đơn giản; sai → `NULL` + warning, không reject.

| Before | After |
|---|---|
| `" A@B.COM "` | `a@b.com` |
| `"an@example.edu.vn"` | `an@example.edu.vn` |
| `"abc@"` | `NULL` + `INVALID_EMAIL` warning |
| `"a b@c.com"` | `NULL` + `INVALID_EMAIL` warning |
| `NULL` / rỗng | `NULL`, không warning |

Lý do: email là trường optional; loại cả dòng chỉ vì email sai làm mất dữ liệu
học vụ cần thiết. DQ report đếm warning để theo dõi chất lượng nguồn.

### 2.6. Họ tên

Rule: trim, gộp mọi khoảng trắng (space, tab, newline) thành một space; rỗng →
reject; > 100 ký tự → reject.

| Before | After |
|---|---|
| `" Nguyễn  Văn  An "` | `Nguyễn Văn An` |
| `"Trần\tThị\nLan"` | `Trần Thị Lan` |
| `"   "` | reject `MISSING_REQUIRED_FIELD` |
| 101 ký tự | reject `INVALID_VALUE` |

Tiếng Việt có dấu được giữ nguyên (UTF-8/utf8mb4); không tự bỏ dấu.

### 2.7. Học kỳ

Rule: chấp nhận `HK#-YYYY` và `YYYY-HK#`; chuẩn hóa `YYYY-HK#`; năm ≥ 1900.

| Before | After |
|---|---|
| `HK1-2025` | `2025-HK1` |
| `2025-HK1` | `2025-HK1` |
| `hk2-2025` | `2025-HK2` |
| `HK1-25` | reject `INVALID_SEMESTER` |
| `2025-HK3` | reject `INVALID_SEMESTER` |

### 2.8. Trạng thái

Rule: upper; chỉ `SUCCESS`, `PENDING`, `FAILED`.

| Before | After |
|---|---|
| `success` | `SUCCESS` |
| ` Failed ` | `FAILED` |
| `DONE` | reject `INVALID_STATUS` |

---

## 3. Dedup

### 3.1. Thuật toán

1. Gom các record valid theo business key (`ma_sv` hoặc `ma_giao_dich`).
2. Trong mỗi nhóm, sort `source_updated_at DESC, row_no DESC`.
3. Giữ bản đầu tiên.
4. Các bản còn lại → `RejectRecord`:
   - `rule_code = "DUPLICATE"`
   - `disposition = "SUPERSEDED"`
   - `reason` nêu rõ `kept row_no=...` và `source_updated_at` đã dùng.

### 3.2. Tie-breaker

| Trường hợp | Bản được giữ |
|---|---|
| Timestamp khác nhau | Timestamp lớn hơn (mới hơn) |
| Timestamp bằng nhau | `row_no` lớn hơn (dòng xuất hiện sau) |
| Một bản NULL timestamp | Bản có timestamp (NULL xếp sau) |
| Cả nhóm NULL timestamp | `row_no` lớn hơn; lý do ghi `null source_updated_at; row_no DESC fallback` |

Ví dụ 3 bản trùng:

```text
row 1: SV005, updated_at 2025-01-01 → SUPERSEDED
row 2: SV005, updated_at 2025-03-01 → KEPT
row 3: SV005, updated_at 2025-02-01 → SUPERSEDED

reason row 1: "duplicate ma_sv=SV005; kept row_no=2, source_updated_at=2025-03-01 00:00:00;
               superseded row_no=1 (source_updated_at DESC, row_no DESC)"
```

Dedup chạy trên **canonical key**, nên `"SV007"` và `" sv-7 "` được coi là
cùng một sinh viên.

Lý do không dùng `set` đơn thuần: cần biết bản nào bị loại, vì sao, và giữ
được bằng chứng trong `etl_reject`.

### 3.3. Phân biệt với STALE_RECORD

- `DUPLICATE` / `SUPERSEDED`: trùng **trong cùng batch transform**.
- `STALE_RECORD` / `SKIPPED`: bản mới đến **cũ hơn hoặc bằng bản đã có trong
  kho đích**; C kiểm tra lúc load (xem `docs/contracts.md` §10.3).

B không đọc `dim_sinh_vien` / `fact_thanh_toan` nên không tạo `STALE_RECORD`.

---

## 4. Orphan

Payment hợp lệ về định dạng nhưng `ma_sv` không nằm trong `known_student_ids`
→ reject `ORPHAN_STUDENT`, không load để tránh FK treo
(`fact_thanh_toan.student_sk` → `dim_sinh_vien.student_sk`).

`known_student_ids` = sinh viên valid của batch hiện tại ∪ sinh viên đã có
trong `dim_sinh_vien` (C truyền vào).

---

## 5. Reject / Warning / Fatal

| Loại | Định nghĩa | Hành vi | Ví dụ |
|---|---|---|---|
| **Reject** | Dòng không hợp lệ, không thể nạp an toàn | Loại dòng + `RejectRecord(REJECTED)` | `31/02/2024`, `SV01A`, `-500000` |
| **Superseded** | Dòng trùng, bị bản mới hơn thay thế | Không nạp + `RejectRecord(SUPERSEDED)` | 3 dòng `SV005` |
| **Skipped** | Bản cũ hơn bản đích | Không ghi đè + `RejectRecord(SKIPPED)` | C xử lý stale |
| **Warning** | Trường optional sai nhưng có thể NULL | Giữ dòng, set NULL, đếm DQ | `abc@` |
| **Fatal** | Lỗi không thể tiếp tục | Dừng batch, `status=FAILED` | DB down, header sai |

Không dùng `except: pass`. Mọi `RuleError` ở cấp dòng được chuyển thành
`RejectRecord`; lỗi pydantic bất ngờ được nâng thành `TransformError` (fatal)
thay vì bỏ qua.

---

## 6. Đo chất lượng dữ liệu

`build_dq_report` trả các chiều sau:

| Chiều | Metric |
|---|---|
| Completeness | `input`, `valid`, `rejected`; `null_rates` cho `email`, `lop`, `khoa` |
| Validity | `reject_by_code` theo từng rule |
| Uniqueness | `duplicate_count`, `DUPLICATE` trong `reject_by_code` |
| Consistency | Chuẩn hóa mã/ngày/tiền/học kỳ/trạng thái trước khi so sánh |
| Timeliness | `FUTURE_DATE` |
| Referential integrity | `ORPHAN_STUDENT` |
| Warning rate | `warnings.INVALID_EMAIL` |
| Reconciliation | `students_ok`, `payments_ok` (`input == valid + rejected`) |

Mẫu cấu trúc:

```json
{
  "students": {
    "input": 60,
    "valid": 50,
    "rejected": 10,
    "duplicate_count": 4,
    "null_rates": {"email": 0.02, "lop": 0.0, "khoa": 0.0}
  },
  "payments": {"input": 60, "valid": 50, "rejected": 10, "duplicate_count": 4,
               "null_rates": {"source_updated_at": 0.0}},
  "reconciliation": {"students_ok": true, "payments_ok": true},
  "reject_by_code": {"DUPLICATE": 8, "INVALID_DATE": 4, "ORPHAN_STUDENT": 2},
  "warnings": {"INVALID_EMAIL": 1},
  "load": {
    "students": {"inserted": 50, "updated": 0, "skipped": 0},
    "payments": {"inserted": 50, "updated": 0, "skipped": 0}
  }
}
```

Số liệu thật của lần chạy evidence nằm trong `docs/evidence/transform/`.

---

## 7. Cách chạy

```bash
# Unit rule (không cần DB)
python -m pytest tests/test_rules.py -q

# Transform + DQ (cần MySQL đang chạy; test tự tạo và dọn fixture)
python -m pytest tests/test_transform.py -q
```

Test transform dùng `batch_id` UUID riêng và chỉ `DELETE ... WHERE batch_id = ...`
sau khi chạy, không ảnh hưởng dữ liệu của stream A/C.

---

## 8. Hạn chế đã biết

- `STALE_RECORD` thuộc tầng load (C), không được tạo ở B.
- Mã `INVALID_VALUE` là bổ sung của B cho lỗi độ dài text; cần nhóm chốt nếu
  muốn đưa vào contract chính thức.
- `normalize_email` dùng regex đơn giản theo config, không kiểm tra MX record.
- Dedup chỉ trong một batch; idempotency giữa các batch do unique key + upsert
  của C đảm bảo.
