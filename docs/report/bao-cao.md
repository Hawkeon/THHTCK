<div class="cover">

**TRƯỜNG [TÊN TRƯỜNG]**
**KHOA [TÊN KHOA]**

&nbsp;

&nbsp;

**BÁO CÁO MÔN HỌC**

# XÂY DỰNG QUY TRÌNH ETL ĐỂ ĐỒNG BỘ VÀ CHUẨN HÓA DỮ LIỆU

**Chủ đề 02 — Hệ thống tích hợp dữ liệu sinh viên và thanh toán học phí**

&nbsp;

&nbsp;

**Môn học:** [TÊN MÔN HỌC]
**Giảng viên hướng dẫn:** [HỌ GIÁO VIÊN HƯỚNG DẪN]
**Sinh viên thực hiện:** [HỌ TÊN SINH VIÊN]
**Mã số sinh viên:** [MSSV]
**Lớp:** [LỚP]

&nbsp;

&nbsp;

**TP. HỒ CHÍ MINH, ngày [NGÀY] tháng [THÁNG] năm [NĂM]**

</div>

[[PAGEBREAK]]

<div class="cover">

**TRƯỜNG [TÊN TRƯỜNG]**
**KHOA [TÊN KHOA]**

&nbsp;

**BÁO CÁO MÔN HỌC**

## XÂY DỰNG QUY TRÌNH ETL ĐỂ ĐỒNG BỘ VÀ CHUẨN HÓA DỮ LIỆU

**Chủ đề 02 — Hệ thống tích hợp dữ liệu sinh viên và thanh toán học phí**

&nbsp;

**Sinh viên thực hiện:** [HỌ TÊN SINH VIÊN]
**Mã số sinh viên:** [MSSV]
**Lớp:** [LỚP]
**Giảng viên hướng dẫn:** [HỌ GIÁO VIÊN HƯỚNG DẪN]

&nbsp;

**TP. HỒ CHÍ MINH, ngày [NGÀY] tháng [THÁNG] năm [NĂM]**

</div>

[[PAGEBREAK]]

# LỜI NÓI ĐẦU

Dữ liệu của một trường đại học thường nằm rải rác trong nhiều hệ thống được xây dựng ở những thời điểm khác nhau: phần mềm quản lý sinh viên, hệ thống thanh toán học phí, phần mềm thư viện và các công cụ hành chính. Mỗi hệ thống vận hành tốt trong phạm vi của mình, nhưng khi cần một báo cáo tổng hợp — chẳng hạn tỷ lệ sinh viên đã hoàn tất học phí theo học kỳ — dữ liệu lại không khớp hoặc không ghép được. Đây là bài toán mà quy trình ETL (Extract — Transform — Load) được thiết kế để giải quyết.

Báo cáo trình bày quá trình xây dựng một quy trình ETL cho hai nguồn dữ liệu: danh sách sinh viên dạng tệp CSV và giao dịch thanh toán trong MySQL. Quy trình được thiết kế để chạy lặp lại an toàn, ghi nhận đầy đủ lịch sử xử lý, cô lập dữ liệu lỗi thay vì làm hỏng kho dữ liệu, và lưu lịch sử thay đổi hồ sơ sinh viên theo SCD Type 2.

Nội dung gồm bảy chương: tổng quan, cơ sở lý thuyết, phân tích và thiết kế, triển khai, kiểm thử và kết quả, so sánh với các công cụ ETL hiện có, kết luận và hướng phát triển. Toàn bộ số liệu ở Chương 5 được lấy từ các lần chạy thực tế trên phiên bản mã nguồn đi kèm báo cáo, trên các lược đồ tách biệt với dữ liệu dùng chung; báo cáo không dùng số liệu ước lượng cho kết quả kiểm thử.

# LỜI CẢM ƠN

Em xin chân thành cảm ơn [HỌ GIÁO VIÊN HƯỚNG DẪN] đã hướng dẫn và góp ý, đặc biệt về cách xử lý tính lặp lại của quy trình và cách kiểm chứng dữ liệu sau khi nạp. Em cũng cảm ơn quý thầy cô Khoa [TÊN KHOA] đã tạo điều kiện về tài liệu và môi trường thực hành, cùng các bạn lớp [LỚP] đã trao đổi và kiểm tra chéo kết quả. Do thời gian và kinh nghiệm còn hạn chế, báo cáo khó tránh khỏi thiếu sót; em mong nhận được nhận xét của thầy cô.

# PHÂN CÔNG CÔNG VIỆC

Ba thành viên chia việc theo ba tầng của quy trình ETL, mỗi tầng do một người chịu trách nhiệm chính và bàn giao kèm kiểm thử. Ranh giới giữa ba phần được chốt bằng hợp đồng dữ liệu trong `etl/models.py` và `docs/contracts.md`, nhờ đó mỗi người làm việc song song trên nhánh riêng. Trước khi hợp nhất vào `dev`, mỗi thay đổi phải qua bộ kiểm thử tự động và được một thành viên khác đọc lại.

| STT | Họ và tên | MSSV | Vai trò | Phần việc chính | Sản phẩm bàn giao | Tỷ lệ |
|---|---|---|---|---|---|---|
| 1 | Phạm Tiến Đạt | [MSSV] | Nhóm trưởng — Trích xuất nguồn (A) | Điều phối chung; hợp đồng dữ liệu (`etl/models.py`, `docs/contracts.md`); trích xuất CSV/MySQL; landing; mã hoá; ổn định nạp lại | `etl/extract.py`, `etl/csv_utils.py`, `docs/contracts.md`, lịch sử merge | 30% |
| 2 | Phan Hải Đức | [MSSV] | Biến đổi và chất lượng dữ liệu (B) | Chuẩn hoá; quy tắc kiểm tra; đối chiếu DQ; phân loại reject `etl_reject`; scorecard; kiểm thử biến đổi | `etl/transform.py`, `etl/rules.py`, `etl/dq.py`, `tests/test_transform.py`, `tests/test_dq.py` | 35% |
| 3 | Nguyễn Tùng Dương | [MSSV] | Nạp và điều phối (C) | Nạp SCD Type 2; điều phối pipeline; batch audit; verify; doctor; khoá và thử lại; lưu trữ vòng đời; kịch bản nghiệm thu | `etl/load.py`, `etl/pipeline.py`, `etl/verify.py`, `etl/doctor.py`, `scripts/acceptance.py` | 35% |

*Ghi chú: MSSV và lớp sẽ được điền sau.*

[[PAGEBREAK]]

# MỤC LỤC

[[TOC]]

# DANH MỤC TỪ VIẾT TẮT

| Từ viết tắt | Tiếng Anh | Tiếng Việt |
|---|---|---|
| API | Application Programming Interface | Giao diện lập trình ứng dụng |
| CDC | Change Data Capture | Thu thập thay đổi dữ liệu |
| CLI | Command Line Interface | Giao diện dòng lệnh |
| CSV | Comma-Separated Values | Tệp giá trị phân cách bằng dấu phẩy |
| DDL | Data Definition Language | Ngôn ngữ định nghĩa dữ liệu |
| DQ | Data Quality | Chất lượng dữ liệu |
| DW | Data Warehouse | Kho dữ liệu |
| ETL | Extract — Transform — Load | Trích xuất — Biến đổi — Nạp |
| ELT | Extract — Load — Transform | Trích xuất — Nạp — Biến đổi |
| ERD | Entity Relationship Diagram | Sơ đồ thực thể — liên kết |
| FK | Foreign Key | Khóa ngoại |
| OLAP | Online Analytical Processing | Xử lý phân tích trực tuyến |
| OLTP | Online Transaction Processing | Xử lý giao dịch trực tuyến |
| PK | Primary Key | Khóa chính |
| SCD | Slowly Changing Dimension | Chiều thay đổi chậm |
| SHA | Secure Hash Algorithm | Thuật toán băm an toàn |
| SK | Surrogate Key | Khóa thay thế |
| SQL | Structured Query Language | Ngôn ngữ truy vấn có cấu trúc |

# DANH MỤC BẢNG

[[TOT]]

# DANH MỤC HÌNH

[[TOF]]

[[PAGEBREAK]]

# Chương 1. TỔNG QUAN

## 1.1. Bối cảnh và bài toán

Các hệ thống giao dịch được tối ưu cho việc ghi nhận từng nghiệp vụ nhỏ và giữ dữ liệu ở dạng chuẩn hóa cao, không được thiết kế cho báo cáo phân tích. Khoảng cách này tạo ra ba vấn đề. Thứ nhất, cùng một sinh viên có thể xuất hiện với định danh khác nhau ở các nguồn, ví dụ `SV001`, `sv-001` và `1`. Thứ hai, dữ liệu nguồn chứa lỗi nhập liệu: ngày sai định dạng, số tiền có dấu phân cách, email không hợp lệ, bản ghi trùng. Thứ ba, quy trình có thể phải chạy lại do sự cố; nếu không có cơ chế bảo vệ, dữ liệu sẽ bị nhân đôi hoặc ghi đè sai.

Bài toán đặt ra bốn yêu cầu: đồng bộ hai nguồn khác định dạng; chuẩn hóa theo quy tắc thống nhất; bảo đảm chạy lại cho cùng kết quả; và lưu được lịch sử thay đổi để trả lời câu hỏi "tại thời điểm giao dịch, sinh viên này thuộc lớp nào". Ngoài ra, quy trình phải chạy được trên máy cá nhân với Docker, có lệnh kiểm tra môi trường, có kiểm chứng sau nạp và có bộ kiểm thử tự động đủ tin cậy để bàn giao.

## 1.2. Hai nguồn dữ liệu

Nguồn sinh viên là tệp `sinh_vien.csv` gồm 60 dòng dữ liệu và một dòng tiêu đề (Bảng 1.1). Dữ liệu được tạo có chủ đích chứa lỗi thường gặp: mã sai định dạng, họ tên rỗng, ngày sinh không hợp lệ hoặc ở tương lai, email sai, dòng trùng lặp và khoảng trắng thừa.

**Bảng 1.1: Cấu trúc tệp nguồn sinh viên**

| Cột | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `ma_sv` | Chuỗi | Có | Mã sinh viên, dạng chuẩn `SV` + ba chữ số |
| `ho_ten` | Chuỗi | Có | Họ tên đầy đủ, tối đa 100 ký tự |
| `ngay_sinh` | Ngày | Có | Ngày sinh, không được ở tương lai |
| `email` | Chuỗi | Không | Email, có thể rỗng hoặc sai định dạng |
| `lop` | Chuỗi | Không | Lớp hành chính, tối đa 20 ký tự |
| `khoa` | Chuỗi | Không | Khoa, tối đa 100 ký tự |
| `updated_at` | Ngày giờ | Có | Thời điểm cập nhật ở hệ thống nguồn |

Nguồn thanh toán là bảng `thanh_toan` trong MySQL, cũng gồm 60 dòng (Bảng 1.2). Nguồn này có kiểu dữ liệu do hệ quản trị kiểm soát nhưng vẫn chứa lỗi nghiệp vụ: số tiền bằng 0 hoặc âm, mã sinh viên không tồn tại, học kỳ sai định dạng, trạng thái ngoài tập cho phép.

**Bảng 1.2: Cấu trúc bảng nguồn thanh toán**

| Cột | Kiểu | Bắt buộc | Mô tả |
|---|---|---|---|
| `ma_giao_dich` | Chuỗi | Có | Mã giao dịch, dạng chuẩn `GD` + sáu chữ số |
| `ma_sv` | Chuỗi | Có | Mã sinh viên thực hiện giao dịch |
| `so_tien` | Số nguyên | Có | Số tiền, lớn hơn 0 và không quá 1 tỷ |
| `ngay_thanh_toan` | Ngày | Có | Ngày thanh toán, không được ở tương lai |
| `hoc_ky` | Chuỗi | Có | Học kỳ, dạng `YYYY-HK1` hoặc `YYYY-HK2` |
| `trang_thai` | Chuỗi | Có | Một trong `SUCCESS`, `PENDING`, `FAILED` |
| `updated_at` | Ngày giờ | Có | Thời điểm cập nhật ở hệ thống nguồn |

## 1.3. Mục tiêu

**Mục tiêu kỹ thuật:** xây dựng quy trình chạy bằng một lệnh với cấu hình YAML và biến môi trường; trích xuất từ CSV và MySQL vào landing và staging; biến đổi theo hợp đồng dữ liệu, sinh bản ghi chuẩn và bản ghi lỗi kèm mã lý do; nạp vào mô hình hình sao với SCD Type 2 cho chiều sinh viên; bảo đảm tính lặp lại; ghi nhật ký batch, artifact và điểm chất lượng; cung cấp lệnh kiểm tra môi trường, kiểm chứng, truy vết và dọn dẹp.

**Mục tiêu kiểm chứng:** có bộ kiểm thử phân biệt thuần và tích hợp; có kịch bản nghiệm thu đầu-cuối T01–T16 trên lược đồ tách biệt; có số liệu đo thực tế về thời gian, số dòng và hiệu năng.

## 1.4. Phạm vi

**Trong phạm vi:** hai nguồn dữ liệu; bảy bảng đích gồm hai staging, hai bảng kho và ba bảng vận hành; xử lý theo lô; trích xuất tăng dần theo watermark; SCD2 cho `dim_sinh_vien`; năm chiều chất lượng với ngưỡng cấu hình; kiểm chứng sau nạp, khóa tương tranh, thử lại và dọn dẹp; kiểm thử tự động và kịch bản nghiệm thu.

**Ngoài phạm vi:** giao diện người dùng; triển khai cloud hoặc phân tán; dữ liệu phi cấu trúc; CDC theo binlog; mô hình OLAP và dashboard; xóa cứng ở nguồn; mã hóa dữ liệu nhạy cảm.

## 1.5. Phương pháp và bố cục

Đề tài thực hiện theo bốn bước: chốt hợp đồng dữ liệu trong `docs/contracts.md` trước khi viết mã; thiết kế mô hình hình sao và luồng ba tầng; triển khai theo module và kiểm thử song song; đo lường trên hệ thống thật với lược đồ tách biệt.

Báo cáo gồm bảy chương: Chương 1 tổng quan; Chương 2 cơ sở lý thuyết; Chương 3 phân tích và thiết kế; Chương 4 triển khai; Chương 5 kiểm thử và kết quả; Chương 6 so sánh với công cụ ETL; Chương 7 kết luận và hướng phát triển. Phụ lục A hướng dẫn chạy, Phụ lục B bảng mã lỗi, Phụ lục C chi tiết nghiệm thu.

# Chương 2. CƠ SỞ LÝ THUYẾT

