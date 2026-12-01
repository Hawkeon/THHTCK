# BẰNG CHỨNG KIỂM THỬ END-TO-END (C11)

> Nhánh: `feat/C-e2e` (tách từ `origin/dev` tại `daa47c6`, đã merge A + B + C).
> Thời điểm chạy: 2026-12-01, khoảng 12:20–12:30 (giờ máy).
> Môi trường: MySQL dùng chung `etl_mysql` tại `127.0.0.1:3306`
> (`payment_db` + `edu_dw`), Python 3.12.7, pytest 8.4.2.
>
> **Mọi con số dưới đây lấy từ lần chạy thật** (log, `etl_batch`, `etl_reject`,
> `counts.json`). Không có số ước lượng. `artifacts/` bị git-ignore nên chỉ
> đường dẫn `artifacts/run_<batch_id>/...` được ghi lại; nội dung chính được
> trích nguyên văn trong tài liệu này.
>
> Không chạy `docker compose down/up`, không reset volume, không truncate bảng.
> Dữ liệu kho đích trước khi chạy: `dim_sinh_vien` = 51, `fact_thanh_toan` = 47
> (từ lần tích hợp trước, batch `52b13432-6dc2-4dd0-b461-719f9c85cb98`).

---

## 1. Kết quả pytest

### 1.1. Toàn bộ suite

```text
$ python -m pytest tests -q --ignore=tests/qa
........................................................................ [ 40%]
........................................................................ [ 80%]
....................................                                     [100%]
180 passed in 11.16s
```

`tests/qa` hiện không tồn tại trong worktree này; cờ `--ignore` giữ đúng lệnh
được giao và không ảnh hưởng kết quả.

### 1.2. Test tích hợp C07/C08

```text
$ python -m pytest tests/test_idempotency.py tests/test_failure.py -v
collected 5 items

tests/test_idempotency.py::test_second_run_inserts_and_updates_nothing PASSED
tests/test_idempotency.py::test_editing_one_source_record_updates_exactly_one_row PASSED
tests/test_failure.py::test_failed_payment_load_marks_batch_failed_and_rolls_back PASSED
tests/test_failure.py::test_bad_csv_header_marks_batch_failed PASSED
tests/test_failure.py::test_unreachable_target_fails_cleanly_without_partial_rows PASSED

5 passed in 5.74s
```

---

## 2. Bảng T01–T12

| Mã | Kịch bản | Kỳ vọng | Kết quả thật | Trạng thái |
|---|---|---|---|---|
| T01 | Happy path 60 SV + 60 GD | Dim/fact đủ, không reject sai | extract 60 + 60; valid 51 SV + 47 GD; reject 9 + 13 (đúng bộ dữ liệu bẩn có chủ đích); load 98 dòng | **PASS** |
| T02 | Trùng sinh viên | 1 dòng dim, 1 reject `DUPLICATE` | `DUPLICATE` nguồn CSV = **2** (SUPERSEDED); dim `ma_sv` unique | **PASS** |
| T03 | Trùng giao dịch | 1 dòng fact, 1 reject | `DUPLICATE` nguồn MYSQL = **2** (SUPERSEDED); fact `ma_giao_dich` unique | **PASS** |
| T04 | Sai ngày `31/02/2024` | Reject `INVALID_DATE` | `INVALID_DATE` = **4** (2 CSV + 2 MYSQL); thêm `FUTURE_DATE` = **2** | **PASS** |
| T05 | Thiếu mã SV | Reject `MISSING_REQUIRED_FIELD` | `MISSING_REQUIRED_FIELD` = **4** (3 CSV + 1 MYSQL) | **PASS** |
| T06 | Tiền âm/chữ | Reject `INVALID_AMOUNT` | `INVALID_AMOUNT` = **2** (`-500000`, `-1.200.000`) | **PASS** |
| T07 | Orphan `SV999` | Reject `ORPHAN_STUDENT` | `ORPHAN_STUDENT` = **2** (GD000052, GD000053) | **PASS** |
| T08 | Chạy lần 2 | `inserted=0`, count không đổi | batch `cd8adfdb…`: inserted **0**, updated **0**, skipped **98**; dim **51**, fact **47** không đổi | **PASS** |
| T09 | Target down | Batch FAILED, không dữ liệu dở | port 1: `run()` trả **1**, không tạo batch, dim/fact không đổi (test `test_unreachable_target_fails_cleanly_without_partial_rows`) | **PASS** |
| T10 | Sai header | Extract Fatal, batch FAILED | batch `adaad6c9…` FAILED, `error_message` chứa `INVALID_HEADER`; dim/fact không đổi | **PASS** |
| T11 | Sửa 1 bản ghi | `updated=1`, không nhân đôi | batch `d4a0bc3b…`: updated **1**, skipped **97**; fact `GD000001` = 450000; tổng fact vẫn **47** | **PASS** |
| T12 | Stale | Skip, log `STALE_RECORD` | batch `cd8adfdb…`: `STALE_RECORD`/`SKIPPED` = **98** (51 CSV + 47 MYSQL); updated 0 | **PASS** |

