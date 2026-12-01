# SO SÁNH CÔNG CỤ ETL/ELT ON-PREMISES VÀ CLOUD

## Nghiên cứu phục vụ đồ án chủ đề 02 — ETL đồng bộ và chuẩn hóa dữ liệu

| Thông tin | Nội dung |
|---|---|
| Mục đích | So sánh script tự viết với công cụ ETL on-prem và cloud |
| Ngày truy cập nguồn | 01/12/2026 |
| Phạm vi | 6 công cụ on-prem, 7 công cụ cloud, 9 tiêu chí |
| Tài liệu liên quan | `docs/bao-cao.md` mục 6, `KE_HOACH_TRIEN_KHAI.md` §1.4 |

---

## 1. Mục đích và phương pháp

Tài liệu này trả lời ba câu hỏi:

1. Script ETL tự viết khác gì công cụ ETL đóng gói sẵn?
2. Công cụ on-premises và công cụ cloud khác nhau ở đâu?
3. Với bài toán 120 bản ghi của đồ án, lựa chọn nào hợp lý và vì sao?

**Phương pháp:**

- Mỗi thông tin về sản phẩm được lấy từ tài liệu chính thức của nhà cung cấp hoặc
  kho mã nguồn chính thức, có URL và ngày truy cập ở mục 8.
- Giá chỉ ghi khi trang giá công bố con số cụ thể. Nếu nhà cung cấp chỉ công bố
  mô hình tính giá mà không công bố đơn giá, tài liệu ghi rõ "không công bố đơn
  giá công khai" và không suy đoán.
- Các nhận định về thời gian thiết lập, độ phù hợp và mức độ vận hành là **đánh
  giá chủ quan của nhóm**, được đánh dấu rõ, không phải số liệu đo.
- Không có benchmark chạy thật giữa các công cụ. Đồ án không có ngân sách và tài
  khoản cloud để làm việc đó; mọi so sánh định lượng chỉ dừng ở giá niêm yết.

**Giới hạn:** giá và tính năng thay đổi theo thời gian. Số liệu trong tài liệu chỉ
đúng tại ngày truy cập 01/12/2026.

---

## 2. Ba cách làm ETL

### 2.1. Script tự viết

Lập trình viên viết mã (Python, Java, SQL…) để đọc nguồn, biến đổi và ghi đích.
Mọi thứ nằm trong tầm kiểm soát: thuật toán, log, retry, cách ghi lỗi. Đổi lại,
nhóm phải tự xây scheduler, cảnh báo, lineage, kiểm thử và vận hành.

Đồ án thuộc nhóm này: `etl/pipeline.py` điều phối 10 bước, `etl/extract.py`,
`etl/transform.py`, `etl/load.py`, `etl/dq.py` là các tầng riêng.

### 2.2. Công cụ ETL on-premises

Phần mềm cài trên server của tổ chức. Đặc trưng:

- Giao diện kéo-thả hoặc cấu hình job; một số cho phép viết code.
- Engine chạy trên hạ tầng nội bộ, kết nối trực tiếp đến database nội bộ.
- Có repository metadata, scheduler, monitor, có thể có lineage.
- Chi phí license và chi phí người vận hành.

### 2.3. Công cụ ELT cloud

Dịch vụ chạy trên cloud, thường tính tiền theo mức dùng:

- Extract/Load do connector hoặc dịch vụ quản lý đảm nhận.
- Transform chạy bằng SQL/Spark trên kho đích hoặc dịch vụ tính toán.
- Hạ tầng do nhà cung cấp vận hành; người dùng quản lý job, quyền, chi phí.
- Co giãn tốt nhưng phụ thuộc nhà cung cấp và đường truyền.

Ranh giới không tuyệt đối: nhiều công cụ on-prem nay có bản cloud (Talend,
Informatica, Pentaho), và nhiều dịch vụ cloud có thể chạy mô hình giống ETL cổ
điển.

### 2.4. Khung tiêu chí

