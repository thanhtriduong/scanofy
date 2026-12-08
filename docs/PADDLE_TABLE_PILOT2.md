# PaddleOCR table pipeline CPU — 09/12/2026

Đã bổ sung variant thử nghiệm **`paddleocr_table_v1`** và chạy thật trên cùng hai
PDF của reference bảng. Variant này dùng model phát hiện bảng và cấu trúc ô,
khác adapter PaddleOCR đọc dòng hiện tại; không tự đổi router/API hoặc default OCR.

## Model và môi trường

Pipeline PaddleX `table_recognition`, layout detection → SLANet Plus → ghép text
OCR từ detector/recognizer tiếng Việt có sẵn. Nguồn:
[PicoDet layout](https://huggingface.co/PaddlePaddle/PicoDet_layout_1x_table),
[SLANet Plus](https://huggingface.co/PaddlePaddle/SLANet_plus),
[tài liệu PaddleX 3.3](https://paddlepaddle.github.io/PaddleX/3.3/en/pipeline_usage/tutorials/ocr_pipelines/table_recognition.html).
Đã đối chiếu API/config với mã PaddleX **3.3.13** và PaddleOCR **3.3.2** đang cài.

| Vai trò | Model | Nguồn |
| --- | --- | --- |
| Tìm vùng bảng | PicoDet_layout_1x_table | Revision `a85fc8c201fff0db451cde0d6664976fcc05f8ac` |
| Cấu trúc ô | SLANet_plus | Revision `bae6e5f8c3c4e7da0c0b7639fdf3228fe76184e2` |
| Tìm chữ | PP-OCRv3_mobile_det | Cache local đã có |
| Đọc chữ | latin_PP-OCRv3_mobile_rec | Cache local tiếng Việt đã có |

Hai model mới có tổng **15.656.018 bytes** inference files, dưới budget 25 MB;
pin revision, kiểm tra size và LFS SHA-256 weights, lưu dưới
`be/storage/model_cache/paddleocr/table_models/` trên ổ D. Manifest đủ bốn model
và từng file hash ở `ai/evaluation_runs/paddle-table-models-v1/models.json`.
Worker kiểm tra toàn bộ file trước khi khởi tạo; không dùng model_dir rỗng để
PaddleX tự tải model mặc định.

Thiếu `premailer`/`scikit-learn` của extra OCR, đã bổ sung cùng 9 dependency mới.
**200 package có sẵn giữ nguyên phiên bản**, kiểm tra theo snapshot constraints.
Các phiên bản bổ sung được chốt trong `be/requirements-paddleocr-tables.txt`.
Worker cần CPU Torch hiện có của dự án và nạp Torch trước Paddle để tránh xung
đột DLL Windows. Không nâng/hạ PaddleOCR, PaddlePaddle, PaddleX, Torch hay NumPy.

## Run và kết quả

Plan/artifact giữ riêng các lần khởi tạo:

- `paddle-table-pilot2-v1`: lỗi thứ tự nạp DLL Torch/Paddle, chưa inference.
- `paddle-table-pilot2-v2`: lỗi dependency extra OCR thiếu, chưa inference.
- **`paddle-table-pilot2-v3`**: hai trial inference thành công. Không chỉnh
  model, threshold hoặc GT theo score; chỉ sửa khởi tạo/môi trường.

Plan tương ứng ở `ai/experiments/`, artifact ở `ai/evaluation_runs/`. Run v3
CPU PaddlePaddle **3.2.2**, 4 threads, run mode paddle/MKLDNN off, render **144 DPI**,
không deskew/orientation/unwarping; xử lý full page, không crop vùng từ GT.
Layout detector tự tìm bảng, cấu trúc và `pred_html` được giữ trong raw output.

| Vùng bảng | Trả về / yêu cầu | Structure F1 | Cell CER | Cell WER |
| --- | ---: | ---: | ---: | ---: |
| textbook 45 | 1/1, đúng 50 ô | 1.0000 | 22.82% | 50.00% |
| exam 1 header | 0/1, layout boxes rỗng | 0.0000 | 100.00% | 100.00% |
| Micro cả hai bảng | 1/2 | **0.9804** | **54.55%** | **65.35%** |

Header bị bỏ sót được chấm đầy đủ: xóa 208 ký tự GT và mất 2 ô, không loại khỏi
denominator. Tổng 276 character edits / 506 chars, 83 word edits / 127 words.
Bốn ô trống ở bảng đếm số giữ đúng. F1 micro theo số ô nên bảng 50 ô chiếm nhiều
trọng số hơn header 2 ô; phải đọc cùng coverage **1/2 bảng**.

Wall trial quan sát 32.31 s và 18.36 s, gồm khởi tạo pipeline/model, tổng 50.67 s.
Không phải benchmark latency chuẩn hóa với MinerU/Vintern vì pipeline, render,
token budget và coverage khác nhau. Chưa có ô gộp thật trong hai reference này.

## Import, báo cáo bốn engine và kiểm chứng

CLI `import-paddle-tables` chỉ nhận `scanofy.paddle-table.v1`, source SHA và
native `table_res_list[].pred_html`. Không có bảng là detection miss; có nhiều
candidate chưa đăng ký hoặc HTML không hợp lệ là unsupported_structure, không
bỏ bớt hoặc dựng grid từ dòng OCR. Converter HTML/spans dùng chung với MinerU.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-paddle-tables --reference ai/datasets/table-reference-pilot2-v1.json --raw-output ai/evaluation_runs/paddle-table-pilot2-v3/trials/vi_textbook_45_digital/artifacts/raw_output.json ai/evaluation_runs/paddle-table-pilot2-v3/trials/vi_exampaper_1_digital/artifacts/raw_output.json --output ai/evaluation_runs/paddle-table-reimport-v1
```

Report ghép ở `paddle-table-pilot2-v3/combined-v1/comparison/`:

| Engine | Trạng thái | Điểm bảng |
| --- | --- | --- |
| MinerU | completed 2/2 bảng | F1 1.0000, CER 23.52% |
| PaddleOCR table v1 | completed, trả 1/2 bảng | F1 0.9804, CER 54.55% |
| Vintern default CPU512 | đã chạy thật, một output thiếu grid và một truncation | N/A |
| Chandra | unavailable, người dùng xác nhận chưa chuẩn bị | N/A |

**3/4 engine đã inference, 2/4 scored**; chưa benchmark đủ bốn hoặc gold pilot.
Người dùng xác nhận chưa có Chandra; config không có endpoint, môi trường dự án
không có package Chandra/vLLM. Audit chỉ kiểm tra config/cache dự án và cache mặc
định, không tuyên bố đã quét toàn bộ ổ D. Không tải checkpoint Chandra trong batch.

Source copies/reference/models được kiểm tra hash sau chạy, raw giữ nguyên.
Chấm lại ở `combined-rescore-v1/` cho report JSON giống từng byte. Baseline engine
trước không bị ghi đè, dùng bản copy prediction gắn hash khi ghép ledger.
**283 backend tests qua**, gồm preflight local weights, importer/CLI Paddle,
thiếu metadata, miss bảng, không tạo ô từ chữ và regression các engine/viewer API.
API live để người dùng chạy không bị khởi động lại; worker không ghi DB.

Tiếp theo cần chuẩn bị model/runtime Chandra phù hợp trước khi có thể inference
engine thứ tư. GT vẫn assistant visual, human review pending; không dùng hai
bảng này để tuyên bố xếp hạng chung hoặc hiệu chỉnh quality gate.
