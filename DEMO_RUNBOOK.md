# DEMO RUNBOOK — CHỦ ĐỀ 02
## ETL đồng bộ và chuẩn hóa dữ liệu

> **Dùng file này để tập và đứng demo.** Không chạy Docker thay bạn; các lệnh dưới đây bạn tự chạy trên máy mình.
> Repo hiện tại: nhánh `dev`, commit `8ec5870` (sau khi sửa test Windows).
> Báo cáo: `docs/report/bao-cao.pdf` — bằng chứng: `docs/evidence/acceptance-report.md`.

---

## 0. Trạng thái hiện tại

| Hạng mục | Kết quả |
|---|---|
| Pipeline | Extract CSV + MySQL → transform/DQ → load SCD2 + fact → audit/artifact |
| Chạy sạch lần 1 | 60 + 60 dòng; 51 SV + 47 GD hợp lệ; 22 reject; **inserted = 98** |
| Chạy lần 2 | **inserted = 0, updated = 0, skipped = 98**; dim 51, fact 47 |
| Test thuần (Windows) | **319 passed, 1 skipped, 163 deselected** |
| Nghiệm thu | **16/16 PASS** trong `docs/evidence/acceptance-report.md` |
| Toàn bộ test (theo báo cáo) | 482 passed, 1 skipped trên lược đồ QA riêng |
| Benchmark | 10.000 giao dịch: 3,102 giây; 3.553 dòng/giây; nạp 8.967 dòng/giây; 67,2 MiB |
| Chế độ lỗi | `target_down`, `source_down`, `bad_header`, `mid_load` |

---

## 1. Trước demo 1 ngày

### 1.1. Cập nhật code

```powershell
git checkout dev
git pull --ff-only
```

### 1.2. Môi trường Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Nếu PowerShell chặn script:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 1.3. Bật MySQL và kiểm tra môi trường

```powershell
docker compose up -d --wait
python -m etl doctor
```

`doctor` phải trả exit code 0 và báo đủ 7 mục: config, MySQL, schema, bảng/cột, quyền, đĩa, artifact.

### 1.4. Reset dữ liệu demo (chỉ trước demo)

```powershell
.\scripts\reset_demo.ps1 -Force
```

> Lệnh này xóa volume MySQL. **Không chạy giữa hai lần chạy chứng minh idempotency.**

### 1.5. Tập chạy lần 1 và lần 2

```powershell
python -m etl run
python -m etl run
```

Sau đó kiểm tra:

```powershell
docker compose exec mysql mysql -uetl -petl_password -e "SELECT COUNT(*) AS dim FROM edu_dw.dim_sinh_vien; SELECT COUNT(*) AS fact FROM edu_dw.fact_thanh_toan;"
docker compose exec mysql mysql -uetl -petl_password -e "SELECT batch_id, status, extracted, valid, rejected, inserted, updated, skipped FROM edu_dw.etl_batch ORDER BY started_at DESC LIMIT 5;"
```

### 1.6. Tập các lệnh phụ

```powershell
python -m etl trace --ma-sv SV005
python -m etl trace --ma-giao-dich GD000005
python -m etl dq-trend --last 5
python -m etl verify
python -m etl run --chaos target_down
python -m etl run --chaos bad_header
python -m etl run --chaos mid_load
```

`verify` nên chạy **trước** các lệnh chaos để trỏ vào batch thành công gần nhất.

### 1.7. Chạy test thuần

```powershell
python -m pytest -q -m "not integration"
```

Kỳ vọng trên máy Windows hiện tại:

```text
319 passed, 1 skipped, 163 deselected
```

Không chạy `-m integration` trên database demo. Test tích hợp cần một MySQL QA riêng và biến `ETL_TEST_ISOLATED=1`; dùng bằng chứng đã commit nếu thầy hỏi.

### 1.8. Chuẩn bị bằng chứng dự phòng

- `docs/report/bao-cao.pdf`
- `docs/evidence/acceptance-report.md` — 16/16 PASS
- `docs/test-evidence.md`
- `docs/evidence/runs/`
- `docs/report/figures/`
- Video demo 5–7 phút (tự quay)

---

## 2. Trước demo 15 phút

```powershell
docker compose up -d --wait
python -m etl doctor
.\scripts\reset_demo.ps1 -Force
```

