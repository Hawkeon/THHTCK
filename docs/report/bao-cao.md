<div class="cover">

**HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG**
**VIỆN KHOA HỌC KỸ THUẬT BƯU ĐIỆN**

**BÁO CÁO CUỐI KỲ - NHÓM 27**

# XÂY DỰNG QUY TRÌNH ETL ĐỂ ĐỒNG BỘ VÀ CHUẨN HÓA DỮ LIỆU

**Môn học:** Nhập môn tích hợp hệ thống
**Lớp:** RIPT1305-20261-02
**Giảng viên hướng dẫn:** Nguyễn Huy Trung
**Sinh viên 1:** Nguyễn Tùng Dương, B24DCCC088
**Sinh viên 2:** Phạm Tiến Đạt, B24DCCC058
**Sinh viên 3:** Phan Hải Đức, B24DCCC072
**Địa điểm và ngày:** Hà Nội, ngày 03 tháng 12 năm 2026

</div>

[[PAGEBREAK]]

# LỜI NÓI ĐẦU

Bài thực hành đặt ra yêu cầu tích hợp dữ liệu sinh viên với dữ liệu thanh toán học phí. Khi thông tin nằm ở các hệ thống riêng, cách ghi mã, ngày tháng và trạng thái có thể khác nhau, khiến việc tổng hợp kết quả theo học kỳ gặp khó khăn. Dữ liệu đại học cũng có thể nằm ở thư viện hoặc các phần mềm hành chính khác, nên muốn sử dụng chung cần có quy tắc tích hợp. Trong bài này, nhóm dùng ETL (Extract - Transform - Load) để đọc nguồn, chuẩn hóa rồi nạp dữ liệu vào kho.

Hai nguồn được sử dụng là danh sách sinh viên dạng CSV và bảng giao dịch thanh toán trong MySQL. Ngoài việc nạp được dữ liệu, nhóm kiểm tra khả năng chạy lại, lưu lỗi và tra cứu kết quả của từng batch. Hồ sơ sinh viên được lưu theo SCD Type 2 để có thể xác định thông tin tại thời điểm phát sinh thanh toán.

Báo cáo trình bày từ bài toán, kiến thức cần dùng đến thiết kế, cách triển khai và kết quả kiểm thử. Phần so sánh công cụ giúp nhìn lại lý do chọn cách tự viết; phần cuối nêu những việc chưa làm được và hướng phát triển. Số liệu ở Chương 5 được lấy từ các lần chạy thực tế của phiên bản mã nguồn tại thời điểm đo, trên lược đồ tách biệt với dữ liệu dùng chung. Những kết luận về kết quả được giới hạn theo dữ liệu và tình huống đã kiểm tra.

# PHÂN CÔNG CÔNG VIỆC

Ba thành viên chia việc theo ba tầng của quy trình ETL, mỗi tầng do một người chịu trách nhiệm chính và bàn giao kèm kiểm thử. Ranh giới giữa ba phần được chốt bằng hợp đồng dữ liệu trong `etl/models.py` và `docs/contracts.md`, nhờ đó mỗi người làm việc song song trên nhánh riêng. Trước khi hợp nhất vào `dev`, mỗi thay đổi phải qua bộ kiểm thử tự động và được một thành viên khác đọc lại.

| STT | Họ và tên | MSSV | Vai trò | Phần việc chính | Sản phẩm bàn giao | Tỷ lệ |
|---|---|---|---|---|---|---|
| 1 | Phạm Tiến Đạt | B24DCCC058 | Nhóm trưởng: Trích xuất nguồn (A) | Điều phối chung; hợp đồng dữ liệu (`etl/models.py`, `docs/contracts.md`); trích xuất CSV/MySQL; landing; mã hoá; ổn định nạp lại | `etl/extract.py`, `etl/csv_utils.py`, `docs/contracts.md`, lịch sử merge | 30% |
| 2 | Phan Hải Đức | B24DCCC072 | Biến đổi và chất lượng dữ liệu (B) | Chuẩn hoá; quy tắc kiểm tra; đối chiếu DQ; phân loại reject `etl_reject`; scorecard; kiểm thử biến đổi | `etl/transform.py`, `etl/rules.py`, `etl/dq.py`, `tests/test_transform.py`, `tests/test_dq.py` | 35% |
| 3 | Nguyễn Tùng Dương | B24DCCC088 | Nạp và điều phối (C) | Nạp SCD Type 2; điều phối pipeline; batch audit; verify; doctor; khoá và thử lại; lưu trữ vòng đời; kịch bản nghiệm thu | `etl/load.py`, `etl/pipeline.py`, `etl/verify.py`, `etl/doctor.py`, `scripts/acceptance.py` | 35% |

*Ghi chú: Lớp học phần RIPT1305-20261-02. Nhóm 27.*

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

Bài thực hành yêu cầu tích hợp dữ liệu sinh viên và thanh toán từ hai nguồn khác nhau. Khó khăn là dữ liệu chưa thống nhất: cùng một sinh viên có thể được ghi bằng mã `SV001`, `sv-001` hoặc `1`. Nguồn còn có ngày sai định dạng, số tiền có dấu phân cách, email không hợp lệ và bản ghi trùng. Quy trình cần xử lý những lỗi này trước khi nạp. Nếu một lần chạy thất bại rồi được chạy lại, dữ liệu cũng không được nhân đôi hoặc ghi đè sai.

Từ bài toán trên, nhóm đặt ra bốn yêu cầu: đồng bộ hai nguồn khác định dạng, chuẩn hóa dữ liệu theo cùng quy tắc, giữ nguyên kết quả khi chạy lại và lưu lịch sử thay đổi hồ sơ sinh viên. Lịch sử này cần thiết khi muốn biết sinh viên thuộc lớp nào tại thời điểm phát sinh thanh toán. Chương trình được triển khai trên máy cá nhân với Docker, kèm lệnh kiểm tra môi trường, kiểm chứng dữ liệu sau nạp và bộ kiểm thử tự động.

## 1.2. Hai nguồn dữ liệu

Nguồn thứ nhất là tệp `sinh_vien.csv`, gồm 60 dòng dữ liệu và một dòng tiêu đề (Bảng 1.1). Nhóm chủ động đưa lỗi vào tệp để kiểm tra cách xử lý: mã sai định dạng, họ tên rỗng, ngày sinh không hợp lệ hoặc ở tương lai, email sai, dòng trùng và khoảng trắng thừa. Vì đây là dữ liệu thử có cài lỗi, kết quả không đại diện cho chất lượng dữ liệu sinh viên trong thực tế.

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

Nguồn thứ hai là bảng `thanh_toan` trong MySQL, gồm 60 dòng (Bảng 1.2). Dù MySQL kiểm soát kiểu dữ liệu, bảng vẫn có thể chứa giá trị sai nghiệp vụ, chẳng hạn số tiền bằng 0 hoặc âm. Dữ liệu mẫu còn có mã sinh viên không tồn tại, học kỳ sai định dạng và trạng thái ngoài tập cho phép. Những trường hợp này cần được kiểm tra trong bước biến đổi.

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

**Mục tiêu kỹ thuật:** xây dựng quy trình ETL chạy bằng một lệnh, nhận cấu hình từ YAML và biến môi trường. Chương trình đọc CSV, MySQL vào landing và staging, rồi chuẩn hóa theo hợp đồng dữ liệu. Bản ghi đạt yêu cầu được nạp vào kho hình sao với SCD Type 2 cho chiều sinh viên; bản ghi lỗi được lưu kèm lý do. Nhật ký batch, artifact và điểm chất lượng giúp kiểm tra từng lần chạy. Các lệnh kiểm tra môi trường, kiểm chứng, truy vết và dọn dẹp hỗ trợ vận hành.

**Mục tiêu kiểm chứng:** kiểm thử riêng các hàm xử lý thuần và các thao tác cần kết nối cơ sở dữ liệu; thực hiện các kịch bản nghiệm thu từ đầu đến cuối T01-T16 trên lược đồ tách biệt. Thời gian chạy, số dòng và hiệu năng được ghi từ kết quả thực tế để đối chiếu với yêu cầu.

## 1.4. Phạm vi

**Trong phạm vi:** chương trình xử lý theo lô từ hai nguồn và ghi vào bảy bảng đích, gồm hai bảng staging, hai bảng kho và ba bảng vận hành. Các chức năng được triển khai gồm trích xuất tăng dần theo watermark, lưu lịch sử SCD2 cho `dim_sinh_vien`, tính năm chỉ báo chất lượng dữ liệu và kiểm tra ngưỡng cấu hình. Quy trình còn có kiểm chứng sau nạp, khóa tương tranh, thử lại và dọn dẹp. Bộ kiểm thử tự động cùng kịch bản nghiệm thu được dùng để kiểm tra các chức năng này.

**Ngoài phạm vi:** bài thực hành chưa có giao diện người dùng, hạ tầng cloud hoặc xử lý phân tán. Nhóm cũng chưa triển khai xử lý dữ liệu phi cấu trúc, CDC theo binlog, mô hình OLAP và dashboard, xử lý xóa cứng ở nguồn hoặc mã hóa dữ liệu nhạy cảm. Các chức năng này được ghi nhận là giới hạn của phiên bản hiện tại.

## 1.5. Phương pháp và bố cục

Nhóm thực hiện bốn bước: thống nhất hợp đồng dữ liệu trong `docs/contracts.md`; thiết kế mô hình hình sao và luồng ba tầng; triển khai từng module kèm kiểm thử; chạy thực tế trên lược đồ tách biệt. Kết quả đo được dùng để đối chiếu hành vi chương trình với thiết kế.

Báo cáo gồm bảy chương: Chương 1 giới thiệu bài toán; Chương 2 trình bày kiến thức sử dụng; Chương 3 mô tả thiết kế; Chương 4 giải thích triển khai; Chương 5 báo cáo kiểm thử và kết quả; Chương 6 so sánh công cụ ETL; Chương 7 tổng kết, nêu hướng phát triển. Phụ lục A hướng dẫn chạy, Phụ lục B liệt kê mã lỗi và Phụ lục C nêu điều kiện đạt khi nghiệm thu.

# Chương 2. CƠ SỞ LÝ THUYẾT

## 2.1. ETL và ELT

ETL gồm ba bước: Extract đọc dữ liệu nguồn, Transform làm sạch và chuẩn hóa, Load ghi kết quả vào hệ thống đích. Với ELT, dữ liệu thô được nạp trước rồi mới biến đổi bằng công cụ của hệ thống đích. Hai cách khác nhau ở nơi thực hiện và thời điểm kiểm soát dữ liệu. Khi kho dữ liệu đám mây tách lưu trữ khỏi tính toán, xử lý ngay tại kho có thể giảm việc di chuyển dữ liệu; đây là một lý do để cân nhắc ELT.

Trong bài thực hành, nhóm chọn ETL để kiểm tra dữ liệu trước khi ghi vào kho MySQL. Mục đích là ngăn bản ghi sai đi vào các bảng phân tích và thuận tiện kiểm thử phần biến đổi bằng Python. Nếu dùng ELT, dữ liệu thô sẽ được nạp vào đích trước bước kiểm tra này. Lựa chọn ETL phù hợp với yêu cầu của bài; với hệ thống khác, khả năng xử lý tại đích có thể dẫn đến lựa chọn khác.

## 2.2. Kho dữ liệu, data mart và mô hình hình sao

