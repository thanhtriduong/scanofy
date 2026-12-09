# Textbook 43 — reference bảng dấu thanh (09/12/2026)

Đã đối chiếu trực tiếp ảnh `vi_textbook_43.jpg`, không dùng prediction để điền
reference. File `ai/datasets/table-reference-textbook43-v1.json` giữ hash ảnh/PDF,
trạng thái `assistant_visual`, `human_review=pending`. SHA-256 reference:
`619d60104117c86f62d7f73e633e75c80f10aa446c95fda4d9542a6375b3fa00`.

| Bảng | Quy ước | Anchor | Text | Blank | Graphic |
| --- | --- | ---: | ---: | ---: | ---: |
| Minh họa dấu giọng | 4×3 theo đường viền | 12 | 6 | 0 | 6 |
| Dấu / Thí dụ / Ghi nhớ | 7×4 theo căn hàng/cột | 27 | 20 | 2 | 5 |
| Viết từ và dấu giọng | 6×7 theo căn hàng/cột | 42 | 30 | 2 | 10 |
| Tổng | | 81 | 56 | 4 | 21 |

Hai bảng sau không có đường viền. Header `Ghi nhớ` gộp hai cột mnemonic/dấu vẽ
theo quy ước lưới logic, không khẳng định có ô gộp vật lý. Bảng cuối tách từng
cột dấu, nhãn, `b`, `+`, nguyên âm, từ kết quả, dấu. Có 82 vị trí lưới nhưng
81 anchor do header gộp. Không tạo bbox từng ô từ phỏng đoán.

Giữ `dấu nặng (mạ)` viết thường như ảnh. Các từ `bá/bã/bả/ba/bà/bạ` là chữ in
nhìn thấy, không phải câu trả lời tự điền. Hình và dấu vẽ giữ nhãn acute, grave,
hook_above, tilde, dot_below; ô minh họa không dấu có marker vòng tròn gạch chéo.
Các nhãn này là metadata để review, chưa có metric nhận dạng ký hiệu/hình.

Metric riêng `table-grid.v2` tính cấu trúc đủ 81 ô, CER/WER trên 60 anchor
text/blank (315 ký tự, 98 từ chuẩn hóa). 21 ô graphic không bị coi là blank.
Report ghi rõ nội dung đồ họa chưa chấm; xem `TABLE_EVALUATION.md`.

Kiểm chứng synthetic tại
`ai/evaluation_runs/textbook43-grid-v2-synthetic-v1/`: bỏ dấu `má` thành `ma`
và đặt chuỗi giả vào ô graphic cho đúng 1 character edit, F1=1, không lỗi blank.
Đây là kiểm chứng công cụ, chưa chạy model trên trang này. Kiểm tra lại saved
output của MinerU/PaddleOCR/Chandra trên hai bảng cũ cho số điểm không đổi;
không ghi đè report v1 hoặc dùng kết quả synthetic làm điểm engine.

Regression toàn backend qua 319 tests. Tests bao gồm vùng graphic có span bị
prediction tách, lỗi merge vẫn bị phạt cấu trúc, blank vẫn bắt insertion,
annotation thiếu/trùng/sai anchor bị từ chối và prediction không tự giấu lỗi chữ.

GT toàn trang vẫn review v7: 8 smoke, 10 structured, 2 reference pending.
Không sửa scoring policy đã khóa hoặc chuyển trang này thành gold/text smoke.
Importer đã hỗ trợ đăng ký nhiều bảng bằng hash/native index, giữ bảng thiếu/thừa
và grid gốc; xem `TABLE_REGISTRATION.md`. Đã có một lượt bốn engine và đăng ký
vùng thực tế; sau rescore serialization mới hiện 2/4 scored. Vintern còn mơ hồ
vùng ghép, Chandra truncated. Xem `TABLE_SERIALIZATION.md`; baseline ban đầu tại
`TEXTBOOK43_FOUR_ENGINE_TRIAL.md`. Reference này không thay đổi.