## 2.1. ETL và ELT

ETL gồm ba giai đoạn: Extract đọc dữ liệu nguồn, Transform làm sạch và chuẩn hóa, Load ghi vào mô hình đích. ELT đảo thứ tự hai giai đoạn sau: nạp thô vào đích trước rồi biến đổi bằng ngôn ngữ của đích. ELT phổ biến khi kho dữ liệu đám mây tách biệt lưu trữ và tính toán, khiến chi phí biến đổi tại chỗ thấp hơn chi phí di chuyển dữ liệu.

Hai cách khác nhau ở điểm kiểm soát: ETL chặn dữ liệu sai trước khi vào kho; ELT cho dữ liệu thô vào kho rồi kiểm tra sau. Đề tài chọn ETL vì đích là MySQL, yêu cầu "không làm hỏng kho khi nguồn lỗi" đòi hỏi chặn trước, và biến đổi ở tầng ứng dụng dễ kiểm thử bằng Python.

## 2.2. Kho dữ liệu, data mart và mô hình hình sao

Kho dữ liệu là nơi lưu trữ dữ liệu tích hợp từ nhiều nguồn, được tổ chức cho phân tích và không thay đổi sau khi nạp. Data mart là một phần của kho, phục vụ một chủ đề hoặc nhóm người dùng. Mô hình hình sao đặt bảng sự kiện chứa phép đo và khóa ngoại ở trung tâm, xung quanh là các bảng chiều mô tả ngữ cảnh. Mô hình này truy vấn đơn giản, ít phép nối, nhưng dư thừa dữ liệu mô tả và cần cơ chế quản lý phiên bản khi thuộc tính chiều thay đổi.

Trong đề tài, hai bảng phân tích — `dim_sinh_vien` và `fact_thanh_toan` — tạo thành một data mart nhỏ theo chủ đề sinh viên và học phí.

## 2.3. Khóa nghiệp vụ và khóa thay thế

Khóa nghiệp vụ là định danh theo cách người dùng hiểu, ví dụ `SV001`. Khóa thay thế là định danh do kho dữ liệu sinh ra, thường là số nguyên tự tăng. Tách hai loại khóa giúp kho ổn định khi nguồn đổi cách đánh mã, phép nối nhanh hơn, và quan trọng nhất với SCD2: một khóa nghiệp vụ tương ứng nhiều khóa thay thế, mỗi khóa đại diện một phiên bản theo thời gian.

Trong đề tài, `dim_sinh_vien` có khóa chính `student_sk` và ràng buộc duy nhất `(ma_sv, version)`; `fact_thanh_toan` có khóa ngoại `student_sk`.

## 2.4. Làm sạch, chuẩn hóa và khử trùng lặp

Có ba cách xử lý giá trị lỗi: sửa nếu suy ra được, thay bằng mặc định, hoặc loại bỏ. Đề tài chọn "loại bỏ và ghi nhận" cho trường bắt buộc, "sửa có kiểm soát" cho trường có quy tắc rõ ràng. Ví dụ `sv-001` được chuẩn hóa thành `SV001`; mã `XX1` bị loại với `INVALID_STUDENT_ID`; email sai định dạng giữ dòng nhưng đặt NULL và ghi cảnh báo `INVALID_EMAIL`.

Chuẩn hóa nghiệp vụ gồm: cắt khoảng trắng, gộp khoảng trắng liên tiếp, chữ hoa cho mã, chữ thường cho email, thống nhất định dạng ngày, bỏ dấu phân cách trong số tiền. Các quy tắc này nằm trong `docs/mapping.md`, `etl/rules.py` và `etl/transform.py`.

Khử trùng lặp thực hiện ba bước: gom theo khóa nghiệp vụ đã chuẩn hóa; sắp xếp theo `source_updated_at` giảm dần, dùng `row_no` làm tiêu chí phụ; giữ bản ghi đầu và ghi các bản còn lại với mã `DUPLICATE`. Cách này bảo đảm kết quả không phụ thuộc thứ tự đọc tệp.

## 2.5. Năm chiều chất lượng dữ liệu

Đề tài dùng năm chiều tính trực tiếp từ dữ liệu và bảng reject:

- **Độ đầy đủ:** `1 − ô rỗng / (3 × số sinh viên hợp lệ)`, tính trên ba trường tùy chọn `email`, `lop`, `khoa`.
- **Độ hợp lệ:** `số bản ghi hợp lệ / tổng đầu vào`.
- **Tính duy nhất:** `1 − số DUPLICATE / tổng đầu vào`.
- **Tính nhất quán:** `1 − số ORPHAN_STUDENT / tổng đầu vào`.
- **Tính kịp thời:** `1 − số FUTURE_DATE / tổng đầu vào`.

Ngoài ra còn theo dõi số dòng trích xuất, số dòng nạp, số reject theo mã, thời gian từng giai đoạn và thông lượng nạp để chẩn đoán.

## 2.6. Slowly Changing Dimension

SCD Type 1 ghi đè giá trị cũ, đơn giản nhưng mất lịch sử. SCD Type 2 thêm dòng mới cho mỗi thay đổi, đánh dấu khoảng hiệu lực bằng `valid_from`, `valid_to`, `is_current` và `version`; dòng cũ được đóng, dòng mới được mở. SCD Type 3 thêm cột lưu giá trị trước, chỉ giữ được một mức lịch sử.

Đề tài chọn SCD2 cho `dim_sinh_vien` vì báo cáo học phí theo học kỳ cần dữ liệu tại thời điểm giao dịch. Khoảng hiệu lực dùng dạng nửa mở: một phiên bản có hiệu lực tại `t` khi `valid_from <= t < valid_to`. Dạng này tránh chồng lấn tại biên: nếu bản cũ đóng tại `T` và bản mới mở tại `T`, thời điểm `T` thuộc về bản mới duy nhất. Ràng buộc "mỗi khóa nghiệp vụ có tối đa một phiên bản đang mở" được bảo đảm bằng logic nạp và kiểm thử.

## 2.7. Tính lặp lại và watermark

Một thao tác là idempotent nếu chạy nhiều lần cho cùng kết quả như chạy một lần. Trong ETL, điều này quan trọng vì batch có thể thất bại giữa chừng, lịch chạy có thể kích hoạt trùng, và người vận hành có thể chạy lại để kiểm tra. Đề tài đạt tính lặp lại bằng ràng buộc duy nhất trên khóa nghiệp vụ, upsert thay vì xóa toàn bộ, và so sánh `source_updated_at` để bỏ qua bản ghi cũ với mã `STALE_RECORD`.

Watermark là mốc dữ liệu đã xử lý thành công, thường là `updated_at` lớn nhất của lần chạy trước. Watermark đúng cần ba điều kiện: chỉ cập nhật sau khi batch thành công; đơn điệu không giảm; có cửa sổ chồng lấn để bắt bản ghi đến muộn. Đề tài lưu watermark theo từng nguồn trong `etl_watermark`, đọc với `watermark − overlap`, ghi bằng `GREATEST` trong cùng giao dịch với việc đánh dấu batch thành công.

## 2.8. Kiểm toán batch, giao dịch và khóa tương tranh

Kiểm toán batch ghi lại mỗi lần chạy: thời điểm, chế độ, số dòng đọc, nạp, loại và kết thúc, phục vụ chẩn đoán, nghiệm thu và báo cáo chất lượng. Đề tài dùng `etl_batch` với trạng thái `RUNNING`, `SUCCESS`, `FAILED`; mỗi batch có thư mục artifact riêng chứa landing, báo cáo chất lượng, reject, bộ đếm và nhật ký.

Giao dịch bảo vệ kho khỏi trạng thái nửa vời. Đề tài nạp chiều và sự kiện trong cùng một giao dịch, nhưng ghi batch và reject bằng kết nối tự cam kết riêng để thông tin lỗi tồn tại kể cả khi giao dịch nạp thất bại.

Khi hai tiến trình chạy đồng thời, chúng có thể cùng đọc một watermark và tạo kết quả sai. Đề tài dùng khóa tư vấn MySQL (`GET_LOCK`/`RELEASE_LOCK`), gắn với phiên kết nối và tự giải phóng khi phiên kết thúc. Lỗi tạm thời được thử lại có chọn lọc: chỉ các mã `1205`, `1213`, `2006`, `2013`, với thời gian chờ tăng theo cấp số nhân và có nhiễu ngẫu nhiên.



# Chương 3. PHÂN TÍCH VÀ THIẾT KẾ

## 3.1. Yêu cầu chức năng

**Bảng 3.1: Yêu cầu chức năng**

| Mã | Yêu cầu | Tiêu chí chấp nhận |
|---|---|---|
| F01 | Trích xuất sinh viên từ CSV | Đọc đủ 60 dòng mẫu, kiểm tra tiêu đề, giữ dòng lỗi cho bước biến đổi |
| F02 | Trích xuất thanh toán từ MySQL | Đọc bảng nguồn, hỗ trợ chế độ đầy đủ và tăng dần |
| F03 | Lưu dữ liệu thô vào landing | Bản sao bất biến kèm mã băm SHA-256 |
| F04 | Nạp dữ liệu thô vào staging | Mỗi dòng nguồn một dòng staging, có `batch_id` và `row_no` |
| F05 | Chuẩn hóa và kiểm tra | Sinh bản ghi chuẩn hoặc reject kèm mã lỗi |
| F06 | Khử trùng lặp | Giữ bản mới nhất, ghi bản còn lại với `DUPLICATE` |
| F07 | Nạp chiều theo SCD2 | Tạo phiên bản mới khi thuộc tính đổi, đóng bản cũ |
| F08 | Nạp bảng sự kiện | Tham chiếu đúng phiên bản chiều theo ngày giao dịch |
| F09 | Bảo đảm tính lặp lại | Chạy lại không tăng số dòng chiều và sự kiện |
| F10 | Ghi nhật ký batch | Mỗi lần chạy một dòng `etl_batch` với trạng thái và bộ đếm |
| F11 | Ghi nhận reject | Lưu `etl_reject` và `rejects.csv`, tồn tại cả khi batch lỗi |
| F12 | Tính điểm chất lượng | `dq_report.json` với năm chiều và chi tiết theo mã |
| F13 | Kiểm chứng sau nạp | Kiểm tra mồ côi, đối soát số dòng, khóa trùng, checksum |
| F14 | Trích xuất tăng dần | Đọc theo watermark, có cửa sổ chồng lấn, cập nhật đơn điệu |
| F15 | Kiểm tra môi trường | Bảy kiểm tra về cấu hình, kết nối, lược đồ, quyền, dung lượng |
| F16 | Truy vết | Tra cứu sinh viên hoặc giao dịch qua các tầng |
| F17 | Dọn dẹp | Giữ N batch gần nhất, bảo vệ batch đang chạy, mặc định chạy thử |
| F18 | Khóa tương tranh | Từ chối batch chồng lấn và ghi nhận thất bại |

## 3.2. Yêu cầu phi chức năng

**Bảng 3.2: Yêu cầu phi chức năng**

| Mã | Yêu cầu | Tiêu chí chấp nhận |
|---|---|---|
| N01 | Cấu hình tập trung | Tham số đọc từ YAML và biến môi trường |
| N02 | Không lộ thông tin nhạy cảm | Mật khẩu không xuất hiện trong log, doctor hoặc thông điệp lỗi |
| N03 | Thời gian hợp lý | Batch 120 dòng dưới 5 giây trên máy tham chiếu |
| N04 | Khả năng chẩn đoán | Mỗi lỗi có mã, thông điệp và ngữ cảnh dòng hoặc batch |
| N05 | Khả năng kiểm thử | Kiểm thử thuần không cần DB; tích hợp chạy trên lược đồ tách biệt |
| N06 | An toàn dữ liệu dùng chung | Từ chối chạy trên lược đồ không được đánh dấu tách biệt |
| N07 | Tính tái lập | Cùng dữ liệu và cấu hình cho cùng kết quả |
| N08 | Mở rộng theo chiều dọc | Nạp theo lô nhỏ, không giữ toàn bộ dữ liệu trong bộ nhớ |

## 3.3. Kiến trúc tổng thể

Quy trình gồm ba tầng dữ liệu và một tầng điều khiển.

**Tầng landing** lưu bản sao nguyên trạng dữ liệu nguồn trong thư mục `run_<batch_id>`, kèm mã băm để phát hiện thay đổi. Tầng này không biến đổi dữ liệu; mục đích là bảo đảm khả năng tái lập và đối chiếu.

**Tầng staging** gồm `stg_sinh_vien` và `stg_thanh_toan`, lưu dữ liệu thô kèm `batch_id`, `row_no`, `created_at` và các cột `*_raw`; riêng `stg_sinh_vien` có thêm `raw_line`, `stg_thanh_toan` có thêm `raw_json`. Staging là cầu nối giữa tệp và kho dữ liệu.

**Tầng warehouse** gồm `dim_sinh_vien` và `fact_thanh_toan`, là tầng duy nhất phục vụ truy vấn phân tích. Dữ liệu đã được chuẩn hóa, khử trùng lặp và gán khóa thay thế.

**Tầng điều khiển** gồm `etl_batch`, `etl_reject`, `etl_watermark` và các module Python.

**Hình 3.1: Kiến trúc ba tầng của quy trình ETL**

![Hình 3.1: Kiến trúc ba tầng của quy trình ETL](figures/fig-3-1.png)

Một batch chạy theo thứ tự: nạp cấu hình; lấy khóa tương tranh; tạo batch `RUNNING` và thư mục artifact; đọc watermark nếu chạy tăng dần; trích xuất hai nguồn vào landing và staging; biến đổi sinh viên; thu thập mã sinh viên đã biết; biến đổi thanh toán; ghi reject; tính điểm chất lượng và áp ngưỡng; nạp chiều và sự kiện trong một giao dịch; đọc lại stale; ghi artifact; kiểm chứng nếu bật; đánh dấu `SUCCESS` và cập nhật watermark; giải phóng khóa.

Hai điểm đáng chú ý: reject được ghi trước khi nạp nên khi nạp lỗi vẫn có dữ liệu chẩn đoán; watermark chỉ cập nhật ở bước cuối nên batch lỗi không làm mất dữ liệu chưa xử lý.

## 3.4. Mô hình dữ liệu

### 3.4.1. Sơ đồ thực thể — liên kết

**Hình 3.2: Sơ đồ thực thể — liên kết rút gọn**

![Hình 3.2: Sơ đồ thực thể — liên kết rút gọn](figures/fig-3-2.png)

