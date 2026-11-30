# PHIẾU GIAO VIỆC — A
## Vai trò: Source & Extract Engineer
### Chủ đề 02 — ETL đồng bộ và chuẩn hóa dữ liệu

> **File nền:** đọc `NEN_CHUNG.md` trước. Repo đã có sẵn hạ tầng, DDL, contract, config và CLI skeleton; bạn không dựng lại.
> **Đọc thêm:** `README.md`, `docs/contracts.md`, `etl/models.py`, `etl/extract.py`, `sql/warehouse/01_schema.sql`.
> **Không cần đọc** các tài liệu kế hoạch khác; file này + `docs/contracts.md` là đủ để làm.

---

## 1. Mục tiêu

Bạn dựng **tầng nguồn và extract**:

- Tạo bộ dữ liệu giả lập 60 sinh viên + 60 giao dịch, có đủ dữ liệu sạch và dữ liệu bẩn.
- Dựng MySQL nguồn `payment_db.thanh_toan`.
- Đưa dữ liệu thô từ CSV và MySQL vào:
  - `artifacts/run_<batch_id>/landing/`
  - `edu_dw.stg_sinh_vien`
  - `edu_dw.stg_thanh_toan`
- Xử lý lỗi cấp nguồn: file sai header, file rỗng, BOM/encoding, MySQL nguồn tắt.

**Sau khi bạn xong:** B đọc được staging và chạy transform mà không cần mở CSV/MySQL nguồn, không cần hỏi bạn.

---

## 2. Nền đã có sẵn trong repo

| Thành phần | Trạng thái | Ghi chú |
|---|---|---|
| Repo skeleton | Có | `etl/`, `sql/`, `tests/`, `data/`, `artifacts/` |
| Docker MySQL 8 | Có | `docker-compose.yml`; 2 schema `payment_db`, `edu_dw` |
| Bảng staging | Có | `edu_dw.stg_sinh_vien`, `edu_dw.stg_thanh_toan` |
| `etl/models.py` | Có | Contract dữ liệu |
| `etl/config.py` | Có | `load_settings()`, `get_settings()` |
| `etl/db.py` | Có | `source_connection`, `target_connection`, `transaction` |
| `etl/logging.py` | Có | `configure_logging`, `set_batch_id`, `get_logger` |
| `etl/extract.py` | Stub | Có 2 hàm với `NotImplementedError` |
| Auto-init nguồn | Có | `docker/mysql/init/20-source.sh` tự chạy `sql/source/01_schema.sql`, `02_seed.sql` khi volume mới |

> Bạn **không** sửa `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py`.

---

## 3. Sản phẩm phải bàn giao

| ID | Sản phẩm | Nội dung bắt buộc |
|---|---|---|
| A01 | `docs/mock-data-spec.md` | Bảng phân bố 60 SV + 60 giao dịch: hợp lệ, trùng, sai ngày, thiếu trường, tiền âm, orphan; mã lỗi tương ứng |
| A02 | `scripts/gen_mock_data.py` | Sinh CSV + SQL seed; `random.seed(42)`; chạy lại cho cùng kết quả; không dùng dữ liệu thật |
| A03 | `sql/source/01_schema.sql` | Tạo `payment_db.thanh_toan`; cột thô `VARCHAR` để mô phỏng dữ liệu bẩn |
| A04 | `sql/source/02_seed.sql` | 60 giao dịch, có đủ case lỗi; khớp mã sinh viên với CSV |
| A05 | `data/raw/sinh_vien.csv` | 60 sinh viên, 7 cột, UTF-8, có đủ case lỗi |
| A06 | `etl/extract.py` | `extract_students`, `extract_payments`; landing + staging; xử lý BOM/header/DB down |
| A07 | `tests/test_extract.py` | Tối thiểu 6 case: header sai, file rỗng, BOM, sai delimiter, DB down, happy path |
| A08 | `docs/nguon-du-lieu.md` | Mô tả nguồn, schema, giả định, cách sinh dữ liệu, số lượng |
| A09 | Evidence | Ảnh count nguồn, landing files, staging count, log extract thành công/lỗi |

---

## 4. Thứ tự thi công

### Bước 1 — Đọc contract

