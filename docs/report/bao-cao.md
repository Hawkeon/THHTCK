<div class="cover">

**TRƯỜNG [TÊN TRƯỜNG]**
**KHOA [TÊN KHOA]**

&nbsp;

&nbsp;

**BÁO CÁO MÔN HỌC**

# XÂY DỰNG QUY TRÌNH ETL ĐỂ ĐỒNG BỘ VÀ CHUẨN HÓA DỮ LIỆU

**Chủ đề 02 - Hệ thống tích hợp dữ liệu sinh viên và thanh toán học phí**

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

**Chủ đề 02 - Hệ thống tích hợp dữ liệu sinh viên và thanh toán học phí**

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

Dữ liệu trong một trường đại học hiếm khi nằm gọn trong một hệ thống. Phần mềm quản lý sinh viên, hệ thống thanh toán học phí, phần mềm thư viện và nhiều công cụ hành chính ra đời ở những thời điểm khác nhau, phục vụ những nhóm người dùng khác nhau, và phần lớn vẫn vận hành tốt trong phạm vi riêng của nó. Vấn đề chỉ xuất hiện khi một báo cáo tổng hợp cần ghép dữ liệu từ nhiều nguồn, chẳng hạn tỷ lệ sinh viên đã hoàn tất học phí theo học kỳ. Khi ấy, cùng một sinh viên có thể mang nhiều định danh, cùng một khoản thanh toán có thể được ghi nhận theo những cách khác nhau, và kết quả thường không khớp. Quy trình ETL (Extract, Transform, Load) được thiết kế để thu hẹp khoảng cách đó.

Báo cáo kể lại quá trình xây dựng một quy trình ETL cho hai nguồn: danh sách sinh viên dạng tệp CSV và giao dịch thanh toán trong MySQL. Mục tiêu không dừng ở việc chuyển dữ liệu. Quy trình còn phải chạy lặp lại an toàn, ghi nhận đủ lịch sử xử lý, cô lập dữ liệu lỗi thay vì để chúng làm hỏng kho, và lưu lại thay đổi hồ sơ sinh viên theo SCD Type 2.

Bảy chương của báo cáo lần lượt trình bày tổng quan, cơ sở lý thuyết, phân tích và thiết kế, triển khai, kiểm thử và kết quả, so sánh với các công cụ ETL hiện có, cuối cùng là kết luận và hướng phát triển. Số liệu ở Chương 5 đều lấy từ những lần chạy thật trên phiên bản mã nguồn đi kèm, thực hiện trên các lược đồ tách biệt với dữ liệu dùng chung; báo cáo không dùng con số ước lượng cho kết quả kiểm thử.

# LỜI CẢM ƠN

Em xin chân thành cảm ơn [HỌ GIÁO VIÊN HƯỚNG DẪN] đã tận tình hướng dẫn và góp ý, nhất là ở những chỗ liên quan đến tính lặp lại của quy trình và cách kiểm chứng dữ liệu sau khi nạp. Những trao đổi với quý thầy cô Khoa [TÊN KHOA] về tài liệu và môi trường thực hành, cùng những buổi kiểm tra chéo với các bạn lớp [LỚP], đã giúp em nhìn ra nhiều thiếu sót. Thời gian và kinh nghiệm còn hạn chế nên báo cáo khó tránh khỏi sai sót; em mong nhận được nhận xét để hoàn thiện hơn.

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
| ETL | Extract - Transform - Load | Trích xuất - Biến đổi - Nạp |
| ELT | Extract - Load - Transform | Trích xuất - Nạp - Biến đổi |
| ERD | Entity Relationship Diagram | Sơ đồ thực thể - liên kết |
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

Hệ thống giao dịch được thiết kế cho việc ghi nhận từng nghiệp vụ nhỏ và giữ dữ liệu ở dạng chuẩn hóa cao; báo cáo phân tích lại đòi hỏi một cách tổ chức khác. Khoảng cách này, như Inmon [2] đã bàn khi nói về kho dữ liệu, không thể xóa bằng một công cụ duy nhất mà cần một quy trình có kiểm soát. Trong phạm vi đề tài, ba hệ quả thường gặp có thể kể đến. Thứ nhất, cùng một sinh viên xuất hiện với những định danh khác nhau ở các nguồn, ví dụ `SV001`, `sv-001` và `1`. Thứ hai, dữ liệu nguồn chứa lỗi nhập liệu như ngày sai định dạng, số tiền kèm dấu phân cách, email không hợp lệ hay bản ghi trùng. Thứ ba, một batch có thể phải chạy lại sau sự cố; nếu thiếu cơ chế bảo vệ, dữ liệu sẽ bị nhân đôi hoặc ghi đè sai.

Từ đó, bài toán được phát biểu thành bốn yêu cầu: đồng bộ hai nguồn khác định dạng; chuẩn hóa theo một bộ quy tắc thống nhất; bảo đảm chạy lại cho cùng kết quả; và lưu được lịch sử thay đổi để trả lời câu hỏi "tại thời điểm giao dịch, sinh viên này thuộc lớp nào". Bên cạnh phần logic, quy trình còn phải chạy được trên máy cá nhân với Docker, có lệnh kiểm tra môi trường, có bước kiểm chứng sau nạp và có bộ kiểm thử tự động đủ tin cậy để bàn giao.

## 1.2. Hai nguồn dữ liệu

Nguồn sinh viên là tệp `sinh_vien.csv`, gồm 60 dòng dữ liệu và một dòng tiêu đề (Bảng 1.1). Những lỗi thường gặp trong thực tế được cài vào dữ liệu một cách có chủ đích: mã sai định dạng, họ tên rỗng, ngày sinh không hợp lệ hoặc ở tương lai, email sai, dòng trùng lặp và khoảng trắng thừa.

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

Nguồn thanh toán nằm trong bảng `thanh_toan` của MySQL, cũng với 60 dòng (Bảng 1.2). Kiểu dữ liệu ở đây do hệ quản trị kiểm soát, song lỗi nghiệp vụ vẫn xuất hiện: số tiền bằng 0 hoặc âm, mã sinh viên không tồn tại, học kỳ sai định dạng, trạng thái nằm ngoài tập cho phép.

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

**Mục tiêu kỹ thuật:** xây dựng quy trình chạy bằng một lệnh, với cấu hình YAML và biến môi trường; trích xuất từ CSV và MySQL vào landing rồi staging; biến đổi theo hợp đồng dữ liệu, sinh bản ghi chuẩn và bản ghi lỗi kèm mã lý do; nạp vào mô hình hình sao có SCD Type 2 cho chiều sinh viên; bảo đảm tính lặp lại; ghi nhật ký batch, artifact và điểm chất lượng; cung cấp lệnh kiểm tra môi trường, kiểm chứng, truy vết và dọn dẹp.

**Mục tiêu kiểm chứng:** có bộ kiểm thử phân biệt phần thuần và phần tích hợp; có kịch bản nghiệm thu đầu-cuối T01-T16 trên lược đồ tách biệt; có số liệu đo thực tế về thời gian, số dòng và hiệu năng.

## 1.4. Phạm vi

**Trong phạm vi:** hai nguồn dữ liệu; bảy bảng đích, gồm hai bảng staging, hai bảng kho và ba bảng vận hành; xử lý theo lô; trích xuất tăng dần theo watermark; SCD2 cho `dim_sinh_vien`; năm chiều chất lượng với ngưỡng cấu hình; kiểm chứng sau nạp, khóa tương tranh, thử lại và dọn dẹp; kiểm thử tự động cùng kịch bản nghiệm thu.

**Ngoài phạm vi:** báo cáo không xây giao diện người dùng, không triển khai lên cloud hay môi trường phân tán, không xử lý dữ liệu phi cấu trúc, không dùng CDC theo binlog, không dựng mô hình OLAP hay dashboard, không xử lý xóa cứng tại nguồn và không mã hóa dữ liệu nhạy cảm.

## 1.5. Phương pháp và bố cục

Đề tài đi theo bốn bước. Trước hết, hợp đồng dữ liệu được chốt trong `docs/contracts.md` trước khi viết mã. Tiếp đó là thiết kế mô hình hình sao và luồng ba tầng, rồi triển khai theo module song song với việc viết kiểm thử. Cuối cùng, toàn bộ quy trình được đo trên hệ thống thật với lược đồ tách biệt.

Báo cáo gồm bảy chương: Chương 1 tổng quan; Chương 2 cơ sở lý thuyết; Chương 3 phân tích và thiết kế; Chương 4 triển khai; Chương 5 kiểm thử và kết quả; Chương 6 so sánh với công cụ ETL; Chương 7 kết luận và hướng phát triển. Ba phụ lục bổ sung hướng dẫn chạy, bảng mã lỗi và chi tiết nghiệm thu.

# Chương 2. CƠ SỞ LÝ THUYẾT

## 2.1. ETL và ELT

ETL trải qua ba giai đoạn: Extract đọc dữ liệu nguồn, Transform làm sạch và chuẩn hóa, Load ghi vào mô hình đích. ELT đảo thứ tự hai giai đoạn sau, nạp dữ liệu thô vào đích trước rồi mới biến đổi bằng ngôn ngữ của chính đích. Cách thứ hai trở nên phổ biến khi kho dữ liệu đám mây tách biệt lưu trữ khỏi tính toán, bởi chi phí biến đổi tại chỗ thấp hơn đáng kể so với chi phí di chuyển dữ liệu.

Điểm khác biệt cốt lõi nằm ở vị trí kiểm soát. Với ETL, dữ liệu sai bị chặn trước khi vào kho; với ELT, dữ liệu thô được nạp trước rồi mới kiểm tra. Đề tài chọn ETL vì đích là MySQL, vì yêu cầu "không làm hỏng kho khi nguồn lỗi" đòi hỏi chặn từ sớm, và vì biến đổi ở tầng ứng dụng Python dễ kiểm thử hơn. Có thể tranh luận rằng ELT linh hoạt hơn khi nguồn thay đổi thường xuyên; tuy vậy, với quy mô và mục tiêu của đồ án, sự đánh đổi này là hợp lý.

## 2.2. Kho dữ liệu, data mart và mô hình hình sao

