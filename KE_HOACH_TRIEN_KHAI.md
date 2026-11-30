# KẾ HOẠCH TRIỂN KHAI — CHỦ ĐỀ 02
## Xây dựng quy trình ETL để đồng bộ và chuẩn hóa dữ liệu

| Thông tin | Nội dung |
|---|---|
| Học phần | Nhập môn Tích hợp Hệ thống |
| Chủ đề | 02 — ETL đồng bộ và chuẩn hóa dữ liệu |
| Nhóm | ................................ |
| Thành viên | A: ................ / B: ................ / C: ................ |
| Phiên bản | 1.0 — bản nháp để họp chốt |
| Ngày lập | 30/11/2026 |
| Người tổng hợp | ................................ |
| Trạng thái | **DRAFT** — chưa được triển khai cho đến khi hoàn tất Gate M1 |

> **Quy ước tài liệu**
> - 🔒 = mục đã chốt, muốn thay đổi phải họp nhóm và ghi vào Decision Log.
> - `[ ]` = việc cần làm, dùng để tick tiến độ.
> - “Đề xuất” = phương án đang chờ nhóm chốt, chưa phải quyết định cuối cùng.
> - Mọi thay đổi về hợp đồng dữ liệu, schema, mã lỗi hoặc CLI phải cập nhật tài liệu này trước khi sửa code.

---

> **Bản giao việc ngắn gọn cho Lead/A/B/C:** xem `PHIEU_GIAO_VIEC.md`.

## 0. TÓM TẮT ĐIỀU HÀNH

**Mục tiêu:** Xây dựng pipeline ETL từ hai nguồn độc lập — CSV sinh viên và MySQL thanh toán — vào một cơ sở dữ liệu tổng hợp, có chuẩn hóa, chống trùng, ghi nhật ký bản ghi lỗi và chứng minh chạy lại không sinh bản ghi trùng.

**Sản phẩm nộp:**

1. Báo cáo: bài toán, lý thuyết, kiến trúc, luồng dữ liệu, thiết kế, kiểm thử, so sánh script với công cụ ETL.
2. Mã nguồn + cấu hình + dữ liệu giả lập.
3. Hướng dẫn cài đặt và chạy lại demo.
4. Bằng chứng kiểm thử: log, ảnh chụp, kết quả truy vấn, kịch bản lỗi.

**Ba vai trò:**

| Người | Vai trò | Tải công việc dự kiến |
|---|---|---|
| A | Source & Extract Engineer | ~28 giờ |
| B | Transform & Data Quality Engineer | ~32 giờ |
| C | Load & Integration Engineer | ~34 giờ |

**Năm mốc:**

| Mốc | Thời điểm | Kết quả phải có |
|---|---|---|
| M0 | Ngày 1–2 | Kickoff, chốt phạm vi, tạo repo skeleton |
| M1 | Cuối tuần 1 | **Chốt hợp đồng dữ liệu**, DDL, mock data, mapping, test matrix |
| M2 | Cuối tuần 2 | Extract + Transform chạy đến staging, unit test xanh |
| M3 | Cuối tuần 3 | End-to-end, chạy 2 lần idempotent, có tình huống lỗi |
| M4 | Cuối tuần 4 | Báo cáo, slide, rehearsal, video dự phòng, nộp bài |

**Nguyên tắc xuyên suốt:**

1. **Chốt trước — code sau.** Không viết code tích hợp khi hợp đồng dữ liệu chưa được chốt.
2. **Hợp đồng dữ liệu bất biến.** A không chờ B, B không chờ C nhờ staging contract và `models.py`.
3. **Không xóa sạch bảng để chứng minh idempotency.** Dùng unique key + upsert.
4. **Mọi bản ghi bị loại phải truy vết được:** raw record, rule, lý do, batch.
5. **Demo phải chạy lại được từ máy sạch**, không phụ thuộc dữ liệu có sẵn trên máy một người.

---

## 1. PHẠM VI VÀ NGHIỆM THU

### 1.1. Trong phạm vi

- Hai nguồn dữ liệu:
  - `data/raw/sinh_vien.csv` — nguồn Academic, 60 bản ghi.
  - MySQL `payment_db.thanh_toan` — nguồn Finance, 60 bản ghi.
- Pipeline Python: Extract → Transform → Load.
- Kho đích `edu_dw` gồm:
  - `stg_sinh_vien`, `stg_thanh_toan`
  - `dim_sinh_vien`, `fact_thanh_toan`
  - `etl_batch`, `etl_reject`
- Chuẩn hóa mã sinh viên, ngày tháng, số tiền, học kỳ, trạng thái.
- Chống trùng theo business key; ghi log bản ghi bị loại.
- Chạy ít nhất 2 lần, chứng minh không nhân đôi bản ghi.
- Ít nhất 2 tình huống lỗi: dữ liệu sai và hệ thống đích không sẵn sàng.
- So sánh ETL script với công cụ on-prem và cloud theo tiêu chí.
- Báo cáo, slide, demo, video dự phòng.

### 1.2. Ngoài phạm vi (không làm)

- Giao diện web/desktop.
- Đăng nhập, phân quyền.
- Triển khai cloud thật.
- CDC real-time, Kafka, Airflow.
- SCD Type 2, data warehouse nhiều chiều phức tạp.
- Kết nối Odoo hoặc phần mềm thương mại.
- Xử lý dữ liệu cá nhân thật.

> Các mục ngoài phạm vi chỉ được làm nếu còn thời gian và không ảnh hưởng mốc M3. Ưu tiên tuyệt đối: pipeline chạy được + bằng chứng kiểm thử.

### 1.3. Sản phẩm nộp chi tiết

| Nhóm sản phẩm | Tệp/thư mục | Người chịu trách nhiệm chính |
|---|---|---|
| Báo cáo | `docs/bao-cao.md` hoặc `.docx` | C tổng hợp, A/B viết phần |
| Mã nguồn | `etl/`, `scripts/`, `sql/`, `tests/` | A/B/C theo phân công |
| Cấu hình | `config/etl.yaml`, `.env.example`, `docker-compose.yml` | C |
| Dữ liệu giả lập | `data/raw/sinh_vien.csv`, `sql/source/02_seed.sql` | A |
| Hướng dẫn chạy | `README.md` | C |
| Bằng chứng | `docs/evidence/`, `artifacts/run_<batch_id>/` | C tổng hợp, A/B cung cấp |
| Slide | `docs/slides.pdf` hoặc `.pptx` | C điều phối, mỗi người 1 phần |
| Video dự phòng | `docs/demo-backup.mp4` | C quay, cả nhóm duyệt |

### 1.4. Tiêu chí nghiệm thu tổng

- [ ] Chạy được từ máy sạch theo README trong vòng 10 phút.
- [ ] Có đủ 60 + 60 bản ghi nguồn, trong đó có bản ghi hợp lệ, sai định dạng, trùng lặp.
- [ ] `dim_sinh_vien` và `fact_thanh_toan` có dữ liệu đã chuẩn hóa.
- [ ] `etl_reject` có ít nhất 10 bản ghi bị loại với lý do rõ ràng.
- [ ] `etl_batch` có ít nhất 2 lần chạy thành công.
- [ ] Lần chạy thứ 2 có `inserted = 0`, tổng số dòng đích không đổi.
- [ ] Có ít nhất 1 lần chạy thất bại được ghi log và không để lại dữ liệu dở dang.
- [ ] `pytest` pass toàn bộ.
- [ ] Báo cáo có bảng so sánh script/on-prem/cloud và bảng kết quả kiểm thử thật.
- [ ] Mỗi thành viên trình bày được luồng end-to-end và phần mình phụ trách.

---

## 2. NHỮNG THỨ PHẢI CHỐT TRƯỚC