Chín tiêu chí dùng xuyên suốt tài liệu:

1. Mô hình thao tác: code, low-code GUI, hay hỗn hợp.
2. Kiến trúc và cách thực thi: engine nội bộ, serverless, hay cluster.
3. Thời gian và công sức thiết lập ban đầu.
4. Vận hành và bảo trì.
5. Chi phí: mô hình tính giá và con số công bố.
6. Khả năng mở rộng.
7. Giám sát, audit, lineage.
8. Vendor lock-in.
9. Độ phù hợp với bài toán 120 bản ghi.

---

## 3. Công cụ on-premises

### 3.1. Bảng tổng quan

| Công cụ | Mô hình thao tác | Kiến trúc thực thi | Mô hình chi phí | Lock-in |
|---|---|---|---|---|
| Talend Open Studio | GUI low-code, sinh code Java | Desktop Eclipse, chạy job local/server | Bản standalone không còn được quảng bá; chuyển sang Qlik Talend Cloud | Trung bình |
| Pentaho Data Integration | GUI kéo-thả, có thể viết script | Engine Kettle (Java) trên server nội bộ | Community Edition miễn phí; Enterprise theo báo giá | Trung bình |
| Microsoft SSIS | GUI + code C#/VB | Windows service, SSIS Catalog trên SQL Server | Gắn với license SQL Server | Trung bình đến cao |
| Informatica PowerCenter | GUI, metadata-driven | Repository service + integration service trên server | License thương mại, không công bố giá | Cao |
| Oracle ODI | GUI + code | Engine tích hợp trên Oracle Fusion Middleware | License thương mại, không công bố giá | Cao |
| Apache NiFi | GUI flow-based + processor tùy biến | JVM, cụm node, chạy trên server | Mã nguồn mở Apache 2.0, miễn phí | Thấp |

### 3.2. Đánh giá từng công cụ

**Talend Open Studio.** Công cụ ETL low-code nổi tiếng, sinh mã Java từ job thiết
kế bằng giao diện Eclipse. Tại ngày truy cập, trang sản phẩm
`talend.com/products/talend-open-studio/` chuyển hướng sang
`qlik.com/us/products/qlik-talend-cloud`; không còn trang sản phẩm standalone.
Điều này cho thấy hướng đi hiện tại của nhà cung cấp là nền tảng cloud, không phải
bản desktop miễn phí. Tài liệu này không khẳng định ngày ngừng hỗ trợ cụ thể vì
không tìm được trang lifecycle chính thức.

**Pentaho Data Integration (Kettle).** Công cụ low-code kéo-thả, mô tả trên trang
sản phẩm là không cần viết code, có thể chạy on-prem hoặc trên cloud, đóng gói
Docker/Kubernetes. Nhân engine là dự án Kettle trên GitHub. Có Community Edition
và bản Enterprise; bản Enterprise không công bố giá trên trang sản phẩm.

**Microsoft SSIS.** Nền tảng tích hợp dữ liệu của Microsoft, có sẵn task và
transformation dựng sẵn, công cụ đồ họa, và SSIS Catalog để triển khai, chạy, theo
dõi gói. SSIS chạy trên Windows/SQL Server; có Azure-SSIS Integration Runtime để
chạy gói trên Azure. Không có giá riêng: chi phí gắn với license SQL Server.

**Informatica PowerCenter.** Nền tảng ETL doanh nghiệp lâu năm, triển khai
on-premises, thường dùng cho khối lượng lớn và nhiều nguồn. Informatica hiện định
hướng khách hàng sang nền tảng IDMC trên cloud và có công cụ chuyển đổi tài sản.
Giá theo báo giá, không công bố công khai.

**Oracle Data Integrator (ODI).** Tài liệu Oracle mô tả là nền tảng tích hợp dữ
liệu toàn diện, đáp ứng batch khối lượng lớn, tích hợp hướng sự kiện và data
service; phiên bản tài liệu tham chiếu chạy trên Oracle Fusion Middleware 12c.
ODI là sản phẩm thương mại, cấp phép theo Oracle, không công bố đơn giá công khai.

