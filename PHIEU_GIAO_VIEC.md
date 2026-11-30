# PHIẾU GIAO VIỆC — CHỦ ĐỀ 02
## Nhóm ETL: Lead + A + B + C

> **Phiếu chi tiết đã tách riêng:**
> - A: `GIAO_VIEC_A.md`
> - B: `GIAO_VIEC_B.md`
> - C: `GIAO_VIEC_C.md`
>
> File này là bản tổng hợp/ôn tập. Khi giao việc, gửi phiếu chi tiết tương ứng.

> **Cách dùng tài liệu này**
> - Bạn là **Lead**: đọc Mục 0, dựng xong nền, rồi gửi Mục 1 / 2 / 3 cho A / B / C.
> - Mỗi thành viên chỉ cần đọc: **Mục 0** (nền chung), **phần của mình**, **Mục 4** (bàn giao), **Mục 5** (quy tắc làm việc).
> - Bản kế hoạch đầy đủ 73 quyết định: `KE_HOACH_TRIEN_KHAI.md`.
> - Tài liệu này là **bản giao việc**, không phải báo cáo lý thuyết.

---

## 0. NHIỆM VỤ CỦA BẠN — LEAD: DỰNG NỀN TRƯỚC KHI GIAO VIỆC

### 0.1. Nền tảng kỹ thuật chốt cho cả nhóm

| Thành phần | Chọn | Ghi chú |
|---|---|---|
| Hệ điều hành | Windows 10/11 + Docker Desktop/WSL2, hoặc Ubuntu VM | Cả nhóm dùng cùng một cách chạy |
| Python | 3.11+ | Dùng `venv`, không cài global bừa |
| Database | MySQL 8.0 trong Docker | 1 container, 2 schema: `payment_db`, `edu_dw` |
| Dữ liệu nguồn | CSV UTF-8 + SQL seed | Không dùng dữ liệu cá nhân thật |
| Thư viện | `pymysql`, `pydantic` v2, `pytest`, `PyYAML`, `python-dotenv` | Không dùng pandas |
| Công cụ | Git, VS Code, DBeaver/MySQL Workbench, PowerShell | Postman/RabbitMQ/Odoo không cần cho đề này |
| Repo | Một repo duy nhất | Không mỗi người một repo riêng |

> **Nguyên tắc nền:** A, B, C không tự dựng hệ thống riêng. Tất cả cùng dùng **một repo, một MySQL, một bộ contract**. Ai làm lệch contract là Lead dừng lại, sửa trước khi merge.

### 0.2. Bạn — Lead — phải dựng những gì

| ID | Việc | Sản phẩm | Xong khi | Hạn |
|---|---|---|---|---|
| L01 | Tạo repo skeleton | `.gitignore`, `requirements.txt`, `.env.example`, thư mục `etl/`, `sql/`, `tests/`, `docs/`, `data/`, `artifacts/` | `git status` sạch; `pip install -r requirements.txt` chạy | M0 |
| L02 | Dựng MySQL bằng Docker | `docker-compose.yml`: MySQL 8.0, port 3306, healthcheck, volume, init script tạo `payment_db`, `edu_dw`, user `etl` | `docker compose up -d`; `SHOW DATABASES` thấy 2 schema | M0 |
| L03 | Dựng DDL kho đích | `sql/warehouse/01_schema.sql`: `stg_sinh_vien`, `stg_thanh_toan`, `dim_sinh_vien`, `fact_thanh_toan`, `etl_batch`, `etl_reject` | Chạy trên DB trống không lỗi; có unique/FK/index | M1 |
| L04 | Chốt hợp đồng dữ liệu | `etl/models.py`: `StudentCanonical`, `PaymentCanonical`, `RejectRecord`, `TransformResult`, `LoadStats` | A/B/C import được; không ai tự sửa | M1 |
| L05 | Dựng hạ tầng code dùng chung | `etl/config.py`, `etl/db.py`, `etl/logging.py` | Đọc `.env` + YAML; kết nối DB; log có batch_id | M1 |
| L06 | Chốt config | `config/etl.yaml`, `.env.example` | Không có secret trong repo; key rõ ràng | M1 |
| L07 | Dựng khung CLI/pipeline | `etl/__main__.py`, `etl/pipeline.py` với placeholder `run/extract/transform/load` | `python -m etl --help` chạy; C nối logic sau | M1 |
| L08 | Chốt tài liệu contract | `docs/contracts.md`, `docs/decision-log.md` | Có staging columns, function signatures, reject codes | M1 |
| L09 | Chốt Git/PR | Branch `main`, `dev`, `feat/A-extract`, `feat/B-transform`, `feat/C-load`; PR template | Cả nhóm pull/push được | M0 |
| L10 | Freeze M1 | Tag `v0.1-contract` | Checklist M1 trong file kế hoạch được tick đủ | Cuối tuần 1 |
| L11 | Điều phối tích hợp | Review PR, họp tuần, xử lý conflict, cập nhật decision log | Không có PR nào treo quá 2 ngày | Hàng tuần |
| L12 | Tổng hợp báo cáo/demo | `docs/bao-cao.md`, slide, checklist nộp | Đủ 8 mục, số liệu khớp lần chạy thật | M4 |

