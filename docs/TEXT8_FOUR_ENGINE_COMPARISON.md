# So sánh chữ đủ bốn engine — text smoke 8 trang (14/12/2026)

Lần đầu có CER/WER chữ cho **cả MinerU, PaddleOCR, Vintern và Chandra** trên cùng 8 trang, cùng ground truth đã
khóa (GT review v7, lock `996338046d98…`), cùng quy ước chấm `scanofy-ocr-scoring-v1`. Mỗi engine chạy một lượt, không
chạy lại hay chọn lượt tốt nhất. Ground truth do assistant đọc soát, **chưa có người duyệt độc lập**
(`formal_pilot_ready=false`): đây là số liệu thăm dò, chưa phải benchmark chính thức.

## Cách chạy

| Engine | Lượt | Cấu hình |
|---|---|---|
| MinerU 4.2.3 | `pilot-text8-v2/mineru-paddle` (12/12/2026) | CPU, `--ocr-mode auto` |
| PaddleOCR 3.3.2 | cùng lượt trên | CPU, PP-OCRv3 `vi`, không deskew |
| Vintern-1B-v3.5 | `text8-vision-cpu-v1/vintern` (14/12/2026) | Server CPU 4 luồng, 2 tile, tối đa 2048 token (giới hạn cứng của server) |
| Chandra OCR 2 Q4_K_M | `text8-vision-cpu-v1/chandra` (14/12/2026) | llama.cpp b13077 CPU 4 luồng, context 8192, tối đa 4096 token, ảnh tối đa 2048 token |

Máy: Ryzen 7 5800H, 16 luồng, không GPU CUDA. Hai server thị giác chạy lần lượt, mức ưu tiên Below Normal.
Chấm gộp: `text8-vision-cpu-v1/score-four-engines/` (thư mục `ai/evaluation_runs/` bị Git bỏ qua).

## Kết quả

| Engine | Chấm / yêu cầu | CER | WER | CER cùng tập (5 trang) | WER cùng tập | Thời gian 8 trang |
|---|---|---|---|---|---|---|
| MinerU | 8/8 | **18,50%** | **20,25%** | 28,14% | 30,63% | 23,7 phút |
| Chandra Q4 | 7/8 | 33,72% | 30,42% | **21,44%** | **22,24%** | 32,1 phút |
| PaddleOCR | 8/8 | 56,88% | 91,99% | 61,33% | 89,66% | 6,3 phút |
| Vintern | 6/8 | 94,40% | 109,51% | 126,41% | 143,90% | 17,7 phút |

"Cùng tập" là 5 trang mà cả bốn engine đều có output chấm được, để so công bằng. CER/WER tính micro-average, có thể
vượt 100% khi engine sinh thêm chữ không có trong ground truth.

CER theo từng trang:

| Trang | MinerU | PaddleOCR | Vintern | Chandra Q4 |
|---|---|---|---|---|
| SGK, ảnh chụp (textbook 42) | 21,5% | 60,9% | 65,0% | 38,9% |
| SGK, bản số (textbook 41) | 3,3% | 30,0% | 14,0% | bị cắt |
| Bài báo, ảnh chụp (paper 21) | 8,1% | 67,6% | bị cắt | 26,7% |
| Bài báo, bản số (paper 19) | 23,6% | 58,5% | 54,4% | 5,8% |
| Đề thi, ảnh chụp (exam 0) | 34,8% | 67,0% | 399,7% | 0,8% |
| Slide, bản số (slide 11) | 2,2% | 35,7% | 15,7% | 0,9% |
| Slide, ảnh chụp (slide 10) | 77,2% | 90,3% | 67,6% | 129,0% |
| Slide, bản số (slide 9) | 37,8% | 64,0% | bị cắt | 204,8% |

## Lỗi dấu tiếng Việt

Chạy `python -m ai.evaluation.vietnamese` trên bản chấm gộp (`text8-vision-cpu-v1/vietnamese/`). "CER bỏ dấu" xóa mọi
dấu rồi chấm lại; "Lỗi dấu" là tỉ lệ ký tự có dấu, đã đọc đúng chữ cái gốc, nhưng sai dấu.

