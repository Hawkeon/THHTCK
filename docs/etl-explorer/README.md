# ETL Explorer — web tương tác

Bản đồ HTML tĩnh để đọc dự án theo kiểu:

```text
Luồng tổng quát → tầng → bước → hàm → biến/SQL
```

## Mở

Mở trực tiếp file:

```text
docs/etl-explorer/index.html
```

Không cần server, không cần cài thêm gì. Toàn bộ dữ liệu nằm trong `data.js`; giao diện và logic nằm trong `styles.css`, `app.js`.

Nếu muốn chạy qua HTTP:

```powershell
python -m http.server 8000
# mở http://localhost:8000/docs/etl-explorer/
```

## Có gì

- Bản đồ 8 tầng: Khởi động → Nguồn → Extract → Transform → Quality → Load → Audit → Vận hành.
- Bấm chip để mở node chi tiết.
- Tab **Các bước** → bấm tên hàm để nhảy sang **Hàm & biến**.
- Tab **Hàm & biến**: file, input/output, bảng biến, snippet.
- Tab **Nếu không có**: hậu quả khi bỏ từng thành phần.
- Lab tương tác:
  - **Watermark**: thay watermark/overlap/timestamp, xem `since`, dòng có được extract không, load outcome và watermark sau.
  - **SCD2**: chạy lần 1, đổi email, xem bản cũ đóng/bản mới mở và `_resolve_student_sk` theo ngày giao dịch.
  - **DQ Gate**: kéo validity, đổi policy warn/fail, xem batch dừng hay load tiếp.
  - **Idempotency**: chạy lần 1/2/sửa 1 payment, xem inserted/updated/skipped và dim/fact.
  - **Chaos**: target_down, bad_header, mid_load; xem batch status và dim/fact.
- Tìm kiếm node hoặc tên hàm (phím `/`).
- Tour tự động qua 24 node.
- Theme sáng/tối.

## Ghi chú

- Đây là tài liệu học tập, không phải một phần runtime của pipeline.
- Số liệu trong web lấy từ report/evidence của dự án; nếu chạy lại pipeline, số liệu có thể thay đổi theo dữ liệu thực tế.
- Nếu sửa nội dung, sửa `data.js` (nội dung) hoặc `app.js` (hành vi), rồi mở lại `index.html`.
