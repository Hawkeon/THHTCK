# ĐẶC TẢ DỮ LIỆU GIẢ LẬP — STREAM A

> Nguồn sinh: `scripts/gen_mock_data.py` với `random.seed(42)`.
> File kết quả: `data/raw/sinh_vien.csv` (60 dòng) và `sql/source/02_seed.sql` (60 dòng).
> Tổng mỗi nguồn **đúng 60 dòng**; các bảng dưới đây là cam kết để B đối soát.

---

## 1. Quy ước

- `row_no` là số thứ tự bản ghi dữ liệu, **bắt đầu từ 1**, không tính dòng header.
- A **không chuẩn hóa** giá trị: `ma_sv_raw`, `so_tien_raw`, ... giữ nguyên như nguồn.
- Mã lỗi dưới đây là **dự kiến** theo `docs/contracts.md` mục 9–10; B là bên quyết định cuối cùng.
- Email dùng `example.edu.vn`; tên người là hư cấu, không dùng dữ liệu cá nhân thật.

---

## 2. Nguồn CSV — `data/raw/sinh_vien.csv`

Header (đúng 7 cột, theo thứ tự):

```text
ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at
```

### 2.1. Phân bố

| Nhóm | `row_no` | Số dòng | Ví dụ giá trị thô | Mã lỗi dự kiến | Kết quả ở B |
|---|---|---:|---|---|---|
| Hợp lệ, có biến thể chuẩn hóa | 1–50 | 50 | ` sv-1 `, `SV-002`, `sv_3`, ` 4 `, `03-01-2002`, ` SV001@Example.EDU.VN ` | — | 48 dòng nạp; 2 dòng gốc `SV010`, `SV020` bị `SUPERSEDED` |
| Trùng `ma_sv` — bản mới hơn | 51–52 | 2 | `SV010`, `SV020`; `updated_at` tháng 6/2025 | `DUPLICATE` | 2 dòng thắng, nạp; bản gốc vào reject `SUPERSEDED` |
| Sai ngày sinh | 53–54 | 2 | `31/02/2024`, `2024-13-01` | `INVALID_DATE` | `REJECTED` |
| Thiếu `ma_sv` | 55–56 | 2 | chuỗi rỗng | `MISSING_REQUIRED_FIELD` | `REJECTED` |
| Sai mã sinh viên | 57 | 1 | `SV12A` | `INVALID_STUDENT_ID` | `REJECTED` |
| Email sai | 58 | 1 | `abc@` | `INVALID_EMAIL` (warning) | Nạp dòng, `email = NULL` |
| Ngày sinh tương lai | 59 | 1 | `01/01/2099` | `FUTURE_DATE` | `REJECTED` |
| Thiếu `ho_ten` | 60 | 1 | chuỗi rỗng | `MISSING_REQUIRED_FIELD` | `REJECTED` |

### 2.2. Đối soát

| Chỉ số | Số dòng |
|---|---:|
| Tổng input | 60 |
| Nạp hợp lệ (sau dedup) | **51** |
| Reject | 7 |
| Superseded | 2 |
| Tổng kiểm tra | 51 + 7 + 2 = 60 |

- 51 dòng nạp = 50 mã sinh viên duy nhất `SV001`–`SV050` (mỗi mã còn đúng 1 dòng sau dedup) + 1 dòng `SV053` (email sai, chỉ warning).
- Mã sinh viên không bao giờ nạp được: `SV051`, `SV052` (sai ngày), `SV054` (ngày tương lai), `SV055` (thiếu tên).
- Hai cặp trùng: `SV010` (dòng 10 và 51), `SV020` (dòng 20 và 52). Bản thắng là dòng 51–52 vì `updated_at` mới hơn và `row_no` lớn hơn.

### 2.3. Biến thể chuẩn hóa cố ý

| Trường | Biến thể có trong file | Kỳ vọng sau chuẩn hóa |
|---|---|---|
| `ma_sv` | ` sv-1 `, `SV-002`, `sv_3`, ` 4 ` | `SV001`, `SV002`, `SV003`, `SV004` |
| `ngay_sinh` | `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y` | `date` ISO |
| `email` | chữ hoa, khoảng trắng, rỗng | lowercase/trim; rỗng hợp lệ |
| `ho_ten` | khoảng trắng thừa | trim, gộp khoảng trắng |

---

## 3. Nguồn MySQL — `payment_db.thanh_toan`

Schema: `sql/source/01_schema.sql`. Seed: `sql/source/02_seed.sql` (chạy lại sẽ `DELETE` rồi chèn lại đúng 60 dòng).

### 3.1. Phân bố

