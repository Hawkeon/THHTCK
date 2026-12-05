<div class="cover">

**HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG**
**VIỆN KHOA HỌC KỸ THUẬT BƯU ĐIỆN**

**BÁO CÁO CUỐI KỲ**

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

<div class="cover">

**HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG**
**VIỆN KHOA HỌC KỸ THUẬT BƯU ĐIỆN**

**BÁO CÁO CUỐI KỲ**

## XÂY DỰNG QUY TRÌNH ETL ĐỂ ĐỒNG BỘ VÀ CHUẨN HÓA DỮ LIỆU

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

Khi cần xác định tỷ lệ sinh viên hoàn tất học phí theo học kỳ, dữ liệu từ phần mềm quản lý sinh viên và hệ thống thanh toán có thể không khớp hoặc không ghép được. Vấn đề này xuất phát từ việc dữ liệu đại học thường nằm trong nhiều hệ thống được xây dựng ở các thời điểm khác nhau, kể cả thư viện và các công cụ hành chính. Mỗi hệ thống phục vụ phạm vi riêng; nhu cầu tổng hợp lại đòi hỏi quy tắc tích hợp chung. ETL (Extract - Transform - Load) là cách tiếp cận được nhóm sử dụng để xử lý yêu cầu đó.

Báo cáo trình bày việc xây dựng ETL cho danh sách sinh viên dạng CSV và giao dịch thanh toán trong MySQL. Nhóm tập trung vào khả năng chạy lại an toàn, dấu vết lịch sử xử lý và cơ chế cô lập dữ liệu lỗi để bảo vệ kho. Lịch sử thay đổi hồ sơ sinh viên được lưu theo SCD Type 2, làm cơ sở xem xét dữ liệu theo thời điểm.

Bảy chương đi từ tổng quan, cơ sở lý thuyết, phân tích và thiết kế đến triển khai, kiểm thử và kết quả, so sánh công cụ ETL, rồi kết luận và hướng phát triển. Số liệu tại Chương 5 đều lấy từ lần chạy thực tế của phiên bản mã nguồn tại thời điểm đo, sử dụng lược đồ tách biệt với dữ liệu dùng chung. Nhóm trình bày kết quả đo thay vì dùng ước lượng cho kiểm thử, đồng thời giới hạn kết luận theo phạm vi bằng chứng thu được.

# LỜI CẢM ƠN

Em xin cảm ơn Nguyễn Huy Trung đã hướng dẫn và góp ý trong quá trình thực hiện, nhất là về cách xử lý tính lặp lại và kiểm chứng dữ liệu sau nạp. Những trao đổi, kiểm tra chéo kết quả với các bạn lớp RIPT1305-20261-02 cũng giúp em hoàn thiện bài làm. Em cảm ơn quý thầy cô Viện Khoa học Kỹ thuật Bưu điện đã tạo điều kiện về tài liệu và môi trường thực hành. Với thời gian và kinh nghiệm còn hạn chế, báo cáo có thể còn thiếu sót; em mong nhận được nhận xét của thầy cô để tiếp tục sửa chữa.

# PHÂN CÔNG CÔNG VIỆC

Ba thành viên chia việc theo ba tầng của quy trình ETL, mỗi tầng do một người chịu trách nhiệm chính và bàn giao kèm kiểm thử. Ranh giới giữa ba phần được chốt bằng hợp đồng dữ liệu trong `etl/models.py` và `docs/contracts.md`, nhờ đó mỗi người làm việc song song trên nhánh riêng. Trước khi hợp nhất vào `dev`, mỗi thay đổi phải qua bộ kiểm thử tự động và được một thành viên khác đọc lại.

| STT | Họ và tên | MSSV | Vai trò | Phần việc chính | Sản phẩm bàn giao | Tỷ lệ |
|---|---|---|---|---|---|---|
| 1 | Phạm Tiến Đạt | B24DCCC058 | Nhóm trưởng: Trích xuất nguồn (A) | Điều phối chung; hợp đồng dữ liệu (`etl/models.py`, `docs/contracts.md`); trích xuất CSV/MySQL; landing; mã hoá; ổn định nạp lại | `etl/extract.py`, `etl/csv_utils.py`, `docs/contracts.md`, lịch sử merge | 30% |
| 2 | Phan Hải Đức | B24DCCC072 | Biến đổi và chất lượng dữ liệu (B) | Chuẩn hoá; quy tắc kiểm tra; đối chiếu DQ; phân loại reject `etl_reject`; scorecard; kiểm thử biến đổi | `etl/transform.py`, `etl/rules.py`, `etl/dq.py`, `tests/test_transform.py`, `tests/test_dq.py` | 35% |
| 3 | Nguyễn Tùng Dương | B24DCCC088 | Nạp và điều phối (C) | Nạp SCD Type 2; điều phối pipeline; batch audit; verify; doctor; khoá và thử lại; lưu trữ vòng đời; kịch bản nghiệm thu | `etl/load.py`, `etl/pipeline.py`, `etl/verify.py`, `etl/doctor.py`, `scripts/acceptance.py` | 35% |

*Ghi chú: Lớp học phần RIPT1305-20261-02.*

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

Hệ thống giao dịch thường ưu tiên từng nghiệp vụ và tổ chức dữ liệu với mức chuẩn hóa cao, nên việc tổng hợp phân tích có thể gặp trở ngại. Cùng một sinh viên có thể mang định danh `SV001`, `sv-001` và `1` ở các nguồn khác nhau. Dữ liệu còn có ngày sai định dạng, số tiền có dấu phân cách, email không hợp lệ và bản ghi trùng. Khi phải chạy lại sau sự cố, thiếu cơ chế bảo vệ có thể dẫn đến nhân đôi dữ liệu hoặc ghi đè sai.

Nhóm xác định bốn yêu cầu: đồng bộ hai nguồn khác định dạng, chuẩn hóa theo quy tắc chung, giữ kết quả khi chạy lại và lưu lịch sử thay đổi. Yêu cầu cuối gắn với câu hỏi "tại thời điểm giao dịch, sinh viên này thuộc lớp nào". Giải pháp còn phải chạy trên máy cá nhân với Docker, có lệnh kiểm tra môi trường, kiểm chứng sau nạp và bộ kiểm thử tự động đủ tin cậy để bàn giao.

## 1.2. Hai nguồn dữ liệu

Tệp `sinh_vien.csv` có 60 dòng dữ liệu và một dòng tiêu đề (Bảng 1.1). Nhóm chủ động đưa vào các lỗi thường gặp: mã sai định dạng, họ tên rỗng, ngày sinh không hợp lệ hoặc ở tương lai, email sai, dòng trùng và khoảng trắng thừa. Đây là đầu vào khảo sát xử lý lỗi, không phải mẫu đại diện cho chất lượng dữ liệu sinh viên nói chung.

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

Với nguồn thanh toán, nhóm sử dụng bảng `thanh_toan` trong MySQL gồm 60 dòng (Bảng 1.2). Kiểu dữ liệu được hệ quản trị kiểm soát chưa đủ để bảo đảm giá trị có ý nghĩa nghiệp vụ. Trong bảng mẫu vẫn có số tiền bằng 0 hoặc âm, mã sinh viên không tồn tại, học kỳ sai định dạng và trạng thái ngoài tập cho phép.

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

**Mục tiêu kỹ thuật:** xây dựng quy trình chạy bằng một lệnh, nhận cấu hình từ YAML và biến môi trường; trích xuất CSV, MySQL vào landing và staging, rồi biến đổi theo hợp đồng dữ liệu để phân tách bản ghi chuẩn với bản ghi lỗi có mã lý do. Đích nạp là mô hình hình sao với SCD Type 2 cho chiều sinh viên. Tính lặp lại được kiểm soát cùng nhật ký batch, artifact và điểm chất lượng; các lệnh kiểm tra môi trường, kiểm chứng, truy vết và dọn dẹp phục vụ vận hành.

**Mục tiêu kiểm chứng:** tách kiểm thử thuần khỏi kiểm thử tích hợp để nhận diện phạm vi của từng kết quả; thực hiện nghiệm thu đầu-cuối T01-T16 trên lược đồ tách biệt; ghi lại thời gian, số dòng và hiệu năng từ phép đo thực tế.

## 1.4. Phạm vi

**Trong phạm vi:** quy trình xử lý theo lô cho hai nguồn, nạp vào bảy bảng đích gồm hai staging, hai bảng kho và ba bảng vận hành. Thiết kế bao gồm trích xuất tăng dần theo watermark, SCD2 cho `dim_sinh_vien` và năm chiều chất lượng với ngưỡng cấu hình. Kiểm chứng sau nạp, khóa tương tranh, thử lại và dọn dẹp được triển khai cùng bộ kiểm thử tự động và kịch bản nghiệm thu.

**Ngoài phạm vi:** nhóm chưa triển khai giao diện người dùng, hạ tầng cloud hoặc phân tán, cũng chưa xử lý dữ liệu phi cấu trúc. CDC theo binlog, mô hình OLAP và dashboard, xóa cứng ở nguồn và mã hóa dữ liệu nhạy cảm được đặt ngoài giới hạn thực hiện của đồ án.

## 1.5. Phương pháp và bố cục

Phương pháp gồm bốn bước: chốt hợp đồng dữ liệu trong `docs/contracts.md` trước khi viết mã; thiết kế mô hình hình sao và luồng ba tầng; triển khai theo module đi kèm kiểm thử; đo trên hệ thống thật với lược đồ tách biệt. Kết quả đo là căn cứ đối chiếu thiết kế với hành vi thực thi.

Bảy chương lần lượt trình bày: Chương 1 tổng quan; Chương 2 cơ sở lý thuyết; Chương 3 phân tích và thiết kế; Chương 4 triển khai; Chương 5 kiểm thử và kết quả; Chương 6 so sánh với công cụ ETL; Chương 7 kết luận và hướng phát triển. Phụ lục A cung cấp hướng dẫn chạy, Phụ lục B tập hợp mã lỗi và Phụ lục C nêu chi tiết nghiệm thu.

# Chương 2. CƠ SỞ LÝ THUYẾT

## 2.1. ETL và ELT

Trong quy trình ETL, Extract đọc dữ liệu nguồn, Transform làm sạch và chuẩn hóa, còn Load ghi kết quả vào mô hình đích. ELT đổi thứ tự hai giai đoạn sau: dữ liệu thô được nạp trước, rồi biến đổi bằng ngôn ngữ của hệ thống đích. Việc kho dữ liệu đám mây tách lưu trữ khỏi tính toán có thể làm biến đổi tại chỗ ít tốn kém hơn di chuyển dữ liệu, qua đó giải thích sự phổ biến của ELT. Lựa chọn giữa hai cách vì thế gắn với nơi thực hiện và kiểm soát biến đổi.

Xét ở điểm kiểm soát, ETL kiểm tra và chặn dữ liệu sai trước khi nạp vào kho, trong khi ELT thực hiện kiểm tra sau khi dữ liệu thô đã vào đích. Nhóm chọn ETL cho đích MySQL vì yêu cầu "không làm hỏng kho khi nguồn lỗi" đòi hỏi kiểm soát trước bước nạp. Biến đổi ở tầng ứng dụng cũng thuận tiện cho kiểm thử bằng Python. Lập luận này phù hợp với phạm vi đồ án, không hàm ý ETL ưu thế hơn ELT trong mọi kiến trúc.