**Bạn không được giao việc A/B/C khi L01–L08 chưa xong.** Trước đó chỉ được họp chốt và làm nháp.

### 0.3. Cấu trúc repo và chủ sở hữu file

```text
baicuoiky/
├── README.md                     # C
├── docker-compose.yml            # Lead
├── .env.example                  # Lead
├── .gitignore                    # Lead
├── requirements.txt              # Lead
├── config/
│   └── etl.yaml                  # Lead
├── data/
│   └── raw/
│       └── sinh_vien.csv         # A
├── sql/
│   ├── source/
│   │   ├── 01_schema.sql         # A
│   │   └── 02_seed.sql           # A
│   └── warehouse/
│       └── 01_schema.sql         # Lead (C review)
├── etl/
│   ├── __init__.py               # Lead
│   ├── __main__.py               # Lead skeleton, C hoàn thiện
│   ├── config.py                 # Lead
│   ├── db.py                     # Lead
│   ├── logging.py                # Lead
│   ├── models.py                 # Lead (B review)
│   ├── extract.py                # A
│   ├── rules.py                  # B
│   ├── transform.py              # B
│   ├── dq.py                     # B
│   ├── load.py                   # C
│   ├── batch.py                  # C
│   └── pipeline.py               # C
├── scripts/
│   ├── gen_mock_data.py          # A
│   ├── run_demo.ps1              # C
│   └── reset_demo.ps1            # C
├── tests/
│   ├── test_extract.py           # A
│   ├── test_rules.py             # B
│   ├── test_transform.py         # B
│   ├── test_load.py              # C
│   ├── test_idempotency.py       # C
│   └── test_failure.py           # C
├── artifacts/                    # C quản lý
└── docs/
    ├── contracts.md              # Lead
    ├── decision-log.md           # Lead
    ├── nguon-du-lieu.md          # A
    ├── mapping.md                # B
    ├── quy-tac-du-lieu.md        # B
    ├── test-evidence.md          # C
    ├── bao-cao.md                # Lead tổng hợp
    └── evidence/                 # A/B/C nộp ảnh, log
```

**Quy tắc sở hữu:**

- Ai sở hữu file nào thì người khác **không sửa trực tiếp**; muốn sửa thì tạo PR nhỏ hoặc báo owner.
- `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py` là **file contract**; đổi phải báo Lead.
- `etl/pipeline.py` chỉ C sửa; A/B cung cấp hàm, không chen logic vào pipeline.
- `docs/bao-cao.md` do Lead tổng hợp; A/B/C gửi phần của mình dưới dạng đoạn văn + số liệu.

### 0.4. Hợp đồng dữ liệu Lead phải chốt

**Staging columns:**

| Bảng | Cột |
|---|---|
| `stg_sinh_vien` | `batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw, lop_raw, khoa_raw, updated_at_raw, raw_line` |
| `stg_thanh_toan` | `batch_id, row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw, ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json` |

**Function signatures:**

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

**Quy ước chung:**

- `batch_id` là UUIDv4, sinh ở `pipeline.py`.
- Hàm trong `extract/transform/load` **không gọi `sys.exit`**, **không `print`**; chỉ log và raise exception.
- Lỗi phân 3 loại:
  - **Reject:** loại dòng, ghi `etl_reject`.
  - **Warning:** giữ dòng, sửa null, ghi DQ report.
  - **Fatal:** dừng batch, ghi `etl_batch.error_message`.
- Tên bảng/cột tiếng Việt không dấu; code/comment tiếng Anh.

### 0.5. Sơ đồ nền — ai dựng trên nền nào

```text
TẦNG 0 — NỀN CHUNG (LEAD)
  Repo + Docker MySQL 8 + DDL kho đích + models.py
  config.py + db.py + logging.py + CLI skeleton + contracts

        │
        ├──────────────────────┬──────────────────────┐
        ▼                      ▼                      ▼
TẦNG 1 — NGUỒN (A)      TẦNG 2 — TRANSFORM (B)   TẦNG 3 — LOAD (C)
  CSV + MySQL nguồn        rules.py                 load.py
  extract.py               transform.py             batch.py
  landing + staging        dq.py                    pipeline.py
        │                      │                      │
        └──────────► staging ──┴──► canonical/reject ─┴──► dim/fact
                                                          │
                                                          ▼
                                            TẦNG 4 — TÍCH HỢP (LEAD + C)
                                              end-to-end, idempotency,
                                              failure, evidence, demo
```

**Cách hiểu nhanh:**