| Nhóm | `row_no` | Số dòng | Ví dụ giá trị thô | Mã lỗi dự kiến | Kết quả ở B |
|---|---|---:|---|---|---|
| Hợp lệ, có biến thể chuẩn hóa | 1–47 | 47 | ` gd-1 `, `400.000`, `HK2-2026`, `success` | — | 45 dòng nạp; 2 dòng gốc `GD000010`, `GD000025` bị `SUPERSEDED` |
| Trùng `ma_giao_dich` — bản mới hơn | 48–49 | 2 | `GD000010`, `GD000025`; `updated_at` tháng 6/2025 | `DUPLICATE` | 2 dòng thắng, nạp |
| Tiền âm | 50–51 | 2 | `-500000`, `-1.200.000` | `INVALID_AMOUNT` | `REJECTED` |
| Sai ngày thanh toán | 52–53 | 2 | `31/02/2025`, `2025-13-01` | `INVALID_DATE` | `REJECTED` |
| Orphan | 54–55 | 2 | `SV999` | `ORPHAN_STUDENT` | `REJECTED` |
| Sai mã giao dịch | 56 | 1 | `GD12A` | `INVALID_PAYMENT_ID` | `REJECTED` |
| Sai học kỳ | 57 | 1 | `HK9-2025` | `INVALID_SEMESTER` | `REJECTED` |
| Sai trạng thái | 58 | 1 | `DONE` | `INVALID_STATUS` | `REJECTED` |
| Ngày thanh toán tương lai | 59 | 1 | `01/01/2099` | `FUTURE_DATE` | `REJECTED` |
| Thiếu `so_tien` | 60 | 1 | chuỗi rỗng | `MISSING_REQUIRED_FIELD` | `REJECTED` |

### 3.2. Đối soát

| Chỉ số | Số dòng |
|---|---:|
| Tổng input | 60 |
| Nạp hợp lệ (sau dedup) | **47** |
| Reject | 11 |
| Superseded | 2 |
| Tổng kiểm tra | 47 + 11 + 2 = 60 |

- 47 dòng nạp = `GD000001`–`GD000047` (mỗi mã còn đúng 1 dòng sau dedup).
- Hai cặp trùng: `GD000010` (dòng 10 và 48), `GD000025` (dòng 25 và 49). Bản thắng là dòng 48–49.
- Hai orphan trỏ `SV999`; các dòng còn lại trỏ sinh viên có thật.

### 3.3. Liên kết sinh viên

| Nhóm payment | Mã sinh viên tham chiếu | Tồn tại sau transform? |
|---|---|---|
| Dòng 1–49 (nạp) | `SV001`–`SV047` | Có (đều nằm trong 51 sinh viên nạp) |
| Dòng 54–55 (orphan) | `SV999` | Không — cố ý |
| Dòng 50–53, 56–60 (dirty khác) | `SV001`–`SV005` | Có, nhưng dòng payment bị reject vì lỗi khác |

> Vì vậy B chỉ thấy đúng 2 `ORPHAN_STUDENT`, không có orphan phát sinh ngoài kịch bản.

### 3.4. Biến thể chuẩn hóa cố ý

| Trường | Biến thể có trong bảng | Kỳ vọng sau chuẩn hóa |
|---|---|---|
| `ma_giao_dich` | ` gd-1 `, `GD-000002`, `gd_3`, ` 4 ` | `GD000001`, `GD000002`, `GD000003`, `GD000004` |
| `ma_sinh_vien` | ` sv-1 `, `SV-002`, `sv_3`, `SV004` | `SV001`–`SV004` |
| `so_tien` | `400000`, `1.500.000`, `2,500,000`, ` 900000 ` | số nguyên dương |
| `ngay_thanh_toan` | 3 định dạng ngày | `date` ISO |
| `hoc_ky` | `2025-HK1`, `HK2-2026`, `hk1-2025` | `YYYY-HK1/HK2` |
| `trang_thai` | `SUCCESS`, `success`, `PENDING`, `Pending`, `FAILED`, `failed` | 3 giá trị chuẩn |

---

## 4. Cách kiểm tra nhanh

```bash
# CSV: 60 dòng dữ liệu + 1 header
wc -l data/raw/sinh_vien.csv

# MySQL nguồn: 60 dòng
docker exec etl_mysql mysql -uetl -petl_password \
  -e "SELECT COUNT(*) AS so_giao_dich FROM payment_db.thanh_toan;"

# Xem các dòng bẩn đại diện
docker exec etl_mysql mysql -uetl -petl_password \
  -e "SELECT ma_giao_dich, so_tien, ngay_thanh_toan, hoc_ky, trang_thai
      FROM payment_db.thanh_toan ORDER BY id LIMIT 60;"
```

Sinh lại dữ liệu:

```bash
python scripts/gen_mock_data.py
docker exec -i etl_mysql mysql -uetl -petl_password payment_db \
  < sql/source/01_schema.sql
docker exec -i etl_mysql mysql -uetl -petl_password payment_db \
  < sql/source/02_seed.sql
```

Chạy lại generator cho ra file giống hệt từng byte (xem evidence
`docs/evidence/extract/generator_determinism.txt`).