Kho dữ liệu, theo cách hiểu của Inmon [2], là nơi lưu trữ dữ liệu tích hợp từ nhiều nguồn, được tổ chức cho mục đích phân tích và không thay đổi sau khi nạp. Data mart là một phần của kho, phục vụ một chủ đề hoặc một nhóm người dùng. Mô hình hình sao, được Kimball và Ross [1] hệ thống hóa, đặt bảng sự kiện chứa phép đo và khóa ngoại ở trung tâm, bao quanh là các bảng chiều mô tả ngữ cảnh. Cách tổ chức này cho truy vấn đơn giản và ít phép nối, đổi lại dữ liệu mô tả bị dư thừa và cần cơ chế quản lý phiên bản khi thuộc tính chiều thay đổi.

Trong đề tài, hai bảng phân tích `dim_sinh_vien` và `fact_thanh_toan` hợp thành một data mart nhỏ theo chủ đề sinh viên và học phí.

## 2.3. Khóa nghiệp vụ và khóa thay thế

Khóa nghiệp vụ là định danh theo cách người dùng hiểu, chẳng hạn `SV001`. Khóa thay thế do kho dữ liệu sinh ra, thường là số nguyên tự tăng. Việc tách hai loại khóa giúp kho ổn định khi nguồn đổi cách đánh mã, đồng thời làm phép nối nhanh hơn. Ý nghĩa quan trọng nhất của chúng, đặc biệt với SCD2, nằm ở chỗ một khóa nghiệp vụ có thể tương ứng nhiều khóa thay thế, mỗi khóa đại diện cho một phiên bản theo thời gian.

Trong đề tài, `dim_sinh_vien` dùng khóa chính `student_sk` và ràng buộc duy nhất `(ma_sv, version)`; `fact_thanh_toan` tham chiếu chiều qua khóa ngoại `student_sk`.

## 2.4. Làm sạch, chuẩn hóa và khử trùng lặp

Có ba cách xử lý giá trị lỗi: sửa nếu suy ra được, thay bằng giá trị mặc định, hoặc loại bỏ. Đề tài chọn "loại bỏ và ghi nhận" cho trường bắt buộc, và "sửa có kiểm soát" cho trường có quy tắc rõ ràng. Chẳng hạn, `sv-001` được chuẩn hóa thành `SV001`; mã `XX1` bị loại với `INVALID_STUDENT_ID`; email sai định dạng vẫn giữ dòng nhưng được đặt NULL và ghi cảnh báo `INVALID_EMAIL`. Cách phân loại này có thể xem là bảo thủ, song nó giữ được khả năng truy vết và tránh che giấu lỗi nghiệp vụ.

Chuẩn hóa nghiệp vụ bao gồm cắt khoảng trắng, gộp khoảng trắng liên tiếp, chuyển mã sang chữ hoa, chuyển email sang chữ thường, thống nhất định dạng ngày và bỏ dấu phân cách trong số tiền. Những quy tắc này được hiện thực ở `docs/mapping.md`, `etl/rules.py` và `etl/transform.py`.

Khử trùng lặp diễn ra theo ba bước: gom bản ghi theo khóa nghiệp vụ đã chuẩn hóa; sắp xếp theo `source_updated_at` giảm dần, dùng `row_no` làm tiêu chí phụ; giữ bản ghi đầu và ghi các bản còn lại với mã `DUPLICATE`. Nhờ vậy, kết quả không phụ thuộc vào thứ tự đọc tệp.

## 2.5. Năm chiều chất lượng dữ liệu

Đề tài dùng năm chiều chất lượng, tính trực tiếp từ dữ liệu và bảng reject; cách tiếp cận này lấy cảm hứng từ khung quản trị dữ liệu của DAMA [3]:

- **Độ đầy đủ:** `1 − ô rỗng / (3 × số sinh viên hợp lệ)`, xét trên ba trường tùy chọn `email`, `lop`, `khoa`.
- **Độ hợp lệ:** `số bản ghi hợp lệ / tổng đầu vào`.
- **Tính duy nhất:** `1 − số DUPLICATE / tổng đầu vào`.
- **Tính nhất quán:** `1 − số ORPHAN_STUDENT / tổng đầu vào`.
- **Tính kịp thời:** `1 − số FUTURE_DATE / tổng đầu vào`.

Bên cạnh đó, quy trình còn theo dõi số dòng trích xuất, số dòng nạp, số reject theo từng mã, thời gian của mỗi giai đoạn và thông lượng nạp để phục vụ chẩn đoán.

## 2.6. Slowly Changing Dimension

Theo Kimball và Ross [1], SCD Type 1 ghi đè giá trị cũ, đơn giản nhưng đánh mất lịch sử. SCD Type 2 thêm một dòng cho mỗi thay đổi và đánh dấu khoảng hiệu lực bằng `valid_from`, `valid_to`, `is_current` và `version`; dòng cũ được đóng, dòng mới được mở. SCD Type 3 thêm cột lưu giá trị trước, song chỉ giữ được một mức lịch sử.

Đề tài chọn SCD2 cho `dim_sinh_vien` vì báo cáo học phí theo học kỳ cần dữ liệu đúng tại thời điểm giao dịch. Khoảng hiệu lực được biểu diễn theo dạng nửa mở: một phiên bản có hiệu lực tại `t` khi `valid_from <= t < valid_to`. Cách biểu diễn này tránh chồng lấn tại biên, bởi nếu bản cũ đóng tại `T` và bản mới mở tại `T` thì thời điểm `T` chỉ thuộc về bản mới. Ràng buộc "mỗi khóa nghiệp vụ có tối đa một phiên bản đang mở" được bảo đảm bằng logic nạp và được kiểm thử riêng.

## 2.7. Tính lặp lại và watermark

Một thao tác được gọi là idempotent nếu chạy nhiều lần vẫn cho kết quả như chạy một lần. Trong ETL, tính chất này đặc biệt quan trọng vì batch có thể thất bại giữa chừng, lịch chạy có thể kích hoạt trùng, và người vận hành có thể chạy lại để kiểm tra. Đề tài đạt tính lặp lại nhờ ràng buộc duy nhất trên khóa nghiệp vụ, upsert thay vì xóa toàn bộ, và so sánh `source_updated_at` để bỏ qua bản ghi cũ với mã `STALE_RECORD`.

Watermark là mốc dữ liệu đã xử lý thành công, thường là `updated_at` lớn nhất của lần chạy trước. Một watermark đúng cần hội đủ ba điều kiện: chỉ cập nhật sau khi batch thành công; đơn điệu không giảm; và có cửa sổ chồng lấn để bắt bản ghi đến muộn. Đề tài lưu watermark theo từng nguồn trong `etl_watermark`, đọc với `watermark − overlap` và ghi bằng `GREATEST` trong cùng giao dịch đánh dấu batch thành công.

## 2.8. Kiểm toán batch, giao dịch và khóa tương tranh

Kiểm toán batch ghi lại mỗi lần chạy: thời điểm, chế độ, số dòng đọc, nạp, loại và kết thúc. Những thông tin này phục vụ chẩn đoán, nghiệm thu và báo cáo chất lượng. Đề tài dùng `etl_batch` với ba trạng thái `RUNNING`, `SUCCESS`, `FAILED`; mỗi batch có thư mục artifact riêng chứa landing, báo cáo chất lượng, reject, bộ đếm và nhật ký.

Giao dịch bảo vệ kho khỏi trạng thái nửa vời. Đề tài nạp chiều và sự kiện trong cùng một giao dịch, nhưng ghi batch và reject qua kết nối tự cam kết riêng, để thông tin lỗi vẫn tồn tại kể cả khi giao dịch nạp thất bại. Cách tách này có vẻ phức tạp hơn một giao dịch duy nhất, đổi lại nó giữ được khả năng chẩn đoán sau sự cố.

Khi hai tiến trình chạy đồng thời, cả hai có thể cùng đọc một watermark và tạo kết quả sai. Đề tài dùng khóa tư vấn MySQL (`GET_LOCK`/`RELEASE_LOCK`) [4], gắn với phiên kết nối và tự giải phóng khi phiên kết thúc. Lỗi tạm thời được thử lại có chọn lọc: chỉ các mã `1205`, `1213`, `2006`, `2013`, với thời gian chờ tăng theo cấp số nhân và có nhiễu ngẫu nhiên.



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

Quy trình được tổ chức thành ba tầng dữ liệu và một tầng điều khiển.

**Tầng landing** giữ bản sao nguyên trạng dữ liệu nguồn trong thư mục `run_<batch_id>`, kèm mã băm để phát hiện thay đổi. Dữ liệu ở đây không bị biến đổi; mục đích là bảo đảm khả năng tái lập và đối chiếu về sau.

**Tầng staging** gồm `stg_sinh_vien` và `stg_thanh_toan`, lưu dữ liệu thô cùng `batch_id`, `row_no`, `created_at` và các cột `*_raw`; riêng `stg_sinh_vien` có thêm `raw_line`, còn `stg_thanh_toan` có thêm `raw_json`. Có thể xem staging là cầu nối giữa tệp nguồn và kho dữ liệu.

**Tầng warehouse** gồm `dim_sinh_vien` và `fact_thanh_toan`, là tầng duy nhất phục vụ truy vấn phân tích. Dữ liệu tại đây đã được chuẩn hóa, khử trùng lặp và gán khóa thay thế.

**Tầng điều khiển** bao gồm `etl_batch`, `etl_reject`, `etl_watermark` và các module Python.

**Hình 3.1: Kiến trúc ba tầng của quy trình ETL**

![Hình 3.1: Kiến trúc ba tầng của quy trình ETL](figures/fig-3-1.png)

Một batch chạy theo trình tự sau: nạp cấu hình; lấy khóa tương tranh; tạo batch `RUNNING` và thư mục artifact; đọc watermark nếu chạy tăng dần; trích xuất hai nguồn vào landing và staging; biến đổi sinh viên; thu thập mã sinh viên đã biết; biến đổi thanh toán; ghi reject; tính điểm chất lượng và áp ngưỡng; nạp chiều và sự kiện trong một giao dịch; đọc lại stale; ghi artifact; kiểm chứng nếu bật; đánh dấu `SUCCESS` và cập nhật watermark; giải phóng khóa.

Có hai điểm đáng lưu tâm trong trình tự này. Reject được ghi trước khi nạp, nên khi nạp lỗi vẫn còn dữ liệu chẩn đoán. Watermark chỉ cập nhật ở bước cuối, nhờ đó batch lỗi không làm mất phần dữ liệu chưa xử lý.

