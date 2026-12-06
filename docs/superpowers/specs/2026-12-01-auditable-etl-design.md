# Spec — "Auditable ETL" (differentiation layer)

Ngày: 2026-12-01 · Trạng thái: chờ duyệt · Chủ đề 02 — ETL đồng bộ và chuẩn hóa dữ liệu

## 1. Mục tiêu

Nâng điểm và tạo khác biệt so với các bài ETL cùng khóa bằng một thông điệp duy nhất: **"không chỉ chạy được — mà kiểm toán được từng bản ghi"**. Mọi tính năng dưới đây phục vụ trực tiếp rubric hiện có (KE_HOACH_TRIEN_KHAI §1.4, §7; PHIEU_GIAO_VIEC §8) và không thay đổi kiến trúc nền.

Ba khoảnh khắc demo dành cho giảng viên:

1. `python -m etl trace --ma-sv SV005` — truy vết một sinh viên từ dòng CSV thô đến fact.
2. `python -m etl run --chaos target_down` — chứng minh rollback bằng một lệnh, deterministic.
3. `python scripts/acceptance.py` — sinh toàn bộ bằng chứng nghiệm thu (bảng PASS/FAIL, số liệu thật) từ một lệnh.

## 2. Bối cảnh và ràng buộc

- Nền pipeline (A extract / B transform+DQ / C load+pipeline) đang được 3 worker xây song song; spec này là **phase 2**, chỉ bắt đầu sau khi A/B/C merge vào `dev`.
- Hợp đồng đóng băng: `etl/models.py`, `sql/warehouse/01_schema.sql`, `etl/config.py`, `etl/db.py`, `etl/logging.py`, `docs/contracts.md` — chỉ được đổi theo mục 4 (một mã lỗi mới), có ghi decision-log.
- Ngoài phạm vi giữ nguyên: không web UI, không auth, không cloud thật, không Kafka/Airflow, không SCD2.
- Ngân sách: 1–2 tuần, ưu tiên tuyệt đối pipeline + bằng chứng đã có; extras không được làm chậm mốc nộp.
- Mọi số liệu trong báo cáo/evidence phải từ lần chạy thật (quy tắc nền §6.7).

## 3. Ngoài phạm vi

- Incremental/watermark mode (ghi vào "hướng phát triển" của báo cáo).
- Benchmark chạy thật Airbyte/Fivetran (bảng so sánh tĩnh có dẫn nguồn là đủ theo rubric).
- DQ gate chặn load (chỉ báo cáo + ngưỡng warn).
- Dashboard web.

## 4. Thay đổi hợp đồng duy nhất

Thêm mã reject mới `INVALID_SCHEMA` (fatal, dùng khi schema nguồn MySQL lệch kỳ vọng):
- Cập nhật `docs/contracts.md` §9 (bảng mã reject) + `docs/decision-log.md` (ADR: lý do, phạm vi ảnh hưởng).
- Không đổi DDL, không đổi models, không đổi chữ ký hàm.
- `INVALID_SCHEMA` là lỗi fatal của extract (raise `ExtractError`), giống `INVALID_HEADER`: batch `FAILED`, không ghi staging.

## 5. Thành phần

### 5.1. Lineage trace — `etl/trace.py` + CLI `trace`

Interface:
```
python -m etl trace --ma-sv SV005 [--last N] [--json]
python -m etl trace --ma-giao-dich GD000005 [--last N] [--json]
```
Hành vi (read-only, một connection tới `edu_dw`):
1. Quét `stg_sinh_vien`/`stg_thanh_toan` để tìm batch khớp key sau khi normalize bằng rule của B (tái sử dụng `etl/rules.py`, không viết lại).
2. Tìm `etl_reject` liên quan (so khớp key trong `raw_record` đã normalize). Staging/reject chỉ giữ N **batch khớp** gần nhất (`--last`, mặc định 3; `0` = toàn bộ), xếp theo `etl_batch.started_at` với `batch_id` làm tie-breaker. Không prune dữ liệu trong kho — chỉ giới hạn phạm vi trace trả về; dòng đích luôn được kiểm tra.
3. Tìm `dim_sinh_vien`/`fact_thanh_toan` theo key tự nhiên, kèm `etl_batch_id` → join `etl_batch` (status, run_mode, thời điểm).
4. In timeline dạng text (mặc định) hoặc JSON (`--json`, schema cố định để test).

Edge cases: key không tồn tại ở đâu → in "không tìm thấy" + exit 1. DB down → `ConfigError` rõ ràng. Key sai định dạng → validate bằng rule chuẩn hóa, báo lỗi rõ.

