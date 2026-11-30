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