- **A dựng trên:** Docker MySQL, schema nguồn do A tự viết, contract staging của Lead.
- **B dựng trên:** staging do A đổ vào, `models.py`, reject codes của Lead.
- **C dựng trên:** `models.py`, DDL kho đích của Lead, output canonical/reject của B.
- **Lead dựng trên:** tất cả — kiểm tra contract, ghép pipeline, chạy end-to-end, tổng hợp báo cáo.

### 0.6. Checklist trước khi bạn giao việc

- [ ] L01–L09 xong; repo đã push.
- [ ] `docker compose up -d` chạy; 2 schema tồn tại.
- [ ] `sql/warehouse/01_schema.sql` chạy được; A có bảng staging để đổ dữ liệu.
- [ ] `etl/models.py`, `config.py`, `db.py`, `logging.py` import được.
- [ ] `python -m etl --help` chạy.
- [ ] `docs/contracts.md` có staging columns + function signatures + reject codes.
- [ ] Mỗi người đã được cấp quyền vào repo.
- [ ] Đã tag `v0.1-contract` hoặc ghi rõ commit hash làm mốc.

> Nếu chưa đủ, **chưa giao việc chính**. Chỉ giao A01 (spec mock data), B01 (mapping), C đọc DDL — đây là các việc không phụ thuộc code.

---

## 1. GIAO CHO A — SOURCE & EXTRACT

### 1.1. Mục tiêu

Bạn phụ trách **tầng nguồn và extract**. Sau khi A xong, B phải đọc được dữ liệu thô từ staging và chạy transform mà không cần mở CSV/MySQL nguồn, không cần hỏi A.

### 1.2. A được nhận từ Lead

- Repo skeleton, `docker-compose.yml`, MySQL `payment_db` + `edu_dw`.
- `etl/config.py`, `etl/db.py`, `etl/logging.py`.
- `etl/models.py` (contract).
- `sql/warehouse/01_schema.sql` (có bảng staging).
- `docs/contracts.md`.
- Branch `feat/A-extract`.

### 1.3. A phải dựng

| ID | Sản phẩm | Nội dung bắt buộc |
|---|---|---|
| A01 | `docs/mock-data-spec.md` | Bảng phân bố 60 SV + 60 giao dịch: bao nhiêu hợp lệ, trùng, sai ngày, thiếu trường, tiền âm, orphan |
| A02 | `scripts/gen_mock_data.py` | Sinh CSV + SQL seed, seed cố định, chạy lại cho cùng kết quả; không dùng dữ liệu thật |
| A03 | `sql/source/01_schema.sql` | Schema `payment_db.thanh_toan`; cột thô `VARCHAR` để mô phỏng dữ liệu bẩn |
| A04 | `sql/source/02_seed.sql` | 60 giao dịch, có đủ case lỗi; khớp với CSV |
| A05 | `data/raw/sinh_vien.csv` | 60 sinh viên, 7 cột, có đủ case lỗi |
| A06 | `etl/extract.py` | `extract_students`, `extract_payments`; landing + staging; xử lý BOM/header/DB down |
| A07 | `tests/test_extract.py` | Test file thiếu header, file rỗng, BOM, sai delimiter, DB down |
| A08 | `docs/nguon-du-lieu.md` | Mô tả nguồn, schema, giả định, cách sinh dữ liệu, số lượng |
| A09 | Evidence | Ảnh count nguồn, landing files, staging count, log extract thành công/lỗi |

### 1.4. Các bước thi công

1. **Đọc contract trước.** Không tự đổi tên cột staging, không tự thêm cột.
2. **Lập bảng phân bố dữ liệu bẩn.** Ví dụ:
   - 50 SV hợp lệ, 4 trùng `ma_sv`, 3 sai ngày, 2 thiếu `ma_sv`, 1 email sai.
   - 50 giao dịch hợp lệ, 4 trùng `ma_giao_dich`, 2 tiền âm, 2 sai ngày, 2 orphan.
   - Ghi rõ mã lỗi tương ứng để B dùng.
3. **Viết generator.** Dùng `random.seed(42)`; sinh cả bản ghi sạch và bẩn; không dùng tên/email thật.
4. **Dựng MySQL nguồn.** Viết DDL + seed; chạy trong Docker; kiểm tra `SELECT COUNT(*) = 60`.
5. **Viết extract CSV:**
   - Đọc `utf-8-sig` để xử lý BOM.
   - Kiểm tra header đúng 7 cột; sai → `Fatal` (`INVALID_HEADER`).
   - Tính SHA-256 của file; copy sang `artifacts/run_<batch_id>/landing/students.csv`.
   - Insert từng dòng thô vào `stg_sinh_vien`; giữ `raw_line`.
6. **Viết extract MySQL:**
   - Query `thanh_toan`; ghi JSONL vào landing.
   - Insert thô vào `stg_thanh_toan`; giữ `raw_json`.
   - Nếu DB nguồn tắt → `Fatal` (`DB_UNAVAILABLE`), không nuốt lỗi.