## 2.2. Kho dữ liệu, data mart và mô hình hình sao

Khái niệm kho dữ liệu của Inmon [2] nhấn mạnh dữ liệu tích hợp phục vụ phân tích và tính ổn định sau nạp. Data mart giới hạn vào một chủ đề hoặc nhóm người dùng. Mô hình hình sao của Kimball và Ross [1] đặt bảng sự kiện chứa phép đo, khóa ngoại ở trung tâm; các bảng chiều cung cấp ngữ cảnh. Cách tổ chức này giúp truy vấn đơn giản, ít phép nối, đổi lại là dữ liệu mô tả dư thừa và nhu cầu quản lý phiên bản khi thuộc tính chiều thay đổi.

Hai bảng phân tích `dim_sinh_vien` và `fact_thanh_toan` trong đồ án tạo thành một data mart nhỏ về sinh viên và học phí. Cách gọi này thể hiện đúng giới hạn chủ đề của mô hình.

## 2.3. Khóa nghiệp vụ và khóa thay thế

Khóa nghiệp vụ nhận diện đối tượng theo cách người dùng hiểu, chẳng hạn `SV001`; khóa thay thế do kho sinh ra, thường là số nguyên tự tăng. Theo mô hình chiều [1], tách hai loại khóa giúp kho ổn định khi nguồn đổi cách đánh mã và có thể tăng tốc phép nối. Với SCD2, một khóa nghiệp vụ gắn với nhiều khóa thay thế, mỗi khóa ứng với một phiên bản theo thời gian.

Áp dụng sự phân biệt trên, nhóm đặt khóa chính `student_sk` và ràng buộc duy nhất `(ma_sv, version)` cho `dim_sinh_vien`. Bảng `fact_thanh_toan` tham chiếu phiên bản chiều qua khóa ngoại `student_sk`.

## 2.4. Làm sạch, chuẩn hóa và khử trùng lặp

Giá trị lỗi có thể được sửa khi suy ra được, thay bằng mặc định hoặc loại khỏi tập nạp. Nhóm chọn "loại bỏ và ghi nhận" đối với trường bắt buộc, chỉ "sửa có kiểm soát" khi quy tắc rõ ràng: `sv-001` thành `SV001`, còn `XX1` bị loại với `INVALID_STUDENT_ID`. Email sai định dạng vẫn giữ dòng nhưng đặt NULL và ghi cảnh báo `INVALID_EMAIL`. Hai cách xử lý phân biệt lỗi làm mất khả năng nạp với lỗi có thể cô lập ở cấp trường.

Các phép chuẩn hóa nghiệp vụ gồm cắt và gộp khoảng trắng, chuyển mã sang chữ hoa, chuyển email sang chữ thường, thống nhất định dạng ngày và bỏ dấu phân cách trong số tiền. Nhóm quy định các phép này tại `docs/mapping.md`, `etl/rules.py` và `etl/transform.py`, để cách sửa giá trị có thể được đối chiếu với quy tắc thay vì phụ thuộc suy đoán khi xử lý.

Để khử trùng lặp, bản ghi được gom theo khóa nghiệp vụ đã chuẩn hóa rồi sắp xếp giảm dần theo `source_updated_at`; `row_no` là tiêu chí phụ. Chỉ bản ghi đầu được giữ, các bản còn lại mang mã `DUPLICATE`. Quy tắc chọn bản ghi được xác định rõ nhằm bảo đảm kết quả không phụ thuộc thứ tự đọc tệp.

## 2.5. Năm chiều chất lượng dữ liệu

DAMA-DMBOK [3] cung cấp khung tham chiếu về quản lý chất lượng dữ liệu. Trong phạm vi triển khai, nhóm cụ thể hóa năm chiều bằng các phép tính trực tiếp từ dữ liệu và bảng reject dưới đây. Cần phân biệt tên chiều chất lượng với chỉ báo đang dùng để đo chiều đó:

- **Độ đầy đủ:** `1 − ô rỗng / (3 × số sinh viên hợp lệ)`, tính trên ba trường tùy chọn `email`, `lop`, `khoa`.
- **Độ hợp lệ:** `số bản ghi hợp lệ / tổng đầu vào`.
- **Tính duy nhất:** `1 − số DUPLICATE / tổng đầu vào`.
- **Tính nhất quán:** `1 − số ORPHAN_STUDENT / tổng đầu vào`.
- **Tính kịp thời:** `1 − số FUTURE_DATE / tổng đầu vào`.

Bên cạnh các chỉ báo chất lượng, nhóm theo dõi số dòng trích xuất, số dòng nạp, reject theo mã, thời gian từng giai đoạn và thông lượng nạp. Đây là các số đo phục vụ chẩn đoán vận hành.

## 2.6. Slowly Changing Dimension

SCD Type 1 ghi đè giá trị cũ, đơn giản nhưng mất lịch sử. SCD Type 2 thêm dòng cho mỗi thay đổi, dùng `valid_from`, `valid_to`, `is_current`, `version` để quản lý hiệu lực; dòng cũ đóng, dòng mới mở. SCD Type 3 thêm cột lưu giá trị trước, chỉ giữ được một mức lịch sử. Cách phân loại của Kimball và Ross [1] đặt yêu cầu lịch sử bên cạnh chi phí triển khai khi lựa chọn dạng cập nhật.

Nhu cầu xác định hồ sơ sinh viên tại thời điểm giao dịch dẫn nhóm đến lựa chọn SCD2 cho `dim_sinh_vien`. Một phiên bản có hiệu lực tại `t` khi `valid_from <= t < valid_to`, tức khoảng nửa mở. Nếu bản cũ đóng tại `T` và bản mới mở tại `T`, mốc `T` chỉ thuộc bản mới, tránh chồng lấn ở biên. Logic nạp cùng kiểm thử chịu trách nhiệm duy trì điều kiện "mỗi khóa nghiệp vụ có tối đa một phiên bản đang mở".

## 2.7. Tính lặp lại và watermark

Tính idempotent được hiểu là thực hiện nhiều lần vẫn cho kết quả như thực hiện một lần. Yêu cầu này xuất phát từ những tình huống vận hành cụ thể: batch dừng giữa chừng, lịch chạy kích hoạt trùng hoặc người vận hành chạy lại để kiểm tra. Trong đồ án, ràng buộc duy nhất trên khóa nghiệp vụ được kết hợp với upsert thay cho xóa toàn bộ. So sánh `source_updated_at` giúp nhận diện bản ghi cũ để bỏ qua và ghi mã `STALE_RECORD`.

Watermark đánh dấu phần dữ liệu đã xử lý thành công, thường bằng `updated_at` lớn nhất của lần chạy trước. Nhóm đặt ba điều kiện: chỉ cập nhật sau thành công, không cho mốc giảm và đọc chồng lấn để bắt bản ghi đến muộn. Mỗi nguồn có một dòng trong `etl_watermark`; đọc từ `watermark − overlap`, ghi bằng `GREATEST` trong cùng giao dịch đánh dấu thành công. Do phần đọc chồng lấn có dữ liệu đã xử lý, watermark phải được xét cùng tính lặp lại.

## 2.8. Kiểm toán batch, giao dịch và khóa tương tranh

Mỗi lần chạy để lại dấu vết kiểm toán về thời điểm, chế độ, số dòng đọc, nạp, loại và trạng thái kết thúc. Bảng `etl_batch` sử dụng các trạng thái `RUNNING`, `SUCCESS`, `FAILED`. Landing, báo cáo chất lượng, reject, bộ đếm và nhật ký được đặt trong thư mục artifact riêng của batch, làm căn cứ cho chẩn đoán và nghiệm thu.

Giao dịch được dùng để tránh lưu dữ liệu phân tích ở trạng thái nạp dở. Nhóm nạp chiều và sự kiện trong cùng một giao dịch, còn batch và reject được ghi bằng kết nối tự cam kết riêng. Sự tách biệt này giữ lại thông tin lỗi ngay cả khi giao dịch nạp bị cuộn lại.

Hai tiến trình đồng thời có thể đọc cùng một watermark và tạo kết quả sai. Để kiểm soát tình huống đó, nhóm dùng khóa tư vấn MySQL (`GET_LOCK`/`RELEASE_LOCK`); theo tài liệu MySQL [4], khóa gắn với phiên kết nối và được giải phóng khi phiên kết thúc. Chính sách thử lại cũng giới hạn phạm vi: chỉ áp dụng cho các mã `1205`, `1213`, `2006`, `2013`, với thời gian chờ tăng theo cấp số nhân kèm nhiễu ngẫu nhiên.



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

Nhóm tổ chức kiến trúc thành ba tầng dữ liệu, đi kèm một tầng điều khiển. Cách phân chia này tách nơi lưu bản gốc khỏi nơi dữ liệu đã đủ điều kiện phục vụ phân tích.

**Tầng landing** giữ bản sao nguyên trạng của nguồn trong thư mục `run_<batch_id>`, kèm mã băm để phát hiện thay đổi. Không có phép biến đổi ở tầng này. Giá trị của landing nằm ở khả năng tái lập và đối chiếu đầu vào khi kết quả nạp cần được kiểm tra lại.

**Tầng staging** lưu dữ liệu thô trong `stg_sinh_vien` và `stg_thanh_toan`. Ngoài các cột `*_raw`, mỗi dòng có `batch_id`, `row_no` và `created_at`; `raw_line` được bổ sung cho `stg_sinh_vien`, còn `raw_json` dành cho `stg_thanh_toan`. Tầng trung gian này nối dữ liệu ở tệp nguồn với quá trình nạp kho mà vẫn giữ ngữ cảnh dòng.

**Tầng warehouse** dành cho truy vấn phân tích, gồm `dim_sinh_vien` và `fact_thanh_toan`. Dữ liệu tại đây đã qua chuẩn hóa, khử trùng lặp và gán khóa thay thế; các tầng trước không phục vụ truy vấn phân tích trong thiết kế này.

**Tầng điều khiển** tập hợp `etl_batch`, `etl_reject`, `etl_watermark` cùng các module Python để điều phối và ghi nhận quá trình xử lý.

**Hình 3.1: Kiến trúc ba tầng của quy trình ETL**

![Hình 3.1: Kiến trúc ba tầng của quy trình ETL](figures/fig-3-1.png)

Quy trình nạp cấu hình, lấy khóa tương tranh, tạo batch `RUNNING` và thư mục artifact, rồi đọc watermark nếu chạy tăng dần. Hai nguồn được trích xuất vào landing và staging. Sinh viên được biến đổi trước, sau đó tập mã sinh viên đã biết được thu thập để biến đổi thanh toán. Tiếp đến là ghi reject, tính điểm chất lượng, áp ngưỡng và nạp chiều, sự kiện trong một giao dịch. Cuối cùng, quy trình đọc lại stale, ghi artifact, kiểm chứng nếu bật, đánh dấu `SUCCESS` cùng cập nhật watermark và giải phóng khóa.