**Apache NiFi.** Dự án mã nguồn mở của Apache, mô hình lập trình luồng dữ liệu:
processor nhận FlowFile, xử lý, chuyển tiếp; có giao diện web, provenance
repository ghi lịch sử từng FlowFile, cơ chế back pressure và clustering không có
leader trung tâm. NiFi mạnh về di chuyển dữ liệu và định tuyến, không phải công cụ
biến đổi phức tạp như ETL cổ điển. Miễn phí theo giấy phép Apache 2.0; chi phí thật
là hạ tầng và người vận hành.

### 3.3. Bảng đánh giá chủ quan

Mức: thấp / trung bình / cao. Cột "phù hợp 120 bản ghi" đánh giá theo nhu cầu đồ
án, không phải chất lượng sản phẩm.

| Công cụ | Thiết lập | Vận hành | Mở rộng | Giám sát / lineage | Phù hợp 120 bản ghi |
|---|---|---|---|---|---|
| Talend Open Studio | Trung bình | Trung bình | Trung bình | Trung bình | Thấp |
| Pentaho PDI | Trung bình | Trung bình | Trung bình đến cao | Trung bình | Thấp |
| SSIS | Trung bình | Trung bình | Cao | Tốt (SSIS Catalog) | Thấp |
| Informatica PowerCenter | Cao | Cao | Cao | Rất tốt | Rất thấp |
| Oracle ODI | Cao | Cao | Cao | Tốt | Rất thấp |
| Apache NiFi | Trung bình | Trung bình | Cao | Tốt (provenance) | Thấp |

---

## 4. Công cụ cloud

### 4.1. Bảng tổng quan

| Công cụ | Mô hình thao tác | Kiến trúc thực thi | Mô hình chi phí | Lock-in |
|---|---|---|---|---|
| AWS Glue | GUI Glue Studio + code PySpark/Scala/Python | Serverless Spark, Data Catalog | DPU-giờ | Cao |
| Azure Data Factory | GUI pipeline + mapping data flows + code | Dịch vụ quản lý, integration runtime | Đơn vị hoạt động, DIU-giờ, IR-giờ | Cao |
| Google Cloud Dataflow | Code Apache Beam (Java/Python/Go) | Serverless, tự co giãn worker | vCPU-giờ, bộ nhớ, dữ liệu streaming | Cao |
| Google Cloud Dataproc | Cấu hình cluster + code Spark/Hadoop | Cluster quản lý, có chế độ serverless | vCPU-giờ, tài nguyên cluster | Cao |
| Fivetran | Cấu hình connector, ít code | Dịch vụ quản lý, ELT tự động | MAR (số dòng active/tháng) | Cao |
| dbt (Core / Cloud) | SQL + Jinja, CLI hoặc GUI | Chạy trên kho đích, không tự extract/load | Miễn phí (Core) hoặc theo seat (Cloud) | Trung bình |
| Matillion | GUI low-code + code | ELT chạy trên kho đích | Credit tiêu thụ | Cao |

### 4.2. Đánh giá từng công cụ

**AWS Glue.** Dịch vụ ETL serverless: crawler phát hiện schema, Data Catalog lưu
metadata, job Spark chạy không cần quản lý cluster, trigger điều phối. Glue Studio
cho phép dựng job bằng giao diện. Theo trang giá, Glue tính **0,44 USD mỗi
DPU-giờ**, làm tròn theo giây với mức tối thiểu 1 phút; Data Catalog miễn phí 1
triệu object đầu tiên và **1 USD cho mỗi 100.000 object** vượt mức, mỗi tháng.