Theo cách tiếp cận của Inmon [2], kho dữ liệu tích hợp dữ liệu để phục vụ phân tích và giữ tính ổn định sau nạp. Data mart có phạm vi hẹp hơn, thường phục vụ một chủ đề hoặc một nhóm người dùng. Trong mô hình hình sao của Kimball và Ross [1], bảng sự kiện nằm ở trung tâm, chứa phép đo và khóa ngoại; các bảng chiều mô tả đối tượng liên quan. Mô hình này có thể giảm số phép nối và giúp truy vấn dễ viết hơn, nhưng chấp nhận dữ liệu mô tả dư thừa và cần xử lý khi thuộc tính chiều thay đổi.

Bài thực hành sử dụng `dim_sinh_vien` và `fact_thanh_toan` để phân tích dữ liệu sinh viên và học phí. Với phạm vi đó, mô hình được xem là một data mart nhỏ, chưa phải kho dữ liệu cho toàn bộ hoạt động của cơ sở đào tạo.

## 2.3. Khóa nghiệp vụ và khóa thay thế

Khóa nghiệp vụ là mã dùng để nhận diện đối tượng tại nguồn, chẳng hạn `SV001`. Khóa thay thế do kho sinh ra, thường là số nguyên tự tăng. Tài liệu về mô hình chiều [1] phân biệt hai loại khóa này để kho không phụ thuộc hoàn toàn vào cách đánh mã của nguồn; dùng khóa số cũng có thể giúp phép nối hiệu quả hơn. Khi lưu lịch sử SCD2, cùng một khóa nghiệp vụ có thể có nhiều khóa thay thế, tương ứng với các phiên bản theo thời gian.

Trong `dim_sinh_vien`, nhóm dùng `student_sk` làm khóa chính và đặt ràng buộc duy nhất cho `(ma_sv, version)`. Nhờ vậy, một sinh viên có thể có nhiều phiên bản nhưng mỗi phiên bản được nhận diện riêng. Bảng `fact_thanh_toan` dùng khóa ngoại `student_sk` để tham chiếu đúng phiên bản sinh viên.

## 2.4. Làm sạch, chuẩn hóa và khử trùng lặp

Quy tắc xử lý phụ thuộc loại lỗi. Với trường bắt buộc, bản ghi không đạt yêu cầu sẽ bị loại và ghi lý do. Những giá trị có quy tắc sửa rõ ràng được chuẩn hóa trước: `sv-001` chuyển thành `SV001`, còn `XX1` bị loại với mã `INVALID_STUDENT_ID`. Email sai định dạng được xử lý nhẹ hơn: giữ bản ghi, đặt email thành NULL và ghi cảnh báo `INVALID_EMAIL`. Cách này tránh loại cả sinh viên chỉ vì lỗi ở một trường tùy chọn.

Các bước chuẩn hóa gồm cắt và gộp khoảng trắng, chuyển mã sang chữ hoa, chuyển email sang chữ thường, thống nhất định dạng ngày và bỏ dấu phân cách trong số tiền. Quy tắc được ghi tại `docs/mapping.md` và triển khai trong `etl/rules.py`, `etl/transform.py`. Khi kiểm tra một kết quả biến đổi, nhóm có thể đối chiếu trực tiếp với những quy tắc này.

Sau chuẩn hóa, chương trình gom bản ghi theo khóa nghiệp vụ để tìm dữ liệu trùng. Trong mỗi nhóm, bản ghi được sắp xếp giảm dần theo `source_updated_at`, rồi theo `row_no` khi cần phân định. Chỉ bản ghi đầu được giữ; các bản còn lại bị loại với mã `DUPLICATE`. Nhờ có tiêu chí chọn cụ thể, kết quả không phụ thuộc vào thứ tự đọc tệp.

## 2.5. Năm chiều chất lượng dữ liệu

DAMA-DMBOK [3] được dùng làm tài liệu tham khảo về quản lý chất lượng dữ liệu. Các công thức dưới đây là cách nhóm quy định và triển khai trong `etl/dq.py`, không phải công thức trích nguyên từ tài liệu này. Mỗi công thức chỉ đo một khía cạnh cụ thể của dữ liệu trong bài thực hành:

- **Độ đầy đủ:** `1 − ô rỗng / (3 × số sinh viên hợp lệ)`, tính trên ba trường tùy chọn `email`, `lop`, `khoa`.
- **Độ hợp lệ:** `số bản ghi hợp lệ / tổng đầu vào`.
- **Tính duy nhất:** `1 − số DUPLICATE / tổng đầu vào`.
- **Tính nhất quán:** `1 − số ORPHAN_STUDENT / tổng đầu vào`.
- **Tính kịp thời:** `1 − số FUTURE_DATE / tổng đầu vào`.

Cần lưu ý phạm vi của các chỉ báo. Tính nhất quán ở đây chỉ xét thanh toán không có sinh viên tương ứng. Chỉ báo mang tên tính kịp thời chỉ đếm lỗi ngày tương lai, chưa đo độ trễ từ lúc dữ liệu phát sinh đến lúc được cập nhật vào kho. Vì vậy, các điểm số này dùng để theo dõi những lỗi đã quy định trong chương trình, chưa đủ để đánh giá mọi khía cạnh chất lượng dữ liệu. Nhóm còn ghi số dòng trích xuất, số dòng nạp, reject theo mã, thời gian từng bước và thông lượng nạp để tìm nguyên nhân khi kết quả bất thường.

## 2.6. Slowly Changing Dimension

SCD Type 1 ghi đè giá trị cũ nên đơn giản nhưng không giữ lịch sử. SCD Type 2 thêm dòng khi thuộc tính thay đổi, dùng `valid_from`, `valid_to`, `is_current`, `version` để xác định hiệu lực của từng phiên bản. Phiên bản cũ được đóng trước khi mở phiên bản mới. SCD Type 3 lưu giá trị trước trong cột bổ sung, nên chỉ giữ được một mức lịch sử. Dựa trên cách phân loại của Kimball và Ross [1], việc chọn cách nào phụ thuộc nhu cầu xem lại dữ liệu cũ và mức phức tạp có thể chấp nhận khi triển khai.

Nhóm chọn SCD2 cho `dim_sinh_vien` vì cần xác định hồ sơ sinh viên tại thời điểm phát sinh thanh toán. Một phiên bản có hiệu lực tại `t` nếu `valid_from <= t < valid_to`. Khoảng này bao gồm thời điểm bắt đầu nhưng không bao gồm thời điểm kết thúc. Khi bản cũ đóng tại `T` và bản mới mở tại `T`, thanh toán ở mốc `T` chỉ thuộc bản mới. Quy trình nạp và kiểm thử phải bảo đảm mỗi khóa nghiệp vụ có tối đa một phiên bản đang mở.

## 2.7. Tính lặp lại và watermark

Idempotency là yêu cầu chạy lại cùng dữ liệu mà không làm thay đổi kết quả đã có. Điều này cần thiết khi batch bị dừng giữa chừng, lịch chạy bị kích hoạt trùng hoặc người vận hành muốn chạy lại để kiểm tra. Nhóm kết hợp ràng buộc duy nhất trên khóa nghiệp vụ với upsert, thay vì xóa toàn bộ dữ liệu rồi nạp lại. Chương trình so sánh `source_updated_at` để bỏ qua bản ghi cũ và ghi mã `STALE_RECORD`.

Watermark lưu mốc dữ liệu đã xử lý thành công, thường là `updated_at` lớn nhất của lần chạy trước. Mỗi nguồn có một dòng trong `etl_watermark`. Khi đọc tăng dần, chương trình bắt đầu từ `watermark − overlap` để đọc lại một khoảng dữ liệu, giúp nhận các bản ghi đến muộn. Mốc chỉ được cập nhật sau thành công và dùng `GREATEST` để không giảm, trong cùng transaction đánh dấu batch thành công. Vì khoảng đọc chồng lấn chứa cả dữ liệu đã xử lý, bước nạp phải đáp ứng yêu cầu idempotency.

## 2.8. Kiểm toán batch, transaction và khóa tương tranh

Để tra lại một lần chạy, chương trình ghi thời điểm, chế độ, số dòng đọc, số dòng nạp, số dòng loại và trạng thái kết thúc vào `etl_batch`. Batch có các trạng thái `RUNNING`, `SUCCESS`, `FAILED`. Mỗi batch còn có thư mục artifact riêng chứa landing, báo cáo chất lượng, reject, bộ đếm và nhật ký. Những thông tin này được dùng khi tìm lỗi và đối chiếu kết quả nghiệm thu.

Transaction (giao dịch cơ sở dữ liệu) giúp tránh tình trạng kho chỉ được cập nhật một phần. Các thao tác nạp bảng chiều và bảng sự kiện nằm trong cùng một transaction. Nếu nạp lỗi, rollback sẽ hoàn tác những thay đổi chưa commit. Riêng thông tin batch và reject được ghi qua kết nối autocommit để vẫn lưu lại dấu vết lỗi sau khi transaction nạp bị rollback.

Nếu hai tiến trình cùng đọc một watermark rồi cùng nạp, kết quả có thể bị sai. Nhóm dùng khóa tư vấn MySQL (`GET_LOCK`/`RELEASE_LOCK`) để ngăn các lần chạy chồng nhau. Tài liệu MySQL [4] nêu rằng khóa này gắn với phiên kết nối và được giải phóng khi phiên kết thúc. Với lỗi tạm thời, chương trình chỉ thử lại các mã `1205`, `1213`, `2006`, `2013`. Thời gian chờ tăng theo cấp số nhân, kèm thành phần ngẫu nhiên để các tiến trình ít có khả năng thử lại cùng lúc.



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

Luồng dữ liệu được chia thành ba tầng: landing, staging và warehouse. Một tầng điều khiển quản lý quá trình chạy. Nhóm tách các tầng để có thể giữ bản gốc, kiểm tra dữ liệu trung gian và chỉ đưa dữ liệu đã xử lý vào nơi phục vụ phân tích.

**Tầng landing** lưu bản sao nguyên trạng của nguồn trong thư mục `run_<batch_id>`, kèm mã băm để kiểm tra tệp có bị thay đổi hay không. Dữ liệu chưa được biến đổi ở bước này. Khi cần giải thích kết quả nạp, nhóm có thể mở lại đúng đầu vào của batch thay vì đọc nguồn đã cập nhật.

**Tầng staging** chứa dữ liệu thô trong `stg_sinh_vien` và `stg_thanh_toan`. Mỗi dòng có các cột `*_raw`, `batch_id`, `row_no` và `created_at`. Bảng `stg_sinh_vien` lưu thêm `raw_line`, còn `stg_thanh_toan` lưu `raw_json`. Các trường này giúp xác định dòng dữ liệu đến từ đâu khi kiểm tra lỗi hoặc đối chiếu với kho.

**Tầng warehouse** gồm `dim_sinh_vien` và `fact_thanh_toan`, dùng cho truy vấn phân tích. Trước khi vào tầng này, dữ liệu đã được chuẩn hóa, loại trùng và gán khóa thay thế. Landing và staging được giữ để kiểm tra quá trình xử lý, không dùng làm dữ liệu phân tích trong thiết kế hiện tại.

**Tầng điều khiển** gồm `etl_batch`, `etl_reject`, `etl_watermark` và các module Python. Thành phần này điều phối các bước chạy, lưu trạng thái batch, ghi lỗi và quản lý mốc trích xuất tăng dần.

**Hình 3.1: Kiến trúc ba tầng của quy trình ETL**

![Hình 3.1: Kiến trúc ba tầng của quy trình ETL](figures/fig-3-1.png)