7. **Viết test.** Tối thiểu 6 case; dùng file fixture nhỏ, không phụ thuộc dữ liệu 60 dòng.
8. **Bàn giao:** chạy extract trên DB sạch, show đúng 60 + 60 dòng staging; gửi log + ảnh cho B và Lead.

### 1.5. Định nghĩa hoàn thành

- [ ] `pytest tests/test_extract.py` pass.
- [ ] `stg_sinh_vien` có đúng 60 dòng; `stg_thanh_toan` đúng 60 dòng.
- [ ] Mỗi bản ghi staging giữ được raw data và `batch_id`.
- [ ] File sai header → batch `FAILED`, không insert dòng nào.
- [ ] MySQL nguồn tắt → lỗi rõ ràng, không treo.
- [ ] Landing file tồn tại và khớp số dòng.
- [ ] B đọc được staging mà không cần hỏi A.
- [ ] PR được 1 người review; evidence nằm trong `docs/evidence/extract/`.

### 1.6. A không được làm

- Không chuẩn hóa mã SV/ngày/tiền — đó là việc của B.
- Không ghi vào `dim_sinh_vien`, `fact_thanh_toan`.
- Không sửa `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py`.
- Không hard-code mật khẩu; dùng `.env`.
- Không tự sửa dữ liệu nguồn để “cho đẹp”; giữ nguyên dữ liệu bẩn.
- Không dùng dữ liệu cá nhân thật.

### 1.7. Cách bàn giao

- PR từ `feat/A-extract` → `dev`, tiêu đề: `feat(extract): source data and extractors`.
- Kèm: mô tả ngắn, lệnh chạy, kết quả count, link evidence.
- Demo 5 phút cho B + Lead: show CSV/MySQL nguồn → landing → staging.
- Gửi B: danh sách cột staging thực tế + 5 dòng mẫu + các case lỗi đã cố ý cài.

### 1.8. A phải trả lời được

1. Vì sao cần landing và staging?
2. BOM/encoding xử lý thế nào?
3. Làm sao biết extract đủ 60 dòng?
4. Nếu CSV tăng lên 1 triệu dòng thì sửa gì?
5. Nếu nguồn MySQL đổi schema thì phát hiện thế nào?

---

## 2. GIAO CHO B — TRANSFORM & DATA QUALITY

### 2.1. Mục tiêu

Bạn phụ trách **biến dữ liệu thô thành dữ liệu sạch**. Sau khi B xong, C chỉ cần lấy canonical records + reject list để load, không cần biết dữ liệu nguồn trông thế nào.

### 2.2. B được nhận từ Lead

- `etl/models.py`, `etl/db.py`, `etl/config.py`, `etl/logging.py`.
- Staging tables do A đổ dữ liệu.
- `docs/contracts.md`: reject codes, quy tắc phân loại lỗi.
- Branch `feat/B-transform`.

### 2.3. B phải dựng

| ID | Sản phẩm | Nội dung bắt buộc |
|---|---|---|
| B01 | `docs/mapping.md` | Bảng trường nguồn → đích, kiểu, rule, bắt buộc, xử lý lỗi |
| B02 | `etl/rules.py` | Hàm thuần: chuẩn hóa mã SV, ngày, tiền, email, tên, học kỳ, trạng thái |
| B03 | Validation | Kiểm tra bắt buộc, regex, miền giá trị; trả `RuleError(code, reason)` |
| B04 | Dedup | Sort `source_updated_at DESC, row_no DESC`; giữ bản đầu; trả danh sách bị loại |
| B05 | `etl/transform.py` | `transform_students`, `transform_payments`; trả `TransformResult` |
| B06 | Orphan check | Payment có `ma_sv` không tồn tại → reject `ORPHAN_STUDENT` |
| B07 | `etl/dq.py` | `build_dq_report`: counts, null rate, duplicate, reject theo rule, reconciliation |
| B08 | `tests/test_rules.py` | 30+ case; bao phủ mọi rule và mọi mã reject |
| B09 | `tests/test_transform.py` | Test dedup, stale, orphan, thiếu trường, trùng giao dịch |
| B10 | `docs/quy-tac-du-lieu.md` | Rule + ví dụ before/after + lý do reject/warning |
| B11 | Evidence | Bảng before/after, mẫu reject, DQ report |

### 2.4. Các bước thi công

1. **Viết mapping trước khi code.** Mỗi trường phải có: nguồn, đích, kiểu, rule, bắt buộc, khi lỗi.
2. **Viết hàm thuần.** Không đọc DB trong `rules.py`; input là string/giá trị thô, output là giá trị chuẩn hoặc lỗi.
3. **Viết validation.** Mỗi lỗi có `rule_code` cố định; không dùng message tự do làm mã.
4. **Viết dedup.** Không dùng `set` đơn thuần; phải deterministic và có tie-breaker.
5. **Transform sinh viên.** Đọc staging → normalize → validate → dedup → `TransformResult`.
6. **Transform thanh toán.** Nhận `known_student_ids`; kiểm tra orphan; dedup.
7. **Viết DQ report.** Đối soát:
   - `input_count = valid_count + reject_count`
   - `reject_count` khớp số dòng `etl_reject` sẽ ghi.