**Azure Data Factory.** Dịch vụ tích hợp dữ liệu và điều phối trên Azure: pipeline
gồm activity, dataset, linked service, trigger; mapping data flow chạy trên Spark;
integration runtime nối mạng nội bộ với cloud. Trang giá mô tả tính theo đơn vị
hoạt động, DIU-giờ và IR-giờ, nhưng tại ngày truy cập không hiển thị đơn giá USD
cụ thể (trang để dấu "$-"). Trang giá nêu hoạt động tần suất thấp đầu tiên được
miễn phí và giảm 20% khi vượt 100 hoạt động/tháng; tài liệu này không suy đoán
thêm con số.

**Google Cloud Dataflow.** Dịch vụ chạy pipeline Apache Beam, xử lý cả batch và
streaming, tự co giãn worker. Người dùng viết code Java/Python/Go. Mô hình giá
tính theo tài nguyên worker (vCPU, bộ nhớ) và dữ liệu xử lý, khác nhau theo vùng;
trang giá không trích xuất được đơn giá cụ thể trong lần truy cập này, nên tài liệu
chỉ nêu mô hình.

**Google Cloud Dataproc (nay là Managed Service for Apache Spark).** Dịch vụ quản
lý cluster Spark/Hadoop, tạo cluster trong khoảng 90 giây, có thể co giãn và tắt
nhanh. Tài liệu Google nêu giá **1 cent mỗi virtual CPU mỗi giờ**, tính theo giây
với mức tối thiểu 1 phút. Ngoài ra còn chế độ serverless cho Spark. Chi phí thực tế
gồm cả tài nguyên compute/storage của Google Cloud.

**Fivetran.** Dịch vụ ELT tự động với connector cấu hình sẵn, tự đồng bộ schema và
chạy incremental. Giá theo MAR (Monthly Active Rows). Trang giá công bố gói Free
**500.000 MAR/tháng**, dùng thử 14 ngày, và gói trả phí bắt đầu từ **5 USD cho 1
triệu MAR đầu tiên**; các bậc cao hơn có đơn giá giảm dần. Fivetran không phù hợp
làm nơi viết logic chuẩn hóa phức tạp; nó mạnh ở phần extract/load.

**dbt (Core và Cloud).** dbt là framework biến đổi dữ liệu bằng SQL + Jinja, chạy
trên kho đích; **không tự extract hay load**. dbt Core là mã nguồn mở, cài bằng
`pip`/`brew`; dbt Cloud là nền tảng quản lý có GUI, scheduler, test và lineage.
Trang giá công bố gói Developer miễn phí 1 seat và 3.000 model/tháng; gói Starter
**100 USD/người dùng/tháng**. dbt phù hợp khi dữ liệu đã nằm trong kho và đội ngũ
muốn quản lý transform bằng SQL có kiểm thử.

**Matillion.** Công cụ ELT low-code chạy trên kho đích (Snowflake, BigQuery,
Databricks, Redshift), có connector và giao diện kéo-thả. Giá theo credit tiêu
thụ; trang giá mô tả các gói Developer/Teams/Scale và dùng thử miễn phí nhưng
không công bố đơn giá credit công khai.

### 4.3. Bảng đánh giá chủ quan

| Công cụ | Thiết lập | Vận hành | Mở rộng | Giám sát / lineage | Phù hợp 120 bản ghi |
|---|---|---|---|---|---|
| AWS Glue | Trung bình | Thấp đến trung bình | Cao | Tốt | Thấp |
| Azure Data Factory | Trung bình | Thấp đến trung bình | Cao | Tốt | Thấp |
| Dataflow | Trung bình đến cao | Thấp | Cao | Tốt | Rất thấp |
| Dataproc | Trung bình | Trung bình | Cao | Tốt | Thấp |
| Fivetran | Thấp | Rất thấp | Cao | Tốt | Thấp |
| dbt | Thấp | Thấp | Cao | Tốt (lineage, test) | Trung bình (chỉ transform) |
| Matillion | Thấp đến trung bình | Thấp | Cao | Tốt | Thấp |

---

## 5. Bảng tổng hợp xuyên suốt

