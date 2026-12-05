# Bìa báo cáo

`cover.docx` chỉ chứa bố cục bìa, khung hoa văn và hai logo từ bìa mẫu do chủ sở hữu cung cấp, không chứa nội dung học thuật hay thông tin thành viên của tài liệu mẫu.

- Nguồn: `BAO CAO CUOI KY (1).docx` tại `D:/code/DAPM/`.
- SHA-256 nguồn: `98c9c5788164f3f1fff026e07e7b3a10e3d93be4ecaf0c2490c56ad254dffb76`.
- Bìa dùng Times New Roman; tên đơn vị 15 pt, dòng báo cáo/môn 18 pt, tên đề tài 20 pt; thông tin nhóm 13 pt và ngày tháng 12 pt.
- Các trường `{{TOPIC}}`, `{{COURSE}}`, `{{CLASS}}`, `{{LECTURER}}`, `{{STUDENT_1}}` đến `{{STUDENT_3}}`, `{{ID_1}}` đến `{{ID_3}}`, `{{DATE}}` được điền từ hai khối `<div class="cover">` trong Markdown.

Chạy `python scripts/build_report.py` rồi `powershell -ExecutionPolicy Bypass -File scripts/export_report_pdf.ps1` để dựng lại. Bìa có căn lề riêng theo mẫu; các phần nội dung sau bìa giữ định dạng báo cáo hiện có. Mẫu gốc không bị sửa và không cần có trên máy dựng báo cáo.
