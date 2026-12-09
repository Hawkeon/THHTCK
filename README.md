# ETL Demo — Chủ đề 02: Đồng bộ và chuẩn hóa dữ liệu

Dự án nhỏ minh họa quy trình **ETL** từ hai nguồn độc lập:

- **Academic:** file CSV `data/raw/sinh_vien.csv`.
- **Finance:** MySQL `payment_db.thanh_toan`.
- **Đích:** MySQL `edu_dw` với `dim_sinh_vien`, `fact_thanh_toan` và các bảng audit.

> **Trạng thái hiện tại (nhánh `dev`):** pipeline chạy end-to-end thật trên MySQL — extract, transform/DQ, load SCD2, batch/pipeline/CLI, verify/trace/doctor/retention. Bằng chứng: [`docs/evidence/acceptance-report.md`](docs/evidence/acceptance-report.md) (16/16 PASS).
>
> **Bản đồ tương tác:** mở [`docs/etl-explorer/index.html`](docs/etl-explorer/index.html) để bấm theo luồng, xem từng bước → hàm → biến và các lab Watermark/SCD2/DQ/Idempotency/Chaos.

### Trạng thái module

| Module | Chủ sở hữu | Trạng thái |
|---|---|---|
| `etl/extract.py` | A | Xong — CSV + MySQL → landing + staging |
| `etl/rules.py`, `etl/transform.py`, `etl/dq.py` | B | Xong — normalize, validate, dedup, DQ report |
| `etl/load.py` | C | Xong — SCD2 dim, fact theo ngày giao dịch, reject/stale, orphan |
| `etl/batch.py` | C | Xong (C03) — vòng đời `RUNNING → SUCCESS/FAILED` |
| `etl/pipeline.py` | C | Xong (C04) — 10 bước, transaction/rollback, artifacts |
| `etl/__main__.py` | C | Xong (C05) — `run`, `--dry-run`, `--config`, exit 0/1 |
| `tests/test_load.py`, `tests/test_batch.py` | C | Xong (C06) — cần MySQL |
| `tests/test_idempotency.py`, `tests/test_failure.py` | C | Xong (C07/C08) — chạy thật, đánh dấu `-m integration` |

---

## 1. Kiến trúc

```text
CSV sinh viên ──┐
                ├──► Extract ──► Landing ──► Staging
MySQL thanh toán┘                              │
                                               ▼
                         Transform: normalize → validate → dedup
                                               │
                              ┌────────────────┴────────────────┐
                              ▼                                 ▼
                        etl_reject                    canonical records
                                                              │
                                                              ▼
                                      Load: dim_sinh_vien + fact_thanh_toan
                                                              │
                                                              ▼
                                      etl_batch + DQ report + artifacts
```

---

## 2. Yêu cầu môi trường

| Thành phần | Phiên bản / ghi chú |
|---|---|
| Python | 3.11+ (đã test với 3.12) |
| Docker Desktop | Có `docker compose` |
| MySQL | 8.0, chạy trong Docker |
| PowerShell / Bash | Dùng để chạy lệnh |
| Git | Quản lý mã nguồn |

---

## 3. Chạy lần đầu

### 3.1. Tạo môi trường Python

**PowerShell (Windows):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Nếu PowerShell chặn script:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

**Bash (macOS/Linux/WSL):**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3.2. Tạo file môi trường

```powershell
Copy-Item .env.example .env
```

```bash
cp .env.example .env
```

Sửa `.env` nếu máy bạn dùng cổng MySQL khác 3306.

### 3.3. Khởi động MySQL

```powershell
docker compose up -d
docker compose ps
```

Lần đầu, MySQL sẽ tự chạy:

1. `docker/mysql/init/00-create-databases.sql` — tạo `payment_db`, `edu_dw`.
2. `sql/warehouse/01_schema.sql` — tạo 6 bảng đích.
3. `docker/mysql/init/20-source.sh` — tự áp dụng `sql/source/01_schema.sql` và `02_seed.sql` nếu A đã tạo.

Kiểm tra:

```powershell
docker compose exec mysql mysql -uetl -petl_password -e "SHOW DATABASES;"
docker compose exec mysql mysql -uetl -petl_password -e "SHOW TABLES FROM edu_dw;"
```

### 3.4. Kiểm tra CLI