Thứ tự xử lý thể hiện sự đánh đổi giữa lưu dấu vết và cam kết dữ liệu. Reject được ghi trước bước nạp để vẫn còn căn cứ chẩn đoán khi nạp lỗi. Watermark lại chỉ được cập nhật ở cuối, tránh việc batch thất bại làm bỏ qua phần dữ liệu chưa xử lý thành công.

## 3.4. Mô hình dữ liệu

### 3.4.1. Sơ đồ thực thể - liên kết

**Hình 3.2: Sơ đồ thực thể - liên kết rút gọn**

![Hình 3.2: Sơ đồ thực thể - liên kết rút gọn](figures/fig-3-2.png)

Khóa ngoại từ `fact_thanh_toan.student_sk` đến `dim_sinh_vien.student_sk` ngăn sự kiện tham chiếu một phiên bản chiều không tồn tại. Trong bảng chiều, ràng buộc duy nhất `(ma_sv, version)` phân biệt phiên bản, còn chỉ mục `(ma_sv, is_current)` hỗ trợ tra cứu phiên bản mở. Điều kiện mỗi `ma_sv` chỉ có một phiên bản mở được duy trì bởi quy trình đóng bản cũ trước khi chèn bản mới. Với dữ liệu vận hành, `etl_reject.batch_id` tham chiếu `etl_batch.batch_id` qua `fk_reject_batch` và `ON DELETE CASCADE`: reject gắn với batch và được dọn khi batch bị xóa. Dòng batch đã tồn tại từ đầu nên reject vẫn ghi được khi batch lỗi. Riêng `etl_watermark.last_batch_id` không có khóa ngoại, nhờ đó mốc xử lý vẫn được giữ khi batch tương ứng đã bị xóa.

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

Ngoài cấu trúc trong bảng, thiết kế đặt `UNIQUE (ma_sv, version)`, chỉ mục `(ma_sv, is_current)` và các điều kiện `CHECK (version >= 1)`, `CHECK (is_current IN (0, 1))`, `CHECK (is_current = 0 OR valid_to IS NULL)`. Nhóm dùng `DATETIME(6)` thay cho `DATETIME` để phân biệt hai phiên bản liên tiếp trong cùng một giây. Độ chính xác này tránh việc làm tròn `valid_to` của bản cũ bằng `valid_from` của bản mới.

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

Ở bảng sự kiện, `UNIQUE (ma_giao_dich)` là ràng buộc chính phục vụ tính lặp lại. Khóa ngoại `fk_fact_tt_student` yêu cầu `student_sk` trỏ đến phiên bản chiều tồn tại. Hai điều kiện `CHECK (so_tien > 0)` và `CHECK (trang_thai IN ('SUCCESS', 'PENDING', 'FAILED'))` bổ sung kiểm soát tại đích đối với số tiền không dương và trạng thái ngoài tập cho phép.

### 3.4.4. Bảng vận hành

Dấu vết của lần chạy được lưu trong `etl_batch`: `batch_id`, chế độ `run_mode` (`FULL`, `DRY_RUN`, `INCREMENTAL`), trạng thái `status` (`RUNNING`, `SUCCESS`, `FAILED`) và `source_file_hash`. Thời điểm bắt đầu, kết thúc, các bộ đếm `extracted`, `valid`, `rejected`, `inserted`, `updated`, `skipped` cùng `error_message` cho phép đối chiếu diễn biến batch với kết quả dữ liệu.

Mỗi reject có `reject_id`, `batch_id`, `source`, `row_no`, `raw_record`, `rule_code`, `reason`, `disposition` và `created_at` trong `etl_reject`. Đối với tiến độ trích xuất, `etl_watermark` giữ `source_name`, `watermark_at`, `last_batch_id` và `updated_at`, với mỗi nguồn một dòng.

### 3.4.5. Vì sao chọn mô hình này

Nhóm cân nhắc ba phương án. Bảng phẳng đơn giản nhưng lặp thông tin sinh viên, không hỗ trợ SCD2. Hình sao với SCD1 gọn nhưng mất lịch sử, khiến báo cáo cũ bị tính lại theo lớp mới. Hình sao với SCD2 phức tạp hơn song trả lời được câu hỏi lịch sử, nên được chọn. Nhóm giới hạn chi phí bằng cách tập trung điều kiện thời gian trong một hàm, thêm chỉ mục phù hợp và để bảng sự kiện chỉ tham chiếu khóa thay thế.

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

Định dạng mã sinh viên phải được kiểm tra trước khi kiểm tra sự tồn tại của sinh viên trong luồng thanh toán. Làm ngược thứ tự có thể khiến mã sai định dạng bị gán `ORPHAN_STUDENT` thay cho `INVALID_STUDENT_ID`. Nhóm giữ sự phân biệt này để lỗi định danh không bị lẫn với lỗi tham chiếu nghiệp vụ.

## 3.6. Quy tắc chuẩn hóa

**Nhóm chuỗi:** dữ liệu được cắt và gộp khoảng trắng, loại ký tự điều khiển, kiểm tra giới hạn độ dài. Mã chuyển sang chữ hoa và bỏ ký tự phân cách; email chuyển sang chữ thường.

**Nhóm ngày:** ba định dạng được chấp nhận là `%d/%m/%Y`, `%Y-%m-%d`, `%d-%m-%Y`. Giá trị chỉ có ngày được hiểu tại 00:00:00. Ngày không tồn tại sinh `INVALID_DATE`, còn ngày ở tương lai sinh `FUTURE_DATE`; cả hai đều bị loại.

**Nhóm số:** sau khi bỏ dấu phân cách hàng nghìn và khoảng trắng, đầu vào phải chỉ gồm chữ số. Giá trị được chấp nhận khi lớn hơn 0 và không vượt 1 tỷ.

**Nhóm tập giá trị:** học kỳ phải khớp `^\d{4}-HK[12]$`, trạng thái phải thuộc `SUCCESS`, `PENDING`, `FAILED`. Nhóm loại giá trị ngoài tập thay vì tự ánh xạ sang giá trị gần nhất, bởi việc suy đoán có thể che giấu lỗi nghiệp vụ.

Tính tất định là yêu cầu của các phép chuẩn hóa: cùng đầu vào phải cho cùng đầu ra, không phụ thuộc thời điểm chạy hoặc thứ tự dòng. Kiểm thử đơn vị và đối chiếu hai lần chạy được dùng để kiểm chứng yêu cầu này.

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

Phụ lục B trình bày bảng mã đầy đủ, kèm tầng chịu trách nhiệm phát sinh từng lỗi.

## 3.8. Thiết kế batch và tính lặp lại

**Hình 3.3: Vòng đời trạng thái của một batch**

![Hình 3.3: Vòng đời trạng thái của một batch](figures/fig-3-3.png)

Một batch được khởi tạo ở `RUNNING`; khi các bước hoàn tất, trạng thái chuyển thành `SUCCESS`, còn lỗi không phục hồi dẫn đến `FAILED`. Nhóm không đưa thêm trạng thái trung gian, nhằm giữ cách diễn giải kết quả truy vấn trạng thái rõ ràng.

Ba mức bảo vệ phối hợp để duy trì tính lặp lại. **Mức khóa nghiệp vụ** dùng ràng buộc duy nhất trên mã đã chuẩn hóa, nên `sv-001` và `SV001` cùng nhận diện một sinh viên. Ở **mức upsert theo thời điểm nguồn**, bản đến cũ hơn hoặc bằng bị bỏ qua và ghi `STALE_RECORD`; bản mới hơn nhưng thuộc tính không đổi được bỏ qua không ghi reject; mới hơn và đổi thuộc tính thì tạo phiên bản SCD2. **Mức không xóa toàn bộ** tránh dùng `TRUNCATE` hay `DELETE` trên bảng đích, để lần chạy lỗi không xóa dữ liệu đã nạp.

Chế độ `FULL` đọc toàn bộ nguồn, còn `INCREMENTAL` chỉ đọc phần mới hơn watermark sau khi trừ cửa sổ chồng lấn. `DRY_RUN` dừng ở trích xuất và biến đổi: artifact và reject vẫn được ghi, nhưng chiều và sự kiện không được nạp. Ba chế độ có cùng quy tắc xử lý dữ liệu trong phạm vi các bước được thực hiện.

## 3.9. Kiểm chứng, kiểm tra môi trường và dọn dẹp

**Kiểm chứng sau nạp** thực hiện năm phép kiểm tra độc lập với logic nạp. Quy trình đếm sự kiện mồ côi, đối soát số dòng sự kiện với số dòng hợp lệ và đếm khóa nghiệp vụ có nhiều hơn một phiên bản mở. Checksum SHA-256 trên `ma_giao_dich`, `ma_sv`, `so_tien` được so với baseline; đồng thời, mọi `ma_sv` trong sự kiện phải có phiên bản chiều. Các kiểm tra trên dữ liệu thật có thể phát hiện sai lệch mà kiểm thử đơn vị chưa bộc lộ.

**Kiểm tra môi trường** bao gồm bảy mục: cấu hình đủ và đúng kiểu, kết nối MySQL 8.0 trở lên, sự tồn tại của hai lược đồ, các bảng và cột cần thiết, quyền đọc nguồn và ghi đích, dung lượng đĩa, khả năng ghi thư mục artifact. Người vận hành có thể đọc kết quả dạng văn bản hoặc JSON; mật khẩu không được in ra.

**Dọn dẹp** giữ N batch đã kết thúc gần nhất, mặc định 10, và bảo vệ batch `RUNNING`. Staging cùng artifact của batch cũ là đối tượng bị xóa. Khi chưa truyền cờ xác nhận, lệnh chỉ liệt kê nội dung dự kiến dọn.



# Chương 4. TRIỂN KHAI

## 4.1. Bản đồ module

Mỗi module được giao một trách nhiệm hẹp để nhóm có thể kiểm thử từng phần mà chưa cần dựng toàn bộ quy trình. Bảng dưới đây cho thấy cách phân chia đó trong mã nguồn.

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

Ranh giới giữa `rules.py` và `transform.py` cho phép kiểm tra một quy tắc mà không phải tạo bản ghi đầy đủ. Tương tự, chính sách thử lại trong `retry.py` có thể được kiểm thử bằng hàm giả, tách khỏi quản lý kết nối ở `db.py`. Nhóm chọn các ranh giới này dựa trên nhu cầu kiểm chứng hành vi độc lập.

## 4.2. Giao diện dòng lệnh

Điểm vào thống nhất là `python -m etl`. Bảng sau tập hợp các lệnh chính và tham số thường dùng:

**Bảng 4.2: Các lệnh CLI**

| Lệnh | Mục đích | Tham số tiêu biểu |
|---|---|---|
| `run` | Chạy một batch ETL | `--config`, `--mode`, `--chaos` |
| `doctor` | Kiểm tra môi trường | `--config`, `--json` |
| `verify` | Kiểm chứng sau nạp | `--batch-id`, `--config` |
| `dq-trend` | Xem điểm chất lượng các batch gần nhất | `--last` |
| `trace` | Truy vết sinh viên hoặc giao dịch | `--ma-sv`, `--ma-giao-dich` |
| `retention` | Dọn batch cũ | `--keep`, `--dry-run` |