| Tiêu chí | Script tự viết | Công cụ on-prem | Công cụ cloud |
|---|---|---|---|
| Mô hình thao tác | Code 100% | Low-code GUI là chính, có API/code | Low-code hoặc SQL/code tùy sản phẩm |
| Kiến trúc thực thi | Tiến trình trên host | Engine trên server nội bộ | Serverless hoặc cluster do nhà cung cấp quản lý |
| Thiết lập ban đầu | Thấp | Trung bình đến cao (cài đặt, license) | Trung bình (tài khoản, IAM, mạng) |
| Vận hành, bảo trì | Nhóm tự làm toàn bộ | Đội vận hành + nhà cung cấp | Nhà cung cấp lo hạ tầng, nhóm lo job/chi phí |
| Chi phí | 0 license, tốn công phát triển | License + hạ tầng + người | Theo mức dùng, có thể khó dự đoán ở quy mô nhỏ |
| Mở rộng | Phải tự tối ưu | Theo hạ tầng mua | Gần như tức thời |
| Giám sát / audit / lineage | Tự xây | Có sẵn ở mức sản phẩm | Có sẵn, gắn với cloud |
| Lock-in | Không | Trung bình đến cao | Cao |
| Phù hợp 120 bản ghi | Cao | Thấp | Thấp |

**Về chi phí:** không thể so sánh tuyệt đối vì mỗi nhà cung cấp dùng đơn vị khác
nhau (DPU-giờ, DIU-giờ, vCPU-giờ, MAR, credit). Ở quy mô 120 bản ghi, chi phí biến
đổi gần như không đáng kể, nhưng chi phí cố định (license, thời gian thiết lập,
thời gian học công cụ) lại lớn hơn nhiều so với việc viết script.

---

## 6. Đối chiếu với đồ án

Bảng dưới đây ánh xạ khái niệm của công cụ ETL sang thứ đã có trong đồ án. Mục
đích là cho thấy pipeline hiện tại **không thiếu khái niệm**, chỉ thiếu phần giao
diện và scheduler do các công cụ cung cấp.

| Khái niệm trong công cụ | Trong đồ án | Ghi chú |
|---|---|---|
| DAG / job graph | `pipeline.run` gọi tuần tự 10 bước | Chưa có DAG khai báo; thứ tự nằm trong code |
| Operator / task | Các hàm `extract_*`, `transform_*`, `load_*` | Mỗi hàm là một đơn vị công việc |
| Scheduler / orchestrator | CLI `python -m etl run` + `scripts/acceptance.py` | Chưa có lịch chạy tự động |
| Connector | `etl/extract.py` đọc CSV và MySQL | Connector viết tay, không cấu hình |
| Transformation | `etl/rules.py`, `etl/transform.py` | Quy tắc tường minh, có test |
| Metadata / catalog | `etl_batch`, `etl_reject`, `dq_report.json` | Audit theo batch, không phải catalog đầy đủ |
| Lineage | `etl/trace.py` (read-only, 6 khóa JSON) | Truy vết một bản ghi qua 5 bảng |
| Data quality | 5 chiều trong `etl/dq.py` | Có scorecard và ngưỡng cảnh báo |
| Alerting | Log + exit code + cờ DQ | Chưa gửi email/Slack |
| Retry | Không có | Chạy lại bằng tay, idempotent |
| Secrets | `.env` + `Settings` | Không hardcode trong code |

Điểm mạnh của cách làm hiện tại so với công cụ:

- Thuật toán chuẩn hóa nằm trong hàm thuần, đọc được, test được từng dòng.
- Reject có mã, lý do, dữ liệu thô; không phụ thuộc UI.
- Chạy lại idempotent đã được chứng minh bằng số liệu thật.

Điểm công cụ làm tốt hơn:

- Lập lịch, retry, cảnh báo, phân quyền, giao diện theo dõi.
- Connector đến nhiều nguồn mà không phải viết mã.
- Catalog và lineage tự động trên toàn hệ sinh thái.

---

## 7. Kết luận

Với 120 bản ghi, hai nguồn cố định và yêu cầu chứng minh từng quy tắc chuẩn hóa,
**script Python là lựa chọn phù hợp nhất**:

- Không mất chi phí license.
- Kiểm soát hoàn toàn thuật toán và cách ghi lỗi.
- Có thể giải thích toàn bộ luồng trong thời gian ngắn.
- Audit đủ dùng: batch, reject, DQ, trace.

Công cụ on-prem phù hợp khi tổ chức đã có hạ tầng, nhiều nguồn dữ liệu, đội vận
hành chuyên trách và yêu cầu SLA. Công cụ cloud phù hợp khi khối lượng lớn, nguồn
phân tán, cần co giãn và không muốn quản lý server. Ở quy mô đồ án, các công cụ này
đều vượt yêu cầu và làm tăng thời gian thiết lập.

Kết luận không phải "công cụ kém hơn script". Mỗi lựa chọn đúng với bối cảnh của
nó. Điều đồ án chứng minh là: với bài toán nhỏ, hiểu rõ nguyên lý ETL quan trọng
hơn việc dùng công cụ nào.

---

## 8. Tài liệu tham khảo

Tất cả truy cập ngày 01/12/2026.

**Tài liệu trong kho**

1. `KE_HOACH_TRIEN_KHAI.md` — Kế hoạch triển khai, §1.1–1.4.
2. `docs/contracts.md` — Hợp đồng dữ liệu và mã reject.
3. `docs/architecture.md` — Sơ đồ luồng, ERD, sequence.
4. `docs/quy-tac-du-lieu.md` — Quy tắc chuẩn hóa và DQ.

**Nguồn web chính thức**

5. Talend Open Studio (chuyển hướng):
   https://www.talend.com/products/talend-open-studio/
6. Qlik Talend Cloud:
   https://www.qlik.com/us/products/qlik-talend-cloud
7. Pentaho Data Integration:
   https://pentaho.com/products/pentaho-data-integration/
8. Pentaho Kettle (GitHub):
   https://github.com/pentaho/pentaho-kettle
9. SQL Server Integration Services:
   https://learn.microsoft.com/en-us/sql/integration-services/sql-server-integration-services
10. Azure-SSIS Integration Runtime:
    https://learn.microsoft.com/en-us/azure/data-factory/create-azure-ssis-integration-runtime
11. Informatica PowerCenter:
    https://www.informatica.com/products/data-integration/powercenter.html
12. Oracle Data Integrator 12.2.1.4 (tài liệu):
    https://docs.oracle.com/en/middleware/fusion-middleware/data-integrator/12.2.1.4/index.html
13. Apache NiFi Overview:
    https://nifi.apache.org/docs/nifi-docs/html/overview.html
14. Apache NiFi Documentation:
    https://nifi.apache.org/docs.html
15. AWS Glue — What is AWS Glue:
    https://docs.aws.amazon.com/glue/latest/dg/what-is-glue.html
16. AWS Glue Pricing:
    https://aws.amazon.com/glue/pricing/
17. Azure Data Factory — Introduction:
    https://learn.microsoft.com/en-us/azure/data-factory/introduction
18. Azure Data Factory Pricing:
    https://azure.microsoft.com/en-us/pricing/details/data-factory/
19. Google Cloud Dataflow Overview:
    https://cloud.google.com/dataflow/docs/overview
20. Google Cloud Dataflow Pricing:
    https://cloud.google.com/dataflow/pricing
21. Google Cloud Dataproc Overview:
    https://cloud.google.com/dataproc/docs/concepts/overview
22. Google Cloud Dataproc Pricing:
    https://cloud.google.com/dataproc/pricing
23. Fivetran Pricing:
    https://www.fivetran.com/pricing
24. dbt — Installation overview:
    https://docs.getdbt.com/docs/core/installation-overview
25. dbt Pricing:
    https://www.getdbt.com/pricing
26. Matillion Pricing:
    https://www.matillion.com/pricing

Tổng cộng 26 tài liệu, trong đó 22 nguồn web chính thức.
