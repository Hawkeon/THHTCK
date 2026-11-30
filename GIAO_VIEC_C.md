# PHIẾU GIAO VIỆC — C
## Vai trò: Load & Pipeline Engineer
### Chủ đề 02 — ETL đồng bộ và chuẩn hóa dữ liệu

> **File nền:** đọc `NEN_CHUNG.md` trước. Repo đã có sẵn hạ tầng, DDL, contract, config và CLI skeleton; bạn không dựng lại.
> **Đọc thêm:** `README.md`, `docs/contracts.md`, `etl/models.py`, `etl/load.py`, `etl/batch.py`, `etl/pipeline.py`, `etl/__main__.py`, `sql/warehouse/01_schema.sql`.
> **Không cần đọc** các tài liệu kế hoạch khác; file này + `docs/contracts.md` là đủ để làm.

---

## 1. Mục tiêu

Bạn dựng **tầng load, batch audit và pipeline**:

- Đưa canonical records vào `dim_sinh_vien`, `fact_thanh_toan`.
- Ghi reject/superseded/skipped vào `etl_reject`.
- Quản lý vòng đời `etl_batch`: `RUNNING` → `SUCCESS`/`FAILED`.
- Ghép A + B thành pipeline end-to-end.
- Chứng minh:
  - Chạy 2 lần không nhân đôi.
  - Target DB down → batch `FAILED`, không có dữ liệu dở dang.
  - README chạy được từ máy sạch.

**Sau khi bạn xong:** cả nhóm chạy `python -m etl run` và demo được.

---

## 2. Nền đã có sẵn trong repo

| Thành phần | Trạng thái | Ghi chú |
|---|---|---|
| `sql/warehouse/01_schema.sql` | Có | 6 bảng; unique/FK/CHECK |
| `etl/models.py` | Có | `LoadStats`, canonical models |
| `etl/config.py`, `etl/db.py` | Có | `target_connection`, `transaction` |
| `etl/load.py` | Stub | `load_rejects`, `load_students`, `load_payments`, `get_existing_student_ids` |
| `etl/batch.py` | Stub | `create_batch`, `update_batch_counts`, `finish_batch`, `get_batch` |
| `etl/pipeline.py` | Stub | `run(settings, dry_run)` |
| `etl/__main__.py` | Có skeleton | `python -m etl run`, `--dry-run` |
| A | Đang làm | `extract_students`, `extract_payments` |
| B | Đang làm | `transform_students`, `transform_payments`, `build_dq_report`, `rejects_to_rows` |

> Bạn **không** sửa `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py`, `etl/extract.py`, `etl/rules.py`, `etl/transform.py`, `etl/dq.py` mà không báo nhóm.

---

## 3. Sản phẩm phải bàn giao

| ID | Sản phẩm | Nội dung bắt buộc |
|---|---|---|
| C01 | Review DDL | Kiểm tra unique `ma_sv`, `ma_giao_dich`; FK fact → dim; CHECK; index |
| C02 | `etl/load.py` | `load_rejects`, `load_students`, `load_payments`, `get_existing_student_ids` |
| C03 | `etl/batch.py` | `create_batch`, `update_batch_counts`, `finish_batch`, `get_batch` |
| C04 | `etl/pipeline.py` | Orchestrate 10 bước; transaction; rollback; artifacts |
| C05 | `etl/__main__.py` | CLI final: `run`, `--dry-run`, `--config`; exit code 0/1 |
| C06 | `tests/test_load.py` | Insert/update/skip; stale; FK; reject |
| C07 | `tests/test_idempotency.py` | Chạy 2 lần `inserted=0`; sửa 1 bản ghi `updated=1` |
| C08 | `tests/test_failure.py` | Target down/load lỗi → batch FAILED; rollback |
| C09 | `README.md` | Cập nhật trạng thái, cài đặt, chạy, reset, troubleshoot, demo |
| C10 | `scripts/run_demo.ps1`, `reset_demo.ps1` | Một lệnh chạy/reset demo |
| C11 | `docs/test-evidence.md` | Bảng T01–T12, ảnh/log/SQL count |
| C12 | Tích hợp + demo | Merge A/B, sửa interface, chạy end-to-end, hỗ trợ nhóm làm slide |

---

## 4. Thứ tự thi công

### Bước 1 — Review DDL (C01)

Kiểm tra `sql/warehouse/01_schema.sql`:

- [ ] `dim_sinh_vien.ma_sv` unique.
- [ ] `fact_thanh_toan.ma_giao_dich` unique.
- [ ] `fact_thanh_toan.student_sk` FK → `dim_sinh_vien`.
- [ ] `etl_reject.batch_id` FK → `etl_batch`.
- [ ] `CHECK` tiền > 0, trạng thái hợp lệ.
- [ ] Index cho `batch_id`, `ma_sv`, `ma_giao_dich`.

Nếu thiếu, báo nhóm sửa trước khi code load.

### Bước 2 — `load_rejects` (C02)

- Mở `target_connection(settings, autocommit=True)`.
- Với mỗi `RejectRecord`, insert:
  - `batch_id`
  - `source`
  - `row_no`
  - `raw_record` = `json.dumps(reject.raw, ensure_ascii=False)`
  - `rule_code`
  - `reason`
  - `disposition`