Mã thoát 0 biểu thị lệnh thành công, còn giá trị khác 0 biểu thị thất bại. Khi đọc kết quả nghiệm thu, cần đặt mã thoát cạnh trạng thái batch để phân biệt "batch thất bại đúng thiết kế" với "lệnh bị lỗi". Hai ví dụ sử dụng:

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl doctor --config config/etl.yaml
```

## 4.3. Cấu hình

Giá trị cấu hình được lấy theo thứ tự ưu tiên tăng dần: mặc định trong mã, YAML, rồi biến môi trường. Như vậy, biến môi trường có thể ghi đè YAML mà không cần sửa tệp cấu hình khi chuyển môi trường chạy.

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

Đối với mật khẩu, nhóm dùng `SOURCE_PASSWORD`, `TARGET_PASSWORD` hoặc tệp được trỏ bởi biến môi trường thay vì ghi vào YAML. Lệnh `doctor` chỉ kiểm tra sự hiện diện của các biến cần thiết, không in giá trị của chúng.

## 4.4. Giao dịch và cuộn lại

Nhóm tách hai loại ghi theo yêu cầu phục hồi. **Ghi vận hành** gồm `etl_batch`, `etl_reject` và artifact; phần ghi cơ sở dữ liệu dùng kết nối tự cam kết riêng để giữ dấu vết khi nạp lỗi. **Ghi dữ liệu phân tích** gồm `dim_sinh_vien` và `fact_thanh_toan` trong cùng giao dịch, chiều trước, sự kiện sau. Nếu nạp sự kiện lỗi, thay đổi ở chiều cũng cuộn lại. Thiết kế đặt tính nguyên tử của kho cạnh yêu cầu giữ bằng chứng sự cố.

Trong giao dịch nạp, phiên bản cũ được đóng trước khi phiên bản mới được chèn. Đảo thứ tự có thể tạm thời vi phạm điều kiện "một phiên bản mở" và khiến cơ sở dữ liệu từ chối câu lệnh. Nhóm dùng chế độ `mid_load` để kiểm chứng lỗi giữa chừng; kết quả tại Chương 5 ghi nhận số dòng chiều và sự kiện không đổi sau cuộn lại.

## 4.5. Nạp theo lô với `executemany`

Chèn từng dòng có thể làm chi phí trao đổi mạng, phân tích câu lệnh và ghi log lặp lại nhiều lần. Nhóm sử dụng `executemany` với lô 1.000 dòng để giảm chi phí này:

```python
_BATCH_SIZE = 1000


def _executemany_chunks(cursor, sql, rows, chunk_size=_BATCH_SIZE):
    for start in range(0, len(rows), chunk_size):
        chunk = rows[start:start + chunk_size]
        cursor.executemany(sql, chunk)
