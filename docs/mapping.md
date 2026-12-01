# MAPPING DỮ LIỆU — STREAM B (TRANSFORM & DATA QUALITY)

> Phạm vi: `stg_sinh_vien` / `stg_thanh_toan` → `StudentCanonical` / `PaymentCanonical`.
> Nguồn sự thật: `docs/contracts.md`, `etl/models.py`, `sql/warehouse/01_schema.sql`.
> Stream B **không** đọc CSV/MySQL nguồn và **không** ghi `dim_sinh_vien` / `fact_thanh_toan`.

---

## 1. Luồng dữ liệu

```text
CSV ──► A extract ──► stg_sinh_vien ──┐
                                      ├──► B transform ──► canonical + RejectRecord
MySQL ─► A extract ──► stg_thanh_toan ┘                      │
                                                             ▼
                                                    C load (dim/fact)
```

| Nguồn staging | Hàm transform | Business key | Reject source |
|---|---|---|---|
| `edu_dw.stg_sinh_vien` | `transform_students(batch_id)` | `ma_sv` (`^SV\d{3}$`) | `CSV` |
| `edu_dw.stg_thanh_toan` | `transform_payments(batch_id, known_student_ids)` | `ma_giao_dich` (`^GD\d{6}$`) | `MYSQL` |

`known_student_ids` do C truyền vào, gồm sinh viên valid của batch hiện tại và
sinh viên đã có trong `dim_sinh_vien`.

---

## 2. Mapping sinh viên (`stg_sinh_vien` → `StudentCanonical`)

| Trường nguồn | Trường đích | Kiểu | Rule | Bắt buộc | Khi lỗi |
|---|---|---|---|---|---|
| `ma_sv_raw` | `ma_sv` | string `^SV\d{3}$` | Trim, upper, bỏ khoảng trắng/`-`/`_`; nếu chỉ có số thì thêm `SV` + pad 3 | Có | `MISSING_REQUIRED_FIELD` nếu rỗng; `INVALID_STUDENT_ID` nếu sai dạng |
| `ho_ten_raw` | `ho_ten` | string 1..100 | Trim, gộp mọi khoảng trắng thành một space | Có | `MISSING_REQUIRED_FIELD` nếu rỗng; `INVALID_VALUE` nếu > 100 ký tự |
| `ngay_sinh_raw` | `ngay_sinh` | date | Parse `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`; không được > hôm nay | Có | `INVALID_DATE` / `FUTURE_DATE` |
| `email_raw` | `email` | string hoặc NULL | Trim, lowercase, regex `^[^@\s]+@[^@\s]+\.[^@\s]+$`, tối đa 100 | Không | `INVALID_EMAIL` (warning): giữ dòng, email = NULL |
| `lop_raw` | `lop` | string hoặc NULL | Trim, gộp khoảng trắng, tối đa 20 | Không | `INVALID_VALUE` nếu > 20 ký tự |
| `khoa_raw` | `khoa` | string hoặc NULL | Trim, gộp khoảng trắng, tối đa 100 | Không | `INVALID_VALUE` nếu > 100 ký tự |
| `updated_at_raw` | `source_updated_at` | datetime hoặc NULL | Parse datetime; date-only → 00:00:00; bỏ timezone | Có | `INVALID_DATE` |
| `batch_id`, `row_no` | — | — | Dùng để truy vết; `row_no` vào `RejectRecord.row_no` | Có | — |

Ghi chú:

- `ma_sv_raw` giữ nguyên ở staging; chuẩn hóa chỉ xảy ra ở B.
- `email` sai là **warning**, không làm mất dòng.
- `updated_at` là trường bắt buộc theo `docs/contracts.md` §10.5. Nếu staging
  NULL/rỗng, dòng bị reject `MISSING_REQUIRED_FIELD`; nhánh tie-breaker
  `source_updated_at = NULL` trong dedup vẫn được cài đặt để dùng khi record
  được tạo từ nguồn khác hoặc test trực tiếp.

---

## 3. Mapping giao dịch (`stg_thanh_toan` → `PaymentCanonical`)

| Trường nguồn | Trường đích | Kiểu | Rule | Bắt buộc | Khi lỗi |
|---|---|---|---|---|---|
| `ma_giao_dich_raw` | `ma_giao_dich` | string `^GD\d{6}$` | Trim, upper, bỏ khoảng trắng/`-`/`_`; nếu chỉ có số thì thêm `GD` + pad 6 | Có | `MISSING_REQUIRED_FIELD` nếu rỗng; `INVALID_PAYMENT_ID` nếu sai dạng |
| `ma_sv_raw` | `ma_sv` | string `^SV\d{3}$` | Như `ma_sv` của sinh viên | Có | `INVALID_STUDENT_ID`; sau đó `ORPHAN_STUDENT` nếu không có trong `known_student_ids` |
| `so_tien_raw` | `so_tien` | int | Bỏ `.`, `,`, khoảng trắng; chỉ chữ số; `0 < x <= 1_000_000_000` | Có | `INVALID_AMOUNT` |
| `ngay_thanh_toan_raw` | `ngay_thanh_toan` | date | Parse 3 format; không được > hôm nay | Có | `INVALID_DATE` / `FUTURE_DATE` |
| `hoc_ky_raw` | `hoc_ky` | string `^\d{4}-HK[12]$` | Nhận `HK1-2025`, `2025-HK1`; chuẩn hóa `YYYY-HK#` | Có | `INVALID_SEMESTER` |
| `trang_thai_raw` | `trang_thai` | enum | Upper; chỉ `SUCCESS`, `PENDING`, `FAILED` | Có | `INVALID_STATUS` |
| `updated_at_raw` | `source_updated_at` | datetime hoặc NULL | Như sinh viên | Có | `INVALID_DATE` |
| `batch_id`, `row_no` | — | — | Truy vết; `row_no` vào reject | Có | — |

