# NGUỒN DỮ LIỆU VÀ TẦNG EXTRACT — STREAM A

> Tài liệu bàn giao cho B và C. Số liệu dưới đây lấy từ lần chạy thật ngày
> 2026-12-01; evidence nằm trong `docs/evidence/extract/`.

---

## 1. Hai nguồn dữ liệu

| Nguồn | Vị trí | Số dòng | Định dạng |
|---|---|---:|---|
| Academic | `data/raw/sinh_vien.csv` | 60 | CSV, 7 cột, UTF-8 (không BOM) |
| Finance | `payment_db.thanh_toan` | 60 | MySQL 8, cột thô `VARCHAR`, `updated_at DATETIME` |

Dữ liệu hoàn toàn giả lập, sinh bằng `scripts/gen_mock_data.py` với
`random.seed(42)`. Không có thông tin cá nhân thật; email dùng `example.edu.vn`.

---

## 2. Nguồn CSV

### 2.1. Định dạng

```text
ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at
```

- Header đúng 7 cột, đúng thứ tự. Extract so khớp chính xác sau khi strip
  khoảng trắng và xử lý BOM.
- File ghi UTF-8 **không BOM**; extractor đọc bằng `utf-8-sig` nên chấp nhận cả
  file có BOM (đã test).
- 60 dòng dữ liệu, giá trị thô được giữ nguyên (kể cả ` sv-1 `, `31/02/2024`,
  chuỗi rỗng).
- SHA-256 của file hiện tại:
  `1d51c22811e1fd6bbed1d6031065d1b8381d584a11a336ff387ab1676d8c06e5`.

### 2.2. Phân bố dữ liệu bẩn

Tổng 60 dòng: 51 dòng nạp hợp lệ sau dedup, 7 reject, 2 superseded.
Chi tiết từng dòng xem `docs/mock-data-spec.md`.

| Nhóm | Số dòng | Mã lỗi dự kiến |
|---|---:|---|
| Hợp lệ + biến thể chuẩn hóa | 50 | — |
| Trùng `ma_sv` (bản mới) | 2 | `DUPLICATE` |
| Sai ngày sinh | 2 | `INVALID_DATE` |
| Thiếu `ma_sv` | 2 | `MISSING_REQUIRED_FIELD` |
| Sai mã sinh viên | 1 | `INVALID_STUDENT_ID` |
| Email sai | 1 | `INVALID_EMAIL` (warning) |
| Ngày sinh tương lai | 1 | `FUTURE_DATE` |
| Thiếu `ho_ten` | 1 | `MISSING_REQUIRED_FIELD` |

---

## 3. Nguồn MySQL

### 3.1. Schema

File: `sql/source/01_schema.sql`.

```sql
CREATE TABLE thanh_toan (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  ma_giao_dich VARCHAR(20) NOT NULL,
  ma_sinh_vien VARCHAR(20) NOT NULL,
  so_tien VARCHAR(30) NOT NULL,
  ngay_thanh_toan VARCHAR(20) NOT NULL,
  hoc_ky VARCHAR(20) NOT NULL,
  trang_thai VARCHAR(20) NOT NULL,
  updated_at DATETIME NOT NULL
);
```

- Cột nghiệp vụ là `VARCHAR` để mô phỏng nguồn bẩn; B chuẩn hóa và validate.
- `id` chỉ dùng để sắp xếp ổn định (`ORDER BY id`), **không** đưa vào
  `raw_json`/landing.
- Seed: `sql/source/02_seed.sql` — `DELETE FROM thanh_toan` rồi chèn đúng 60
  dòng, nên chạy lại cho cùng trạng thái dữ liệu.

### 3.2. Phân bố dữ liệu bẩn

Tổng 60 dòng: 47 dòng nạp hợp lệ sau dedup, 11 reject, 2 superseded.

| Nhóm | Số dòng | Mã lỗi dự kiến |
|---|---:|---|
| Hợp lệ + biến thể chuẩn hóa | 47 | — |
| Trùng `ma_giao_dich` (bản mới) | 2 | `DUPLICATE` |
| Tiền âm | 2 | `INVALID_AMOUNT` |
| Sai ngày thanh toán | 2 | `INVALID_DATE` |
| Orphan (`SV999`) | 2 | `ORPHAN_STUDENT` |
| Sai mã giao dịch | 1 | `INVALID_PAYMENT_ID` |
| Sai học kỳ | 1 | `INVALID_SEMESTER` |
| Sai trạng thái | 1 | `INVALID_STATUS` |
| Ngày thanh toán tương lai | 1 | `FUTURE_DATE` |
| Thiếu `so_tien` | 1 | `MISSING_REQUIRED_FIELD` |