- Dùng `executemany` nếu được.
- Trả số dòng đã ghi.
- **Không** dùng chung transaction với load dim/fact: reject phải còn khi load rollback.

### Bước 3 — `load_students` (C02)

Chữ ký đã có `connection: Any | None = None`.

```python
def load_students(students, batch_id, settings=None, connection=None) -> LoadStats:
    ...
```

- Nếu `connection is None`: mở `target_connection(settings)` + `with transaction(conn)`, gọi logic, commit.
- Nếu `connection` được truyền: dùng luôn, **không** commit/rollback/close.
- Lấy map hiện có:
  ```sql
  SELECT ma_sv, source_updated_at FROM dim_sinh_vien;
  ```
- Với mỗi `StudentCanonical`:
  - Chưa có `ma_sv` → insert; `inserted += 1`.
  - Có, và `source_updated_at` mới hơn → update; `updated += 1`.
  - Bằng/cũ hơn → skip; `skipped += 1`; ghi `etl_reject` với `STALE_RECORD` / `SKIPPED`.
- So sánh `None`:
  - Cả hai `None` → skip (tránh update lặp).
  - Incoming `None`, existing có giá trị → skip.
  - Incoming có giá trị, existing `None` → update.
- Insert/update dùng parameterized SQL; không nối chuỗi.
- Khi ghi stale reject trong cùng connection, dùng `student.model_dump(mode="json")` làm `raw`.

### Bước 4 — `load_payments` (C03)

- Tương tự `load_students`; nhận `connection` tùy chọn.
- Lấy map `ma_sv -> student_sk` từ `dim_sinh_vien`.
- Với mỗi `PaymentCanonical`:
  - `ma_sv` không có trong map → `raise LoadError("Missing student_sk for ...")`.
  - Chưa có `ma_giao_dich` → insert; `inserted += 1`.
  - Có, bản mới hơn → update; `updated += 1`.
  - Bằng/cũ hơn → skip; `skipped += 1`; ghi stale reject.
- Không load payment trước student.

### Bước 5 — Batch lifecycle (C03)

- `create_batch`: insert `batch_id`, `run_mode`, `status=RUNNING`, `source_file_hash`; commit ngay.
- `update_batch_counts`: chỉ update các cột được truyền; whitelist cột, không nối chuỗi tùy tiện.
- `finish_batch`: set `status`, `finished_at=NOW()`, `error_message`.
- `get_batch`: trả dict để test/evidence.
- Batch row phải tồn tại kể cả khi pipeline lỗi.

### Bước 6 — Pipeline (C04)

```python
def run(settings=None, dry_run=False) -> int:
    settings = settings or get_settings()
    batch_id = str(uuid.uuid4())
    set_batch_id(batch_id)
    configure_logging(log_file=.../etl.log)
    create_batch(batch_id, run_mode="DRY_RUN" if dry_run else "FULL")
    try:
        # 1. extract
        # 2. transform students
        # 3. known ids = valid students + load.get_existing_student_ids()
        # 4. transform payments
        # 5. load_rejects
        # 6. dry_run? -> skip load
        # 7. load dim + fact in one transaction
        # 8. build DQ report + artifacts
        # 9. finish SUCCESS
        return 0
    except Exception as exc:
        finish_batch(batch_id, "FAILED", str(exc))
        return 1
```

**Transaction pattern:**

```python
with target_connection(settings) as conn:
    with transaction(conn):
        student_stats = load_students(students, batch_id, settings, connection=conn)
        payment_stats = load_payments(payments, batch_id, settings, connection=conn)
```

- Nếu `load_payments` lỗi, `transaction` rollback cả dim + fact.
- `load_rejects` chạy trước transaction, bằng connection riêng.
- Cập nhật batch counts sau khi commit để tránh lock không cần thiết.

**Dry-run:**

- Vẫn extract + transform + ghi reject.
- Không load dim/fact.
- `run_mode=DRY_RUN`; `inserted=0`.
- Vẫn ghi artifact và `finish_batch(SUCCESS)`.

**Artifacts:**

- `artifacts/run_<batch_id>/etl.log`
- `artifacts/run_<batch_id>/landing/` (A ghi)
- `artifacts/run_<batch_id>/dq_report.json` (B trả dict, C ghi)
- `artifacts/run_<batch_id>/rejects.csv` (B trả rows, C ghi)
- `artifacts/run_<batch_id>/counts.json`

### Bước 7 — CLI (C05)

Giữ interface:

```powershell
python -m etl run
python -m etl run --dry-run
python -m etl run --config config/etl.yaml
```

- Exit code 0/1.
- Lỗi ETL dự kiến → log + return 1, không traceback rác.
- Lỗi unexpected → log stacktrace + batch FAILED.

### Bước 8 — Test (C06–C08)

**`test_load.py`:**