## 3.4. Mô hình dữ liệu

### 3.4.1. Sơ đồ thực thể - liên kết

**Hình 3.2: Sơ đồ thực thể - liên kết rút gọn**

![Hình 3.2: Sơ đồ thực thể - liên kết rút gọn](figures/fig-3-2.png)

Quan hệ chính trong mô hình là `fact_thanh_toan.student_sk` tham chiếu `dim_sinh_vien.student_sk`, bảo đảm không có sự kiện mồ côi. Trên `dim_sinh_vien` có ràng buộc duy nhất `(ma_sv, version)` và chỉ mục `(ma_sv, is_current)` để tra cứu nhanh phiên bản đang mở; quy trình nạp bảo đảm mỗi `ma_sv` chỉ có một phiên bản mở bằng cách đóng phiên bản cũ trước khi chèn phiên bản mới. Với `etl_reject`, khóa ngoại `fk_reject_batch` tham chiếu `etl_batch.batch_id` và dùng `ON DELETE CASCADE`, nên reject luôn gắn với một batch và được dọn theo batch khi batch bị xóa; reject vẫn ghi được ngay cả khi batch lỗi vì dòng batch đã tồn tại từ đầu lần chạy. `etl_watermark` thì không đặt khóa ngoại cho `last_batch_id`, nhờ vậy watermark vẫn giữ được mốc cũ kể cả khi batch tương ứng đã bị xóa.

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

Ràng buộc bổ sung gồm `UNIQUE (ma_sv, version)`, chỉ mục `(ma_sv, is_current)`, `CHECK (version >= 1)`, `CHECK (is_current IN (0, 1))` và `CHECK (is_current = 0 OR valid_to IS NULL)`. Việc dùng `DATETIME(6)` thay cho `DATETIME` cho phép phân biệt hai phiên bản liên tiếp trong cùng một giây, đồng thời tránh việc `valid_to` của bản cũ bị làm tròn bằng `valid_from` của bản mới.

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

`UNIQUE (ma_giao_dich)` là cơ chế chính bảo đảm tính lặp lại cho bảng sự kiện. Khóa ngoại `fk_fact_tt_student` giữ cho `student_sk` luôn trỏ tới một phiên bản chiều tồn tại; hai ràng buộc `CHECK (so_tien > 0)` và `CHECK (trang_thai IN ('SUCCESS', 'PENDING', 'FAILED'))` chặn số tiền không dương và trạng thái ngoài tập cho phép.

### 3.4.4. Bảng vận hành

`etl_batch` lưu `batch_id`, `run_mode` (`FULL`, `DRY_RUN`, `INCREMENTAL`), `status` (`RUNNING`, `SUCCESS`, `FAILED`), `source_file_hash`, thời điểm bắt đầu và kết thúc, các bộ đếm `extracted`, `valid`, `rejected`, `inserted`, `updated`, `skipped` cùng `error_message`.

`etl_reject` ghi lại `reject_id`, `batch_id`, `source`, `row_no`, `raw_record`, `rule_code`, `reason`, `disposition` và `created_at`. Riêng `etl_watermark` giữ `source_name`, `watermark_at`, `last_batch_id`, `updated_at`, với đúng một dòng cho mỗi nguồn.

### 3.4.5. Vì sao chọn mô hình này

Ba phương án đã được cân nhắc. Phương án một bảng phẳng đơn giản nhưng lặp thông tin sinh viên và không hỗ trợ SCD2. Phương án hình sao với SCD1 gọn hơn nhưng mất lịch sử, khiến báo cáo cũ bị tính lại theo lớp mới. Phương án hình sao với SCD2 phức tạp hơn, đổi lại trả lời được câu hỏi lịch sử, nên được chọn. Chi phí của phương án cuối được kiểm soát bằng cách đặt điều kiện thời gian trong một hàm duy nhất, thêm chỉ mục phù hợp và giữ bảng sự kiện chỉ tham chiếu khóa thay thế.

## 3.5. Ánh xạ nguồn - đích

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

Thứ tự kiểm tra thanh toán có ý nghĩa thực tiễn. Mã sinh viên được kiểm tra định dạng trước, sau đó mới kiểm tra tồn tại; nếu làm ngược lại, mã sai định dạng sẽ bị báo `ORPHAN_STUDENT` thay vì `INVALID_STUDENT_ID`, làm mất thông tin chẩn đoán.

## 3.6. Quy tắc chuẩn hóa

**Nhóm chuỗi:** cắt khoảng trắng, gộp khoảng trắng, loại ký tự điều khiển và giới hạn độ dài; mã được chuyển sang chữ hoa và bỏ ký tự phân cách; email chuyển sang chữ thường.

**Nhóm ngày:** chấp nhận `%d/%m/%Y`, `%Y-%m-%d` và `%d-%m-%Y`; giá trị chỉ có ngày được hiểu là 00:00:00; ngày không tồn tại bị loại với `INVALID_DATE`; ngày ở tương lai bị loại với `FUTURE_DATE`.

**Nhóm số:** dấu phân cách hàng nghìn và khoảng trắng bị loại bỏ; chuỗi phải chỉ chứa chữ số, có giá trị lớn hơn 0 và không vượt 1 tỷ.

**Nhóm tập giá trị:** học kỳ phải khớp `^\d{4}-HK[12]$`; trạng thái phải thuộc `SUCCESS`, `PENDING`, `FAILED`. Giá trị khác bị loại thay vì tự động ánh xạ sang giá trị gần nhất, bởi ánh xạ tự động có thể che giấu lỗi nghiệp vụ.

Chuẩn hóa phải có tính tất định: cùng đầu vào luôn cho cùng đầu ra, không phụ thuộc thời điểm chạy hay thứ tự dòng. Điều này được kiểm chứng bằng kiểm thử đơn vị và bằng so sánh kết quả của hai lần chạy.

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

Bảng đầy đủ, kèm tầng sở hữu, được trình bày ở Phụ lục B.

## 3.8. Thiết kế batch và tính lặp lại

**Hình 3.3: Vòng đời trạng thái của một batch**

![Hình 3.3: Vòng đời trạng thái của một batch](figures/fig-3-3.png)

Batch bắt đầu ở `RUNNING`, chuyển sang `SUCCESS` khi mọi bước hoàn tất, hoặc sang `FAILED` khi gặp lỗi không phục hồi. Không có trạng thái trung gian, nhờ đó truy vấn trạng thái đơn giản và không mơ hồ.

Tính lặp lại được bảo vệ ở ba mức. **Mức khóa nghiệp vụ:** mỗi bảng đích có ràng buộc duy nhất trên khóa nghiệp vụ đã chuẩn hóa, nên `sv-001` và `SV001` được coi là cùng một sinh viên. **Mức upsert theo thời điểm nguồn:** nếu bản ghi đến cũ hơn hoặc bằng, quy trình bỏ qua và ghi `STALE_RECORD`; nếu mới hơn nhưng thuộc tính không đổi, bỏ qua mà không ghi reject; nếu mới hơn và thuộc tính đổi, một phiên bản SCD2 mới được tạo. **Mức không xóa toàn bộ:** quy trình không dùng `TRUNCATE` hay `DELETE` trên bảng đích, nên lần chạy lỗi không làm mất dữ liệu đã nạp.

Ba chế độ chạy được cung cấp: `FULL` đọc toàn bộ nguồn; `INCREMENTAL` đọc phần mới hơn watermark trừ cửa sổ chồng lấn; `DRY_RUN` trích xuất và biến đổi, ghi artifact cùng reject nhưng không nạp chiều và sự kiện.

## 3.9. Kiểm chứng, kiểm tra môi trường và dọn dẹp

**Kiểm chứng sau nạp** gồm năm kiểm tra độc lập với logic nạp: đếm sự kiện mồ côi; đối soát số dòng sự kiện với số dòng hợp lệ; đếm khóa nghiệp vụ có nhiều hơn một phiên bản mở; so sánh checksum SHA-256 trên `ma_giao_dich`, `ma_sv`, `so_tien` với baseline; và kiểm tra mọi `ma_sv` trong sự kiện đều có phiên bản chiều. Năm kiểm tra này chạy trên dữ liệu thật và có thể phát hiện những lỗi mà kiểm thử đơn vị bỏ qua.

**Kiểm tra môi trường** gồm bảy mục: cấu hình đủ và đúng kiểu; kết nối MySQL 8.0 trở lên; hai lược đồ tồn tại; bảng và cột cần thiết tồn tại; quyền đọc nguồn và ghi đích; dung lượng đĩa; thư mục artifact ghi được. Kết quả được xuất ở dạng văn bản và JSON, không in mật khẩu.

**Dọn dẹp** giữ N batch kết thúc gần nhất (mặc định 10), xóa staging và artifact của batch cũ, đồng thời bảo vệ batch `RUNNING`. Lệnh mặc định chỉ liệt kê; muốn xóa thật phải truyền cờ xác nhận.



# Chương 4. TRIỂN KHAI

## 4.1. Bản đồ module

Mã nguồn được chia thành nhiều module nhỏ, mỗi module đảm nhận một trách nhiệm, nhờ đó có thể kiểm thử từng phần mà không cần dựng toàn bộ quy trình.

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

Tách `rules.py` khỏi `transform.py` cho phép kiểm thử quy tắc mà không cần bản ghi đầy đủ; tương tự, tách `retry.py` khỏi `db.py` cho phép kiểm thử chính sách thử lại bằng hàm giả.

## 4.2. Giao diện dòng lệnh

Quy trình được chạy bằng `python -m etl`, với các lệnh chính như sau:

**Bảng 4.2: Các lệnh CLI**

| Lệnh | Mục đích | Tham số tiêu biểu |
|---|---|---|
| `run` | Chạy một batch ETL | `--config`, `--mode`, `--chaos` |
| `doctor` | Kiểm tra môi trường | `--config`, `--json` |
| `verify` | Kiểm chứng sau nạp | `--batch-id`, `--config` |
| `dq-trend` | Xem điểm chất lượng các batch gần nhất | `--last` |
| `trace` | Truy vết sinh viên hoặc giao dịch | `--ma-sv`, `--ma-giao-dich` |
| `retention` | Dọn batch cũ | `--keep`, `--dry-run` |