Quan hệ chính: `fact_thanh_toan.student_sk` tham chiếu `dim_sinh_vien.student_sk`, bảo đảm không có sự kiện mồ côi. `dim_sinh_vien` có ràng buộc duy nhất `(ma_sv, version)` và chỉ mục `(ma_sv, is_current)` để tra cứu nhanh phiên bản đang mở; quy trình nạp bảo đảm mỗi `ma_sv` chỉ có một phiên bản mở bằng cách đóng phiên bản cũ trước khi chèn phiên bản mới. `etl_reject.batch_id` có khóa ngoại `fk_reject_batch` tham chiếu `etl_batch.batch_id` với `ON DELETE CASCADE`, nên reject luôn gắn với một batch và được dọn theo batch khi batch bị xóa; reject vẫn ghi được ngay cả khi batch lỗi vì dòng batch đã tồn tại từ đầu lần chạy. `etl_watermark` không đặt khóa ngoại cho `last_batch_id`, nên watermark vẫn giữ được mốc cũ kể cả khi batch tương ứng đã bị xóa.

### 3.4.2. Bảng chiều sinh viên

**Bảng 3.3: Cấu trúc bảng `dim_sinh_vien`**

| Cột | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| `student_sk` | BIGINT | PK, tự tăng | Khóa thay thế |
| `ma_sv` | VARCHAR(10) | NOT NULL | Mã sinh viên, khóa nghiệp vụ |
| `ho_ten` | VARCHAR(100) | NOT NULL | Họ tên |
| `ngay_sinh` | DATE | NOT NULL | Ngày sinh |
| `email` | VARCHAR(100) | NULL | Email đã chuẩn hóa |
| `lop` | VARCHAR(20) | NULL | Lớp |
| `khoa` | VARCHAR(100) | NULL | Khoa |
| `source_updated_at` | DATETIME | NULL | Thời điểm cập nhật ở nguồn |
| `valid_from` | DATETIME(6) | NOT NULL | Bắt đầu hiệu lực |
| `valid_to` | DATETIME(6) | NULL | Kết thúc hiệu lực; NULL là đang mở |
| `is_current` | TINYINT(1) | NOT NULL, mặc định 1 | Cờ phiên bản đang mở |
| `version` | INT | NOT NULL, mặc định 1 | Số phiên bản theo khóa nghiệp vụ |
| `etl_batch_id` | CHAR(36) | NOT NULL | Batch tạo hoặc cập nhật phiên bản |
| `updated_at` | DATETIME | NOT NULL, tự cập nhật | Thời điểm cập nhật bản ghi |

Ràng buộc bổ sung: `UNIQUE (ma_sv, version)`; chỉ mục `(ma_sv, is_current)`; `CHECK (version >= 1)`; `CHECK (is_current IN (0, 1))`; `CHECK (is_current = 0 OR valid_to IS NULL)`. Dùng `DATETIME(6)` thay vì `DATETIME` để hai phiên bản liên tiếp trong cùng một giây vẫn phân biệt được và tránh việc `valid_to` của bản cũ bị làm tròn bằng `valid_from` của bản mới.

### 3.4.3. Bảng sự kiện thanh toán

**Bảng 3.4: Cấu trúc bảng `fact_thanh_toan`**

| Cột | Kiểu | Ràng buộc | Mô tả |
|---|---|---|---|
| `payment_sk` | BIGINT | PK, tự tăng | Khóa thay thế |
| `ma_giao_dich` | VARCHAR(20) | NOT NULL, UNIQUE | Mã giao dịch, khóa nghiệp vụ |
| `student_sk` | BIGINT | NOT NULL, FK | Tham chiếu phiên bản chiều |
| `so_tien` | BIGINT | NOT NULL | Số tiền |
| `ngay_thanh_toan` | DATE | NOT NULL | Ngày giao dịch |
| `hoc_ky` | VARCHAR(10) | NOT NULL | Học kỳ |
| `trang_thai` | VARCHAR(20) | NOT NULL | Trạng thái giao dịch |
| `source_updated_at` | DATETIME | NULL | Thời điểm cập nhật ở nguồn |
| `etl_batch_id` | CHAR(36) | NOT NULL | Batch đã nạp |
| `created_at` | DATETIME | NOT NULL, mặc định thời điểm hiện tại | Thời điểm tạo bản ghi |

`UNIQUE (ma_giao_dich)` là cơ chế chính bảo đảm tính lặp lại cho bảng sự kiện. Khóa ngoại `fk_fact_tt_student` bảo đảm `student_sk` luôn trỏ tới một phiên bản chiều tồn tại; hai ràng buộc `CHECK (so_tien > 0)` và `CHECK (trang_thai IN ('SUCCESS', 'PENDING', 'FAILED'))` chặn số tiền không dương và trạng thái ngoài tập cho phép.

### 3.4.4. Bảng vận hành

`etl_batch` lưu `batch_id`, `run_mode` (`FULL`, `DRY_RUN`, `INCREMENTAL`), `status` (`RUNNING`, `SUCCESS`, `FAILED`), `source_file_hash`, thời điểm bắt đầu và kết thúc, các bộ đếm `extracted`, `valid`, `rejected`, `inserted`, `updated`, `skipped` và `error_message`.

`etl_reject` lưu `reject_id`, `batch_id`, `source`, `row_no`, `raw_record`, `rule_code`, `reason`, `disposition` và `created_at`. `etl_watermark` lưu `source_name`, `watermark_at`, `last_batch_id` và `updated_at`, mỗi nguồn một dòng.

### 3.4.5. Vì sao chọn mô hình này

Ba phương án đã được cân nhắc. Phương án một bảng phẳng đơn giản nhưng lặp thông tin sinh viên và không hỗ trợ SCD2. Phương án hình sao với SCD1 gọn nhưng mất lịch sử, khiến báo cáo cũ bị tính lại theo lớp mới. Phương án hình sao với SCD2 phức tạp hơn nhưng trả lời được câu hỏi lịch sử, nên được chọn. Chi phí được kiểm soát bằng cách đặt điều kiện thời gian trong một hàm duy nhất, thêm chỉ mục phù hợp và giữ bảng sự kiện chỉ tham chiếu khóa thay thế.

## 3.5. Ánh xạ nguồn — đích

**Bảng 3.5: Ánh xạ `stg_sinh_vien` sang `dim_sinh_vien`**

| Trường nguồn | Trường đích | Quy tắc | Khi lỗi |
|---|---|---|---|
| `ma_sv_raw` | `ma_sv` | Trim, chữ hoa, bỏ `-`, `_`; nếu chỉ có số thì thêm `SV` và pad ba chữ số | `MISSING_REQUIRED_FIELD`, `INVALID_STUDENT_ID` |
| `ho_ten_raw` | `ho_ten` | Trim, gộp khoảng trắng, tối đa 100 ký tự | `MISSING_REQUIRED_FIELD`, `INVALID_VALUE` |
| `ngay_sinh_raw` | `ngay_sinh` | Parse ba định dạng, không ở tương lai | `INVALID_DATE`, `FUTURE_DATE` |
| `email_raw` | `email` | Trim, chữ thường, kiểm tra định dạng; sai thì NULL và cảnh báo | `INVALID_EMAIL` |
| `lop_raw` | `lop` | Trim, gộp khoảng trắng, tối đa 20 ký tự | `INVALID_VALUE` |
| `khoa_raw` | `khoa` | Trim, gộp khoảng trắng, tối đa 100 ký tự | `INVALID_VALUE` |
| `updated_at_raw` | `source_updated_at` | Parse ngày giờ; chỉ có ngày thì 00:00:00 | `INVALID_DATE` |

**Bảng 3.6: Ánh xạ `stg_thanh_toan` sang `fact_thanh_toan`**

| Trường nguồn | Trường đích | Quy tắc | Khi lỗi |
|---|---|---|---|
| `ma_giao_dich_raw` | `ma_giao_dich` | Trim, chữ hoa, bỏ `-`, `_`; nếu chỉ có số thì thêm `GD` và pad sáu chữ số | `MISSING_REQUIRED_FIELD`, `INVALID_PAYMENT_ID` |
| `ma_sv_raw` | `ma_sv` | Như mã sinh viên | `INVALID_STUDENT_ID`, `ORPHAN_STUDENT` |
| `so_tien_raw` | `so_tien` | Bỏ `.`, `,`, khoảng trắng; chỉ chữ số; `0 < x <= 1.000.000.000` | `INVALID_AMOUNT` |
| `ngay_thanh_toan_raw` | `ngay_thanh_toan` | Parse ba định dạng, không ở tương lai | `INVALID_DATE`, `FUTURE_DATE` |
| `hoc_ky_raw` | `hoc_ky` | Nhận `HK1-2025` hoặc `2025-HK1`, chuẩn hóa `YYYY-HK#` | `INVALID_SEMESTER` |
| `trang_thai_raw` | `trang_thai` | Chữ hoa; chỉ `SUCCESS`, `PENDING`, `FAILED` | `INVALID_STATUS` |
| `updated_at_raw` | `source_updated_at` | Như sinh viên | `INVALID_DATE` |

Thứ tự kiểm tra thanh toán có ý nghĩa: mã sinh viên được kiểm tra định dạng trước, sau đó mới kiểm tra tồn tại. Nếu làm ngược lại, mã sai định dạng sẽ bị báo `ORPHAN_STUDENT` thay vì `INVALID_STUDENT_ID`, làm mất thông tin chẩn đoán.

## 3.6. Quy tắc chuẩn hóa

**Nhóm chuỗi:** cắt khoảng trắng, gộp khoảng trắng, loại ký tự điều khiển, giới hạn độ dài; mã chuyển chữ hoa và bỏ ký tự phân cách; email chuyển chữ thường.

**Nhóm ngày:** chấp nhận `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`; giá trị chỉ có ngày hiểu là 00:00:00; ngày không tồn tại bị loại với `INVALID_DATE`; ngày tương lai bị loại với `FUTURE_DATE`.

**Nhóm số:** bỏ dấu phân cách hàng nghìn và khoảng trắng; chỉ chấp nhận chữ số; giá trị phải lớn hơn 0 và không vượt 1 tỷ.

**Nhóm tập giá trị:** học kỳ khớp `^\d{4}-HK[12]$`; trạng thái thuộc `SUCCESS`, `PENDING`, `FAILED`. Giá trị khác bị loại, không tự động ánh xạ sang giá trị gần nhất, vì ánh xạ tự động có thể che giấu lỗi nghiệp vụ.

Chuẩn hóa phải có tính tất định: cùng đầu vào luôn cho cùng đầu ra, không phụ thuộc thời điểm chạy hay thứ tự dòng. Điều này được kiểm chứng bằng kiểm thử đơn vị và bằng so sánh kết quả hai lần chạy.

## 3.7. Bảng mã lỗi

**Bảng 3.7: Bảng mã lỗi rút gọn**

| Mã | Mức | Điều kiện | Hành động |
|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | Thiếu trường bắt buộc | Loại dòng |
| `INVALID_STUDENT_ID` | Reject | Mã sinh viên sai định dạng | Loại dòng |
| `INVALID_PAYMENT_ID` | Reject | Mã giao dịch sai định dạng | Loại dòng |
| `INVALID_DATE` | Reject | Không parse được hoặc ngày không tồn tại | Loại dòng |
| `FUTURE_DATE` | Reject | Ngày lớn hơn ngày hiện tại | Loại dòng |
| `INVALID_AMOUNT` | Reject | Không phải số, ≤ 0, hoặc > 1 tỷ | Loại dòng |
| `INVALID_SEMESTER` | Reject | Học kỳ sai định dạng | Loại dòng |
| `INVALID_STATUS` | Reject | Trạng thái ngoài tập cho phép | Loại dòng |
| `INVALID_VALUE` | Reject | Chuỗi vượt độ dài hoặc sai định dạng | Loại dòng |
| `DUPLICATE` | Reject | Trùng khóa nghiệp vụ trong batch | Giữ bản mới nhất |
| `STALE_RECORD` | Reject | Bản ghi cũ hơn hoặc bằng bản đã có | Bỏ qua |
| `ORPHAN_STUDENT` | Reject | Thanh toán không có sinh viên tương ứng | Loại dòng |
| `INVALID_CSV_ROW` | Reject | Dòng CSV sai số cột | Loại dòng |
| `INVALID_HEADER` | Fail | Tiêu đề không khớp hợp đồng | Dừng batch |
| `INVALID_SCHEMA` | Fail | Lược đồ nguồn thay đổi ngoài dự kiến | Dừng batch |
| `INVALID_ENCODING` | Fail | Tệp không đọc được theo UTF-8 | Dừng batch |
| `DQ_THRESHOLD_EXCEEDED` | Fail | Điểm dưới ngưỡng và chính sách `fail` | Dừng trước khi nạp |
| `DB_UNAVAILABLE` | Fail | Không kết nối được cơ sở dữ liệu | Dừng batch |
| `UNKNOWN_ERROR` | Fail | Lỗi không phân loại được | Dừng batch |
| `INVALID_EMAIL` | Warning | Email sai định dạng | Giữ dòng, email NULL |

Bảng đầy đủ kèm tầng sở hữu ở Phụ lục B.

## 3.8. Thiết kế batch và tính lặp lại

**Hình 3.3: Vòng đời trạng thái của một batch**

![Hình 3.3: Vòng đời trạng thái của một batch](figures/fig-3-3.png)

Batch bắt đầu ở `RUNNING`, chuyển sang `SUCCESS` khi mọi bước hoàn tất hoặc `FAILED` khi có lỗi không phục hồi. Không có trạng thái trung gian, nhờ đó truy vấn trạng thái đơn giản và không mơ hồ.

Tính lặp lại được bảo vệ ở ba mức. **Mức khóa nghiệp vụ:** mỗi bảng đích có ràng buộc duy nhất trên khóa nghiệp vụ đã chuẩn hóa, nên `sv-001` và `SV001` được coi là cùng một sinh viên. **Mức upsert theo thời điểm nguồn:** nếu bản ghi đến cũ hơn hoặc bằng, bỏ qua và ghi `STALE_RECORD`; nếu mới hơn nhưng thuộc tính không đổi, bỏ qua không ghi reject; nếu mới hơn và thuộc tính đổi, tạo phiên bản SCD2 mới. **Mức không xóa toàn bộ:** quy trình không dùng `TRUNCATE` hay `DELETE` trên bảng đích, nên lần chạy lỗi không làm mất dữ liệu đã nạp.

Ba chế độ chạy: `FULL` đọc toàn bộ nguồn; `INCREMENTAL` đọc phần mới hơn watermark trừ cửa sổ chồng lấn; `DRY_RUN` trích xuất và biến đổi, ghi artifact và reject nhưng không nạp chiều và sự kiện.