```

Kích thước lô là điểm cân bằng giữa số vòng trao đổi, nhu cầu bộ nhớ và thời gian giữ khóa. Phép đo với dữ liệu mẫu 10.000 dòng cho thấy lô 1.000 đạt thông lượng nạp gần 9.000 dòng/giây (Chương 5). `executemany` không tự chia nhỏ câu lệnh; một lô vi phạm ràng buộc sẽ bị từ chối và giao dịch cuộn lại. Vì dữ liệu đã được kiểm tra trước nạp, nhóm xem tình huống đó là bất thường cần điều tra, thay vì tiếp tục bỏ qua lỗi.

## 4.6. Thuật toán SCD Type 2

### 4.6.1. Các bước xử lý

Thuật toán xét từng sinh viên theo trình tự sau:

1. Mã được chuẩn hóa trước khi truy tìm toàn bộ lịch sử phiên bản tương ứng.
2. Với mã chưa tồn tại, chèn phiên bản 1; `valid_from` lấy từ `source_updated_at`, hoặc thời điểm nạp nếu nguồn không có. Các giá trị còn lại là `valid_to = NULL`, `is_current = 1`, `version = 1`.
3. Với mã đã có lịch sử, đối chiếu `source_updated_at` của bản đến với phiên bản đang mở.
4. Thời điểm đến nhỏ hơn hoặc bằng dẫn đến bỏ qua bản ghi và ghi `STALE_RECORD`.
5. Bản đến mới hơn nhưng không đổi thuộc tính được bỏ qua mà không ghi reject.
6. Khi bản mới hơn có thuộc tính thay đổi, đóng phiên bản đang mở bằng `valid_to` tại thời điểm chuyển tiếp và `is_current = 0`. Sau đó chèn phiên bản mới với `version` tăng một, `valid_from` tại thời điểm chuyển tiếp, `valid_to = NULL`, `is_current = 1`.

Thông thường, `source_updated_at` của bản ghi đến được dùng làm thời điểm chuyển tiếp. Nếu mốc này nhỏ hơn hoặc bằng `valid_from` của bản đang mở, thuật toán cộng một microsecond để giữ khoảng hiệu lực dương. Tình huống cần xử lý này có thể xuất hiện khi hai bản ghi nguồn cùng một microsecond hoặc đồng hồ nguồn lùi.

### 4.6.2. Minh họa

Xét `SV001` ở phiên bản 1: `valid_from = 2025-01-11 08:00:00`, `valid_to = NULL`, `is_current = 1`. Khi họ tên ở nguồn được cập nhật tại `2025-07-01 09:00:00`, lần nạp tiếp theo tạo trạng thái hai dòng như dưới đây:

**Bảng 4.4: Kết quả SCD2 sau một lần cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

**Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2**

![Hình 4.1: Dòng thời gian hiệu lực của hai phiên bản SCD2](figures/fig-4-1.png)

Ví dụ lấy từ lần chạy thực tế trình bày tại Chương 5. Phiên bản mới nhận `student_sk` bằng 52 vì số tự tăng được cấp trên toàn bảng, sau các dòng sinh viên đã chèn trước đó. Khóa thay thế cần duy nhất, không cần liên tục trong lịch sử của từng khóa nghiệp vụ.

### 4.6.3. Chọn phiên bản cho bảng sự kiện

Để gán khóa chiều cho sự kiện, quy trình tìm khoảng hiệu lực chứa ngày giao dịch tại 00:00:00. Nếu lịch sử chưa bao phủ ngày đó, phiên bản sớm nhất được dùng cho giao dịch trước phiên bản đầu tiên; phiên bản muộn nhất được dùng cho giao dịch sau phiên bản cuối cùng. Hai quy tắc dự phòng này giữ giao dịch khỏi bị loại chỉ vì lịch sử chiều chưa đầy đủ.

Nhóm chọn ngày giao dịch làm căn cứ gán phiên bản. Nếu thay bằng thời điểm nạp, giao dịch cũ sẽ cùng trỏ đến phiên bản mới nhất, làm mất ý nghĩa lưu lịch sử của SCD2. Đây là sự khác biệt giữa thời điểm nghiệp vụ xảy ra và thời điểm quy trình xử lý dữ liệu.

## 4.7. Khóa tương tranh và thử lại

Trước khi tạo batch, quy trình lấy khóa; việc giải phóng được đặt trong khối `finally`:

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

Theo cơ chế khóa tư vấn MySQL [4], khóa thuộc về phiên kết nối. Nếu tiến trình bị kết thúc cưỡng bức hoặc kết nối đứt, máy chủ tự giải phóng khóa, tránh trạng thái treo có thể gặp khi dùng khóa dựa trên bảng. Không lấy được khóa vẫn để lại một dòng batch `FAILED`, được ghi qua kết nối riêng.

Chính sách thử lại chỉ nhận bốn mã: `1205` cho khóa chờ quá hạn, `1213` cho deadlock, `2006` và `2013` cho mất kết nối. Thời gian chờ được tính như sau:

```text
cap   = min(max_delay, base_delay * 2^(n-1))
delay = ngẫu nhiên trong khoảng [cap/2, cap]
```

Nhiễu ngẫu nhiên làm giảm khả năng nhiều tiến trình thử lại cùng lúc và tái diễn deadlock. Mặc định có ba lần thử; hết lượt sẽ ném `RetryExhaustedError`. Giới hạn này cũng phân biệt lỗi tạm thời với lỗi dữ liệu: thử lại một batch có dữ liệu sai chỉ có thể kéo dài thời gian trước khi thất bại.

## 4.8. Kiểm chứng sau nạp

Năm kiểm tra của lệnh `verify` đã được mô tả tại Chương 3. Trong đó, checksum bổ sung khả năng phát hiện sai lệch mà phép đếm dòng có thể bỏ sót. Khi nạp, SHA-256 được tính trên chuỗi `ma_giao_dich`, `ma_sv`, `so_tien` của toàn bộ sự kiện thuộc batch và lưu trong `verify_baseline.json`. Kiểm chứng tính lại giá trị này để so sánh, nhờ đó có thể phát hiện thay đổi nhỏ ở số tiền hoặc mã giao dịch.

Baseline chỉ còn phù hợp nếu dữ liệu không được sửa có chủ ý sau nạp. Một thao tác sửa trực tiếp bảng sự kiện sẽ làm checksum lệch; với thiết kế đang xét, cảnh báo ấy là kết quả mong đợi vì thay đổi đã xảy ra ngoài quy trình.

## 4.9. Tổ chức kiểm thử

Nhóm dùng cơ chế marker của pytest [5] để chia bộ kiểm thử thành hai phạm vi. **Kiểm thử thuần** xét quy tắc chuẩn hóa, phân loại lỗi, điểm chất lượng, cấu hình, xử lý CSV và các hàm thuần mà không kết nối cơ sở dữ liệu. **Kiểm thử tích hợp** cần MySQL để kiểm tra nạp, SCD2, khóa, thử lại, watermark, kiểm chứng và các tình huống lỗi. Thời gian trên máy tham chiếu lần lượt khoảng 34 giây cho nhóm thuần và 58 giây cho nhóm tích hợp.

Kiểm thử tích hợp có ba lớp bảo vệ trước rủi ro chạy nhầm lược đồ. **Lớp biến môi trường** yêu cầu `ETL_TEST_ISOLATED=1` cho mọi kiểm thử truy cập cơ sở dữ liệu. **Lớp khóa cách ly** lấy khóa tư vấn `thhtck.pytest.isolation` để ngăn hai phiên chạy đồng thời. **Lớp giám sát kết nối** dùng fixture thay hàm kết nối `pymysql`, ghi lại mọi kết nối và báo lỗi ngay khi kiểm thử chưa được đánh dấu vẫn kết nối. Cơ chế phát hiện vi phạm này được gọi là "tripwire".

Trước mỗi lần chạy, bộ kiểm thử còn chụp ảnh dữ liệu của bảng nguồn và đích rồi khôi phục sau đó. Cùng với ba lớp bảo vệ, việc khôi phục giúp mỗi kiểm thử bắt đầu từ trạng thái xác định.

Lớp nghiệm thu cuối là kịch bản T01-T16: chạy toàn bộ bộ kiểm thử, thực hiện hai lần nạp sạch, ba tình huống lỗi và các lệnh truy vết, kiểm tra chất lượng. Kịch bản yêu cầu `ETL_TEST_ISOLATED=1`; lược đồ chưa được đánh dấu cách ly sẽ bị từ chối.



# Chương 5. KIỂM THỬ VÀ KẾT QUẢ

## 5.1. Môi trường đo

Các phép đo được thực hiện trên Windows 11, Python 3.12.7 và MySQL 8.0 trong Docker, với phiên bản mã nguồn tại thời điểm đo. Nhóm dựng `payment_rpt` và `edu_dw_rpt` từ các tệp trong `sql/` để làm hai lược đồ đo riêng. Quá trình này tách khỏi các lược đồ dùng chung `payment_db`, `edu_dw`.

**Bảng 5.1: Thông tin môi trường đo**

| Thành phần | Giá trị |
|---|---|
| Hệ điều hành | Windows 11 Home, phiên bản 10.0.26300 |
| Python | 3.12.7 |
| MySQL | 8.0 trong Docker, cổng 127.0.0.1:3306 |
| Lược đồ nguồn / đích | `payment_rpt` / `edu_dw_rpt` |
| Số dòng nguồn | 60 sinh viên, 60 giao dịch |
| Công cụ dựng lược đồ | `sql/source/01_schema.sql`, `02_seed.sql`; `sql/warehouse/01_schema.sql`, `02_incremental.sql`, `02_scd2.sql` |

Điều kiện cách ly được kiểm tra trước khi nghiệm thu: thiếu `ETL_TEST_ISOLATED` thì kịch bản từ chối chạy. Cơ chế giám sát kết nối trong kiểm thử tích hợp bổ sung một lớp phát hiện vi phạm. Các số liệu vì vậy được đặt trong môi trường có thể tái lập mà không tác động đến dữ liệu dùng chung.

## 5.2. Kết quả bộ kiểm thử tự động

**Bảng 5.2: Kết quả chạy bộ kiểm thử**

| Phạm vi | Kết quả | Thời gian pytest | Thời gian thực tế |
|---|---|---|---|
| Toàn bộ | 457 passed, 16 skipped | 93,51 giây | khoảng 95 giây |
| Kiểm thử thuần | 317 passed, 1 skipped, 155 deselected | 34,17 giây | khoảng 36 giây |
| Kiểm thử tích hợp | 140 passed, 15 skipped, 318 deselected | 57,77 giây | khoảng 60 giây |

Trong 473 kiểm thử thu thập, không có trường hợp thất bại. Mười sáu trường hợp bị bỏ qua do phụ thuộc môi trường hoặc tính năng chưa bật ở cấu hình đo; nhóm không xem chúng là đạt khi nghiệm thu. Khoảng 67% thuộc nhóm thuần và chạy trong 34 giây, thuận tiện cho việc lặp lại khi sửa logic. Nhóm tích hợp dành cho hành vi cần cơ sở dữ liệu thật mới có thể kiểm chứng.

## 5.3. Kết quả nghiệm thu T01-T16

Với cấu hình sinh tự động trên lược đồ tách biệt, kịch bản nghiệm thu ghi nhận 16 đạt, 0 thất bại và 0 bỏ qua. Lệnh kết thúc bằng mã thoát 0 sau khoảng 100 giây.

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

Ba kịch bản lỗi đều giữ nguyên dữ liệu phân tích. T05 ghi `FAILED`, không nạp dòng nào, cho thấy lỗi kết nối được phát hiện trước khi mở giao dịch dữ liệu. T06 dừng bằng `INVALID_HEADER`, nêu tiêu đề mong đợi và nhận được; staging không đổi. Với T07, lỗi sau khi đã ghi một phần dữ liệu vẫn không làm đổi số dòng chiều, sự kiện, phù hợp yêu cầu cuộn lại. Đây là bằng chứng cho các tình huống đã thử, chưa đủ suy rộng sang mọi sự cố.

## 5.4. Một batch thật và các số đếm

Batch `09f1e0f0-6566-49c1-9659-ce660432c9b6` được tạo ở lần nạp sạch đầu tiên. Nhóm dùng lần chạy này làm ví dụ đối chiếu xuyên suốt báo cáo.

**Bảng 5.4: Số đếm của batch `09f1e0f0-6566-49c1-9659-ce660432c9b6`**

| Chỉ số | Sinh viên | Thanh toán | Tổng |
|---|---|---|---|
| Số dòng đọc từ nguồn | 60 | 60 | 120 |
| Số dòng hợp lệ | 51 | 47 | 98 |
| Số dòng bị loại | 9 | 13 | 22 |
| Số dòng chèn vào kho | 51 | 47 | 98 |
| Số dòng cập nhật | 0 | 0 | 0 |
| Số dòng bỏ qua | 0 | 0 | 0 |

Trạng thái kết thúc là `SUCCESS`. Tổng số dòng đưa vào staging từ hai nguồn trong batch là 120, tương ứng số dòng đã đọc; số dòng chiều là 51, số dòng sự kiện là 47, phù hợp số bản ghi hợp lệ. Bộ đếm "inserted=98" trong `etl_batch` cộng 51 dòng chiều với 47 dòng sự kiện. Không nên diễn giải bộ đếm đó thành số dòng của một bảng vật lý.

### 5.4.1. Lần chạy thứ hai và tính lặp lại

Ở lần chạy thứ hai, batch `c37b216a-742d-45d6-a5e5-0e607f9d9037` có inserted=0, updated=0, skipped=98 và không thay đổi số dòng chiều, sự kiện. Dù vậy, `etl_batch` ghi `rejected=120`, khác 22 reject của biến đổi. Chênh lệch này bắt nguồn từ phạm vi đếm, cần được phân biệt trước khi kết luận có lỗi đối soát.

Cả 98 bản ghi đến ở lần chạy thứ hai đều đã tồn tại với cùng `source_updated_at`. Thay vì ghi đè, mỗi bản ghi được ghi nhận bằng một dòng `STALE_RECORD` trong `etl_reject`. Tổng reject do đó gồm 22 reject biến đổi và 98 stale, bằng 120. Đối chiếu `etl_batch.rejected`, số dòng `etl_reject` và số dòng `rejects.csv` đều cho 120. Riêng `counts.json` vẫn là 22, vì hợp đồng artifact quy định tệp này chỉ đếm reject ở bước biến đổi.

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

Ba nguồn đếm khớp nhau cho thấy reject đã được chuyển đủ giữa các tầng trong lần chạy này. Nhóm coi đây là điểm cần kiểm chứng riêng: reject có thể phát sinh khi biến đổi lẫn khi nạp, nên đối soát chỉ một giai đoạn có thể bỏ sót phần còn lại.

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

Độ hợp lệ có giá trị thấp nhất, phù hợp với việc dữ liệu mẫu chủ động chứa nhiều lỗi. Nếu áp dụng theo dõi trên hệ thống thật, cần đọc chỉ báo này theo thời gian. Một mức giảm đột ngột có thể gợi ý thay đổi định dạng nguồn hoặc vấn đề ở khâu nhập liệu, thay vì tự nó xác định nguyên nhân.

Lần chạy dùng chính sách `warn`: `validity` vi phạm ngưỡng được ghi vào báo cáo nhưng batch vẫn tiếp tục. Với chính sách `fail`, quy trình sẽ dừng trước khi nạp chiều và sự kiện. Nhóm tách kết quả phát hiện khỏi quyết định chặn nạp, để mức nghiêm ngặt có thể được lựa chọn theo giai đoạn vận hành.

**Bảng 5.7: Số dòng bị loại theo mã trong batch đầu tiên**

| Mã lỗi | Số dòng | Mã lỗi | Số dòng |
|---|---|---|---|
| `DUPLICATE` | 4 | `INVALID_PAYMENT_ID` | 1 |
| `FUTURE_DATE` | 2 | `INVALID_SEMESTER` | 1 |
| `INVALID_AMOUNT` | 2 | `INVALID_STATUS` | 1 |
| `INVALID_DATE` | 4 | `INVALID_STUDENT_ID` | 1 |
| `MISSING_REQUIRED_FIELD` | 4 | `ORPHAN_STUDENT` | 2 |
| **Tổng** | **22** | | |

Một trường hợp `INVALID_EMAIL` được ghi như cảnh báo, không cộng vào tổng reject: dòng vẫn giữ, email chuyển thành NULL. Phân bố lỗi trong bảng phản ánh dữ liệu mẫu, gồm bốn dòng trùng, bốn dòng thiếu trường, bốn dòng sai ngày, hai dòng sai số tiền, hai dòng mồ côi và các lỗi đơn lẻ. Trường `row_no` cho phép truy từng dòng bị loại về vị trí nguồn.

## 5.6. Ảnh hưởng của SCD Type 2

Nhóm khảo sát SCD2 trên hai lược đồ `payment_scd2rpt` và `edu_dw_scd2rpt`. Sau bước nạp dữ liệu gốc, batch `c36c35b9-7192-4e11-9d80-ae990a76379d` kết thúc `SUCCESS`, tạo 51 sinh viên và 47 giao dịch.

**Bảng 5.8: Trạng thái `SV001` trước khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | NULL | 1 | 1 |

Tiếp theo, họ tên được sửa thành `Trần Văn Ngân (cập nhật)`, `updated_at` đặt tại `2025-07-01 09:00:00` rồi chạy lại quy trình. Batch `f3c131e9-1ad5-420b-b275-2fba501a9cf2` ghi nhận `SUCCESS` với inserted=0, updated=1, skipped=50.

**Bảng 5.9: Trạng thái `SV001` sau khi cập nhật**

| `student_sk` | `ma_sv` | `ho_ten` | `valid_from` | `valid_to` | `is_current` | `version` |
|---|---|---|---|---|---|---|
| 1 | SV001 | Trần Văn Ngân | 2025-01-11 08:00:00 | 2025-07-01 09:00:00 | 0 | 1 |
| 52 | SV001 | Trần Văn Ngân (cập nhật) | 2025-07-01 09:00:00 | NULL | 1 | 2 |

Phiên bản cũ được đóng và giữ lại, trong khi bản mới có `version = 2` cùng khóa thay thế mới. Tổng số dòng chiều tăng từ 51 lên 52; số sinh viên vẫn là 51 và số phiên bản mở cũng là 51. Phân biệt "số dòng chiều" với "số sinh viên" vì vậy là cần thiết: tăng số dòng có thể biểu thị thay đổi lịch sử, không đồng nghĩa xuất hiện thêm sinh viên.

Trong thí nghiệm này, 50 sinh viên cùng 47 giao dịch bị bỏ qua, tạo 97 stale. Cộng 22 reject biến đổi cho tổng 119 reject. Giá trị thấp hơn 120 của nghiệm thu vì một sinh viên đã thực sự thay đổi, nên bản ghi ấy không thuộc nhóm stale.

## 5.7. Các tình huống lỗi

**Bảng 5.10: Kết quả các tình huống lỗi**

| Tình huống | Cờ | Batch | Trạng thái | Mã lỗi | Ảnh hưởng dữ liệu |
|---|---|---|---|---|---|
| Đích không khả dụng | `target_down` | `dd942074-3341-4f5e-92e4-507a0b64cf31` | `FAILED` | `DB_UNAVAILABLE` | dim và fact không đổi |
| Tiêu đề CSV sai | `bad_header` | `ad3d3134-ca39-433e-9a27-4c4287957842` | `FAILED` | `INVALID_HEADER` | stg_sv 180→180 |
| Lỗi giữa quá trình nạp | `mid_load` | `0a6e8a7c-3fa9-4a8d-a6f6-d176abf3d090` | `FAILED` | `UNKNOWN_ERROR` | dim và fact không đổi |

Các tình huống đã thử cùng dẫn đến batch thất bại và dữ liệu phân tích không đổi. Kết quả phù hợp yêu cầu giữ trạng thái nhất quán gần nhất khi xảy ra lỗi. Riêng T06 còn cung cấp tiêu đề mong đợi và nhận được trong thông điệp lỗi, để người vận hành có căn cứ sửa tệp nguồn mà chưa cần đọc mã.

## 5.8. Hiệu năng

Phép benchmark sử dụng 10.000 giao dịch và khoảng 1.000 sinh viên trên các lược đồ hậu tố `_bench`. Kết quả được ghi tại `artifacts/bench/benchmark_report.md`.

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

Thời gian theo giai đoạn được ghi như sau: thiết lập 0,050 giây; trích xuất sinh viên 0,099 giây; trích xuất thanh toán 0,547 giây; biến đổi sinh viên 0,065 giây; thu thập mã sinh viên 0,021 giây; biến đổi thanh toán 0,364 giây. Các bước tiếp theo gồm nạp reject 0,034 giây, nạp chiều và sự kiện 1,224 giây, chất lượng và artifact 0,004 giây, cập nhật bộ đếm 0,008 giây, hoàn tất 0,226 giây.

Nạp chiếm khoảng 39% tổng thời gian, cao nhất trong các giai đoạn đã đo vì phải đọc lịch sử chiều, đóng bản cũ và chèn dữ liệu. Trích xuất thanh toán chiếm khoảng 18%, gần sáu lần trích xuất sinh viên, phản ánh chi phí đọc MySQL cao hơn CSV trong phép đo. Đây là quan sát từ một lần chạy trên máy cá nhân, chưa phải benchmark chuẩn. Tỷ lệ tương đối giúp nhận diện nơi tốn thời gian, nhưng chưa tách được ảnh hưởng của từng yếu tố.

## 5.9. Độ phủ kiểm thử và giới hạn

Về phạm vi chức năng, 473 trường hợp trải trên cấu hình và nền tảng, quy tắc chuẩn hóa, biến đổi sinh viên và thanh toán, CSV và bảng mã, chất lượng dữ liệu, nạp và SCD2, tính lặp lại, khóa và thử lại, watermark, kiểm chứng, doctor và retention, trace, kịch bản lỗi, cách ly và nghiệm thu. Nhóm tập trung vào biến đổi, nạp SCD2, tính lặp lại và xử lý lỗi vì đây là những phần dễ phát sinh sai lệch.

Do môi trường đo chưa cài công cụ đo độ phủ dòng, báo cáo chỉ có căn cứ về phạm vi chức năng được kiểm thử. Hai cách mô tả độ phủ không thể thay thế cho nhau. Bộ kiểm thử cũng kiểm tra chính cơ chế cách ly: vô hiệu hóa tripwire hoặc bỏ qua biến môi trường sẽ khiến kiểm thử cách ly thất bại.

Phạm vi bằng chứng còn giới hạn ở các tình huống đã đo. Nhóm chưa có độ phủ dòng, chưa thử dữ liệu hàng triệu dòng hoặc môi trường phân tán nhiều máy. Mọi dạng thay đổi lược đồ nguồn và khả năng phục hồi sau sự cố phần cứng cũng chưa được bao phủ. Các kết luận về tính đúng đắn và hiệu năng cần được đọc trong những giới hạn đó.



# Chương 6. SO SÁNH VỚI CÁC CÔNG CỤ ETL HIỆN CÓ

## 6.1. Mục đích và phạm vi

Tự viết một quy trình ETL đem lại quyền kiểm soát, nhưng đồng thời chuyển trách nhiệm bảo trì về nhóm phát triển. Chương này dùng sự đánh đổi đó để xem xét ba câu hỏi: dạng bài toán nào phù hợp với tự viết, công cụ có sẵn đáp ứng những nhu cầu nào mà giải pháp hiện tại còn thiếu, và điều kiện nào có thể dẫn đến quyết định mua thay vì tiếp tục tự xây.

Phạm vi so sánh gồm **script tự viết** bằng Python, `pymysql`, không có nền tảng điều phối; **công cụ on-premise** gồm Informatica PowerCenter, SSIS, Talend, Pentaho, Apache NiFi; và **dịch vụ cloud** gồm AWS Glue, Azure Data Factory, Google Cloud Dataflow, Fivetran, Matillion, dbt Cloud, Airflow được quản lý. Nhóm phân biệt chức năng di chuyển dữ liệu của Fivetran, Glue, ADF, Dataflow với biến đổi ở dbt và điều phối ở Airflow. Các lớp này thường được kết hợp trong cùng kiến trúc. Bởi vậy, đặt từng công cụ cạnh quy trình đầu-cuối chỉ cho phép so sánh năng lực thành phần, chưa phải đối chiếu các giải pháp có phạm vi tương đương.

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

Các tiêu chí có quan hệ với nhau. Mô hình chi phí ảnh hưởng quy mô đội ngũ, mức phụ thuộc nhà cung cấp tác động chi phí dài hạn, còn khả năng quan sát liên quan đến thời gian xử lý sự cố. Nhóm không quy đổi chúng thành một điểm tổng hợp. Thay vào đó, từng tiêu chí được xem xét theo nhu cầu sử dụng, để tránh che khuất một hạn chế có ý nghĩa quyết định bằng ưu điểm ở khía cạnh khác.

## 6.3. Giải pháp tự viết

Quy trình Python vài nghìn dòng trong đồ án độc lập với nền tảng điều phối. Nhóm kiểm soát quy tắc nghiệp vụ, mã lỗi, cách xử lý; không mất phí giấy phép và dễ kiểm thử nhờ logic trong hàm thuần. Luồng đọc được trong vài tệp, phù hợp bài toán nhỏ và trung bình. Đổi lại, mỗi nguồn mới cần viết bộ trích xuất vì không có connector sẵn. Giải pháp chưa có giao diện quản trị, điều phối, cảnh báo tích hợp; chạy một tiến trình trên một máy nên khó mở rộng ngang. Lineage, catalog, phân quyền, kiểm toán truy cập còn thiếu và đội phải tự bảo trì. Quyền kiểm soát vì thế cần được cân nhắc cùng chi phí duy trì mã trong phạm vi bài toán.

## 6.4. Công cụ on-premise

### 6.4.1. Informatica PowerCenter

PowerCenter có môi trường phát triển trực quan, kho connector rộng, biến đổi phức tạp, quản lý siêu dữ liệu và quản trị doanh nghiệp theo tài liệu Informatica [12]. Connector bao phủ cơ sở dữ liệu, tệp, ứng dụng, mainframe; xử lý khối lượng lớn, lineage và đội tư vấn là ưu thế. Đổi lại, giấy phép thường đắt, thương lượng theo dự án và cấp phép phức tạp. Đào tạo chuyên sâu, tùy biến phụ thuộc nhà cung cấp và logic trong metadata độc quyền có thể làm chuyển đổi tốn kém. Nhóm đặt công cụ này ở phạm vi tổ chức lớn, nhiều nguồn, yêu cầu quản trị, kiểm toán cao, có đội ETL chuyên trách và ngân sách ổn định.

### 6.4.2. SQL Server Integration Services

SSIS đi kèm SQL Server, gắn với hệ sinh thái Microsoft [13], tích hợp SQL Server, Azure SQL, Excel, tệp phẳng và điều phối qua SQL Server Agent. Chi phí có thể hợp lý nếu đã có giấy phép SQL Server; hiệu năng nội bộ Microsoft và cộng đồng lớn cũng thuận lợi. Khó khăn nằm ở connector ngoài hệ sinh thái, triển khai và quản lý gói phức tạp, kiểm thử đơn vị tự động hạn chế và phụ thuộc phiên bản SQL Server. Với tổ chức chuẩn hóa trên Microsoft, đội quen Windows, .NET và nguồn chủ yếu SQL Server, tệp, các ưu thế này có thể đáp ứng tốt nhu cầu.

### 6.4.3. Talend Data Integration

Talend được xem xét qua hai dòng mã nguồn mở và thương mại. Môi trường thiết kế trực quan, sinh mã Java và kho connector lớn là những đặc trưng được đối chiếu với tài liệu Talend [14]. Bản mở tạo khả năng bắt đầu với chi phí thấp, còn mã sinh ra cho phép tùy biến và có lộ trình lên bản doanh nghiệp. Sự khác biệt giữa các bản cần được cân nhắc: hiệu năng phụ thuộc mã sinh và cấu hình, quản lý nhiều job lớn có thể phức tạp, chi phí doanh nghiệp tăng theo quy mô. Nhóm xem hướng tiếp cận này phù hợp với tổ chức có nhiều nguồn, muốn xuất phát từ mã nguồn mở nhưng vẫn cần lộ trình nâng cấp doanh nghiệp.

### 6.4.4. Pentaho Data Integration

Pentaho Data Integration, còn gọi Kettle, cung cấp cách thiết kế ETL mã nguồn mở qua giao diện kéo-thả; tài liệu Pentaho [15] là căn cứ đối chiếu cách tổ chức công việc trực quan. Công cụ phổ biến trong trường học và doanh nghiệp vừa, hỗ trợ nhiều định dạng tệp, cơ sở dữ liệu và có cộng đồng lớn. Chi phí cho nhu cầu cơ bản có thể thấp, nhưng một số connector và chức năng quản trị thuộc bản thương mại. Khi dữ liệu lớn, hiệu năng có thể giảm; kiểm thử tự động, CI/CD còn hạn chế và tài liệu phân mảnh giữa các phiên bản. Đối với tổ chức vừa và nhỏ, trường học hoặc dự án thử nghiệm, giao diện trực quan với chi phí thấp có thể là tiêu chí lựa chọn thiết thực.

### 6.4.5. Apache NiFi

Trọng tâm của NiFi là di chuyển, định tuyến và giám sát luồng dữ liệu theo thời gian thực. Tài liệu Apache [16] mô tả cách tiếp cận theo luồng và khả năng truy vết qua các bước xử lý. Mã nguồn mở, giao diện trực quan, hỗ trợ nhiều giao thức, streaming và dữ liệu bán cấu trúc tạo thuận lợi cho thu thập log, sự kiện hoặc dữ liệu cảm biến. Nhưng biến đổi hàng loạt phức tạp và quản lý luồng lớn có thể khó theo dõi; người vận hành cần hiểu back-pressure. NiFi cũng không cung cấp mô hình kho dữ liệu. Do đó, nhóm đặt nó gần bài toán thu thập, định tuyến hơn là coi đây là giải pháp thay thế trực tiếp cho mô hình phân tích.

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

Các mức trong bảng là nhận định định hướng của nhóm, phụ thuộc phiên bản, cấu hình và kỹ năng vận hành. Năng lực được đánh giá "mạnh" không tự bảo đảm công cụ phù hợp nếu đội ngũ chưa có kinh nghiệm sử dụng.

## 6.5. Dịch vụ cloud

### 6.5.1. AWS Glue

Tài liệu AWS [6] mô tả Glue như dịch vụ ETL được quản lý, chạy trên Apache Spark, có catalog, sinh mã, job theo lịch và tích hợp S3, Redshift, Athena, Lake Formation. Phí tính theo thời gian job bằng DPU-giờ và thành phần liên quan, không mua giấy phép. Người dùng giảm việc quản lý hạ tầng, có mở rộng theo job, tích hợp AWS và hỗ trợ Spark, Python, SQL. Tuy vậy, job kéo dài hoặc cấu hình sai khiến chi phí khó dự đoán; cold start bất lợi với job nhỏ, gỡ lỗi Spark phức tạp hơn script tuần tự. Glue có thể phù hợp với tổ chức đã dùng AWS, có dữ liệu lớn hoặc bán cấu trúc, cần mở rộng linh hoạt và chấp nhận trả theo mức dùng cùng sự phụ thuộc AWS.

### 6.5.2. Azure Data Factory

Azure Data Factory cung cấp pipeline trực quan, sao chép và luồng dữ liệu dựa trên Spark trong Azure [7]. Phí tính theo số lần chạy hoạt động, thời gian luồng dữ liệu, integration runtime tự lưu trữ và thành phần liên quan. Connector cho on-premise, cloud, tích hợp Synapse, Databricks, SQL Database, tham số hóa và CI/CD là ưu thế. Đổi lại, chi phí tích lũy theo hoạt động và thời gian; pipeline lớn phức tạp, hiệu năng phụ thuộc cấu hình, mức phụ thuộc nhà cung cấp từ trung bình đến cao. Tổ chức dùng Azure hoặc Microsoft Fabric, cần nối on-premise với cloud có thể cân nhắc dịch vụ này.

### 6.5.3. Google Cloud Dataflow

Mô hình thống nhất batch và streaming của Google Cloud Dataflow dựa trên Apache Beam [8]. Dịch vụ hỗ trợ tự động mở rộng, xử lý sự kiện đến muộn và cửa sổ thời gian, tích hợp với BigQuery, Pub/Sub, Cloud Storage. Chi phí được tính theo tài nguyên như vCPU-giờ, GB-giờ và thành phần liên quan. Để sử dụng, đội phát triển cần viết mã theo Beam thay cho kéo-thả; đường cong học tập và gỡ lỗi pipeline phân tán có thể tạo chi phí đáng kể, bên cạnh sự phụ thuộc Google Cloud. Nhóm xem Dataflow phù hợp với nhu cầu streaming quy mô lớn trên Google Cloud khi đội có năng lực Beam hoặc Spark.

### 6.5.4. Fivetran

Fivetran tập trung vào đồng bộ dữ liệu từ hàng trăm nguồn SaaS, cơ sở dữ liệu và tệp đến kho đích; tài liệu [9] được dùng để đối chiếu cơ chế connector và đồng bộ. Mô hình phí dựa trên khối lượng dữ liệu đồng bộ hàng tháng, tức monthly active rows, cùng số connector. Connector được bảo trì, thiết lập nhanh, tự xử lý thay đổi lược đồ và hỗ trợ CDC cho nhiều cơ sở dữ liệu có thể giảm việc vận hành. Bù lại, chi phí tăng theo khối lượng, khả năng tùy biến sâu biến đổi còn hạn chế, dữ liệu đi qua hạ tầng Fivetran và tổ chức phụ thuộc nhà cung cấp. Những đánh đổi này phù hợp hơn với tổ chức có nhiều nguồn SaaS, ưu tiên giảm vận hành và ít cần biến đổi đặc thù.

### 6.5.5. Matillion

Matillion hướng đến ETL/ELT trên kho dữ liệu đám mây, với giao diện trực quan và phép biến đổi được đẩy xuống kho. Tài liệu Matillion [17] là căn cứ cho sự phân biệt giữa điều phối và biến đổi trong công cụ. Phí gồm đăng ký theo gói và tài nguyên tính toán bằng credit, tùy phiên bản, nhà cung cấp cloud. Việc xử lý tại kho giúp giảm di chuyển dữ liệu; hỗ trợ nhiều kho đích, quản trị và điều phối cũng là ưu thế. Tuy nhiên, phí đăng ký, nhu cầu đào tạo, mức phụ thuộc kho đích và khả năng đáp ứng on-premise hạn chế vẫn cần cân nhắc. Các tổ chức dùng Snowflake, BigQuery, Redshift hoặc Databricks và cần công cụ ELT trực quan là nhóm sử dụng phù hợp trong so sánh này.

### 6.5.6. dbt Cloud

Tài liệu dbt [10] xác định trọng tâm ở biến đổi dữ liệu: tổ chức SQL thành các mô hình có kiểm thử, tài liệu và quản lý phiên bản. dbt Cloud là bản được quản lý, còn dbt Core mã nguồn mở miễn phí; chi phí cloud tính theo ghế và mức sử dụng tùy gói. SQL có cấu trúc, lineage, tài liệu và tích hợp Git tạo thuận lợi cho lớp biến đổi trong ELT. Giới hạn cần giữ rõ là dbt không đảm nhiệm trích xuất. Nó cần kho đích có khả năng tính toán và có thể không phù hợp với logic phải xử lý ngoài SQL. Vì vậy, nhóm xem dbt phù hợp khi tổ chức đã có công cụ đưa dữ liệu vào kho và cần kiểm thử, quản trị phần biến đổi.

### 6.5.7. Airflow được quản lý

Airflow thuộc lớp điều phối: luồng công việc được định nghĩa bằng Python để lập lịch, theo dõi và thử lại, như tài liệu Apache [11] trình bày. Amazon MWAA, Google Cloud Composer và Astronomer cung cấp các dịch vụ quản lý; Airflow mã nguồn mở miễn phí, trong khi dịch vụ quản lý thu phí theo môi trường và tài nguyên. Hệ sinh thái operator, giao diện theo dõi, xử lý phụ thuộc, thử lại và cảnh báo cho phép điều phối linh hoạt. Phần logic trích xuất, biến đổi vẫn phải được cung cấp riêng. Tự vận hành Airflow có thể phức tạp, còn dùng bản quản lý phát sinh chi phí; lựa chọn này hợp lý hơn khi tổ chức có nhiều quy trình và muốn tách điều phối khỏi xử lý dữ liệu.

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

Mỗi cột cần được đọc theo chức năng của công cụ. Connector rộng ở Fivetran đi cùng giới hạn về biến đổi, còn khả năng kiểm thử của dbt Cloud áp dụng cho lớp biến đổi chứ không cung cấp trích xuất. Từ sự phân biệt đó, có thể cân nhắc kiến trúc kết hợp như Fivetran + dbt + Airflow thay cho kỳ vọng một công cụ đáp ứng toàn bộ yêu cầu.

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

So sánh cho thấy giải pháp tự viết còn hạn chế ở connector, mở rộng và quản trị, nhưng có lợi thế về chi phí ban đầu, kiểm thử, quyền kiểm soát và khả năng đọc hiểu mã. Với 120 dòng và hai nguồn, nhóm cho rằng các phần còn thiếu chưa tạo sức ép lớn. Khi chuyển sang hàng triệu dòng và hàng chục nguồn, chính chúng có thể trở thành yếu tố quyết định. Lựa chọn vì vậy phải gắn với quy mô và yêu cầu thực tế.

## 6.7. Khi nào tự xây, khi nào mua

### 6.7.1. Nên tự xây khi

- Quy mô nhỏ và tương đối ổn định, ít nguồn, khối lượng vừa phải, yêu cầu ít thay đổi.
- Quy tắc nghiệp vụ có tính đặc thù, khó biểu diễn bằng cấu hình của công cụ sẵn có.
- Kiểm thử tự động là yêu cầu cao, trong khi nhiều công cụ trực quan chưa hỗ trợ tốt nhu cầu này.
- Dữ liệu phải được giữ trong hạ tầng của tổ chức.
- Đội ngũ có kỹ năng lập trình và có khả năng duy trì mã sau triển khai.
- Mục đích học tập đòi hỏi hiểu cơ chế xử lý bên dưới thao tác vận hành công cụ.

### 6.7.2. Nên mua hoặc dùng dịch vụ khi

- Nguồn dữ liệu nhiều, connector phức tạp; từng nguồn SaaS có cơ chế xác thực, phân trang, giới hạn tần suất và thay đổi lược đồ riêng.
- Khối lượng lớn, tăng nhanh và cần mở rộng ngang hoặc xử lý song song.
- Tổ chức đặt yêu cầu cao về lineage, catalog, phân quyền và nhật ký truy cập để quản trị, kiểm toán.
- Nhân lực hạn chế, thiếu người chuyên trách bảo trì quy trình tự viết.
- Thời hạn ra mắt ngắn, không đủ thời gian xây nền tảng riêng.
- Cam kết SLA và kênh hỗ trợ chính thức là điều kiện vận hành.

### 6.7.3. Mô hình kết hợp

Giữa tự xây và mua còn có phương án kết hợp. Chẳng hạn, Fivetran đưa dữ liệu SaaS vào kho, dbt biến đổi, Airflow điều phối, còn mã tự viết xử lý các quy trình đặc thù; một cấu hình khác dùng SSIS cho nguồn Microsoft và Python cho phần còn lại. Cách tổ chức này tận dụng thế mạnh từng công cụ, song làm tăng việc tích hợp và khó khăn khi quan sát, quản trị luồng qua nhiều thành phần.

## 6.8. Chi phí và đội ngũ

Giá phụ thuộc hợp đồng, quy mô, khu vực và thời điểm, nên nhóm chỉ phân tích cơ cấu. **Chi phí giấy phép** theo năm hoặc dự án thường cố định, dễ dự đoán nhưng tăng khi gia hạn hoặc mở rộng. **Chi phí sử dụng** theo khối lượng, tài nguyên linh hoạt hơn song khó dự đoán khi dữ liệu tăng hay job kéo dài do cấu hình sai. **Chi phí lao động** gồm phát triển, vận hành, bảo trì, xử lý sự cố; thường lớn nhất nhưng dễ bị đánh giá thấp vì không hiện trên hóa đơn. **Chi phí chuyển đổi** gồm viết lại logic, đào tạo lại và gián đoạn, có thể cao khi logic nằm trong metadata độc quyền.

Yêu cầu nhân lực cũng thay đổi theo lựa chọn công cụ. Tự viết cần kỹ năng lập trình, hiểu cơ sở dữ liệu và đọc log; công cụ trực quan thiên về hiểu nghiệp vụ mà không nhất thiết đòi hỏi lập trình sâu. Dịch vụ cloud cần kiến thức kiến trúc cloud, bảo mật và quản lý chi phí. Như vậy, giảm công viết mã không đồng nghĩa loại bỏ nhu cầu nhân lực, mà có thể chuyển sang một nhóm kỹ năng khác.

## 6.9. Nhận định cho bối cảnh đồ án

Đối với đồ án, nhóm bảo vệ lựa chọn tự viết trên ba căn cứ. Việc tự cài SCD2, watermark, khóa và kiểm chứng buộc người thực hiện hiểu các cơ chế thường được công cụ che đi, phù hợp mục tiêu học tập. Quy mô nhỏ cũng chưa đòi hỏi sức mở rộng của nền tảng thương mại; dùng Informatica hay Glue cho 120 dòng có thể không tương xứng. Hơn nữa, logic tự viết có thể được kiểm thử bằng công cụ quen thuộc, đáp ứng yêu cầu môn học.

Lập luận trên có giới hạn ở điều kiện đồ án. Trong thực tế, phần lớn tổ chức sử dụng công cụ sẵn có hoặc dịch vụ cloud khi chi phí lao động và yêu cầu quản trị vượt xa phạm vi một bài tập. Nhóm không xem thành công của giải pháp hiện tại là căn cứ đủ để khuyến nghị tự viết cho mọi tổ chức.


# Chương 7. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 7.1. Kết quả đạt được

Quy trình đã được triển khai cho hai nguồn sinh viên và thanh toán. Đối chiếu với mục tiêu tại Chương 1, nhóm đánh giá kết quả trong phạm vi chức năng và các tình huống đã kiểm chứng dưới đây.

**Luồng chức năng** bao gồm trích xuất, chuẩn hóa, khử trùng lặp, nạp chiều SCD2 và bảng sự kiện. Reject, điểm chất lượng, kiểm chứng sau nạp và dọn dẹp được tích hợp trong quy trình. Giao diện dòng lệnh thống nhất hỗ trợ ba chế độ chạy và ba tình huống lỗi mô phỏng.

**Bằng chứng về tính đúng đắn** thể hiện ở lần chạy thứ hai: số dòng chiều và sự kiện không đổi, phù hợp yêu cầu lặp lại. Cả ba tình huống lỗi đều giữ nguyên dữ liệu phân tích, cho thấy giao dịch và cuộn lại hoạt động theo thiết kế trong các tình huống đó. Thí nghiệm SCD2 còn ghi nhận bản cũ được đóng, giữ lại và bản mới được mở với số phiên bản tăng.

**Kết quả kiểm chứng** gồm 473 trường hợp, với 457 đạt và 16 bỏ qua. Kịch bản nghiệm thu T01-T16 đạt 16/16 trên lược đồ tách biệt. Các số liệu được lưu trong artifact từng lần chạy để đối chiếu, không được suy ra từ ước lượng.

**Phép đo hiệu năng** với 10.000 giao dịch đạt thông lượng nạp gần 9.000 dòng/giây, dùng bộ nhớ đỉnh 67,2 MiB trên máy cá nhân. Kết quả đáp ứng quy mô bài toán hiện tại và gợi ý khả năng tăng quy mô, dù chưa chứng minh hiệu năng ở tập dữ liệu lớn hơn.

**Kết quả học tập** nằm ở việc gắn ETL, ELT, SCD, watermark, idempotency, kiểm toán batch và khóa tương tranh với quyết định trong mã nguồn. Nhóm xem khả năng giải thích các quyết định ấy là căn cứ để vận dụng sang bài toán khác, thay vì dừng ở ghi nhớ định nghĩa.

## 7.2. Hạn chế

**Giới hạn về quy mô dữ liệu.** Phép đo chính dùng 120 dòng; benchmark mới đến 10.000 giao dịch. Chưa có bằng chứng về thời gian giữ khóa, bộ nhớ và thời gian nạp khi dữ liệu tăng lên hàng triệu dòng.

**Khoảng trống về CDC.** Trích xuất tăng dần hiện dựa trên `updated_at`, chưa đọc binlog. Những thay đổi không cập nhật cột này có thể bị bỏ sót, chẳng hạn xóa cứng hoặc cập nhật SQL trực tiếp ngoài ứng dụng.

**Xử lý xóa chưa được triển khai.** Kho tiếp tục giữ phiên bản cũ khi sinh viên bị xóa ở nguồn và chưa có cờ đánh dấu đã xóa. Giữ lịch sử là một lợi ích, nhưng thiếu phân biệt trạng thái xóa có thể gây hiểu nhầm khi lập báo cáo hiện hành.

**Giao diện và kiểm soát truy cập còn hạn chế.** Người dùng làm việc qua dòng lệnh; quy trình chưa phân quyền theo vai trò và chưa kiểm toán truy cập.

**Thiếu số đo độ phủ dòng.** Môi trường đo chưa có công cụ tương ứng. Báo cáo chỉ mô tả phạm vi chức năng được kiểm thử, chưa thể dùng thay cho tỷ lệ dòng mã được thực thi.

Phạm vi đồ án cũng chưa bao gồm triển khai cloud, điều phối tự động, cảnh báo khi batch lỗi và mã hóa dữ liệu nhạy cảm. Đây là những phần còn lại khi xem xét đưa quy trình sang môi trường vận hành rộng hơn.

## 7.3. Hướng phát triển

**Ngắn hạn:** nhóm đề xuất bổ sung đo độ phủ với ngưỡng tối thiểu, cảnh báo khi batch lỗi hoặc điểm chất lượng dưới ngưỡng. Lịch chạy định kỳ cần đi cùng chống chạy trùng; benchmark có thể được đưa vào bộ kiểm thử để phát hiện suy giảm hiệu năng.

**Trung hạn:** hỗ trợ CDC qua binlog MySQL để bắt thay đổi theo thời gian thực, đồng thời xử lý xóa mềm bằng `is_deleted` và quy tắc đóng phiên bản. Mô hình có thể mở rộng thêm chiều học kỳ, chiều khoa, bảng tổng hợp. Tách điều phối sang Airflow và đóng gói bằng Docker Compose là các hướng triển khai tiếp theo.

**Dài hạn:** bước nạp cần được thiết kế lại nếu chạy song song theo phân vùng và hướng đến hàng triệu dòng. Nhóm đề xuất bổ sung lineage, catalog, phân quyền, kiểm toán truy cập; mã hóa hoặc che giấu trường nhạy cảm. Phát hiện bất thường theo phân bố dữ liệu cũng là hướng cần khảo sát để bổ sung cho ngưỡng cố định.

## 7.4. Bài học kinh nghiệm

**Xác định hợp đồng dữ liệu trước khi viết mã.** Từ quá trình thực hiện, nhóm nhận thấy việc thống nhất quy tắc chuẩn hóa, mã lỗi và trạng thái batch bằng văn bản giúp giảm sửa đổi logic. Hợp đồng còn tạo căn cứ viết kiểm thử độc lập với cách cài đặt.

**Kiểm chứng tính lặp lại ở nhiều điều kiện.** Chạy lại cùng dữ liệu đòi hỏi phối hợp khóa nghiệp vụ, so sánh thời điểm nguồn, upsert và ghi nhận stale. Thiếu một cơ chế có thể dẫn đến sai lệch ở tình huống ít gặp, dù lần nạp đầu vẫn thành công.

**Giữ reject như dữ liệu phục vụ điều tra.** Dòng bị loại cần được lưu đầy đủ, kèm mã lý do và liên kết về dòng nguồn. Trong các tình huống sự cố, bảng reject là căn cứ chính để nhóm giải thích phần dữ liệu không được nạp.

**Kiểm tra cả hạ tầng kiểm thử.** Cách ly và tripwire không trực tiếp kiểm tra nghiệp vụ, nhưng bảo vệ dữ liệu dùng chung và tạo căn cứ tin cậy cho kết quả đo. Kinh nghiệm này cho thấy hạ tầng kiểm thử cũng cần được kiểm chứng trong dự án nhỏ.

## 7.5. Kết luận

Kết quả đồ án cho thấy việc di chuyển dữ liệu từ A sang B chưa đủ để đánh giá một quy trình ETL. Nhóm cần xét đồng thời hợp đồng dữ liệu, sự phù hợp của mô hình đích, cơ chế chạy lại, dấu vết kiểm toán và bằng chứng kiểm thử. Các yêu cầu ấy vẫn cần được đặt ra khi thay script Python bằng nền tảng thương mại; công cụ không tự quyết định quy tắc nghiệp vụ của bài toán.

Trong phạm vi đã xác định, giải pháp đáp ứng mục tiêu và có bằng chứng để kiểm tra lại. Hạn chế về quy mô, vận hành và kiểm thử giới hạn khả năng suy rộng. Những khoảng trống này là căn cứ cho các hướng phát triển khi mở rộng dữ liệu và nguồn.

## 7.6. Ghi nhận sử dụng công cụ AI

Nhóm đã sử dụng trợ lý AI (Claude Code) khi soạn tài liệu, rà soát mã nguồn, sinh bảng từ artifact và đối chiếu số liệu với `docs/evidence/`. Công cụ hỗ trợ gợi ý diễn đạt, kiểm tra số liệu và phát hiện chỗ thiếu nhất quán giữa các chương. Việc phân tích và quyết định nội dung vẫn do nhóm thực hiện.

Những đề xuất của AI đều được nhóm đối chiếu với mã nguồn, tài liệu trong `docs/evidence/` và lần chạy thật trên lược đồ tách biệt trước khi sử dụng. Nhóm không đưa nguyên văn output chưa kiểm chứng vào bài nộp và chịu trách nhiệm về quyết định kiến trúc, lựa chọn thiết kế cũng như số liệu cuối cùng.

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

**Yêu cầu:** môi trường cần Python 3.11 trở lên, MySQL 8.0 trở lên và các gói trong `requirements.txt`. Người chạy phải có quyền ghi thư mục artifact.

**Dựng cơ sở dữ liệu:** thực hiện các lệnh theo thứ tự dưới đây:

```bash
docker compose up -d mysql
mysql -h 127.0.0.1 -u root -p < sql/source/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/source/02_seed.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/01_schema.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_incremental.sql
mysql -h 127.0.0.1 -u root -p < sql/warehouse/02_scd2.sql
```

**Cấu hình:** cung cấp mật khẩu qua biến môi trường, sau đó dùng `doctor` kiểm tra; không lưu mật khẩu trong tệp cấu hình:

```bash
export SOURCE_PASSWORD='...'
export TARGET_PASSWORD='...'
python -m etl doctor --config config/etl.yaml
```

**Chạy batch:** chọn chế độ đầy đủ, tăng dần hoặc chạy thử theo nhu cầu:

```bash
python -m etl run --config config/etl.yaml --mode full
python -m etl run --config config/etl.yaml --mode incremental
python -m etl run --config config/etl.yaml --mode dry-run
```

**Kiểm chứng và truy vết:** sử dụng mã batch hoặc mã sinh viên để tra cứu; lệnh cuối xem xu hướng chất lượng:

```bash
python -m etl verify --batch-id <batch_id> --config config/etl.yaml
python -m etl trace --ma-sv SV005 --config config/etl.yaml
python -m etl dq-trend --last 5 --config config/etl.yaml
```

**Kiểm thử và nghiệm thu:** thiết lập biến cách ly cùng lược đồ đo trước khi chạy các lệnh kiểm thử:

```bash
export ETL_TEST_ISOLATED=1
export SOURCE_DB=payment_rpt
export TARGET_DB=edu_dw_rpt
python -m pytest tests -q
python -m pytest tests -q -m "not integration"
python scripts/acceptance.py
```

**Dọn dẹp:** xem danh sách bằng chế độ chạy thử trước khi thực hiện xóa:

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