> **Đây là phần quan trọng nhất của tài liệu.**
> Từ ngày 1 đến hết tuần 1, nhóm chỉ được làm spike/prototype. Không merge code phụ thuộc interface chưa chốt.
> Kết thúc tuần 1 là **Gate M1**: nếu chưa đủ mục trong checklist 2.10, chưa được chuyển sang tuần 2.

### 2.0. Thứ tự chốt

Không chốt theo thứ tự tùy ý. Các quyết định sau phụ thuộc quyết định trước:

1. Phạm vi và nghiệm thu.
2. Stack và môi trường.
3. Kiến trúc và luồng.
4. Mô hình dữ liệu, khóa, định dạng.
5. Hợp đồng dữ liệu và interface.
6. Quy tắc nghiệp vụ: chuẩn hóa, validate, dedup, update, reject.
7. Quy ước vận hành: batch, log, artifact, config, CLI.
8. Kịch bản kiểm thử và demo.
9. Quy trình làm việc: Git, review, Definition of Done.

### 2.1. Chốt phạm vi

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D01 | Quy mô dữ liệu | 60 sinh viên + 60 giao dịch; tối thiểu 50 mỗi nguồn | Cả nhóm | M0 |
| D02 | Kho đích | Một database `edu_dw`, 6 bảng | C | M0 |
| D03 | Bắt buộc | Reject log, batch log, chạy 2 lần, 2 tình huống lỗi, so sánh tool | Cả nhóm | M0 |
| D04 | Không làm | UI, auth, cloud thật, CDC, Airflow, SCD2 | Cả nhóm | M0 |
| D05 | Ngôn ngữ | Báo cáo tiếng Việt; code/comment tiếng Anh; tên bảng/cột tiếng Việt không dấu | Cả nhóm | M0 |

### 2.2. Chốt stack và môi trường

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D06 | Ngôn ngữ | Python 3.11+ | C | M0 |
| D07 | Thư viện | `pymysql`, `pydantic` v2, `pytest`, `PyYAML`, `python-dotenv` | C | M0 |
| D08 | Không dùng pandas | Viết rule bằng hàm thuần để dễ test và dễ giải thích | B | M0 |
| D09 | Database | MySQL 8.0 qua Docker Compose | C | M0 |
| D10 | Số container | 1 container MySQL, 2 schema `payment_db` và `edu_dw` | C | M0 |
| D11 | Môi trường chạy | Python trên host, MySQL trong Docker; kết nối `127.0.0.1:3306` | C | M0 |
| D12 | Hệ điều hành | Windows + Docker Desktop; dự phòng MySQL cài local nếu Docker lỗi | C | M0 |
| D13 | Encoding | UTF-8; CSV dùng dấu phẩy; header bắt buộc; code dùng LF | A | M0 |

> **Vì sao 1 container 2 schema?** Đủ tách biệt nguồn/đích về mặt logic, nhẹ máy, dễ chạy lại. Nếu giảng viên yêu cầu hai server độc lập, đổi sang 2 container — ghi rõ trong báo cáo.

### 2.3. Chốt kiến trúc và luồng

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D14 | Các tầng | Landing → Staging → Transform → Load → Audit | C | M1 |
| D15 | Batch ID | UUIDv4, sinh ở đầu mỗi lần chạy | C | M1 |
| D16 | Thứ tự load | Ghi reject → load dim → load fact | C | M1 |
| D17 | Transaction | Load dim + fact trong một transaction; batch row commit trước | C | M1 |
| D18 | Orchestrator | Chỉ `pipeline.py` gọi các module; module không gọi chéo | C | M1 |
| D19 | Phân loại lỗi | Reject (loại dòng) / Warning (giữ dòng, sửa null) / Fatal (dừng batch) | B + C | M1 |

**Luồng chuẩn:**

```text
1. create_batch(batch_id, RUNNING)
2. extract_students()  -> landing + stg_sinh_vien
3. extract_payments()  -> landing + stg_thanh_toan
4. transform_students() -> canonical + rejects
5. transform_payments(known_student_ids) -> canonical + rejects
6. load_rejects()      -> etl_reject
7. load_students()     -> dim_sinh_vien (upsert SCD1)
8. load_payments()     -> fact_thanh_toan (upsert)
9. build_dq_report()   -> artifacts
10. finish_batch(SUCCESS/FAILED)
```

### 2.4. Chốt mô hình dữ liệu, khóa và định dạng

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D20 | Schema CSV | 7 cột: `ma_sv, ho_ten, ngay_sinh, email, lop, khoa, updated_at` | A | M1 |
| D21 | Schema MySQL nguồn | 8 cột: `id, ma_giao_dich, ma_sinh_vien, so_tien, ngay_thanh_toan, hoc_ky, trang_thai, updated_at` | A | M1 |
| D22 | Schema đích | 6 bảng: 2 staging, 2 dim/fact, 2 audit | C | M1 |
| D23 | Khóa sinh viên | Business key `ma_sv`, định dạng `^SV\d{3}$` | A + B | M1 |
| D24 | Khóa giao dịch | Business key `ma_giao_dich`, định dạng `^GD\d{6}$` | A + B | M1 |
| D25 | Học kỳ | Định dạng `^\d{4}-HK[12]$`, ví dụ `2025-HK1` | B | M1 |
| D26 | Trạng thái | Chỉ nhận `SUCCESS`, `PENDING`, `FAILED` | B | M1 |
| D27 | Tiền tệ | `BIGINT`, đơn vị VND, `0 < so_tien <= 1_000_000_000` | B | M1 |
| D28 | Ngày | Lưu `DATE` kiểu ISO `YYYY-MM-DD`; nguồn nhận `dd/mm/yyyy`, `yyyy-mm-dd`, `dd-mm-yyyy` | B | M1 |
| D29 | Xóa dữ liệu | Không xóa cứng; demo không xóa; `is_active` là optional | C | M1 |
| D30 | Staging | Tất cả cột thô kiểu `TEXT/VARCHAR`, có `batch_id`, `row_no`, `raw_line/raw_json` | C | M1 |

**Schema CSV:**

```csv
ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at
SV001,Nguyễn Văn An,15/03/2004,an@example.edu.vn,CNTT01,CNTT,2025-01-10 08:00:00
```

**Schema MySQL nguồn:**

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

> Cố ý để `so_tien`, `ngay_thanh_toan`, `hoc_ky` là `VARCHAR` để mô phỏng dữ liệu bẩn từ hệ thống cũ. Transform phải chịu trách nhiệm chuyển kiểu.

**Schema đích rút gọn:**