### 5.2. DQ scorecard — mở rộng `etl/dq.py`

Thêm vào dict report (không phá cấu trúc cũ, chỉ thêm khóa mới):
```json
"dimensions": {
  "completeness": 0.93, "validity": 0.83, "uniqueness": 0.93,
  "consistency": 0.97, "timeliness": 1.0
},
"dimension_details": { "...": "tử số/mẫu số từng chiều" }
```
Định nghĩa:
- completeness = 1 − (ô optional null / tổng ô optional) trên valid records (email/lop/khoa).
- validity = valid / input (theo từng nguồn, gộp).
- uniqueness = 1 − (reject DUPLICATE+SUPERSEDED / input).
- consistency = 1 − (ORPHAN_STUDENT / input). Load `skipped` và `STALE_RECORD` là idempotency đúng, **không** tính là mất nhất quán (một replay không đổi dữ liệu phải đạt ~0.98, không bị `fail`).
- timeliness = 1 − (bản ghi future-date/stale so với ngưỡng config / input).
Ngưỡng cảnh báo trong `config/etl.yaml` mục `dq:` (`warn_below`, `fail_below`); vượt ngưỡng chỉ gắn cờ trong report — **không chặn load**.
Thêm subcommand `python -m etl dq-trend [--last N]`: đọc `artifacts/run_*/dq_report.json`, in bảng markdown các chiều theo batch (cho báo cáo/slide).

### 5.3. Chaos flags — `etl/pipeline.py` + `etl/__main__.py`

```
python -m etl run --chaos target_down|source_down|bad_header|mid_load
```
- `target_down`: pipeline dùng settings trỏ sai port target → extract OK, load fail → batch `FAILED`, rollback chứng minh bằng count trước/sau.
- `source_down`: MySQL nguồn sai port → `ExtractError DB_UNAVAILABLE`, batch `FAILED`.
- `bad_header`: extract dùng fixture CSV sai header (file test đi kèm, không sửa dữ liệu thật) → `INVALID_HEADER`.
- `mid_load`: sau khi load students, chèn điểm lỗi chủ động trong transaction trước load payments → rollback cả hai bảng.
Guard: code chaos nằm trong nhánh riêng, chỉ kích hoạt khi flag được truyền; `run` thường không đi qua code này. Flag được log vào `etl_batch.run_mode`? Không — giữ `run_mode` đúng CHECK constraint hiện có; ghi chaos scenario vào `etl.log` + `counts.json`.

### 5.4. Schema drift — `etl/extract.py`

Trước khi query `thanh_toan`: đọc `information_schema.columns` cho `payment_db.thanh_toan`, so với danh sách cột kỳ vọng trong `config/etl.yaml` mục `source.expected_columns` (config/etl.yaml không thuộc danh sách đóng băng). Thiếu/thừa cột → `raise ExtractError("INVALID_SCHEMA: ...")` liệt kê cột lệch. Không insert gì vào staging.
CSV: header validation hiện có giữ nguyên (`INVALID_HEADER`).

### 5.5. Acceptance harness — `scripts/acceptance.py`

Một lệnh, chạy tuần tự (mỗi scenario một batch riêng, không truncate):
1. `pytest -q` → kết quả.
2. Clean run (`--reset` mới được `docker compose down -v` + `up -d --wait`; mặc định KHÔNG reset, ghi rõ trạng thái DB đầu vào).
3. Run 1 (FULL) → run 2 (FULL) → so counts (`inserted` lần 2 = 0, tổng dim/fact không đổi).
4. Chaos ×3 (`target_down`, `bad_header`, `mid_load`) → mỗi cái: batch FAILED + rollback count không đổi.
5. Tổng hợp → ghi:
   - `docs/evidence/acceptance-report.md` — bảng T01–T12: mã, mô tả, kết quả PASS/FAIL/SKIP, số liệu thật, lệnh đã chạy.
   - `docs/evidence/report-tables.md` — các bảng sẵn dán vào `docs/bao-cao.md` (test matrix, run counts, DQ scorecard).
6. Exit code 0 chỉ khi mọi scenario bắt buộc PASS; SKIP hiển thị riêng, không tính PASS.
Parse kết quả từ exit code + đọc DB/artifact, không "đoán" output log.

### 5.6. Docs pack

