# Kiểm tra trên tài liệu thật trong app (chưa có nhãn, 14/12/2026)

Mô hình chỉ học từ bố cục Wikipedia. Cột "LightGBM một tầng" là mô hình 5 lớp (tự quyết cả "có phải tiêu đề");
cột "Hai tầng" là luật hierarchy-v2 + engine phát hiện tiêu đề và xếp cấp phần chắc chắn (Chương/Mục/Điều, 1., 1.1,
a), khung), LightGBM chỉ xếp cấp cho tiêu đề không đánh số (mô hình `heading-levels-v1-levels.txt`).

| Tài liệu | LightGBM một tầng | Hai tầng |
|---|---|---|
| SGK Lịch sử 10, Chủ đề 1–2 | Hỏng: chỉ 2 tiêu đề | Chủ đề › Bài › 1./2. › TƯ LIỆU, 2.1/2.2 đúng như luật v2 |
| Bài báo Tạp chí Giáo dục | Hỏng: chỉ chữ trong hình | 1.–4. › 3.1–3.4 đúng; tên bài và ABSTRACT xếp ngang cấp 2 (nên là cấp 1); chữ trong hình bị coi là tiêu đề cấp 3; "Tài liệu tham khảo" cấp 4 (nên cấp 1) |
| Luật Giáo dục 2019 (PDF) | — | Chương › Mục › Tiểu mục › Điều đúng; tên luật ngang cấp Chương |
| Lịch sử Việt Nam (Wikipedia, ngoài tập) | Cây 3–4 cấp, 1 lỗi | Giống một tầng: 1 lỗi ("Bắc thuộc lần thứ ba" thành cấp 1) |
| Quang hợp (Wikipedia, thuộc tập test) | — | Cây 3–4 cấp hợp lý |

Kết luận: hai tầng giữ được mọi thứ luật đã làm đúng trên SGK và luật, và thêm cấp cho tiêu đề không đánh số
(Wikipedia). Lỗi còn lại đều nằm ở tiêu đề không đánh số của tài liệu khác bố cục Wikipedia (tên bài báo, phần
tham khảo, chữ trong hình). Muốn sửa cần thêm nhãn bài báo và SGK vào tập huấn luyện.

## Sau khi đưa vào backend (hierarchy-v3)

`app/services/hierarchy.py` gọi mô hình (`be/app/ml/heading-levels-v1-levels.txt`) chỉ khi cấp của engine không đổi
trong cả tài liệu, chỉ cho tiêu đề không đánh số và có bbox. Cấp mô hình đếm từ cấp mục cao nhất của luật, nên không
bao giờ vượt lên trên Chương/Bài. "Tài liệu tham khảo", "Phụ lục", "Liên kết ngoài"… đứng ngang các mục lớn và không
hỏi mô hình. Đặc trưng do backend tính (`app/services/heading_model.py`), bộ dữ liệu cũng dùng đúng hàm đó.

| Tài liệu | Cây dựng lại |
|---|---|
| SGK Lịch sử 10 | Không đổi so với v2 (toàn bộ do luật) |
| Bài báo Tạp chí Giáo dục | 1.–4. › 3.1–3.4 đúng; "Tài liệu tham khảo" ngang 1.–4.; tên bài và ABSTRACT đứng trước mục 1 |
| Lịch sử Việt Nam | Cây 4 cấp; còn 1 lỗi ("Bắc thuộc lần thứ ba" thành cấp 1) |
| Quang hợp | Cây 3 cấp; "Lục lạp" bị xếp cấp 3 dưới "Từ nguyên" (đúng là cấp 2) |
