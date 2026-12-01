# DECISION LOG — CHỦ ĐỀ 02

> Mọi thay đổi về contract, schema, mã lỗi hoặc CLI phải ghi vào đây.
> Trạng thái: `CHỐT`, `ĐỔI`, `CHƯA CHỐT`.

## 1. Quyết định nền (đã chốt)

| ID | Nội dung | Quyết định | Người chốt | Ngày | Trạng thái |
|---|---|---|---|---|---|
| D01 | Phạm vi dữ liệu | 60 sinh viên + 60 giao dịch | Nền chung | 2026-11-30 | CHỐT |
| D02 | Database | Một MySQL 8, hai schema `payment_db`, `edu_dw` | Nền chung | 2026-11-30 | CHỐT |
| D03 | Stack | Python 3.11+, PyMySQL, pydantic v2, pytest, PyYAML, dotenv | Nền chung | 2026-11-30 | CHỐT |
| D04 | Kiến trúc | Landing → Staging → Transform → Load → Audit | Nền chung | 2026-11-30 | CHỐT |
| D05 | Target DDL | 6 bảng: 2 staging, dim, fact, batch, reject | Nền chung | 2026-11-30 | CHỐT |
| D06 | Contract | `etl/models.py` + `docs/contracts.md` | Nền chung | 2026-11-30 | CHỐT |
| D07 | Function signatures | Theo `docs/contracts.md` mục 6 | Nền chung | 2026-11-30 | CHỐT |
| D08 | Batch ID | UUIDv4, batch row commit trước load | Nền chung | 2026-11-30 | CHỐT |
| D09 | Reject taxonomy | Reject / Superseded / Skipped / Warning / Fatal | Nền chung + B | 2026-11-30 | CHỐT |
| D10 | Artifacts | `artifacts/run_<batch_id>/` với log, landing, DQ, rejects, counts | Nền chung + C | 2026-11-30 | CHỐT |
| D11 | CLI | `python -m etl run`, `--dry-run`, `--config` | Nền chung + C | 2026-11-30 | CHỐT |
| D12 | Git | `main`, `dev`, `feat/A-extract`, `feat/B-transform`, `feat/C-load` | Nền chung | 2026-11-30 | CHỐT |
| D13 | Không dùng pandas | Rule viết bằng Python thuần | Nền chung + B | 2026-11-30 | CHỐT |
| D14 | Không truncate | Idempotency bằng unique + upsert | Nền chung + C | 2026-11-30 | CHỐT |
| D15 | Mã reject `INVALID_VALUE` | Thêm mã Reject cho dữ liệu vượt độ dài cột đích (`ho_ten` 100, `lop` 20, `khoa` 100); tránh pydantic biến lỗi một dòng thành fatal cả batch | B + PM | 2026-12-01 | CHỐT |
| D16 | Reject sinh trong lúc load | `STALE_RECORD`/`SKIPPED` sinh trong transaction dim/fact (theo GIAO_VIEC_C Bước 3) bị rollback cùng transaction — chấp nhận là deviation so với câu chữ §7; reject của transform vẫn ghi bằng connection riêng trước transaction | C + PM | 2026-12-01 | CHỐT |
| D17 | Mã reject `INVALID_SCHEMA` | Drift cột bảng nguồn `thanh_toan` là lỗi fatal: `ExtractError INVALID_SCHEMA`, dừng batch trước khi ghi landing/staging | A + PM | 2026-12-01 | CHỐT |
| D18 | Trace chỉ đọc + schema JSON cố định | `trace` chỉ chạy SELECT trên `edu_dw`; result dict cố định 6 khóa để `--json` và test ổn định | C | 2026-12-01 | CHỐT |
| D19 | Chaos trong nhánh riêng | Mọi kịch bản chaos nằm sau `if chaos`; `target_down` mô phỏng tại ranh giới load vì source/target dùng chung host/port | C | 2026-12-01 | CHỐT |
| D20 | Ngưỡng DQ chỉ cảnh báo | `dq.warn_below`/`dq.fail_below` chỉ gắn `flags` trong report; không chặn load, không đổi kết quả batch | B + C | 2026-12-01 | CHỐT |

## 2. Quyết định chờ nhóm chốt

| ID | Nội dung | Đề xuất | Người đề xuất | Hạn | Trạng thái |
|---|---|---|---|---|---|
| P01 | Phân bố mock data bẩn | A đề xuất bảng 60 + 60 | A | M1 | CHƯA CHỐT |
| P02 | Ví dụ chuẩn hóa | B điền bảng before/after | B | M1 | CHƯA CHỐT |
| P03 | Kịch bản demo | C đề xuất 7–8 phút | C | M3 | CHƯA CHỐT |
| P04 | Định dạng evidence | Ảnh + log + SQL count | C | M2 | CHƯA CHỐT |
| P05 | Có làm incremental? | Optional, chỉ làm nếu còn thời gian | Nền chung | M2 | CHƯA CHỐT |