```powershell
python -m etl --help
python -m etl run --dry-run
```

`run --dry-run` extract + transform + ghi reject nhưng không load dim/fact;
`run` chạy đầy đủ và trả exit code `0`. Với bộ seed hiện tại (60 SV + 60 GD,
trong đó có dòng bẩn cố ý), kết quả thật là 51 SV + 47 GD hợp lệ, 22 reject;
lần chạy đầu nạp 98 dòng, lần 2 `inserted=0`. Số liệu chi tiết:
[`docs/test-evidence.md`](docs/test-evidence.md).

---

## 4. Lệnh thường dùng

| Lệnh | Ý nghĩa |
|---|---|
| `docker compose up -d` | Bật MySQL |
| `docker compose down` | Tắt MySQL, giữ dữ liệu |
| `docker compose down -v` | Xóa volume, reset sạch dữ liệu |
| `docker compose logs -f mysql` | Xem log MySQL |
| `python -m etl run` | Chạy ETL đầy đủ (sau khi merge A + B) |
| `python -m etl run --dry-run` | Extract + transform + ghi reject, không load dim/fact |
| `python -m etl run --config config/etl.yaml` | Chỉ định file cấu hình |
| `pytest -q -m "not integration"` | Test thuần logic, có tripwire cấm kết nối MySQL |
| `pytest -q -m integration` | Mọi test cần MySQL, bao gồm load/batch và fixture truy cập DB |
| `pytest -q` | Toàn bộ test |
| `pytest tests/test_rules.py -q` | Chạy test của B |

> **Không dùng `down -v` giữa hai lần chạy chứng minh idempotency.** Chỉ dùng khi cần reset demo từ đầu.

---

## 5. Cấu trúc repo

```text
baicuoiky/
├── README.md
├── docker-compose.yml
├── .env.example
├── requirements.txt
├── config/
│   └── etl.yaml
├── data/
│   └── raw/                  # A đặt sinh_vien.csv ở đây
├── docker/mysql/init/
│   ├── 00-create-databases.sql
│   └── 20-source.sh
├── sql/
│   ├── source/               # A: 01_schema.sql, 02_seed.sql
│   └── warehouse/
│       └── 01_schema.sql     # Nền chung: 6 bảng đích
├── etl/
│   ├── __main__.py           # CLI
│   ├── config.py             # Nền chung
│   ├── db.py                 # Nền chung
│   ├── logging.py            # Nền chung
│   ├── models.py             # Nền chung (contract)
│   ├── errors.py             # Nền chung
│   ├── extract.py            # A
│   ├── rules.py              # B
│   ├── transform.py          # B
│   ├── dq.py                 # B
│   ├── load.py               # C
│   ├── batch.py              # C
│   └── pipeline.py           # C
├── tests/
├── scripts/
├── artifacts/
└── docs/
    ├── contracts.md
    ├── decision-log.md
    └── evidence/
```

---

## 6. Phiếu giao việc

| Thành viên | File |
|---|---|
| A — Source & Extract | `GIAO_VIEC_A.md` |
| B — Transform & Data Quality | `GIAO_VIEC_B.md` |
| C — Load & Pipeline | `GIAO_VIEC_C.md` |
| Nền chung | `NEN_CHUNG.md` |

**Đọc trước khi code:**

1. `docs/contracts.md` — hợp đồng dữ liệu và interface.
2. `etl/models.py` — model canonical.
3. `sql/warehouse/01_schema.sql` — schema đích.
4. Phiếu giao việc của mình.

---

## 7. Reset và troubleshooting

### 7.1. Reset sạch

```powershell
docker compose down -v
docker compose up -d
```

Lệnh này xóa toàn bộ dữ liệu MySQL, phù hợp khi:

- Đổi schema.
- Muốn chạy demo từ đầu.
- Volume cũ bị lỗi.

### 7.2. Cổng 3306 bị chiếm

Sửa `.env`:

```env
MYSQL_PORT=3307
```

Sau đó:

```powershell
docker compose down
docker compose up -d
```

### 7.3. MySQL không khởi động

```powershell
docker compose logs mysql
```

Các nguyên nhân thường gặp:

- Volume cũ có mật khẩu khác `.env` → `down -v`.
- File SQL init sai cú pháp → xem log, sửa file, `down -v` rồi `up -d`.
- Docker Desktop chưa chạy.

