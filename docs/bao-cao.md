# BÁO CÁO ĐỒ ÁN — CHỦ ĐỀ 02

## Xây dựng quy trình ETL để đồng bộ và chuẩn hóa dữ liệu

| Thông tin | Nội dung |
|---|---|
| Học phần | Nhập môn Tích hợp Hệ thống |
| Chủ đề | 02 — ETL đồng bộ và chuẩn hóa dữ liệu |
| Sản phẩm | Pipeline ETL Python + kho `edu_dw` + bộ bằng chứng kiểm thử |
| Ngôn ngữ báo cáo | Tiếng Việt (D05) |
| Phiên bản tài liệu | 1.0 |
| Ngày hoàn thiện | 01/12/2026 |

> Báo cáo này tổng hợp kết quả thực hiện theo `KE_HOACH_TRIEN_KHAI.md`. Mọi con số
> kiểm thử được lấy nguyên từ `docs/evidence/acceptance-report.md`,
> `docs/evidence/report-tables.md`, `docs/test-evidence.md` và mã nguồn trong
> `etl/`. Báo cáo không dùng số liệu ước lượng.

---

## 1. Giới thiệu và bài toán

### 1.1. Bối cảnh

Một trường học vận hành ít nhất hai hệ thống nghiệp vụ độc lập:

- **Hệ thống Academic** quản lý sinh viên, xuất dữ liệu ra tệp CSV.
- **Hệ thống Finance** quản lý thanh toán học phí, lưu trong MySQL.

Hai hệ thống không chia sẻ khóa, không thống nhất định dạng ngày, số tiền, mã
sinh viên và trạng thái giao dịch. Dữ liệu nguồn có bản ghi trùng, bản ghi thiếu
trường, sai định dạng và bản ghi mồ côi. Nếu đưa thẳng dữ liệu vào kho phân tích,
sai lệch sẽ lan sang báo cáo mà không có dấu vết để truy ngược.

Bài toán của đồ án là xây dựng một quy trình **Extract – Transform – Load (ETL)**
để đồng bộ hai nguồn vào một kho đích `edu_dw`, chuẩn hóa dữ liệu, loại bỏ bản
ghi không hợp lệ có ghi nhật ký, và chứng minh pipeline chạy lại không sinh bản
ghi trùng.

### 1.2. Hai nguồn dữ liệu

| Nguồn | Vị trí | Số bản ghi | Định dạng | Vai trò |
|---|---|---:|---|---|
| Academic | `data/raw/sinh_vien.csv` | 60 | CSV 7 cột, UTF-8 | Danh mục sinh viên |
| Finance | `payment_db.thanh_toan` | 60 | MySQL 8, cột thô `VARCHAR` | Giao dịch học phí |

Dữ liệu là giả lập, sinh bằng `scripts/gen_mock_data.py` với `random.seed(42)`,
không dùng thông tin cá nhân thật. Bộ seed cố ý chứa cả bản ghi tốt và bản ghi
bẩn để chứng minh từng quy tắc kiểm tra. Chi tiết phân bố dữ liệu bẩn nằm trong
`docs/mock-data-spec.md` và `docs/nguon-du-lieu.md`.

Kết quả làm sạch thật của bộ seed hiện tại:

| Nguồn | Đầu vào | Hợp lệ sau dedup | Bị loại / thay thế |
|---|---:|---:|---:|
| CSV sinh viên | 60 | 51 | 9 |
| MySQL thanh toán | 60 | 47 | 13 |
| **Tổng** | **120** | **98** | **22** |

Ngoài 22 reject của tầng transform, lần chạy lại trên kho đã có dữ liệu sinh thêm
98 bản ghi `STALE_RECORD` ở tầng load; đây là hành vi idempotent đúng, được trình
bày ở mục 5.

### 1.3. Mục tiêu

Theo đề bài chủ đề 02, đồ án phải trình bày và thực hiện được:

1. Quy trình ETL từ hai nguồn khác định dạng.
2. Làm sạch và chuẩn hóa dữ liệu.
3. Data mapping từ trường nguồn sang trường đích.
4. Phát hiện dữ liệu trùng lặp theo business key.
5. Kiểm tra chất lượng dữ liệu theo các chiều đo.
6. So sánh ETL viết bằng script với công cụ ETL triển khai tại chỗ và trên nền
   tảng đám mây.

Mục tiêu kỹ thuật cụ thể:

- Chạy end-to-end trên MySQL thật, không mô phỏng bằng tệp.
- Mọi bản ghi bị loại phải truy vết được: dữ liệu thô, quy tắc, lý do, batch.
- Chạy lần thứ hai phải có `inserted = 0` và tổng số dòng đích không đổi.
- Có ít nhất một lần chạy thất bại được ghi log và không để lại dữ liệu dở dang.
- Có bằng chứng kiểm thử thật, không dùng số liệu tự đặt.

### 1.4. Phạm vi

**Trong phạm vi** (`KE_HOACH_TRIEN_KHAI.md` §1.1):

- Hai nguồn 60 + 60 bản ghi.
- Kho đích `edu_dw` gồm 6 bảng: 2 staging, 1 dimension, 1 fact, 2 bảng audit.
- Chuẩn hóa mã sinh viên, mã giao dịch, ngày, số tiền, học kỳ, trạng thái, email,
  họ tên.
- Chống trùng theo business key; ghi reject log.
- Chạy tối thiểu hai lần để chứng minh idempotency.
- Kịch bản lỗi có kiểm soát.
- So sánh script với công cụ on-prem và cloud ở mức kiến thức.

**Ngoài phạm vi** (`KE_HOACH_TRIEN_KHAI.md` §1.2):

- Giao diện web/desktop, đăng nhập, phân quyền.
- Triển khai cloud thật.
- CDC real-time, Kafka, Airflow.
- SCD Type 2 và mô hình kho nhiều chiều phức tạp.
- Kết nối phần mềm thương mại như Odoo.
- Xử lý dữ liệu cá nhân thật.

Các mục ngoài phạm vi được trình bày ở mục 7 như hướng phát triển, không phải
thiếu sót của bài.

### 1.5. Sản phẩm nộp