8. **Viết test.** Bảng case, gồm:
   - `" sv-1 "` → `SV001`
   - `31/02/2024` → reject
   - `1.500.000` → `1500000`
   - `-500000` → reject
   - 2 dòng cùng `ma_sv` → 1 giữ, 1 reject
   - payment của `SV999` → orphan
   - bản ghi cũ hơn → stale
9. **Bàn giao:** chạy transform trên staging của A, show valid/reject counts; gửi C danh sách canonical + reject format.

### 2.5. Định nghĩa hoàn thành

- [ ] `pytest tests/test_rules.py tests/test_transform.py` pass.
- [ ] Mỗi rule trong `mapping.md` có ít nhất 1 test.
- [ ] Mỗi mã reject trong contract có ít nhất 1 test.
- [ ] `input_count = valid_count + reject_count`.
- [ ] Không có bản ghi nào bị mất mà không có reject log.
- [ ] Dedup deterministic: chạy 2 lần cho cùng kết quả.
- [ ] Bàn giao C chạy được mà không cần sửa code B.
- [ ] PR được review; evidence trong `docs/evidence/transform/`.

### 2.6. B không được làm

- Không sửa dữ liệu nguồn hoặc staging.
- Không ghi vào `dim_sinh_vien`, `fact_thanh_toan`.
- Không tự thêm rule ngoài `mapping.md` mà không báo Lead.
- Không nuốt lỗi bằng `except: pass`.
- Không tự “đoán” dữ liệu sai; chỉ chuẩn hóa biến thể xác định.
- Không đọc trực tiếp CSV/MySQL nguồn; chỉ đọc staging.
- Không sửa `models.py` mà không báo Lead.

### 2.7. Cách bàn giao

- PR `feat/B-transform` → `dev`, tiêu đề: `feat(transform): normalization, dedup and data quality`.
- Kèm: bảng mapping, bảng test, kết quả valid/reject, mẫu reject.
- Demo 5 phút: show 1 bản ghi bẩn → raw → sau transform → reject.
- Gửi C: chữ ký hàm, format `TransformResult`, format reject, DQ dict.

### 2.8. B phải trả lời được

1. Vì sao chọn rule chuẩn hóa này?
2. Dedup giữ bản nào, tie-breaker ra sao?
3. Reject / Warning / Fatal khác nhau thế nào?
4. Vì sao không tự sửa dữ liệu sai?
5. Đo chất lượng dữ liệu bằng những chiều nào?

---

## 3. GIAO CHO C — LOAD & PIPELINE

### 3.1. Mục tiêu

Bạn phụ trách **đưa dữ liệu sạch vào kho đích, vận hành pipeline và đóng gói demo**. Sau khi C xong, cả nhóm chạy được end-to-end bằng một lệnh, chứng minh được idempotency và tình huống lỗi.

### 3.2. C được nhận từ Lead

- `etl/models.py`, `etl/config.py`, `etl/db.py`, `etl/logging.py`.
- `sql/warehouse/01_schema.sql` (Lead dựng, C review).
- `etl/extract.py` từ A.
- `etl/rules.py`, `etl/transform.py`, `etl/dq.py` từ B.
- Branch `feat/C-load`.

### 3.3. C phải dựng

| ID | Sản phẩm | Nội dung bắt buộc |
|---|---|---|
| C01 | Review DDL | Kiểm tra unique `ma_sv`, `ma_giao_dich`; FK fact → dim; index; staging |
| C02 | `etl/load.py` | `load_rejects`, `load_students` (SCD1 + stale), `load_payments` (upsert) |
| C03 | `etl/batch.py` | Create RUNNING, update counts, finish SUCCESS/FAILED, error_message |
| C04 | `etl/pipeline.py` | Orchestrate 10 bước; transaction; rollback; artifacts |
| C05 | `etl/__main__.py` | CLI: `run`, `--dry-run`, `--config`; exit code 0/1 |
| C06 | `tests/test_load.py` | Insert/update/skip; stale; FK; reject |
| C07 | `tests/test_idempotency.py` | Chạy 2 lần `inserted=0`; sửa 1 bản ghi `updated=1` |
| C08 | `tests/test_failure.py` | Target down → batch FAILED; rollback; bad header |
| C09 | `README.md` | Cài đặt, chạy, reset, troubleshoot, lệnh demo |
| C10 | `scripts/run_demo.ps1`, `reset_demo.ps1` | Một lệnh chạy/reset demo |
| C11 | `docs/test-evidence.md` | Bảng T01–T12, ảnh/log/SQL count |
| C12 | Tích hợp | Merge A/B, sửa interface, chạy end-to-end, hỗ trợ Lead làm slide |

