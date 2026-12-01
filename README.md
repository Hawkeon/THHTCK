# ETL Demo — Chủ đề 02: Đồng bộ và chuẩn hóa dữ liệu

Dự án nhỏ minh họa quy trình **ETL** từ hai nguồn độc lập:

- **Academic:** file CSV `data/raw/sinh_vien.csv`.
- **Finance:** MySQL `payment_db.thanh_toan`.
- **Đích:** MySQL `edu_dw` với `dim_sinh_vien`, `fact_thanh_toan` và các bảng audit.

> **Trạng thái hiện tại (nhánh `feat/C-load`):** tầng load, batch audit, pipeline và CLI đã triển khai (C02–C05) cùng test tầng load (C06). `extract` (A) và `transform`/`dq` (B) vẫn là stub trên nhánh này, nên `python -m etl run` chỉ chạy end-to-end sau khi merge A + B vào `dev`. Xem bảng trạng thái module bên dưới.

### Trạng thái module

| Module | Chủ sở hữu | Trạng thái trên `feat/C-load` |
|---|---|---|
| `etl/extract.py` | A | Stub — chờ merge `feat/A-extract` |
| `etl/rules.py`, `etl/transform.py`, `etl/dq.py` | B | Stub — chờ merge `feat/B-transform` |
| `etl/load.py` | C | Xong (C02) — insert/skip/update SCD1, reject, orphan |
| `etl/batch.py` | C | Xong (C03) — vòng đời `RUNNING → SUCCESS/FAILED` |
| `etl/pipeline.py` | C | Xong (C04) — 10 bước, transaction/rollback, artifacts |
| `etl/__main__.py` | C | Xong (C05) — `run`, `--dry-run`, `--config`, exit 0/1 |
| `tests/test_load.py`, `tests/test_batch.py` | C | Xong (C06) — chạy được ngay, cần MySQL |
| `tests/test_idempotency.py`, `tests/test_failure.py` | C | Đã viết, đánh dấu `-m integration`; **đỏ** cho tới khi A + B merge |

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

Trên nhánh `feat/C-load` (chưa merge A/B), `run` và `run --dry-run` dừng ở
`extract_students` với `NotImplementedError: A05: implement CSV extractor`:

- pipeline vẫn tạo batch `DRY_RUN`/`FULL`, ghi `artifacts/run_<batch_id>/etl.log`,
- đánh dấu batch `FAILED` kèm `error_message`,
- CLI trả exit code `1` (không dump traceback ra ngoài).

Sau khi merge `feat/A-extract` + `feat/B-transform`, chạy lại hai lệnh trên để
kiểm tra end-to-end.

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
| `pytest -q -m "not integration"` | Test không cần A/B (foundation + load + batch) |
| `pytest -q -m integration` | Test end-to-end, chỉ xanh sau khi merge A + B |
| `pytest -q` | Toàn bộ test (integration sẽ đỏ khi A/B còn stub) |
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

`tests/test_idempotency.py` và `tests/test_failure.py` cần A + B. Trên nhánh
`feat/C-load` chúng đỏ vì `etl/extract.py` còn `NotImplementedError`. Chạy
`pytest -q -m "not integration"` để kiểm tra phần đã xong; chạy
`pytest -q -m integration` sau khi merge.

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