```sql
CREATE TABLE dim_sinh_vien (
  student_sk BIGINT PRIMARY KEY AUTO_INCREMENT,
  ma_sv VARCHAR(10) NOT NULL UNIQUE,
  ho_ten VARCHAR(100) NOT NULL,
  ngay_sinh DATE NOT NULL,
  email VARCHAR(100),
  lop VARCHAR(20),
  khoa VARCHAR(100),
  source_updated_at DATETIME,
  etl_batch_id CHAR(36) NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP
);

CREATE TABLE fact_thanh_toan (
  payment_sk BIGINT PRIMARY KEY AUTO_INCREMENT,
  ma_giao_dich VARCHAR(20) NOT NULL UNIQUE,
  student_sk BIGINT NOT NULL,
  so_tien BIGINT NOT NULL,
  ngay_thanh_toan DATE NOT NULL,
  hoc_ky VARCHAR(10) NOT NULL,
  trang_thai VARCHAR(20) NOT NULL,
  etl_batch_id CHAR(36) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_payment_student
    FOREIGN KEY (student_sk) REFERENCES dim_sinh_vien(student_sk)
);

CREATE TABLE etl_batch (
  batch_id CHAR(36) PRIMARY KEY,
  run_mode VARCHAR(20) NOT NULL,          -- FULL / DRY_RUN
  started_at DATETIME NOT NULL,
  finished_at DATETIME,
  status VARCHAR(20) NOT NULL,            -- RUNNING / SUCCESS / FAILED
  source_file_hash VARCHAR(64),
  extracted INT DEFAULT 0,
  valid INT DEFAULT 0,
  rejected INT DEFAULT 0,
  inserted INT DEFAULT 0,
  updated INT DEFAULT 0,
  skipped INT DEFAULT 0,
  error_message TEXT
);

CREATE TABLE etl_reject (
  reject_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  batch_id CHAR(36) NOT NULL,
  source VARCHAR(20) NOT NULL,            -- CSV / MYSQL
  raw_record TEXT NOT NULL,
  rule_code VARCHAR(50) NOT NULL,
  reason VARCHAR(255) NOT NULL,
  disposition VARCHAR(20) NOT NULL,       -- REJECTED / SUPERSEDED / SKIPPED
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

### 2.5. Chốt hợp đồng dữ liệu và interface

> Đây là “hợp đồng” giữa A, B, C. Chốt ở M1. Ai muốn đổi phải báo nhóm.

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D31 | `etl/models.py` | Chứa `StudentCanonical`, `PaymentCanonical`, `RejectRecord`, `TransformResult`, `LoadStats` | B | M1 |
| D32 | Staging columns | Cột cố định, không tự thêm/bớt | A + C | M1 |
| D33 | Function signatures | Chốt danh sách hàm và tham số | C | M1 |
| D34 | Exception | `ExtractError`, `TransformError`, `LoadError` kế thừa `ETLError` | C | M1 |
| D35 | Return types | Hàm trả stats/result, không `print`, không `sys.exit` trong module | C | M1 |
| D36 | Config keys | Tên khóa trong `.env` và `config/etl.yaml` | C | M1 |

```python
# etl/models.py — chốt ở M1
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel

class StudentCanonical(BaseModel):
    ma_sv: str
    ho_ten: str
    ngay_sinh: date
    email: str | None = None
    lop: str | None = None
    khoa: str | None = None
    source_updated_at: datetime | None = None

class PaymentCanonical(BaseModel):
    ma_giao_dich: str
    ma_sv: str
    so_tien: int
    ngay_thanh_toan: date
    hoc_ky: str
    trang_thai: str
    source_updated_at: datetime | None = None

class RejectRecord(BaseModel):
    source: Literal["CSV", "MYSQL"]
    raw: dict
    rule_code: str
    reason: str
    disposition: Literal["REJECTED", "SUPERSEDED", "SKIPPED"] = "REJECTED"

@dataclass
class TransformResult:
    valid: list
    rejects: list[RejectRecord]
    input_count: int
    valid_count: int
    reject_count: int