### 3.4. Các bước thi công

1. **Review DDL.** Nếu thiếu unique/FK/index, báo Lead sửa trước khi code load.
2. **Viết `load_rejects`.** Dùng connection riêng/autocommit để reject không mất khi load lỗi.
3. **Viết `load_students`:**
   - Chưa có `ma_sv` → insert.
   - Có và `source_updated_at` mới hơn → update.
   - Bằng/cũ hơn → skip, trả `LoadStats`.
4. **Viết `load_payments`:**
   - Resolve `student_sk` từ `dim_sinh_vien`.
   - Chưa có `ma_giao_dich` → insert.
   - Có và bản mới hơn → update.
   - Không có student → không xảy ra vì B đã reject orphan; nếu xảy ra → `LoadError`.
5. **Viết batch lifecycle.** Batch row commit trước khi load; load lỗi thì update `FAILED` bằng connection riêng.
6. **Viết pipeline.** Đúng thứ tự: extract → transform → load reject → load dim → load fact → DQ → finish.
7. **Viết CLI + logging + artifact.**
8. **Test idempotency:** chạy 2 lần; so sánh counts; không truncate.
9. **Test failure:** stop MySQL đích; chạy; thấy `FAILED`; bật lại; chạy thành công.
10. **Viết README + demo script.** Người khác làm theo phải chạy được.
11. **Tích hợp:** kéo A/B, sửa interface, chạy end-to-end; gửi Lead evidence.

### 3.5. Định nghĩa hoàn thành

- [ ] `python -m etl run` chạy thành công từ DB sạch.
- [ ] Chạy lần 2: `inserted = 0`, tổng số dòng `dim`/`fact` không đổi.
- [ ] Sửa 1 email nguồn, chạy lại: `updated = 1`, không nhân đôi.
- [ ] Target down: batch `FAILED`, không có bản ghi dở dang.
- [ ] Bad header: extract `Fatal`, batch `FAILED`.
- [ ] `pytest` pass toàn bộ.
- [ ] README chạy được từ máy sạch.
- [ ] `docs/test-evidence.md` đủ T01–T12.
- [ ] Artifact đủ: log, landing, dq_report, rejects.csv, counts.json.
- [ ] PR được review; không có secret trong repo.

### 3.6. C không được làm

- Không truncate/drop bảng để “chứng minh” idempotency.
- Không sửa rule của B hoặc extract của A.
- Không hard-code mật khẩu.
- Không `except: pass`; lỗi phải log + batch FAILED.
- Không load payment trước student (vi phạm FK).
- Không tự đổi `models.py`/DDL mà không báo Lead.
- Không nhận bàn giao thiếu evidence.

### 3.7. Cách bàn giao

- PR `feat/C-load` → `dev`, tiêu đề: `feat(load): warehouse load, batch audit and pipeline`.
- Kèm: lệnh chạy, counts lần 1/lần 2, log failure, ảnh evidence.
- Demo 7 phút cho cả nhóm: chạy end-to-end, show reject, show idempotency, show failure.
- Gửi Lead: `README.md`, `test-evidence.md`, artifact mẫu, các lỗi còn treo.

### 3.8. C phải trả lời được

1. Upsert SCD1 hoạt động thế nào?
2. Chứng minh idempotency bằng gì?
3. Transaction/rollback xử lý ra sao?
4. Nếu load lỗi giữa chừng thì dữ liệu đích thế nào?
5. Vì sao không truncate bảng trước khi nạp?

---

## 4. LUỒNG BÀN GIAO VÀ THỨ TỰ THI CÔNG

### 4.1. Phụ thuộc

```text
Lead (L01–L10)
   │
   ├──► A01–A04 (mock data + MySQL nguồn)
   │        │
   │        ▼
   │    A05–A09 (extract + staging)
   │        │
   │        ▼
   ├──► B01–B04 (mapping + rules + dedup)
   │        │
   │        ▼
   │    B05–B11 (transform + DQ + test)
   │        │
   │        ▼
   └──► C01–C12 (load + pipeline + test + README)
            │
            ▼
      Lead + C: end-to-end, idempotency, failure, evidence, demo
```

### 4.2. Bảng bàn giao

| Từ | Đến | Gói bàn giao | Khi nào | Điều kiện nhận |
|---|---|---|---|---|
| Lead | A | Repo, Docker, staging DDL, models, config/db | M1 | `docker compose up -d`; contract commit |
| Lead | B | models, reject codes, db helper | M1 | B import được; mapping khớp |
| Lead | C | models, DDL, config/db, CLI skeleton | M1 | DDL chạy; CLI `--help` chạy |
| A | B | 60+60 staging rows + spec dữ liệu bẩn | M2 | Đúng cột, có case lỗi |
| B | C | Canonical + reject list + DQ dict | M2 | Test pass; format khớp |
| C | Lead | End-to-end + artifact + evidence | M3 | 2 lần chạy + 1 lỗi |
| A/B | Lead | Phần báo cáo + slide | M4 | Số liệu khớp lần chạy |
| Lead | Cả nhóm | Feedback tích hợp + checklist nộp | M4 | Demo thử thành công |