Sau đó **không chạy ETL** cho đến khi bắt đầu demo, để lần chạy đầu tiên thật sự là lần nạp sạch.

Mở sẵn:

1. Terminal PowerShell tại thư mục repo.
2. DBeaver/MySQL Workbench kết nối `127.0.0.1:3306`, user `etl`, database `edu_dw`.
3. `docs/report/bao-cao.pdf` hoặc `docs/architecture.md`.
4. File bằng chứng `docs/evidence/acceptance-report.md`.

---

## 3. Kịch bản demo 10 phút

| Phút | Nội dung | Lệnh / thao tác | Kết quả cần nói |
|---|---|---|---|
| 0:00–1:00 | Đặt vấn đề | Mở sơ đồ kiến trúc | Hai nguồn CSV + MySQL; dữ liệu bẩn; cần ETL có kiểm soát |
| 1:00–2:00 | Preflight | `python -m etl doctor` | 7 mục OK; môi trường sẵn sàng |
| 2:00–4:00 | Chạy sạch lần 1 | `python -m etl run` | 60+60 đọc; 51+47 hợp lệ; 22 reject; inserted 98 |
| 4:00–5:00 | Kiểm tra đích | Query `dim`, `fact` | dim = 51; fact = 47; reject = 22 |
| 5:00–6:30 | Chạy lần 2 | `python -m etl run` | inserted = 0; updated = 0; skipped = 98; dim/fact không đổi |
| 6:30–7:30 | Truy vết + DQ | `trace --ma-sv SV005`; `dq-trend --last 5` | 11 dòng trace; 5 chiều DQ: 0,9150 / 0,8167 / 0,9667 / 0,9833 / 0,9833 |
| 7:30–8:30 | Lỗi target | `python -m etl run --chaos target_down` | Exit 1; batch FAILED; dim/fact không đổi |
| 8:30–9:15 | Lỗi header | `python -m etl run --chaos bad_header` | Exit 1; `INVALID_HEADER`; staging không đổi |
| 9:15–10:00 | Chốt | `verify`; mở acceptance report | 5 phép kiểm chứng; 16/16 PASS; nêu hạn chế |

### Câu nói mẫu

- “Đây không phải copy CSV sang MySQL. Bọn em giữ landing/staging, chuẩn hóa, loại trùng, ghi reject và có batch audit.”
- “Lần 2 `inserted=0` vì unique key + `source_updated_at` + upsert; bọn em không truncate.”
- “22 reject là lỗi dữ liệu; 98 dòng stale ở lần 2 là bản ghi đã có, bị bỏ qua và ghi log, không phải lỗi mới.”
- “Target down được mô phỏng ở ranh giới load; batch FAILED, dim/fact không đổi.”
- “SCD2 giữ lịch sử: khi email/họ tên đổi, bản cũ được đóng bằng `valid_to`, bản mới có `version+1`.”

---

## 4. Bộ số liệu phải nhớ

| Chỉ số | Giá trị |
|---|---|
| Nguồn | 60 sinh viên + 60 giao dịch = 120 |
| Hợp lệ | 51 sinh viên + 47 giao dịch = 98 |
| Reject transform | 9 sinh viên + 13 giao dịch = 22 |
| Lần chạy sạch | inserted 98, updated 0, skipped 0 |
| Lần chạy lại | inserted 0, updated 0, skipped 98 |
| dim / fact sau 2 lần | 51 / 47 |
| Reject batch lần 2 | 120 = 22 transform + 98 stale |
| `counts.json` lần 2 | 22 (chỉ reject transform) |
| DQ | completeness 0,9150; validity 0,8167; uniqueness 0,9667; consistency 0,9833; timeliness 0,9833 |
| Trace SV005 | 11 dòng |
| Trace GD000005 | 6 dòng |
| Benchmark | 10.000 GD; 3,102 giây; 3.553 dòng/giây; nạp 8.967 dòng/giây; 67,2 MiB |
| Test thuần | 319 passed, 1 skipped, 163 deselected |
| Nghiệm thu | 16/16 PASS |

---

## 5. Câu hỏi bảo vệ — trả lời ngắn