Khi bắt đầu, chương trình đọc cấu hình, lấy khóa tương tranh, tạo batch `RUNNING` và thư mục artifact. Nếu chạy tăng dần, chương trình đọc thêm watermark. Dữ liệu từ hai nguồn được lưu vào landing và staging trước khi biến đổi. Phần sinh viên được xử lý trước để thu thập tập mã sinh viên dùng khi kiểm tra thanh toán. Sau đó, chương trình ghi reject, tính điểm chất lượng, kiểm tra ngưỡng và nạp bảng chiều cùng bảng sự kiện trong một transaction. Các bước cuối là đọc lại stale, ghi artifact, kiểm chứng nếu được bật, đánh dấu `SUCCESS`, cập nhật watermark và giải phóng khóa.

Có hai điểm cần giữ đúng thứ tự. Reject phải được ghi trước bước nạp để vẫn còn thông tin tra lỗi nếu nạp thất bại. Ngược lại, watermark chỉ được cập nhật khi batch thành công; nếu cập nhật sớm, lần chạy sau có thể bỏ qua dữ liệu chưa được nạp.

## 3.4. Mô hình dữ liệu

### 3.4.1. Sơ đồ thực thể - liên kết

**Hình 3.2: Sơ đồ thực thể - liên kết rút gọn**

![Hình 3.2: Sơ đồ thực thể - liên kết rút gọn](figures/fig-3-2.png)

Khóa ngoại từ `fact_thanh_toan.student_sk` đến `dim_sinh_vien.student_sk` yêu cầu mỗi sự kiện phải tham chiếu một phiên bản sinh viên có trong kho. Trong bảng chiều, `(ma_sv, version)` được đặt duy nhất để phân biệt phiên bản; chỉ mục `(ma_sv, is_current)` hỗ trợ tìm phiên bản đang mở. Quy trình đóng bản cũ trước khi chèn bản mới giúp duy trì điều kiện mỗi `ma_sv` chỉ có một phiên bản mở. Với bảng vận hành, `etl_reject.batch_id` tham chiếu `etl_batch.batch_id` qua `fk_reject_batch` và dùng `ON DELETE CASCADE`, nên xóa batch sẽ xóa reject đi kèm. Dòng batch được tạo ngay từ đầu, vì vậy vẫn có thể ghi reject khi các bước sau gặp lỗi. `etl_watermark.last_batch_id` được giữ không có khóa ngoại để watermark còn tồn tại sau khi batch cũ bị dọn.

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

Bảng chiều có ràng buộc `UNIQUE (ma_sv, version)`, chỉ mục `(ma_sv, is_current)` và các điều kiện `CHECK (version >= 1)`, `CHECK (is_current IN (0, 1))`, `CHECK (is_current = 0 OR valid_to IS NULL)`. Các ràng buộc này bổ sung kiểm tra ngay tại cơ sở dữ liệu. Kiểu `DATETIME(6)` được dùng thay cho `DATETIME` để phân biệt các phiên bản thay đổi trong cùng một giây, tránh việc làm tròn khiến `valid_to` của bản cũ bằng `valid_from` của bản mới.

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

Ở bảng sự kiện, `UNIQUE (ma_giao_dich)` ngăn một giao dịch thanh toán xuất hiện nhiều lần. Khóa ngoại `fk_fact_tt_student` yêu cầu `student_sk` tham chiếu phiên bản sinh viên tồn tại. Hai điều kiện `CHECK (so_tien > 0)` và `CHECK (trang_thai IN ('SUCCESS', 'PENDING', 'FAILED'))` chặn số tiền không dương và trạng thái không hợp lệ. Như vậy, đích nạp vẫn kiểm tra các ràng buộc chính bên cạnh bước kiểm tra trong Python.

### 3.4.4. Bảng vận hành

Bảng `etl_batch` lưu thông tin của từng lần chạy: `batch_id`, chế độ `run_mode` (`FULL`, `DRY_RUN`, `INCREMENTAL`), trạng thái `status` (`RUNNING`, `SUCCESS`, `FAILED`) và `source_file_hash`. Thời điểm bắt đầu, kết thúc, các bộ đếm `extracted`, `valid`, `rejected`, `inserted`, `updated`, `skipped` và `error_message` giúp đối chiếu batch đã xử lý bao nhiêu dữ liệu, kết thúc ra sao và có lỗi gì.

Bản ghi lỗi được lưu trong `etl_reject` với `reject_id`, `batch_id`, `source`, `row_no`, `raw_record`, `rule_code`, `reason`, `disposition` và `created_at`. Từ đó có thể xác định nguồn, dòng lỗi và cách xử lý. Riêng `etl_watermark` lưu `source_name`, `watermark_at`, `last_batch_id`, `updated_at`; mỗi nguồn có một dòng để theo dõi tiến độ trích xuất.

### 3.4.5. Vì sao chọn mô hình này

Nhóm so sánh ba phương án trước khi chọn mô hình. Bảng phẳng dễ triển khai nhưng lặp thông tin sinh viên và không hỗ trợ SCD2. Mô hình hình sao dùng SCD1 gọn hơn, song khi sinh viên đổi lớp, dữ liệu cũ có thể bị tính lại theo lớp mới. Hình sao dùng SCD2 giữ được lịch sử nên đáp ứng yêu cầu của bài, dù phần nạp phức tạp hơn. Để giảm khó khăn khi triển khai, nhóm gom điều kiện thời gian vào một hàm, bổ sung chỉ mục và cho bảng sự kiện tham chiếu khóa thay thế.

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

Trong luồng thanh toán, chương trình kiểm tra định dạng mã sinh viên trước, rồi mới kiểm tra sinh viên đó có tồn tại hay không. Nếu đảo thứ tự, một mã sai định dạng có thể bị báo là `ORPHAN_STUDENT` thay vì `INVALID_STUDENT_ID`. Phân loại đúng giúp người dùng biết cần sửa mã hay bổ sung sinh viên ở nguồn.

## 3.6. Quy tắc chuẩn hóa

**Nhóm chuỗi:** cắt và gộp khoảng trắng, loại ký tự điều khiển, sau đó kiểm tra độ dài. Mã được chuyển sang chữ hoa và bỏ ký tự phân cách; email được chuyển sang chữ thường. Các bước này giúp những cách nhập khác nhau có cùng dạng chuẩn trước khi so sánh.

**Nhóm ngày:** chấp nhận ba định dạng `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`. Nếu chỉ có ngày, thời điểm được hiểu là 00:00:00. Ngày không tồn tại bị loại với mã `INVALID_DATE`; ngày ở tương lai bị loại với mã `FUTURE_DATE`.

**Nhóm số:** bỏ dấu phân cách hàng nghìn và khoảng trắng, rồi kiểm tra phần còn lại có chỉ gồm chữ số hay không. Số tiền chỉ được chấp nhận khi lớn hơn 0 và không vượt 1 tỷ.

**Nhóm tập giá trị:** kiểm tra học kỳ theo mẫu `^\d{4}-HK[12]$` và trạng thái theo tập `SUCCESS`, `PENDING`, `FAILED`. Giá trị nằm ngoài tập bị loại. Chương trình không tự chọn một giá trị gần giống để thay thế vì có thể làm sai ý nghĩa nghiệp vụ.

Cùng một đầu vào cần cho cùng một kết quả chuẩn hóa, dù chương trình được chạy lại hoặc thứ tự dòng thay đổi. Nhóm kiểm tra yêu cầu này bằng kiểm thử đơn vị và đối chiếu kết quả giữa các lần chạy.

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

Bảng mã lỗi đầy đủ được đặt ở Phụ lục B, kèm tầng phát sinh và hành động xử lý tương ứng.

## 3.8. Thiết kế batch và tính lặp lại

**Hình 3.3: Vòng đời trạng thái của một batch**

![Hình 3.3: Vòng đời trạng thái của một batch](figures/fig-3-3.png)

Mỗi batch bắt đầu ở trạng thái `RUNNING`. Khi hoàn tất các bước, batch chuyển sang `SUCCESS`; nếu gặp lỗi không phục hồi, trạng thái là `FAILED`. Phiên bản hiện tại không bổ sung trạng thái trung gian, để người kiểm tra có thể đọc rõ kết quả của lần chạy.

Để chạy lại mà không làm nhân đôi dữ liệu, nhóm sử dụng ba cách bảo vệ. **Khóa nghiệp vụ** được chuẩn hóa và đặt ràng buộc duy nhất, nên `sv-001` và `SV001` được nhận diện là cùng sinh viên. **Upsert theo thời điểm nguồn** phân biệt bản cũ với bản mới: bản cũ hơn hoặc bằng bị bỏ qua và ghi `STALE_RECORD`; bản mới hơn nhưng thuộc tính không đổi được bỏ qua mà không ghi reject; bản mới hơn và có thay đổi tạo phiên bản SCD2. **Giữ dữ liệu đã nạp** bằng cách không dùng `TRUNCATE` hoặc `DELETE` toàn bộ bảng đích, tránh xóa kết quả cũ khi một lần chạy mới bị lỗi.

Chế độ `FULL` đọc toàn bộ nguồn. `INCREMENTAL` chỉ đọc phần mới hơn watermark sau khi trừ khoảng chồng lấn. Với `DRY_RUN`, chương trình thực hiện trích xuất và biến đổi, vẫn ghi artifact và reject nhưng không nạp bảng chiều, bảng sự kiện. Các chế độ dùng chung quy tắc xử lý cho những bước mà chúng thực hiện.

## 3.9. Kiểm chứng, kiểm tra môi trường và dọn dẹp

**Kiểm chứng sau nạp** gồm năm phép kiểm tra tách khỏi logic nạp. Chương trình đếm sự kiện mồ côi, đối chiếu số dòng sự kiện với số dòng hợp lệ và tìm khóa nghiệp vụ có nhiều phiên bản đang mở. Checksum SHA-256 được tính từ `ma_giao_dich`, `ma_sv`, `so_tien` rồi so với baseline. Chương trình còn kiểm tra mọi `ma_sv` trong sự kiện đều có phiên bản chiều. Các phép kiểm tra này giúp phát hiện sai lệch trên dữ liệu đã nạp mà kiểm thử từng hàm có thể chưa phát hiện.

**Kiểm tra môi trường** gồm bảy mục: cấu hình đủ và đúng kiểu; kết nối MySQL 8.0 trở lên; sự tồn tại của hai lược đồ; các bảng và cột cần thiết; quyền đọc nguồn, ghi đích; dung lượng đĩa; quyền ghi thư mục artifact. Kết quả được xuất dưới dạng văn bản hoặc JSON để người chạy biết cần sửa mục nào. Mật khẩu không được in ra.

**Dọn dẹp** giữ lại N batch đã kết thúc gần nhất, mặc định là 10, đồng thời không xóa batch đang `RUNNING`. Dữ liệu staging và artifact của batch cũ nằm trong phạm vi dọn. Nếu chưa có cờ xác nhận, lệnh chỉ liệt kê nội dung dự kiến xóa để người chạy kiểm tra trước.



# Chương 4. TRIỂN KHAI

## 4.1. Bản đồ module

Mã nguồn được chia thành các module theo công việc cụ thể. Nhờ vậy, nhóm có thể kiểm thử từng phần trước khi chạy toàn bộ quy trình. Bảng dưới đây liệt kê trách nhiệm của các module.

**Bảng 4.1: Bản đồ module**

| Module | Trách nhiệm |
|---|---|
| `etl/config.py` | Đọc YAML, biến môi trường, kiểm tra kiểu |
| `etl/db.py` | Quản lý kết nối MySQL và transaction |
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