### 7.4. Lỗi xác thực MySQL 8

`cryptography` đã có trong `requirements.txt`. Nếu vẫn lỗi:

```powershell
python -m pip install --upgrade cryptography
```

### 7.5. Kiểm tra bảng đã tạo chưa

```powershell
docker compose exec mysql mysql -uetl -petl_password -e "USE edu_dw; SHOW TABLES;"
docker compose exec mysql mysql -uetl -petl_password -e "USE edu_dw; DESCRIBE etl_reject;"
```

### 7.6. Pipeline trả exit code 1

Kiểm tra batch gần nhất và artifact của lần chạy:

```powershell
docker compose exec mysql mysql -uetl -petl_password -e "SELECT batch_id, run_mode, status, error_message FROM edu_dw.etl_batch ORDER BY started_at DESC LIMIT 5;"
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) FROM edu_dw.etl_reject WHERE batch_id = '<batch_id>';"
```

Mỗi lần chạy để lại `artifacts/run_<batch_id>/etl.log` (kể cả khi FAILED). Lỗi
thường gặp: MySQL chưa lên (`DB_UNAVAILABLE`), CSV sai header/encoding
(`INVALID_HEADER`/`INVALID_ENCODING`), hoặc A/B còn stub trên nhánh chưa merge.

### 7.7. Test integration đỏ

Chạy `pytest -q -m "not integration"` để kiểm tra phần không cần DB. Tripwire
chặn cả kết nối MySQL qua fixture hoặc alias đã import mà test chưa đánh dấu.

Marker `db` ở function, class hoặc module được chuẩn hóa thành `integration`
trước bước chọn `-m`; cả hai cách đánh dấu đều thuộc integration suite.
Integration/full suite cần **instance test riêng có cả hai schema**, được
bootstrap bằng SQL và init script của repository. Không dùng database demo.
Ví dụ sau khi đã tạo instance test riêng ở cổng 13309 và cấu hình credentials
qua biến môi trường:

```powershell
$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "13309"
$env:ETL_TEST_ISOLATED = "1"
python -m pytest tests -q -m integration
python -m pytest tests -q
```

`ETL_TEST_ISOLATED=1` xác nhận pytest được sử dụng độc quyền cả source và target
đã cấu hình. Fixture lấy advisory lock để ngăn hai tiến trình pytest cùng phục
hồi dữ liệu. Trước mỗi DB test, fixture chụp nội dung; sau teardown nó phục hồi
đầy đủ các row, surrogate key, timestamp và batch audit theo thứ tự FK, kể cả
khi test lỗi. Không dùng TRUNCATE, đổi schema hoặc tắt FK. Auto-increment counter
có thể tăng, nhưng nội dung có trước được giữ nguyên. Thiếu opt-in hoặc MySQL
test không truy cập được là lỗi; không dùng SKIP để báo suite xanh.

Trace tests tự tạo batch SUCCESS và dữ liệu của mình. Shell scripts được
`.gitattributes` ép LF ngay khi checkout trên Windows, kể cả với
`core.autocrlf=true`; không cần chỉnh script thủ công trước Docker bootstrap.

---

## 8. Quy ước dữ liệu

- Dữ liệu là **giả lập**, không dùng thông tin cá nhân thật.
- Mã sinh viên chuẩn: `SV001` … `SV999`.
- Mã giao dịch chuẩn: `GD000001` …
- Học kỳ chuẩn: `2025-HK1`, `2025-HK2`.
- Tiền: số nguyên VND, `0 < so_tien <= 1_000_000_000`.
- Ngày trong kho đích: `DATE` kiểu ISO.
- Không xóa cứng dữ liệu trong demo.

---

## 9. Demo nhanh và artifacts

### 9.1. Script demo

```powershell
# Chạy demo: bật MySQL (nếu cần) rồi chạy pipeline
.\scripts\run_demo.ps1

# Chạy 2 lần liên tiếp để chứng minh idempotency (lần 2 inserted = 0)
.\scripts\run_demo.ps1 -RunTwice

# Reset sạch dữ liệu demo (xóa volume MySQL) rồi bật lại
.\scripts\reset_demo.ps1            # hỏi xác nhận
.\scripts\reset_demo.ps1 -Force     # không hỏi, dùng cho CI/demo tự động
```