| Câu hỏi | Trả lời |
|---|---|
| Vì sao 120 reject ở lần 2? | 22 reject transform + 98 `STALE_RECORD` do bản ghi đã có, bị bỏ qua và ghi log |
| Vì sao `counts.json` ghi 22 mà batch ghi 120? | `counts.json` đếm reject của bước transform; batch/reject đếm cả stale ở bước load |
| Idempotency chứng minh bằng gì? | Unique key + `source_updated_at` + upsert; lần 2 inserted=0; không truncate |
| Transaction nằm ở đâu? | dim + fact trong một transaction; reject và batch dùng autocommit để còn dấu vết khi rollback |
| Vì sao chọn SCD2? | Cần biết hồ sơ sinh viên tại ngày giao dịch; SCD1 sẽ làm mất lịch sử |
| SCD2 hoạt động thế nào? | Đóng bản cũ (`valid_to`, `is_current=0`), chèn bản mới (`version+1`); fact trỏ đúng `student_sk` theo ngày |
| Vì sao không dùng CDC? | Giới hạn: watermark theo `updated_at`; CDC/binlog là hướng phát triển |
| Vì sao không dùng Talend/Glue? | Quy mô nhỏ, cần kiểm soát logic; tool phù hợp nhiều nguồn/monitoring; xem chương 6 báo cáo |
| `doctor` để làm gì? | 7 kiểm tra trước chạy: config, MySQL, schema, bảng/cột, quyền, đĩa, artifact |
| `verify` kiểm gì? | Mồ côi, số dòng fact vs valid, nhiều bản SCD đang mở, checksum, fact có dim |
| `trace` có ghi dữ liệu không? | Không; chỉ đọc và truy vết qua batch/staging/reject/fact |
| Lock/retry xử lý gì? | `GET_LOCK` chống chạy chồng; retry chỉ lỗi tạm thời 1205/1213/2006/2013 |
| Vì sao 1 test bị skip? | Windows không áp dụng quyền ghi thư mục như test giả định; không tính là pass |
| Hạn chế lớn nhất? | Chưa CDC, chưa xử lý xóa nguồn, chưa đo coverage dòng, chưa có UI/phân quyền |
| Dữ liệu thật hay giả? | Giả lập, không dùng thông tin cá nhân thật |

---

## 6. Phân công thuyết trình

| Người | Nội dung | Câu chốt |
|---|---|---|
| A | Nguồn, extract, landing/staging, schema drift | “Bọn em giữ dữ liệu thô để điều tra, không sửa nguồn” |
| B | Rules, dedup, reject, 5 chiều DQ | “22 reject có raw record + rule + lý do, tra được từng dòng” |
| C | Load SCD2, transaction, idempotency, chaos | “Lần 2 inserted=0; lỗi load rollback, dim/fact không đổi” |
| Cả nhóm | Kiến trúc, trace/verify, hạn chế, so sánh tool | Mỗi người trả lời được một câu hỏi chéo |

---

## 7. Nếu sự cố

| Sự cố | Xử lý |
|---|---|
| Docker/MySQL không lên | `docker compose logs mysql`; kiểm tra Docker Desktop; đổi `MYSQL_PORT` nếu 3306 bận |
| `doctor` fail | Đọc mục fail; thường do schema/thiếu quyền/đĩa; không cố chạy tiếp |
| Lần 1 đã có dữ liệu | Bạn quên reset; chạy `reset_demo.ps1 -Force` rồi làm lại |
| Lần 2 không inserted=0 | Kiểm tra bạn có reset giữa 2 lần hoặc sửa nguồn không; xem batch counts |
| Test fail | Chạy `pytest -q -m "not integration"`; không chạy integration trên DB demo |
| Live demo lỗi | Bình tĩnh show log; chuyển sang `docs/evidence/acceptance-report.md` + video dự phòng |
| Hết thời gian | Bỏ `mid_load`; giữ run 1, run 2, `target_down`, trace, verify |

---

## 8. Không được làm

- [ ] Không `docker compose down -v` giữa hai lần chạy chứng minh idempotency.
- [ ] Không truncate bảng để “cho sạch”.
- [ ] Không chạy `pytest -m integration` trên database demo.
- [ ] Không chạy `retention --apply` trong demo.
- [ ] Không sửa code/config/.env sát giờ demo.
- [ ] Không đọc slide từng chữ; mỗi người nói phần mình.
- [ ] Không nói “exactly-once”; nói **idempotent load**.
- [ ] Không dùng dữ liệu cá nhân thật.
