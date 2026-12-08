# GT review v3 — 09/12/2026

Bổ sung reference của **`vi_academicpaper_19_digital`** bằng cách đọc trực tiếp
ảnh `images/vi_academicpaper_19.jpg`; không chạy hoặc dùng prediction OCR để điền
GT. Ledger: `ai/datasets/mdpbench-vi20-review-v3.json`, dựa trên manifest review v2.
Đây là assistant visual review; **human review vẫn pending**.

## Nội dung thay đổi

GT cũ thiếu toàn bộ nhãn trong flowchart chiết xuất chitosan. Thêm tên nguyên
liệu/sản phẩm, bước rửa/nghiền, khử protein/khoáng/màu và các điều kiện xử lý.
Giữ nguyên chữ in `soild`, không sửa thành `solid`; giữ subscript `CaCO₃` và
raised zero `⁰` như hình ở `95⁰C`, `120⁰C`, không sửa thành ký hiệu độ. Đây là
biểu diễn ký tự nhìn thấy, chưa đánh giá tương đương công thức hoặc cấu trúc graph.

Thứ tự đọc đã khai báo trước inference: header trái/phải; phần trên cột trái
rồi phần nối ở cột phải; flowchart từ trên xuống, tại mỗi đoạn đọc tên thao tác
bên trái trước điều kiện bên phải rồi đến node kế; caption; phần dưới cột trái
rồi phần nối và đoạn mới ở cột phải; số trang. Giữ nguyên các block prose và
quan hệ nối đoạn có sẵn, không đoán phần tiếp theo ở trang sau.

Chèn một block trước caption; bbox giữ null. Không tạo geometry từ suy đoán.
Các review flags nguồn được kế thừa để giữ lịch sử triage; trạng thái review và
notes v3 ghi nhận việc đã bổ sung chữ của trang này.

## Kết quả và kiểm chứng

| Trạng thái | V2 | V3 |
| --- | ---: | ---: |
| Text smoke | 5 | 6 |
| Cần metric structured | 10 | 10 |
| Cần bổ sung reference | 5 | 4 |
| Được duyệt độc lập | 0 | 0 |

- Chỉ một transcript thay đổi; 19 transcript khác giống v2.
- 136 file đã tồn tại giữ nguyên hash, gồm nguồn và các review trước; 20 PDF
  không đổi. Các block gốc của trang được bảo toàn, chỉ thêm nhãn flowchart.
- Manifest mới: `manifest-gt-review-v3.json` và
  `manifest-gt-review-v3-text-smoke.json` trong dataset local.
- Đã khóa và verify cả full20/text6 tại
  `ai/evaluation_runs/gt-protocol-20261209/`; chứng cứ `verification.json`.
- `formal_pilot_ready=false`. Chưa chạy model trên tập sáu trang; mọi báo cáo
  model trước đó vẫn thuộc GT v2 năm trang, không tự đổi denominator hoặc score.

Tiếp theo: nhãn sơ đồ ở `vi_slide_10_photo`, rồi các figure/SEM/banner/chart
còn thiếu. Xem `WEEK5_GT_WORKLIST.md`. Pilot chính thức vẫn cần hoàn thiện phạm
vi metric và người duyệt độc lập trước khi chấm ba engine.
