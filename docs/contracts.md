# HỢP ĐỒNG DỮ LIỆU VÀ INTERFACE — CHỦ ĐỀ 02

> Tài liệu này là **nguồn sự thật** cho A, B, C. Nếu code khác tài liệu, sửa code hoặc cập nhật tài liệu trước khi merge.
> Tài liệu nền chung. Người review: B (model/rules), C (DDL/load).

---

## 1. Nguyên tắc

1. Một repo, một MySQL, một bộ contract.
2. A chỉ extract; B chỉ transform; C chỉ load/orchestrate.
3. Không module nào tự gọi `sys.exit` hoặc `print`; dùng `logging` và raise exception.
4. Mọi bản ghi bị loại phải có `RejectRecord` với raw data + rule + lý do.
5. Load phải idempotent: unique key + upsert; không truncate.
6. Không commit secret; dùng `.env`.

---

## 2. Kiến trúc

```text
CSV sinh viên ──► extract_students ──► landing + stg_sinh_vien ──┐
                                                                  ├──► transform_students ──► canonical + rejects
MySQL thanh toán ─► extract_payments ─► landing + stg_thanh_toan ─┘

canonical + rejects ──► load_rejects ──► etl_reject
                    ──► load_students ──► dim_sinh_vien
                    ──► load_payments ──► fact_thanh_toan

mọi bước ──► etl_batch + artifacts + dq_report
```

---

## 3. Database

| Schema | Vai trò | Ai ghi |
|---|---|---|
| `payment_db` | Nguồn Finance | A tạo schema + seed |
| `edu_dw` | Kho đích | C load; DDL thuộc nền chung |

### 3.1. Bảng đích

| Bảng | Vai trò |
|---|---|
| `stg_sinh_vien` | Dữ liệu CSV thô |
| `stg_thanh_toan` | Dữ liệu MySQL thô |
| `dim_sinh_vien` | Sinh viên đã chuẩn hóa, SCD Type 2 (mỗi `ma_sv` có lịch sử phiên bản) |
| `fact_thanh_toan` | Giao dịch đã chuẩn hóa |
| `etl_batch` | Audit từng lần chạy |
| `etl_reject` | Audit bản ghi bị loại/skip |
| `etl_watermark` | Watermark `updated_at` bền vững cho từng nguồn (incremental) |

### 3.2. Khóa

| Đối tượng | Business key | Surrogate key |
|---|---|---|
| Sinh viên | `ma_sv` (`^SV\d{3}$`) | `student_sk` (mỗi phiên bản một giá trị) |
| Giao dịch | `ma_giao_dich` (`^GD\d{6}$`) | `payment_sk` |

- `dim_sinh_vien` là SCD2: unique `(ma_sv, version)`; mỗi `ma_sv` có **đúng một** phiên bản mở (`is_current = 1`, `valid_to IS NULL`) do `load_students` bảo đảm và test kiểm chứng. Cột: `valid_from DATETIME(6) NOT NULL`, `valid_to DATETIME(6) NULL`, `is_current TINYINT(1)`, `version INT` (bắt đầu từ 1).
- `fact_thanh_toan.student_sk` là FK tới `dim_sinh_vien.student_sk` và trỏ tới phiên bản dimension đúng ngày thanh toán (xem §10.6).
- `etl_reject.batch_id` là FK tới `etl_batch.batch_id`.

---

## 4. Staging contract

> A phải insert đúng các cột này. Không tự thêm/bớt cột.

### 4.1. `stg_sinh_vien`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `batch_id` | CHAR(36) | Bắt buộc |
| `row_no` | INT | Số thứ tự dòng trong CSV, bắt đầu từ 1 |
| `ma_sv_raw` | VARCHAR(100) | Giữ nguyên như nguồn |
| `ho_ten_raw` | VARCHAR(255) | |
| `ngay_sinh_raw` | VARCHAR(50) | |
| `email_raw` | VARCHAR(255) | |
| `lop_raw` | VARCHAR(50) | |
| `khoa_raw` | VARCHAR(100) | |
| `updated_at_raw` | VARCHAR(50) | |
| `raw_line` | TEXT | Dòng CSV gốc |