Nhóm tách `rules.py` khỏi `transform.py` để có thể kiểm tra từng quy tắc mà chưa cần dựng một bản ghi đầy đủ. Phần thử lại trong `retry.py` cũng được kiểm tra bằng hàm giả, không phụ thuộc kết nối ở `db.py`. Cách chia này giúp tìm lỗi ở từng phần trước khi kiểm tra các phần làm việc cùng nhau.

## 4.2. Giao diện dòng lệnh

Chương trình được gọi qua `python -m etl`. Các lệnh chính và tham số thường dùng được liệt kê trong bảng sau:

**Bảng 4.2: Các lệnh CLI**

| Lệnh | Mục đích | Tham số tiêu biểu |
|---|---|---|
| `run` | Chạy một batch ETL | `--config`, `--mode`, `--chaos` |
| `doctor` | Kiểm tra môi trường | `--config`, `--json` |
| `verify` | Kiểm chứng sau nạp | `--batch-id`, `--config` |
| `dq-trend` | Xem điểm chất lượng các batch gần nhất | `--last` |
| `trace` | Truy vết sinh viên hoặc giao dịch | `--ma-sv`, `--ma-giao-dich` |
| `retention` | Dọn batch cũ | `--keep`, `--dry-run` |

Mã thoát 0 cho biết lệnh thành công; mã khác 0 cho biết lệnh thất bại. Khi nghiệm thu tình huống lỗi, cần xem cả mã thoát lẫn trạng thái batch: một batch có thể thất bại đúng như kịch bản yêu cầu, khác với việc lệnh gặp lỗi ngoài dự kiến. Ví dụ sử dụng:

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl doctor --config config/etl.yaml
```

## 4.3. Cấu hình

Chương trình đọc giá trị mặc định trong mã trước, sau đó đọc YAML và cuối cùng là biến môi trường. Giá trị đọc sau được ưu tiên hơn. Vì vậy, khi đổi môi trường chạy, có thể dùng biến môi trường để thay cấu hình mà không sửa YAML.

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

Mật khẩu được cung cấp qua `SOURCE_PASSWORD`, `TARGET_PASSWORD` hoặc tệp do biến môi trường trỏ tới, thay vì ghi trong YAML. Lệnh `doctor` kiểm tra có đủ thông tin cần thiết hay không nhưng không in giá trị mật khẩu.

## 4.4. Transaction và rollback

Khi nạp vào kho, cần tránh trường hợp bảng chiều đã cập nhật nhưng bảng sự kiện lại nạp thất bại. Nhóm đặt các thao tác ghi `dim_sinh_vien` và `fact_thanh_toan` trong cùng một transaction, nạp chiều trước rồi nạp sự kiện. Nếu một bước lỗi, rollback hoàn tác các thay đổi chưa commit.

Thông tin dùng để tra lỗi được lưu riêng: `etl_batch` và `etl_reject` dùng kết nối autocommit, còn artifact được lưu thành tệp. Cách tách này giúp nhóm vẫn tra được trạng thái batch và bản ghi bị loại sau khi transaction nạp bị rollback.

Với dữ liệu lịch sử, quy trình đóng phiên bản sinh viên đang có hiệu lực trước khi chèn phiên bản mới. Nếu đảo thứ tự, có thể tạm thời xuất hiện hai phiên bản cùng được đánh dấu đang mở và cơ sở dữ liệu sẽ từ chối câu lệnh.

Nhóm dùng chế độ `mid_load` để tạo lỗi giữa quá trình nạp. Kết quả tại Chương 5 cho thấy số dòng bảng chiều và bảng sự kiện không đổi sau rollback. Kết quả này xác nhận hành vi trong tình huống đã thử, chưa đủ để kết luận về mọi loại sự cố.

## 4.5. Nạp theo lô với `executemany`

Chèn từng dòng khiến việc gửi dữ liệu qua mạng, phân tích câu lệnh và ghi log phải lặp lại nhiều lần. Nhóm dùng `executemany` theo lô 1.000 dòng để giảm số lần trao đổi với MySQL. Phần chia lô được thực hiện như sau:

```python
_BATCH_SIZE = 1000


def _executemany_chunks(cursor, sql, rows, chunk_size=_BATCH_SIZE):
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start:start + chunk_size]
        cursor.executemany(sql, chunk)