Mã thoát bằng 0 khi lệnh thành công và khác 0 khi thất bại. Nhờ quy ước này, kịch bản nghiệm thu phân biệt được một batch thất bại đúng thiết kế với một lệnh hỏng. Ví dụ:

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl doctor --config config/etl.yaml
```

## 4.3. Cấu hình

Cấu hình được đọc từ YAML, sau đó ghi đè bằng biến môi trường. Thứ tự ưu tiên là giá trị mặc định trong mã, giá trị trong YAML, rồi giá trị trong biến môi trường; nhờ vậy cùng một tệp cấu hình có thể chạy trên nhiều môi trường.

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

Thay vì đặt mật khẩu trong YAML, quy trình đọc `SOURCE_PASSWORD`, `TARGET_PASSWORD` hoặc tệp được trỏ bởi biến môi trường. Lệnh `doctor` chỉ kiểm tra sự hiện diện của các biến này, không in giá trị.

## 4.4. Giao dịch và cuộn lại

Hai loại ghi được tách khỏi nhau. **Ghi vận hành** (`etl_batch`, `etl_reject` và artifact) dùng kết nối riêng ở chế độ tự cam kết, nhờ đó thông tin lỗi vẫn còn khi giao dịch nạp thất bại. **Ghi dữ liệu phân tích** (`dim_sinh_vien`, `fact_thanh_toan`) nằm trong cùng một giao dịch, chiều trước sự kiện sau; nếu bảng sự kiện lỗi thì chiều cũng cuộn lại.

Trong cùng giao dịch, phiên bản cũ phải được đóng trước khi phiên bản mới được chèn. Làm ngược lại sẽ vi phạm tạm thời ràng buộc "một phiên bản mở" và cơ sở dữ liệu có thể từ chối câu lệnh. Chế độ `mid_load` dùng để kiểm chứng trường hợp batch lỗi giữa chừng; Chương 5 cho thấy số dòng chiều và sự kiện không đổi.

## 4.5. Nạp theo lô với `executemany`

Gọi một câu lệnh chèn cho mỗi dòng tạo chi phí lớn, bởi mỗi lần là một vòng trao đổi qua mạng, một lần phân tích câu lệnh và một lần ghi log. Quy trình dùng `executemany` theo lô 1.000 dòng:

```python
_BATCH_SIZE = 1000


def _executemany_chunks(cursor, sql, rows, chunk_size=_BATCH_SIZE):
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start:start + chunk_size]
        cursor.executemany(sql, chunk)