| Nhóm | Tệp / thư mục |
|---|---|
| Mã nguồn pipeline | `etl/` |
| CLI và tiện ích | `scripts/` |
| DDL nguồn và kho đích | `sql/` |
| Kiểm thử | `tests/` |
| Cấu hình | `config/etl.yaml`, `.env.example`, `docker-compose.yml` |
| Dữ liệu giả lập | `data/raw/sinh_vien.csv`, `sql/source/02_seed.sql` |
| Hướng dẫn chạy | `README.md` |
| Bằng chứng | `docs/evidence/`, `docs/test-evidence.md` |
| Báo cáo | `docs/bao-cao.md` |
| Nghiên cứu so sánh công cụ | `docs/so-sanh-cong-cu-etl.md` |

---

## 2. Cơ sở lý thuyết

### 2.1. ETL và ELT

**ETL** là quy trình trích xuất dữ liệu từ nguồn (Extract), biến đổi và làm sạch
ở một tầng xử lý trung gian (Transform), rồi nạp vào kho đích (Load). Dữ liệu chỉ
đến kho sau khi đã đạt quy tắc chất lượng.

**ELT** đảo thứ tự: dữ liệu thô được nạp vào kho hoặc data lake trước, sau đó
biến đổi bằng chính sức mạnh tính toán của kho đích (SQL, Spark). ELT phù hợp khi
kho đích có khả năng mở rộng và đội ngũ muốn giữ dữ liệu thô để tái xử lý.

Đồ án chọn **ETL** vì:

- Quy mô nhỏ, không cần giữ toàn bộ dữ liệu thô trong kho đích.
- Cần chặn dữ liệu sai trước khi chạm bảng dimension/fact.
- Cần reject log và kiểm tra chất lượng ở tầng xử lý riêng, dễ kiểm thử bằng hàm
  thuần.
- Kho đích MySQL trong Docker không phải nền tảng tính toán lớn.

Việc chọn ETL không có nghĩa ELT kém hơn; đây là lựa chọn theo bối cảnh bài toán.

### 2.2. Data mapping

Data mapping là bảng đối chiếu có kiểm soát giữa trường nguồn và trường đích,
gồm: kiểu dữ liệu, quy tắc biến đổi, bắt buộc hay không, và hành vi khi lỗi. Với
hệ thống tích hợp, mapping là hợp đồng giữa các nhóm: người extract không tự sửa
dữ liệu, người transform không đọc lại nguồn, người load không đoán kiểu.

Trong đồ án, mapping được chốt tại `docs/mapping.md` trước khi viết mã, và được
phản ánh trong `etl/models.py` bằng các model Pydantic `StudentCanonical` và
`PaymentCanonical` với `extra="forbid"`.

### 2.3. Làm sạch và chuẩn hóa

Làm sạch là loại bỏ hoặc sửa dữ liệu không hợp lệ. Chuẩn hóa là đưa các biến thể
hợp lệ về một biểu diễn duy nhất. Nguyên tắc của đồ án:

- **Chỉ chuẩn hóa biến thể xác định.** Ví dụ `" sv-1 "` → `SV001` là quy tắc rõ
  ràng; `31/02/2024` không được tự sửa thành `28/02/2024` vì đó là đoán dữ liệu.
- **Không làm mất dòng mà không có dấu vết.** Mọi dòng bị loại tạo một
  `RejectRecord`.
- **Warning không giết dòng.** Email sai định dạng là trường optional: giữ dòng,
  đặt `email = NULL`, đếm warning trong báo cáo chất lượng.
- **Fatal dừng batch.** Sai header, sai encoding, mất kết nối DB là lỗi hệ thống,
  không thể tiếp tục an toàn.

### 2.4. Phát hiện dữ liệu trùng lặp

Khóa nghiệp vụ (business key) của sinh viên là `ma_sv` (`^SV\d{3}$`); của giao
dịch là `ma_giao_dich` (`^GD\d{6}$`). Trùng lặp được xử lý theo hai tầng:

- **Trong cùng batch transform:** gom theo business key đã chuẩn hóa, sắp xếp
  `source_updated_at DESC, row_no DESC`, giữ bản đầu, các bản còn lại ghi
  `DUPLICATE` / `SUPERSEDED`.
- **Giữa batch với kho đích:** unique index trên `ma_sv` và `ma_giao_dich` là
  chốt chặn cuối; upsert chỉ ghi khi bản mới mới hơn, nếu không ghi
  `STALE_RECORD` / `SKIPPED`.

Cách làm này vừa chống trùng trong một lần chạy, vừa chống nhân đôi khi chạy lại.

### 2.5. Kiểm tra chất lượng dữ liệu

Báo cáo chất lượng dùng 5 chiều, định nghĩa trong `etl/dq.py` và
`docs/superpowers/specs/2026-12-01-auditable-etl-design.md` §5.2:

| Chiều | Định nghĩa trong đồ án | Ý nghĩa |
|---|---|---|
| Completeness | 1 − số ô optional bị NULL / (3 × số sinh viên hợp lệ) | Mức đầy đủ của email, lớp, khoa |
| Validity | (số sinh viên hợp lệ + số giao dịch hợp lệ) / tổng đầu vào | Tỷ lệ bản ghi qua được quy tắc |
| Uniqueness | 1 − số reject `DUPLICATE` / tổng đầu vào | Mức trùng lặp |
| Consistency | 1 − số reject `ORPHAN_STUDENT` / tổng đầu vào | Tính nhất quán tham chiếu |
| Timeliness | 1 − số reject `FUTURE_DATE` / tổng đầu vào | Tính kịp thời của ngày |

Ngưỡng `dq.warn_below` và `dq.fail_below` chỉ gắn cờ trong báo cáo, không chặn
load (quyết định D20). Lý do: phase 2 là lớp quan sát; chặn load theo điểm DQ sẽ
làm thay đổi hành vi idempotency đã chứng minh.

Ngoài scorecard, báo cáo còn có: `reject_by_code`, `warnings`, `null_rates`,
`reconciliation` (`input == valid + rejected`) và `load` counts.

### 2.6. Audit batch, reject taxonomy và SCD1

**Audit batch.** Mỗi lần chạy sinh một `batch_id` UUIDv4. Dòng `etl_batch` được
commit trước mọi thao tác dữ liệu, nên dù pipeline lỗi vẫn còn dấu vết `FAILED`
kèm `error_message`. Batch ghi số extracted, valid, rejected, inserted, updated,
skipped.

**Reject taxonomy.** Năm mức:

| Mức | Hành vi | Ví dụ |
|---|---|---|
| Reject | Loại dòng, `REJECTED` | `31/02/2024`, `-500000` |
| Superseded | Không nạp, `SUPERSEDED` | Hai dòng cùng `ma_sv` |
| Skipped | Không ghi đè, `SKIPPED` | Bản mới cũ hơn bản đích |
| Warning | Giữ dòng, set NULL | Email sai định dạng |
| Fatal | Dừng batch, `FAILED` | Sai header, DB down |

**SCD Type 1.** `dim_sinh_vien` không giữ lịch sử phiên bản. Nếu `ma_sv` chưa có
thì insert; nếu có và `source_updated_at` mới hơn thì update; nếu bằng hoặc cũ
hơn thì skip và ghi `STALE_RECORD`. `fact_thanh_toan` áp dụng cùng nguyên tắc theo
`ma_giao_dich`.

---

## 3. Kiến trúc hệ thống và luồng dữ liệu

### 3.1. Thành phần

- **MySQL 8 trong Docker**, một container, hai schema:
  - `payment_db` — nguồn Finance.
  - `edu_dw` — kho đích.
- **Python 3.11+** chạy trên host, kết nối `127.0.0.1:3306`.
- **Sáu bảng đích:** `stg_sinh_vien`, `stg_thanh_toan`, `dim_sinh_vien`,
  `fact_thanh_toan`, `etl_batch`, `etl_reject`.
- **Mười bước pipeline** trong `etl/pipeline.py`, điều phối duy nhất bởi
  `pipeline.run`; các module không gọi chéo (D18).
- **Artifacts** mỗi lần chạy: log, landing, báo cáo DQ, rejects, counts.

Sơ đồ dưới đây lấy nguyên từ `docs/architecture.md` để báo cáo và slide dùng
cùng một nguồn, tránh sơ đồ mâu thuẫn.

### 3.2. Luồng ETL

```mermaid
flowchart LR
    CSV["data/raw/sinh_vien.csv"] --> EXS["extract_students"]
    SRC[("payment_db.thanh_toan")] --> EXP["extract_payments"]
    EXS --> LAND["Landing<br/>artifacts/run_&lt;batch&gt;/landing"]
    EXP --> LAND
    LAND --> STG[("staging<br/>stg_sinh_vien<br/>stg_thanh_toan")]
    STG --> TRS["transform_students"]
    STG --> TRP["transform_payments"]
    TRS --> REJ[("etl_reject")]
    TRP --> REJ
    TRS --> CAN["Canonical records"]
    TRP --> CAN
    CAN --> LOAD["load_students + load_payments<br/>(one transaction)"]
    LOAD --> DIM[("dim_sinh_vien")]
    LOAD --> FACT[("fact_thanh_toan")]
    LOAD --> ART["Artifacts<br/>dq_report.json<br/>rejects.csv<br/>counts.json"]
    REJ --> ART
    BATCH[("etl_batch<br/>RUNNING → SUCCESS/FAILED")] -.audit.-> EXS
    BATCH -.audit.-> LOAD
    ART --> TRACE["trace / dq-trend<br/>(read-only)"]
    TRACE --> DIM
    TRACE --> FACT
    TRACE --> REJ
```

Mười bước thực hiện:

1. `create_batch(batch_id, RUNNING)` — commit ngay.
2. `extract_students()` — đọc CSV, kiểm header, tính SHA-256, ghi landing và
   `stg_sinh_vien`.
3. `extract_payments()` — đọc MySQL nguồn, ghi landing JSONL và
   `stg_thanh_toan`.
4. `transform_students()` — chuẩn hóa, validate, dedup, trả canonical + reject.
5. `transform_payments(known_student_ids)` — như trên, thêm kiểm tra orphan.
6. `load_rejects()` — ghi reject bằng connection autocommit riêng.
7. `load_students()` — upsert SCD1 vào `dim_sinh_vien`.
8. `load_payments()` — upsert vào `fact_thanh_toan`, resolve `student_sk`.
9. `build_dq_report()` — tính scorecard, ghi artifacts.
10. `finish_batch(SUCCESS/FAILED)` — cập nhật counts và trạng thái.

### 3.3. ERD — 6 bảng kho đích

```mermaid
erDiagram
    etl_batch ||--o{ etl_reject : "batch_id (FK, ON DELETE CASCADE)"
    dim_sinh_vien ||--o{ fact_thanh_toan : "student_sk (FK)"
    etl_batch ||--o{ dim_sinh_vien : "etl_batch_id (audit, no FK)"
    etl_batch ||--o{ fact_thanh_toan : "etl_batch_id (audit, no FK)"

    etl_batch {
        char batch_id PK
        varchar run_mode "FULL | DRY_RUN"
        varchar status "RUNNING | SUCCESS | FAILED"
        char source_file_hash
        datetime started_at
        datetime finished_at
        int extracted
        int valid
        int rejected
        int inserted
        int updated
        int skipped
        text error_message
    }

    etl_reject {
        bigint reject_id PK
        char batch_id FK
        varchar source "CSV | MYSQL"
        int row_no
        text raw_record
        varchar rule_code
        varchar reason
        varchar disposition "REJECTED | SUPERSEDED | SKIPPED"
        datetime created_at
    }

    stg_sinh_vien {
        bigint stg_id PK
        char batch_id
        int row_no
        varchar ma_sv_raw
        varchar ho_ten_raw
        varchar ngay_sinh_raw
        varchar email_raw
        varchar lop_raw
        varchar khoa_raw
        varchar updated_at_raw
        text raw_line
    }

    stg_thanh_toan {
        bigint stg_id PK
        char batch_id
        int row_no
        varchar ma_giao_dich_raw
        varchar ma_sv_raw
        varchar so_tien_raw
        varchar ngay_thanh_toan_raw
        varchar hoc_ky_raw
        varchar trang_thai_raw
        varchar updated_at_raw
        text raw_json
    }

    dim_sinh_vien {
        bigint student_sk PK
        varchar ma_sv UK
        varchar ho_ten
        date ngay_sinh
        varchar email
        varchar lop
        varchar khoa
        datetime source_updated_at
        char etl_batch_id
        datetime updated_at
    }

    fact_thanh_toan {
        bigint payment_sk PK
        varchar ma_giao_dich UK
        bigint student_sk FK
        bigint so_tien
        date ngay_thanh_toan
        varchar hoc_ky
        varchar trang_thai
        datetime source_updated_at
        char etl_batch_id
        datetime created_at
    }
```