---

## 4. Bảng mã reject

Mã chuẩn theo `docs/contracts.md` §9. Cột "Owner" cho biết tầng nào tạo mã.

| Mã | Mức | Điều kiện | Hành động | Owner |
|---|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | Thiếu trường bắt buộc | Loại dòng, `disposition=REJECTED` | B |
| `INVALID_STUDENT_ID` | Reject | Sau chuẩn hóa không khớp `^SV\d{3}$` | Loại dòng | B |
| `INVALID_PAYMENT_ID` | Reject | Sau chuẩn hóa không khớp `^GD\d{6}$` | Loại dòng | B |
| `INVALID_DATE` | Reject | Không parse được hoặc ngày không tồn tại | Loại dòng | B |
| `FUTURE_DATE` | Reject | `ngay_sinh` / `ngay_thanh_toan` > hôm nay | Loại dòng | B |
| `INVALID_AMOUNT` | Reject | Không phải số, ≤ 0, > 1e9 | Loại dòng | B |
| `INVALID_SEMESTER` | Reject | Không khớp `^\d{4}-HK[12]$` | Loại dòng | B |
| `INVALID_STATUS` | Reject | Không thuộc 3 giá trị | Loại dòng | B |
| `INVALID_EMAIL` | Warning | Sai regex email | Giữ dòng, `email=NULL`, đếm ở `dq_report.warnings` | B |
| `DUPLICATE` | Superseded | Trùng business key trong cùng batch | Giữ bản mới nhất, bản còn lại `disposition=SUPERSEDED` | B |
| `STALE_RECORD` | Skipped | Bản mới cũ hơn/không mới hơn bản đích | C xử lý lúc load | C |
| `ORPHAN_STUDENT` | Reject | `ma_sv` không có trong `known_student_ids` | Loại dòng | B |
| `INVALID_HEADER` | Fatal | Thiếu/sai cột CSV | Dừng batch | A |
| `INVALID_ENCODING` | Fatal | Không đọc được file | Dừng batch | A |
| `DB_UNAVAILABLE` | Fatal | Không kết nối DB | Dừng batch | A/C |
| `UNKNOWN_ERROR` | Fatal | Lỗi không xác định | Dừng batch, log stacktrace | A/C |

Bổ sung của B (đã ghi rõ để review):

| Mã | Mức | Điều kiện | Hành động |
|---|---|---|---|
| `INVALID_VALUE` | Reject | Trường text vượt độ dài model (`ho_ten` > 100, `lop` > 20, `khoa` > 100) | Loại dòng |

`INVALID_VALUE` không thay đổi contract model/DB; chỉ là mã reject mới ở tầng
transform, cần nhóm chốt nếu muốn đưa vào `docs/contracts.md` §9.

---

## 5. Dedup

- Phạm vi: trong cùng một `batch_id`.
- Khóa: `ma_sv` (sinh viên), `ma_giao_dich` (giao dịch).
- Sort: `source_updated_at DESC, row_no DESC`.
- Giữ bản đầu tiên; mỗi bản còn lại tạo:
  - `rule_code = DUPLICATE`
  - `disposition = SUPERSEDED`
  - `reason` ghi rõ `kept row_no=...` và nguồn thời gian đã dùng.
- `source_updated_at = NULL` xếp sau mọi timestamp thật; khi cả nhóm NULL thì
  `row_no DESC` quyết định. Lý do reject ghi rõ `null source_updated_at; row_no DESC fallback`.
- Kết quả deterministic: chạy lại cùng batch cho cùng valid/reject.

Ví dụ:

```text
row 1: SV005, updated_at 2025-01-01
row 2: SV005, updated_at 2025-03-01
row 3: SV005, updated_at 2025-02-01

Kết quả: giữ row 2.
Reject: row 1, row 3 — DUPLICATE / SUPERSEDED — "kept row_no=2".
```

---

## 6. Orphan và warning

- Orphan: payment có `ma_sv` không nằm trong `known_student_ids` → reject
  `ORPHAN_STUDENT`, kể cả khi mọi trường khác hợp lệ.
- Warning: email sai regex không tạo reject; dòng vẫn valid với `email=NULL`.
  Số warning được đếm trong `dq_report["warnings"]["INVALID_EMAIL"]`.
- Fatal: lỗi đọc/ghi DB hoặc lỗi không xác định không được nuốt; pipeline dừng
  batch và ghi `error_message`.

---

## 7. Bất biến số liệu

Với mỗi lần transform:

```text
input_count = valid_count + reject_count
```

- `input_count` = số dòng staging của `batch_id`.
- `valid_count` = số canonical record sau dedup.
- `reject_count` = số `RejectRecord` (gồm REJECTED + SUPERSEDED).
- Không có dòng nào bị mất mà không có reject. `transform.py` raise
  `TransformError` nếu bất biến này vỡ.

---

## 8. Liên kết

- Rule chi tiết + before/after: `docs/quy-tac-du-lieu.md`.
- Bằng chứng chạy thật: `docs/evidence/transform/`.
- Test: `tests/test_rules.py`, `tests/test_transform.py`.