`reset_demo.ps1` xóa toàn bộ dữ liệu trong volume MySQL. Không dùng giữa hai
lần chạy dùng để chứng minh idempotency.

### 9.2. Artifacts mỗi lần chạy

```text
artifacts/run_<batch_id>/
├── etl.log          # log của pipeline, có batch_id trên mọi dòng
├── landing/         # A ghi: students.csv, payments.jsonl
├── dq_report.json   # B trả dict, C ghi
├── rejects.csv      # B trả rows, C ghi
└── counts.json      # input/valid/rejected + inserted/updated/skipped
```

Kiểm tra nhanh sau khi chạy:

```powershell
Get-ChildItem artifacts | Sort-Object LastWriteTime -Descending | Select-Object -First 3
Get-Content artifacts\run_<batch_id>\counts.json
```

---

## 10. Ghi chú cho nhóm

- Không sửa `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py` mà không báo nhóm.
- Không truncate bảng để chứng minh idempotency.
- Không commit `.env`.
- Mọi bản ghi bị loại phải vào `etl_reject`.
- Mỗi PR phải có test hoặc bằng chứng chạy thật.
- Review DDL kho đích: `docs/ddl-review.md`.
- Bằng chứng kiểm thử end-to-end T01–T12: `docs/test-evidence.md`.

---

## 11. Auditable ETL (phase 2)

Lớp audit bổ sung trên pipeline hiện có: trace nguồn gốc bản ghi, chaos flags để
chứng minh rollback, và harness sinh bằng chứng nghiệm thu. Tất cả đều thuần
thêm vào — chạy `python -m etl run` không kèm flag vẫn hành xử như trước.
Quyết định kiến trúc: `docs/decision-log.md` D17–D20; sơ đồ: `docs/architecture.md`.

### 11.1. `python -m etl trace` — truy vết một bản ghi (chỉ đọc)

```bash
python -m etl trace --ma-sv SV005
python -m etl trace --ma-sv SV005 --last 10
python -m etl trace --ma-giao-dich GD000005 --json
```

In timeline của một khóa qua staging, `etl_reject` và bảng đích, kèm batch
(`status`, `run_mode`, thời điểm). Key được chuẩn hóa bằng `etl/rules.py`, nên
`sv-5` cũng tìm ra `SV005`. Trace chỉ chạy SELECT trên `edu_dw` — test
`tests/test_trace.py` so `COUNT(*)` của 5 bảng trước/sau để chứng minh.

`--last N` giới hạn lịch sử staging/reject ở **N batch khớp gần nhất** (mặc
định `3`), xếp theo `etl_batch.started_at` với `batch_id` làm tie-breaker; dòng
đích luôn được kiểm tra. `--last 0` trả lại toàn bộ lịch sử khớp. Đây chỉ là
giới hạn hiển thị/đọc của trace: **không có pruning** — staging và `etl_reject`
vẫn được giữ nguyên trong kho để audit; xóa dữ liệu là việc của chính sách lưu
trữ, không phải của trace.

Exit code: `0` tìm thấy, `1` không tìm thấy hoặc key sai định dạng. Stdout của
`trace` luôn được đặt UTF-8 tại runtime, nên console Windows cp1252 vẫn in
đúng tiếng Việt và JSON mà không cần `PYTHONUTF8` hay `chcp`.

### 11.2. `python -m etl run --chaos` — kịch bản lỗi tất định

```bash
python -m etl run --chaos target_down
python -m etl run --chaos bad_header
```

Bốn mode: `target_down`, `source_down`, `bad_header`, `mid_load`. Mỗi mode chèn
đúng một lỗi trong nhánh `if chaos`, ghi scenario vào `etl.log` và
`artifacts/run_<batch>/counts.json`, batch kết thúc `FAILED`, và (với
`target_down`/`mid_load`) `dim_sinh_vien`/`fact_thanh_toan` không đổi.
Exit code: `1` (batch FAILED) — đây là hành vi mong đợi, không phải sự cố.
Chi tiết giả định (dùng chung host/port): `docs/decision-log.md` D19.

### 11.3. `python scripts/acceptance.py` — sinh bằng chứng nghiệm thu

