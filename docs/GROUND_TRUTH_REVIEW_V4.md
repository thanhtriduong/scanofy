# GT review v4 — slide 10, 09/12/2026

Đối chiếu trực tiếp ảnh `vi_slide_10_photo` với GT v3. Chỉ xoay bản xem trước
để đọc; ảnh/PDF nguồn và chiều xoay dùng đánh giá giữ nguyên. Không dùng output
model hoặc sơ đồ chuẩn khác để điền chữ. Ledger:
`ai/datasets/mdpbench-vi20-review-v4.json`.

## Bổ sung

Chèn sau heading tám nhãn nhìn thấy:

1. Lọc
2. Protein channel
3. Glycoprotein
4. Extracellular fluid
5. Carbohydrate moiety
6. Cholesterol
7. Phospholipid
8. Transmembrane protein

Reading order cố định: heading; hàng nhãn trên của sơ đồ từ trái sang phải,
rồi hàng nhãn dưới từ trái sang phải; ba khung tiếng Việt từ trên xuống.
Chữ “Lọc” xuống dòng trong mũi tên được nối thành một từ. Ba khung tiếng Việt
giữ nguyên transcript. Block thêm có bbox null.

Một đường dẫn nhãn phía dưới đi vào phần bị khung văn bản đè che; không có chữ
đọc được để bổ sung. Phạm vi chấm là chữ nhìn thấy trên chính ảnh này, không
phục dựng nhãn bị che từ kiến thức sinh học hoặc ảnh sơ đồ khác.

## Kiểm chứng

- Chỉ transcript slide 10 thay đổi; 19 transcript khác giữ nguyên.
- 159 file có sẵn giữ nguyên hash; cả 20 PDF và các phiên bản GT trước không đổi.
- Full20/text7 đã freeze và verify tại
  `ai/evaluation_runs/gt-protocol-v4-20261209/`; xem `verification.json`.
- Hiện có **7 text smoke, 10 cần metric structured, 3 cần bổ sung reference**.
- Vẫn là assistant visual review, human review pending và
  `formal_pilot_ready=false`. Flags nguồn được kế thừa để giữ lịch sử triage;
  notes v4 mô tả phần đã đối chiếu và giới hạn của ảnh.
- Chưa chạy model trên GT v4. Báo cáo inference cũ vẫn dùng GT v2 năm trang.

Tiếp theo: đọc nhãn SEM ở `vi_academicpaper_21_photo`; không suy đoán chuỗi
thiết bị hoặc số trên thước tỷ lệ nếu ảnh không đủ rõ.
