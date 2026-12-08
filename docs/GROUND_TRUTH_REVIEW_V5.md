# GT review v5 — ảnh SEM, 09/12/2026

Đối chiếu ảnh gốc `vi_academicpaper_21_outdoor_light_top.jpg` và crop ở độ phân
giải gốc với transcript v4. Không dùng prediction hoặc nguồn khác để điền chữ.
Ledger: `ai/datasets/mdpbench-vi20-review-v5.json`.

## Bổ sung và thứ tự đọc

Thêm ba nhóm A → B → C trước caption. Mỗi nhóm gồm:

```text
(A) hoặc (B) hoặc (C)
S-4800 10.0kV 8.1mm x 10.0kSE(M)
50.0um
```

Ba dòng thông số và ba nhãn thước tỷ lệ được kiểm tra riêng, giữ đủ các lần
xuất hiện. Giữ `x` và `u` như ảnh in, không đổi thành ký hiệu nhân hoặc μ.
Không suy ra kích thước vật thể từ thước tỷ lệ, không tạo bbox.

Reading order: hai header theo thứ tự nguồn (phải rồi trái); prose phía trên cột
trái rồi phần nối bên phải; panel A trái trên, B phải trên, C phía dưới, mỗi panel
đọc nhãn → thông số → thước; caption; heading/prose phía dưới cột trái rồi phần
nối và đoạn mới bên phải; footer. Fragment mở đầu trang vẫn là `quả SEM…`, không
thêm từ nằm ở trang trước. Các block prose giữ nguyên; chỉ thêm một block nhãn.

## Kiểm chứng và lỗi công cụ đã sửa

- Chỉ transcript academicpaper 21 thay đổi, 19 transcript khác giữ nguyên.
- 182 file cũ và 20 PDF giữ nguyên hash. Không sửa ảnh hoặc GT phiên bản trước.
- Full20/text8 đã khóa và verify tại `ai/evaluation_runs/gt-protocol-v5-20261209/`;
  chứng cứ `verification.json`.
- Hiện có **8 text smoke, 10 cần metric structured, 2 cần bổ sung reference**.
  Human review pending, `formal_pilot_ready=false`; chưa chạy model trên GT v5.
- Gặp giới hạn ID 64 ký tự do nối tên qua nhiều phiên bản. `apply-review` nay
  nhận `dataset_id` tường minh trong ledger, kiểm tra cả full/smoke ID trước khi
  ghi file. V5 dùng `mdpbench-vi20-v1-gt-review-v5`; hành vi mặc định cũ giữ nguyên.
- Lượt lỗi đầu đã tạo thư mục truth v5 trước lúc kiểm tra ID; thư mục chưa hoàn
  chỉnh được chuyển nguyên vẹn vào `tmp/gt-review-v5-incomplete-20261209`, sau đó
  áp dụng lại thành công. Không tác động v1–v4 hoặc các lock cũ.
- 23 kiểm thử review/protocol qua, gồm source ID dài, ID smoke vượt giới hạn,
  ID không hợp lệ bị từ chối trước ghi và dataset ID tường minh hợp lệ.

Tiếp theo: banner/ISSN/bìa inset academicpaper 18; giữ trạng thái chưa sẵn sàng
nếu ảnh không đủ rõ để chép hết phạm vi chữ nhìn thấy.