## 3. Mẫu ghi quyết định mới

```text
ID:
Nội dung:
Quyết định:
Lý do:
Ảnh hưởng (A/B/C):
Test cần cập nhật:
Người chốt:
Ngày:
Trạng thái: CHỐT / ĐỔI / CHƯA CHỐT
```

## 4. Mẫu yêu cầu đổi contract

```text
Người đề xuất:
Contract muốn đổi:
Lý do:
Ảnh hưởng:
Phương án thay thế:
Người đồng ý:
Ngày:
```

## 5. Thay đổi contract sau đóng băng (đã chốt)

### 5.1. D15 — Thêm mã reject `INVALID_VALUE`

```text
Người đề xuất: B (stream transform)
Contract muốn đổi: docs/contracts.md §9 — thêm dòng INVALID_VALUE (Reject)
Lý do: Cột đích giới hạn độ dài (ho_ten 100, lop 20, khoa 100). Không có mã riêng
  thì pydantic max_length biến một dòng xấu thành fatal ValidationError của cả batch.
  Reject từng dòng giữ đúng nguyên tắc "mọi bản ghi bị loại đều có RejectRecord".
Ảnh hưởng: Không đổi DDL (rule_code VARCHAR(50)), không đổi models, không đổi chữ ký.
  Chỉ B: etl/rules.py dùng mã này; DQ report đếm tự động theo mã.
Phương án thay thế: Dùng MISSING_REQUIRED_FIELD / INVALID_STATUS — sai ngữ nghĩa.
Người đồng ý: Chủ dự án (duyệt qua PM, 2026-12-01)
Ngày: 2026-12-01
Trạng thái: CHỐT
```

### 5.2. D16 — Reject sinh trong transaction load

```text
Người đề xuất: QA (N-01) + PM
Contract muốn đổi: cách đọc docs/contracts.md §7 "Reject được ghi bằng
  connection riêng/autocommit để không mất khi load rollback"
Lý do: §7 nói chung về reject; nhưng STALE_RECORD/SKIPPED chỉ được biết
  bên trong transaction dim/fact (upsert quyết định theo bản đích hiện có),
  và GIAO_VIEC_C Bước 3 quy định ghi chúng trong transaction của load.
  Muốn sống sót rollback phải đổi chữ ký load để trả reject rồi ghi lại sau
  rollback — ngoài phạm vi bài.
Quyết định: reject của transform (biết trước khi load) ghi bằng connection
  riêng trước transaction, đúng §7. STALE_RECORD/SKIPPED sinh trong load
  rollback cùng transaction — deviation chấp nhận, ghi nhận tại đây.
Ảnh hưởng: chỉ C (etl/load.py giữ nguyên); không đổi DDL/models/chữ ký.
Test cần cập nhật: không (QA đã ghi nhận là discrepancy N-01).
Người đồng ý: PM (2026-12-01), phạm vi bài học.
Ngày: 2026-12-01
Trạng thái: CHỐT
```


### 5.3. D17 — Mã reject `INVALID_SCHEMA` (schema drift fatal)

```text
Người đề xuất: A (stream extract) + PM
Contract muốn đổi: docs/contracts.md §9 — thêm dòng INVALID_SCHEMA (Fatal)
Lý do: Trước khi query payment_db.thanh_toan, extract so danh sách cột thật
  (information_schema.columns, ordinal order) với source.expected_columns.
  Thiếu hoặc thừa cột nghĩa là mọi bản ghi sau đó không còn đáng tin; nuốt
  lỗi rồi load tiếp sẽ làm hỏng kho đích mà không ai biết.
Quyết định: lệch cột (set difference cả hai chiều) -> ExtractError
  "INVALID_SCHEMA: expected ..., missing ..., unexpected ..."; dừng batch
  trước khi ghi landing file và trước mọi INSERT staging. Batch kết thúc
  FAILED, dim/fact không đổi.
Lý do chọn fatal thay vì reject từng dòng: lệch schema là lỗi hệ thống,
  không phải lỗi dữ liệu một dòng; không có cách "chuẩn hóa" một cột không
  tồn tại.
Ảnh hưởng: chỉ A (etl/extract.py) và test tests/test_schema_drift.py.
  config/etl.yaml mục source.expected_columns do PM seed; danh sách có "id"
  nên cột auto-increment không báo nhầm. Không đổi DDL/models/chữ ký.
Người đồng ý: PM (2026-12-01)
Ngày: 2026-12-01
Trạng thái: CHỐT
```