Ghi chú T01: bộ seed của A cố ý có 9 dòng SV và 13 dòng GD bẩn, nên "đủ" ở
đây nghĩa là **toàn bộ 98 bản ghi hợp lệ đã nạp**, không phải 120. Các dòng
bẩn vào `etl_reject` đúng mã quy tắc.

---

## 3. Các lần chạy thật (C12)

### 3.1. Dry-run

```text
$ python -m etl run --dry-run
batch=50c262cb-d7fc-4736-bb7b-f16090b9fbeb mode=DRY_RUN
Extracted students: rows=60 sha256=1d51c22811e1fd6bbed1d6031065d1b8381d584a11a336ff387ab1676d8c06e5
Extracted payments: rows=60 source=payment_db.thanh_toan
transform_students input=60 valid=51 rejected=9 warnings=1
transform_payments input=60 valid=47 rejected=13
Wrote 22 reject rows ...
Updated batch ... counts: {'extracted': 120, 'valid': 98, 'rejected': 22, 'inserted': 0, 'updated': 0, 'skipped': 0}
Finished batch ... (status=SUCCESS)
EXIT=0
```

Artifact: `artifacts/run_50c262cb-d7fc-4736-bb7b-f16090b9fbeb/` gồm
`etl.log`, `landing/students.csv`, `landing/payments.jsonl`, `dq_report.json`,
`rejects.csv`, `counts.json`.

### 3.2. Lần chạy thật 1

```text
$ python -m etl run
batch=fa35cda2-6c03-4425-be96-f2b388b74716 mode=FULL
Extracted students: rows=60
Extracted payments: rows=60
transform_students input=60 valid=51 rejected=9 warnings=1
transform_payments input=60 valid=47 rejected=13
Updated batch ... counts: {'extracted': 120, 'valid': 98, 'rejected': 22, 'inserted': 0, 'updated': 0, 'skipped': 98}
Pipeline finished: ... status=SUCCESS rejects=22 students={'inserted': 0, 'updated': 0, 'skipped': 51} payments={'inserted': 0, 'updated': 0, 'skipped': 47}
EXIT=0
```

Kiểm tra staging theo batch:

```text
batch fa35cda2-6c03-4425-be96-f2b388b74716: stg_sinh_vien=60, stg_thanh_toan=60, etl_reject=120
```

`counts.json` nguyên văn:

```json
{
  "students": {"input": 60, "valid": 51, "rejected": 9},
  "payments": {"input": 60, "valid": 47, "rejected": 13},
  "load": {
    "students": {"inserted": 0, "updated": 0, "skipped": 51},
    "payments": {"inserted": 0, "updated": 0, "skipped": 47}
  }
}
```

`inserted=0` vì kho đích đã có 51 SV + 47 GD từ lần tích hợp trước
(batch `52b13432-6dc2-4dd0-b461-719f9c85cb98`, `inserted=98`). Đây là hành vi
idempotent đúng, không phải lỗi. Lần nạp đầu tiên trên kho sạch sẽ được tái
lập khi nghiệm thu chạy `scripts/reset_demo.ps1 -Force` (không chạy trong
phiên này).

### 3.3. Lần chạy thật 2 (C07)

```text
$ python -m etl run
batch=cd8adfdb-901e-4567-ac15-12ca719a7cff mode=FULL
Updated batch ... counts: {'extracted': 120, 'valid': 98, 'rejected': 22, 'inserted': 0, 'updated': 0, 'skipped': 98}
Pipeline finished: ... status=SUCCESS students={'inserted': 0, 'updated': 0, 'skipped': 51} payments={'inserted': 0, 'updated': 0, 'skipped': 47}
EXIT=0
```

Trước và sau lần 2: `dim_sinh_vien` = **51**, `fact_thanh_toan` = **47**
(không đổi). Không truncate, không xóa dòng nào.

### 3.4. T11 — sửa 1 bản ghi nguồn rồi chạy lại

Thao tác thật trên `payment_db.thanh_toan` (dòng id=1, `ma_giao_dich=' gd-1 '`
→ canonical `GD000001`): đổi `so_tien` `400.000` → `450.000` và `updated_at`
`2025-01-16 09:00:00` → `2025-01-17 09:00:00` (mới hơn bản trong kho).

```text
$ python -m etl run
batch=d4a0bc3b-bada-47c6-92aa-e8012b3cafae mode=FULL
Updated batch ... counts: {'extracted': 120, 'valid': 98, 'rejected': 22, 'inserted': 0, 'updated': 1, 'skipped': 97}
Pipeline finished: ... status=SUCCESS students={'inserted': 0, 'updated': 0, 'skipped': 51} payments={'inserted': 0, 'updated': 1, 'skipped': 46}
```

Kiểm tra kho:

```text
fact_thanh_toan GD000001: so_tien=450000, source_updated_at=2025-01-17 09:00:00, etl_batch_id=d4a0bc3b-...
tổng fact_thanh_toan: 47  (không nhân đôi)
```

Sau khi ghi bằng chứng, dòng nguồn và dòng fact được **khôi phục** về
`400.000` / `2025-01-16 09:00:00` để không làm lệch demo. Bản ghi batch
`d4a0bc3b…` vẫn giữ nguyên trong `etl_batch` làm dấu vết kiểm toán.

Kịch bản này cũng được tự động hóa trong
`tests/test_idempotency.py::test_editing_one_source_record_updates_exactly_one_row`
(chọn `GD000006`, luôn đặt `updated_at` mới hơn cả hai phía, khôi phục trong
`finally`).

### 3.5. T09 — target down

`test_unreachable_target_fails_cleanly_without_partial_rows` đổi `settings.db.port`
thành `1` (không có MySQL), gọi `run()`:

```text
assert run(settings=broken_settings) == 1
dim_sinh_vien, fact_thanh_toan không đổi
```

Khi target down, batch row không thể ghi (DB đích chính là nơi chứa
`etl_batch`), nên kỳ vọng đúng là "không có dữ liệu dở", không phải "có batch
FAILED".

### 3.6. T10 — sai header

Test tạo CSV tạm thiếu cột `ma_sv`, trỏ `settings.paths.student_csv` vào đó
(không sửa `data/raw/sinh_vien.csv` của A):

```text
batch adaad6c9-4885-4ea4-906b-7c5b6b387619 status=FAILED
error_message=INVALID_HEADER: expected ['ma_sv', 'ho_ten', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at'],
              got ['ho_ten', 'ngay_sinh', 'email', 'lop', 'khoa', 'updated_at']
```

Bằng chứng độc lập của A:
`docs/evidence/extract/extract_errors.txt` (ExtractError thật với header sai và
với DB down port 1).

---

## 4. Phân bố reject của lần chạy 2 (batch `cd8adfdb…`)

```text
CSV   DUPLICATE               SUPERSEDED  2
CSV   FUTURE_DATE             REJECTED    1
CSV   INVALID_DATE            REJECTED    2
CSV   INVALID_STUDENT_ID      REJECTED    1
CSV   MISSING_REQUIRED_FIELD  REJECTED    3
CSV   STALE_RECORD            SKIPPED    51
MYSQL DUPLICATE               SUPERSEDED  2
MYSQL FUTURE_DATE             REJECTED    1
MYSQL INVALID_AMOUNT          REJECTED    2
MYSQL INVALID_DATE            REJECTED    2
MYSQL INVALID_PAYMENT_ID      REJECTED    1
MYSQL INVALID_SEMESTER        REJECTED    1
MYSQL INVALID_STATUS          REJECTED    1
MYSQL MISSING_REQUIRED_FIELD  REJECTED    1
MYSQL ORPHAN_STUDENT          REJECTED    2
MYSQL STALE_RECORD            SKIPPED    47
```

Tổng `etl_reject` của batch = **120** = 22 reject/superseded + 98 stale skip.
`counts.json` chỉ đếm 22 reject của transform; 98 stale do tầng load sinh ra và
chỉ nằm trong `etl_reject`/`rejects.csv` (đúng hợp đồng §8).

`dq_report.json` xác nhận cân đối:

```json
"reconciliation": {"students_ok": true, "payments_ok": true},
"warnings": {"INVALID_EMAIL": 1}
```

---

## 5. Ghi chú audit

- Bảng `etl_batch` đang có **38** dòng tại thời điểm viết tài liệu, gồm:
  - 2 dòng `SUCCESS` của C12 (`fa35cda2…`, `cd8adfdb…`) và 1 dry-run
    (`50c262cb…`);
  - các dòng do test tích hợp sinh ra (`boom: simulated payment load failure`,
    `INVALID_HEADER`, các lần updated=1 của T11);
  - **6 dòng FAILED `A05: implement CSV extractor`** từ giai đoạn 1 (A/B còn
    stub) — giữ nguyên làm dấu vết thật, không xóa tay;
  - các dòng QA do phiên kiểm thử khác tạo (`QA_INJECTED_LOAD_FAILURE`,
    `QA_UNKNOWN_BOOM`).
- Không xóa, không sửa các dòng audit này. Nghiệm thu cuối sẽ dùng
  `scripts/reset_demo.ps1 -Force` để tạo lại toàn bộ từ volume sạch.
- Không có secret, không có thao tác truncate, không đổi file của A/B hay file
  nền chung trong PR này.

---

## 6. Artifact mẫu

`artifacts/run_fa35cda2-6c03-4425-be96-f2b388b74716/`:

```text
counts.json   dq_report.json   etl.log   rejects.csv
landing/payments.jsonl   landing/students.csv
```

Đúng layout trong `README.md` §9.2 và `docs/contracts.md`.
