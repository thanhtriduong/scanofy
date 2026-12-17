# Kiểm tra tay nhãn tự động của heading-levels-v1 (15/12/2026)

Nhãn của bộ dữ liệu được khớp tự động từ HTML Wikipedia. Để biết nhãn có nhiễu không, lấy 60 khối ngẫu nhiên có phân tầng
(seed 13, `heading_levels/label_audit.py`), cắt đúng vùng khối trên trang PDF gốc rồi nhìn từng khối.

| Nhóm | Số khối | Đúng | Ghi chú |
|---|---|---|---|
| Nhãn tiêu đề cấp 1 (tên bài) | 5 | 5 | Chữ lớn nhất đầu trang 1 |
| Nhãn cấp 2 | 9 | 9 | Chữ có chân, gạch dưới hai nét |
| Nhãn cấp 3 | 12 | 12 | Chữ đậm không chân |
| Nhãn cấp 4 | 4 | 4 | Chữ đậm không chân, nhỏ hơn cấp 3 một chút |
| Nhãn "không phải tiêu đề", dòng ngắn ≤ 80 ký tự | 15 | 15 | Dòng thơ, mục danh sách, ô thông tin (infobox), "Ví dụ:" |
| Nhãn "không phải tiêu đề", đoạn dài | 15 | 15 | Đoạn văn |
| **Tổng** | **60** | **60** | |

- Không thấy nhãn sai trong mẫu. Với 60/60 khối đúng, tỉ lệ lỗi thật dưới khoảng 5% với độ tin cậy 95% (quy tắc 3/n).
- Giới hạn: cấp 3 và cấp 4 khác nhau rất ít về hình thức trên bản PDF. Phải dựa vào HTML mới phân biệt được, nên
  mắt người chỉ xác nhận được "là tiêu đề nhỏ", chưa xác nhận đúng cấp.
- Các nguồn nhiễu đã biết, ghi trong `report.json`:
  - 12 tiêu đề dính vào đoạn văn và 58 khối trùng chữ một tiêu đề nhưng không khớp được. Cả hai nhóm bị **loại khỏi tập**
    thay vì gán 0, nên không làm sai nhãn.
  - 33 tiêu đề HTML nằm trong các trang đã cắt nhưng MinerU không tách thành khối riêng. Đây là lỗi OCR, không phải lỗi
    nhãn: các tiêu đề này vắng mặt trong tập.
- Một số ảnh có dòng in đậm ngay trên đoạn văn. Đó là khối tiêu đề kế bên, đã được gán nhãn đúng, chỉ lọt vào phần lề
  khi cắt ảnh.

Ảnh và bảng chấm nằm trong `ai/datasets/local/label-audit/` (Git bỏ qua).
