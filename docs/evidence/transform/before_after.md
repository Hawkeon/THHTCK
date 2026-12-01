# Evidence — before/after (sinh viên)

Batch fixture: `556d84aa-1333-4226-85ae-538118638e0c` (đã xóa khỏi staging sau khi chụp evidence).

| row_no | raw (ma_sv / ho_ten / ngay_sinh / email) | kết quả |
|---|---|---|
| 1 | ' sv-1 ' / '  Nguyễn   Văn  An ' / '15-03-2004' / ' A@B.COM ' | VALID `SV001` — Nguyễn Văn An / 2004-03-15 / a@b.com |
| 2 | 'SV002' / 'Trần Thị Bình' / '2004-05-20' / 'binh@example.edu.vn' | VALID `SV002` — Trần Thị Bình / 2004-05-20 / binh@example.edu.vn |
| 3 | 'SV005' / 'Bản cũ' / '15/03/2004' / 'sv5@example.edu.vn' | REJECT `DUPLICATE` — duplicate ma_sv=SV005; kept row_no=4, source_updated_at=2025-03-01 08:00:00; superseded row_no=3 (source_updated_at DESC, row_no DESC) |
| 4 | 'SV005' / 'Bản mới' / '15/03/2004' / 'sv5@example.edu.vn' | VALID `SV005` — Bản mới / 2004-03-15 / sv5@example.edu.vn |
| 5 | 'SV005' / 'Bản giữa' / '15/03/2004' / 'sv5@example.edu.vn' | REJECT `DUPLICATE` — duplicate ma_sv=SV005; kept row_no=4, source_updated_at=2025-03-01 08:00:00; superseded row_no=5 (source_updated_at DESC, row_no DESC) |
| 6 | 'SV006' / 'Sai Ngày' / '31/02/2024' / 'sv6@example.edu.vn' | REJECT `INVALID_DATE` — cannot parse date '31/02/2024' with formats ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y') |
| 7 | 'SV007' / 'Tương Lai' / '01/01/2099' / 'sv7@example.edu.vn' | REJECT `FUTURE_DATE` — ngay_sinh 2099-01-01 is after 2026-12-01 |
| 8 | '' / 'Thiếu Mã' / '15/03/2004' / 'sv8@example.edu.vn' | REJECT `MISSING_REQUIRED_FIELD` — missing required field(s): ma_sv |
| 9 | 'SV01A' / 'Mã Sai' / '15/03/2004' / 'sv9@example.edu.vn' | REJECT `INVALID_STUDENT_ID` — invalid identifier 'SV01A'; expected ^SV\d{3}$ |
| 10 | 'SV010' / 'Email Sai' / '15/03/2004' / 'abc@' | VALID `SV010` — Email Sai / 2004-03-15 / None |
| 11 | 'SV011' / 'Lớp Quá Dài' / '15/03/2004' / 'sv11@example.edu.vn' | REJECT `INVALID_VALUE` — lop exceeds 20 characters |
| 12 | 'SV012' / 'Thiếu Email' / '2004-07-01' / None | VALID `SV012` — Thiếu Email / 2004-07-01 / None |
| 13 | 'SV013' / '   ' / '15/03/2004' / 'sv13@example.edu.vn' | REJECT `MISSING_REQUIRED_FIELD` — missing required field(s): ho_ten |
| 14 | 'SV014' / 'Ngày Chuẩn' / '2004-08-09' / 'sv14@example.edu.vn' | VALID `SV014` — Ngày Chuẩn / 2004-08-09 / sv14@example.edu.vn |

# Evidence — before/after (thanh toán)

Batch fixture: `556d84aa-1333-4226-85ae-538118638e0c` (đã xóa khỏi staging sau khi chụp evidence).

| row_no | raw (ma_giao_dich / ma_sv / so_tien / ngay / hoc_ky / trang_thai) | kết quả |
|---|---|---|
| 1 | 'gd 1' / ' sv-1 ' / '1.500.000' / '15-01-2025' / 'HK1-2025' / 'success' | VALID `GD000001` — SV001 / 1500000 / 2025-01-15 / 2025-HK1 / SUCCESS |
| 2 | 'GD000005' / 'SV005' / '100000' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | REJECT `DUPLICATE` — duplicate ma_giao_dich=GD000005; kept row_no=3, source_updated_at=2025-03-01 09:00:00; superseded row_no=2 (source_updated_at DESC, row_no DESC) |
| 3 | 'GD000005' / 'SV005' / '200000' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | VALID `GD000005` — SV005 / 200000 / 2025-01-15 / 2025-HK1 / SUCCESS |
| 4 | 'GD000006' / 'SV001' / '-500000' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | REJECT `INVALID_AMOUNT` — amount must be positive: '-500000' |
| 5 | 'GD000007' / 'SV001' / '500000' / '31/02/2025' / '2025-HK1' / 'SUCCESS' | REJECT `INVALID_DATE` — cannot parse date '31/02/2025' with formats ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y') |
| 6 | 'GD000008' / 'SV001' / '500000' / '01/01/2099' / '2025-HK1' / 'SUCCESS' | REJECT `FUTURE_DATE` — ngay_thanh_toan 2099-01-01 is after 2026-12-01 |
| 7 | 'GD000009' / 'SV001' / '500000' / '15/01/2025' / 'HK1-25' / 'SUCCESS' | REJECT `INVALID_SEMESTER` — invalid semester 'HK1-25'; expected ^\d{4}-HK[12]$ |
| 8 | 'GD000010' / 'SV001' / '500000' / '15/01/2025' / '2025-HK1' / 'DONE' | REJECT `INVALID_STATUS` — invalid status 'DONE'; expected one of ['FAILED', 'PENDING', 'SUCCESS'] |
| 9 | 'GD000011' / 'SV999' / '500000' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | REJECT `ORPHAN_STUDENT` — ma_sv=SV999 is not present in known_student_ids |
| 10 | 'GD12A' / 'SV001' / '500000' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | REJECT `INVALID_PAYMENT_ID` — invalid identifier 'GD12A'; expected ^GD\d{6}$ |
| 11 | 'GD000013' / 'SV001' / '' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | REJECT `MISSING_REQUIRED_FIELD` — missing required field(s): so_tien |
| 12 | 'GD000012' / 'SV002' / '2,000,000' / '2025-02-01' / '2025-HK2' / 'pending' | VALID `GD000012` — SV002 / 2000000 / 2025-02-01 / 2025-HK2 / PENDING |
| 13 | 'GD000014' / 'SV012' / 'abc' / '15/01/2025' / '2025-HK1' / 'SUCCESS' | REJECT `INVALID_AMOUNT` — amount is not numeric: 'abc' |
| 14 | 'GD000015' / 'SV014' / '750000' / '15/01/2025' / '2025-HK1' / 'FAILED' | VALID `GD000015` — SV014 / 750000 / 2025-01-15 / 2025-HK1 / FAILED |