### 4.2. `stg_thanh_toan`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `batch_id` | CHAR(36) | Bắt buộc |
| `row_no` | INT | Số thứ tự bản ghi |
| `ma_giao_dich_raw` | VARCHAR(100) | |
| `ma_sv_raw` | VARCHAR(100) | |
| `so_tien_raw` | VARCHAR(50) | |
| `ngay_thanh_toan_raw` | VARCHAR(50) | |
| `hoc_ky_raw` | VARCHAR(50) | |
| `trang_thai_raw` | VARCHAR(50) | |
| `updated_at_raw` | VARCHAR(50) | |
| `raw_json` | TEXT | JSON của bản ghi nguồn |

---

## 5. Canonical models

Nằm trong `etl/models.py`:

- `StudentCanonical`
- `PaymentCanonical`
- `RejectRecord`
- `TransformResult`
- `LoadStats`

Các model dùng `extra="forbid"`; không thêm field tùy tiện.

```python
class StudentCanonical(BaseModel):
    ma_sv: str                 # ^SV\d{3}$
    ho_ten: str                # 1..100
    ngay_sinh: date
    email: str | None
    lop: str | None
    khoa: str | None
    source_updated_at: datetime | None

class PaymentCanonical(BaseModel):
    ma_giao_dich: str          # ^GD\d{6}$
    ma_sv: str                 # ^SV\d{3}$
    so_tien: int               # 0 < x <= 1_000_000_000
    ngay_thanh_toan: date
    hoc_ky: str                # ^\d{4}-HK[12]$
    trang_thai: Literal["SUCCESS", "PENDING", "FAILED"]
    source_updated_at: datetime | None

class RejectRecord(BaseModel):
    source: Literal["CSV", "MYSQL"]
    raw: dict
    rule_code: str
    reason: str
    disposition: Literal["REJECTED", "SUPERSEDED", "SKIPPED"]
    row_no: int | None
```

---

## 6. Function signatures

> `settings=None` nghĩa là hàm tự gọi `get_settings()`. Pipeline truyền settings tường minh.

```python
# etl/extract.py — A
def extract_students(
    batch_id: str,
    settings: Settings | None = None,
    *,
    since: datetime | None = None,
) -> int: ...
def extract_payments(
    batch_id: str,
    settings: Settings | None = None,
    *,
    since: datetime | None = None,
) -> int: ...

# etl/rules.py — B (pure functions, no DB)
def normalize_student_id(value: str) -> str: ...
def normalize_payment_id(value: str) -> str: ...
def parse_date(value: str, formats: Sequence[str]) -> date: ...
def normalize_money(value: str) -> int: ...
def normalize_email(value: str | None) -> str | None: ...
def normalize_name(value: str) -> str: ...
def normalize_semester(value: str) -> str: ...
def normalize_status(value: str) -> str: ...

# etl/transform.py — B
def transform_students(batch_id: str, settings: Settings | None = None) -> TransformResult: ...
def transform_payments(
    batch_id: str,
    known_student_ids: set[str],
    settings: Settings | None = None,
) -> TransformResult: ...

# etl/dq.py — B
def build_dq_report(
    students: TransformResult,
    payments: TransformResult,
    load_stats: dict,
    settings: Settings | None = None,
    *,
    extra_rejects: Sequence[RejectRecord] = (),
) -> dict: ...
def rejects_to_rows(rejects: list[RejectRecord]) -> list[dict]: ...

# etl/load.py — C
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
def get_stale_rejects(
    batch_id: str,
    settings: Settings | None = None,
) -> list[RejectRecord]: ...
def get_existing_student_ids(settings: Settings | None = None) -> set[str]: ...

# etl/batch.py — C
def create_batch(
    batch_id: str,
    run_mode: str = "FULL",
    source_file_hash: str | None = None,
    settings: Settings | None = None,
) -> None: ...
def update_batch_counts(
    batch_id: str,
    *,
    extracted: int | None = None,
    valid: int | None = None,
    rejected: int | None = None,
    inserted: int | None = None,
    updated: int | None = None,
    skipped: int | None = None,
    settings: Settings | None = None,
) -> None: ...
def finish_batch(
    batch_id: str,
    status: str,
    error_message: str | None = None,
    settings: Settings | None = None,
    *,
    watermarks: Mapping[str, datetime] | None = None,
) -> None: ...
def get_batch(batch_id: str, settings: Settings | None = None) -> dict | None: ...

# etl/watermark.py — C
def read_watermarks(
    settings: Settings | None = None,
) -> dict[str, datetime | None]: ...
def batch_source_maxima(
    batch_id: str,
    settings: Settings | None = None,
) -> dict[str, datetime]: ...
def effective_since(
    watermarks: Mapping[str, datetime | None],
    source: str,
    overlap_seconds: int = 0,
) -> datetime | None: ...

# etl/pipeline.py — C
def run(
    settings: Settings | None = None,
    dry_run: bool = False,
    chaos: str | None = None,
    incremental: bool | None = None,
) -> int: ...
```