### 4.3. Timeline 4 tuần

| Tuần | Lead | A | B | C | Mốc |
|---|---|---|---|---|---|
| 1 | L01–L10: repo, Docker, DDL, models, config, CLI, contract | A01–A04: spec, mock data, MySQL nguồn | B01, B11: mapping, review mock data | Đọc DDL, viết khung load/test, review contract | **M1:** freeze contract, tag `v0.1-contract` |
| 2 | Review PR, sửa contract nếu có, họp | A05–A09: extract, landing, staging, test | B02–B09: rules, transform, test | C02–C05: load, batch, pipeline skeleton | **M2:** staging 60+60, transform pass |
| 3 | Ghép end-to-end, review, xử lý conflict | A09–A10: evidence, hỗ trợ tích hợp | B07, B10, B12: DQ, tài liệu, hỗ trợ | C06–C11: test idempotency/failure, README, evidence | **M3:** 2 lần chạy + 1 lỗi |
| 4 | Tổng hợp báo cáo, slide, rehearsal, nộp | A11: báo cáo + demo extract | B12: báo cáo + demo DQ | C12: tích hợp, slide, video | **M4:** demo thử + nộp |

### 4.4. Gate tích hợp

| Gate | Điều kiện | Ai kiểm |
|---|---|---|
| G1 | A extract xong, staging đúng 60+60 | Lead + B |
| G2 | B transform xong, test pass, reject đủ | Lead + C |
| G3 | C load fixture thành công | Lead |
| G4 | End-to-end lần 1 thành công | Lead + C |
| G5 | End-to-end lần 2 `inserted=0` | Lead |
| G6 | Target down → FAILED, không dữ liệu dở | Lead |
| G7 | README chạy từ máy sạch | A/B kiểm chéo |

**Không qua gate thì không chuyển tuần.** Không “chạy tạm” rồi tính là xong.

---

## 5. QUY TẮC LÀM VIỆC

### 5.1. Git

- `main`: bản ổn định để nộp.
- `dev`: tích hợp.
- `feat/A-extract`, `feat/B-transform`, `feat/C-load`.
- Mỗi PR:
  - [ ] Chạy được lệnh liên quan.
  - [ ] Test phần mình pass.
  - [ ] Không có secret.
  - [ ] Có evidence nếu là phần demo.
  - [ ] Được 1 người review (không phải tác giả).

### 5.2. Cập nhật hằng ngày

Mỗi người gửi 3 dòng vào nhóm:

```text
Đã làm: ...
Đang làm: ...
Vướng: ...
```

Lead trả lời trong ngày; nếu blocker quá 30 phút, gọi họp nhanh.

### 5.3. Definition of Done

Một task chỉ xong khi:

- [ ] Code chạy được.
- [ ] Có test hoặc bằng chứng chạy thật.
- [ ] Không hard-code secret.
- [ ] Log rõ ràng.
- [ ] Tài liệu cập nhật.
- [ ] PR được review.
- [ ] Số liệu khớp báo cáo.

### 5.4. Đổi contract

1. Báo Lead + nhóm.
2. Ghi vào `docs/decision-log.md`.
3. Cập nhật `models.py`/DDL/test trước.
4. Merge contract trước, merge code sau.
5. Không đổi “âm thầm” trong PR khác.

---

## 6. CHECKLIST CỦA LEAD

### 6.1. Trước khi giao việc

- [ ] Đã chốt phạm vi, stack, kiến trúc, schema, contract.
- [ ] Repo + Docker + DDL + models + config/db + CLI skeleton chạy được.
- [ ] `docs/contracts.md` đủ cột, hàm, mã lỗi.
- [ ] Đã tag `v0.1-contract`.
- [ ] Đã gửi phiếu A/B/C kèm deadline và kênh liên lạc.

### 6.2. Trong khi làm

- [ ] Mỗi tuần họp 30 phút thứ Hai, checkpoint 15 phút thứ Sáu.
- [ ] Review PR trong vòng 24 giờ.
- [ ] Không để ai bị block quá 1 ngày.
- [ ] Cập nhật decision log khi có thay đổi.
- [ ] Kiểm tra số liệu thật, không nhận báo cáo “ước lượng”.

### 6.3. Trước khi nộp

- [ ] Chạy lại từ máy sạch theo README.
- [ ] Đủ T01–T12 evidence.
- [ ] Báo cáo đủ 8 mục, số liệu khớp.
- [ ] Slide + demo 7 phút + video dự phòng.
- [ ] Mỗi người trả lời được câu hỏi phần mình.
- [ ] Nộp trước hạn ít nhất 1 ngày.

