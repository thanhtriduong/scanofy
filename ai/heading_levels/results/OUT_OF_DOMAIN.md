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

## Chấm điểm có nhãn (15/12/2026)

Gán nhãn tay cây mục chuẩn cho 4 tài liệu ngoài miền huấn luyện, gồm 194 tiêu đề thật. Nguồn của từng bộ nhãn:
- SGK: mục lục của sách.
- Bài báo: cách đánh số mục của bài.
- Luật: tiền tố Chương/Mục/Tiểu mục/Điều.
- Wikipedia: mục lục lấy từ API của Wikipedia.

Cả 4 cách được chấm trên cùng khối OCR (`heading_levels/ood_eval.py`, kết quả số trong `ood_metrics.json`). Quy ước chấm:
- Khung TƯ LIỆU, "Học xong bài này" và chữ trong hình tính là nội dung, không phải mục.
- "Bài N" và tên bài sau nó tính là một tiêu đề.
- "Đúng mục cha" và "Đúng độ sâu" không phụ thuộc số cấp tuyệt đối. Riêng "đúng độ sâu" rất khắt khe: chỉ cần đặt tên tài liệu
  ngang cấp Chương là cả cây lệch một bậc.

| Tài liệu (số tiêu đề) | Cách | F1 phát hiện | Đúng mục cha | Đúng độ sâu |
|---|---|---|---|---|
| SGK Lịch sử 10 (20) | Cấp của engine | 0.593 | 0.050 | 0.050 |
| | Luật v2 | 0.696 | 0.750 | 0.800 |
| | LightGBM một tầng | 0.500 | 0.150 | 0.250 |
| | **Hai tầng (app)** | 0.696 | 0.750 | 0.800 |
| Bài báo TCGD (11) | Cấp của engine | 0.957 | 0.636 | 0.636 |
| | Luật v2 | 1.000 | 0.455 | 0.091 |
| | LightGBM một tầng | 0.000 | 0.000 | 0.000 |
| | **Hai tầng (app)** | 1.000 | 0.545 | 0.182 |
| Luật Giáo dục 2019 (142) | Cấp của engine | 0.989 | 0.063 | 0.063 |
| | Luật v2 | 0.996 | 0.930 | 0.007 |
| | LightGBM một tầng | 0.986 | 0.563 | 0.007 |
| | **Hai tầng (app)** | 0.996 | 0.930 | 0.007 |
| Wikipedia Lịch sử VN (21) | Cấp của engine | 0.976 | 0.048 | 0.048 |
| | Luật v2 | 0.976 | 0.048 | 0.048 |
| | LightGBM một tầng | 0.976 | 0.524 | 0.857 |
| | **Hai tầng (app)** | 0.976 | 0.524 | 0.857 |
| **Trung bình 4 tài liệu** | Cấp của engine | 0.879 | 0.199 | |
| | Luật v2 | 0.917 | 0.546 | |
| | LightGBM một tầng | 0.615 | 0.309 | |
| | **Hai tầng (app)** | **0.917** | **0.687** | |

Đọc kết quả:
- **LightGBM một tầng không dùng được ngoài miền.**
  - Bài báo: không tìm ra tiêu đề nào (F1 = 0).
  - SGK: chỉ tìm được 40% số tiêu đề.
  - Luật: phát hiện tốt nhưng xếp sai mục cha gần một nửa.
- **Hai tầng không bao giờ kém luật**, và vượt luật ở chỗ luật bất lực:
  - Wikipedia: đúng mục cha 0.05 → 0.52, đúng độ sâu 0.05 → 0.86.
  - Bài báo: đúng mục cha 0.45 → 0.55.
  - SGK và luật: giữ nguyên kết quả của luật.
- Lỗi còn lại:
  - Tên luật và tên bài báo đứng ngang cấp Chương hoặc mục 1, nên điểm đúng độ sâu thấp.
  - Mục "Thời kỳ Bắc thuộc" bị MinerU gắn nhãn đầu trang, nên bị bỏ sót, kéo theo sai mục cha của các mục con.
- Giới hạn:
  - Nhãn do một người gán, chưa đối chiếu với người thứ hai.
  - Chỉ có 4 tài liệu, nên các số này để minh họa xu hướng chứ chưa đủ để kết luận mạnh.