| Engine | CER | CER bỏ dấu | Lỗi dấu | Dấu thanh | Dấu mũ/móc/đ | Mất hết dấu |
|---|---|---|---|---|---|---|
| Chandra Q4 | 33,7% | 33,3% | **2,0%** | 1,6% | 1,1% | 0,4% |
| MinerU | 18,5% | 17,5% | 5,7% | 3,7% | 2,8% | 0,7% |
| Vintern | 94,4% | 91,7% | 10,3% | 9,1% | 5,8% | 1,2% |
| PaddleOCR | 56,9% | 47,9% | **98,2%** | 71,4% | 61,5% | 85,6% |
| PaddleOCR PP-OCRv5 mobile | 55,0% | 47,7% | 79,9% | 41,9% | 59,8% | 53,2% |

Trên 5 trang chung, lỗi dấu: Chandra 2,8%, MinerU 7,1%, Vintern 14,9%, PaddleOCR 97,7%.

- **PaddleOCR gần như không đọc được dấu**: 85,6% chữ có dấu bị trả về không dấu. Đây là lý do WER của nó gần 90%
  dù CER bỏ dấu chỉ 47,9%. Đã thử PP-OCRv5 (mobile det + `latin_PP-OCRv5_mobile_rec`, lượt `text8-paddle-v5-mobile-v1`): 8/8 trang, CER 55,0%, WER 86,7%; mất hết dấu giảm từ 85,6% xuống 53,2% nhưng lỗi dấu vẫn 79,9%. PaddleOCR vẫn yếu dấu ở cả hai phiên bản.
- **Với MinerU, Chandra và Vintern, dấu không phải nguồn lỗi chính**: CER bỏ dấu gần bằng CER, nghĩa là lỗi chủ yếu
  nằm ở chữ thiếu, thừa hoặc sai thứ tự, không phải ở dấu.
- **Chandra đọc dấu tốt nhất** (2,0%), MinerU sai dấu nhiều hơn ở ảnh chụp (slide 14,3%, đề thi 11,5%).

## Đọc kết quả

- **MinerU ổn định nhất**: đủ 8/8 trang, CER tổng thấp nhất, nhanh hơn hai model thị giác trên CPU.
- **Chandra chính xác nhất khi trang là văn bản**: đề thi 0,8%, slide 0,9%, bài báo số 5,8%. Hai điểm yếu:
  (1) trên slide có hình, Chandra viết thêm **mô tả hình bằng tiếng Anh** ("The diagram illustrates…") mà ground truth
  không có, nên CER vượt 100%; (2) trang SGK 41 sinh quá 4096 token và bị cắt.
- **PaddleOCR nhanh nhất nhưng kém nhất** về chữ: WER gần 90% do tách từ và dấu tiếng Việt sai nhiều.
- **Vintern-1B không dùng được cho cả trang A4 trên CPU**: ở đề thi nó lặp một câu vô nghĩa (CER 400%), hai trang
  chạm giới hạn 2048 token. Chỉ tốt trên trang ít chữ (slide 11, SGK số 41).

## Giới hạn

- 8 trang, ground truth chưa duyệt độc lập: đủ để thấy xu hướng, chưa đủ để kết luận thứ hạng.
- Chandra là bản Q4 cộng đồng trên CPU, không phải checkpoint BF16 gốc; Vintern bị giới hạn 2048 token và 2 tile.
- Mô tả hình của Chandra được tính là lỗi chèn theo đúng quy ước chấm đã khóa trước khi chạy. Không chấm lại sau
  khi xem kết quả; nếu muốn bỏ khối mô tả hình, phải đổi quy ước thành phiên bản mới và chấm lại tất cả engine.
- MinerU/PaddleOCR chạy ngày 12/12, Vintern/Chandra ngày 14/12, cùng manifest và lock.