---

## 4. Sinh dữ liệu và nạp nguồn

```bash
# Sinh CSV + SQL seed (deterministic)
python scripts/gen_mock_data.py

# Áp schema + seed vào MySQL đang chạy
docker exec -i etl_mysql mysql -uetl -petl_password payment_db \
  < sql/source/01_schema.sql
docker exec -i etl_mysql mysql -uetl -petl_password payment_db \
  < sql/source/02_seed.sql

# Kiểm tra
docker exec etl_mysql mysql -uetl -petl_password \
  -e "SELECT COUNT(*) FROM payment_db.thanh_toan;"
```

Chạy generator hai lần cho ra file giống hệt từng byte:
`students.csv` hash `1d51c228...`, `02_seed.sql` hash `e8918748...`
(evidence: `docs/evidence/extract/generator_determinism.txt`).

> Trên volume mới, `docker/mysql/init/20-source.sh` tự áp hai file SQL này vào
> `payment_db` khi container khởi tạo lần đầu.

---

## 5. Tầng extract

### 5.1. `extract_students(batch_id, settings=None) -> int`

1. Lấy `settings` (mặc định `get_settings()`).
2. Đọc file bằng `utf-8-sig`; lỗi đọc/giải mã → `ExtractError` mã
   `INVALID_ENCODING`.
3. Kiểm tra header đúng 7 cột; file rỗng hoặc sai header → `ExtractError` mã
   `INVALID_HEADER` và **không insert dòng nào**.
4. Tính SHA-256 của file gốc.
5. Copy nguyên bytes vào
   `artifacts/run_<batch_id>/landing/students.csv`.
6. Insert từng dòng thô vào `edu_dw.stg_sinh_vien` với `batch_id`, `row_no`,
   các cột `_raw`, `raw_line`; commit.
7. Trả về số dòng đã insert; log `batch_id`, số dòng, hash, đường dẫn.

Không chuẩn hóa, không validate dữ liệu dòng. Dòng trống (blank line) bị bỏ
qua và không tính vào `row_no`.

### 5.2. `extract_payments(batch_id, settings=None) -> int`

1. Kết nối `payment_db`; lỗi kết nối/truy vấn → `ExtractError` mã
   `DB_UNAVAILABLE`.
2. Query toàn bộ bảng theo thứ tự chèn:
   `SELECT ma_giao_dich, ma_sinh_vien, so_tien, ngay_thanh_toan, hoc_ky,
   trang_thai, updated_at FROM thanh_toan ORDER BY id`.
3. Ghi JSONL vào `artifacts/run_<batch_id>/landing/payments.jsonl`
   (mỗi dòng một JSON, key sắp xếp cố định, UTF-8).
4. Insert thô vào `edu_dw.stg_thanh_toan` với `raw_json`; commit.
5. Trả về số dòng; log `batch_id`, số dòng, bảng nguồn, landing path.

`updated_at` được serialize thành `YYYY-MM-DD HH:MM:SS` trong JSONL/staging để
ổn định giữa các lần chạy.

### 5.3. Ánh xạ lỗi

| Tình huống | Exception | Mã trong message |
|---|---|---|
| File CSV không đọc được / không phải UTF-8 | `ExtractError` | `INVALID_ENCODING` |
| File rỗng, thiếu header, sai cột, sai delimiter | `ExtractError` | `INVALID_HEADER` |
| Không kết nối được MySQL nguồn/đích, query/insert lỗi | `ExtractError` | `DB_UNAVAILABLE` |

Không có `except: pass`; mọi lỗi DB đều được bọc lại kèm message gốc.

### 5.4. Landing và staging

```text
artifacts/run_<batch_id>/
└── landing/
    ├── students.csv    # bản sao byte-for-byte của CSV nguồn
    └── payments.jsonl  # 1 JSON / dòng, đúng thứ tự id
```

- Staging: `edu_dw.stg_sinh_vien`, `edu_dw.stg_thanh_toan` theo
  `docs/contracts.md` mục 4.
- `row_no`: CSV bắt đầu từ 1 theo thứ tự bản ghi; payments bắt đầu từ 1 theo
  `ORDER BY id`.
- B đọc staging theo `batch_id`, không cần mở lại CSV/MySQL nguồn.

---

## 6. Kết quả chạy mẫu (thật)

Batch mẫu: `a0000000-1111-4aaa-8aaa-000000000001`.