**Quy ước transaction:** `load_students` / `load_payments` nhận `connection` tùy chọn. Nếu có, caller sở hữu transaction; hàm **không** commit, rollback hoặc close connection đó.

**Ghi chú `build_dq_report`:** `settings` tùy chọn cung cấp ngưỡng DQ (`dq.warn_below` / `dq.fail_below`) từ đúng `Settings` đang chạy; bỏ qua thì dùng `get_settings()`, nên lời gọi 3 tham số vẫn hợp lệ. `extra_rejects` (keyword-only) là reject sinh trong lúc load (`STALE_RECORD`) được cộng vào `reject_by_code` để artifact khớp `etl_reject`; nó **không** ảnh hưởng scorecard.

**Ghi chú stale reject:** `load_students` / `load_payments` ghi `STALE_RECORD`/`SKIPPED` bằng connection autocommit riêng (cùng cách `load_rejects`), không ghi trên transaction dim/fact, nên reject sống sót rollback. Sau khi transaction commit, pipeline gọi `get_stale_rejects(batch_id, settings)` để đưa các dòng này vào `rejects.csv`, `reject_by_code` và `etl_batch.rejected` (xem §7, §11).

**Quy ước trả về:**

- `extract_*` trả số dòng đã insert vào staging.
- `transform_*` trả `TransformResult` đã `finalize()`.
- `load_rejects` trả số dòng đã ghi.
- `load_*` trả `LoadStats`. Với `dim_sinh_vien` SCD2, số liệu tính theo **phiên bản**: `inserted` = phiên bản 1 của một `ma_sv` mới, `updated` = một phiên bản mới thay phiên bản đang mở, `skipped` = không ghi phiên bản nào (stale/equal, hoặc timestamp mới hơn nhưng thuộc tính không đổi).
- `run` trả `0` thành công, `1` thất bại.
- `since=None` là full snapshot; khi có `since`, extract chỉ lấy dòng có `updated_at > since` (xem §7.1).
- `finish_batch(..., watermarks=...)` chỉ hợp lệ với `status="SUCCESS"`; batch row và watermark commit trong cùng một transaction.

---

## 7. Batch lifecycle

```text
create_batch(RUNNING)  [commit ngay]
        │
        ├── extract
        ├── transform
        ├── load_rejects
        ├── load_students + load_payments  [một transaction]
        ├── build_dq_report + artifacts
        │
        ├── success ──► finish_batch(SUCCESS)
        └── failure ──► rollback load ──► finish_batch(FAILED, error_message)
```

- `batch_id`: UUIDv4, sinh ở `pipeline.run`.
- Batch row phải tồn tại kể cả khi pipeline lỗi.
- Reject được ghi bằng connection riêng/autocommit để không mất khi load rollback.
- `STALE_RECORD`/`SKIPPED` sinh trong load cũng vậy: ghi bằng connection autocommit riêng ngay sau khi upsert, **không** nằm trên transaction dim/fact; chúng sống sót rollback và được đọc lại sau commit.
- `run_mode`: `FULL`, `DRY_RUN` hoặc `INCREMENTAL`.
- Batch `SUCCESS` và watermark (`etl_watermark`) được ghi trong **cùng một transaction**. Batch `FAILED` hoặc transaction bị rollback không bao giờ đổi watermark.
- Dry run không load kho nên **không** advance watermark.