## 3.9. Kiểm chứng, kiểm tra môi trường và dọn dẹp

**Kiểm chứng sau nạp** gồm năm kiểm tra độc lập với logic nạp: đếm sự kiện mồ côi; đối soát số dòng sự kiện với số dòng hợp lệ; đếm khóa nghiệp vụ có nhiều hơn một phiên bản mở; so sánh checksum SHA-256 trên `ma_giao_dich`, `ma_sv`, `so_tien` với baseline; kiểm tra mọi `ma_sv` trong sự kiện đều có phiên bản chiều. Năm kiểm tra này chạy trên dữ liệu thật và có thể phát hiện lỗi mà kiểm thử đơn vị bỏ qua.

**Kiểm tra môi trường** gồm bảy mục: cấu hình đủ và đúng kiểu; kết nối MySQL 8.0 trở lên; hai lược đồ tồn tại; bảng và cột cần thiết tồn tại; quyền đọc nguồn và ghi đích; dung lượng đĩa; thư mục artifact ghi được. Kết quả có dạng văn bản và JSON, không in mật khẩu.

**Dọn dẹp** giữ N batch kết thúc gần nhất (mặc định 10), xóa staging và artifact của batch cũ, bảo vệ batch `RUNNING`. Lệnh mặc định chỉ liệt kê; muốn xóa thật phải truyền cờ xác nhận.



# Chương 4. TRIỂN KHAI

## 4.1. Bản đồ module

Mã nguồn được chia thành các module nhỏ, mỗi module một trách nhiệm, cho phép kiểm thử từng phần mà không cần dựng toàn bộ quy trình.

**Bảng 4.1: Bản đồ module**

| Module | Trách nhiệm |
|---|---|
| `etl/config.py` | Đọc YAML, biến môi trường, kiểm tra kiểu |
| `etl/db.py` | Quản lý kết nối MySQL và giao dịch |
| `etl/extract.py` | Đọc CSV và MySQL, ghi landing, nạp staging |
| `etl/csv_utils.py` | Kiểm tra tiêu đề, xử lý BOM, băm tệp |
| `etl/rules.py` | Quy tắc chuẩn hóa trường |
| `etl/transform.py` | Sinh bản ghi chuẩn, khử trùng lặp, reject |
| `etl/load.py` | Nạp chiều SCD2, sự kiện, reject |
| `etl/dq.py` | Tính năm chiều, áp ngưỡng |
| `etl/verify.py` | Kiểm chứng sau nạp |
| `etl/watermark.py` | Đọc, ghi watermark đơn điệu |
| `etl/lock.py` | Khóa tư vấn MySQL |
| `etl/retry.py` | Thử lại lỗi tạm thời |
| `etl/doctor.py` | Kiểm tra môi trường |
| `etl/retention.py` | Dọn batch cũ |
| `etl/trace.py` | Truy vết sinh viên, giao dịch |
| `etl/timing.py` | Đo thời gian giai đoạn |
| `etl/pipeline.py` | Điều phối toàn bộ quy trình |
| `etl/models.py`, `etl/errors.py` | Kiểu dữ liệu và phân loại lỗi |

Tách `rules.py` khỏi `transform.py` cho phép kiểm thử quy tắc mà không cần bản ghi đầy đủ; tách `retry.py` khỏi `db.py` cho phép kiểm thử chính sách thử lại bằng hàm giả.

## 4.2. Giao diện dòng lệnh

Quy trình chạy bằng `python -m etl`. Các lệnh chính:

**Bảng 4.2: Các lệnh CLI**

| Lệnh | Mục đích | Tham số tiêu biểu |
|---|---|---|
| `run` | Chạy một batch ETL | `--config`, `--mode`, `--chaos` |
| `doctor` | Kiểm tra môi trường | `--config`, `--json` |
| `verify` | Kiểm chứng sau nạp | `--batch-id`, `--config` |
| `dq-trend` | Xem điểm chất lượng các batch gần nhất | `--last` |
| `trace` | Truy vết sinh viên hoặc giao dịch | `--ma-sv`, `--ma-giao-dich` |
| `retention` | Dọn batch cũ | `--keep`, `--dry-run` |

Mỗi lệnh trả mã thoát 0 khi thành công và khác 0 khi thất bại, nhờ đó kịch bản nghiệm thu phân biệt được "batch thất bại đúng thiết kế" với "lệnh bị lỗi". Ví dụ:

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl doctor --config config/etl.yaml
```

## 4.3. Cấu hình

Cấu hình đọc từ YAML, sau đó ghi đè bằng biến môi trường. Thứ tự ưu tiên là giá trị mặc định trong mã, giá trị trong YAML, giá trị trong biến môi trường, cho phép cùng một tệp cấu hình chạy trên nhiều môi trường.

**Bảng 4.3: Các nhóm cấu hình chính**

| Nhóm | Khóa tiêu biểu | Mô tả |
|---|---|---|
| Nguồn | `source.csv_path`, `source.host`, `source.database` | Vị trí CSV và kết nối MySQL nguồn |
| Đích | `target.host`, `target.database` | Kết nối kho dữ liệu |
| Batch | `batch.artifact_dir`, `batch.lock_timeout` | Thư mục artifact và thời gian chờ khóa |
| Watermark | `watermark.enabled`, `watermark.overlap_minutes` | Trích xuất tăng dần và cửa sổ chồng lấn |
| Chất lượng | `dq.policy`, `dq.thresholds.*` | Chính sách `warn`/`fail` và ngưỡng từng chiều |
| Thử lại | `retry.max_attempts`, `retry.base_delay` | Số lần thử và thời gian chờ cơ sở |
| Kiểm chứng | `verify.enabled` | Bật kiểm chứng sau nạp |
| Ghi log | `logging.level`, `logging.file` | Mức log và tệp log |

Mật khẩu không đặt trong YAML mà đọc từ `SOURCE_PASSWORD`, `TARGET_PASSWORD` hoặc tệp được trỏ bởi biến môi trường. Lệnh `doctor` kiểm tra sự hiện diện của các biến này mà không in giá trị.

## 4.4. Giao dịch và cuộn lại

Quy trình phân biệt hai loại ghi. **Ghi vận hành** gồm `etl_batch`, `etl_reject` và artifact, dùng kết nối riêng với chế độ tự cam kết để thông tin lỗi tồn tại kể cả khi giao dịch nạp thất bại. **Ghi dữ liệu phân tích** gồm `dim_sinh_vien` và `fact_thanh_toan`, thực hiện trong cùng một giao dịch theo thứ tự chiều trước, sự kiện sau; nếu bảng sự kiện lỗi, chiều cũng bị cuộn lại.

Trong cùng giao dịch, quy trình đóng phiên bản cũ trước rồi mới chèn phiên bản mới. Nếu làm ngược lại, ràng buộc "một phiên bản mở" sẽ bị vi phạm tạm thời và cơ sở dữ liệu có thể từ chối câu lệnh. Trường hợp batch lỗi giữa chừng được kiểm chứng bằng chế độ `mid_load`; kết quả ở Chương 5 cho thấy số dòng chiều và sự kiện không đổi.

## 4.5. Nạp theo lô với `executemany`

Gọi một câu lệnh chèn cho mỗi dòng tạo chi phí lớn: mỗi lần là một vòng trao đổi qua mạng, một lần phân tích câu lệnh và một lần ghi log. Quy trình dùng `executemany` theo lô 1.000 dòng:

```python
_BATCH_SIZE = 1000


def _executemany_chunks(cursor, sql, rows, chunk_size=_BATCH_SIZE):
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start:start + chunk_size]
        cursor.executemany(sql, chunk)
```

Kích thước lô cân nhắc giữa số vòng trao đổi, bộ nhớ và thời gian giữ khóa. Với dữ liệu mẫu 10.000 dòng, lô 1.000 cho thông lượng nạp gần 9.000 dòng/giây (Chương 5). `executemany` không tự chia nhỏ câu lệnh; nếu một lô vi phạm ràng buộc, toàn bộ lô bị từ chối và giao dịch cuộn lại. Với dữ liệu đã qua kiểm tra, trường hợp này là bất thường và cần điều tra.

## 4.6. Thuật toán SCD Type 2

### 4.6.1. Các bước xử lý

Với mỗi sinh viên, thuật toán thực hiện:

1. Chuẩn hóa mã và tìm toàn bộ lịch sử phiên bản của mã đó.
2. Nếu chưa có, chèn phiên bản 1 với `valid_from` bằng `source_updated_at` (hoặc thời điểm nạp nếu nguồn không có), `valid_to = NULL`, `is_current = 1`, `version = 1`.
3. Nếu đã có, so sánh `source_updated_at` với phiên bản đang mở.
4. Nếu thời điểm đến nhỏ hơn hoặc bằng, bỏ qua và ghi `STALE_RECORD`.
5. Nếu mới hơn nhưng thuộc tính không đổi, bỏ qua không ghi reject.
6. Nếu mới hơn và có thuộc tính đổi, đóng phiên bản đang mở bằng `valid_to` là thời điểm chuyển tiếp và `is_current = 0`, sau đó chèn phiên bản mới với `version` tăng một, `valid_from` là thời điểm chuyển tiếp, `valid_to = NULL`, `is_current = 1`.

Thời điểm chuyển tiếp lấy bằng `source_updated_at` của bản ghi đến. Nếu giá trị này nhỏ hơn hoặc bằng `valid_from` của phiên bản đang mở, thuật toán cộng thêm một microsecond để khoảng hiệu lực luôn dương. Trường hợp này xảy ra khi nguồn có hai bản ghi trong cùng một microsecond hoặc khi đồng hồ nguồn bị lùi.

### 4.6.2. Minh họa

Giả sử `SV001` có phiên bản 1 với `valid_from = 2025-01-11 08:00:00`, `valid_to = NULL`, `is_current = 1`. Nguồn cập nhật họ tên tại `2025-07-01 09:00:00`. Sau khi nạp, chiều có hai dòng:

**Bảng 4.4: Kết quả SCD2 sau một lần cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

**Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2**

![Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2](figures/fig-4-1.png)

Đây là kết quả thật của một lần chạy được báo cáo ở Chương 5. `student_sk` của phiên bản mới là 52 vì khóa thay thế là số tự tăng toàn bảng và các sinh viên khác đã được chèn trước đó; khóa thay thế không cần liên tục theo khóa nghiệp vụ, chỉ cần duy nhất.

### 4.6.3. Chọn phiên bản cho bảng sự kiện

Quy trình chọn phiên bản có khoảng hiệu lực chứa ngày giao dịch tại 00:00:00. Nếu không có, chọn phiên bản sớm nhất khi giao dịch xảy ra trước phiên bản đầu tiên, hoặc phiên bản muộn nhất khi giao dịch xảy ra sau phiên bản cuối cùng. Hai trường hợp dự phòng tránh việc giao dịch bị loại chỉ vì chiều chưa có lịch sử đầy đủ.

Dùng ngày giao dịch thay vì thời điểm nạp là quyết định quan trọng: nếu dùng thời điểm nạp, mọi giao dịch cũ sẽ trỏ đến phiên bản mới nhất và làm mất ý nghĩa của SCD2.

## 4.7. Khóa tương tranh và thử lại

Khóa được lấy trước khi tạo batch và giải phóng trong khối `finally`:

```python
class RunLock:
    def __enter__(self):
        self._conn = connect(...)
        with self._conn.cursor() as cur:
            cur.execute("SELECT GET_LOCK(%s, %s)", (self.name, self.timeout))
            acquired = cur.fetchone()[0]
        if acquired != 1:
            raise LockNotAcquired(self.name)
        return self

    def __exit__(self, *exc):
        try:
            with self._conn.cursor() as cur:
                cur.execute("SELECT RELEASE_LOCK(%s)", (self.name,))
        finally:
            self._conn.close()