```

Kích thước lô là điểm cân nhắc giữa số vòng trao đổi, bộ nhớ và thời gian giữ khóa. Với dữ liệu mẫu 10.000 dòng, lô 1.000 cho thông lượng nạp gần 9.000 dòng/giây (Chương 5). Cần lưu ý rằng `executemany` không tự chia nhỏ câu lệnh; nếu một lô vi phạm ràng buộc, toàn bộ lô bị từ chối và giao dịch cuộn lại. Với dữ liệu đã qua kiểm tra, trường hợp này được xem là bất thường và cần điều tra.

## 4.6. Thuật toán SCD Type 2

### 4.6.1. Các bước xử lý

Với mỗi sinh viên, thuật toán thực hiện các bước sau:

1. Chuẩn hóa mã rồi tìm toàn bộ lịch sử phiên bản của mã đó.
2. Nếu chưa có phiên bản nào, chèn phiên bản 1 với `valid_from` bằng `source_updated_at` (hoặc thời điểm nạp nếu nguồn không có), `valid_to = NULL`, `is_current = 1`, `version = 1`.
3. Nếu đã có, so sánh `source_updated_at` với phiên bản đang mở.
4. Khi thời điểm đến nhỏ hơn hoặc bằng, bỏ qua và ghi `STALE_RECORD`.
5. Khi bản ghi mới hơn nhưng thuộc tính không đổi, bỏ qua mà không ghi reject.
6. Khi bản ghi mới hơn và có thuộc tính thay đổi, đóng phiên bản đang mở bằng `valid_to` là thời điểm chuyển tiếp và `is_current = 0`, sau đó chèn phiên bản mới với `version` tăng một, `valid_from` là thời điểm chuyển tiếp, `valid_to = NULL`, `is_current = 1`.

Thời điểm chuyển tiếp lấy bằng `source_updated_at` của bản ghi đến. Nếu giá trị này nhỏ hơn hoặc bằng `valid_from` của phiên bản đang mở, thuật toán cộng thêm một microsecond để khoảng hiệu lực luôn dương. Tình huống này xảy ra khi nguồn có hai bản ghi trong cùng một microsecond hoặc khi đồng hồ nguồn bị lùi.

### 4.6.2. Minh họa

Giả sử `SV001` có phiên bản 1 với `valid_from = 2025-01-11 08:00:00`, `valid_to = NULL`, `is_current = 1`. Nguồn cập nhật họ tên tại `2025-07-01 09:00:00`; sau khi nạp, chiều có hai dòng:

**Bảng 4.4: Kết quả SCD2 sau một lần cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

**Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2**

![Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2](figures/fig-4-1.png)

Đây là kết quả thật của một lần chạy được báo cáo ở Chương 5. `student_sk` của phiên bản mới là 52 vì khóa thay thế là số tự tăng trên toàn bảng và các sinh viên khác đã được chèn trước đó; khóa thay thế không cần liên tục theo khóa nghiệp vụ, chỉ cần duy nhất.

### 4.6.3. Chọn phiên bản cho bảng sự kiện

Quy trình chọn phiên bản có khoảng hiệu lực chứa ngày giao dịch tại 00:00:00. Nếu không có phiên bản như vậy, quy trình chọn phiên bản sớm nhất khi giao dịch xảy ra trước phiên bản đầu tiên, hoặc phiên bản muộn nhất khi giao dịch xảy ra sau phiên bản cuối cùng. Hai trường hợp dự phòng này tránh việc giao dịch bị loại chỉ vì chiều chưa có lịch sử đầy đủ.

Dùng ngày giao dịch thay vì thời điểm nạp là một quyết định quan trọng: nếu dùng thời điểm nạp, mọi giao dịch cũ sẽ trỏ đến phiên bản mới nhất và làm mất ý nghĩa của SCD2.

## 4.7. Khóa tương tranh và thử lại

Khóa được lấy trước khi batch được tạo và giải phóng trong khối `finally`:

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

Khóa tư vấn gắn với phiên kết nối; nếu tiến trình bị kill hoặc kết nối đứt, máy chủ tự giải phóng, tránh trạng thái treo thường gặp ở khóa dựa trên bảng [4]. Khi không lấy được khóa, quy trình vẫn ghi một dòng batch `FAILED` bằng kết nối riêng.

Chỉ bốn mã lỗi được thử lại: `1205` (khóa chờ quá hạn), `1213` (deadlock), `2006` và `2013` (mất kết nối). Thời gian chờ được tính như sau:

```text
cap   = min(max_delay, base_delay * 2^(n-1))
delay = ngẫu nhiên trong khoảng [cap/2, cap]
```

Nhiễu ngẫu nhiên tránh việc nhiều tiến trình cùng thử lại và làm tái diễn deadlock. Số lần thử mặc định là ba; hết lượt thì ném `RetryExhaustedError`. Cần nhấn mạnh rằng thử lại không thay thế việc sửa lỗi: nếu batch lỗi vì dữ liệu sai, thử lại chỉ làm chậm thất bại.

## 4.8. Kiểm chứng sau nạp

Lệnh `verify` chạy năm kiểm tra đã mô tả ở Chương 3. Điểm đáng lưu tâm là checksum: khi nạp, quy trình tính SHA-256 trên chuỗi `ma_giao_dich`, `ma_sv`, `so_tien` của toàn bộ sự kiện thuộc batch và ghi vào `verify_baseline.json`; khi kiểm chứng, quy trình tính lại và so sánh. Cách này phát hiện cả những thay đổi nhỏ về số tiền hoặc mã giao dịch mà phép đếm số dòng không phát hiện.

Giới hạn của checksum nằm ở chỗ nó chỉ đúng khi dữ liệu không bị sửa có chủ ý sau khi nạp. Nếu người vận hành sửa trực tiếp bảng sự kiện, checksum báo lệch; đây là hành vi mong muốn, vì kho đã bị thay đổi ngoài quy trình.

## 4.9. Tổ chức kiểm thử

Bộ kiểm thử chia hai nhóm bằng pytest marker [5]. **Kiểm thử thuần** không kết nối cơ sở dữ liệu, kiểm tra quy tắc chuẩn hóa, phân loại lỗi, tính điểm chất lượng, cấu hình, xử lý CSV và các hàm thuần. **Kiểm thử tích hợp** kết nối MySQL, kiểm tra nạp, SCD2, khóa, thử lại, watermark, kiểm chứng và các tình huống lỗi. Trên máy tham chiếu, nhóm thuần mất khoảng 34 giây, nhóm tích hợp khoảng 58 giây.

Kiểm thử tích hợp có thể làm hỏng dữ liệu dùng chung nếu chạy nhầm lược đồ, nên có ba lớp bảo vệ. **Lớp biến môi trường:** mọi kiểm thử truy cập cơ sở dữ liệu đều yêu cầu `ETL_TEST_ISOLATED=1`. **Lớp khóa cách ly:** bộ kiểm thử lấy khóa tư vấn `thhtck.pytest.isolation` để ngăn hai phiên chạy đồng thời. **Lớp giám sát kết nối:** một fixture thay thế hàm kết nối của `pymysql` để ghi lại mọi kết nối; nếu kiểm thử không được đánh dấu mà vẫn kết nối, fixture báo lỗi ngay. Cơ chế này được gọi là "tripwire" vì nó phát hiện vi phạm thay vì để lọt.

Ngoài ba lớp trên, bộ kiểm thử còn chụp ảnh dữ liệu của các bảng đích và nguồn trước khi chạy, sau đó khôi phục, bảo đảm mỗi kiểm thử bắt đầu từ một trạng thái xác định.

Kịch bản nghiệm thu T01-T16 là lớp kiểm chứng cuối cùng: chạy toàn bộ bộ kiểm thử, hai lần nạp sạch, ba tình huống lỗi, các lệnh truy vết và kiểm tra chất lượng. Kịch bản yêu cầu `ETL_TEST_ISOLATED=1` và từ chối chạy trên lược đồ không được đánh dấu.



# Chương 5. KIỂM THỬ VÀ KẾT QUẢ

## 5.1. Môi trường đo

Số liệu trong chương này được tạo trên máy Windows 11, Python 3.12.7 và MySQL 8.0 trong Docker, với mã nguồn của phiên bản đi kèm báo cáo. Hai lược đồ đo là `payment_rpt` và `edu_dw_rpt`, được dựng từ chính các tệp trong `sql/` và không liên quan đến lược đồ dùng chung `payment_db`, `edu_dw`.

**Bảng 5.1: Thông tin môi trường đo**

| Thành phần | Giá trị |
|---|---|
| Hệ điều hành | Windows 11 Home, phiên bản 10.0.26300 |
| Python | 3.12.7 |
| MySQL | 8.0 trong Docker, cổng 127.0.0.1:3306 |
| Lược đồ nguồn / đích | `payment_rpt` / `edu_dw_rpt` |
| Số dòng nguồn | 60 sinh viên, 60 giao dịch |
| Công cụ dựng lược đồ | `sql/source/01_schema.sql`, `02_seed.sql`; `sql/warehouse/01_schema.sql`, `02_incremental.sql`, `02_scd2.sql` |

Dùng lược đồ tách biệt là yêu cầu bắt buộc: kịch bản nghiệm thu từ chối chạy nếu thiếu `ETL_TEST_ISOLATED`, còn bộ kiểm thử tích hợp có cơ chế giám sát kết nối. Nhờ đó, các con số dưới đây có thể tái lập mà không ảnh hưởng dữ liệu của người khác.

## 5.2. Kết quả bộ kiểm thử tự động

**Bảng 5.2: Kết quả chạy bộ kiểm thử**

| Phạm vi | Kết quả | Thời gian pytest | Thời gian thực tế |
|---|---|---|---|
| Toàn bộ | 457 passed, 16 skipped | 93,51 giây | khoảng 95 giây |
| Kiểm thử thuần | 317 passed, 1 skipped, 155 deselected | 34,17 giây | khoảng 36 giây |
| Kiểm thử tích hợp | 140 passed, 15 skipped, 318 deselected | 57,77 giây | khoảng 60 giây |

Tổng số kiểm thử thu thập là 473; không có kiểm thử nào thất bại. Mười sáu kiểm thử bị bỏ qua phụ thuộc môi trường hoặc tính năng không bật trong cấu hình đo, nên không được tính là đạt trong nghiệm thu. Nhóm thuần chiếm khoảng 67% số kiểm thử và chạy trong 34 giây, cho phép lặp lại nhanh; nhóm tích hợp kiểm tra những hành vi chỉ xuất hiện khi có cơ sở dữ liệu thật.

## 5.3. Kết quả nghiệm thu T01-T16

Trên lược đồ tách biệt, kịch bản nghiệm thu chạy với cấu hình sinh tự động và cho kết quả 16 đạt, 0 thất bại, 0 bỏ qua, mã thoát 0; thời gian chạy khoảng 100 giây.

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

Ba kịch bản lỗi chứng minh hành vi quan trọng nhất: thất bại nhưng không làm hỏng dữ liệu. T05 ghi batch `FAILED` và không nạp dòng nào, cho thấy lỗi kết nối được phát hiện trước khi giao dịch dữ liệu mở. T06 dừng với `INVALID_HEADER` và nêu rõ tiêu đề mong đợi so với tiêu đề nhận được; staging không đổi, nghĩa là dữ liệu sai không lọt vào tầng staging. T07 lỗi sau khi một phần dữ liệu đã được ghi, nhưng số dòng chiều và sự kiện không đổi, chứng minh giao dịch cuộn lại đúng.

## 5.4. Một batch thật và các số đếm

Lần chạy sạch đầu tiên tạo batch `09f1e0f0-6566-49c1-9659-ce660432c9b6`, được dùng làm ví dụ xuyên suốt báo cáo.

**Bảng 5.4: Số đếm của batch `09f1e0f0-6566-49c1-9659-ce660432c9b6`**

| Chỉ số | Sinh viên | Thanh toán | Tổng |
|---|---|---|---|
| Số dòng đọc từ nguồn | 60 | 60 | 120 |
| Số dòng hợp lệ | 51 | 47 | 98 |
| Số dòng bị loại | 9 | 13 | 22 |
| Số dòng chèn vào kho | 51 | 47 | 98 |
| Số dòng cập nhật | 0 | 0 | 0 |
| Số dòng bỏ qua | 0 | 0 | 0 |

Batch kết thúc `SUCCESS`. Số dòng staging sau batch là 120 cho mỗi nguồn, khớp số dòng đọc; số dòng chiều là 51 và sự kiện là 47, khớp số dòng hợp lệ. Cần lưu ý rằng "inserted=98" trong `etl_batch` là tổng của 51 dòng chiều và 47 dòng sự kiện, không phải số dòng của một bảng vật lý.

### 5.4.1. Lần chạy thứ hai và tính lặp lại

Lần chạy thứ hai tạo batch `c37b216a-742d-45d6-a5e5-0e607f9d9037` với inserted=0, updated=0, skipped=98; số dòng chiều và sự kiện không đổi. Tuy vậy, `etl_batch` ghi `rejected=120`, không phải 22. Sự khác biệt này cần được giải thích để không bị hiểu nhầm là lỗi.

Trong lần chạy thứ hai, 98 bản ghi đến đều đã tồn tại với cùng `source_updated_at`. Quy trình không ghi đè mà ghi mỗi bản ghi một dòng `STALE_RECORD` vào `etl_reject`, nên tổng reject là 22 reject biến đổi cộng 98 stale, bằng 120. Ba nguồn số liệu `etl_batch.rejected`, số dòng `etl_reject` và số dòng `rejects.csv` đều bằng 120. Riêng `counts.json` giữ 22 vì tệp này chỉ đếm reject ở giai đoạn biến đổi, theo đúng hợp đồng artifact.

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

Sự khớp nhau của ba nguồn là bằng chứng reject không bị thất lạc giữa các tầng. Đây có lẽ là một trong những điểm dễ sai nhất khi thiết kế ETL, bởi reject có thể phát sinh ở cả giai đoạn biến đổi lẫn giai đoạn nạp.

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

Độ hợp lệ thấp nhất vì dữ liệu mẫu được thiết kế có chủ đích chứa nhiều lỗi. Trong hệ thống thật, con số này cần được theo dõi theo thời gian: nếu giảm đột ngột, có thể nguồn đã đổi định dạng hoặc quy trình nhập liệu có vấn đề.

Chính sách ngưỡng trong lần chạy này là `warn`. Chiều `validity` vi phạm ngưỡng nhưng batch vẫn tiếp tục và vi phạm được ghi trong báo cáo. Nếu chính sách là `fail`, quy trình sẽ dừng trước khi nạp chiều và sự kiện. Việc tách "phát hiện" khỏi "quyết định" cho phép người vận hành chọn mức nghiêm ngặt phù hợp với từng giai đoạn.

**Bảng 5.7: Số dòng bị loại theo mã trong batch đầu tiên**

| Mã lỗi | Số dòng | Mã lỗi | Số dòng |
|---|---|---|---|
| `DUPLICATE` | 4 | `INVALID_PAYMENT_ID` | 1 |
| `FUTURE_DATE` | 2 | `INVALID_SEMESTER` | 1 |
| `INVALID_AMOUNT` | 2 | `INVALID_STATUS` | 1 |
| `INVALID_DATE` | 4 | `INVALID_STUDENT_ID` | 1 |
| `MISSING_REQUIRED_FIELD` | 4 | `ORPHAN_STUDENT` | 2 |
| **Tổng** | **22** | | |

Ngoài ra có một cảnh báo `INVALID_EMAIL`: dòng vẫn được giữ, email đặt NULL, và cảnh báo không tính vào tổng reject. Phân bố này phản ánh cấu trúc dữ liệu mẫu: bốn dòng trùng, bốn dòng thiếu trường, bốn dòng sai ngày, hai dòng sai số tiền, hai dòng mồ côi cùng các lỗi đơn lẻ. Mỗi dòng bị loại đều truy được về đúng số dòng trong nguồn nhờ `row_no`.

## 5.6. Ảnh hưởng của SCD Type 2

Thí nghiệm SCD2 được thực hiện trên hai lược đồ `payment_scd2rpt` và `edu_dw_scd2rpt`. Ở bước một, dữ liệu gốc được nạp bằng batch `c36c35b9-7192-4e11-9d80-ae990a76379d`, kết thúc `SUCCESS` với 51 sinh viên và 47 giao dịch.

**Bảng 5.8: Trạng thái `SV001` trước khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | NULL | 1 | 1 |

Bước hai, họ tên được sửa thành `Trần Văn Ngân (cập nhật)` và `updated_at` được đặt thành `2025-07-01 09:00:00`, rồi quy trình chạy lại. Batch `f3c131e9-1ad5-420b-b275-2fba501a9cf2` kết thúc `SUCCESS` với inserted=0, updated=1, skipped=50.

**Bảng 5.9: Trạng thái `SV001` sau khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

Kết quả cho thấy ba hành vi đúng thiết kế: phiên bản cũ được đóng thay vì bị xóa; phiên bản mới mở với `version = 2` và khóa thay thế mới; tổng số dòng chiều tăng từ 51 lên 52 nhưng số sinh viên vẫn là 51 và số phiên bản đang mở vẫn là 51. Điều này giải thích vì sao báo cáo dùng hai chỉ số "số dòng chiều" và "số sinh viên"; nếu chỉ báo cáo số dòng, người đọc có thể hiểu nhầm rằng có thêm sinh viên mới.

Lần chạy này ghi nhận 50 sinh viên và 47 giao dịch bị bỏ qua, tổng 97 stale, cộng 22 reject biến đổi thành 119 reject. Con số này khác 120 của nghiệm thu vì trong thí nghiệm có một sinh viên thực sự thay đổi nên không bị tính là stale.

## 5.7. Các tình huống lỗi

**Bảng 5.10: Kết quả các tình huống lỗi**

| Tình huống | Cờ | Batch | Trạng thái | Mã lỗi | Ảnh hưởng dữ liệu |
|---|---|---|---|---|---|
| Đích không khả dụng | `target_down` | `dd942074-3341-4f5e-92e4-507a0b64cf31` | `FAILED` | `DB_UNAVAILABLE` | dim và fact không đổi |
| Tiêu đề CSV sai | `bad_header` | `ad3d3134-ca39-433e-9a27-4c4287957842` | `FAILED` | `INVALID_HEADER` | stg_sv 180→180 |
| Lỗi giữa quá trình nạp | `mid_load` | `0a6e8a7c-3fa9-4a8d-a6f6-d176abf3d090` | `FAILED` | `UNKNOWN_ERROR` | dim và fact không đổi |

Điểm chung của cả ba tình huống là batch thất bại nhưng dữ liệu phân tích không đổi: khi có sự cố, kho phải giữ trạng thái nhất quán gần nhất thay vì rơi vào trạng thái nửa vời. Ở T06, thông điệp lỗi nêu rõ tiêu đề mong đợi và tiêu đề nhận được, giúp người vận hành sửa tệp nguồn mà không cần đọc mã.

## 5.8. Hiệu năng

Kịch bản benchmark chạy với 10.000 giao dịch và khoảng 1.000 sinh viên trên các lược đồ có hậu tố `_bench`; kết quả được ghi trong `artifacts/bench/benchmark_report.md`.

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

Phân bổ thời gian như sau: thiết lập 0,050 giây; trích xuất sinh viên 0,099 giây; trích xuất thanh toán 0,547 giây; biến đổi sinh viên 0,065 giây; thu thập mã sinh viên 0,021 giây; biến đổi thanh toán 0,364 giây; nạp reject 0,034 giây; nạp chiều và sự kiện 1,224 giây; chất lượng và artifact 0,004 giây; cập nhật bộ đếm 0,008 giây; hoàn tất 0,226 giây.

Nạp chiếm khoảng 39% tổng thời gian và là giai đoạn tốn kém nhất, vì phải đọc lịch sử chiều, đóng phiên bản cũ và chèn dữ liệu. Trích xuất thanh toán chiếm khoảng 18%, cao hơn trích xuất sinh viên gần sáu lần, phản ánh việc đọc MySQL tốn kém hơn đọc CSV. Đây là số liệu của một lần chạy trên máy cá nhân, không phải benchmark chuẩn; giá trị của nó nằm ở tỷ lệ tương đối giữa các giai đoạn.

## 5.9. Độ phủ kiểm thử và giới hạn

Bộ kiểm thử có 473 trường hợp, phân bổ theo nhóm chức năng: cấu hình và nền tảng, quy tắc chuẩn hóa, biến đổi sinh viên và thanh toán, CSV và bảng mã, chất lượng dữ liệu, nạp và SCD2, tính lặp lại, khóa và thử lại, watermark, kiểm chứng, doctor và retention, trace, kịch bản lỗi, cách ly và nghiệm thu. Trọng tâm nằm ở những phần dễ sai: biến đổi, nạp SCD2, tính lặp lại và xử lý lỗi.

Báo cáo không trình bày độ phủ dòng vì môi trường đo không cài công cụ đo độ phủ; thiếu con số phần trăm không đồng nghĩa với việc không kiểm thử. Bộ kiểm thử còn có kiểm thử cho chính cơ chế cách ly: nếu tripwire bị vô hiệu hóa hoặc biến môi trường bị bỏ qua, kiểm thử cách ly sẽ thất bại.

Kết quả đo còn những giới hạn cần nêu rõ: độ phủ dòng chưa được đo; dữ liệu hàng triệu dòng chưa được kiểm thử; môi trường phân tán nhiều máy chưa được thử; mọi thay đổi lược đồ nguồn chưa được bao phủ; và phục hồi sau sự cố phần cứng chưa được kiểm chứng.



# Chương 6. SO SÁNH VỚI CÁC CÔNG CỤ ETL HIỆN CÓ

## 6.1. Mục đích và phạm vi

Chương này đặt giải pháp tự viết trong bối cảnh các công cụ ETL trên thị trường, nhằm trả lời ba câu hỏi: giải pháp tự viết phù hợp với loại bài toán nào, những vấn đề gì các công cụ khác giải quyết mà giải pháp tự viết chưa giải quyết, và khi nào nên chuyển từ tự viết sang mua.

Ba nhóm được đem ra so sánh: **script tự viết** (Python, `pymysql`, không có nền tảng điều phối); **công cụ on-premise** (Informatica PowerCenter, SSIS, Talend, Pentaho, Apache NiFi); và **dịch vụ cloud** (AWS Glue, Azure Data Factory, Google Cloud Dataflow, Fivetran, Matillion, dbt Cloud, Airflow được quản lý). Cần phân biệt ba loại công cụ thường bị gộp chung: di chuyển dữ liệu (Fivetran, Glue, ADF, Dataflow), biến đổi (dbt) và điều phối (Airflow). Kiến trúc hiện đại thường kết hợp cả ba, nên việc so sánh từng công cụ với một quy trình ETL đầu-cuối thực chất là so sánh năng lực thành phần, không phải so sánh một-một.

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

Các tiêu chí không hoàn toàn độc lập: mô hình chi phí ảnh hưởng đến quy mô đội ngũ; khóa nhà cung cấp ảnh hưởng chi phí dài hạn; khả năng quan sát ảnh hưởng thời gian xử lý sự cố. Vì vậy, phần so sánh không cho điểm tổng hợp mà đánh giá theo từng tiêu chí để người đọc cân nhắc theo bối cảnh của mình.

## 6.3. Giải pháp tự viết

Giải pháp trong báo cáo là một quy trình Python vài nghìn dòng, không phụ thuộc nền tảng điều phối. **Điểm mạnh:** kiểm soát hoàn toàn quy tắc nghiệp vụ, mã lỗi và cách xử lý; không tốn chi phí giấy phép; dễ kiểm thử vì logic nằm trong các hàm thuần; minh bạch, có thể đọc toàn bộ luồng trong vài tệp; phù hợp với bài toán nhỏ và trung bình. **Điểm yếu:** không có connector sẵn, mỗi nguồn mới phải viết bộ trích xuất riêng; không có giao diện quản trị; không có điều phối và cảnh báo tích hợp; khó mở rộng ngang vì chỉ chạy một tiến trình trên một máy; gánh nặng bảo trì thuộc về đội; thiếu lineage, catalog, phân quyền và kiểm toán truy cập. Những điểm yếu này là hệ quả của phạm vi chứ không hẳn là lỗi thiết kế; câu hỏi đúng hơn là với bài toán cụ thể này, những tính năng còn thiếu có thực sự cần thiết hay không.

## 6.4. Công cụ on-premise

### 6.4.1. Informatica PowerCenter

Informatica PowerCenter là nền tảng ETL lâu đời, có môi trường phát triển trực quan, kho connector rộng, khả năng biến đổi phức tạp, quản lý siêu dữ liệu và nhiều tính năng quản trị doanh nghiệp [12]. Thế mạnh của nó nằm ở connector cho cơ sở dữ liệu, tệp, ứng dụng và mainframe, khả năng xử lý khối lượng lớn, lineage và đội tư vấn rộng. Đổi lại, chi phí giấy phép cao và thường phải thương lượng theo dự án, cấp phép phức tạp, cần đào tạo chuyên sâu, tùy biến phụ thuộc nhà cung cấp và việc chuyển đổi tốn kém vì logic nằm trong metadata độc quyền. Nền tảng này phù hợp với tổ chức lớn, nhiều nguồn, có yêu cầu quản trị và kiểm toán cao, đội ETL chuyên trách và ngân sách phần mềm ổn định.

### 6.4.2. SQL Server Integration Services

SSIS đi kèm SQL Server và mạnh trong hệ sinh thái Microsoft, với khả năng tích hợp SQL Server, Azure SQL, Excel và tệp phẳng; việc điều phối được giao cho SQL Server Agent [13]. Chi phí được xem là hợp lý nếu tổ chức đã có giấy phép SQL Server, hiệu năng tốt trong nội bộ Microsoft và cộng đồng lớn. Hạn chế nằm ở connector ngoài hệ sinh thái Microsoft, việc triển khai và quản lý gói khá phức tạp, khó kiểm thử tự động ở mức đơn vị và phụ thuộc phiên bản SQL Server. Công cụ này phù hợp với tổ chức đã chuẩn hóa trên Microsoft, có nguồn chủ yếu là SQL Server và tệp, đội quen Windows và .NET.

### 6.4.3. Talend Data Integration

Talend có cả phiên bản mã nguồn mở lẫn thương mại, môi trường thiết kế trực quan, sinh mã Java và kho connector lớn [14]. Bản mở giúp bắt đầu với chi phí thấp; connector phong phú, khả năng sinh mã cho phép tùy biến và có lộ trình nâng cấp lên doanh nghiệp. Điểm trừ là sự khác biệt giữa bản mở và bản thương mại, hiệu năng phụ thuộc mã sinh ra cùng cấu hình, việc quản lý nhiều job lớn khá phức tạp và chi phí bản doanh nghiệp tăng theo quy mô. Talend thích hợp với tổ chức muốn khởi đầu bằng mã nguồn mở nhưng cần lộ trình lên doanh nghiệp và có nhiều nguồn dữ liệu.

### 6.4.4. Pentaho Data Integration

Pentaho, còn được gọi là Kettle, là công cụ ETL mã nguồn mở với giao diện kéo-thả, phổ biến trong trường học và doanh nghiệp vừa [15]. Chi phí thấp cho các nhu cầu cơ bản, giao diện trực quan, hỗ trợ nhiều định dạng tệp và cơ sở dữ liệu, cộng đồng lớn là những điểm mạnh. Về phía hạn chế, hiệu năng giảm khi dữ liệu lớn, một số connector và tính năng quản trị chỉ có ở bản thương mại, kiểm thử tự động và CI/CD còn hạn chế, tài liệu lại phân mảnh giữa các phiên bản. Công cụ phù hợp với tổ chức vừa và nhỏ, trường học hoặc dự án thử nghiệm cần một công cụ trực quan với chi phí thấp.

### 6.4.5. Apache NiFi

NiFi tập trung vào luồng dữ liệu và được thiết kế cho việc di chuyển, xử lý dữ liệu theo thời gian thực; thế mạnh của nó là định tuyến, biến đổi và giám sát luồng [16]. Là mã nguồn mở, NiFi có giao diện trực quan, xử lý tốt streaming và dữ liệu bán cấu trúc, truy vết dữ liệu qua từng bước và hỗ trợ nhiều giao thức. Ngược lại, biến đổi hàng loạt phức tạp không phải sở trường của NiFi, quản lý luồng lớn dễ rối, người dùng cần hiểu back-pressure và công cụ không có mô hình kho dữ liệu. NiFi phù hợp với tổ chức cần thu thập, định tuyến dữ liệu từ nhiều nguồn, đặc biệt là log, sự kiện hoặc dữ liệu cảm biến, hơn là xây kho phân tích.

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

Bảng chỉ mang tính định hướng; đánh giá cụ thể còn phụ thuộc phiên bản, cấu hình và kỹ năng đội ngũ. Một công cụ được xem là "mạnh" vẫn có thể là lựa chọn sai nếu đội không có kinh nghiệm với nó.

## 6.5. Dịch vụ cloud

### 6.5.1. AWS Glue

AWS Glue là dịch vụ ETL được quản lý, chạy trên Apache Spark, có catalog dữ liệu, trình sinh mã, job theo lịch và tích hợp với S3, Redshift, Athena cùng Lake Formation [6]. Chi phí được tính theo thời gian xử lý của job (DPU-giờ) và các thành phần liên quan, thay vì mua giấy phép phần mềm. Điểm mạnh là không phải quản lý hạ tầng, tự mở rộng theo job, tích hợp sâu với hệ sinh thái AWS và hỗ trợ Spark, Python, SQL. Về hạn chế, chi phí khó dự đoán nếu job chạy lâu hoặc cấu hình sai, cold start đáng kể với job nhỏ, gỡ lỗi Spark phức tạp hơn script tuần tự và có phụ thuộc AWS. Glue phù hợp với tổ chức đã dùng AWS, có dữ liệu lớn hoặc bán cấu trúc, cần mở rộng linh hoạt và chấp nhận chi phí theo mức dùng.

### 6.5.2. Azure Data Factory

Azure Data Factory là dịch vụ tích hợp dữ liệu được quản lý của Microsoft, cung cấp pipeline trực quan, hoạt động sao chép, luồng dữ liệu dựa trên Spark và tích hợp với hệ sinh thái Azure [7]. Chi phí trả theo số lần chạy hoạt động, thời gian luồng dữ liệu, thời gian integration runtime tự lưu trữ và các thành phần liên quan. Giao diện trực quan, connector rộng cho cả on-premise lẫn cloud, tích hợp Synapse, Databricks, SQL Database, hỗ trợ tham số hóa và CI/CD là những điểm cộng. Đổi lại, chi phí tích lũy theo hoạt động và thời gian, pipeline lớn trở nên phức tạp, hiệu năng luồng dữ liệu phụ thuộc cấu hình và mức khóa nhà cung cấp ở mức trung bình đến cao. ADF phù hợp với tổ chức dùng Azure hoặc Microsoft Fabric, cần kết nối cả on-premise và cloud.

### 6.5.3. Google Cloud Dataflow

Dataflow là dịch vụ xử lý luồng và hàng loạt dựa trên Apache Beam, nổi bật ở mô hình lập trình thống nhất cho batch và streaming cùng khả năng tự động mở rộng [8]. Chi phí tính theo tài nguyên tính toán (vCPU-giờ, GB-giờ) và các thành phần liên quan. Mô hình thống nhất, tự mở rộng, xử lý sự kiện muộn và cửa sổ thời gian tốt, tích hợp BigQuery, Pub/Sub và Cloud Storage là các thế mạnh. Hạn chế nằm ở việc phải viết mã theo mô hình Beam, không có kéo-thả, đường cong học tập cao, gỡ lỗi pipeline phân tán khó và phụ thuộc Google Cloud. Dataflow phù hợp với tổ chức cần streaming quy mô lớn, dùng Google Cloud và có đội đủ năng lực về Beam hoặc Spark.

### 6.5.4. Fivetran

Fivetran là dịch vụ di chuyển dữ liệu tập trung vào connector, tự động đồng bộ từ hàng trăm nguồn SaaS, cơ sở dữ liệu và tệp vào kho đích [9]. Chi phí trả theo khối lượng dữ liệu đồng bộ hàng tháng (monthly active rows) và số connector. Connector được bảo trì liên tục, thiết lập nhanh, tự xử lý thay đổi lược đồ, hỗ trợ CDC cho nhiều cơ sở dữ liệu và ít vận hành là những điểm mạnh. Ngược lại, chi phí tăng theo khối lượng, khó tùy biến sâu logic biến đổi, có phụ thuộc nhà cung cấp và dữ liệu phải đi qua hạ tầng Fivetran. Dịch vụ này phù hợp với tổ chức có nhiều nguồn SaaS, muốn giảm vận hành và không cần tùy biến sâu.

### 6.5.5. Matillion

Matillion là nền tảng ETL/ELT thiết kế cho kho dữ liệu đám mây, với giao diện trực quan và cách đẩy biến đổi xuống kho [17]. Chi phí gồm đăng ký theo gói và tài nguyên tính toán (credit), tùy phiên bản và nhà cung cấp cloud. Nền tảng được tối ưu cho kho đám mây; việc đẩy biến đổi xuống kho giúp giảm dữ liệu phải di chuyển, đồng thời hỗ trợ nhiều kho đích cùng các tính năng quản trị và điều phối. Hạn chế là chi phí đăng ký, ít phù hợp với on-premise, phụ thuộc kho đích và cần thời gian đào tạo. Matillion thích hợp với tổ chức dùng Snowflake, BigQuery, Redshift hoặc Databricks, muốn một công cụ trực quan chuyên cho ELT.

### 6.5.6. dbt Cloud

dbt là công cụ biến đổi chứ không trích xuất: người dùng viết phép biến đổi bằng SQL có tổ chức, kèm kiểm thử, tài liệu và quản lý phiên bản; dbt Cloud là bản được quản lý [10]. dbt Core mã nguồn mở miễn phí, còn dbt Cloud tính theo ghế và mức sử dụng tùy gói. Điểm mạnh nằm ở SQL có cấu trúc, dễ kiểm thử, có lineage và tài liệu, tích hợp Git và phù hợp với mô hình ELT. Tuy nhiên, công cụ không trích xuất, cần kho đích có khả năng tính toán và không phù hợp nếu logic phải xử lý ngoài SQL. dbt phù hợp với tổ chức đã có công cụ đưa dữ liệu vào kho, cần một lớp biến đổi có kiểm thử và quản trị.

### 6.5.7. Airflow được quản lý

Airflow là công cụ điều phối chứ không phải ETL: nó cho phép định nghĩa luồng công việc bằng Python, lập lịch, theo dõi và thử lại; các dịch vụ quản lý gồm Amazon MWAA, Google Cloud Composer và Astronomer [11]. Airflow mã nguồn mở miễn phí, còn dịch vụ quản lý tính theo môi trường và tài nguyên. Điều phối linh hoạt, hệ sinh thái operator rộng, giao diện theo dõi, hỗ trợ thử lại, cảnh báo và phụ thuộc là những điểm mạnh. Hạn chế là công cụ không tự trích xuất hay biến đổi, người dùng phải tự viết logic, tự vận hành Airflow khá phức tạp và dịch vụ quản lý có chi phí. Airflow phù hợp với tổ chức có nhiều quy trình cần điều phối, muốn tách điều phối khỏi xử lý dữ liệu.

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

Cần đọc bảng theo từng cột thay vì theo hàng: Fivetran có connector rộng nhưng biến đổi hạn chế; dbt Cloud kiểm thử tốt nhưng không trích xuất. Một kiến trúc hợp lý thường kết hợp nhiều công cụ, ví dụ Fivetran cùng dbt và Airflow, thay vì tìm một công cụ làm tất cả.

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

Giải pháp tự viết không thua kém ở mọi tiêu chí: nó thua về connector, khả năng mở rộng và tính năng quản trị; đổi lại thắng ở chi phí ban đầu, kiểm thử, kiểm soát và minh bạch. Với bài toán 120 dòng và hai nguồn, những điểm thua không quan trọng; với hàng triệu dòng và hàng chục nguồn, chúng trở nên quyết định.

## 6.7. Khi nào tự xây, khi nào mua

### 6.7.1. Nên tự xây khi

- Bài toán nhỏ, ổn định, ít nguồn, khối lượng vừa phải và ít có yêu cầu thay đổi.
- Quy tắc nghiệp vụ đặc thù, khó biểu diễn bằng cấu hình có sẵn của công cụ.
- Yêu cầu kiểm thử tự động cao, trong khi nhiều công cụ trực quan không hỗ trợ tốt.
- Dữ liệu không được phép rời hạ tầng tổ chức.
- Đội ngũ có kỹ năng lập trình và có thể bảo trì mã.
- Mục đích học tập: cần hiểu cơ chế thay vì chỉ vận hành công cụ.

### 6.7.2. Nên mua hoặc dùng dịch vụ khi

- Nhiều nguồn và connector phức tạp; mỗi nguồn SaaS có xác thực, phân trang, giới hạn tần suất và thay đổi lược đồ riêng.
- Khối lượng dữ liệu lớn và tăng nhanh, đòi hỏi mở rộng ngang và xử lý song song.
- Yêu cầu quản trị và kiểm toán cao: lineage, catalog, phân quyền, nhật ký truy cập.
- Đội ngũ mỏng, không có người chuyên trách bảo trì.
- Thời gian ra mắt ngắn, không đủ thời gian xây nền tảng.
- Cần cam kết SLA và kênh hỗ trợ chính thức.

### 6.7.3. Mô hình kết hợp

Nhiều tổ chức chọn kết hợp thay vì đứng hẳn về một cực: Fivetran đưa dữ liệu SaaS vào kho, dbt biến đổi, Airflow điều phối, còn các quy trình đặc thù thì tự viết; hoặc SSIS cho nguồn Microsoft và Python cho phần còn lại. Mô hình này tận dụng điểm mạnh của từng công cụ, đổi lại làm tăng thách thức về tích hợp, quan sát và quản trị.

## 6.8. Chi phí và đội ngũ

Không thể đưa ra con số chi phí cụ thể vì còn phụ thuộc hợp đồng, quy mô, khu vực và thời điểm, nhưng có thể phân tích cơ cấu. **Chi phí giấy phép** trả theo năm hoặc theo dự án, cố định và dễ dự đoán nhưng tăng khi gia hạn hoặc mở rộng. **Chi phí sử dụng** trả theo khối lượng hoặc tài nguyên, linh hoạt nhưng khó dự đoán khi dữ liệu tăng hoặc job chạy lâu do lỗi cấu hình. **Chi phí lao động** gồm phát triển, vận hành, bảo trì và xử lý sự cố; đây thường là khoản lớn nhất và hay bị đánh giá thấp vì không xuất hiện trên hóa đơn. **Chi phí chuyển đổi** gồm viết lại logic, đào tạo lại và gián đoạn, thường cao với công cụ có logic nằm trong metadata độc quyền.

Về đội ngũ, giải pháp tự viết cần người biết lập trình, hiểu cơ sở dữ liệu và đọc log; công cụ trực quan cần người hiểu nghiệp vụ, không nhất thiết phải biết lập trình sâu; dịch vụ cloud cần người hiểu kiến trúc cloud, bảo mật và chi phí. Không lựa chọn nào miễn phí về nhân lực, chúng chỉ khác nhau ở loại kỹ năng.

## 6.9. Nhận định cho bối cảnh đồ án

Trong đồ án môn học, giải pháp tự viết phù hợp vì ba lý do. Thứ nhất, mục tiêu là hiểu cơ chế ETL chứ không chỉ vận hành công cụ; việc tự cài đặt SCD2, watermark, khóa và kiểm chứng giúp hiểu những vấn đề mà công cụ thường che giấu. Thứ hai, quy mô dữ liệu nhỏ nên không cần khả năng mở rộng của nền tảng thương mại; dùng Informatica hay Glue cho 120 dòng rõ ràng là không tương xứng. Thứ ba, tự viết cho phép kiểm thử toàn bộ logic bằng công cụ quen thuộc, phù hợp với yêu cầu môn học.

Tuy vậy, tự viết không phải lựa chọn đúng cho mọi trường hợp. Ở môi trường thực tế, phần lớn tổ chức dùng công cụ có sẵn hoặc dịch vụ cloud, vì chi phí lao động và yêu cầu quản trị lớn hơn nhiều so với một đồ án.


# Chương 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 7.1. Kết quả đạt được

Đề tài đã xây dựng một quy trình ETL hoàn chỉnh cho hai nguồn sinh viên và thanh toán, đáp ứng các mục tiêu đặt ra ở Chương 1.

**Về chức năng**, quy trình thực hiện toàn bộ luồng từ trích xuất, chuẩn hóa, khử trùng lặp, nạp chiều SCD2 và bảng sự kiện, đến ghi reject, tính điểm chất lượng, kiểm chứng sau nạp và dọn dẹp. Ba chế độ chạy, ba tình huống lỗi mô phỏng và một giao diện dòng lệnh thống nhất đều đã được cung cấp.

**Về tính đúng đắn**, lần chạy thứ hai không làm thay đổi số dòng chiều và sự kiện, qua đó chứng minh tính lặp lại. Cả ba tình huống lỗi đều kết thúc với dữ liệu phân tích không đổi, chứng minh giao dịch và cơ chế cuộn lại hoạt động đúng. Thí nghiệm SCD2 cho thấy phiên bản cũ được đóng thay vì bị xóa, còn phiên bản mới được mở với số phiên bản tăng.

**Về kiểm chứng**, bộ kiểm thử có 473 trường hợp, trong đó 457 đạt và 16 bỏ qua; kịch bản nghiệm thu T01-T16 đạt 16/16 trên lược đồ tách biệt. Các con số này được ghi lại trong artifact của từng lần chạy, không phải ước lượng.

**Về hiệu năng**, benchmark 10.000 giao dịch cho thông lượng nạp gần 9.000 dòng/giây và bộ nhớ đỉnh 67,2 MiB trên máy cá nhân, đủ cho quy mô bài toán và còn dư địa để tăng.

**Về hiểu biết**, đề tài đã hệ thống hóa các khái niệm nền tảng như ETL và ELT, SCD, watermark, idempotency, kiểm toán batch và khóa tương tranh, rồi gắn chúng với những quyết định cụ thể trong mã nguồn. Đây có lẽ là kết quả quan trọng nhất về mặt học tập, vì nó cho phép áp dụng vào bài toán khác thay vì chỉ ghi nhớ định nghĩa.

## 7.2. Hạn chế

**Thứ nhất, quy mô dữ liệu nhỏ.** Phép đo chính chạy trên 120 dòng; benchmark dừng ở 10.000 giao dịch. Chưa có bằng chứng về hành vi khi dữ liệu lên hàng triệu dòng, đặc biệt là thời gian giữ khóa, bộ nhớ và thời gian nạp.

**Thứ hai, chưa hỗ trợ CDC.** Trích xuất tăng dần dựa trên `updated_at` chứ không dựa trên binlog, nên có thể bỏ sót những thay đổi không cập nhật cột này, ví dụ xóa cứng hoặc cập nhật trực tiếp bằng SQL không qua ứng dụng.

**Thứ ba, chưa xử lý xóa.** Sinh viên bị xóa khỏi nguồn vẫn để lại phiên bản cũ trong kho, không kèm cờ đánh dấu. Lịch sử nhờ vậy được bảo toàn, nhưng báo cáo hiện hành có thể bị hiểu nhầm.

**Thứ tư, chưa có giao diện và phân quyền.** Quy trình chỉ có giao diện dòng lệnh, không phân quyền theo vai trò và không kiểm toán truy cập.

**Thứ năm, chưa đo độ phủ dòng.** Công cụ đo độ phủ không có trong môi trường đo, nên báo cáo chỉ trình bày độ phủ theo chức năng.

Ngoài ra, một số giới hạn thuộc về phạm vi đồ án: chưa triển khai cloud, chưa có điều phối tự động, chưa có cảnh báo khi batch lỗi và chưa mã hóa dữ liệu nhạy cảm.

## 7.3. Hướng phát triển

**Ngắn hạn:** bổ sung đo độ phủ với ngưỡng tối thiểu; gửi cảnh báo khi batch lỗi hoặc điểm chất lượng xuống dưới ngưỡng; thêm lịch chạy định kỳ kèm cơ chế chống chạy trùng; đưa benchmark vào bộ kiểm thử để phát hiện suy giảm hiệu năng.

**Trung hạn:** dùng binlog MySQL để hỗ trợ CDC và bắt thay đổi theo thời gian thực; thêm cột `is_deleted` cùng quy tắc đóng phiên bản để xử lý xóa mềm; mở rộng mô hình với chiều học kỳ, chiều khoa và bảng tổng hợp; chuyển lớp điều phối sang Airflow; đóng gói triển khai bằng Docker Compose.

**Dài hạn:** thiết kế lại bước nạp để chạy song song theo phân vùng, hướng đến hàng triệu dòng; bổ sung lineage, catalog, phân quyền và kiểm toán truy cập; mã hóa hoặc che giấu trường nhạy cảm; tự động phát hiện bất thường theo phân bố dữ liệu thay vì chỉ dựa vào ngưỡng cố định.

## 7.4. Bài học kinh nghiệm

**Hợp đồng dữ liệu phải có trước mã nguồn.** Việc chốt quy tắc chuẩn hóa, mã lỗi và trạng thái batch trong văn bản trước khi viết mã giúp tránh nhiều lần sửa logic, đồng thời cho phép viết kiểm thử độc lập với cách cài đặt.

**Tính lặp lại khó hơn vẻ ngoài.** Chạy lại cùng một tập dữ liệu nghe có vẻ đơn giản, nhưng để làm đúng cần kết hợp khóa nghiệp vụ, so sánh thời điểm nguồn, upsert và ghi nhận stale; thiếu một yếu tố, kết quả sẽ sai trong những tình huống hiếm.

**Reject là dữ liệu, không phải rác.** Bản ghi bị loại cần được lưu đầy đủ, có mã lý do và truy vết về dòng nguồn; khi có sự cố, bảng reject chính là nguồn thông tin chính.

**Kiểm thử hạ tầng kiểm thử là cần thiết.** Cơ chế cách ly và tripwire không kiểm tra nghiệp vụ, nhưng chúng bảo vệ dữ liệu dùng chung và giúp kết quả kiểm thử đáng tin; đây là hạng mục dễ bị bỏ qua nhất trong một dự án nhỏ.

## 7.5. Kết luận

Một quy trình ETL đúng đắn không đơn thuần là việc di chuyển dữ liệu từ A sang B. Nó còn là sự kết hợp của hợp đồng dữ liệu rõ ràng, mô hình đích phù hợp, cơ chế bảo vệ tính lặp lại, kiểm toán đầy đủ và kiểm thử đáng tin cậy. Những yếu tố này không phụ thuộc công cụ; chúng đúng với một script Python nhỏ cũng như với một nền tảng thương mại.

Trong phạm vi của mình, giải pháp đã đáp ứng các mục tiêu đề ra và để lại một bộ bằng chứng có thể kiểm chứng. Những hạn chế đã được nêu rõ cùng hướng phát triển cụ thể, làm cơ sở để tiếp tục mở rộng cho quy mô lớn hơn và nhiều nguồn dữ liệu hơn.

## 7.6. Ghi nhận sử dụng công cụ AI

Trong quá trình soạn tài liệu, rà soát mã nguồn, sinh bảng từ artifact và kiểm tra tính nhất quán giữa báo cáo với `docs/evidence/`, nhóm có dùng trợ lý AI (Claude Code). Công cụ chỉ là phương tiện hỗ trợ: gợi ý cách diễn đạt, đối chiếu số liệu và chỉ ra chỗ thiếu quán giữa các chương. Việc phân tích vẫn do nhóm thực hiện.

Mọi đề xuất của AI đều được đối chiếu với mã nguồn, với tài liệu trong `docs/evidence/` và với lần chạy thật trên lược đồ tách biệt; nhóm không nộp nguyên văn output mà không kiểm chứng. Trách nhiệm về quyết định kiến trúc, lựa chọn thiết kế và số liệu cuối cùng thuộc về nhóm.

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

**Yêu cầu:** Python từ 3.11 trở lên, MySQL từ 8.0 trở lên, các gói trong `requirements.txt` và quyền ghi vào thư mục artifact.

**Dựng cơ sở dữ liệu:**

```bash
docker compose up -d mysql
mysql -h 127.0.0.1 -u root -p < sql/source/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/source/02_seed.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_incremental.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_scd2.sql
```

**Cấu hình:** đặt mật khẩu trong biến môi trường thay vì trong tệp:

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

**Dọn dẹp:** nên chạy thử trước khi xóa:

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