### 5.4. D18 — Trace chỉ đọc, schema JSON cố định

```text
Người đề xuất: C (audit)
Nội dung: subcommand `python -m etl trace --ma-sv|--ma-giao-dich [--json]`.
Quyết định:
  1. Trace mở đúng một connection tới edu_dw và chỉ chạy SELECT trên
     stg_sinh_vien / stg_thanh_toan / etl_reject / dim_sinh_vien /
     fact_thanh_toan / etl_batch. Không INSERT/UPDATE/DELETE, không ghi file.
     Test khoá bằng cách so COUNT(*) 5 bảng trước/sau.
  2. Kết quả là dict 6 khóa cố định: key, type, found, staging, rejects,
     target. Schema này đóng băng cho `--json` và cho test; thêm khóa mới phải
     sửa test cùng lúc.
  3. Key đầu vào chuẩn hóa bằng etl.rules (normalize_student_id /
     normalize_payment_id); key sai định dạng -> lỗi CLI rõ ràng, exit 1.
     Không tìm thấy ở đâu -> in "không tìm thấy <key>", exit 1.
Lý do: audit phải không làm thay đổi bằng chứng; JSON ổn định cho tooling.
Ảnh hưởng: C (etl/trace.py, etl/__main__.py, tests/test_trace.py).
Ngày: 2026-12-01
Trạng thái: CHỐT
```

### 5.5. D19 — Chaos trong nhánh riêng, `target_down` mô phỏng tại ranh giới load

```text
Người đề xuất: C (audit)
Nội dung: `python -m etl run --chaos target_down|source_down|bad_header|mid_load`.
Quyết định:
  1. Toàn bộ code chaos nằm sau các guard `if chaos`; run không truyền flag đi
     đúng đường cũ, không đổi counts/artifacts.
  2. Chaos được log vào etl.log và ghi vào counts.json ("chaos": <mode>);
     KHÔNG ghi vào etl_batch.run_mode vì CHECK constraint chỉ cho FULL/DRY_RUN.
     Trên đường FAILED vẫn ghi counts.json tối thiểu
     {"chaos": <mode>, "status": "FAILED"} để harness quy trách nhiệm mà
     không phải đọc log.
  3. target_down: spec ghi "sai port target", nhưng DbSettings dùng chung
     host/port cho source và target; đổi port sẽ giết luôn kết nối ghi batch
     row. Vì vậy mô phỏng đúng ngữ nghĩa "target chết sau khi extract OK":
     sau transform + load_rejects (reject đã bền vững), raise LoadError
     DB_UNAVAILABLE trước khi mở transaction dim/fact. Counts dim/fact không
     đổi, batch FAILED.
  4. source_down dùng schema nguồn không tồn tại (payment_db_chaos_missing)
     thay cho sai port, cùng lý do trên.
  5. mid_load: raise LoadError bên trong transaction sau load_students, trước
     load_payments; cả hai bảng rollback.
Lý do: giữ hành vi thường tuyệt đối không đổi, đồng thời chứng minh rollback
  và reject durability bằng số liệu thật.
Ảnh hưởng: C (etl/pipeline.py, etl/__main__.py, tests/test_chaos.py,
  data/chaos/bad_header.csv).
Ngày: 2026-12-01
Trạng thái: CHỐT
```

### 5.6. D20 — Ngưỡng DQ chỉ cảnh báo, không chặn load

```text
Người đề xuất: B (scorecard) + C (acceptance)
Nội dung: config/etl.yaml mục dq.warn_below / dq.fail_below.
Quyết định: build_dq_report thêm dimensions, dimension_details, thresholds,
  flags. Mỗi chiều có giá trị < fail_below -> flag "fail"; ngược lại <
  warn_below -> "warn"; còn lại None. Flag chỉ nằm trong report và evidence;
  pipeline không đọc flags, không đổi exit code, không chặn load.
Lý do: phase 2 là lớp quan sát; chặn load theo DQ sẽ đổi hành vi pipeline
  ngoài phạm vi và làm hỏng idempotency đã chứng minh. Ngưỡng nào coi là
  nghiêm trọng sẽ do người vận hành quyết định khi đọc report.
Ảnh hưởng: B (etl/dq.py, tests/test_dq_scorecard.py); C chỉ đọc artifact.
Ngày: 2026-12-01
Trạng thái: CHỐT
```