### 7.1. Incremental extraction và watermark

Mỗi nguồn có một dòng trong `etl_watermark`:

| `source_name` | Nguồn | Giá trị |
|---|---|---|
| `students` | `data/raw/sinh_vien.csv` | `MAX(updated_at)` của slice đã extract trong batch `SUCCESS` gần nhất |
| `payments` | `payment_db.thanh_toan` | `MAX(updated_at)` của slice đã extract trong batch `SUCCESS` gần nhất |

> Volume cũ tạo trước tính năng này cần chạy một lần `sql/warehouse/02_incremental.sql` (thêm giá trị `INCREMENTAL` cho `chk_batch_run_mode` và bảng `etl_watermark`). Volume mới đã có sẵn trong `01_schema.sql`.
>
> Volume cũ tạo trước SCD2 cần chạy thêm một lần `sql/warehouse/02_scd2.sql` (thêm `valid_from`/`valid_to`/`is_current`/`version`, backfill các dòng SCD1 thành phiên bản 1 đang mở, thay `UNIQUE(ma_sv)` bằng `UNIQUE(ma_sv, version)`). Script idempotent, không xoá dữ liệu; volume mới đã có sẵn layout SCD2 từ `01_schema.sql`.

Quy tắc:

1. **Mặc định vẫn là full snapshot** (`batch.mode: full`, không truyền `--incremental`). Full đọc toàn bộ nguồn, không bị watermark thu hẹp.
2. `--incremental` (hoặc `batch.mode: incremental`) lấy đúng slice `updated_at > watermark` cho từng nguồn. So sánh là **strict**.
3. Nguồn chưa có watermark (lần chạy đầu, DB mới, hoặc watermark bị xoá) → chạy full cho nguồn đó; sau `SUCCESS` watermark được tạo.
4. Watermark = max `updated_at` **parse được** trong staging của batch hiện tại, không đọc lại nguồn. Vì vậy thay đổi nguồn đồng thời không thể đẩy watermark vượt qua dòng batch chưa thấy.
5. Watermark chỉ tiến (monotonic). Overlap hoặc batch lỗi không làm nó lùi.
6. **Late-arriving row** mang `updated_at` ≤ watermark (ví dụ upstream sửa muộn nhưng giữ timestamp cũ) **không** được incremental lấy. Đây là policy có chủ ý:
   - chạy full snapshot để đối soát (mặc định, không cần flag), hoặc
   - đặt `incremental.overlap_seconds > 0` để mở cửa sổ lấy lại các dòng gần watermark; load vẫn idempotent nên dòng lặp bị `STALE_RECORD`/skip, hoặc
   - xoá dòng watermark tương ứng để nguồn đó chạy full lại.
7. Dòng có `updated_at` **không parse được** luôn được đưa vào slice (không làm mất dữ liệu); transform xử lý/reject như bình thường và dòng đó không tham gia tính watermark.
8. `input_count` của transform = số dòng của **slice** đã extract, nên `input = valid + reject` vẫn đúng theo từng nguồn; audit `etl_batch`, `etl_reject`, `counts.json` giữ nguyên nghĩa.

---

## 8. Phân loại lỗi

| Loại | Ý nghĩa | Hành vi |
|---|---|---|
| **Reject** | Một dòng không hợp lệ | Loại dòng, ghi `etl_reject` với `disposition=REJECTED` |
| **Superseded** | Dòng trùng, bị bản khác thay thế | Không nạp, ghi `etl_reject` với `disposition=SUPERSEDED` |
| **Skipped** | Bản ghi cũ hơn bản đã có | Không ghi đè, ghi `etl_reject` với `disposition=SKIPPED` |
| **Warning** | Trường optional sai nhưng có thể null | Giữ dòng, set null, ghi DQ report |
| **Fatal** | Lỗi không thể tiếp tục | Dừng batch, `status=FAILED`, `error_message` |

---

## 9. Mã reject