Hai bảng staging không có khóa ngoại tới `etl_batch`; chúng liên kết logic bằng
`batch_id`. Đây là chủ ý vì staging là dữ liệu thô, batch có thể được tạo trước
khi extract.

### 3.4. Vòng đời batch và idempotency

```mermaid
sequenceDiagram
    actor Op as Operator
    participant CLI as python -m etl run
    participant P as pipeline.run
    participant B as etl_batch
    participant S as staging
    participant T as transform
    participant W as dim/fact

    Op->>CLI: run (lần 1)
    CLI->>P: run(settings)
    P->>B: INSERT batch (RUNNING)
    P->>S: extract students + payments
    P->>T: transform + dedup
    T-->>P: canonical records + rejects
    P->>W: load_rejects (autocommit), then dim/fact (transaction)
    W-->>P: inserted=N, updated=0
    P->>B: UPDATE counts, status=SUCCESS
    P-->>Op: exit 0, counts.json inserted=N

    Op->>CLI: run (lần 2, cùng dữ liệu nguồn)
    CLI->>P: run(settings)
    P->>B: INSERT batch mới (RUNNING)
    P->>S: extract lại (batch id mới)
    P->>T: transform + dedup
    T-->>P: cùng canonical records
    P->>W: upsert theo unique key (ma_sv / ma_giao_dich)
    W-->>P: inserted=0, updated=0 (hoặc updated=1 nếu nguồn đổi)
    P->>B: UPDATE counts, status=SUCCESS
    P-->>Op: exit 0, counts.json inserted=0
    Note over W: COUNT(dim), COUNT(fact) không đổi giữa hai lần chạy
```

### 3.5. Artifacts mỗi lần chạy

```text
artifacts/run_<batch_id>/
├── etl.log
├── landing/
│   ├── students.csv
│   └── payments.jsonl
├── dq_report.json
├── rejects.csv
└── counts.json
```

- `etl.log` ghi mọi dòng kèm `batch_id`.
- `landing/` giữ bản sao nguồn để audit và replay.
- `dq_report.json` chứa counts, scorecard 5 chiều, ngưỡng và cờ.
- `rejects.csv` chứa reject transform và reject sinh lúc load.
- `counts.json` giữ số liệu theo tầng: transform và load.

---

## 4. Thiết kế chi tiết

### 4.1. DDL 6 bảng

Tóm tắt từ `sql/warehouse/01_schema.sql` và kết quả review `docs/ddl-review.md`:

| Bảng | Vai trò | Khóa / ràng buộc chính |
|---|---|---|
| `stg_sinh_vien` | Dữ liệu CSV thô | `stg_id` PK; index `batch_id`; không FK |
| `stg_thanh_toan` | Dữ liệu MySQL thô | `stg_id` PK; index `batch_id`; không FK |
| `dim_sinh_vien` | Sinh viên chuẩn hóa | `student_sk` PK; `ma_sv` UNIQUE; index `source_updated_at` |
| `fact_thanh_toan` | Giao dịch chuẩn hóa | `payment_sk` PK; `ma_giao_dich` UNIQUE; FK `student_sk`; CHECK `so_tien > 0`, CHECK trạng thái |
| `etl_batch` | Audit lần chạy | `batch_id` PK; CHECK `status`, `run_mode`; index trạng thái/thời điểm |
| `etl_reject` | Audit bản ghi loại/skip | `reject_id` PK; FK `batch_id` ON DELETE CASCADE; CHECK `source`, `disposition`; index batch/rule/source |

Các điểm review đáng chú ý:

- Unique business key và FK fact → dim bảo vệ tính đúng đắn của load.
- `etl_reject.batch_id` có FK CASCADE, phù hợp khi xóa batch audit.
- Chưa có index trên `dim_sinh_vien.etl_batch_id` và
  `fact_thanh_toan.etl_batch_id`; với 51 + 47 dòng hiện tại, truy vấn kiểm toán
  theo batch vẫn chấp nhận được, nhưng sẽ cần index nếu dữ liệu lớn.
- `fact_thanh_toan` chỉ có `created_at`, không có `updated_at`; audit theo batch
  vẫn truy được qua `etl_batch_id`.

### 4.2. Mapping cột nguồn → đích

Bảng dưới đây tóm tắt `docs/mapping.md`; quy tắc chi tiết và ví dụ before/after
nằm trong `docs/quy-tac-du-lieu.md`.

**Sinh viên — `stg_sinh_vien` → `StudentCanonical` → `dim_sinh_vien`:**

| Nguồn | Đích | Kiểu | Bắt buộc | Khi lỗi |
|---|---|---|---|---|
| `ma_sv_raw` | `ma_sv` | `^SV\d{3}$` | Có | `MISSING_REQUIRED_FIELD`, `INVALID_STUDENT_ID` |
| `ho_ten_raw` | `ho_ten` | 1..100 ký tự | Có | `MISSING_REQUIRED_FIELD`, `INVALID_VALUE` |
| `ngay_sinh_raw` | `ngay_sinh` | DATE | Có | `INVALID_DATE`, `FUTURE_DATE` |
| `email_raw` | `email` | chuỗi / NULL | Không | `INVALID_EMAIL` (warning) |
| `lop_raw` | `lop` | ≤ 20 ký tự | Không | `INVALID_VALUE` |
| `khoa_raw` | `khoa` | ≤ 100 ký tự | Không | `INVALID_VALUE` |
| `updated_at_raw` | `source_updated_at` | DATETIME | Có | `INVALID_DATE` |

**Giao dịch — `stg_thanh_toan` → `PaymentCanonical` → `fact_thanh_toan`:**