- Insert 2 student canonical + 2 payment canonical.
- Chạy lần 1: `inserted=2`.
- Chạy lần 2 cùng dữ liệu: `inserted=0`, `updated=0`, `skipped=2`.
- Sửa 1 email + tăng `source_updated_at`: `updated=1`.
- Payment orphan → `LoadError`.
- Stale record → `skipped`, có reject.

**`test_idempotency.py`:**

- Gọi `run()` lần 1 và lần 2 (cần A/B đã xong).
- So sánh:
  ```sql
  SELECT COUNT(*) FROM dim_sinh_vien;
  SELECT COUNT(*) FROM fact_thanh_toan;
  ```
- Lần 2: `inserted=0`, tổng không đổi.
- Không truncate giữa 2 lần.

**`test_failure.py`:**

- Monkeypatch `load_payments` để raise `LoadError`.
- Gọi `run()`.
- Assert:
  - `etl_batch.status = FAILED`.
  - `dim_sinh_vien` không có bản ghi mới (rollback).
- Test target down: dùng settings trỏ port sai; assert lỗi rõ ràng.

### Bước 9 — README + demo scripts (C09, C10)

Cập nhật `README.md`:

- Trạng thái thực tế: module nào xong.
- Lệnh chạy end-to-end.
- Lệnh reset.
- Troubleshooting.
- Kịch bản demo.

`scripts/run_demo.ps1`:

```powershell
docker compose up -d
python -m etl run
```

`scripts/reset_demo.ps1`:

```powershell
docker compose down -v
docker compose up -d
```

### Bước 10 — Evidence + tích hợp (C11, C12)

- `docs/test-evidence.md`:
  - Bảng T01–T12.
  - Ảnh/log/SQL count.
  - Kết quả thật, không ước lượng.
- Tích hợp A/B:
  - Merge theo thứ tự: DDL → A → B → C.
  - Sửa interface nếu lệch contract.
  - Chạy end-to-end 2 lần.
- Gửi nhóm:
  - `README.md`, `test-evidence.md`, artifact mẫu.
  - Các lỗi còn treo.

---

## 5. Lệnh kiểm tra

```powershell
# Bật DB
docker compose up -d

# Chạy pipeline
python -m etl run

# Chạy lần 2
python -m etl run

# Kiểm tra count
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) AS sv FROM edu_dw.dim_sinh_vien; SELECT COUNT(*) AS tt FROM edu_dw.fact_thanh_toan;"

# Kiểm tra batch
docker compose exec mysql mysql -uetl -petl_password -e "SELECT batch_id, status, inserted, updated, skipped FROM edu_dw.etl_batch ORDER BY started_at DESC LIMIT 5;"

# Test
pytest -q
```

---

## 6. Definition of Done

- [ ] `python -m etl run` chạy thành công từ DB sạch.
- [ ] Chạy lần 2: `inserted = 0`, tổng `dim`/`fact` không đổi.
- [ ] Sửa 1 email nguồn, chạy lại: `updated = 1`, không nhân đôi.
- [ ] Target down: batch `FAILED`, không có bản ghi dở dang.
- [ ] Bad header: extract Fatal, batch `FAILED`.
- [ ] `pytest` pass toàn bộ.
- [ ] README chạy được từ máy sạch.
- [ ] `docs/test-evidence.md` đủ T01–T12.
- [ ] Artifact đủ: log, landing, dq_report, rejects.csv, counts.json.
- [ ] PR được review; không có secret trong repo.

---

## 7. Không được làm

- Không truncate/drop bảng để “chứng minh” idempotency.
- Không sửa rule của B hoặc extract của A.
- Không hard-code mật khẩu.
- Không `except: pass`; lỗi phải log + batch FAILED.
- Không load payment trước student.
- Không tự đổi `models.py`/DDL mà không báo nhóm.
- Không nhận bàn giao thiếu evidence.
- Không commit `.env`.

---

## 8. Bàn giao cho nhóm

Gửi nhóm:

```text
Pipeline chạy end-to-end.
Run 1: batch_id=..., inserted=..., updated=..., skipped=...
Run 2: batch_id=..., inserted=0, total dim/fact không đổi.
Failure: target down -> batch FAILED; rollback OK.
Artifact: artifacts/run_<id>/...
README: đã cập nhật.
Known issues: ...
```

Nhóm sẽ dùng số liệu này cho báo cáo, slide và checklist nộp.

---

## 9. Câu hỏi phải trả lời được

1. Upsert SCD1 hoạt động thế nào?
2. Chứng minh idempotency bằng gì?
3. Transaction/rollback xử lý ra sao?
4. Nếu load lỗi giữa chừng thì dữ liệu đích thế nào?
5. Vì sao không truncate bảng trước khi nạp?

---

## 10. Mốc thời gian

| Mốc | Việc | Hạn |
|---|---|---|
| M1 | Review DDL, đọc contract | Cuối tuần 1 |
| M2 | C02–C05: load, batch, pipeline skeleton | Cuối tuần 2 |
| M3 | C06–C11: test, README, evidence, end-to-end | Tuần 3 |
| M4 | C12: tích hợp, demo, video | Tuần 4 |

> Khi bị block quá 30 phút: gửi nhóm lỗi + file + lệnh đã chạy. Không tự đổi contract.