@dataclass
class LoadStats:
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
```

```python
# Chữ ký hàm — chốt ở M1
def extract_students(batch_id: str, settings: Settings | None = None) -> int: ...
def extract_payments(batch_id: str, settings: Settings | None = None) -> int: ...
def transform_students(batch_id: str, settings: Settings | None = None) -> TransformResult: ...
def transform_payments(
    batch_id: str,
    known_student_ids: set[str],
    settings: Settings | None = None,
) -> TransformResult: ...
def load_rejects(
    rejects: list[RejectRecord],
    batch_id: str,
    settings: Settings | None = None,
) -> int: ...
def load_students(
    students: list[StudentCanonical],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats: ...
def load_payments(
    payments: list[PaymentCanonical],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats: ...
def build_dq_report(
    students: TransformResult,
    payments: TransformResult,
    load_stats: dict,
) -> dict: ...
```

**Quy ước staging:**

| Bảng | Cột bắt buộc |
|---|---|
| `stg_sinh_vien` | `batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw, lop_raw, khoa_raw, updated_at_raw, raw_line` |
| `stg_thanh_toan` | `batch_id, row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw, ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json` |

### 2.6. Chốt quy tắc nghiệp vụ

| ID | Quy tắc | Đề xuất chốt | Ví dụ | Người chốt |
|---|---|---|---|---|
| D37 | Chuẩn hóa mã SV | Trim, upper, bỏ khoảng trắng/`-`/`_`; nếu chỉ có số thì thêm `SV` và pad 3 | `" sv-1 "` → `SV001` | B |
| D38 | Validate mã SV | Sau chuẩn hóa phải khớp `^SV\d{3}$`, nếu không → reject | `SV01A` → reject | B |
| D39 | Ngày | Thử lần lượt `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`; ngày không tồn tại → reject | `31/02/2024` → reject | B |
| D40 | Ngày tương lai | `ngay_sinh` > hôm nay → reject; `ngay_thanh_toan` > hôm nay → reject | `01/01/2030` → reject | B |
| D41 | Tiền | Bỏ `.`, `,`, khoảng trắng; chỉ giữ chữ số; parse int; `0 < x <= 1e9` | `1.500.000` → `1500000` | B |
| D42 | Email | Trim, lowercase; regex đơn giản; sai → `NULL` + warning, không reject cả dòng | ` A@B.COM ` → `a@b.com` | B |
| D43 | Họ tên | Trim, gộp khoảng trắng, không rỗng, tối đa 100 ký tự | `" Nguyễn  Văn  An "` → `Nguyễn Văn An` | B |
| D44 | Học kỳ | Chấp nhận `HK1-2025`, `2025-HK1`; chuẩn hóa `2025-HK1`; sai → reject | `HK2-2025` → `2025-HK2` | B |
| D45 | Trạng thái | Upper; map `SUCCESS/PENDING/FAILED`; giá trị khác → reject | `success` → `SUCCESS` | B |
| D46 | Trùng sinh viên | Sort `source_updated_at DESC, row_no DESC`; giữ bản đầu; bản còn lại `DUPLICATE/SUPERSEDED` | 2 dòng `SV001` → 1 dòng | B |
| D47 | Trùng giao dịch | Cùng `ma_giao_dich`: giữ bản mới nhất; bản cũ `DUPLICATE/SUPERSEDED` | 2 dòng `GD000001` → 1 dòng | B |
| D48 | Bản ghi cũ | Nếu `source_updated_at` < bản đã có trong đích → `STALE_RECORD/SKIPPED` | Không ghi đè dữ liệu mới | C |
| D49 | Giao dịch mồ côi | `ma_sv` không có trong tập sinh viên hợp lệ và không có trong dim → reject | `SV999` → `ORPHAN_STUDENT` | B |
| D50 | Trường bắt buộc | `ma_sv`, `ho_ten`, `ngay_sinh`, `updated_at` với CSV; `ma_giao_dich`, `ma_sv`, `so_tien`, `ngay_thanh_toan`, `hoc_ky`, `trang_thai`, `updated_at` với MySQL | Thiếu → reject | B |
| D51 | Header/encoding | Header sai hoặc file không đọc được → Fatal, dừng batch | Thiếu cột `ma_sv` → `INVALID_HEADER` | A |
| D52 | Lỗi DB | Không kết nối được nguồn/đích → Fatal, batch `FAILED` | MySQL tắt → `DB_UNAVAILABLE` | C |

**Chính sách cập nhật:**

- `dim_sinh_vien`: SCD Type 1.
  - Nếu chưa có `ma_sv` → insert.
  - Nếu có và `source_updated_at` mới hơn → update.
  - Nếu bằng hoặc cũ hơn → skip, ghi `STALE_RECORD`.
- `fact_thanh_toan`:
  - Nếu chưa có `ma_giao_dich` → insert.
  - Nếu có và bản mới hơn → update trạng thái/số tiền theo bản mới.
  - Nếu bằng hoặc cũ hơn → skip, ghi `STALE_RECORD`.
- Không xóa cứng. Nếu CSV là full snapshot, có thể đánh dấu `is_active = 0` cho sinh viên không còn trong nguồn — **optional**, không làm ở bản bắt buộc.

### 2.7. Chốt vận hành: batch, log, artifact, config, CLI

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D53 | Batch lifecycle | `RUNNING` → `SUCCESS`/`FAILED`; batch row commit trước khi load | C | M1 |
| D54 | Log format | `thời gian \| level \| batch_id \| module \| message`; console + file | C | M1 |
| D55 | Artifact | `artifacts/run_<batch_id>/` gồm `etl.log`, `landing/`, `dq_report.json`, `rejects.csv`, `counts.json` | C | M1 |
| D56 | Config | `.env` cho secrets; `config/etl.yaml` cho đường dẫn/rule; `.env.example` commit | C | M1 |
| D57 | CLI | `python -m etl run`; `--dry-run`; `--config` | C | M1 |
| D58 | Exit code | 0 = thành công; 1 = thất bại | C | M1 |
| D59 | Idempotency | Unique key + upsert; không truncate; chạy 2 lần `inserted = 0` | C | M1 |
| D60 | Reset demo | `docker compose down -v && docker compose up -d` cho lần demo sạch; không dùng giữa 2 lần chứng minh idempotency | C | M1 |
| D61 | Bí mật | Không commit `.env`; không hard-code mật khẩu; dùng user `etl` quyền tối thiểu | C | M1 |

**Cấu trúc artifact:**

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

**CLI tối thiểu:**

```powershell
python -m etl run
python -m etl run --dry-run
python -m etl run --config config/etl.yaml
```

### 2.8. Chốt kiểm thử và demo

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D62 | Test matrix | 12 kịch bản T01–T12 (Phụ lục C) | C | M1 |
| D63 | Tình huống lỗi bắt buộc | Target DB down + dữ liệu sai + file sai header | C | M1 |
| D64 | Demo | Kịch bản 7–8 phút, mỗi người trình bày phần mình | C | M3 |
| D65 | Bằng chứng | Ảnh/log/SQL cho từng kịch bản; lưu `docs/evidence/` | C | M3 |
| D66 | Báo cáo | 8 mục theo outline, có bảng so sánh script/tool | A | M4 |
| D67 | Video dự phòng | Quay demo 5–7 phút trước ngày bảo vệ | C | M4 |

### 2.9. Chốt quy trình làm việc

| ID | Nội dung | Đề xuất chốt | Người chốt | Hạn |
|---|---|---|---|---|
| D68 | Git | `main` ổn định; `dev` tích hợp; nhánh `feat/A-extract`, `feat/B-transform`, `feat/C-load` | C | M0 |
| D69 | Review | Mỗi PR cần 1 người review khác tác giả; C review các PR tích hợp | Cả nhóm | M0 |
| D70 | DoD | Code chạy + test + docs + evidence + review | Cả nhóm | M1 |
| D71 | Họp | 30 phút thứ Hai; checkpoint 15 phút thứ Sáu; cập nhật async mỗi ngày 3 dòng | Cả nhóm | M0 |
| D72 | Change control | Đổi `models.py`, DDL, mã lỗi, CLI phải báo nhóm + cập nhật tài liệu | Cả nhóm | M1 |
| D73 | AI | Ghi công cụ đã dùng; tự kiểm chứng code; không nộp nguyên văn output AI | Cả nhóm | M4 |

### 2.10. Checklist chốt M1 (bắt buộc)

- [ ] D01–D73 đã được đọc, thảo luận, đánh dấu **CHỐT** hoặc **ĐỔI**.
- [ ] `etl/models.py` đã commit và không còn thay đổi lớn.
- [ ] `sql/source/01_schema.sql`, `02_seed.sql` đã commit.
- [ ] `sql/warehouse/01_schema.sql` đã commit.
- [ ] `docker-compose.yml` chạy được, cả 2 schema tồn tại.
- [ ] 60 sinh viên + 60 giao dịch đã sinh xong; có đủ loại lỗi theo spec.
- [ ] `docs/mapping.md` đã có đủ trường, rule, mã lỗi.
- [ ] `docs/quy-tac-du-lieu.md` đã có rule + ví dụ before/after.
- [ ] Bảng test T01–T12 đã có owner và kỳ vọng.
- [ ] Cấu trúc repo, branch, lịch họp đã thống nhất.
- [ ] Mỗi người xác nhận task list và mốc bàn giao của mình.
- [ ] Biên bản chốt được lưu trong `docs/decision-log.md`.

> **Nếu một mục chưa chốt:** ghi rõ “CHƯA CHỐT”, người phụ trách, hạn chốt. Không được mặc định là đã hiểu giống nhau.

---

## 3. PHÂN CÔNG CHI TIẾT

### 3.1. Tổng quan

| Hạng mục | A | B | C |
|---|---|---|---|
| Mock data & nguồn | **R** | C | C |
| Extract & staging | **R** | C | C |
| Rule & transform | C | **R** | C |
| DQ report & reject | C | **R** | C |
| Warehouse & load | C | C | **R** |
| Pipeline & CLI | C | C | **R** |
| Docker & README | C | C | **R** |
| Test extract | **R** | C | C |
| Test transform | C | **R** | C |
| Test idempotency/failure | C | C | **R** |
| Báo cáo | **R** phần nguồn/extract | **R** phần DQ/mapping | **R** phần kiến trúc/load + tổng hợp |
| Slide/demo | **R** phần extract | **R** phần reject/DQ | **R** điều phối + load |

> R = responsible (chịu trách nhiệm chính); C = consulted (phối hợp/Review).

### 3.2. Người A — Source & Extract Engineer

**Mục tiêu vai trò:** Tạo bộ dữ liệu giả lập đủ bẩn và đủ tốt để chứng minh ETL; đưa dữ liệu từ hai nguồn vào staging một cách trung thực, có kiểm tra lỗi và lưu vết.

| ID | Công việc | Chi tiết và kết quả | Phụ thuộc | Nghiệm thu | Ước lượng | Hạn |
|---|---|---|---|---|---|---|
| A01 | Chốt spec mock data | Ghi rõ 60 SV + 60 giao dịch; phân bố lỗi: bao nhiêu trùng, sai ngày, thiếu trường, tiền âm, orphan; mã lỗi tương ứng | D01, D20–D28 | `docs/mock-data-spec.md` được B review | 2h | M1 |
| A02 | Viết script sinh dữ liệu | `scripts/gen_mock_data.py`, seed cố định, sinh CSV + SQL seed; không dùng tên/email thật | A01 | Chạy lại cho cùng kết quả; đủ 60 + 60 | 4h | M1 |
| A03 | Tạo MySQL nguồn | `sql/source/01_schema.sql`, `02_seed.sql`; database `payment_db`; user `etl` quyền tối thiểu | D09–D11 | `SELECT COUNT(*)` = 60; có dữ liệu bẩn | 3h | M1 |
| A04 | Ghép DB nguồn vào Docker | Đặt script vào `docker-entrypoint-initdb.d`; kiểm tra thứ tự init; healthcheck | C02 (C làm compose) | `docker compose up -d` tạo đủ bảng + seed | 2h | M1 |
| A05 | Viết extract CSV | `extract_students`: đọc UTF-8/BOM, kiểm tra header, tính SHA-256, copy landing, insert staging; lỗi header = Fatal | D31–D36 | Chạy được với file chuẩn và file lỗi | 4h | M2 |
| A06 | Viết extract MySQL | `extract_payments`: query full, ghi JSONL landing, insert staging; optional incremental theo `updated_at` | D21, D30 | Chạy được khi DB nguồn sống/tắt | 4h | M2 |
| A07 | Test extract | `tests/test_extract.py`: file thiếu header, file rỗng, BOM, sai delimiter, DB down | A05, A06 | `pytest tests/test_extract.py` pass | 3h | M2 |
| A08 | Tài liệu nguồn | `docs/nguon-du-lieu.md`: mô tả nguồn, schema, giả định, cách sinh dữ liệu, số lượng | A01–A06 | C review, khớp báo cáo | 2h | M2 |
| A09 | Bằng chứng extract | Ảnh count nguồn, landing files, staging count, log extract thành công/lỗi | A05–A07 | Lưu `docs/evidence/extract/` | 2h | M3 |
| A10 | Hỗ trợ tích hợp | Review mapping với B; kiểm tra dữ liệu nguồn khớp rule; sửa generator nếu thiếu case | B01 | Không còn case “không test được” | 2h | M2–M3 |
| A11 | Báo cáo + demo | Viết mục nguồn dữ liệu/extract; trình bày phần extract trong demo | A08–A10 | Bản nháp trước M4 | 4h | M4 |

**Checklist riêng của A:**

- [ ] Mock data có đủ 60 + 60, không dùng dữ liệu thật.
- [ ] Có ít nhất 1 file CSV mẫu “sạch” và 1 file “bẩn” hoặc một file có cả hai.
- [ ] Header CSV đúng 7 cột, không có cột lạ.
- [ ] Có ít nhất 1 bản ghi gây lỗi header/encoding để test Fatal.
- [ ] Extract không tự sửa dữ liệu; chỉ đưa raw vào staging.
- [ ] Landing lưu đúng bản ghi nguồn, có hash.
- [ ] Log ghi rõ batch_id, số dòng đọc được, lỗi nếu có.

### 3.3. Người B — Transform & Data Quality Engineer

**Mục tiêu vai trò:** Biến dữ liệu thô thành dữ liệu sạch, nhất quán, có thể nạp; mọi bản ghi không đạt phải bị loại có lý do và có thể truy vết.

| ID | Công việc | Chi tiết và kết quả | Phụ thuộc | Nghiệm thu | Ước lượng | Hạn |
|---|---|---|---|---|---|---|
| B01 | Viết mapping | `docs/mapping.md`: trường nguồn → đích, kiểu, rule, bắt buộc, xử lý lỗi; bảng mã reject | D20–D28 | A + C review; dùng làm căn cứ code | 3h | M1 |
| B02 | Viết rule chuẩn hóa | `etl/rules.py`: `normalize_student_id`, `normalize_date`, `normalize_money`, `normalize_email`, `normalize_name`, `normalize_semester`, `normalize_status` | D37–D45 | Hàm thuần, type hints, docstring, không đọc DB | 5h | M2 |
| B03 | Viết validation | Kiểm tra bắt buộc, regex, miền giá trị; trả `RuleError(code, reason)` | D37–D52 | Có test cho từng mã lỗi | 3h | M2 |
| B04 | Viết dedup | `deduplicate(rows, key, updated_at_field)`: sort giảm dần, giữ bản đầu, trả danh sách bị loại kèm lý do | D46–D47 | Deterministic; test 2 bản trùng/3 bản trùng | 3h | M2 |
| B05 | Transform sinh viên | `transform_students`: đọc staging, normalize, validate, dedup, trả `TransformResult` | B02–B04, A05 | Chạy trên 60 dòng; đúng số valid/reject | 4h | M2 |
| B06 | Transform thanh toán | `transform_payments(batch_id, known_student_ids)`: normalize, validate, dedup, orphan check | B02–B04, A06 | Orphan bị reject; không có FK treo | 4h | M2 |
| B07 | DQ report | `etl/dq.py`: counts, null rate, duplicate count, reject theo rule, reconciliation | B05–B06 | `dq_report.json` có số liệu khớp DB | 3h | M3 |
| B08 | Unit test rule | `tests/test_rules.py`: bảng 30+ case, gồm biên, Unicode, ngày hợp lệ/không tồn tại, tiền nhiều định dạng | B02–B03 | `pytest tests/test_rules.py` pass | 4h | M2 |
| B09 | Unit test transform | `tests/test_transform.py`: dedup, stale, orphan, thiếu trường, trùng mã giao dịch | B04–B06 | `pytest tests/test_transform.py` pass | 3h | M2 |
| B10 | Tài liệu rule | `docs/quy-tac-du-lieu.md`: rule, ví dụ before/after, lý do chọn reject/warning | B01–B06 | C review; khớp báo cáo | 2h | M3 |
| B11 | Review mock data | Kiểm tra A02 có đủ case cho mọi rule; yêu cầu bổ sung nếu thiếu | A02 | Mỗi rule có ít nhất 1 case | 1h | M1–M2 |
| B12 | Báo cáo + demo | Viết mục làm sạch/mapping/DQ; trình bày reject log và DQ report | B07, B10 | Bản nháp trước M4 | 4h | M4 |

**Checklist riêng của B:**

- [ ] Mỗi rule có ví dụ before/after trong tài liệu.
- [ ] Không tự đoán dữ liệu không xác định; chỉ chuẩn hóa biến thể xác định.
- [ ] Phân biệt rõ Reject / Warning / Fatal.
- [ ] Dedup có tie-breaker rõ ràng, không phụ thuộc thứ tự file.
- [ ] Reject record giữ raw data + rule_code + reason + disposition.
- [ ] DQ report có đối soát `extracted = valid + rejected`.
- [ ] Test có cả case thành công và case thất bại.

### 3.4. Người C — Load & Integration Engineer

**Mục tiêu vai trò:** Đưa dữ liệu sạch vào kho đích an toàn, idempotent; vận hành pipeline, log, artifact; ghép 3 phần thành demo chạy được.

| ID | Công việc | Chi tiết và kết quả | Phụ thuộc | Nghiệm thu | Ước lượng | Hạn |
|---|---|---|---|---|---|---|
| C01 | Schema kho đích | `sql/warehouse/01_schema.sql`: staging, dim, fact, batch, reject; unique, FK, index, CHECK | D22, D30 | Chạy được trên DB trống; không lỗi | 4h | M1 |
| C02 | Docker Compose | `docker-compose.yml`: MySQL 8, healthcheck, port 3306, volume, init scripts; `.env.example` | D09–D12 | `docker compose up -d` sạch; 2 schema tồn tại | 3h | M1 |
| C03 | Config & DB helper | `etl/config.py`, `etl/db.py`: đọc `.env` + YAML, kết nối, transaction, cursor | D36 | Không hard-code secret; lỗi kết nối rõ ràng | 3h | M1 |
| C04 | Load reject | `load_rejects`: ghi `etl_reject`, dùng connection riêng/autocommit để không mất log khi load lỗi | D31, D53 | Reject còn nguyên khi batch FAILED | 2h | M2 |
| C05 | Load sinh viên | `load_students`: upsert SCD1, so sánh `source_updated_at`, stale → skip; trả `LoadStats` | C01, C03 | Insert/update/skip đúng; không nhân đôi | 4h | M2 |
| C06 | Load thanh toán | `load_payments`: upsert theo `ma_giao_dich`, resolve `student_sk`, FK; trả `LoadStats` | C01, C05 | Không orphan; không nhân đôi | 4h | M2 |
| C07 | Batch lifecycle | `etl/batch.py`: create RUNNING, update counts, finish SUCCESS/FAILED, error_message | C01 | Batch row tồn tại cả khi lỗi | 3h | M2 |
| C08 | Pipeline | `etl/pipeline.py`: orchestrate 10 bước; phân loại lỗi; rollback; artifacts | C04–C07, A/B | Chạy end-to-end; exit code đúng | 5h | M3 |
| C09 | CLI & logging | `etl/__main__.py`: `run`, `--dry-run`, `--config`; log console + file | C08 | `python -m etl run` chạy; log đúng format | 2h | M3 |
| C10 | Artifact writer | Ghi `dq_report.json`, `rejects.csv`, `counts.json`, `etl.log` vào `artifacts/run_<batch_id>/` | C08, B07 | Đủ file; số liệu khớp DB | 2h | M3 |
| C11 | Test idempotency | `tests/test_idempotency.py`: chạy 2 lần, counts không đổi; sửa 1 bản ghi → updated=1 | C05–C08 | Pass; có log chứng minh | 3h | M3 |
| C12 | Test failure | `tests/test_failure.py`: target down, rollback, batch FAILED; file header sai | C08 | Không có dữ liệu dở dang | 3h | M3 |
| C13 | README & runbook | Cài đặt, chạy, reset, troubleshoot, lệnh demo | C02–C12 | Người khác làm theo chạy được | 3h | M3 |
| C14 | Script demo | `scripts/run_demo.ps1`, `scripts/reset_demo.ps1` | C13 | Một lệnh chạy demo | 2h | M3 |
| C15 | Bằng chứng | `docs/test-evidence.md`: bảng test, ảnh, log, SQL count | C11–C12 | Đủ T01–T12 | 3h | M3 |
| C16 | Tích hợp & slides | Merge A/B, sửa interface, làm slide, điều phối rehearsal, quay video | Tất cả | Demo 2 lần trơn tru | 5h | M4 |

**Checklist riêng của C:**

- [ ] Unique index trên `ma_sv` và `ma_giao_dich`.
- [ ] FK từ fact sang dim; không nạp payment trước student.
- [ ] Batch row được commit trước khi load để luôn có dấu vết.
- [ ] Load lỗi → rollback, không có bản ghi dở dang.
- [ ] Chạy lần 2 → `inserted = 0`, tổng dòng không đổi.
- [ ] Stale record không ghi đè bản mới.
- [ ] Log có batch_id và lỗi rõ ràng.
- [ ] README chạy được từ máy sạch.
- [ ] Không commit `.env` hoặc mật khẩu.

### 3.5. Việc chung của cả nhóm

| ID | Công việc | Người chủ trì | Kết quả | Hạn |
|---|---|---|---|---|
| S01 | Kickoff, đọc đề, chốt D01–D73 | C | Biên bản họp + Decision Log | M0 |
| S02 | Chốt `models.py`, staging columns, function signatures | B + C | Contract commit, không đổi tùy tiện | M1 |
| S03 | Họp tuần + checkpoint | C | Biên bản 3 dòng: đã làm/đang làm/vướng | Hàng tuần |
| S04 | Review chéo PR | C | Mỗi PR có 1 review | Liên tục |
| S05 | End-to-end test | C | Chạy 2 lần + 1 lỗi | M3 |
| S06 | Báo cáo | A | Đủ 8 mục, số liệu thật | M4 |
| S07 | Slide | C | Mỗi người 1–2 slide | M4 |
| S08 | Rehearsal + video | C | Demo 7 phút + video dự phòng | M4 |
| S09 | Checklist nộp bài | C | Không thiếu tệp, đúng hạn | M4 |
| S10 | Ghi công cụ AI | A | Mục ngắn trong báo cáo | M4 |

### 3.6. Ma trận bàn giao

| Từ | Đến | Bàn giao | Thời điểm | Điều kiện nhận |
|---|---|---|---|---|
| C | A/B | `docker-compose.yml`, schema, `config.py`, `db.py` | M1 | `docker compose up -d` chạy; 2 schema tồn tại |
| A | B | Staging tables + 60 dòng mẫu + spec dữ liệu bẩn | M2 | Đúng cột, đúng batch_id, có case lỗi |
| B | C | `TransformResult` + reject list + DQ dict | M2 | Hàm chạy được, test pass, không đọc DB trực tiếp |
| C | A/B | `load.py`, batch lifecycle, pipeline skeleton | M2 | Load được fixture; lỗi rõ ràng |
| C | Cả nhóm | End-to-end run + artifact + evidence | M3 | 2 lần chạy, 1 lỗi, số liệu khớp |
| B | C | `dq_report` + `rejects.csv` format | M3 | C ghi được artifact không cần sửa |
| A/B | C | Nội dung báo cáo + slide phần mình | M4 | C review, không mâu thuẫn số liệu |

### 3.7. Nguyên tắc phối hợp

1. **Không chờ đợi:** dùng fixture/interface để làm song song. A dùng CSV mẫu; B dùng staging giả; C dùng canonical giả.
2. **Không sửa file của người khác mà không báo:** đặc biệt `models.py`, `config/etl.yaml`, DDL.
3. **PR nhỏ:** mỗi PR một việc; tránh PR 20 file.
4. **Số liệu phải thật:** báo cáo lấy từ lần chạy, không bịa.
5. **Mỗi người chạy được toàn pipeline:** không chỉ chạy phần mình.
6. **Khi bí quá 30 phút:** báo nhóm, không tự ý đổi kiến trúc.

---

## 4. LỘ TRÌNH VÀ MỐC BÀN GIAO

### 4.1. Kế hoạch 4 tuần

| Tuần | A | B | C | Mốc |
|---|---|---|---|---|
| **Tuần 1** | A01–A04: spec, mock data, MySQL nguồn, ghép Docker | B01, B11: mapping, review mock data | C01–C03: DDL, Docker, config/db | **M1:** chốt contract, DDL, 60+60, mapping |
| **Tuần 2** | A05–A08: extract CSV/MySQL, test, tài liệu nguồn | B02–B09: rule, transform, test | C04–C07: load, batch; ghép fixture | **M2:** extract + transform đến staging, unit test xanh |
| **Tuần 3** | A09–A10: evidence, hỗ trợ tích hợp | B07, B10, B12: DQ report, tài liệu, hỗ trợ tích hợp | C08–C15: pipeline, idempotency, failure, README, evidence | **M3:** end-to-end, 2 lần chạy, 1 lỗi |
| **Tuần 4** | A11: báo cáo + demo extract | B12: báo cáo + demo DQ | C16: tích hợp, slide, rehearsal, video | **M4:** demo thử, nộp |

### 4.2. Chi tiết từng tuần

**Tuần 1 — Chốt và dựng nền**

- Ngày 1: họp kickoff, đọc đề, thống nhất D01–D19.
- Ngày 2: chốt D20–D36; tạo repo skeleton; C dựng Docker.
- Ngày 3: A sinh mock data; B viết mapping; C viết DDL.
- Ngày 4: review chéo; A kiểm tra dữ liệu bẩn; B kiểm tra rule; C kiểm tra schema.
- Ngày 5: **Gate M1**, ký checklist 2.10; ai chưa xong thì họp bổ sung.

**Tuần 2 — Extract + Transform**

- A làm extract, test file lỗi, landing/staging.
- B làm rule, transform, test; bắt đầu DQ.
- C làm load + batch; ghép thử bằng fixture.
- Thứ Sáu: **M2** — staging có 60 + 60 dòng; test transform pass; C load được fixture.

**Tuần 3 — End-to-end + bằng chứng**

- Ghép pipeline; chạy lần 1; sửa lỗi tích hợp.
- Chạy lần 2; chứng minh idempotency.
- Test target down, file header sai.
- Viết README, evidence, DQ report.
- Thứ Sáu: **M3** — demo nội bộ 1 lần; chốt số liệu báo cáo.

**Tuần 4 — Báo cáo + bảo vệ**

- Viết báo cáo, ghép slide, rehearsal 2 lần.
- Quay video dự phòng.
- Kiểm tra checklist nộp bài; nộp trước hạn ít nhất 1 ngày.

### 4.3. Phương án nén 2 tuần

Nếu thời gian còn ít:

- **Ngày 1–2:** chốt contract + DDL + mock data + mapping.
- **Ngày 3–6:** A extract, B transform, C load; tích hợp mỗi ngày.
- **Ngày 7–9:** end-to-end, 2 lần chạy, 1 lỗi, evidence.
- **Ngày 10–12:** báo cáo, slide, rehearsal.
- Cắt: incremental, `is_active`, SCD2, dry-run nâng cao, dashboard.

### 4.4. Lịch họp

| Buổi | Thời lượng | Nội dung |
|---|---|---|
| Thứ Hai | 30 phút | Chốt việc tuần, kiểm tra blocker, cập nhật Decision Log |
| Thứ Sáu | 15 phút | Checkpoint: demo phần đã xong, test pass, rủi ro |
| Hàng ngày | 3 dòng chat | Đã làm / đang làm / vướng |

---

## 5. QUY TRÌNH TÍCH HỢP VÀ KIỂM SOÁT CHẤT LƯỢNG

### 5.1. Git và review

```text
main            # bản ổn định để nộp
└── dev         # tích hợp
    ├── feat/A-extract
    ├── feat/B-transform
    └── feat/C-load
```

- Mỗi PR phải:
  - [ ] Chạy được lệnh liên quan.
  - [ ] `pytest` pass (hoặc test phần mình).
  - [ ] Không có secret trong code.
  - [ ] Có log/evidence nếu là phần demo.
  - [ ] Được 1 người khác review.
- Commit message gợi ý:
  - `feat(extract): add CSV extractor with BOM handling`
  - `fix(transform): reject invalid semester format`
  - `docs(report): add mapping table`

### 5.2. Thứ tự tích hợp

1. C dựng schema + load fixture.
2. A extract → staging.
3. B transform staging → canonical + reject.
4. C load reject + dim + fact.
5. Nối pipeline end-to-end.
6. Chạy 2 lần + lỗi.
7. Viết README/evidence.

Không tích hợp theo kiểu “chờ cả 3 xong rồi mới ghép”. Ghép từng lớp, mỗi lớp có fixture.

### 5.3. Test gate

| Gate | Điều kiện | Người kiểm tra |
|---|---|---|
| G1 | `test_rules.py` pass | B |
| G2 | `test_extract.py` pass | A |
| G3 | Load fixture vào dim/fact thành công | C |
| G4 | End-to-end lần 1 thành công | C |
| G5 | Chạy lần 2 `inserted = 0` | C |
| G6 | Target down → batch FAILED, không dữ liệu dở dang | C |
| G7 | Máy sạch làm theo README chạy được | A/B kiểm tra chéo |

### 5.4. Definition of Done

Một task chỉ được coi là xong khi:

- [ ] Code chạy được, không lỗi cú pháp.
- [ ] Có test hoặc bằng chứng chạy thực tế.
- [ ] Không hard-code secret.
- [ ] Log rõ ràng, không dùng `print` bừa bãi.
- [ ] Tài liệu/README cập nhật nếu có thay đổi hành vi.
- [ ] PR được review.
- [ ] Số liệu trong báo cáo khớp lần chạy thật.

### 5.5. Xử lý thay đổi hợp đồng

Khi muốn đổi `models.py`, cột staging, mã lỗi, hoặc CLI:

1. Tạo issue/ghi vào Decision Log: lý do, ảnh hưởng ai.
2. Báo trong nhóm chat.
3. Cập nhật tài liệu + test trước.
4. Merge thay đổi contract trước, sau đó mới merge code sử dụng.
5. Không đổi “âm thầm” trong PR khác.

---

## 6. RỦI RO VÀ PHƯƠNG ÁN DỰ PHÒNG

| Rủi ro | Xác suất | Ảnh hưởng | Giảm thiểu | Owner |
|---|---|---|---|---|
| Interface thay đổi liên tục | Trung bình | Cao | Chốt M1; change control; review chéo | C |
| C quá tải vì vừa load vừa tích hợp | Cao | Cao | Ghép sớm từ tuần 2; A/B hỗ trợ test; dùng fixture | C |
| Docker/MySQL lỗi trên Windows | Trung bình | Cao | Test ngay tuần 1; fallback MySQL local; ghi lỗi vào README | C |
| Mock data không đủ case | Trung bình | Trung bình | Spec A01 có số lượng cụ thể; B review B11 | A |
| Chạy 2 lần vẫn nhân đôi | Trung bình | Cao | Unique index + upsert; test T08; không truncate | C |
| Log/reject không đủ chi tiết | Trung bình | Trung bình | Template reject; review B01/B07 | B |
| Date format gây nhầm | Trung bình | Trung bình | Ghi rõ `dd/mm/yyyy`; test `01/02/2025` | B |
| Encoding/BOM làm hỏng tiếng Việt | Trung bình | Trung bình | Đọc UTF-8-SIG; test BOM | A |
| Merge conflict | Trung bình | Thấp | PR nhỏ; C giữ `pipeline.py` | Cả nhóm |
| Thành viên vắng/bận | Thấp | Cao | Tài liệu hóa; backup người review; không phụ thuộc 1 người | Cả nhóm |
| Hết thời gian | Cao | Cao | Cắt optional trước; giữ demo/test/evidence | Cả nhóm |

---

## 7. CHECKLIST NGHIỆM THU CUỐI

### 7.1. Kỹ thuật

- [ ] `docker compose up -d` từ máy sạch tạo đủ 2 schema.
- [ ] `python -m etl run` chạy thành công.
- [ ] Lần 2 `inserted = 0`, tổng số dòng không đổi.
- [ ] `etl_reject` có mẫu cho từng loại lỗi chính.
- [ ] `etl_batch` có 2 bản ghi thành công + 1 bản ghi thất bại.
- [ ] Target down → batch FAILED, không dữ liệu dở dang.
- [ ] `pytest` pass.
- [ ] Không có secret trong repo.
- [ ] README đủ bước cài đặt/chạy/reset.

### 7.2. Báo cáo

- [ ] Đủ 8 mục theo outline.
- [ ] Có sơ đồ kiến trúc và luồng dữ liệu.
- [ ] Có bảng mapping trường.
- [ ] Có bảng test với kết quả thật.
- [ ] Có bảng so sánh script/on-prem/cloud.
- [ ] Có phần nhận xét ưu/nhược, hướng phát triển.
- [ ] Có ghi công cụ AI đã dùng.

### 7.3. Demo

- [ ] Kịch bản 7–8 phút, tập 2 lần.
- [ ] Mỗi thành viên trình bày phần mình.
- [ ] Có video dự phòng.
- [ ] Trả lời được câu hỏi trong Phụ lục E.
- [ ] Không phụ thuộc mạng/internet khi demo.

### 7.4. Nộp bài

- [ ] Đúng tên file/quy cách giảng viên yêu cầu.
- [ ] Đủ báo cáo, source, data, README, evidence.
- [ ] Nộp trước hạn ít nhất 1 ngày.
- [ ] Lưu bản backup USB/cloud.

---

## 8. PHỤ LỤC

### Phụ lục A — Data dictionary

**CSV `sinh_vien.csv`:**

| Trường | Kiểu | Bắt buộc | Ví dụ | Ghi chú |
|---|---|---|---|---|
| `ma_sv` | string | Có | `SV001` | Chuẩn hóa `^SV\d{3}$` |
| `ho_ten` | string | Có | `Nguyễn Văn An` | Tối đa 100 ký tự |
| `ngay_sinh` | string | Có | `15/03/2004` | Nhận 3 định dạng |
| `email` | string | Không | `an@example.edu.vn` | Sai → NULL + warning |
| `lop` | string | Có | `CNTT01` | Tối đa 20 ký tự |
| `khoa` | string | Có | `CNTT` | Tối đa 100 ký tự |
| `updated_at` | datetime | Có | `2025-01-10 08:00:00` | Dùng để dedup/stale |

**MySQL `thanh_toan`:**

| Trường | Kiểu | Bắt buộc | Ví dụ | Ghi chú |
|---|---|---|---|---|
| `id` | bigint | Có | `1` | Auto increment |
| `ma_giao_dich` | varchar | Có | `GD000001` | Unique sau chuẩn hóa |
| `ma_sinh_vien` | varchar | Có | `SV001` | Phải tồn tại trong dim |
| `so_tien` | varchar | Có | `1.500.000` | Chuẩn hóa int VND |
| `ngay_thanh_toan` | varchar | Có | `15/01/2025` | Không ở tương lai |
| `hoc_ky` | varchar | Có | `2025-HK1` | Chuẩn hóa |
| `trang_thai` | varchar | Có | `SUCCESS` | 3 giá trị |
| `updated_at` | datetime | Có | `2025-01-15 09:00:00` | Dedup/stale |

### Phụ lục B — Mã reject

| Mã | Mức | Điều kiện | Hành động | Ví dụ |
|---|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | Thiếu trường bắt buộc | Loại dòng | `ma_sv` rỗng |
| `INVALID_STUDENT_ID` | Reject | Sai định dạng sau chuẩn hóa | Loại dòng | `SV01A` |
| `INVALID_PAYMENT_ID` | Reject | Sai định dạng `GD######` | Loại dòng | `GD12` |
| `INVALID_DATE` | Reject | Không parse được/không tồn tại | Loại dòng | `31/02/2024` |
| `FUTURE_DATE` | Reject | Ngày > hôm nay | Loại dòng | `01/01/2030` |
| `INVALID_AMOUNT` | Reject | Không phải số, ≤ 0, > 1e9 | Loại dòng | `-500000` |
| `INVALID_SEMESTER` | Reject | Sai `YYYY-HK1/HK2` | Loại dòng | `HK1-25` |
| `INVALID_STATUS` | Reject | Không thuộc 3 giá trị | Loại dòng | `DONE` |
| `INVALID_EMAIL` | Warning | Sai regex | Giữ dòng, email NULL | `abc@` |
| `DUPLICATE` | Superseded | Trùng business key | Giữ bản mới, log bản cũ | 2 dòng `SV001` |
| `STALE_RECORD` | Skipped | Bản mới đến cũ hơn bản đích | Không ghi đè | `updated_at` cũ |
| `ORPHAN_STUDENT` | Reject | Payment không có student | Loại dòng | `SV999` |
| `INVALID_HEADER` | Fatal | Thiếu/sai cột CSV | Dừng batch | Thiếu `ma_sv` |
| `INVALID_ENCODING` | Fatal | Không đọc được file | Dừng batch | File nhị phân |
| `DB_UNAVAILABLE` | Fatal | Không kết nối DB | Dừng batch | MySQL tắt |
| `UNKNOWN_ERROR` | Fatal | Lỗi không xác định | Dừng batch, log stacktrace | Bug code |

### Phụ lục C — Test matrix

| Mã | Kịch bản | Dữ liệu | Kỳ vọng | Owner | Minh chứng |
|---|---|---|---|---|---|
| T01 | Happy path | 60 SV + 60 GD hợp lệ | Dim/fact đủ, không reject sai | A/B/C | Count + log |
| T02 | Trùng sinh viên | 2 dòng cùng `ma_sv` | 1 dòng dim, 1 reject `DUPLICATE` | B | `etl_reject` |
| T03 | Trùng giao dịch | 2 dòng cùng `ma_giao_dich` | 1 dòng fact, 1 reject | B | `etl_reject` |
| T04 | Sai ngày | `31/02/2024` | Reject `INVALID_DATE` | B | `etl_reject` |
| T05 | Thiếu mã SV | `ma_sv` rỗng | Reject `MISSING_REQUIRED_FIELD` | B | `etl_reject` |
| T06 | Tiền âm/chữ | `-500000`, `abc` | Reject `INVALID_AMOUNT` | B | `etl_reject` |
| T07 | Orphan | `SV999` không tồn tại | Reject `ORPHAN_STUDENT` | B | `etl_reject` |
| T08 | Chạy lần 2 | Cùng dữ liệu | `inserted=0`, count không đổi | C | Log + SQL |
| T09 | Target down | Stop MySQL đích | Batch FAILED, không dữ liệu dở | C | Log + SQL |
| T10 | Sai header | Bỏ cột `ma_sv` | Extract Fatal, batch FAILED | A | Log |
| T11 | Sửa 1 bản ghi | Đổi email 1 SV | `updated=1`, không nhân đôi | C | Log + SQL |
| T12 | Stale | Bản ghi cũ hơn | Skip, log `STALE_RECORD` | C | `etl_reject` |

### Phụ lục D — Checklist bằng chứng

- [ ] `docs/evidence/source-counts.png`
- [ ] `docs/evidence/landing-files.png`
- [ ] `docs/evidence/staging-counts.png`
- [ ] `docs/evidence/run1-terminal.png`
- [ ] `docs/evidence/run1-counts.json`
- [ ] `docs/evidence/run1-rejects.png`
- [ ] `docs/evidence/run2-terminal.png`
- [ ] `docs/evidence/run2-counts.json`
- [ ] `docs/evidence/target-counts.sql`
- [ ] `docs/evidence/failure-target-down.png`
- [ ] `docs/evidence/bad-header.png`
- [ ] `docs/evidence/pytest.png`
- [ ] `docs/evidence/README-clean-run.png`
- [ ] `docs/demo-backup.mp4`

### Phụ lục E — Câu hỏi vấn đáp theo người

**A — Nguồn & Extract:**

1. Vì sao cần landing và staging thay vì đọc thẳng vào transform?
2. Xử lý BOM/encoding tiếng Việt thế nào?
3. Làm sao biết extract đủ dữ liệu? (count, hash, đối soát)
4. Nếu file CSV tăng lên 1 triệu dòng thì sửa gì?
5. Nếu nguồn MySQL đổi schema thì phát hiện thế nào?

**B — Transform & DQ:**

1. Vì sao chọn quy tắc chuẩn hóa này?
2. Dedup chọn bản nào, tie-breaker ra sao?
3. Phân biệt Reject / Warning / Fatal thế nào?
4. Vì sao không tự sửa dữ liệu sai?
5. Đo chất lượng dữ liệu bằng những chiều nào?

**C — Load & Integration:**

1. Upsert SCD1 hoạt động thế nào?
2. Chứng minh idempotency bằng gì?
3. Transaction/rollback xử lý ra sao?
4. Nếu load lỗi giữa chừng thì dữ liệu đích thế nào?
5. Vì sao không truncate bảng trước khi nạp?

**Cả nhóm:**

1. Trình bày luồng end-to-end từ CSV/MySQL đến kho đích.
2. Dữ liệu nào có thẩm quyền: Academic hay Finance?
3. ETL khác ELT ở đâu, vì sao chọn ETL?
4. Khi nào nên dùng công cụ ETL thay vì script?
5. Demo có hạn chế gì, hướng phát triển là gì?

### Phụ lục F — Mẫu báo cáo tuần

```text
TUẦN: ............
NGƯỜI: ...........

Đã làm:
- ...

Đang làm:
- ...

Vướng/blocker:
- ...

Cần nhóm chốt:
- ...

Rủi ro:
- ...

Minh chứng đã có:
- ...
```

### Phụ lục G — Mẫu Decision Log

| ID | Nội dung | Quyết định | Người chốt | Ngày | Trạng thái |
|---|---|---|---|---|---|
| D01 | Quy mô dữ liệu | 60 + 60 | Cả nhóm | .... | CHỐT |
| D.. | ... | ... | ... | .... | CHỐT/ĐỔI/CHƯA CHỐT |

**Mẫu yêu cầu đổi hợp đồng:**

```text
Người đề xuất:
Nội dung đổi:
Lý do:
Ảnh hưởng (A/B/C):
Test cần cập nhật:
Người đồng ý:
Ngày:
```

---

## 9. VIỆC CẦN LÀM NGAY SAU KHI ĐỌC TÀI LIỆU NÀY

1. Điền tên nhóm/thành viên vào đầu file.
2. Mỗi người đọc D01–D73, đánh dấu chỗ chưa đồng ý.
3. Họp 60 phút để chốt, ghi kết quả vào `docs/decision-log.md`.
4. C tạo repo skeleton + `docker-compose.yml`; A bắt đầu A01; B bắt đầu B01.
5. Chốt M1 trước khi viết code tích hợp.

> **Tiêu chí thành công của tài liệu này:** đến cuối tuần 1, ba người có thể mô tả giống nhau về luồng dữ liệu, tên bảng, tên cột, mã lỗi và việc mình phải làm — mà không cần hỏi lại.