---

## 7. MẪU TIN NHẮN GIAO VIỆC

### 7.1. Gửi A

```text
A ơi, bạn phụ trách tầng Nguồn & Extract của chủ đề ETL.

Nền đã có: repo, docker-compose MySQL 8, schema edu_dw, models.py, config.py, db.py, staging contract.
Việc của bạn: A01–A09 trong PHIEU_GIAO_VIEC.md (mục 1).
Sản phẩm: mock data 60 SV + 60 giao dịch, SQL nguồn, etl/extract.py, test extract, docs/nguon-du-lieu.md.
Deadline: M1 xong A01–A04; M2 xong A05–A09.
Xong khi: staging đúng 60+60, test pass, file lỗi/DB down xử lý đúng, B đọc được staging.
Không được: chuẩn hóa dữ liệu, ghi dim/fact, sửa models/DDL.
Mỗi ngày gửi 3 dòng: đã làm / đang làm / vướng.
```

### 7.2. Gửi B

```text
B ơi, bạn phụ trách tầng Transform & Data Quality.

Nền đã có: models.py, staging tables, reject codes, db helper.
Việc của bạn: B01–B11 trong PHIEU_GIAO_VIEC.md (mục 2).
Sản phẩm: rules.py, transform.py, dq.py, mapping.md, quy-tac-du-lieu.md, test rules/transform.
Deadline: M1 xong B01 + review mock data; M2 xong B02–B09; M3 xong B07/B10.
Xong khi: test pass, mỗi rule có case, input = valid + reject, không mất bản ghi nào mà không log.
Không được: sửa nguồn, ghi dim/fact, tự thêm rule ngoài mapping.
Mỗi ngày gửi 3 dòng: đã làm / đang làm / vướng.
```

### 7.3. Gửi C

```text
C ơi, bạn phụ trách tầng Load & Pipeline.

Nền đã có: models.py, DDL kho đích, config/db, CLI skeleton, extract của A, transform của B.
Việc của bạn: C01–C12 trong PHIEU_GIAO_VIEC.md (mục 3).
Sản phẩm: load.py, batch.py, pipeline.py, CLI, test load/idempotency/failure, README, demo scripts, evidence.
Deadline: M2 xong load + batch; M3 xong pipeline + test + README; M4 xong tích hợp/demo.
Xong khi: `python -m etl run` chạy, lần 2 inserted=0, target down → FAILED, README chạy từ máy sạch.
Không được: truncate, sửa rule của B, hard-code secret, except: pass.
Mỗi ngày gửi 3 dòng: đã làm / đang làm / vướng.
```

---

## 8. TIÊU CHÍ ĐÁNH GIÁ TỪNG PHẦN

| Người | Tiêu chí kỹ thuật | Tiêu chí minh chứng | Tiêu chí thuyết trình |
|---|---|---|---|
| A | Dữ liệu đủ loại lỗi; extract đúng; xử lý BOM/header/DB down | Count nguồn/staging; landing; log lỗi | Giải thích được nguồn, landing, staging |
| B | Rule đúng; dedup deterministic; reject đủ; DQ report | Bảng before/after; reject mẫu; test 30+ case | Giải thích được vì sao reject/warning |
| C | Load đúng; unique/FK; idempotent; transaction; failure | 2 lần chạy; target down; README clean run | Giải thích được upsert/rollback |
| Lead | Contract chặt; tích hợp sớm; xử lý conflict; demo trơn | Checklist M1/M3; báo cáo khớp số liệu | Điều phối, trả lời tổng thể |

**Câu hỏi vấn đáp nhanh:**

- A: “Vì sao cần staging? BOM xử lý thế nào? Làm sao biết extract đủ?”
- B: “Dedup giữ bản nào? Reject/Warning/Fatal khác gì? Vì sao không tự sửa dữ liệu?”
- C: “Upsert SCD1 là gì? Chứng minh idempotency? Load lỗi giữa chừng thì sao?”
- Lead: “Kiến trúc end-to-end? Contract nào dễ vỡ nhất? Nếu một người vắng thì sao?”

---

## 9. VIỆC BẠN LÀM NGAY

1. Điền tên A/B/C và deadline thật vào đầu file.
2. Dựng L01–L10; tag `v0.1-contract`.
3. Gửi mục 1/2/3 cho A/B/C kèm mẫu tin nhắn ở Mục 7.
4. Đặt lịch họp kickoff 60 phút: chốt contract, demo nền, phân công.
5. Mỗi tuần kiểm tra gate; không qua gate thì chưa chuyển tuần.

> **Tiêu chí thành công:** đến cuối tuần 1, A/B/C mô tả giống nhau về luồng dữ liệu, tên bảng, tên cột, function signatures và việc mình phải làm — không cần hỏi lại.
