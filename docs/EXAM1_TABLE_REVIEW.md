# Reference header exam 1 — 09/12/2026

Đã xem ảnh gốc `images/vi_exampaper_1.png` và crop header nguyên độ phân giải.
Reference: `ai/datasets/table-reference-exampaper1-v1.json`. Không sửa transcript,
HTML nguồn hoặc GT review v7.

## Quy ước cấu trúc

Khung ngoài và một đường chia dọc tạo **1 hàng × 2 ô có đường viền**. Không có
đường ngang chia từng dòng chữ. Ô trái chứa phòng/trường, lớp, họ tên; ô phải
chứa tiêu đề, năm học, môn, thời gian, đề số. Mỗi ô chứa text nhiều dòng; khoảng
trống trong ô trái không tạo thêm ô trống.

HTML upstream dùng 5×2 ô để căn dòng, gồm ô rỗng ngang dòng môn học. Reference
dùng lưới đường viền nhìn thấy, cùng quy ước với textbook 45. Với bảng không
đường viền cần khai báo quy ước riêng trước prediction, không tự strip HTML rồi
coi các dòng chữ là hàng bảng.

Giữ ba chấm sau tên phòng/trường/lớp. Dòng họ tên có **51 dấu chấm**, năm học
có **14 dấu chấm**, khác annotation HTML nguồn. Đã xem crop và kiểm tra bằng
các run cột mực trên PNG gốc:

| Dòng | Vùng pixel x0/y0/x1/y1 | Số dấu |
| --- | --- | ---: |
| Họ tên | 420 / 640 / 1050 / 651 | 51 |
| Năm học | 1610 / 388 / 1795 / 400 | 14 |

Một cột có mực khi pixel grayscale tối nhất trong dải dưới threshold; mỗi run
cột liên tiếp là một dấu. Threshold 80/120/180 cùng kết quả. Không điền họ tên,
năm học hay đáp án. Không tạo bbox ô; tọa độ trên chỉ phục vụ kiểm tra dấu chấm.

## Kiểm chứng và phạm vi

- Chỉ hai ô header; banner xem thử, câu hỏi và footer ngoài scope bảng này,
  vẫn giữ trong reference toàn trang cũ. Source PDF/PNG được hash và validate.
- Assistant visual review, human review pending; trang vẫn
  `needs_structured_metric`, không tăng số trang text smoke.
- CLI đã chấm **`synthetic_line_split`**, cố ý tách chữ thành 5×2 ô: structure
  F1 **1/3**, `grid_exact=false` (2 tuple trùng, 2 ô GT, 10 ô prediction).
  Artifact `ai/evaluation_runs/table-exam1-line-split-check-v1/` là kiểm chứng
  công cụ, không phải output của engine.
- Không đổi code metric trong batch reference này; dùng bộ chấm đã có 16 tests,
  regression 233 tests qua. Manifest v7 giữ SHA-256
  `b9911447b4d4d5fbd574d6dcebcde379267b9e585bc118303e08939faffb3739`.

Tiếp theo: adapter đăng ký vùng/table ID, chuẩn hóa output thật theo convention
đã khai báo và giữ raw HTML/geometry. Engine thiếu cấu trúc ô phải báo unavailable,
không giả lưới từ plain text. Chưa chạy model hoặc benchmark structured.
