# GT review v6 — academicpaper 18, 09/12/2026

Đã đọc ảnh gốc và crop nguyên độ phân giải của logo/bìa inset. Chỉ xoay bản xem
trước, không sửa ảnh/PDF đánh giá, không dùng prediction hoặc tìm bản tạp chí khác
để suy ra chữ. Ledger: `ai/datasets/mdpbench-vi20-review-v6.json`.

## Phần xác nhận và bổ sung

Banner chính và `ISSN 1859-2333 | e-ISSN 2815-5599` đã có trong GT, không thêm
lặp. Bổ sung một block sau hai header gồm chữ trên logo `ĐẠI HỌC CẦN THƠ` và
hai dòng đọc rõ trên bìa inset `Tạp chí Khoa học` / `ĐẠI HỌC CẦN THƠ`.
Các lần xuất hiện của tên trường được giữ riêng vì thuộc hai vùng ảnh khác nhau.

Chưa đọc chắc toàn bộ subtitle, dòng số phát hành và dấu nhỏ phía cuối bìa inset.
Ledger ghi rõ ba vùng còn nghi vấn; không chèn placeholder vào text, không suy ra
ngày/số từ header chính, không đoán chữ từ kiến thức về tạp chí.

Thứ tự tạm của block thêm: logo rồi heading bìa. Block nguồn giữ nguyên;
reading order toàn trang chưa chốt cuối vì reference còn thiếu. Bbox null.

## Trạng thái và kiểm chứng

- Trang vẫn `needs_reference_completion`, `text_smoke_eligible=false`.
  Không bỏ chữ mờ khỏi phạm vi rồi gọi whole-page reference hoàn chỉnh.
- Số lượng giữ nguyên: **8 text smoke, 10 cần metric structured, 2 cần reference**.
- Chỉ transcript academicpaper 18 thay đổi; 19 transcript còn lại giữ nguyên.
  205 file cũ và 20 PDF giữ nguyên hash.
- Tám source/transcript trong tập smoke giống v5; trang bổ sung từng phần không
  lọt vào tập này. Full20/text8 mới được freeze và verify tại
  `ai/evaluation_runs/gt-protocol-v6-20261209/`; xem `verification.json`.
- Human review pending, `formal_pilot_ready=false`, chưa chạy model trên GT v6.
  Batch chỉ đổi dữ liệu review/tài liệu, kiểm chứng bằng hash, validation và lock.

Tiếp theo đọc slide 35. Với academicpaper 18, cần người duyệt đọc độc lập hoặc
thay bằng source group phù hợp theo quy tắc khai báo trước nếu ảnh không thể gán
nhãn chắc chắn; giữ lại ảnh và lý do, không tự phục dựng phần mờ từ ảnh khác.