| Mã | Mức | Điều kiện | Hành động |
|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | Thiếu trường bắt buộc | Loại dòng |
| `INVALID_STUDENT_ID` | Reject | Sai `^SV\d{3}$` | Loại dòng |
| `INVALID_PAYMENT_ID` | Reject | Sai `^GD\d{6}$` | Loại dòng |
| `INVALID_DATE` | Reject | Không parse được/không tồn tại | Loại dòng |
| `FUTURE_DATE` | Reject | Ngày > hôm nay | Loại dòng |
| `INVALID_AMOUNT` | Reject | Không phải số, ≤ 0, > 1e9 | Loại dòng |
| `INVALID_SEMESTER` | Reject | Sai `YYYY-HK1/HK2` | Loại dòng |
| `INVALID_STATUS` | Reject | Không thuộc 3 giá trị | Loại dòng |
| `INVALID_VALUE` | Reject | Vượt độ dài cột đích: `ho_ten` > 100, `lop` > 20, `khoa` > 100 ký tự | Loại dòng |
| `INVALID_EMAIL` | Warning | Sai regex | Giữ dòng, email NULL |
| `DUPLICATE` | Superseded | Trùng business key | Giữ bản mới, log bản cũ |
| `STALE_RECORD` | Skipped | Bản mới cũ hơn bản đích | Không ghi đè |
| `INVALID_CSV_ROW` | Reject | Số cột CSV vượt số cột header (ô dư sẽ bị `zip` cắt mất) | Loại dòng |
| `ORPHAN_STUDENT` | Reject | Payment không có student | Loại dòng |
| `INVALID_HEADER` | Fatal | Thiếu/sai cột CSV | Dừng batch |
| `INVALID_SCHEMA` | Fatal | Schema bảng nguồn lệch danh sách cột kỳ vọng (`source.expected_columns`) | Dừng batch |
| `INVALID_ENCODING` | Fatal | Không đọc được file | Dừng batch |
| `DQ_THRESHOLD_EXCEEDED` | Fatal | `dq.policy=fail` và một dimension dưới `dq.min_thresholds` | Dừng batch trước khi load dim/fact; reject transform vẫn durable |
| `DB_UNAVAILABLE` | Fatal | Không kết nối DB | Dừng batch |
| `UNKNOWN_ERROR` | Fatal | Lỗi không xác định | Dừng batch, log stacktrace |

---

## 10. Quy tắc nghiệp vụ

### 10.1. Chuẩn hóa

| Trường | Quy tắc | Ví dụ |
|---|---|---|
| `ma_sv` | Trim, upper, bỏ khoảng trắng/`-`/`_`; nếu chỉ có số thì thêm `SV` + pad 3 | `" sv-1 "` → `SV001` |
| `ma_giao_dich` | Trim, upper, bỏ khoảng trắng/`-`/`_`; nếu chỉ có số thì thêm `GD` + pad 6 | `"gd 1"` → `GD000001` |
| `ngay_sinh`, `ngay_thanh_toan` | Thử `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y` | `15/03/2004` → `2004-03-15` |
| `so_tien` | Bỏ `.`, `,`, khoảng trắng; chỉ giữ chữ số; parse int; `0 < x <= 1e9` | `1.500.000` → `1500000` |
| `email` | Trim, lowercase, regex; sai → NULL + warning | ` A@B.COM ` → `a@b.com` |
| `ho_ten` | Trim, gộp khoảng trắng; 1..100 ký tự | `" Nguyễn  Văn  An "` → `Nguyễn Văn An` |
| `hoc_ky` | Nhận `HK1-2025`, `2025-HK1`; chuẩn hóa `2025-HK1` | `HK2-2025` → `2025-HK2` |
| `trang_thai` | Upper; chỉ `SUCCESS`, `PENDING`, `FAILED` | `success` → `SUCCESS` |

### 10.2. Dedup

- Sort theo `source_updated_at DESC, row_no DESC`.
- Giữ bản đầu tiên; các bản còn lại tạo `RejectRecord` với `rule_code=DUPLICATE`, `disposition=SUPERSEDED`.
- Nếu `source_updated_at` null: dùng `row_no` làm tie-breaker; ghi rõ trong lý do.