| Nguồn | Đích | Kiểu | Bắt buộc | Khi lỗi |
|---|---|---|---|---|
| `ma_giao_dich_raw` | `ma_giao_dich` | `^GD\d{6}$` | Có | `MISSING_REQUIRED_FIELD`, `INVALID_PAYMENT_ID` |
| `ma_sv_raw` | `ma_sv` | `^SV\d{3}$` | Có | `INVALID_STUDENT_ID`, `ORPHAN_STUDENT` |
| `so_tien_raw` | `so_tien` | BIGINT, `0 < x ≤ 1e9` | Có | `INVALID_AMOUNT` |
| `ngay_thanh_toan_raw` | `ngay_thanh_toan` | DATE | Có | `INVALID_DATE`, `FUTURE_DATE` |
| `hoc_ky_raw` | `hoc_ky` | `^\d{4}-HK[12]$` | Có | `INVALID_SEMESTER` |
| `trang_thai_raw` | `trang_thai` | `SUCCESS` / `PENDING` / `FAILED` | Có | `INVALID_STATUS` |
| `updated_at_raw` | `source_updated_at` | DATETIME | Có | `INVALID_DATE` |

### 4.3. Quy tắc chuẩn hóa

| Trường | Quy tắc | Ví dụ |
|---|---|---|
| Mã sinh viên | Trim, upper, bỏ space/`-`/`_`; phần số pad 3 và gắn `SV` | `" sv-1 "` → `SV001` |
| Mã giao dịch | Như mã sinh viên, prefix `GD`, pad 6 | `"gd 1"` → `GD000001` |
| Ngày | Thử `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`; ngày không tồn tại → reject | `15/03/2004` → `2004-03-15` |
| Số tiền | Bỏ `.`, `,`, space; chỉ giữ chữ số; `0 < x ≤ 1e9` | `1.500.000` → `1500000` |
| Email | Trim, lowercase, regex; sai → NULL + warning | `" A@B.COM "` → `a@b.com` |
| Họ tên | Trim, gộp khoảng trắng; 1..100 ký tự | `" Nguyễn  Văn  An "` → `Nguyễn Văn An` |
| Học kỳ | Nhận `HK#-YYYY` và `YYYY-HK#`; chuẩn hóa `YYYY-HK#` | `HK2-2025` → `2025-HK2` |
| Trạng thái | Upper; chỉ 3 giá trị | `success` → `SUCCESS` |

Nguyên tắc: không tự sửa dữ liệu không xác định. `31/02/2024` bị reject thay vì
đoán thành `28/02/2024`, để người vận hành sửa nguồn.

### 4.4. Mã reject

Theo `docs/contracts.md` §9:

| Mã | Mức | Điều kiện |
|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | Thiếu trường bắt buộc |
| `INVALID_STUDENT_ID` | Reject | Sai `^SV\d{3}$` |
| `INVALID_PAYMENT_ID` | Reject | Sai `^GD\d{6}$` |
| `INVALID_DATE` | Reject | Không parse được hoặc ngày không tồn tại |
| `FUTURE_DATE` | Reject | Ngày lớn hơn hôm nay |
| `INVALID_AMOUNT` | Reject | Không phải số, ≤ 0, hoặc > 1e9 |
| `INVALID_SEMESTER` | Reject | Sai `YYYY-HK1` / `YYYY-HK2` |
| `INVALID_STATUS` | Reject | Không thuộc 3 trạng thái |
| `INVALID_VALUE` | Reject | Vượt độ dài cột đích (D15) |
| `INVALID_EMAIL` | Warning | Sai regex; giữ dòng, email NULL |
| `DUPLICATE` | Superseded | Trùng business key trong batch |
| `STALE_RECORD` | Skipped | Bản mới cũ hơn hoặc bằng bản đích |
| `INVALID_CSV_ROW` | Reject | Dòng CSV có nhiều ô hơn header (D22) |
| `ORPHAN_STUDENT` | Reject | Giao dịch không có sinh viên tương ứng |
| `INVALID_HEADER` | Fatal | Sai hoặc thiếu cột CSV |
| `INVALID_SCHEMA` | Fatal | Schema bảng nguồn lệch kỳ vọng (D17) |
| `INVALID_ENCODING` | Fatal | Không đọc được tệp |
| `DB_UNAVAILABLE` | Fatal | Không kết nối được DB |
| `UNKNOWN_ERROR` | Fatal | Lỗi không xác định |

Phân bố reject thật của một lần chạy đầy đủ (batch `cd8adfdb-901e-4567-ac15-12ca719a7cff`,
`docs/test-evidence.md` §4):

| Nguồn | Mã | Disposition | Số dòng |
|---|---|---|---:|
| CSV | `DUPLICATE` | SUPERSEDED | 2 |
| CSV | `FUTURE_DATE` | REJECTED | 1 |
| CSV | `INVALID_DATE` | REJECTED | 2 |
| CSV | `INVALID_STUDENT_ID` | REJECTED | 1 |
| CSV | `MISSING_REQUIRED_FIELD` | REJECTED | 3 |
| CSV | `STALE_RECORD` | SKIPPED | 51 |
| MYSQL | `DUPLICATE` | SUPERSEDED | 2 |
| MYSQL | `FUTURE_DATE` | REJECTED | 1 |
| MYSQL | `INVALID_AMOUNT` | REJECTED | 2 |
| MYSQL | `INVALID_DATE` | REJECTED | 2 |
| MYSQL | `INVALID_PAYMENT_ID` | REJECTED | 1 |
| MYSQL | `INVALID_SEMESTER` | REJECTED | 1 |
| MYSQL | `INVALID_STATUS` | REJECTED | 1 |
| MYSQL | `MISSING_REQUIRED_FIELD` | REJECTED | 1 |
| MYSQL | `ORPHAN_STUDENT` | REJECTED | 2 |
| MYSQL | `STALE_RECORD` | SKIPPED | 47 |

Tổng `etl_reject` của batch là 120 = 22 reject/superseded + 98 stale skip.
`counts.json` chỉ đếm 22 reject transform; 98 stale do tầng load sinh và nằm
trong `etl_reject`/`rejects.csv` (contracts §11).

### 4.5. Chính sách idempotency

- Không truncate bảng, không xóa cứng dữ liệu demo.
- Unique index trên `ma_sv` và `ma_giao_dich` là chốt chặn cuối.
- Upsert theo business key; chỉ update khi `source_updated_at` mới hơn.
- Chạy lại cùng dữ liệu: `inserted = 0`, `updated = 0`, `skipped = 98`.
- Nếu một bản ghi nguồn thay đổi: `updated = 1`, tổng số dòng không đổi.

