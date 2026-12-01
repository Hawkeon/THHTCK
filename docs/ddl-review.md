# REVIEW DDL KHO ĐÍCH (C01)

> Người review: C. Phạm vi: `sql/warehouse/01_schema.sql`.
> Kết luận: **ĐỦ ĐIỀU KIỆN** cho tầng load (C02–C04). Không yêu cầu sửa DDL.
> Tài liệu này chỉ ghi nhận kết quả review; file DDL không bị chỉnh sửa.

## 1. Checklist theo phiếu việc C

| # | Yêu cầu | Kết quả | Bằng chứng trong DDL |
|---|---|---|---|
| 1 | `dim_sinh_vien.ma_sv` unique | ĐẠT | `UNIQUE KEY uq_dim_sv_ma_sv (ma_sv)` |
| 2 | `fact_thanh_toan.ma_giao_dich` unique | ĐẠT | `UNIQUE KEY uq_fact_tt_ma_giao_dich (ma_giao_dich)` |
| 3 | `fact_thanh_toan.student_sk` FK → `dim_sinh_vien` | ĐẠT | `CONSTRAINT fk_fact_tt_student FOREIGN KEY (student_sk) REFERENCES dim_sinh_vien (student_sk)` (mặc định RESTRICT) |
| 4 | `etl_reject.batch_id` FK → `etl_batch` | ĐẠT | `CONSTRAINT fk_reject_batch FOREIGN KEY (batch_id) REFERENCES etl_batch (batch_id) ON DELETE CASCADE` |
| 5 | `CHECK` tiền > 0, trạng thái hợp lệ | ĐẠT | `chk_fact_tt_so_tien CHECK (so_tien > 0)`, `chk_fact_tt_trang_thai CHECK (trang_thai IN ('SUCCESS','PENDING','FAILED'))` |
| 6 | Index cho `batch_id`, `ma_sv`, `ma_giao_dich` | ĐẠT | `idx_stg_sv_batch`, `idx_stg_tt_batch`, `idx_reject_batch`, `uq_dim_sv_ma_sv`, `uq_fact_tt_ma_giao_dich` |

### CHECK bổ sung đã có

| Bảng | Ràng buộc |
|---|---|
| `etl_batch` | `chk_batch_status` (`RUNNING`, `SUCCESS`, `FAILED`), `chk_batch_run_mode` (`FULL`, `DRY_RUN`) |
| `etl_reject` | `chk_reject_source` (`CSV`, `MYSQL`), `chk_reject_disposition` (`REJECTED`, `SUPERSEDED`, `SKIPPED`) |

Các ràng buộc này khớp với `etl/models.py` và `docs/contracts.md` mục 9.

## 2. Index hiện có

| Bảng | Index | Mục đích |
|---|---|---|
| `stg_sinh_vien` | `idx_stg_sv_batch (batch_id)` | transform đọc theo batch |
| `stg_thanh_toan` | `idx_stg_tt_batch (batch_id)` | transform đọc theo batch |
| `dim_sinh_vien` | `uq_dim_sv_ma_sv (ma_sv)`, `idx_dim_sv_source_updated (source_updated_at)` | upsert SCD1, lọc stale |
| `fact_thanh_toan` | `uq_fact_tt_ma_giao_dich`, `idx_fact_tt_student`, `idx_fact_tt_hoc_ky` | upsert, join dim, báo cáo theo học kỳ |
| `etl_batch` | `idx_batch_status`, `idx_batch_started` | tra cứu batch gần nhất |
| `etl_reject` | `idx_reject_batch`, `idx_reject_rule`, `idx_reject_source` | DQ report, điều tra reject |

## 3. Ghi nhận không chặn (không đề nghị sửa ở thời điểm này)

1. **Không có index trên `dim_sinh_vien.etl_batch_id` và `fact_thanh_toan.etl_batch_id`.**
   Truy vấn kiểm toán “dòng nào do batch này ghi” sẽ quét bảng. Với quy mô demo
   60 + 60 bản ghi, chấp nhận được; nếu làm incremental/dữ liệu lớn mới cần thêm.
2. **`fact_thanh_toan` không có cột `updated_at`** (chỉ có `created_at`), dù tầng
   load có cập nhật SCD1. Audit theo batch vẫn truy được qua `etl_batch_id` và
   `etl_batch.updated`; muốn audit thời điểm sửa từng dòng thì phải đổi DDL —
   cần báo nhóm theo `docs/decision-log.md` trước.
3. **`etl_reject.raw_record` là `TEXT NOT NULL`.** C phải luôn serialize `raw`
   thành JSON string (đã làm trong `load_rejects`), kể cả khi raw rỗng.
4. **Staging không có FK tới `etl_batch`.** Đây là chủ ý (staging là landing thô,
   batch có thể được tạo trước extraction); pipeline luôn tạo batch trước extract
   nên không ảnh hưởng.
5. **DB không kiểm tra định dạng `hoc_ky`/ngày/`ma_sv`.** Đây là việc của rule B;
   DB chỉ chặn tiền, trạng thái, khóa ngoại và unique key — đúng phân lớp.
6. **`dim_sinh_vien.ma_sv VARCHAR(10)` rộng hơn canonical `^SV\d{3}$`.** Nếu có
   đường ghi tắt qua DB, unique key vẫn chặn trùng; độ dài không phải lỗi.

## 4. Kết luận

- Unique business key, FK fact → dim, FK reject → batch, CHECK tiền/trạng thái và
  index tra cứu đều có.
- Không có thay đổi DDL nào được yêu cầu cho C02–C04.
- Các ghi nhận ở mục 3 chỉ ảnh hưởng báo cáo/audit nâng cao, không ảnh hưởng
  tính đúng đắn của load idempotent.