```

Lô lớn có thể giảm số lần trao đổi nhưng cần thêm bộ nhớ và giữ khóa lâu hơn. Với dữ liệu mẫu 10.000 dòng, lô 1.000 đạt thông lượng nạp gần 9.000 dòng/giây như kết quả ở Chương 5. Mã chương trình tự chia lô trước khi gọi `executemany`; nếu một lô vi phạm ràng buộc, thao tác bị từ chối và transaction được rollback. Do dữ liệu đã qua kiểm tra, trường hợp này được giữ là lỗi cần tìm nguyên nhân, không tự động bỏ qua để nạp tiếp.

## 4.6. Thuật toán SCD Type 2

### 4.6.1. Các bước xử lý

Với mỗi sinh viên, chương trình lần lượt thực hiện các bước sau:

1. Chuẩn hóa mã, sau đó tra cứu toàn bộ lịch sử phiên bản của sinh viên.
2. Nếu mã chưa có trong kho, chèn phiên bản 1. `valid_from` lấy từ `source_updated_at`, hoặc lấy thời điểm nạp nếu nguồn không có. Các trường còn lại được đặt `valid_to = NULL`, `is_current = 1`, `version = 1`.
3. Nếu mã đã có lịch sử, so sánh `source_updated_at` của bản ghi đến với phiên bản đang mở.
4. Nếu thời điểm của bản ghi đến nhỏ hơn hoặc bằng thời điểm đã lưu, bỏ qua bản ghi và ghi mã `STALE_RECORD`.
5. Nếu bản ghi đến mới hơn nhưng các thuộc tính không đổi, bỏ qua mà không ghi reject.
6. Nếu bản ghi mới hơn và có thuộc tính thay đổi, đóng phiên bản đang mở: đặt `valid_to` bằng thời điểm chuyển tiếp và `is_current = 0`. Sau đó chèn phiên bản mới, tăng `version` thêm một và đặt `valid_from` bằng thời điểm chuyển tiếp, `valid_to = NULL`, `is_current = 1`.

Thời điểm chuyển tiếp thường lấy từ `source_updated_at` của bản ghi đến. Nếu mốc này nhỏ hơn hoặc bằng `valid_from` của phiên bản đang mở, chương trình cộng thêm một microsecond để khoảng hiệu lực không bằng không hoặc âm. Việc kiểm tra này xử lý trường hợp các bản ghi có cùng mốc microsecond hoặc đồng hồ nguồn bị lùi.

### 4.6.2. Minh họa

Ví dụ, `SV001` đang ở phiên bản 1 với `valid_from = 2025-01-11 08:00:00`, `valid_to = NULL`, `is_current = 1`. Khi họ tên ở nguồn được sửa tại `2025-07-01 09:00:00`, lần nạp tiếp theo đóng phiên bản cũ và tạo phiên bản mới. Kết quả gồm hai dòng như bảng dưới đây:

**Bảng 4.4: Kết quả SCD2 sau một lần cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

**Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2**

![Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2](figures/fig-4-1.png)

Kết quả này lấy từ lần chạy được trình bày tại Chương 5. Phiên bản mới có `student_sk` bằng 52 vì khóa tự tăng được cấp trên toàn bảng, sau các sinh viên đã chèn trước đó. Khóa thay thế chỉ cần duy nhất; các phiên bản của cùng sinh viên không nhất thiết có khóa liên tiếp.

### 4.6.3. Chọn phiên bản cho bảng sự kiện

Khi nạp sự kiện, chương trình tìm phiên bản sinh viên có khoảng hiệu lực chứa ngày giao dịch tại 00:00:00. Nếu ngày giao dịch nằm trước phiên bản đầu tiên, chương trình dùng phiên bản sớm nhất; nếu nằm sau phiên bản cuối cùng, chương trình dùng phiên bản muộn nhất. Đây là các quy tắc dự phòng khi lịch sử chiều chưa bao phủ ngày giao dịch, nhằm tránh loại thanh toán chỉ vì thiếu lịch sử.

Căn cứ chọn phiên bản là ngày giao dịch, không phải thời điểm nạp. Nếu chọn theo thời điểm nạp, một giao dịch cũ có thể trỏ đến hồ sơ sinh viên mới nhất, làm sai cách hiểu dữ liệu lịch sử của SCD2. Vì vậy, chương trình phân biệt thời điểm nghiệp vụ xảy ra với thời điểm dữ liệu được xử lý.

## 4.7. Khóa tương tranh và thử lại

Chương trình lấy khóa trước khi tạo batch và đặt thao tác giải phóng khóa trong `finally` để thực hiện cả khi xử lý gặp lỗi:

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

Khóa tư vấn MySQL [4] thuộc về phiên kết nối. Nếu tiến trình bị kết thúc cưỡng bức hoặc kết nối bị đứt, máy chủ giải phóng khóa khi phiên kết thúc. Cách này tránh phải tự dọn bản ghi khóa bị treo như khi quản lý khóa bằng bảng. Nếu không lấy được khóa, chương trình vẫn ghi một batch `FAILED` qua kết nối riêng để lưu lại lần chạy bị từ chối.

Chương trình chỉ thử lại với bốn mã lỗi tạm thời: `1205` là hết thời gian chờ khóa, `1213` là deadlock, `2006` và `2013` là mất kết nối. Khoảng chờ giữa các lần thử được tính theo công thức sau:

```text
cap   = min(max_delay, base_delay * 2^(n-1))
delay = ngẫu nhiên trong khoảng [cap/2, cap]
```

Thành phần ngẫu nhiên giúp các tiến trình ít thử lại đúng cùng thời điểm, giảm khả năng tiếp tục gặp deadlock. Mặc định chương trình thử ba lần; nếu vẫn không thành công, chương trình phát sinh `RetryExhaustedError`. Lỗi dữ liệu không thuộc phạm vi thử lại vì chạy lại cùng dữ liệu sai thường vẫn cho cùng lỗi.

## 4.8. Kiểm chứng sau nạp

Lệnh `verify` thực hiện năm phép kiểm tra ở Chương 3. Checksum giúp phát hiện khi số dòng đúng nhưng nội dung thay đổi. Khi nạp, chương trình tính SHA-256 từ chuỗi `ma_giao_dich`, `ma_sv`, `so_tien` của mọi sự kiện thuộc batch và lưu trong `verify_baseline.json`. Khi kiểm chứng, giá trị được tính lại để so sánh, nhờ đó có thể phát hiện việc sửa số tiền hoặc mã giao dịch mà không đổi số dòng.

Baseline phản ánh dữ liệu tại thời điểm ghi nhận. Sửa trực tiếp bảng sự kiện sau nạp có thể làm checksum lệch và phát sinh cảnh báo. Cần xác định đó là thay đổi có chủ ý hay lỗi, thay vì mặc nhiên quy cho bước nạp.

## 4.9. Tổ chức kiểm thử

Marker của pytest [5] chia kiểm thử thành hai nhóm. **Kiểm thử thuần** xét chuẩn hóa, phân loại lỗi, điểm chất lượng, cấu hình, CSV và các hàm không cần cơ sở dữ liệu. **Kiểm thử tích hợp** dùng MySQL để kiểm tra nạp, SCD2, khóa, thử lại, watermark, kiểm chứng và tình huống lỗi. Thời gian trên máy tham chiếu lần lượt khoảng 35 giây và 72 giây.

Kiểm thử tích hợp có ba lớp bảo vệ. **Biến môi trường** yêu cầu `ETL_TEST_ISOLATED=1` trước khi truy cập cơ sở dữ liệu. **Khóa cách ly** dùng `thhtck.pytest.isolation` để ngăn hai phiên chạy đồng thời. **Giám sát kết nối** dùng fixture thay hàm kết nối `pymysql`, ghi mọi kết nối và báo lỗi nếu kiểm thử chưa được đánh dấu vẫn truy cập cơ sở dữ liệu. Cơ chế phát hiện này được gọi là tripwire.

Trước mỗi lần chạy, bộ kiểm thử lưu trạng thái dữ liệu nguồn và đích rồi khôi phục sau đó. Cùng các lớp bảo vệ, bước này giúp kiểm thử bắt đầu từ trạng thái xác định.

Kịch bản T01-T16 chạy toàn bộ bộ kiểm thử, hai lần nạp sạch, ba tình huống lỗi cùng các lệnh truy vết và kiểm tra chất lượng. Kịch bản yêu cầu `ETL_TEST_ISOLATED=1`, từ chối lược đồ chưa được đánh dấu cách ly.



# Chương 5. KIỂM THỬ VÀ KẾT QUẢ

## 5.1. Môi trường đo

Nhóm đo trên Windows 11, Python 3.12.7 và MySQL 8.0 chạy trong Docker. Kết quả trong chương này thuộc phiên bản mã nguồn tại thời điểm đo. Hai lược đồ `payment_db_rpt2` và `edu_dw_rpt2` được dựng từ các tệp trong `sql/` để chạy riêng, tách khỏi dữ liệu dùng chung ở `payment_db`, `edu_dw`.

**Bảng 5.1: Thông tin môi trường đo**

| Thành phần | Giá trị |
|---|---|
| Hệ điều hành | Windows 11 Home, phiên bản 10.0.26300 |
| Python | 3.12.7 |
| MySQL | 8.0 trong Docker, cổng 127.0.0.1:3306 |
| Lược đồ nguồn / đích | `payment_db_rpt2` / `edu_dw_rpt2` |
| Số dòng nguồn | 60 sinh viên, 60 giao dịch |
| Công cụ dựng lược đồ | `sql/source/01_schema.sql`, `02_seed.sql`; `sql/warehouse/01_schema.sql`, `02_incremental.sql`, `02_scd2.sql` |

Trước nghiệm thu, kịch bản kiểm tra điều kiện cách ly và từ chối chạy nếu thiếu `ETL_TEST_ISOLATED`. Phần giám sát kết nối của kiểm thử tích hợp kiểm tra thêm các truy cập cơ sở dữ liệu ngoài dự kiến. Các biện pháp này giúp việc đo có thể thực hiện lại trên lược đồ riêng mà không tác động dữ liệu dùng chung.

## 5.2. Kết quả bộ kiểm thử tự động

**Bảng 5.2: Kết quả chạy bộ kiểm thử**

| Phạm vi | Kết quả | Thời gian pytest | Thời gian thực tế |
|---|---|---|---|
| Toàn bộ | 482 passed, 1 skipped | 110,85 giây | khoảng 114 giây |
| Kiểm thử thuần | 319 passed, 1 skipped, 163 deselected | 34,70 giây | khoảng 36 giây |
| Kiểm thử tích hợp | 163 passed, 320 deselected | 72,23 giây | khoảng 74 giây |

Trong 483 kiểm thử được thu thập, không có trường hợp thất bại. Một trường hợp bị bỏ qua vì Windows không áp dụng quyền ghi thư mục như kiểm thử giả định; trường hợp này không được tính là đã đạt. Khoảng 66% thuộc nhóm kiểm thử thuần, chạy trong khoảng 35 giây nên thuận tiện khi cần kiểm tra lại sau sửa mã. Nhóm tích hợp kiểm tra những hành vi phải thực hiện với cơ sở dữ liệu thật, chẳng hạn nạp dữ liệu và rollback.

## 5.3. Kết quả nghiệm thu T01-T16

Kịch bản nghiệm thu dùng cấu hình sinh tự động trên lược đồ tách biệt. Kết quả ghi nhận 16 đạt, 0 thất bại và 0 bỏ qua. Lệnh trả về mã thoát 0 sau khoảng 115 giây. Chi tiết từng kịch bản được trình bày dưới đây.

**Bảng 5.3: Kết quả nghiệm thu**

| Mã | Kịch bản | Kết quả | Bằng chứng đo được |
|---|---|---|---|
| T16 | Cấu hình đến đúng phiên bản MySQL | Đạt | Endpoint `127.0.0.1:3306`; hai lược đồ `payment_db_rpt2`, `edu_dw_rpt2`; cùng `server_uuid` `8d615fe5-ed3b-11f1-8366-52112fb4b83b` |
| T01 | Toàn bộ bộ kiểm thử đạt | Đạt | 482 passed, 1 skipped trong 105,44 giây |
| T02 | Ghi nhận trạng thái trước | Đạt | dim=0, fact=0, stg_sv=0, stg_tt=0, reject=0 |
| T03 | Lần chạy sạch thứ nhất | Đạt | Batch `60ee5eb3-0c52-4327-922a-812c74fb6f5b`, `SUCCESS`, inserted=98, updated=0, skipped=0 |
| T04 | Lần chạy thứ hai lặp lại | Đạt | Batch `ccfc0996-c720-4aa2-b126-b5c87ac29ceb`, `SUCCESS`, inserted=0, updated=0, skipped=98; dim 51→51, fact 47→47 |
| T13 | Đối soát số đếm và reject | Đạt | Lần 1 đạt; lần 2 đạt |
| T14 | Đối soát kiểm toán stale | Đạt | Lần 1 đạt; lần 2 đạt |
| T15 | Artifact gắn đúng batch | Đạt | Lần 1 đạt; lần 2 đạt |
| T05 | Đích không khả dụng | Đạt | Batch `ae4d9784-f892-47b1-832b-7277732deec6`, `FAILED`, inserted=0; dim 51→51, fact 47→47 |
| T06 | Tiêu đề CSV sai | Đạt | Batch `89518343-33ff-44e9-8e13-388fcd6e8066`, `FAILED`, `INVALID_HEADER`; tiêu đề mong đợi bảy cột, nhận `ten_sai`; stg_sv 180→180 |
| T07 | Lỗi giữa quá trình nạp | Đạt | Batch `f1486c78-a02b-4ff9-898f-627ac1971747`, `FAILED`, inserted=0; dim và fact không đổi |
| T08 | Truy vết sinh viên | Đạt | Thoát 0, 11 dòng, dòng đầu `Trace student SV005` |
| T09 | Truy vết giao dịch | Đạt | Thoát 0, 6 dòng, dòng đầu `Trace payment GD000005` |
| T10 | Báo cáo chất lượng đủ năm chiều | Đạt | Năm chiều và năm mục chi tiết đều có mặt |
| T11 | Xu hướng chất lượng | Đạt | Bảng 5 dòng; cả hai mã batch của lần 1 và lần 2 đều xuất hiện |
| T12 | Kiểm thử thay đổi lược đồ | Đạt | 7 passed trong 0,31 giây |

Ba kịch bản lỗi đều không làm thay đổi dữ liệu phân tích. Với T05, batch ghi `FAILED` và không nạp dòng nào vì lỗi kết nối được phát hiện trước khi mở transaction dữ liệu. T06 dừng với mã `INVALID_HEADER`, thông báo cả tiêu đề mong đợi lẫn tiêu đề nhận được; staging không đổi. Ở T07, lỗi được tạo sau khi đã ghi một phần dữ liệu nhưng số dòng bảng chiều, bảng sự kiện vẫn không đổi, phù hợp yêu cầu rollback. Các kết quả này xác nhận những tình huống đã kiểm tra, không thay thế kiểm chứng cho mọi sự cố có thể xảy ra.

## 5.4. Một batch thật và các số đếm

Batch `60ee5eb3-0c52-4327-922a-812c74fb6f5b` là lần nạp sạch đầu tiên. Nhóm dùng batch này để minh họa cách đọc các bộ đếm và đối chiếu dữ liệu trong báo cáo.

**Bảng 5.4: Số đếm của batch `60ee5eb3-0c52-4327-922a-812c74fb6f5b`**

| Chỉ số | Sinh viên | Thanh toán | Tổng |
|---|---|---|---|
| Số dòng đọc từ nguồn | 60 | 60 | 120 |
| Số dòng hợp lệ | 51 | 47 | 98 |
| Số dòng bị loại | 9 | 13 | 22 |
| Số dòng chèn vào kho | 51 | 47 | 98 |
| Số dòng cập nhật | 0 | 0 | 0 |
| Số dòng bỏ qua | 0 | 0 | 0 |

Batch kết thúc ở trạng thái `SUCCESS`. Có 120 dòng từ hai nguồn được đưa vào staging, bằng số dòng đã đọc. Sau kiểm tra và nạp, bảng chiều có 51 dòng, bảng sự kiện có 47 dòng, phù hợp số bản ghi hợp lệ. Bộ đếm "inserted=98" trong `etl_batch` là tổng của 51 dòng chiều và 47 dòng sự kiện; đây không phải số dòng của riêng một bảng.

### 5.4.1. Lần chạy thứ hai và tính lặp lại

Lần chạy lại có mã batch `ccfc0996-c720-4aa2-b126-b5c87ac29ceb`, với inserted=0, updated=0, skipped=98. Số dòng bảng chiều và bảng sự kiện không đổi, đáp ứng yêu cầu chạy lại không nạp trùng. Tuy nhiên, `etl_batch` ghi `rejected=120`, còn bước biến đổi chỉ có 22 reject. Hai bộ đếm đo khác phạm vi, nên cần kiểm tra thành phần của chúng trước khi coi đây là lỗi.

Cả 98 bản ghi ở lần chạy lại đều đã có trong kho với cùng `source_updated_at`. Chương trình không ghi đè mà lưu một dòng `STALE_RECORD` cho mỗi bản ghi trong `etl_reject`. Tổng reject gồm 22 reject từ bước biến đổi cộng 98 stale, bằng 120. Ba giá trị `etl_batch.rejected`, số dòng `etl_reject` và số dòng `rejects.csv` đều là 120. Tệp `counts.json` vẫn ghi 22 vì hợp đồng artifact chỉ yêu cầu tệp này đếm reject của bước biến đổi.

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

Kết quả đối chiếu cho thấy các nơi lưu reject khớp nhau trong lần chạy này. Cần kiểm tra cả reject ở bước biến đổi và stale ở bước nạp. Nếu chỉ đếm một bước, số liệu có thể trông mâu thuẫn dù chương trình ghi đúng theo từng phạm vi.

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

Trong các điểm số của batch, độ hợp lệ thấp nhất. Điều này phù hợp với dữ liệu mẫu có chủ động cài nhiều lỗi. Khi dùng cho dữ liệu thực tế, nên theo dõi sự thay đổi giữa các lần chạy rồi kiểm tra mã lỗi và dòng nguồn. Chỉ riêng việc điểm giảm chưa cho biết nguyên nhân là đổi định dạng hay nhập liệu sai.

Lần chạy này dùng chính sách `warn`. Khi `validity` không đạt ngưỡng, chương trình ghi cảnh báo vào báo cáo và tiếp tục xử lý. Nếu cấu hình `fail`, chương trình sẽ dừng trước bước nạp bảng chiều và bảng sự kiện. Nhờ tách điểm số khỏi chính sách xử lý, cùng một phép kiểm tra có thể dùng để theo dõi hoặc chặn nạp tùy yêu cầu.

**Bảng 5.7: Số dòng bị loại theo mã trong batch đầu tiên**

| Mã lỗi | Số dòng | Mã lỗi | Số dòng |
|---|---|---|---|
| `DUPLICATE` | 4 | `INVALID_PAYMENT_ID` | 1 |
| `FUTURE_DATE` | 2 | `INVALID_SEMESTER` | 1 |
| `INVALID_AMOUNT` | 2 | `INVALID_STATUS` | 1 |
| `INVALID_DATE` | 4 | `INVALID_STUDENT_ID` | 1 |
| `MISSING_REQUIRED_FIELD` | 4 | `ORPHAN_STUDENT` | 2 |
| **Tổng** | **22** | | |

Trường hợp `INVALID_EMAIL` được ghi cảnh báo, không tính vào reject: bản ghi vẫn được giữ và email chuyển thành NULL. Các lỗi trong bảng do dữ liệu mẫu tạo ra, gồm bốn dòng trùng, bốn dòng thiếu trường, bốn dòng sai ngày, hai dòng sai số tiền, hai dòng mồ côi và các lỗi riêng lẻ khác. Có thể dùng `row_no` để tìm lại vị trí nguồn của từng dòng bị loại.

## 5.6. Ảnh hưởng của SCD Type 2

Để kiểm tra SCD2, nhóm dùng riêng hai lược đồ `payment_scd2rpt` và `edu_dw_scd2rpt`. Lần nạp dữ liệu gốc có batch `c36c35b9-7192-4e11-9d80-ae990a76379d`, kết thúc `SUCCESS` và tạo 51 sinh viên, 47 giao dịch.

**Bảng 5.8: Trạng thái `SV001` trước khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | NULL | 1 | 1 |

Sau đó, nhóm sửa họ tên thành `Trần Văn Ngân (cập nhật)` và đặt `updated_at` là `2025-07-01 09:00:00`, rồi chạy lại. Batch `f3c131e9-1ad5-420b-b275-2fba501a9cf2` kết thúc `SUCCESS`, với inserted=0, updated=1, skipped=50.

**Bảng 5.9: Trạng thái `SV001` sau khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

Kết quả cho thấy phiên bản cũ vẫn được giữ nhưng đã đóng; phiên bản mới có `version = 2` và khóa thay thế mới. Số dòng chiều tăng từ 51 lên 52, trong khi số sinh viên vẫn là 51 và số phiên bản đang mở vẫn là 51. Vì vậy, khi đọc kết quả SCD, cần phân biệt số dòng lưu lịch sử với số sinh viên: thêm phiên bản không có nghĩa là thêm sinh viên.

Có 50 sinh viên và 47 giao dịch bị bỏ qua, tương ứng 97 stale. Cộng thêm 22 reject của bước biến đổi, tổng số reject là 119. Kết quả thấp hơn 120 ở lần nghiệm thu chạy lại nguyên trạng vì lần này có một sinh viên thực sự thay đổi và được cập nhật, thay vì bị xếp vào stale.

## 5.7. Các tình huống lỗi

**Bảng 5.10: Kết quả các tình huống lỗi**

| Tình huống | Cờ | Batch | Trạng thái | Mã lỗi | Ảnh hưởng dữ liệu |
|---|---|---|---|---|---|
| Đích không khả dụng | `target_down` | `ae4d9784-f892-47b1-832b-7277732deec6` | `FAILED` | `DB_UNAVAILABLE` | dim và fact không đổi |
| Tiêu đề CSV sai | `bad_header` | `89518343-33ff-44e9-8e13-388fcd6e8066` | `FAILED` | `INVALID_HEADER` | stg_sv 180→180 |
| Lỗi giữa quá trình nạp | `mid_load` | `f1486c78-a02b-4ff9-898f-627ac1971747` | `FAILED` | `UNKNOWN_ERROR` | dim và fact không đổi |

Trong các tình huống đã thử, batch đều thất bại và dữ liệu phân tích không đổi. Đây là kết quả cần đạt để lần nạp lỗi không để lại dữ liệu cập nhật dở. Với T06, thông điệp còn nêu tiêu đề mong đợi và tiêu đề thực tế, giúp người chạy tìm lỗi trong tệp nguồn mà không phải đọc mã chương trình trước.

## 5.8. Hiệu năng

Nhóm đo hiệu năng với 10.000 giao dịch và khoảng 1.000 sinh viên trên các lược đồ có hậu tố `_bench`. Kết quả chi tiết được lưu tại `artifacts/bench/benchmark_report.md`.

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

Thời gian từng bước gồm: thiết lập 0,050 giây; trích xuất sinh viên 0,099 giây; trích xuất thanh toán 0,547 giây; biến đổi sinh viên 0,065 giây; thu thập mã sinh viên 0,021 giây; biến đổi thanh toán 0,364 giây. Sau đó, nạp reject mất 0,034 giây, nạp chiều và sự kiện mất 1,224 giây, xử lý chất lượng và artifact mất 0,004 giây, cập nhật bộ đếm mất 0,008 giây và hoàn tất mất 0,226 giây.

Bước nạp chiếm khoảng 39% tổng thời gian, nhiều nhất trong lần đo. Bước này phải đọc lịch sử chiều, đóng bản cũ và chèn dữ liệu. Trích xuất thanh toán chiếm khoảng 18%, gần sáu lần thời gian trích xuất sinh viên; trong phép đo này, đọc MySQL tốn thời gian hơn đọc CSV. Đây mới là một lần chạy trên máy cá nhân, chưa phải benchmark chuẩn. Số liệu giúp xác định bước cần khảo sát tiếp, chưa đủ để kết luận yếu tố nào gây ra toàn bộ chênh lệch.

## 5.9. Độ phủ kiểm thử và giới hạn

Bộ kiểm thử gồm 483 trường hợp, bao phủ các nhóm chức năng: cấu hình và nền tảng; chuẩn hóa; biến đổi sinh viên, thanh toán; CSV và bảng mã; chất lượng dữ liệu; nạp và SCD2; chạy lại; khóa và thử lại; watermark; kiểm chứng; doctor và retention; trace; tình huống lỗi; cách ly và nghiệm thu. Nhóm tập trung kiểm tra biến đổi, nạp SCD2, chạy lại và xử lý lỗi vì sai ở những phần này có thể làm lệch dữ liệu kho.

Môi trường đo chưa có công cụ đo độ phủ dòng, nên báo cáo chỉ nêu những chức năng đã được kiểm thử, không khẳng định tỷ lệ dòng mã đã chạy qua. Bản thân cơ chế cách ly cũng có kiểm thử: khi vô hiệu hóa tripwire hoặc bỏ qua biến môi trường, kiểm thử cách ly phải thất bại.

Kết quả hiện tại còn giới hạn ở dữ liệu và tình huống đã chạy. Nhóm chưa đo độ phủ dòng, chưa thử dữ liệu hàng triệu dòng hoặc hệ thống phân tán nhiều máy. Bộ kiểm thử cũng chưa bao phủ mọi thay đổi lược đồ nguồn và sự cố phần cứng. Vì vậy, các kết luận về tính đúng đắn và hiệu năng chỉ áp dụng trong phạm vi đã kiểm tra.



# Chương 6. SO SÁNH VỚI CÁC CÔNG CỤ ETL HIỆN CÓ

## 6.1. Mục đích và phạm vi

Sau khi triển khai quy trình, nhóm so sánh giải pháp tự viết với các công cụ có sẵn để nhìn rõ những phần đã làm được và còn thiếu. Tự viết giúp kiểm soát quy tắc xử lý nhưng cũng đòi hỏi tự bảo trì. Phần so sánh tập trung vào ba câu hỏi: bài toán nào phù hợp với tự viết, công cụ sẵn có bổ sung được gì và khi nào nên cân nhắc mua hoặc thuê dịch vụ.

Các phương án được chia thành **script tự viết** bằng Python và `pymysql`, chưa có nền tảng điều phối; **công cụ on-premise** gồm Informatica PowerCenter, SSIS, Talend, Pentaho, Apache NiFi; **dịch vụ cloud** gồm AWS Glue, Azure Data Factory, Google Cloud Dataflow, Fivetran, Matillion, dbt Cloud và Airflow được quản lý. Chức năng của chúng không hoàn toàn giống nhau: Fivetran, Glue, ADF, Dataflow hỗ trợ đưa dữ liệu đến đích; dbt tập trung biến đổi, còn Airflow điều phối. Một hệ thống có thể kết hợp nhiều công cụ. Vì vậy, các bảng dưới đây so sánh từng khả năng, không coi mọi công cụ đều thay thế được toàn bộ quy trình của nhóm.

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

Nhóm không cộng các tiêu chí thành một điểm tổng. Chẳng hạn, ít phí giấy phép chưa chắc có tổng chi phí thấp nếu phải dành nhiều người bảo trì; công cụ dễ vận hành cũng có thể làm tăng phụ thuộc nhà cung cấp. Khả năng xem log và theo dõi luồng ảnh hưởng thời gian tìm lỗi. Cần xem từng tiêu chí theo nhu cầu của hệ thống, vì ưu điểm ở một mặt có thể không bù được hạn chế ở mặt khác.

## 6.3. Giải pháp tự viết

Quy trình Python vài nghìn dòng chưa gắn với nền tảng điều phối. Nhóm tự kiểm soát quy tắc nghiệp vụ, mã lỗi và cách xử lý, không mất phí giấy phép và dễ kiểm thử các hàm thuần. Luồng nằm trong vài tệp, có thể phù hợp bài toán nhỏ và trung bình. Tuy nhiên, mỗi nguồn mới cần viết bộ trích xuất vì chưa có connector sẵn. Chương trình chưa có giao diện quản trị, điều phối hay cảnh báo tích hợp; một tiến trình trên một máy khó mở rộng ngang. Lineage, catalog, phân quyền và kiểm toán truy cập còn thiếu. Nhóm phải tự bảo trì nên cần tính cả công duy trì mã.

## 6.4. Công cụ on-premise

### 6.4.1. Informatica PowerCenter

Theo tài liệu Informatica [12], PowerCenter có môi trường phát triển trực quan, nhiều connector, biến đổi phức tạp, quản lý siêu dữ liệu và quản trị doanh nghiệp. Công cụ kết nối cơ sở dữ liệu, tệp, ứng dụng, mainframe; có ưu thế về dữ liệu lớn, lineage và dịch vụ tư vấn. Giấy phép thường tốn kém, thương lượng theo dự án và cách cấp phép phức tạp. Đào tạo chuyên sâu, tùy biến theo nhà cung cấp và metadata độc quyền có thể làm tăng chi phí chuyển đổi. Nhóm đánh giá công cụ phù hợp hơn với tổ chức lớn, nhiều nguồn, yêu cầu quản trị, kiểm toán cao và có đội ETL cùng ngân sách ổn định.

### 6.4.2. SQL Server Integration Services

SSIS gắn với SQL Server của Microsoft [13], tích hợp SQL Server, Azure SQL, Excel, tệp phẳng và điều phối qua SQL Server Agent. Chi phí có thể hợp lý nếu đã có giấy phép SQL Server; hiệu năng trong hệ sinh thái Microsoft và cộng đồng lớn cũng thuận lợi. Khó khăn gồm connector ngoài hệ sinh thái, triển khai và quản lý gói phức tạp, kiểm thử đơn vị tự động hạn chế và phụ thuộc phiên bản SQL Server. Với đội quen Windows, .NET, dùng nguồn chủ yếu từ SQL Server và tệp, SSIS có thể phù hợp hơn việc tự xây toàn bộ.

### 6.4.3. Talend Data Integration

Nhóm xem xét cả dòng mã nguồn mở và thương mại của Talend. Khả năng thiết kế trực quan, sinh mã Java và kết nối nhiều nguồn được đối chiếu với tài liệu Talend [14]. Bản mở cho phép bắt đầu với chi phí thấp, tùy biến mã sinh và chuyển lên bản doanh nghiệp. Cần phân biệt phiên bản: hiệu năng phụ thuộc mã sinh và cấu hình, quản lý nhiều job lớn có thể phức tạp, chi phí doanh nghiệp tăng theo quy mô. Hướng này có thể phù hợp với tổ chức nhiều nguồn, muốn bắt đầu từ mã nguồn mở và có khả năng nâng cấp sau này.

### 6.4.4. Pentaho Data Integration

Pentaho Data Integration, còn gọi Kettle, hỗ trợ ETL mã nguồn mở bằng giao diện kéo-thả như tài liệu Pentaho [15] mô tả. Công cụ phổ biến trong trường học và doanh nghiệp vừa, có nhiều định dạng tệp, kết nối cơ sở dữ liệu và cộng đồng lớn. Nhu cầu cơ bản có thể có chi phí thấp, nhưng một số connector và chức năng quản trị thuộc bản thương mại. Hiệu năng khi dữ liệu lớn, kiểm thử tự động, CI/CD hạn chế và tài liệu phân mảnh giữa các phiên bản cần được cân nhắc. Công cụ có thể phù hợp với tổ chức vừa và nhỏ, trường học hoặc dự án thử nghiệm cần giao diện trực quan.

### 6.4.5. Apache NiFi

NiFi tập trung di chuyển, định tuyến và giám sát dữ liệu theo thời gian thực. Tài liệu Apache [16] mô tả cách xử lý theo luồng và truy vết qua các bước. Mã nguồn mở, giao diện trực quan, nhiều giao thức, streaming và dữ liệu bán cấu trúc giúp thu thập log, sự kiện hoặc dữ liệu cảm biến. Luồng lớn và biến đổi hàng loạt phức tạp có thể khó theo dõi; người vận hành cần hiểu back-pressure. NiFi không cung cấp mô hình kho dữ liệu. Nhóm xem đây là phương án cho phần thu thập và định tuyến, chưa thay thế mô hình phân tích.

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

Các mức đánh giá trong bảng là nhận định của nhóm từ việc so sánh tính năng. Kết quả sử dụng còn phụ thuộc phiên bản, cấu hình và kỹ năng của đội vận hành. Một công cụ có nhiều khả năng vẫn có thể không phù hợp nếu đội chưa đủ kinh nghiệm triển khai.

## 6.5. Dịch vụ cloud

### 6.5.1. AWS Glue

AWS [6] mô tả Glue là dịch vụ ETL được quản lý, chạy trên Apache Spark, có catalog, sinh mã, lập lịch và tích hợp S3, Redshift, Athena, Lake Formation. Phí tính theo thời gian job bằng DPU-giờ và thành phần liên quan, không mua giấy phép. Người dùng giảm công quản lý hạ tầng, có thể mở rộng theo job và dùng Spark, Python, SQL. Job kéo dài hoặc cấu hình sai khiến chi phí khó dự đoán; cold start bất lợi với job nhỏ, gỡ lỗi Spark khó hơn script tuần tự. Glue có thể phù hợp khi đã dùng AWS, dữ liệu lớn hoặc bán cấu trúc, cần mở rộng và chấp nhận phí sử dụng cùng phụ thuộc AWS.

### 6.5.2. Azure Data Factory

Azure Data Factory có pipeline trực quan, sao chép và luồng dữ liệu dựa trên Spark trong Azure [7]. Phí tính theo hoạt động, thời gian luồng dữ liệu, integration runtime tự lưu trữ và thành phần liên quan. Công cụ có connector on-premise, cloud, tích hợp Synapse, Databricks, SQL Database, tham số hóa và CI/CD. Chi phí tăng theo hoạt động và thời gian; pipeline lớn khó quản lý, hiệu năng phụ thuộc cấu hình. Nhóm đánh giá mức phụ thuộc nhà cung cấp từ trung bình đến cao. Dịch vụ có thể phù hợp khi dùng Azure hoặc Microsoft Fabric và cần nối on-premise với cloud.

### 6.5.3. Google Cloud Dataflow

Google Cloud Dataflow dùng Apache Beam cho batch và streaming [8], hỗ trợ tự mở rộng, sự kiện đến muộn, cửa sổ thời gian và tích hợp BigQuery, Pub/Sub, Cloud Storage. Phí tính theo tài nguyên như vCPU-giờ, GB-giờ và thành phần liên quan. Đội phải viết mã Beam thay cho kéo-thả; học công cụ và gỡ lỗi pipeline phân tán có thể tốn công, bên cạnh phụ thuộc Google Cloud. Nhóm xem dịch vụ phù hợp hơn với streaming quy mô lớn trên Google Cloud khi đội có năng lực Beam hoặc Spark.

### 6.5.4. Fivetran

Fivetran đồng bộ hàng trăm nguồn SaaS, cơ sở dữ liệu và tệp đến kho đích; tài liệu [9] được dùng để đối chiếu connector và cơ chế đồng bộ. Phí dựa trên dữ liệu đồng bộ hàng tháng, tức monthly active rows, cùng số connector. Connector được bảo trì, thiết lập nhanh, hỗ trợ thay đổi lược đồ và CDC cho nhiều cơ sở dữ liệu giúp giảm công vận hành. Chi phí tăng theo khối lượng; biến đổi sâu ít khả năng tùy chỉnh, dữ liệu qua hạ tầng Fivetran và phụ thuộc nhà cung cấp. Phương án có thể phù hợp khi có nhiều nguồn SaaS, ưu tiên giảm bảo trì và ít xử lý đặc thù.

### 6.5.5. Matillion

Matillion hỗ trợ ETL/ELT trên kho dữ liệu đám mây bằng giao diện trực quan và đẩy phép biến đổi xuống kho. Tài liệu Matillion [17] giúp phân biệt điều phối với biến đổi. Phí gồm đăng ký theo gói và tài nguyên tính toán bằng credit, tùy phiên bản, nhà cung cấp cloud. Xử lý tại kho giảm di chuyển dữ liệu; nhiều kho đích, quản trị và điều phối là ưu thế. Cần tính phí đăng ký, công đào tạo, phụ thuộc kho đích và hạn chế on-premise. Nhóm xem công cụ phù hợp với tổ chức dùng Snowflake, BigQuery, Redshift hoặc Databricks và cần ELT trực quan.

### 6.5.6. dbt Cloud

Theo tài liệu dbt [10], công cụ tổ chức SQL thành các mô hình kèm kiểm thử, tài liệu và quản lý phiên bản. dbt Cloud được quản lý, còn dbt Core là mã nguồn mở miễn phí; phí cloud tính theo ghế và mức sử dụng tùy gói. SQL có cấu trúc, lineage, tài liệu và tích hợp Git giúp quản lý phần biến đổi trong ELT. dbt không trích xuất dữ liệu, cần kho đích có khả năng tính toán và có thể không phù hợp với logic ngoài SQL. Công cụ hữu ích hơn khi đã có cách đưa dữ liệu vào kho và cần kiểm thử, quản lý biến đổi.

### 6.5.7. Airflow được quản lý

Airflow dùng Python để định nghĩa luồng, lập lịch, theo dõi và thử lại theo tài liệu Apache [11]. Amazon MWAA, Google Cloud Composer và Astronomer cung cấp dịch vụ quản lý. Airflow mã nguồn mở miễn phí; dịch vụ quản lý tính phí theo môi trường và tài nguyên. Operator, giao diện theo dõi, xử lý phụ thuộc, thử lại và cảnh báo giúp điều phối, nhưng logic trích xuất, biến đổi phải cung cấp riêng. Tự vận hành có thể phức tạp, thuê quản lý thì phát sinh phí. Lựa chọn này phù hợp hơn khi có nhiều quy trình và cần tách điều phối khỏi xử lý dữ liệu.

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

Cần đọc các cột theo đúng công việc mà công cụ đảm nhiệm. Fivetran có nhiều connector nhưng ít khả năng biến đổi sâu; kiểm thử của dbt Cloud áp dụng cho phần biến đổi, không bổ sung bước trích xuất. Một phương án kết hợp là Fivetran đưa dữ liệu vào kho, dbt biến đổi và Airflow điều phối. Cách này thực tế hơn kỳ vọng mỗi công cụ đều đáp ứng toàn bộ yêu cầu.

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

So với công cụ có sẵn, giải pháp tự viết thiếu connector, khả năng mở rộng và chức năng quản trị. Bù lại, nhóm kiểm soát được mã, dễ kiểm thử và không phải đầu tư giấy phép ban đầu. Với 120 dòng từ hai nguồn trong bài thực hành, các phần còn thiếu chưa tạo sức ép lớn. Nếu dữ liệu tăng lên hàng triệu dòng và hàng chục nguồn, công duy trì kết nối, mở rộng và quản trị có thể trở thành lý do để đổi giải pháp.

## 6.7. Khi nào tự xây, khi nào mua

### 6.7.1. Nên tự xây khi

- Dữ liệu có quy mô nhỏ hoặc vừa, ít nguồn, tương đối ổn định và yêu cầu ít thay đổi.
- Quy tắc nghiệp vụ đặc thù, khó mô tả bằng cấu hình có sẵn của công cụ.
- Cần kiểm thử tự động ở mức mà công cụ trực quan đang xét chưa đáp ứng tốt.
- Có yêu cầu giữ dữ liệu trong hạ tầng của tổ chức.
- Đội có kỹ năng lập trình và có người tiếp tục bảo trì sau triển khai.
- Mục tiêu học tập yêu cầu tự triển khai để hiểu cách xử lý dữ liệu bên dưới công cụ.

### 6.7.2. Nên mua hoặc dùng dịch vụ khi

- Có nhiều nguồn; việc kết nối phải xử lý xác thực, phân trang, giới hạn tần suất và thay đổi lược đồ riêng của từng nguồn SaaS.
- Dữ liệu lớn, tăng nhanh và cần mở rộng ngang hoặc xử lý song song.
- Cần lineage, catalog, phân quyền và nhật ký truy cập để quản trị, kiểm toán.
- Đội ít người và không có nhân lực chuyên trách bảo trì mã ETL tự viết.
- Cần triển khai sớm, không đủ thời gian xây nền tảng riêng.
- Vận hành yêu cầu cam kết SLA và kênh hỗ trợ chính thức.

### 6.7.3. Mô hình kết hợp

Có thể kết hợp công cụ sẵn có với mã tự viết. Ví dụ, Fivetran đọc nguồn SaaS vào kho, dbt biến đổi, Airflow điều phối và Python xử lý phần đặc thù. Một phương án khác dùng SSIS cho nguồn Microsoft, Python cho các nguồn còn lại. Cách kết hợp cho phép chọn công cụ theo từng việc, nhưng phải tính thêm công tích hợp, theo dõi và quản lý lỗi giữa các thành phần.

## 6.8. Chi phí và đội ngũ

Giá phụ thuộc hợp đồng, quy mô, khu vực và thời điểm, nên nhóm chỉ xét cơ cấu chi phí. **Giấy phép** thường tính theo năm hoặc dự án, dễ dự đoán nhưng có thể tăng khi gia hạn, mở rộng. **Sử dụng** tính theo khối lượng hoặc tài nguyên, linh hoạt nhưng khó dự đoán khi dữ liệu tăng hay job kéo dài do cấu hình sai. **Lao động** gồm phát triển, vận hành, bảo trì và xử lý lỗi; thường lớn nhưng dễ bị bỏ sót khi chỉ xem hóa đơn. **Chuyển đổi** gồm viết lại logic, đào tạo và gián đoạn, có thể tốn kém khi logic gắn với metadata độc quyền.

Tự viết cần kỹ năng lập trình, cơ sở dữ liệu và đọc log. Công cụ trực quan thiên về hiểu nghiệp vụ, không nhất thiết cần lập trình sâu. Dịch vụ cloud cần kiến thức kiến trúc, bảo mật và kiểm soát chi phí. Giảm viết mã vẫn cần người cấu hình, vận hành, chỉ khác loại kỹ năng.

## 6.9. Nhận định cho bối cảnh đồ án

Nhóm chọn tự viết vì ba lý do. Tự triển khai SCD2, watermark, khóa và kiểm chứng giúp hiểu cơ chế xử lý. Quy mô nhỏ, nên dùng Informatica hay Glue cho 120 dòng có thể vượt nhu cầu. Logic Python cũng dễ kiểm thử bằng công cụ quen thuộc, phù hợp yêu cầu môn học.

Nhận định này giới hạn ở bài thực hành. Khi yêu cầu quản trị hoặc chi phí bảo trì cao hơn, cần cân nhắc công cụ sẵn có và cloud. Kết quả hiện tại chưa đủ để khuyến nghị mọi tổ chức tự viết ETL.


# Chương 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 7.1. Kết quả đạt được

Nhóm đã xây dựng quy trình tích hợp dữ liệu sinh viên và thanh toán từ hai nguồn. So với mục tiêu ở Chương 1, kết quả được tổng hợp dưới đây theo chức năng đã triển khai và các lần kiểm tra thực tế.

**Chức năng đã triển khai** gồm trích xuất, chuẩn hóa, loại trùng, nạp bảng chiều SCD2 và bảng sự kiện. Quy trình ghi reject, tính điểm chất lượng, kiểm chứng sau nạp và hỗ trợ dọn dữ liệu cũ. Các chức năng được gọi qua giao diện dòng lệnh chung, với ba chế độ chạy và ba tình huống lỗi mô phỏng.

**Kiểm tra dữ liệu sau nạp** cho thấy lần chạy lại không làm đổi số dòng bảng chiều và bảng sự kiện. Khi thử các tình huống lỗi, dữ liệu phân tích được giữ nguyên, phù hợp cơ chế transaction và rollback đã thiết kế. Thí nghiệm SCD2 cũng cho thấy phiên bản cũ được đóng nhưng vẫn giữ lại, còn phiên bản mới được tạo với số phiên bản tăng. Đây là kết quả trong các tình huống đã kiểm tra.

**Kết quả kiểm thử** gồm 483 trường hợp, trong đó 482 đạt và 1 bỏ qua. Kịch bản T01-T16 đạt 16/16 trên lược đồ tách biệt. Số liệu được lưu trong artifact của từng lần chạy để có thể đối chiếu lại; các trường hợp bị bỏ qua không được coi là đã đạt.

**Hiệu năng đã đo** với 10.000 giao dịch đạt thông lượng nạp gần 9.000 dòng/giây và bộ nhớ đỉnh 67,2 MiB trên máy cá nhân. Kết quả phù hợp quy mô của bài thực hành. Nhóm chưa có phép đo trên dữ liệu lớn hơn để kết luận khả năng mở rộng.

**Về học tập**, nhóm đã gắn ETL, ELT, SCD, watermark, idempotency, kiểm toán batch và khóa tương tranh với mã nguồn và kiểm thử. Ví dụ, watermark được dùng khi đọc tăng dần, rollback được kiểm tra bằng lỗi giữa chừng. Qua đó, nhóm có thể giải thích các quyết định triển khai.

## 7.2. Hạn chế

**Quy mô thử nghiệm còn nhỏ.** Phép đo chính dùng 120 dòng, còn benchmark dùng 10.000 giao dịch. Nhóm chưa đo thời gian giữ khóa, bộ nhớ và thời gian nạp khi dữ liệu tăng lên hàng triệu dòng.

**Chưa có CDC theo binlog.** Trích xuất tăng dần dựa vào `updated_at`, nên có thể bỏ sót thay đổi không cập nhật trường này, chẳng hạn xóa cứng hoặc cập nhật SQL trực tiếp ngoài ứng dụng.

**Chưa xử lý xóa ở nguồn.** Khi sinh viên bị xóa tại nguồn, kho vẫn giữ các phiên bản đã có và chưa đánh dấu trạng thái đã xóa. Lịch sử còn được bảo toàn, nhưng báo cáo hiện hành có thể gây hiểu nhầm nếu coi mọi sinh viên trong kho đều còn tồn tại ở nguồn.

**Chưa có giao diện và phân quyền theo vai trò.** Người dùng thao tác qua dòng lệnh; chương trình chưa ghi nhật ký kiểm toán truy cập. Đây là các chức năng cần xem xét nếu có nhiều người cùng sử dụng.

**Chưa đo độ phủ dòng mã.** Môi trường đo chưa cài công cụ đo tương ứng. Những chức năng có kiểm thử đã được liệt kê, nhưng từ đó chưa thể suy ra tỷ lệ dòng mã được thực thi.

Các phần chưa triển khai khác gồm cloud, điều phối tự động, cảnh báo batch lỗi và mã hóa dữ liệu nhạy cảm. Khi đưa chương trình ra ngoài phạm vi bài thực hành, cần đánh giá lại những yêu cầu này theo môi trường sử dụng.

## 7.3. Hướng phát triển

**Ngắn hạn:** bổ sung đo độ phủ dòng với ngưỡng tối thiểu, cảnh báo khi batch lỗi hoặc điểm chất lượng không đạt. Nếu đặt lịch chạy định kỳ, cần giữ cơ chế chống chạy trùng. Phép benchmark cũng có thể đưa vào kiểm tra định kỳ để phát hiện khi sửa mã làm giảm hiệu năng.

**Trung hạn:** bổ sung CDC qua binlog MySQL để nhận thay đổi theo thời gian thực; xử lý xóa mềm bằng `is_deleted` và đóng phiên bản tương ứng. Mô hình có thể thêm chiều học kỳ, chiều khoa và bảng tổng hợp. Nhóm cũng đề xuất dùng Airflow để quản lý lịch chạy và Docker Compose để đóng gói môi trường.

**Dài hạn:** thiết kế lại bước nạp nếu cần xử lý song song theo phân vùng hoặc dữ liệu hàng triệu dòng. Những phần cần bổ sung gồm lineage, catalog, phân quyền, kiểm toán truy cập và mã hóa hoặc che giấu dữ liệu nhạy cảm. Có thể khảo sát phát hiện bất thường theo phân bố dữ liệu để hỗ trợ các ngưỡng kiểm tra cố định.

## 7.4. Bài học kinh nghiệm

**Thống nhất hợp đồng dữ liệu trước khi viết mã.** Viết rõ quy tắc chuẩn hóa, mã lỗi và trạng thái batch giúp các thành viên giảm sửa logic khi ghép phần việc. Hợp đồng cũng là căn cứ kiểm thử độc lập với cách cài đặt.

**Chạy lại phải được kiểm tra riêng.** Lần nạp đầu thành công chưa chứng minh chạy lại sẽ đúng. Khóa nghiệp vụ, thời điểm nguồn, upsert và ghi stale phải hoạt động cùng nhau; thiếu một phần có thể gây nạp trùng hoặc xử lý sai bản ghi cũ.

**Bản ghi bị loại cần đủ thông tin để tra lỗi.** Nhóm giữ dữ liệu lỗi, mã lý do và vị trí dòng nguồn. Khi số dòng nạp khác số dòng đầu vào, bảng reject giúp giải thích dòng nào bị loại và vì sao.

**Cơ chế kiểm thử cũng cần được kiểm tra.** Cách ly và tripwire không kiểm tra trực tiếp quy tắc nghiệp vụ, nhưng giúp ngăn truy cập nhầm dữ liệu dùng chung. Một bộ kiểm thử chạy được vẫn cần có biện pháp xác nhận nó đang dùng đúng môi trường.

## 7.5. Kết luận

Bài thực hành cho thấy ETL cần làm nhiều hơn đọc nguồn rồi ghi sang đích. Nhóm phải xác định quy tắc dữ liệu, chọn mô hình phù hợp, bảo đảm chạy lại không tạo sai lệch và lưu thông tin để tra lỗi. Kiểm thử cùng kết quả chạy là căn cứ đánh giá. Khi dùng công cụ thương mại, các yêu cầu nghiệp vụ và kiểm tra này vẫn cần được xác định.

Giải pháp đáp ứng các chức năng trong phạm vi bài và có artifact để kiểm tra lại. Khả năng áp dụng rộng hơn còn phụ thuộc quy mô, yêu cầu vận hành và những tình huống chưa kiểm thử. Đây là căn cứ đề xuất hướng phát triển.

## 7.6. Ghi nhận sử dụng công cụ AI

Nhóm dùng trợ lý AI (Claude Code và Codex) để hỗ trợ soạn tài liệu, rà soát mã, lập bảng từ artifact và đối chiếu số liệu với `docs/evidence/`. Công cụ gợi ý cách diễn đạt và những điểm cần kiểm tra giữa các chương; nhóm quyết định thiết kế và nội dung cuối cùng.

Đề xuất của AI được đối chiếu với mã nguồn, tài liệu trong `docs/evidence/` và kết quả chạy trên lược đồ riêng. Nội dung chưa kiểm chứng không được dùng làm căn cứ kết luận. Nhóm chịu trách nhiệm về kiến trúc, thiết kế và số liệu.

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

**Yêu cầu:** Python 3.11 trở lên, MySQL 8.0 trở lên, các gói trong `requirements.txt` và quyền ghi thư mục artifact.

**Dựng cơ sở dữ liệu:** chạy lần lượt các lệnh sau:

```bash
docker compose up -d mysql
mysql -h 127.0.0.1 -u root -p < sql/source/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/source/02_seed.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_incremental.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_scd2.sql
```

**Cấu hình:** truyền mật khẩu qua biến môi trường, không lưu trong tệp cấu hình; chạy `doctor` để kiểm tra:

```bash
export SOURCE_PASSWORD='...'
export TARGET_PASSWORD='...'
python -m etl doctor --config config/etl.yaml
```

**Chạy batch:** chọn lệnh nạp đầy đủ, tăng dần hoặc chạy thử:

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl run --config config/etl.yaml --mode incremental
python -m etl run --config config/etl.yaml --mode dry-run
```

**Kiểm chứng và truy vết:** tra theo mã batch hoặc mã sinh viên; lệnh cuối xem xu hướng chất lượng:

```bash
python -m etl verify --batch-id <batch_id> --config config/etl.yaml
python -m etl trace --ma-sv SV005 --config config/etl.yaml
python -m etl dq-trend --last 5 --config config/etl.yaml
```

**Kiểm thử và nghiệm thu:** đặt biến cách ly và lược đồ đo trước khi chạy:

```bash
export ETL_TEST_ISOLATED=1
export SOURCE_DB=payment_db_rpt2
export TARGET_DB=edu_dw_rpt2
python -m pytest tests -q
python -m pytest tests -q -m "not integration"
python scripts/acceptance.py
```

**Dọn dẹp:** chạy thử để xem danh sách trước khi xóa:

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