Bằng chứng chạy thật cho trường hợp sửa một bản ghi (batch
`d4a0bc3b-bada-47c6-92aa-e8012b3cafae`, `docs/test-evidence.md` §3.4): đổi
`GD000001` từ `400.000` lên `450.000` và `updated_at` mới hơn, kết quả
`updated = 1`, `skipped = 97`, tổng `fact_thanh_toan` vẫn 47.

### 4.6. Transaction và rollback

- Dòng `etl_batch` được commit trước khi load để luôn có dấu vết.
- Reject của transform được ghi bằng connection autocommit riêng, trước
  transaction dim/fact.
- `load_students` và `load_payments` chạy trong **một transaction**; lỗi ở
  payment sẽ rollback cả student.
- Khi load lỗi, pipeline rollback, ghi `finish_batch(FAILED, error_message)`,
  trả exit code 1.
- Chaos `mid_load` chứng minh rollback: chèn lỗi sau `load_students`, trước
  `load_payments`; cả hai bảng không đổi.

### 4.7. Ghi reject bền vững (D16 được thay bởi D21)

Thiết kế ban đầu (D16) chấp nhận rằng `STALE_RECORD`/`SKIPPED` sinh trong
transaction dim/fact sẽ bị rollback cùng transaction. Điều này đúng về mặt kỹ
thuật nhưng làm artifact không khớp: `etl_reject` có thêm 98 dòng stale trong khi
`rejects.csv` và `etl_batch.rejected` chỉ có 22.

Quyết định D21 thay thế:

1. `load_students` / `load_payments` ghi stale reject bằng connection autocommit
   riêng, ngay sau khi upsert, không ghi trên transaction của caller.
2. Sau khi transaction commit, pipeline gọi `get_stale_rejects(batch_id)` để đọc
   lại đúng các dòng `STALE_RECORD` của batch.
3. `reject_by_code`, `rejects.csv` và `etl_batch.rejected` gồm cả reject
   transform và stale; `counts.json` vẫn giữ nghĩa theo tầng.
4. Không đổi chữ ký `load_*` hay model `LoadStats`.

Nhờ vậy, khi load rollback, reject vẫn sống sót; khi load thành công, mọi artifact
và bảng audit khớp nhau (xem mục 5.5).

---

## 5. Kiểm thử và bằng chứng thật

Toàn bộ số liệu trong mục này lấy từ lần chạy nghiệm thu ngày 01/12/2026, ghi tại
`docs/evidence/acceptance-report.md` và `docs/evidence/report-tables.md`.

### 5.1. Kiểm thử tự động

| Hạng mục | Kết quả | Nguồn |
|---|---|---|
| Toàn bộ pytest | **313 passed** trong 33,76 giây | Acceptance T01 |
| Test schema drift | **7 passed** trong 0,16 giây | Acceptance T12 |
| Acceptance harness | **12 PASS, 0 FAIL, 0 SKIP**, exit code 0 | Acceptance report |

Lệnh:

```bash
python -m pytest tests -q
python -m pytest tests/test_schema_drift.py
python scripts/acceptance.py
```

### 5.2. Bảng nghiệm thu T01–T12

| Mã | Kịch bản | Kết quả | Bằng chứng thật |
|---|---|---|---|
| T01 | Toàn bộ pytest xanh | PASS | 313 passed in 33.76s |
| T02 | Ghi nhận trạng thái DB trước chạy | PASS | dim=51, fact=47, stg_sv=10260, stg_tt=10260, rejects=16185 |
| T03 | Lần chạy sạch 1 nạp dữ liệu | PASS | exit=0, batch `382f6612-b6a9-422e-8a33-fd529896c920`, SUCCESS, inserted=0, updated=0, skipped=98; kho đã có dữ liệu, inserted=0 đúng kỳ vọng |
| T04 | Lần chạy 2 idempotent | PASS | exit=0, batch `7967d70d-154b-4b8f-a68e-48f4b48768fb`, SUCCESS, inserted=0, updated=0, skipped=98; dim 51→51, fact 47→47 |
| T05 | Chaos `target_down` | PASS | exit=1, batch `751e8658-7af4-4c30-8256-9c057009f942`, FAILED; dim 51→51, fact 47→47; counts.json chaos=target_down |
| T06 | Chaos `bad_header` | PASS | exit=1, batch `12aa17a9-d320-4ab8-9a35-3d450c54e94a`, FAILED; lỗi `INVALID_HEADER`; stg_sinh_vien 10440→10440 |
| T07 | Chaos `mid_load` | PASS | exit=1, batch `35a1683b-4aaa-461a-9d49-d7c5a5f191d9`, FAILED; dim 51→51, fact 47→47; counts.json chaos=mid_load |
| T08 | Trace `--ma-sv SV005` | PASS | exit=0, 11 dòng, bắt đầu bằng `Trace student SV005` |
| T09 | Trace `--ma-giao-dich GD000005` | PASS | exit=0, 6 dòng, bắt đầu bằng `Trace payment GD000005` |
| T10 | `dq_report` có 5 chiều | PASS | đủ completeness, consistency, timeliness, uniqueness, validity |
| T11 | `dq-trend --last 5` liệt kê batch id run 1 + run 2 hiện tại | PASS | exit=0, bảng 2 dòng; run 1 `382f6612-b6a9-422e-8a33-fd529896c920` và run 2 `7967d70d-154b-4b8f-a68e-48f4b48768fb` đều có mặt |
| T12 | Test schema drift | PASS | 7 passed in 0.16s |

Ghi chú T03: kho đích đã có 51 sinh viên và 47 giao dịch từ lần tích hợp trước,
nên `inserted=0` là kết quả idempotent đúng, không phải lỗi. Việc nạp lần đầu
trên kho sạch được tái lập bằng `scripts/reset_demo.ps1 -Force` khi cần demo.

### 5.3. Batch thật và idempotency

| Lần chạy | `batch_id` | Trạng thái | inserted | updated | skipped |
|---|---|---|---:|---:|---:|
| Run 1 | `382f6612-b6a9-422e-8a33-fd529896c920` | SUCCESS | 0 | 0 | 98 |
| Run 2 (replay) | `7967d70d-154b-4b8f-a68e-48f4b48768fb` | SUCCESS | 0 | 0 | 98 |

Sau hai lần chạy:

- `dim_sinh_vien`: 51 → 51.
- `fact_thanh_toan`: 47 → 47.
- Không truncate, không xóa dòng nào.

### 5.4. Điểm chất lượng dữ liệu (run 1)