```

Khóa tư vấn gắn với phiên kết nối; nếu tiến trình bị kill hoặc kết nối đứt, máy chủ tự giải phóng, tránh trạng thái treo như khóa dựa trên bảng. Khi không lấy được khóa, quy trình vẫn ghi một dòng batch `FAILED` bằng kết nối riêng.

Chỉ bốn mã lỗi được thử lại: `1205` (khóa chờ quá hạn), `1213` (deadlock), `2006` và `2013` (mất kết nối). Thời gian chờ:

```text
cap   = min(max_delay, base_delay * 2^(n-1))
delay = ngẫu nhiên trong khoảng [cap/2, cap]
```

Nhiễu ngẫu nhiên tránh nhiều tiến trình cùng thử lại, làm tái diễn deadlock. Số lần thử mặc định là ba; hết lượt thì ném `RetryExhaustedError`. Thử lại không thay thế việc sửa lỗi: nếu batch lỗi vì dữ liệu sai, thử lại chỉ làm chậm thất bại.

## 4.8. Kiểm chứng sau nạp

Lệnh `verify` chạy năm kiểm tra đã mô tả ở Chương 3. Điểm đáng chú ý là checksum: khi nạp, quy trình tính SHA-256 trên chuỗi `ma_giao_dich`, `ma_sv`, `so_tien` của toàn bộ sự kiện thuộc batch và ghi vào `verify_baseline.json`; khi kiểm chứng, tính lại và so sánh. Cách này phát hiện cả thay đổi nhỏ về số tiền hoặc mã giao dịch mà phép đếm số dòng không phát hiện.

Giới hạn của checksum là nó chỉ đúng khi dữ liệu không bị sửa có chủ ý sau khi nạp. Nếu người vận hành sửa trực tiếp bảng sự kiện, checksum báo lệch — hành vi mong muốn, vì kho đã bị thay đổi ngoài quy trình.

## 4.9. Tổ chức kiểm thử

Bộ kiểm thử chia hai nhóm bằng pytest marker. **Kiểm thử thuần** không kết nối cơ sở dữ liệu, kiểm tra quy tắc chuẩn hóa, phân loại lỗi, tính điểm chất lượng, cấu hình, xử lý CSV và các hàm thuần. **Kiểm thử tích hợp** kết nối MySQL, kiểm tra nạp, SCD2, khóa, thử lại, watermark, kiểm chứng và các tình huống lỗi. Trên máy tham chiếu, nhóm thuần mất khoảng 34 giây, nhóm tích hợp khoảng 58 giây.

Kiểm thử tích hợp có thể làm hỏng dữ liệu dùng chung nếu chạy nhầm lược đồ, nên có ba lớp bảo vệ. **Lớp biến môi trường:** mọi kiểm thử truy cập cơ sở dữ liệu yêu cầu `ETL_TEST_ISOLATED=1`. **Lớp khóa cách ly:** bộ kiểm thử lấy khóa tư vấn `thhtck.pytest.isolation` để ngăn hai phiên chạy đồng thời. **Lớp giám sát kết nối:** một fixture thay thế hàm kết nối của `pymysql` để ghi lại mọi kết nối; nếu kiểm thử không được đánh dấu mà vẫn kết nối, fixture báo lỗi ngay. Cơ chế này gọi là "tripwire" vì phát hiện vi phạm thay vì để lọt.

Ngoài ba lớp trên, bộ kiểm thử chụp ảnh dữ liệu của các bảng đích và nguồn trước khi chạy, sau đó khôi phục, bảo đảm mỗi kiểm thử bắt đầu từ trạng thái xác định.

Kịch bản nghiệm thu T01–T16 là lớp kiểm chứng cuối cùng: chạy toàn bộ bộ kiểm thử, hai lần nạp sạch, ba tình huống lỗi, các lệnh truy vết và kiểm tra chất lượng. Kịch bản yêu cầu `ETL_TEST_ISOLATED=1` và từ chối chạy trên lược đồ không được đánh dấu.



# Chương 5. KIỂM THỬ VÀ KẾT QUẢ

## 5.1. Môi trường đo

Số liệu trong chương này được tạo trên máy Windows 11, Python 3.12.7, MySQL 8.0 trong Docker, với mã nguồn của phiên bản đi kèm báo cáo. Hai lược đồ đo là `payment_rpt` và `edu_dw_rpt`, được dựng từ chính các tệp trong `sql/` và không liên quan đến lược đồ dùng chung `payment_db`, `edu_dw`.

**Bảng 5.1: Thông tin môi trường đo**

| Thành phần | Giá trị |
|---|---|
| Hệ điều hành | Windows 11 Home, phiên bản 10.0.26300 |
| Python | 3.12.7 |
| MySQL | 8.0 trong Docker, cổng 127.0.0.1:3306 |
| Lược đồ nguồn / đích | `payment_rpt` / `edu_dw_rpt` |
| Số dòng nguồn | 60 sinh viên, 60 giao dịch |
| Công cụ dựng lược đồ | `sql/source/01_schema.sql`, `02_seed.sql`; `sql/warehouse/01_schema.sql`, `02_incremental.sql`, `02_scd2.sql` |

Dùng lược đồ tách biệt là yêu cầu bắt buộc: kịch bản nghiệm thu từ chối chạy nếu thiếu `ETL_TEST_ISOLATED`, và bộ kiểm thử tích hợp có cơ chế giám sát kết nối. Nhờ đó các con số dưới đây có thể tái lập mà không ảnh hưởng dữ liệu của người khác.

## 5.2. Kết quả bộ kiểm thử tự động

**Bảng 5.2: Kết quả chạy bộ kiểm thử**

| Phạm vi | Kết quả | Thời gian pytest | Thời gian thực tế |
|---|---|---|---|
| Toàn bộ | 457 passed, 16 skipped | 93,51 giây | khoảng 95 giây |
| Kiểm thử thuần | 317 passed, 1 skipped, 155 deselected | 34,17 giây | khoảng 36 giây |
| Kiểm thử tích hợp | 140 passed, 15 skipped, 318 deselected | 57,77 giây | khoảng 60 giây |

Tổng số kiểm thử thu thập là 473; không có kiểm thử nào thất bại. Mười sáu kiểm thử bị bỏ qua phụ thuộc môi trường hoặc tính năng không bật trong cấu hình đo, không được tính là đạt trong nghiệm thu. Nhóm thuần chiếm khoảng 67% số kiểm thử và chạy trong 34 giây, cho phép lặp lại nhanh; nhóm tích hợp kiểm tra các hành vi chỉ xuất hiện khi có cơ sở dữ liệu thật.

## 5.3. Kết quả nghiệm thu T01–T16

Kịch bản nghiệm thu chạy trên lược đồ tách biệt với cấu hình sinh tự động: 16 đạt, 0 thất bại, 0 bỏ qua, mã thoát 0, thời gian khoảng 100 giây.

**Bảng 5.3: Kết quả nghiệm thu**

| Mã | Kịch bản | Kết quả | Bằng chứng đo được |
|---|---|---|---|
| T16 | Cấu hình đến đúng phiên bản MySQL | Đạt | Endpoint `127.0.0.1:3306`; hai lược đồ `payment_rpt`, `edu_dw_rpt`; cùng `server_uuid` `8d615fe5-ed3b-11f1-8366-52112fb4b83b` |
| T01 | Toàn bộ bộ kiểm thử đạt | Đạt | 457 passed, 16 skipped trong 91,74 giây |
| T02 | Ghi nhận trạng thái trước | Đạt | dim=0, fact=0, stg_sv=0, stg_tt=0, reject=0 |
| T03 | Lần chạy sạch thứ nhất | Đạt | Batch `09f1e0f0-6566-49c1-9659-ce660432c9b6`, `SUCCESS`, inserted=98, updated=0, skipped=0 |
| T04 | Lần chạy thứ hai lặp lại | Đạt | Batch `c37b216a-742d-45d6-a5e5-0e607f9d9037`, `SUCCESS`, inserted=0, updated=0, skipped=98; dim 51→51, fact 47→47 |
| T13 | Đối soát số đếm và reject | Đạt | Lần 1 đạt; lần 2 đạt |
| T14 | Đối soát kiểm toán stale | Đạt | Lần 1 đạt; lần 2 đạt |
| T15 | Artifact gắn đúng batch | Đạt | Lần 1 đạt; lần 2 đạt |
| T05 | Đích không khả dụng | Đạt | Batch `dd942074-3341-4f5e-92e4-507a0b64cf31`, `FAILED`, inserted=0; dim 51→51, fact 47→47 |
| T06 | Tiêu đề CSV sai | Đạt | Batch `ad3d3134-ca39-433e-9a27-4c4287957842`, `FAILED`, `INVALID_HEADER`; tiêu đề mong đợi bảy cột, nhận `ten_sai`; stg_sv 180→180 |
| T07 | Lỗi giữa quá trình nạp | Đạt | Batch `0a6e8a7c-3fa9-4a8d-a6f6-d176abf3d090`, `FAILED`, inserted=0; dim và fact không đổi |
| T08 | Truy vết sinh viên | Đạt | Thoát 0, 11 dòng, dòng đầu `Trace student SV005` |
| T09 | Truy vết giao dịch | Đạt | Thoát 0, 6 dòng, dòng đầu `Trace payment GD000005` |
| T10 | Báo cáo chất lượng đủ năm chiều | Đạt | Năm chiều và năm mục chi tiết đều có mặt |
| T11 | Xu hướng chất lượng | Đạt | Bảng 5 dòng; cả hai mã batch của lần 1 và lần 2 đều xuất hiện |
| T12 | Kiểm thử thay đổi lược đồ | Đạt | 7 passed trong 0,26 giây |

Ba kịch bản lỗi chứng minh hành vi quan trọng nhất: thất bại nhưng không làm hỏng dữ liệu. T05 ghi batch `FAILED` và không nạp dòng nào, chứng minh lỗi kết nối được phát hiện trước khi giao dịch dữ liệu mở. T06 dừng với `INVALID_HEADER` và nêu rõ tiêu đề mong đợi so với tiêu đề nhận được; staging không đổi, nghĩa là dữ liệu sai không lọt vào tầng staging. T07 lỗi sau khi một phần dữ liệu đã được ghi, nhưng số dòng chiều và sự kiện không đổi, chứng minh giao dịch cuộn lại đúng.

## 5.4. Một batch thật và các số đếm

Lần chạy sạch đầu tiên tạo batch `09f1e0f0-6566-49c1-9659-ce660432c9b6`, dùng làm ví dụ xuyên suốt báo cáo.

**Bảng 5.4: Số đếm của batch `09f1e0f0-6566-49c1-9659-ce660432c9b6`**

| Chỉ số | Sinh viên | Thanh toán | Tổng |
|---|---|---|---|
| Số dòng đọc từ nguồn | 60 | 60 | 120 |
| Số dòng hợp lệ | 51 | 47 | 98 |
| Số dòng bị loại | 9 | 13 | 22 |
| Số dòng chèn vào kho | 51 | 47 | 98 |
| Số dòng cập nhật | 0 | 0 | 0 |
| Số dòng bỏ qua | 0 | 0 | 0 |

Batch kết thúc `SUCCESS`. Số dòng staging sau batch là 120 cho mỗi nguồn, khớp số dòng đọc; số dòng chiều là 51 và sự kiện là 47, khớp số dòng hợp lệ. Cần lưu ý "inserted=98" trong `etl_batch` là tổng của 51 dòng chiều và 47 dòng sự kiện, không phải số dòng của một bảng vật lý.

### 5.4.1. Lần chạy thứ hai và tính lặp lại

Lần chạy thứ hai tạo batch `c37b216a-742d-45d6-a5e5-0e607f9d9037` với inserted=0, updated=0, skipped=98; số dòng chiều và sự kiện không đổi. Tuy nhiên `etl_batch` ghi `rejected=120`, không phải 22. Sự khác biệt cần được giải thích để không bị hiểu là lỗi.

Trong lần chạy thứ hai, 98 bản ghi đến đều đã tồn tại với cùng `source_updated_at`. Quy trình không ghi đè mà ghi mỗi bản ghi một dòng `STALE_RECORD` vào `etl_reject`. Vì vậy tổng reject là 22 reject biến đổi cộng 98 stale bằng 120. Ba nguồn số liệu — `etl_batch.rejected`, số dòng `etl_reject`, số dòng `rejects.csv` — đều bằng 120. Riêng `counts.json` giữ 22 vì tệp này chỉ đếm reject ở giai đoạn biến đổi, theo đúng hợp đồng artifact.

**Bảng 5.5: Đối soát artifact của lần chạy thứ hai**

| Kiểm tra | Giá trị |
|---|---|
| `etl_batch.rejected` | 120 |
| Reject biến đổi trong `counts.json` | 22 |
| Số dòng `etl_reject` của batch | 120, trong đó 98 `STALE_RECORD` |
| Số dòng dữ liệu trong `rejects.csv` | 120 |
| `dq_report.reject_by_code["STALE_RECORD"]` | 98 |
| Điểm nhất quán | 0,9833, không gắn cờ |
| Batch = `etl_reject` = `rejects.csv` | Có |
| `etl_reject` stale = DQ stale | Có |

Sự khớp nhau của ba nguồn là bằng chứng reject không bị thất lạc giữa các tầng — một trong những điểm dễ sai nhất khi thiết kế ETL, vì reject có thể phát sinh ở cả giai đoạn biến đổi và giai đoạn nạp.

## 5.5. Điểm chất lượng dữ liệu

**Bảng 5.6: Điểm chất lượng dữ liệu của batch đầu tiên**

| Chiều | Công thức | Giá trị | Chi tiết |
|---|---|---|---|
| Độ đầy đủ | 1 − ô rỗng / (3 × sinh viên hợp lệ) | 0,9150 | 13 ô rỗng trên 153 |
| Độ hợp lệ | hợp lệ / tổng đầu vào | 0,8167 | 98 trên 120 |
| Tính duy nhất | 1 − trùng / tổng đầu vào | 0,9667 | 4 trên 120 |
| Tính nhất quán | 1 − mồ côi / tổng đầu vào | 0,9833 | 2 trên 120 |
| Tính kịp thời | 1 − ngày tương lai / tổng đầu vào | 0,9833 | 2 trên 120 |

**Hình 5.1: Điểm chất lượng dữ liệu theo năm chiều**

![Hình 5.1: Điểm chất lượng dữ liệu theo năm chiều](figures/fig-5-1.png)

Độ hợp lệ thấp nhất vì dữ liệu mẫu được thiết kế có chủ đích chứa nhiều lỗi. Trong hệ thống thật, con số này cần theo dõi theo thời gian: nếu giảm đột ngột, có thể nguồn đã đổi định dạng hoặc quy trình nhập liệu có vấn đề.

Chính sách ngưỡng trong lần chạy này là `warn`. Chiều `validity` vi phạm ngưỡng nhưng batch vẫn tiếp tục và vi phạm được ghi trong báo cáo. Nếu chính sách là `fail`, quy trình dừng trước khi nạp chiều và sự kiện. Việc tách "phát hiện" khỏi "quyết định" cho phép người vận hành chọn mức nghiêm ngặt phù hợp từng giai đoạn.

**Bảng 5.7: Số dòng bị loại theo mã trong batch đầu tiên**

| Mã lỗi | Số dòng | Mã lỗi | Số dòng |
|---|---|---|---|
| `DUPLICATE` | 4 | `INVALID_PAYMENT_ID` | 1 |
| `FUTURE_DATE` | 2 | `INVALID_SEMESTER` | 1 |
| `INVALID_AMOUNT` | 2 | `INVALID_STATUS` | 1 |
| `INVALID_DATE` | 4 | `INVALID_STUDENT_ID` | 1 |
| `MISSING_REQUIRED_FIELD` | 4 | `ORPHAN_STUDENT` | 2 |
| **Tổng** | **22** | | |

Ngoài ra có một cảnh báo `INVALID_EMAIL`: dòng vẫn được giữ, email đặt NULL, cảnh báo không tính vào tổng reject. Phân bố này phản ánh cấu trúc dữ liệu mẫu: bốn dòng trùng, bốn dòng thiếu trường, bốn dòng sai ngày, hai dòng sai số tiền, hai dòng mồ côi và các lỗi đơn lẻ. Mỗi dòng bị loại truy được về đúng số dòng trong nguồn nhờ `row_no`.

## 5.6. Ảnh hưởng của SCD Type 2

Thí nghiệm SCD2 được thực hiện trên hai lược đồ `payment_scd2rpt` và `edu_dw_scd2rpt`. Bước một, nạp dữ liệu gốc: batch `c36c35b9-7192-4e11-9d80-ae990a76379d` kết thúc `SUCCESS` với 51 sinh viên và 47 giao dịch.

**Bảng 5.8: Trạng thái `SV001` trước khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | NULL | 1 | 1 |

Bước hai, sửa họ tên thành `Trần Văn Ngân (cập nhật)` và đặt `updated_at` thành `2025-07-01 09:00:00`, rồi chạy lại. Batch `f3c131e9-1ad5-420b-b275-2fba501a9cf2` kết thúc `SUCCESS` với inserted=0, updated=1, skipped=50.

**Bảng 5.9: Trạng thái `SV001` sau khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

Kết quả cho thấy ba hành vi đúng thiết kế: phiên bản cũ được đóng thay vì bị xóa; phiên bản mới mở với `version = 2` và khóa thay thế mới; tổng số dòng chiều tăng từ 51 lên 52 nhưng số sinh viên vẫn là 51 và số phiên bản đang mở vẫn là 51. Điều này giải thích vì sao báo cáo dùng hai chỉ số "số dòng chiều" và "số sinh viên"; nếu chỉ báo cáo số dòng, người đọc có thể hiểu nhầm có thêm sinh viên mới.

Lần chạy này ghi nhận 50 sinh viên và 47 giao dịch bị bỏ qua, tổng 97 stale, cộng 22 reject biến đổi thành 119 reject. Con số khác 120 của nghiệm thu vì trong thí nghiệm có một sinh viên thực sự thay đổi nên không bị tính là stale.

## 5.7. Các tình huống lỗi

**Bảng 5.10: Kết quả các tình huống lỗi**

| Tình huống | Cờ | Batch | Trạng thái | Mã lỗi | Ảnh hưởng dữ liệu |
|---|---|---|---|---|---|
| Đích không khả dụng | `target_down` | `dd942074-3341-4f5e-92e4-507a0b64cf31` | `FAILED` | `DB_UNAVAILABLE` | dim và fact không đổi |
| Tiêu đề CSV sai | `bad_header` | `ad3d3134-ca39-433e-9a27-4c4287957842` | `FAILED` | `INVALID_HEADER` | stg_sv 180→180 |
| Lỗi giữa quá trình nạp | `mid_load` | `0a6e8a7c-3fa9-4a8d-a6f6-d176abf3d090` | `FAILED` | `UNKNOWN_ERROR` | dim và fact không đổi |

Điểm chung là batch thất bại nhưng dữ liệu phân tích không đổi: khi có sự cố, kho phải giữ trạng thái nhất quán gần nhất, không rơi vào trạng thái nửa vời. Ở T06, thông điệp lỗi nêu rõ tiêu đề mong đợi và nhận được, giúp người vận hành sửa tệp nguồn mà không cần đọc mã.

## 5.8. Hiệu năng

Kịch bản benchmark chạy với 10.000 giao dịch và khoảng 1.000 sinh viên trên các lược đồ có hậu tố `_bench`; kết quả ghi trong `artifacts/bench/benchmark_report.md`.

**Bảng 5.11: Kết quả benchmark với 10.000 giao dịch**

| Chỉ số | Giá trị |
|---|---|
| Tổng thời gian | 3,102 giây |
| Sinh viên tạo và trích xuất | 1.018 dòng |
| Sinh viên hợp lệ / bị loại | 999 / 19 |
| Giao dịch tạo và trích xuất | 10.002 dòng |
| Giao dịch hợp lệ / bị loại | 9.975 / 27 |
| Thông lượng tổng | 3.553 dòng/giây |
| Số dòng nạp | 10.974 dòng |
| Thông lượng nạp | 8.967 dòng/giây |
| Bộ nhớ đỉnh | 67,2 MiB |

**Hình 5.2: Thông lượng theo giai đoạn trong benchmark**

![Hình 5.2: Thông lượng theo giai đoạn trong benchmark](figures/fig-5-2.png)

Phân bổ thời gian: thiết lập 0,050 giây; trích xuất sinh viên 0,099 giây; trích xuất thanh toán 0,547 giây; biến đổi sinh viên 0,065 giây; thu thập mã sinh viên 0,021 giây; biến đổi thanh toán 0,364 giây; nạp reject 0,034 giây; nạp chiều và sự kiện 1,224 giây; chất lượng và artifact 0,004 giây; cập nhật bộ đếm 0,008 giây; hoàn tất 0,226 giây.

Nạp chiếm khoảng 39% tổng thời gian, là giai đoạn tốn kém nhất vì phải đọc lịch sử chiều, đóng phiên bản cũ và chèn dữ liệu. Trích xuất thanh toán chiếm khoảng 18%, cao hơn trích xuất sinh viên gần sáu lần, phản ánh việc đọc MySQL tốn kém hơn đọc CSV. Đây là số liệu một lần chạy trên máy cá nhân, không phải benchmark chuẩn; giá trị nằm ở tỷ lệ tương đối giữa các giai đoạn.

## 5.9. Độ phủ kiểm thử và giới hạn

Bộ kiểm thử có 473 trường hợp, phân bổ theo nhóm chức năng: cấu hình và nền tảng, quy tắc chuẩn hóa, biến đổi sinh viên và thanh toán, CSV và bảng mã, chất lượng dữ liệu, nạp và SCD2, tính lặp lại, khóa và thử lại, watermark, kiểm chứng, doctor và retention, trace, kịch bản lỗi, cách ly và nghiệm thu. Trọng tâm nằm ở các phần dễ sai: biến đổi, nạp SCD2, tính lặp lại và xử lý lỗi.

Báo cáo không trình bày độ phủ dòng vì môi trường đo không cài công cụ đo độ phủ; thiếu con số phần trăm không có nghĩa là không kiểm thử. Bộ kiểm thử còn có kiểm thử cho chính cơ chế cách ly: nếu tripwire bị vô hiệu hóa hoặc biến môi trường bị bỏ qua, kiểm thử cách ly sẽ thất bại.

Các giới hạn của kết quả đo cần được nêu rõ: chưa đo độ phủ dòng; chưa kiểm thử với dữ liệu hàng triệu dòng; chưa kiểm thử trên môi trường phân tán nhiều máy; chưa bao phủ mọi thay đổi lược đồ nguồn; chưa kiểm thử phục hồi sau sự cố phần cứng.



# Chương 6. SO SÁNH VỚI CÁC CÔNG CỤ ETL HIỆN CÓ

## 6.1. Mục đích và phạm vi

Chương này đặt giải pháp tự viết trong bối cảnh các công cụ ETL trên thị trường để trả lời ba câu hỏi: giải pháp tự viết phù hợp với loại bài toán nào, các công cụ khác giải quyết vấn đề gì mà giải pháp tự viết chưa giải quyết, và khi nào nên chuyển từ tự viết sang mua.

Ba nhóm được so sánh: **script tự viết** (Python, `pymysql`, không nền tảng điều phối); **công cụ on-premise** (Informatica PowerCenter, SSIS, Talend, Pentaho, Apache NiFi); **dịch vụ cloud** (AWS Glue, Azure Data Factory, Google Cloud Dataflow, Fivetran, Matillion, dbt Cloud, Airflow được quản lý). Cần phân biệt ba loại công cụ thường bị gộp chung: di chuyển dữ liệu (Fivetran, Glue, ADF, Dataflow), biến đổi (dbt) và điều phối (Airflow). Kiến trúc hiện đại thường kết hợp cả ba, nên việc so sánh từng công cụ với một quy trình ETL đầu-cuối là so sánh năng lực thành phần, không phải so sánh một-một.

## 6.2. Tiêu chí so sánh

**Bảng 6.1: Các tiêu chí so sánh và lý do chọn**

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Mô hình chi phí | Trả theo giấy phép, theo mức sử dụng hay theo lao động? |
| Thời gian triển khai | Mất bao lâu để có batch đầu tiên? |
| Độ phức tạp vận hành | Cần bao nhiêu người và kỹ năng gì? |
| Kết nối nguồn | Có connector cho nguồn cần dùng không? |
| Năng lực biến đổi | Biến đổi viết bằng gì, có kiểm thử được không? |
| Chất lượng dữ liệu | Có kiểm tra, cách ly và báo cáo lỗi không? |
| Hỗ trợ SCD | Có SCD2 sẵn hay phải tự viết? |
| Trích xuất tăng dần | Có watermark hoặc CDC không? |
| Khả năng mở rộng | Dữ liệu tăng 100 lần thì cần thay đổi gì? |
| Khóa nhà cung cấp | Chi phí chuyển đổi khi đổi công cụ? |
| Khả năng quan sát | Có nhật ký, bộ đếm, cảnh báo, truy vết? |
| Kiểm soát dữ liệu | Dữ liệu có rời hạ tầng tổ chức không? |

Các tiêu chí không độc lập: mô hình chi phí ảnh hưởng đến quy mô đội ngũ; khóa nhà cung cấp ảnh hưởng chi phí dài hạn; khả năng quan sát ảnh hưởng thời gian xử lý sự cố. Vì vậy phần so sánh không cho điểm tổng hợp mà đánh giá theo từng tiêu chí để người đọc cân nhắc theo bối cảnh.

## 6.3. Giải pháp tự viết

Giải pháp trong báo cáo là quy trình Python vài nghìn dòng, không phụ thuộc nền tảng điều phối. **Điểm mạnh:** kiểm soát hoàn toàn quy tắc nghiệp vụ, mã lỗi và cách xử lý; không chi phí giấy phép; dễ kiểm thử vì logic nằm trong hàm thuần; minh bạch, đọc được toàn bộ luồng trong vài tệp; phù hợp bài toán nhỏ và trung bình. **Điểm yếu:** không connector sẵn, mỗi nguồn mới phải viết bộ trích xuất riêng; không giao diện quản trị; không điều phối và cảnh báo tích hợp; khó mở rộng ngang vì chạy một tiến trình trên một máy; gánh nặng bảo trì thuộc về đội; thiếu lineage, catalog, phân quyền và kiểm toán truy cập. Những điểm yếu này là hệ quả của phạm vi, không phải lỗi thiết kế; câu hỏi đúng là với bài toán cụ thể này, những tính năng còn thiếu có cần thiết không.

## 6.4. Công cụ on-premise

### 6.4.1. Informatica PowerCenter

Nền tảng ETL lâu đời, có môi trường phát triển trực quan, kho connector rộng, biến đổi phức tạp, quản lý siêu dữ liệu và tính năng quản trị doanh nghiệp. Mạnh ở connector cho cơ sở dữ liệu, tệp, ứng dụng và mainframe, xử lý khối lượng lớn, lineage và đội tư vấn rộng. Yếu ở chi phí giấy phép cao và thường thương lượng theo dự án, cấp phép phức tạp, cần đào tạo chuyên sâu, tùy biến phụ thuộc nhà cung cấp và chuyển đổi tốn kém vì logic nằm trong metadata độc quyền. Phù hợp với tổ chức lớn, nhiều nguồn, yêu cầu quản trị và kiểm toán cao, có đội ETL chuyên trách và ngân sách phần mềm ổn định.

### 6.4.2. SQL Server Integration Services

SSIS đi kèm SQL Server, mạnh trong hệ sinh thái Microsoft và tích hợp với SQL Server, Azure SQL, Excel, tệp phẳng; điều phối qua SQL Server Agent. Mạnh ở chi phí hợp lý nếu đã có giấy phép SQL Server, hiệu năng tốt trong nội bộ Microsoft và cộng đồng lớn. Yếu ở connector ngoài hệ sinh thái Microsoft, triển khai và quản lý gói phức tạp, khó kiểm thử tự động ở mức đơn vị và phụ thuộc phiên bản SQL Server. Phù hợp với tổ chức chuẩn hóa trên Microsoft, nguồn chủ yếu là SQL Server và tệp, đội quen Windows và .NET.

### 6.4.3. Talend Data Integration

Talend có phiên bản mã nguồn mở và thương mại, môi trường thiết kế trực quan, sinh mã Java, kho connector lớn. Mạnh ở bản mở giúp bắt đầu chi phí thấp, connector phong phú, sinh mã cho phép tùy biến và lộ trình nâng cấp lên doanh nghiệp. Yếu ở sự khác biệt giữa bản mở và thương mại, hiệu năng phụ thuộc mã sinh ra và cấu hình, quản lý nhiều job lớn phức tạp, chi phí bản doanh nghiệp tăng theo quy mô. Phù hợp với tổ chức muốn bắt đầu mã nguồn mở nhưng cần lộ trình lên doanh nghiệp và có nhiều nguồn.

### 6.4.4. Pentaho Data Integration

Pentaho, còn gọi Kettle, là công cụ ETL mã nguồn mở với giao diện kéo-thả, phổ biến trong trường học và doanh nghiệp vừa. Mạnh ở chi phí thấp cho nhu cầu cơ bản, giao diện trực quan, hỗ trợ nhiều định dạng tệp và cơ sở dữ liệu, cộng đồng lớn. Yếu ở hiệu năng giảm với dữ liệu lớn, một số connector và tính năng quản trị chỉ có ở bản thương mại, kiểm thử tự động và CI/CD hạn chế, tài liệu phân mảnh giữa các phiên bản. Phù hợp với tổ chức vừa và nhỏ, trường học, dự án thử nghiệm cần công cụ trực quan chi phí thấp.

### 6.4.5. Apache NiFi

NiFi tập trung vào luồng dữ liệu, thiết kế cho di chuyển và xử lý dữ liệu theo thời gian thực, mạnh ở định tuyến, biến đổi và giám sát luồng. Mạnh ở mã nguồn mở, giao diện trực quan, xử lý tốt streaming và dữ liệu bán cấu trúc, truy vết dữ liệu qua từng bước và nhiều giao thức. Yếu ở biến đổi hàng loạt phức tạp, quản lý luồng lớn dễ rối, cần hiểu back-pressure và không có mô hình kho dữ liệu. Phù hợp với tổ chức cần thu thập và định tuyến dữ liệu từ nhiều nguồn, đặc biệt log, sự kiện hoặc cảm biến, hơn là xây kho phân tích.

### 6.4.6. Bảng so sánh nhóm on-premise

**Bảng 6.2: So sánh các công cụ on-premise**

| Tiêu chí | Informatica | SSIS | Talend | Pentaho | NiFi |
|---|---|---|---|---|---|
| Mô hình chi phí | Giấy phép doanh nghiệp | Kèm SQL Server | Mở và thương mại | Mở và thương mại | Mã nguồn mở |
| Thời gian triển khai | Dài | Trung bình | Trung bình | Ngắn | Ngắn |
| Độ phức tạp vận hành | Cao | Trung bình | Trung bình | Thấp đến trung bình | Trung bình |
| Connector | Rất rộng | Trung bình | Rộng | Trung bình | Rộng |
| Biến đổi | Rất mạnh | Mạnh | Mạnh | Trung bình | Trung bình |
| Kiểm thử tự động | Hạn chế | Hạn chế | Trung bình | Hạn chế | Hạn chế |
| SCD2 sẵn có | Có | Có thành phần | Có thành phần | Có thành phần | Không |
| Tăng dần | Có | Có | Có | Có | Có |
| Khóa nhà cung cấp | Cao | Trung bình | Trung bình | Thấp | Thấp |
| Phù hợp bài toán nhỏ | Thấp | Trung bình | Trung bình | Cao | Trung bình |

Bảng chỉ mang tính định hướng; đánh giá cụ thể phụ thuộc phiên bản, cấu hình và kỹ năng đội ngũ. Một công cụ "mạnh" vẫn có thể là lựa chọn sai nếu đội không có kinh nghiệm với nó.

## 6.5. Dịch vụ cloud

### 6.5.1. AWS Glue

Dịch vụ ETL được quản lý, chạy trên Apache Spark, có catalog dữ liệu, trình sinh mã, job theo lịch và tích hợp với S3, Redshift, Athena, Lake Formation. Chi phí trả theo thời gian xử lý của job (DPU-giờ) và các thành phần liên quan, không mua giấy phép phần mềm. Mạnh ở việc không quản lý hạ tầng, tự mở rộng theo job, tích hợp sâu hệ sinh thái AWS và hỗ trợ Spark, Python, SQL. Yếu ở chi phí khó dự đoán nếu job chạy lâu hoặc cấu hình sai, cold start đáng kể với job nhỏ, gỡ lỗi Spark phức tạp hơn script tuần tự và phụ thuộc AWS. Phù hợp với tổ chức đã dùng AWS, dữ liệu lớn hoặc bán cấu trúc, cần mở rộng linh hoạt và chấp nhận chi phí theo mức dùng.

### 6.5.2. Azure Data Factory

Dịch vụ tích hợp dữ liệu được quản lý của Microsoft, có pipeline trực quan, hoạt động sao chép, luồng dữ liệu dựa trên Spark và tích hợp hệ sinh thái Azure. Chi phí trả theo số lần chạy hoạt động, thời gian luồng dữ liệu, thời gian integration runtime tự lưu trữ và thành phần liên quan. Mạnh ở giao diện trực quan, connector rộng cho on-premise và cloud, tích hợp Synapse, Databricks, SQL Database, hỗ trợ tham số hóa và CI/CD. Yếu ở chi phí tích lũy theo hoạt động và thời gian, pipeline lớn phức tạp, hiệu năng luồng dữ liệu phụ thuộc cấu hình và khóa nhà cung cấp trung bình đến cao. Phù hợp với tổ chức dùng Azure hoặc Microsoft Fabric, cần kết nối cả on-premise và cloud.

### 6.5.3. Google Cloud Dataflow

Dataflow là dịch vụ xử lý luồng và hàng loạt dựa trên Apache Beam, mạnh ở mô hình lập trình thống nhất batch và streaming, tự động mở rộng. Chi phí trả theo tài nguyên tính toán (vCPU-giờ, GB-giờ) và thành phần liên quan. Mạnh ở mô hình thống nhất, tự mở rộng, xử lý sự kiện muộn và cửa sổ thời gian tốt, tích hợp BigQuery, Pub/Sub, Cloud Storage. Yếu ở việc phải viết mã theo mô hình Beam, không kéo-thả, đường cong học tập cao, gỡ lỗi pipeline phân tán khó và phụ thuộc Google Cloud. Phù hợp với tổ chức cần streaming quy mô lớn, dùng Google Cloud, có đội đủ năng lực Beam hoặc Spark.

### 6.5.4. Fivetran

Dịch vụ di chuyển dữ liệu tập trung vào connector, tự đồng bộ từ hàng trăm nguồn SaaS, cơ sở dữ liệu và tệp vào kho đích. Chi phí trả theo khối lượng dữ liệu đồng bộ hàng tháng (monthly active rows) và số connector. Mạnh ở connector được bảo trì liên tục, thiết lập nhanh, tự xử lý thay đổi lược đồ, hỗ trợ CDC cho nhiều cơ sở dữ liệu và ít vận hành. Yếu ở chi phí tăng theo khối lượng, khó tùy biến sâu logic biến đổi, phụ thuộc nhà cung cấp và dữ liệu đi qua hạ tầng Fivetran. Phù hợp với tổ chức có nhiều nguồn SaaS, muốn giảm vận hành và không cần tùy biến sâu.

### 6.5.5. Matillion

Nền tảng ETL/ELT thiết kế cho kho dữ liệu đám mây, giao diện trực quan, đẩy biến đổi xuống kho. Chi phí gồm đăng ký theo gói và tài nguyên tính toán (credit) tùy phiên bản và nhà cung cấp cloud. Mạnh ở việc tối ưu cho kho đám mây, đẩy biến đổi xuống kho giảm dữ liệu di chuyển, hỗ trợ nhiều kho đích và có quản trị, điều phối. Yếu ở chi phí đăng ký, ít phù hợp on-premise, phụ thuộc kho đích và cần đào tạo. Phù hợp với tổ chức dùng Snowflake, BigQuery, Redshift hoặc Databricks, muốn công cụ trực quan chuyên cho ELT.

### 6.5.6. dbt Cloud

dbt là công cụ biến đổi, không trích xuất: viết phép biến đổi bằng SQL có tổ chức, có kiểm thử, tài liệu và quản lý phiên bản; dbt Cloud là bản được quản lý. dbt Core mã nguồn mở miễn phí; dbt Cloud trả theo ghế và mức sử dụng tùy gói. Mạnh ở SQL có cấu trúc, dễ kiểm thử, lineage và tài liệu, tích hợp Git, phù hợp mô hình ELT. Yếu ở việc không trích xuất, cần kho đích có khả năng tính toán và không phù hợp nếu logic cần xử lý ngoài SQL. Phù hợp với tổ chức đã có công cụ đưa dữ liệu vào kho, cần lớp biến đổi có kiểm thử và quản trị.

### 6.5.7. Airflow được quản lý

Airflow là công cụ điều phối, không phải ETL: định nghĩa luồng công việc bằng Python, lập lịch, theo dõi, thử lại; các dịch vụ quản lý gồm Amazon MWAA, Google Cloud Composer và Astronomer. Airflow mã nguồn mở miễn phí; dịch vụ quản lý trả theo môi trường và tài nguyên. Mạnh ở điều phối linh hoạt, hệ sinh thái operator rộng, giao diện theo dõi, hỗ trợ thử lại, cảnh báo, phụ thuộc. Yếu ở việc không tự trích xuất hay biến đổi, phải tự viết logic, tự vận hành Airflow khá phức tạp và dịch vụ quản lý có chi phí. Phù hợp với tổ chức có nhiều quy trình cần điều phối, muốn tách điều phối khỏi xử lý dữ liệu.

### 6.5.8. Bảng so sánh nhóm cloud

**Bảng 6.3: So sánh các dịch vụ cloud**

| Tiêu chí | Glue | ADF | Dataflow | Fivetran | Matillion | dbt Cloud | Airflow QL |
|---|---|---|---|---|---|---|---|
| Loại chính | ETL | ETL | Xử lý luồng | Di chuyển | ELT | Biến đổi | Điều phối |
| Mô hình chi phí | Theo job | Theo hoạt động | Theo tài nguyên | Theo khối lượng | Đăng ký | Theo ghế | Theo môi trường |
| Thời gian triển khai | Trung bình | Trung bình | Dài | Ngắn | Trung bình | Ngắn | Trung bình |
| Connector | Rộng | Rộng | Trung bình | Rất rộng | Rộng | Không | Không |
| Biến đổi | Mạnh | Mạnh | Mạnh | Hạn chế | Mạnh | Mạnh (SQL) | Không |
| Kiểm thử tự động | Trung bình | Trung bình | Trung bình | Thấp | Trung bình | Cao | Trung bình |
| SCD2 sẵn có | Tự viết | Tự viết | Tự viết | Một phần | Có thành phần | Tự viết | Không |
| Khóa nhà cung cấp | Cao | Cao | Cao | Cao | Trung bình | Thấp | Thấp |
| Dữ liệu rời hạ tầng | Có | Có | Có | Có | Có | Tùy | Tùy |

Cần đọc bảng theo từng cột, không theo hàng: Fivetran có connector rộng nhưng biến đổi hạn chế; dbt Cloud kiểm thử tốt nhưng không trích xuất. Kiến trúc hợp lý thường kết hợp nhiều công cụ, ví dụ Fivetran + dbt + Airflow, thay vì tìm một công cụ làm tất cả.

## 6.6. So sánh trực tiếp với giải pháp trong báo cáo

**Bảng 6.4: Giải pháp tự viết so với các nhóm công cụ**

| Tiêu chí | Tự viết (báo cáo) | On-premise tiêu biểu | Cloud tiêu biểu |
|---|---|---|---|
| Chi phí ban đầu | Thấp, chủ yếu thời gian | Cao, giấy phép và tư vấn | Thấp, trả theo mức dùng |
| Chi phí dài hạn | Thời gian bảo trì | Giấy phép gia hạn, nâng cấp | Tăng theo khối lượng |
| Thời gian có batch đầu tiên | Ngắn với bài toán nhỏ | Trung bình đến dài | Ngắn đến trung bình |
| Connector | Chỉ nguồn tự viết | Rộng | Rất rộng |
| Kiểm thử tự động | Cao, vì logic là mã | Hạn chế | Trung bình |
| SCD2 | Tự cài, kiểm soát hoàn toàn | Có thành phần | Tự viết hoặc thành phần |
| Khả năng mở rộng | Thấp | Trung bình đến cao | Cao |
| Khóa nhà cung cấp | Không | Cao | Trung bình đến cao |
| Dữ liệu rời hạ tầng | Không | Không | Có |
| Phù hợp đồ án môn học | Cao | Thấp | Trung bình |

Giải pháp tự viết không thua kém ở mọi tiêu chí: thua connector, khả năng mở rộng và tính năng quản trị; thắng chi phí ban đầu, kiểm thử, kiểm soát và minh bạch. Với bài toán 120 dòng và hai nguồn, điểm thua không quan trọng; với hàng triệu dòng và hàng chục nguồn, chúng trở nên quyết định.

## 6.7. Khi nào tự xây, khi nào mua

### 6.7.1. Nên tự xây khi

- Bài toán nhỏ, ổn định, ít nguồn, khối lượng vừa phải, yêu cầu ít thay đổi.
- Quy tắc nghiệp vụ đặc thù, không biểu diễn được bằng cấu hình công cụ có sẵn.
- Yêu cầu kiểm thử tự động cao, điều nhiều công cụ trực quan không hỗ trợ tốt.
- Dữ liệu không được rời hạ tầng tổ chức.
- Đội có kỹ năng lập trình và có thể bảo trì mã.
- Mục đích học tập: cần hiểu cơ chế, không chỉ vận hành công cụ.

### 6.7.2. Nên mua hoặc dùng dịch vụ khi

- Nhiều nguồn và connector phức tạp; mỗi nguồn SaaS có xác thực, phân trang, giới hạn tần suất và thay đổi lược đồ riêng.
- Khối lượng dữ liệu lớn và tăng nhanh, cần mở rộng ngang và xử lý song song.
- Yêu cầu quản trị và kiểm toán cao: lineage, catalog, phân quyền, nhật ký truy cập.
- Đội ngũ mỏng, không có người chuyên trách bảo trì.
- Thời gian ra mắt ngắn, không có thời gian xây nền tảng.
- Cần cam kết SLA và kênh hỗ trợ chính thức.

### 6.7.3. Mô hình kết hợp

Nhiều tổ chức chọn kết hợp thay vì một cực: Fivetran đưa dữ liệu SaaS vào kho, dbt biến đổi, Airflow điều phối, tự viết các quy trình đặc thù; hoặc SSIS cho nguồn Microsoft và Python cho nguồn còn lại. Mô hình này tận dụng điểm mạnh từng công cụ nhưng tăng thách thức về tích hợp, quan sát và quản trị.

## 6.8. Chi phí và đội ngũ

Không thể đưa con số chi phí cụ thể vì phụ thuộc hợp đồng, quy mô, khu vực và thời điểm, nhưng có thể phân tích cơ cấu. **Chi phí giấy phép** trả theo năm hoặc dự án, cố định và dễ dự đoán nhưng tăng khi gia hạn hoặc mở rộng. **Chi phí sử dụng** trả theo khối lượng hoặc tài nguyên, linh hoạt nhưng khó dự đoán khi dữ liệu tăng hoặc job chạy lâu do lỗi cấu hình. **Chi phí lao động** gồm phát triển, vận hành, bảo trì và xử lý sự cố, thường là lớn nhất và hay bị đánh giá thấp vì không xuất hiện trên hóa đơn. **Chi phí chuyển đổi** gồm viết lại logic, đào tạo lại và gián đoạn, thường cao với công cụ có logic nằm trong metadata độc quyền.

Về đội ngũ, giải pháp tự viết cần người biết lập trình, hiểu cơ sở dữ liệu và đọc log; công cụ trực quan cần người hiểu nghiệp vụ, không nhất thiết biết lập trình sâu; dịch vụ cloud cần người hiểu kiến trúc cloud, bảo mật và chi phí. Không lựa chọn nào miễn phí về nhân lực, chỉ khác loại kỹ năng.

## 6.9. Nhận định cho bối cảnh đồ án

Trong đồ án môn học, giải pháp tự viết phù hợp vì ba lý do. Thứ nhất, mục tiêu là hiểu cơ chế ETL, không chỉ vận hành công cụ; tự cài đặt SCD2, watermark, khóa và kiểm chứng giúp hiểu những vấn đề công cụ che giấu. Thứ hai, quy mô dữ liệu nhỏ, không cần khả năng mở rộng của nền tảng thương mại; dùng Informatica hay Glue cho 120 dòng là không tương xứng. Thứ ba, tự viết cho phép kiểm thử toàn bộ logic bằng công cụ quen thuộc, phù hợp yêu cầu môn học.

Tuy nhiên, tự viết không phải lựa chọn đúng cho mọi trường hợp. Ở môi trường thực tế, phần lớn tổ chức dùng công cụ có sẵn hoặc dịch vụ cloud vì chi phí lao động và yêu cầu quản trị lớn hơn nhiều so với một đồ án.


# Chương 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 7.1. Kết quả đạt được

Đề tài đã xây dựng một quy trình ETL hoàn chỉnh cho hai nguồn sinh viên và thanh toán, đáp ứng các mục tiêu ở Chương 1.

**Về chức năng**, quy trình thực hiện toàn bộ luồng từ trích xuất, chuẩn hóa, khử trùng lặp, nạp chiều SCD2 và bảng sự kiện, đến ghi reject, tính điểm chất lượng, kiểm chứng sau nạp và dọn dẹp. Quy trình hỗ trợ ba chế độ chạy, ba tình huống lỗi mô phỏng và giao diện dòng lệnh thống nhất.

**Về tính đúng đắn**, lần chạy thứ hai không làm thay đổi số dòng chiều và sự kiện, chứng minh tính lặp lại. Ba tình huống lỗi đều kết thúc với dữ liệu phân tích không đổi, chứng minh giao dịch và cuộn lại hoạt động đúng. Thí nghiệm SCD2 cho thấy phiên bản cũ được đóng thay vì bị xóa và phiên bản mới mở với số phiên bản tăng.

**Về kiểm chứng**, bộ kiểm thử có 473 trường hợp, trong đó 457 đạt và 16 bỏ qua; kịch bản nghiệm thu T01–T16 đạt 16/16 trên lược đồ tách biệt. Các con số được ghi lại trong artifact của từng lần chạy, không phải ước lượng.

**Về hiệu năng**, benchmark 10.000 giao dịch cho thông lượng nạp gần 9.000 dòng/giây và bộ nhớ đỉnh 67,2 MiB trên máy cá nhân, đủ cho quy mô bài toán và còn dư địa tăng.

**Về hiểu biết**, đề tài đã hệ thống hóa các khái niệm nền tảng — ETL và ELT, SCD, watermark, idempotency, kiểm toán batch, khóa tương tranh — và gắn chúng với quyết định cụ thể trong mã nguồn. Đây là kết quả quan trọng nhất về học tập, vì nó cho phép áp dụng vào bài toán khác thay vì chỉ ghi nhớ định nghĩa.

## 7.2. Hạn chế

**Thứ nhất, quy mô dữ liệu nhỏ.** Phép đo chính chạy trên 120 dòng; benchmark đến 10.000 giao dịch. Chưa có bằng chứng về hành vi khi dữ liệu lên hàng triệu dòng, đặc biệt thời gian giữ khóa, bộ nhớ và thời gian nạp.

**Thứ hai, chưa hỗ trợ CDC.** Trích xuất tăng dần dựa trên `updated_at`, không dựa trên binlog, nên bỏ sót thay đổi không cập nhật cột này, ví dụ xóa cứng hoặc cập nhật trực tiếp bằng SQL không qua ứng dụng.

**Thứ ba, chưa xử lý xóa.** Khi sinh viên bị xóa khỏi nguồn, kho vẫn giữ phiên bản cũ và không có cờ đánh dấu đã xóa. Điều này bảo toàn lịch sử nhưng có thể gây hiểu nhầm trong báo cáo hiện hành.

**Thứ tư, chưa có giao diện và phân quyền.** Quy trình chỉ có giao diện dòng lệnh, không phân quyền theo vai trò, không kiểm toán truy cập.

**Thứ năm, chưa đo độ phủ dòng.** Môi trường đo không có công cụ đo độ phủ; báo cáo chỉ trình bày độ phủ theo chức năng.

Ngoài ra, một số giới hạn thuộc phạm vi đồ án: chưa triển khai cloud, chưa có điều phối tự động, chưa có cảnh báo khi batch lỗi và chưa mã hóa dữ liệu nhạy cảm.

## 7.3. Hướng phát triển

**Ngắn hạn:** bổ sung đo độ phủ với ngưỡng tối thiểu; gửi cảnh báo khi batch lỗi hoặc điểm chất lượng dưới ngưỡng; thêm lịch chạy định kỳ kèm chống chạy trùng; đưa benchmark vào bộ kiểm thử để phát hiện suy giảm hiệu năng.

**Trung hạn:** hỗ trợ CDC bằng binlog MySQL để bắt thay đổi theo thời gian thực; xử lý xóa mềm với cột `is_deleted` và quy tắc đóng phiên bản; mở rộng mô hình với chiều học kỳ, chiều khoa và bảng tổng hợp; tách lớp điều phối sang Airflow; đóng gói triển khai bằng Docker Compose.

**Dài hạn:** thiết kế lại bước nạp để chạy song song theo phân vùng, hướng đến hàng triệu dòng; bổ sung lineage, catalog, phân quyền và kiểm toán truy cập; mã hóa hoặc che giấu trường nhạy cảm; tự động phát hiện bất thường theo phân bố dữ liệu thay vì chỉ ngưỡng cố định.

## 7.4. Bài học kinh nghiệm

**Hợp đồng dữ liệu phải có trước mã nguồn.** Chốt quy tắc chuẩn hóa, mã lỗi và trạng thái batch trong văn bản trước khi viết mã giúp tránh nhiều lần sửa logic và cho phép viết kiểm thử độc lập với cách cài đặt.

**Tính lặp lại khó hơn vẻ ngoài.** Chạy lại cùng dữ liệu nghe đơn giản nhưng cần kết hợp khóa nghiệp vụ, so sánh thời điểm nguồn, upsert và ghi nhận stale; thiếu một yếu tố, kết quả sẽ sai trong tình huống hiếm.

**Reject là dữ liệu, không phải rác.** Bản ghi bị loại cần lưu đầy đủ, có mã lý do và truy vết về dòng nguồn; khi có sự cố, bảng reject là nguồn thông tin chính.

**Kiểm thử hạ tầng kiểm thử là cần thiết.** Cơ chế cách ly và tripwire không kiểm tra nghiệp vụ nhưng bảo vệ dữ liệu dùng chung và giúp kết quả kiểm thử đáng tin — hạng mục dễ bị bỏ qua nhất trong dự án nhỏ.

## 7.5. Kết luận

Một quy trình ETL đúng đắn không chỉ là di chuyển dữ liệu từ A sang B. Nó là sự kết hợp của hợp đồng dữ liệu rõ ràng, mô hình đích phù hợp, cơ chế bảo vệ tính lặp lại, kiểm toán đầy đủ và kiểm thử đáng tin cậy. Những yếu tố này không phụ thuộc công cụ; chúng đúng với một script Python nhỏ cũng như với một nền tảng thương mại.

Trong phạm vi của mình, giải pháp đã đáp ứng các mục tiêu đề ra và để lại bộ bằng chứng có thể kiểm chứng. Những hạn chế đã được nêu rõ cùng hướng phát triển cụ thể, làm cơ sở để tiếp tục mở rộng cho quy mô lớn hơn và nhiều nguồn dữ liệu hơn.

## 7.6. Ghi nhận sử dụng công cụ AI

Nhóm có sử dụng trợ lý AI (Claude Code) trong quá trình soạn tài liệu, rà soát mã nguồn, sinh bảng từ artifact và kiểm tra tính nhất quán của số liệu giữa báo cáo với `docs/evidence/`. Công cụ được dùng như phương tiện hỗ trợ: gợi ý cách diễn đạt, đối chiếu số liệu và phát hiện chỗ thiếu quán giữa các chương, không thay thế việc phân tích của nhóm.

Mọi nội dung do AI đề xuất đều được đối chiếu lại với mã nguồn, tài liệu trong `docs/evidence/` và lần chạy thật trên lược đồ tách biệt; nhóm không nộp nguyên văn output của AI mà không kiểm chứng. Các quyết định kiến trúc, lựa chọn thiết kế và số liệu cuối cùng thuộc trách nhiệm của nhóm.

# TÀI LIỆU THAM KHẢO

[1] R. Kimball và M. Ross, *The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling*, 3rd ed., Hoboken, NJ: Wiley, 2013.

[2] W. H. Inmon, *Building the Data Warehouse*, 4th ed., Indianapolis, IN: Wiley, 2005.

[3] DAMA International, *DAMA-DMBOK: Data Management Body of Knowledge*, 2nd ed., Basking Ridge, NJ: Technics Publications, 2017.

[4] Oracle Corporation, "MySQL 8.0 Reference Manual," https://dev.mysql.com/doc/refman/8.0/en/

[5] pytest Development Team, "pytest Documentation," https://docs.pytest.org/

[6] Amazon Web Services, "AWS Glue Developer Guide," https://docs.aws.amazon.com/glue/

[7] Microsoft, "Azure Data Factory Documentation," https://learn.microsoft.com/azure/data-factory/

[8] Google Cloud, "Dataflow Documentation," https://cloud.google.com/dataflow/docs

[9] Fivetran, "Fivetran Documentation," https://docs.fivetran.com/

[10] dbt Labs, "dbt Documentation," https://docs.getdbt.com/

[11] Apache Software Foundation, "Apache Airflow Documentation," https://airflow.apache.org/docs/

[12] Informatica, "Informatica Documentation," https://docs.informatica.com/

[13] Microsoft, "SQL Server Integration Services Documentation," https://learn.microsoft.com/sql/integration-services/

[14] Talend, "Talend Help Center," https://help.talend.com/

[15] Hitachi Vantara, "Pentaho Documentation," https://help.hitachivantara.com/

[16] Apache Software Foundation, "Apache NiFi Documentation," https://nifi.apache.org/docs.html

[17] Matillion, "Matillion Documentation," https://docs.matillion.com/

# PHỤ LỤC A. HƯỚNG DẪN CHẠY

**Yêu cầu:** Python 3.11 trở lên; MySQL 8.0 trở lên; các gói trong `requirements.txt`; quyền ghi thư mục artifact.

**Dựng cơ sở dữ liệu:**

```bash
docker compose up -d mysql
mysql -h 127.0.0.1 -u root -p < sql/source/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/source/02_seed.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_incremental.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_scd2.sql
```

**Cấu hình:** đặt mật khẩu trong biến môi trường, không đặt trong tệp:

```bash
export SOURCE_PASSWORD='...'
export TARGET_PASSWORD='...'
python -m etl doctor --config config/etl.yaml
```

**Chạy batch:**

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl run --config config/etl.yaml --mode incremental
python -m etl run --config config/etl.yaml --mode dry-run
```