### 10.3. Stale và SCD2

- Khi load, nếu `source_updated_at` của bản mới **nhỏ hơn hoặc bằng** `source_updated_at` của phiên bản đang mở trong đích:
  - Không ghi đè, không tạo phiên bản mới.
  - `LoadStats.skipped += 1`.
  - Ghi `etl_reject` với `STALE_RECORD` / `SKIPPED` nếu C có ngữ cảnh batch.
- Nếu timestamp mới hơn nhưng `ho_ten`, `ngay_sinh`, `email`, `lop`, `khoa` **không đổi**: bỏ qua, `LoadStats.skipped += 1`, **không** ghi `STALE_RECORD` (dữ liệu không stale, chỉ không có gì để version).
- Nếu timestamp mới hơn và có ít nhất một thuộc tính đổi: đóng phiên bản đang mở và mở phiên bản kế tiếp (xem §10.6).

### 10.4. Orphan

- Payment có `ma_sv` không nằm trong:
  - Tập sinh viên valid của batch hiện tại, hoặc
  - `dim_sinh_vien` hiện có.
- Kết quả: reject `ORPHAN_STUDENT`.

### 10.5. Trường bắt buộc

| Nguồn | Trường bắt buộc |
|---|---|
| CSV | `ma_sv`, `ho_ten`, `ngay_sinh`, `updated_at` |
| MySQL | `ma_giao_dich`, `ma_sv`, `so_tien`, `ngay_thanh_toan`, `hoc_ky`, `trang_thai`, `updated_at` |

### 10.6. SCD Type 2 cho `dim_sinh_vien`

**Cột:** `student_sk` (surrogate, PK, mỗi phiên bản một giá trị), `ma_sv` (business key), các thuộc tính `ho_ten`/`ngay_sinh`/`email`/`lop`/`khoa`, `source_updated_at`, `valid_from`, `valid_to`, `is_current`, `version`, `etl_batch_id`, `updated_at`.

**Quy tắc version (do `load_students`):**

1. `ma_sv` chưa có trong dim → insert `version = 1`, `valid_from = source_updated_at` (nếu NULL thì dùng thời điểm load), `valid_to = NULL`, `is_current = 1`.
2. `source_updated_at` mới **lớn hơn** timestamp của phiên bản mở và thuộc tính đổi → đóng phiên bản cũ: `valid_to = source_updated_at` của bản mới, `is_current = 0`; insert phiên bản mới với `version = max(version) + 1`, `valid_from = valid_to` của bản cũ, `valid_to = NULL`, `is_current = 1`.
3. Khoảng hiệu lực là **half-open**: `valid_from <= t < valid_to`; phiên bản mở (`valid_to IS NULL`) phủ mọi thời điểm sau `valid_from`.
4. Nếu timestamp mới không lớn hơn `valid_from` đang lưu (trường hợp bản đầu có `source_updated_at` NULL), transition được kẹp về `valid_from + 1 microsecond` để không tạo khoảng nghịch.
5. Replay cùng snapshot (timestamp bằng nhau) → 0 phiên bản mới; mọi bản ghi tính `skipped`/`STALE_RECORD` như §10.3.
6. Bất biến: mỗi `ma_sv` có đúng một phiên bản mở; `LoadStats` đếm theo phiên bản (xem §6).

**Resolve `fact_thanh_toan.student_sk` theo ngày thanh toán (do `load_payments`):**

- Chọn phiên bản có `valid_from <= ngay_thanh_toan < valid_to`; `valid_to IS NULL` phủ các ngày sau đó. `ngay_thanh_toan` là DATE nên được so ở `00:00:00`.
- Fallback xác định khi không có phiên bản nào phủ ngày:
  - ngày trước phiên bản sớm nhất → chọn phiên bản sớm nhất;
  - ngày sau phiên bản muộn nhất nhưng không có bản mở (dữ liệu bất thường) → chọn phiên bản muộn nhất.
  - Tie-break: `version`, rồi `student_sk`.
- Payment được insert/update sẽ luôn ghi `student_sk` đã resolve; payment stale/equal bị skip theo §10.3 nên `student_sk` cũ (đúng as-of tại thời điểm load trước) được giữ nguyên.