| Kiểm tra | Kết quả |
|---|---|
| `extract_students` trả về | 60 |
| `extract_payments` trả về | 60 |
| `stg_sinh_vien` theo batch | 60 |
| `stg_thanh_toan` theo batch | 60 |
| `payment_db.thanh_toan` | 60 |
| Landing `students.csv` | 61 dòng (1 header + 60 dữ liệu) |
| Landing `payments.jsonl` | 60 dòng |

Lệnh kiểm tra:

```bash
docker exec etl_mysql mysql -uetl -petl_password \
  -e "SELECT COUNT(*) FROM payment_db.thanh_toan;"
docker exec etl_mysql mysql -uetl -petl_password \
  -e "SELECT batch_id, COUNT(*) FROM edu_dw.stg_sinh_vien GROUP BY batch_id;"
docker exec etl_mysql mysql -uetl -petl_password \
  -e "SELECT batch_id, COUNT(*) FROM edu_dw.stg_thanh_toan GROUP BY batch_id;"
```

Gọi extract thủ công (ví dụ khi C chưa có pipeline):

```python
from etl.config import load_settings
from etl.extract import extract_students, extract_payments

settings = load_settings()
batch_id = "a0000000-1111-4aaa-8aaa-000000000001"
print(extract_students(batch_id, settings))
print(extract_payments(batch_id, settings))
```

---

## 7. Giả định và giới hạn

- **Full snapshot**: mỗi lần extract đọc toàn bộ nguồn. Incremental theo
  `updated_at` là optional (P05) và chưa triển khai.
- **Không dedup/validate ở extract**: dữ liệu bẩn được giữ nguyên để B xử lý.
- **Missing field ở MySQL**: các cột nguồn `NOT NULL`, nên case thiếu trường
  được mô phỏng bằng chuỗi rỗng (`so_tien = ''`), không phải `NULL`.
- **id nguồn không vào landing**: `id` chỉ dùng `ORDER BY`; nhờ vậy reseed
  không làm thay đổi nội dung landing.
- **Batch mẫu được giữ lại** trong staging để B/C kiểm tra; test dùng
  `batch_id` riêng và chỉ xóa dòng do test tạo.
- Code hiện đọc toàn bộ file/rows vào bộ nhớ — phù hợp demo 60 dòng.

---

## 8. Trả lời câu hỏi bàn giao

1. **Vì sao cần landing và staging?**
   Landing giữ bản sao bất biến của nguồn để audit/replay và so hash; staging
   tách dữ liệu thô khỏi nguồn sống, cho B chạy lại transform trên cùng một
   `batch_id` mà không phụ thuộc CSV/MySQL nguồn.
2. **BOM/encoding tiếng Việt xử lý thế nào?**
   Đọc bằng `utf-8-sig` (tự bỏ BOM), ghi landing/staging bằng UTF-8; bytes
   không hợp lệ → `INVALID_ENCODING`, dừng batch.
3. **Làm sao biết extract đủ 60 dòng?**
   Hàm trả về số dòng insert; log ghi số dòng + SHA-256; đối chiếu
   `SELECT COUNT(*) ... WHERE batch_id = ...` (60) và `wc -l` landing
   (61 dòng gồm header / 60 JSONL).
4. **CSV tăng lên 1 triệu dòng thì sửa gì?**
   Stream từng dòng thay vì `read_bytes`/`splitlines`; hash theo chunk; insert
   theo lô (batch `executemany` vài nghìn dòng/lô); cân nhắc `LOAD DATA
   LOCAL INFILE`; tăng `max_allowed_packet`/timeout; incremental theo
   `updated_at` nếu nguồn hỗ trợ.
5. **Nguồn MySQL đổi schema thì phát hiện thế nào?**
   Query dùng danh sách cột tường minh; cột mất/đổi tên làm MySQL báo lỗi,
   extract bọc thành `ExtractError` với message rõ và batch fail thay vì âm
   thầm lệch dữ liệu. Khi có nhu cầu, thêm bước kiểm tra
   `information_schema.columns` trước khi extract.

---

## 9. Evidence

| File | Nội dung |
|---|---|
| `docs/evidence/extract/source_count.txt` | Count nguồn MySQL = 60 |
| `docs/evidence/extract/generator_determinism.txt` | Hash trước/sau khi sinh lại |
| `docs/evidence/extract/extract_success.txt` | Log extract thành công 60 + 60 |
| `docs/evidence/extract/landing_files.txt` | Danh sách, số dòng, hash landing |
| `docs/evidence/extract/staging_count.txt` | Count staging theo batch, trước/sau test |
| `docs/evidence/extract/extract_errors.txt` | Lỗi header và DB down thật |
| `docs/evidence/extract/pytest_extract.txt` | Kết quả pytest 9/9 |