| Chiều | Giá trị |
|---|---:|
| Completeness | 0,9150 |
| Validity | 0,8167 |
| Uniqueness | 0,9667 |
| Consistency | 0,9833 |
| Timeliness | 0,9833 |

Các giá trị này khớp với công thức trong `etl/dq.py` và dữ liệu seed:

- Validity 0,8167 ≈ 98/120.
- Uniqueness 0,9667 ≈ 1 − 4/120 (4 reject `DUPLICATE`).
- Consistency 0,9833 ≈ 1 − 2/120 (2 orphan).
- Timeliness 0,9833 ≈ 1 − 2/120 (2 future date).

Không có cờ `fail` nào được bật trên lần chạy replay.

### 5.5. Đối soát artifact

Với batch replay `7967d70d-154b-4b8f-a68e-48f4b48768fb`:

| Kiểm tra | Giá trị |
|---|---|
| `etl_batch.rejected` (transform + stale) | 120 |
| Reject transform (`counts.json`, theo tầng) | 22 |
| Số dòng `etl_reject` của batch | 120 (gồm 98 `STALE_RECORD`) |
| Số dòng dữ liệu `rejects.csv` (trừ header) | 120 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 98 |
| Consistency / cờ | 0,9833 / none |
| batch = etl_reject = rejects.csv | có |
| `etl_reject` STALE = DQ STALE | có |

Đây là bằng chứng cho quyết định D21: reject sinh lúc load được ghi bền vững và
được đọc lại sau commit, nên ba nguồn số liệu khớp nhau.

### 5.6. Truy vết và schema drift

- **T08:** `python -m etl trace --ma-sv SV005` in 11 dòng, exit 0.
- **T09:** `python -m etl trace --ma-giao-dich GD000005` in 6 dòng, exit 0.
- **T12:** 7 test schema drift pass; khi cột nguồn lệch kỳ vọng, extract raise
  `INVALID_SCHEMA` trước khi ghi landing/staging.

Trace chỉ chạy SELECT trên 5 bảng; `tests/test_trace.py` so `COUNT(*)` trước và
sau để chứng minh không làm thay đổi bằng chứng.

### 5.7. Kịch bản lỗi

| Kịch bản | Cơ chế | Kết quả thật |
|---|---|---|
| `target_down` | Raise `LoadError DB_UNAVAILABLE` tại ranh giới load, sau khi reject transform đã bền vững | Batch `751e8658…` FAILED, dim/fact không đổi |
| `bad_header` | Dùng fixture CSV sai header; extract dừng trước staging | Batch `12aa17a9…` FAILED, lỗi `INVALID_HEADER`, staging không thêm dòng |
| `mid_load` | Raise lỗi trong transaction sau `load_students`, trước `load_payments` | Batch `35a1683b…` FAILED, cả dim và fact rollback |
| `source_down` | Trỏ extract sang schema nguồn không tồn tại | `ExtractError DB_UNAVAILABLE`, batch FAILED (D19) |

Ba kịch bản đầu nằm trong bộ nghiệm thu T05–T07 và đều PASS. `source_down` được
hiện thực trong cùng cơ chế chaos (D19) và được kiểm thử tự động; bộ nghiệm thu
chạy ba kịch bản đại diện để giữ thời gian chạy hợp lý.

Điểm quan trọng: cả ba batch lỗi đều để lại dòng `etl_batch` trạng thái FAILED
với `error_message`, và không để lại dữ liệu dở dang trong `dim_sinh_vien` /
`fact_thanh_toan`.

---

## 6. So sánh ETL script với công cụ on-prem và cloud

Phần này tóm tắt; bản đầy đủ gồm 6 công cụ on-prem, 7 công cụ cloud, tiêu chí
chi tiết và nguồn tham khảo nằm trong `docs/so-sanh-cong-cu-etl.md`.

### 6.1. Bảng tóm tắt

| Tiêu chí | Script tự viết (đồ án) | Công cụ on-prem | Công cụ cloud |
|---|---|---|---|
| Mô hình thao tác | Code Python + CLI | Chủ yếu GUI/low-code, có API và code | GUI/low-code hoặc SQL/code, tùy sản phẩm |
| Kiến trúc thực thi | Tiến trình Python trên host, MySQL trong Docker | Engine cài trên server nội bộ | Dịch vụ quản lý, serverless hoặc cluster |
| Thiết lập ban đầu | Thấp: Python + Docker + `.env` | Cao: cài đặt, license, cấu hình repository/agent | Trung bình: tài khoản cloud, IAM, mạng, connector |
| Vận hành, bảo trì | Tự chịu trách nhiệm; ít thành phần | Đội vận hành, nâng cấp, backup | Nhà cung cấp vận hành hạ tầng; người dùng quản lý job/chi phí |
| Chi phí | 0 đồng license; tốn công phát triển | License thương mại hoặc bản community giới hạn | Trả theo mức dùng (DPU-giờ, vCPU-giờ, MAR, credit…) |
| Khả năng mở rộng | Thấp đến trung bình; phải tự tối ưu | Trung bình đến cao; phụ thuộc hạ tầng | Cao; tự co giãn theo tải |
| Giám sát / audit / lineage | Tự xây: batch, reject, DQ, trace | Có sẵn ở mức sản phẩm | Có sẵn, tích hợp cloud monitoring/catalog |
| Vendor lock-in | Không | Trung bình đến cao | Cao |
| Phù hợp 120 bản ghi | Rất phù hợp | Quá mức cần thiết | Quá mức cần thiết |

### 6.2. Phân tích ngắn

Với 120 bản ghi, script Python cho phép kiểm soát toàn bộ thuật toán: từng quy
tắc chuẩn hóa là một hàm thuần, từng reject có mã và lý do, từng batch có artifact
riêng. Nhóm không phải trả license, không phụ thuộc mạng, và có thể giải thích
luồng end-to-end trong vài phút. Đổi lại, nhóm tự chịu trách nhiệm về scheduler,
retry, cảnh báo và vận hành — những thứ mà công cụ thương mại cung cấp sẵn.

Công cụ on-prem phù hợp khi tổ chức đã có hạ tầng, cần connector đến nhiều hệ
thống, cần đội vận hành và SLA. Công cụ cloud phù hợp khi khối lượng dữ liệu lớn,
nguồn phân tán, cần co giãn và không muốn quản lý server. Với đồ án này, dùng công
cụ sẽ làm tăng đáng kể thời gian thiết lập mà không mang lại lợi ích tương xứng.
Chi tiết và nguồn được trình bày trong `docs/so-sanh-cong-cu-etl.md`.