- Đọc `docs/contracts.md` mục 4 (staging), mục 6 (signatures), mục 9 (mã reject).
- Đọc `sql/warehouse/01_schema.sql` để biết cột staging.
- Ghi lại thắc mắc, hỏi nhóm trước khi code.

### Bước 2 — Lập spec dữ liệu bẩn (A01)

Điền bảng ví dụ:

| Nguồn | Loại | Số lượng | Ví dụ | Mã lỗi |
|---|---|---|---|---|
| CSV | Hợp lệ | 50 | `SV001`, `15/03/2004` | — |
| CSV | Trùng `ma_sv` | 4 | 2 dòng `SV005` | `DUPLICATE` |
| CSV | Sai ngày | 2 | `31/02/2024` | `INVALID_DATE` |
| CSV | Thiếu `ma_sv` | 2 | dòng rỗng | `MISSING_REQUIRED_FIELD` |
| CSV | Email sai | 1 | `abc@` | `INVALID_EMAIL` (warning) |
| MySQL | Hợp lệ | 50 | `GD000001` | — |
| MySQL | Trùng `ma_giao_dich` | 4 | 2 dòng `GD000005` | `DUPLICATE` |
| MySQL | Tiền âm | 2 | `-500000` | `INVALID_AMOUNT` |
| MySQL | Sai ngày | 2 | `31/02/2025` | `INVALID_DATE` |
| MySQL | Orphan | 2 | `SV999` | `ORPHAN_STUDENT` |

> Tổng mỗi nguồn đúng 60; số valid + invalid + duplicate = 60. Ghi rõ để B đối soát.

### Bước 3 — Viết generator (A02)

- Dùng `csv.DictWriter` cho CSV, `utf-8` (có thể thêm một file BOM để test).
- Sinh SQL seed với `INSERT INTO thanh_toan (...) VALUES (...);`.
- Seed cố định: `random.seed(42)`.
- Không dùng tên/email thật; dùng `example.edu.vn`.
- Sinh mã sinh viên từ `SV001` đến `SV060`.
- Đảm bảo payment tham chiếu đúng sinh viên, trừ 2 orphan cố ý.

### Bước 4 — Dựng MySQL nguồn (A03, A04)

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

- File `01_schema.sql` nên có `USE payment_db;` hoặc để script init truyền database.
- File `02_seed.sql` chèn 60 dòng.
- Kiểm tra:

```powershell
docker compose down -v
docker compose up -d
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) FROM payment_db.thanh_toan;"
```

### Bước 5 — Extract CSV (A06)

Viết `extract_students(batch_id, settings=None)`:

1. Lấy `settings = settings or get_settings()`.
2. Mở `settings.paths.student_csv` với `encoding="utf-8-sig"` để xử lý BOM.
3. Kiểm tra header đúng 7 cột:
   `ma_sv, ho_ten, ngay_sinh, email, lop, khoa, updated_at`.
4. Sai header → `raise ExtractError("INVALID_HEADER: ...")`.
5. Tính SHA-256 của file.
6. Copy file vào `artifacts/run_<batch_id>/landing/students.csv`.
7. Mở connection tới `edu_dw` bằng `target_connection(settings)`.
8. Insert từng dòng vào `stg_sinh_vien` với `batch_id`, `row_no`, các cột `_raw`, `raw_line`.
9. Commit; trả số dòng đã insert.
10. Log: `batch_id`, số dòng, hash, file path.

**Lưu ý:** không chuẩn hóa gì ở bước này. `ma_sv_raw` giữ nguyên `" sv-1 "`.

### Bước 6 — Extract MySQL (A06)

Viết `extract_payments(batch_id, settings=None)`:

1. Mở `source_connection(settings)`.
2. Query toàn bộ `thanh_toan` (hoặc incremental theo `updated_at` nếu còn thời gian).
3. Ghi JSONL vào `artifacts/run_<batch_id>/landing/payments.jsonl`.
4. Insert thô vào `stg_thanh_toan` với `raw_json`.
5. DB nguồn tắt → `raise ExtractError("DB_UNAVAILABLE: ...")`.
6. Trả số dòng.

### Bước 7 — Viết test (A07)

Tối thiểu:

| Case | Cách làm | Kỳ vọng |
|---|---|---|
| Happy path | File CSV 3 dòng hợp lệ | Insert đủ 3 dòng staging |
| Thiếu header | File chỉ có dữ liệu | `ExtractError` mã `INVALID_HEADER` |
| File rỗng | File 0 byte | `ExtractError` |
| BOM | File UTF-8-SIG | Đọc được, không lỗi tên cột |
| Sai delimiter | Dùng `;` | `ExtractError`/không đọc được |
| DB down | Settings trỏ port sai | `ConfigError`/`ExtractError` rõ ràng |

- Dùng `dataclasses.replace(settings, paths=...)` để tạo settings tạm.
- Không cần test 60 dòng trong unit test; dùng file fixture nhỏ.

### Bước 8 — Viết tài liệu + evidence (A08, A09)

- `docs/nguon-du-lieu.md`: mô tả CSV, MySQL, số lượng, case lỗi, giả định.
- `docs/evidence/extract/`: ảnh count, landing, staging, log lỗi.

### Bước 9 — Bàn giao cho B

Gửi B:

```text
Staging đã có 60 + 60 dòng.
batch_id mẫu: <uuid>
Các case lỗi đã cài: ...
Cột staging: theo docs/contracts.md.
Lệnh kiểm tra: ...
```

---

## 5. Lệnh kiểm tra

```powershell
# Reset DB nguồn + đích
docker compose down -v
docker compose up -d

# Kiểm tra nguồn
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) AS so_giao_dich FROM payment_db.thanh_toan;"

# Kiểm tra staging sau khi extract
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) AS sv FROM edu_dw.stg_sinh_vien; SELECT COUNT(*) AS tt FROM edu_dw.stg_thanh_toan;"

# Chạy test
pytest tests/test_extract.py -q
```

Nếu chưa cài pytest:

```powershell
python -m pip install -r requirements.txt
```

---

## 6. Definition of Done

- [ ] `pytest tests/test_extract.py` pass.
- [ ] `stg_sinh_vien` có đúng 60 dòng; `stg_thanh_toan` đúng 60 dòng.
- [ ] Mỗi dòng staging có `batch_id`, `row_no`, raw data.
- [ ] File sai header → `ExtractError`, không insert dòng nào.
- [ ] MySQL nguồn tắt → lỗi rõ ràng, không treo.
- [ ] Landing files tồn tại và khớp số dòng.
- [ ] B đọc được staging mà không cần hỏi A.
- [ ] PR được 1 người review.
- [ ] Evidence nằm trong `docs/evidence/extract/`.

---

## 7. Không được làm

- Không chuẩn hóa mã SV/ngày/tiền — đó là việc của B.
- Không ghi vào `dim_sinh_vien`, `fact_thanh_toan`.
- Không sửa `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py`.
- Không hard-code mật khẩu; dùng `.env`.
- Không tự sửa dữ liệu nguồn để “cho đẹp”; giữ nguyên dữ liệu bẩn.
- Không dùng dữ liệu cá nhân thật.
- Không `except: pass`.

---

## 8. Bàn giao

- PR từ `feat/A-extract` → `dev`, tiêu đề:
  `feat(extract): source data and extractors`.
- Kèm:
  - Mô tả ngắn.
  - Lệnh chạy.
  - Kết quả count.
  - Link evidence.
- Demo 5 phút cho B + nhóm:
  CSV/MySQL nguồn → landing → staging.

---

## 9. Câu hỏi phải trả lời được

1. Vì sao cần landing và staging thay vì đọc thẳng vào transform?
2. BOM/encoding tiếng Việt xử lý thế nào?
3. Làm sao biết extract đủ 60 dòng?
4. Nếu CSV tăng lên 1 triệu dòng thì sửa gì?
5. Nếu nguồn MySQL đổi schema thì phát hiện thế nào?

---

## 10. Mốc thời gian

| Mốc | Việc | Hạn |
|---|---|---|
| M1 | A01–A04: spec, generator, MySQL nguồn | Cuối tuần 1 |
| M2 | A05–A09: CSV, extract, test, tài liệu, evidence | Cuối tuần 2 |
| M3 | Hỗ trợ tích hợp, sửa case thiếu | Tuần 3 |
| M4 | Viết phần báo cáo + demo extract | Tuần 4 |

> Khi bị block quá 30 phút: gửi nhóm lỗi + file + lệnh đã chạy. Không tự đổi contract.