```bash
python scripts/acceptance.py --dry-run   # in kế hoạch, không chạm DB/file
python scripts/acceptance.py             # chạy thật, ghi docs/evidence/*.md
python scripts/acceptance.py --reset --reset-manifest /path/to/owned-qa.json
```

Chạy pytest, run 1, run 2, ba kịch bản chaos, trace T08/T09, DQ T10/T11 và
drift T12; mọi kết quả đọc từ exit code / DB / artifact JSON, không đoán log.
Ghi `docs/evidence/acceptance-report.md` và `docs/evidence/report-tables.md`.
Artifact của T03–T07 (và T11 dùng chung) nằm bền vững dưới
`docs/evidence/runs/run_<batch_id>/` trên máy đã chạy; trạng thái commit không
được suy ra từ việc sinh artifact. Mỗi batch id được báo
cáo trích dẫn đều có file thật phía sau; T11 kiểm tra bảng trend có đúng batch
id của run 1 và run 2 vừa chạy.
Exit code: `0` chỉ khi mọi dòng bắt buộc PASS; dòng SKIP (stream chưa merge)
được liệt kê riêng và không tính PASS. Acceptance yêu cầu `batch.mode: full`;
incremental slices có contract riêng. Config DQ gate được giữ nguyên.

`--reset` chỉ hỗ trợ Compose QA dùng một lần, do operator cấp manifest và
xác nhận sở hữu độc quyền. Xem [reset ownership contract](docs/qa-reset.md).
Lệnh cũ chỉ có `--reset` bị từ chối trước thao tác phá hủy. Không dùng manifest
để nhận quyền trên database demo hoặc dự án khác.

Acceptance giữ nguyên T01–T12 và bổ sung ba tiêu chí bắt buộc cho **cả hai FULL
runs**: T13 đối soát counters và nội dung reject; T14 đối soát stale audit với
DQ; T15 kiểm tra bộ artifact đầy đủ, định dạng và liên kết đúng batch trong DB.
Thiếu/sai JSON, CSV, landing hoặc log định danh batch làm FAIL; một gate FAIL
đủ khiến exit code khác 0. Stale skip là chính sách replay, không phải dữ liệu
sai nghiệp vụ. Các chaos runs chỉ phải đạt kiểm tra lỗi tương ứng T05–T07,
không phải bộ artifact của một FULL run thành công.

T16 kiểm kết nối thực tế tới cả source và target: socket port, schema và MySQL
server UUID. Tổng cộng có 16 tiêu chí. Preflight sai dừng trước pytest/ETL,
ghi T16 FAIL và exit 1; không tự fallback sang cổng 3306.

Acceptance và pytest cần `ETL_TEST_ISOLATED=1` chỉ sau khi đã xác minh instance
test thuộc quyền sử dụng độc quyền. Harness không tự bật biến này. Cấu hình YAML
ưu tiên `--config`, rồi `ETL_CONFIG`, rồi `config/etl.yaml`. Kết nối DB theo
contract hiện tại: biến môi trường `MYSQL_*`/`SOURCE_DB`/`TARGET_DB` ưu tiên hơn
`.env`, sau đó mới tới defaults. Khai báo DB trong YAML bị từ chối rõ ràng.
Harness đóng băng giá trị đã resolve và truyền `ETL_CONFIG` cùng DB environment
cho mọi subprocess; trace/run/trend cũng nhận đường dẫn config rõ ràng. Fixtures
pytest dùng cùng loader, không ép lại YAML mặc định. Report in endpoint đã kiểm
chứng; artifacts được ghi là lưu cục bộ, không khẳng định đã commit lên Git.

Regression acceptance ở `tests/test_acceptance_evidence.py`,
`tests/test_acceptance_runtime.py` và `tests/test_acceptance_process.py`.
Process tests dùng dịch vụ tổng hợp trong thư mục tạm, nhưng chạy nguyên đường
`main` → orchestration → validators → report → exit code. Control phải đạt đủ
16 PASS; cases sửa counts/CSV/stale, thiếu/sai JSON, batch mismatch và endpoint
sai phải làm đúng gate FAIL. Với lỗi evidence, T01–T12 vẫn phải PASS để tránh
test xanh chỉ nhờ một lỗi không liên quan. E2E trên MySQL thật vẫn cần kiểm
riêng trên instance QA độc quyền, không chỉnh evidence lịch sử.