**Kiểm chứng và truy vết:**

```bash
python -m etl verify --batch-id <batch_id> --config config/etl.yaml
python -m etl trace --ma-sv SV005 --config config/etl.yaml
python -m etl dq-trend --last 5 --config config/etl.yaml
```

**Kiểm thử và nghiệm thu:**

```bash
export ETL_TEST_ISOLATED=1
export SOURCE_DB=payment_rpt
export TARGET_DB=edu_dw_rpt
python -m pytest tests -q
python -m pytest tests -q -m "not integration"
python scripts/acceptance.py
```

**Dọn dẹp:** luôn chạy thử trước khi xóa:

```bash
python -m etl retention --config config/etl.yaml --keep 10 --dry-run
```

# PHỤ LỤC B. BẢNG MÃ LỖI ĐẦY ĐỦ

**Bảng B.1: Bảng mã lỗi và hành động**

| Mã | Mức | Tầng | Điều kiện | Hành động |
|---|---|---|---|---|
| `MISSING_REQUIRED_FIELD` | Reject | Transform | Trường bắt buộc rỗng | Loại dòng |
| `INVALID_STUDENT_ID` | Reject | Transform | Mã sinh viên không khớp `^SV\d{3}$` | Loại dòng |
| `INVALID_PAYMENT_ID` | Reject | Transform | Mã giao dịch không khớp `^GD\d{6}$` | Loại dòng |
| `INVALID_DATE` | Reject | Transform | Không parse được hoặc ngày không tồn tại | Loại dòng |
| `FUTURE_DATE` | Reject | Transform | Ngày lớn hơn ngày hiện tại | Loại dòng |
| `INVALID_AMOUNT` | Reject | Transform | Không phải số, ≤ 0, hoặc > 1 tỷ | Loại dòng |
| `INVALID_SEMESTER` | Reject | Transform | Không khớp `^\d{4}-HK[12]$` | Loại dòng |
| `INVALID_STATUS` | Reject | Transform | Ngoài tập `SUCCESS`, `PENDING`, `FAILED` | Loại dòng |
| `INVALID_VALUE` | Reject | Transform | Chuỗi vượt độ dài hoặc sai định dạng | Loại dòng |
| `DUPLICATE` | Reject | Transform | Trùng khóa nghiệp vụ trong batch | Giữ bản mới nhất |
| `STALE_RECORD` | Reject | Load | Bản ghi cũ hơn hoặc bằng bản đã có | Bỏ qua |
| `ORPHAN_STUDENT` | Reject | Transform | Thanh toán không có sinh viên tương ứng | Loại dòng |
| `INVALID_CSV_ROW` | Reject | Extract | Dòng sai số cột | Loại dòng |
| `INVALID_HEADER` | Fail | Extract | Tiêu đề không khớp hợp đồng | Dừng batch |
| `INVALID_SCHEMA` | Fail | Extract | Lược đồ nguồn thay đổi ngoài dự kiến | Dừng batch |
| `INVALID_ENCODING` | Fail | Extract | Tệp không đọc được theo UTF-8 | Dừng batch |
| `DQ_THRESHOLD_EXCEEDED` | Fail | DQ | Điểm dưới ngưỡng và chính sách `fail` | Dừng trước khi nạp |
| `DB_UNAVAILABLE` | Fail | Pipeline | Không kết nối được cơ sở dữ liệu | Dừng batch |
| `UNKNOWN_ERROR` | Fail | Pipeline | Lỗi không phân loại được | Dừng batch |
| `INVALID_EMAIL` | Warning | Transform | Email sai định dạng | Giữ dòng, email NULL |