---

## 7. Kết luận, hạn chế, hướng phát triển

### 7.1. Đối chiếu với yêu cầu

| Yêu cầu (`KE_HOACH_TRIEN_KHAI.md` §1.4) | Kết quả |
|---|---|
| Chạy từ máy sạch theo README | Có hướng dẫn Docker + Python + `.env`; đã chạy thật |
| Đủ 60 + 60 bản ghi nguồn | Có, gồm bản ghi hợp lệ, sai định dạng, trùng lặp |
| `dim_sinh_vien` và `fact_thanh_toan` có dữ liệu chuẩn hóa | 51 và 47 dòng |
| `etl_reject` có ít nhất 10 bản ghi bị loại | 120 dòng/batch replay, gồm 22 reject và 98 stale |
| `etl_batch` có ít nhất 2 lần chạy thành công | Run 1 và run 2 đều SUCCESS |
| Lần 2 `inserted = 0`, tổng dòng không đổi | inserted=0, dim 51→51, fact 47→47 |
| Có ít nhất 1 lần chạy thất bại, không dữ liệu dở dang | 3 batch FAILED trong nghiệm thu |
| `pytest` pass | 313 passed |
| Báo cáo có bảng so sánh script/on-prem/cloud | Mục 6 và tài liệu riêng |
| Báo cáo có bảng kết quả kiểm thử thật | Mục 5.2 |

### 7.2. Hạn chế

- **Quy mô nhỏ:** 120 bản ghi; chưa kiểm chứng hiệu năng trên dữ liệu lớn.
- **Full snapshot:** mỗi lần extract đọc toàn bộ nguồn; chưa có incremental theo
  watermark.
- **Không có CDC real-time**, không dùng Kafka hay Airflow.
- **Không triển khai cloud thật**; phần so sánh chỉ ở mức kiến thức và tài liệu.
- **SCD1, không SCD2:** không giữ lịch sử thay đổi của dimension.
- **Dedup trong một batch:** idempotency giữa các batch dựa vào unique key và
  upsert, không dựa vào so sánh toàn bộ tập.
- **Email regex đơn giản**, không kiểm tra MX record.
- **DQ chỉ cảnh báo:** ngưỡng không chặn load.
- **Chaos mô phỏng tại ranh giới load** vì source và target dùng chung host/port
  (D19), không phải kill tiến trình MySQL thật.
- **Chưa có index audit theo `etl_batch_id`** trên dim/fact; chấp nhận được ở quy
  mô hiện tại.
- **Chưa có scheduler/retry/cảnh báo tự động** ngoài CLI và log.

### 7.3. Hướng phát triển

Các hướng dưới đây nằm ngoài phạm vi đã chốt (`KE_HOACH_TRIEN_KHAI.md` §1.2),
không phải thiếu sót bắt buộc:

1. **Orchestration:** đưa pipeline vào Airflow/Dagster để có DAG, retry, cảnh
   báo, backfill.
2. **Incremental:** watermark theo `updated_at`, xử lý late-arriving data.
3. **CDC:** dùng Debezium/Kafka khi cần đồng bộ gần thời gian thực.
4. **SCD2:** giữ lịch sử dimension nếu nghiệp vụ cần báo cáo theo thời điểm.
5. **Cloud ELT:** nạp thô vào data lake, biến đổi bằng SQL/Spark; so sánh với
   kiến trúc hiện tại bằng benchmark thật.
6. **Data catalog và lineage:** tích hợp OpenLineage hoặc catalog của cloud.
7. **Kiểm thử hiệu năng:** sinh 1 triệu dòng, đo thời gian extract/transform/load,
   tối ưu theo lô.
8. **Tự động hóa vận hành:** đóng gói Docker image cho pipeline, thêm healthcheck
   và alert.

### 7.4. Ghi nhận sử dụng công cụ AI

Nhóm sử dụng trợ lý AI (Claude Code) trong quá trình soạn tài liệu, rà soát mã,
sinh bảng từ artifact và kiểm tra tính nhất quán của số liệu. Mọi nội dung do AI
đề xuất đều được đối chiếu lại với mã nguồn, `docs/evidence/` và lần chạy thật;
nhóm không nộp nguyên văn output AI mà không kiểm chứng. Các quyết định kiến trúc
và số liệu cuối cùng thuộc trách nhiệm của nhóm.

---

## 8. Tài liệu tham khảo

1. `KE_HOACH_TRIEN_KHAI.md` — Kế hoạch triển khai chủ đề 02.
2. `README.md` — Hướng dẫn cài đặt, chạy, reset và artifacts.
3. `docs/contracts.md` — Hợp đồng dữ liệu, interface, mã reject.
4. `docs/mapping.md` — Mapping trường nguồn → đích.
5. `docs/quy-tac-du-lieu.md` — Quy tắc chuẩn hóa, dedup, DQ.
6. `docs/nguon-du-lieu.md` — Mô tả hai nguồn và tầng extract.
7. `docs/architecture.md` — Sơ đồ luồng ETL, ERD, sequence idempotency.
8. `docs/ddl-review.md` — Review DDL kho đích.
9. `docs/decision-log.md` — Nhật ký quyết định D01–D24.
10. `docs/test-evidence.md` — Bằng chứng kiểm thử end-to-end giai đoạn C.
11. `docs/evidence/acceptance-report.md` — Kết quả nghiệm thu T01–T12.
12. `docs/evidence/report-tables.md` — Bảng số liệu dùng cho báo cáo.
13. `docs/superpowers/specs/2026-12-01-auditable-etl-design.md` — Thiết kế lớp
    audit, DQ scorecard, chaos, trace, drift.
14. `etl/pipeline.py` — Điều phối 10 bước và xử lý lỗi.
15. `etl/extract.py`, `etl/transform.py`, `etl/load.py`, `etl/dq.py`,
    `etl/trace.py` — Mã nguồn các tầng.
16. `scripts/acceptance.py` — Harness sinh bằng chứng nghiệm thu.
17. `docs/so-sanh-cong-cu-etl.md` — Nghiên cứu so sánh công cụ ETL.
