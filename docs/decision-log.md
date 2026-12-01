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