- `docs/decision-log.md`: điền ADR thật (INVALID_SCHEMA, trace read-only, chaos guard, ngưỡng DQ).
- `docs/architecture.md`: Mermaid — luồng ETL, ERD 6 bảng, sequence 2-run idempotency; dùng lại trong báo cáo/slide.
- `README.md`: thêm mục "Auditable ETL" — 3 lệnh demo, giải thích ngắn.

## 6. Data flow

Không đổi luồng chính. Bổ sung chỉ đọc/ghi artifact:
- Scorecard: tính trong bước DQ hiện có → nằm trong `dq_report.json`.
- Trace: chỉ SELECT.
- Harness: chỉ gọi CLI + đọc DB/artifact.
- Chaos: nhánh lỗi có kiểm soát trong pipeline, không ảnh hưởng luồng thường.

## 7. Xử lý lỗi

- Trace: not found → exit 1 với gợi ý; DB down → thông điệp cấu hình, không traceback rác.
- Scorecard: input rỗng → giá trị `null` từng chiều, không chia cho 0.
- Chaos: mọi scenario phải kết thúc bằng `etl_batch.status = FAILED` + số dòng đích không đổi; harness coi đây là PASS của scenario lỗi.
- Drift: fatal trước mọi ghi staging.
- Harness: đọc kết quả bằng SQL/exit code; lỗi bất ngờ → FAIL kèm log, không nuốt.

## 8. Kiểm thử

- `tests/test_trace.py`: fixtures 2 batch (1 canonical + 1 reject + 1 duplicate) → chuỗi đúng; key lạ; `--json` schema.
- `tests/test_dq_scorecard.py`: TransformResult tổng hợp → đúng công thức từng chiều; input rỗng; ngưỡng warn gắn cờ.
- `tests/test_chaos.py`: 4 flag → batch FAILED, rollback chứng minh, exit code 1; `run` thường không bị ảnh hưởng.
- `tests/test_schema_drift.py`: unit test hàm fingerprint; integration với bảng nguồn bị đổi (tạo bảng tạm trong schema test).
- `scripts/acceptance.py` có `--dry-run` (chỉ in kế hoạch scenario) để smoke test harness không đụng DB.

## 9. Phân công phase 2 (sau merge)

| Ai | Việc | File |
|---|---|---|
| Worker A (dispatch cũ) | drift detection + test | `etl/extract.py`, `tests/test_schema_drift.py` |
| Worker B (dispatch cũ) | scorecard + dq-trend + test | `etl/dq.py`, `tests/test_dq_scorecard.py` |
| Worker C (dispatch cũ) | chaos + trace + harness + docs pack | `etl/pipeline.py`, `etl/trace.py`, `etl/__main__.py`, `scripts/acceptance.py`, docs |
| PM | merge A→B→C, chạy acceptance cuối, đối chiếu số liệu, dọn repo | — |

## 10. Tiêu chí nghiệm thu (bundle này)

- [ ] `python -m etl trace --ma-sv SV###` và `--ma-giao-dich GD######` chạy trên dữ liệu thật của demo, kết quả khớp tay.
- [ ] `dq_report.json` có 5 chiều + `dq-trend` in bảng nhiều batch.
- [ ] 4 chaos flags chạy deterministic, batch FAILED, rollback chứng minh.
- [ ] Drift: đổi cột nguồn (test) → `INVALID_SCHEMA`, batch FAILED, staging không thêm dòng.
- [ ] `scripts/acceptance.py` sinh 2 file evidence đủ T01–T12 với số liệu thật; exit 0 khi pass.
- [ ] `pytest` toàn bộ pass; README có mục Auditable ETL; decision-log có ADR.
- [ ] Không thay DDL/models/chữ ký hàm; chỉ thêm `INVALID_SCHEMA` vào contracts §9.

## 11. Rủi ro và giảm thiểu

| Rủi ro | Giảm thiểu |
|---|---|
| Extras làm chậm mốc nộp | Phase 2 chỉ bắt đầu sau khi A/B/C merge; acceptance harness = deliverable cuối, có thể cắt từng phần tử (trace/scorecard/chaos độc lập) |
| Xung đột file với worker nền | Phân công theo file ownership ở mục 9; A/B chỉ sửa file của mình |
| Số liệu "ảo" lọt báo cáo | Harness sinh bảng từ kết quả thật; cấm số ước lượng |
| Demo lỗi trên máy giảng viên | Video dự phòng (rubric §7.3) quay bằng chính các lệnh một-dòng này |
| `down -v` phá dữ liệu chấm | Harness chỉ reset khi `--reset` tường minh; mặc định chạy trên DB hiện có |
