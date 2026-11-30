# NỀN CHUNG — ĐỌC TRƯỚC KHI LÀM
## Chủ đề 02 — ETL đồng bộ và chuẩn hóa dữ liệu

> **Đây là file nền.**
> Repo đã có sẵn hạ tầng, schema, contract và skeleton. Bạn **không dựng lại nền**.
> Nhiệm vụ của bạn nằm trong `GIAO_VIEC_A.md`, `GIAO_VIEC_B.md` hoặc `GIAO_VIEC_C.md`.

---

## 1. Đã có sẵn trong repo

| Thành phần | File / vị trí | Ghi chú |
|---|---|---|
| Repo + Git | `main`, `dev`, `feat/A-extract`, `feat/B-transform`, `feat/C-load` | Mỗi người làm trên nhánh của mình |
| Docker MySQL 8 | `docker-compose.yml` | 1 container, 2 schema `payment_db`, `edu_dw` |
| DDL kho đích | `sql/warehouse/01_schema.sql` | 6 bảng: 2 staging, dim, fact, batch, reject |
| Contract dữ liệu | `etl/models.py` | `StudentCanonical`, `PaymentCanonical`, `RejectRecord`, `TransformResult`, `LoadStats` |
| Config | `config/etl.yaml`, `.env.example` | Đường dẫn, regex, định dạng ngày |
| DB helper | `etl/db.py` | `source_connection`, `target_connection`, `transaction` |
| Logging | `etl/logging.py` | Log có `batch_id` |
| CLI | `etl/__main__.py` | `python -m etl run`, `--dry-run`, `--config` |
| Module stubs | `etl/extract.py`, `rules.py`, `transform.py`, `dq.py`, `load.py`, `batch.py`, `pipeline.py` | Có chữ ký hàm, chờ triển khai |
| Tài liệu contract | `docs/contracts.md` | Staging columns, function signatures, mã reject, quy tắc |
| Hướng dẫn chạy | `README.md` | Cài đặt, chạy, reset, troubleshooting |

---

## 2. Chưa có — đúng phần bạn phải làm

| Phần | Người làm | File việc |
|---|---|---|
| Mock data, MySQL nguồn, extract CSV/MySQL | **A** | `GIAO_VIEC_A.md` |
| Rule chuẩn hóa, validate, dedup, DQ report | **B** | `GIAO_VIEC_B.md` |
| Load dim/fact, batch, pipeline, test idempotency | **C** | `GIAO_VIEC_C.md` |

---

## 3. Cách chạy nền

Chỉ chạy sau khi bạn đã mở Docker Desktop.

```powershell
Copy-Item .env.example .env
docker compose up -d --wait
python -m pip install -r requirements.txt
python -m etl --help
pytest -q
```

Kiểm tra DB:

```powershell
docker compose exec mysql mysql -uetl -petl_password -e "SHOW TABLES FROM edu_dw;"
```

Reset sạch:

```powershell
docker compose down -v
docker compose up -d --wait
```

> `down -v` xóa toàn bộ dữ liệu. Không dùng giữa hai lần chạy chứng minh idempotency.

---

## 4. File nào không tự sửa

Các file sau là **contract/nền chung**:

- `etl/models.py`
- `sql/warehouse/01_schema.sql`
- `etl/config.py`
- `etl/db.py`
- `etl/logging.py`
- `docs/contracts.md`

Muốn đổi: báo nhóm, ghi vào `docs/decision-log.md`, cập nhật test trước, rồi mới merge.

---

## 5. Contract tóm tắt

### 5.1. Staging

| Bảng | Cột chính |
|---|---|
| `stg_sinh_vien` | `batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw, lop_raw, khoa_raw, updated_at_raw, raw_line` |
| `stg_thanh_toan` | `batch_id, row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw, ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json` |

### 5.2. Function signatures

```python
def extract_students(batch_id: str, settings: Settings | None = None) -> int: ...
def extract_payments(batch_id: str, settings: Settings | None = None) -> int: ...
def transform_students(batch_id: str, settings: Settings | None = None) -> TransformResult: ...
def transform_payments(batch_id: str, known_student_ids: set[str], settings: Settings | None = None) -> TransformResult: ...
def load_rejects(rejects: list[RejectRecord], batch_id: str, settings: Settings | None = None) -> int: ...
def load_students(students: list[StudentCanonical], batch_id: str, settings: Settings | None = None, connection: Any | None = None) -> LoadStats: ...
def load_payments(payments: list[PaymentCanonical], batch_id: str, settings: Settings | None = None, connection: Any | None = None) -> LoadStats: ...
def build_dq_report(students: TransformResult, payments: TransformResult, load_stats: dict) -> dict: ...
```

### 5.3. Mã reject chính

`MISSING_REQUIRED_FIELD`, `INVALID_STUDENT_ID`, `INVALID_PAYMENT_ID`, `INVALID_DATE`, `FUTURE_DATE`, `INVALID_AMOUNT`, `INVALID_SEMESTER`, `INVALID_STATUS`, `INVALID_EMAIL` (warning), `DUPLICATE`, `STALE_RECORD`, `ORPHAN_STUDENT`, `INVALID_HEADER`, `INVALID_ENCODING`, `DB_UNAVAILABLE`, `UNKNOWN_ERROR`.

Chi tiết: `docs/contracts.md` mục 9.

---

## 6. Quy tắc làm việc

1. Mỗi người làm trên nhánh riêng; PR nhỏ, 1 người review.
2. Không commit `.env`, không hard-code mật khẩu.
3. Không truncate bảng để chứng minh idempotency.
4. Mọi bản ghi bị loại phải vào `etl_reject`.
5. Hàm trong `extract/transform/load` không `print`, không `sys.exit`.
6. Mỗi task xong phải có test hoặc bằng chứng chạy thật.
7. Số liệu trong báo cáo phải lấy từ lần chạy thật, không ước lượng.

---

## 7. Đọc tiếp

1. `docs/contracts.md` — contract đầy đủ.
2. `README.md` — cài đặt, chạy, reset.
3. Phiếu việc của bạn:
   - A: `GIAO_VIEC_A.md`
   - B: `GIAO_VIEC_B.md`
   - C: `GIAO_VIEC_C.md`