---

## 11. Artifacts

Mỗi lần chạy tạo:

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

`counts.json` gợi ý:

```json
{
  "students": {"input": 60, "valid": 50, "rejected": 10},
  "payments": {"input": 60, "valid": 50, "rejected": 10},
  "load": {
    "students": {"inserted": 50, "updated": 0, "skipped": 0},
    "payments": {"inserted": 50, "updated": 0, "skipped": 0}
  }
}
```

- `counts.json` giữ nghĩa theo tầng: `students/payments.rejected` chỉ là reject của transform; `load.*` là inserted/updated/skipped.
- `rejects.csv` và `dq_report.reject_by_code` gồm reject transform **và** `STALE_RECORD` sinh trong load.
- `etl_batch.rejected` là tổng audit của batch (transform + stale), khớp số dòng `rejects.csv` (trừ header) và số dòng `etl_reject` của batch. Vì vậy batch replay hiển thị tổng đầy đủ (ví dụ 120) dù `counts.json` vẫn là 22 reject transform.

---

## 12. Config

`config/etl.yaml`:

```yaml
paths:
  student_csv: data/raw/sinh_vien.csv
  artifacts_dir: artifacts

rules:
  student_id_regex: '^SV\d{3}$'
  payment_id_regex: '^GD\d{6}$'
  semester_regex: '^\d{4}-HK[12]$'
  max_amount: 1000000000
  date_formats:
    - '%d/%m/%Y'
    - '%Y-%m-%d'
    - '%d-%m-%Y'
  email_regex: '^[^@\s]+@[^@\s]+\.[^@\s]+$'

batch:
  # full (mặc định) hoặc incremental; CLI --incremental thắng config.
  mode: full

dq:
  warn_below: 0.90
  fail_below: 0.75
  policy: warn            # warn | fail
  min_thresholds:         # per-dimension minimum, 0..1
    completeness: 0.90
    validity: 0.90
    uniqueness: 0.95
    consistency: 0.95
    timeliness: 0.95

incremental:
  # Cửa sổ late-arrival, giây. 0 = biên strict updated_at > watermark.
  overlap_seconds: 0
```

- `dq.policy` mặc định là `warn`; bỏ `policy` và `min_thresholds` giữ nguyên hành vi cũ (chỉ báo cáo, không chặn load).
- `dq.min_thresholds` chỉ chứa các dimension trong `completeness`, `validity`, `uniqueness`, `consistency`, `timeliness`; giá trị ngoài khoảng 0..1 hoặc tên dimension lạ là `ConfigError`.

`.env`:

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=etl
MYSQL_PASSWORD=etl_password
MYSQL_ROOT_PASSWORD=root_password
SOURCE_DB=payment_db
TARGET_DB=edu_dw
```

---

## 13. CLI

```powershell
python -m etl run
python -m etl run --dry-run
python -m etl run --incremental
python -m etl run --config config/etl.yaml
```

- `--incremental`: chỉ extract dòng mới hơn watermark; lần đầu chưa có watermark thì nguồn đó chạy full. Không truyền flag và `batch.mode: full` → full snapshot (mặc định). Xem §7.1.
- `--dry-run` kết hợp `--incremental` vẫn extract slice nhưng không load và **không** advance watermark.

- Exit code `0`: thành công.
- Exit code `1`: lỗi ETL dự kiến.
- Exit code `2`: chưa implement/lỗi CLI.

---

## 14. Definition of Done

Một task chỉ xong khi:

- [ ] Code chạy được.
- [ ] Test pass hoặc có bằng chứng chạy thật.
- [ ] Không hard-code secret.
- [ ] Log có `batch_id`.
- [ ] Tài liệu cập nhật.
- [ ] PR được review.
- [ ] Số liệu khớp báo cáo.

## 15. Change control

Muốn đổi model, cột staging, mã reject, DDL hoặc CLI:

1. Báo nhóm.
2. Ghi vào `docs/decision-log.md`.
3. Cập nhật tài liệu + test trước.
4. Merge contract trước, merge code sau.
5. Không đổi âm thầm trong PR khác.