# PHỤ LỤC C. CHI TIẾT KỊCH BẢN NGHIỆM THU

**Bảng C.1: Điều kiện đạt của từng kịch bản**

| Mã | Điều kiện đạt |
|---|---|
| T01 | Chạy toàn bộ bộ kiểm thử, không có kiểm thử thất bại |
| T02 | Năm bộ đếm trước khi chạy đều bằng 0 trên lược đồ sạch |
| T03 | Batch `SUCCESS`, inserted lớn hơn 0 |
| T04 | inserted bằng 0, số dòng đích không đổi |
| T05 | Batch `FAILED`, dữ liệu đích không đổi |
| T06 | Batch `FAILED` với `INVALID_HEADER`, staging không đổi |
| T07 | Batch `FAILED`, dữ liệu đích không đổi |
| T08 | Lệnh trace sinh viên thoát 0 và có dòng kết quả |
| T09 | Lệnh trace giao dịch thoát 0 và có dòng kết quả |
| T10 | Báo cáo chất lượng có đủ năm chiều và năm mục chi tiết |
| T11 | Danh sách xu hướng có ít nhất một dòng và chứa batch hiện tại |
| T12 | Tất cả kiểm thử thay đổi lược đồ đạt |
| T13 | Ba nguồn số liệu reject khớp nhau |
| T14 | Số stale trong bảng khớp báo cáo chất lượng |
| T15 | Mọi tệp artifact thuộc đúng batch |
| T16 | Endpoint và `server_uuid` khớp cấu hình |
