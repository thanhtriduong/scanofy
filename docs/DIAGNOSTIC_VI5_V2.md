# Diagnostic CPU trên 5 trang GT v2 — 07/12/2026

Baseline được giữ nguyên. Đã có [run transport/diagnostic v1](VISION_TRANSPORT.md)
riêng sau khi sửa payload: không còn 413, còn ba truncation với cap 512 tokens.

Đã chạy đủ **20 trials**, gồm MinerU, PaddleOCR deskew off/on và Vintern trên cùng
5 PDF raster lossless. **17 completed, 3 failed**; toàn bộ lỗi thuộc Vintern.
Đây là tập assistant-reviewed exploratory, `formal_pilot_ready=false`, không phải
gold pilot 20 trang hoặc xếp hạng tổng quát giữa các engine.

## Input và cấu hình đã giữ cố định

- Manifest: `ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v2-text-smoke.json`.
- Policy `scanofy-ocr-scoring-v1`; lock SHA-256
  `729dd9ecba8979fcfa72d2fb29cfc094f3037c631e22d40c069543702faa3977`.
- 5 source groups: hai ảnh chụp, ba ảnh trang/slide bản số. PDF wrapper không có
  text layer; kết quả này không đại diện native digital PDF hoặc chữ viết tay.
- Cùng adapter/normalizer hiện có; không fallback, không chỉnh GT/prompt/config
  theo prediction giữa batch, không loại output bị quality gate review/reject.
- Một trial tại một thời điểm qua CPU slot chung. Torch runtime `2.12.1+cpu`,
  CUDA build null, `cuda_available=false`. PaddleOCR dùng bản CPU.
- Vintern CPU float32, revision `ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`,
  4 threads, max 2 tiles (có thể thêm thumbnail), service cap 512 tokens/300 s.
  Backend có requested token budget riêng; giới hạn hiệu lực là cap của service.
- Model/cache đã có; bật offline model loading cho run. Vintern được nạp trước
  trials trong service loopback tạm riêng, không đổi `be/.env`.

## Coverage, điểm trên output chấm được và timing

| Variant | Chấm được / yêu cầu | CER | WER | Wall tổng trials (s) |
| --- | ---: | ---: | ---: | ---: |
| MinerU | 5/5 | 16.71% | 20.87% | 501.39 |
| PaddleOCR deskew off | 5/5 | 47.70% | 92.12% | 127.65 |
| PaddleOCR deskew on | 5/5 | 47.70% | 92.12% | 121.27 |
| Vintern | 2/5 | 48.98% | 61.59% | 223.53 |

Vintern chỉ có denominator từ 2 trang; ba dòng còn lại dùng đủ 5 trang. So sánh
cùng tập dùng hai trang `vi_textbook_42_photo`, `vi_slide_11_digital`:

| Variant | CER cùng 2 trang | WER cùng 2 trang |
| --- | ---: | ---: |
| MinerU | 15.23% | 21.65% |
| PaddleOCR deskew off/on | 52.70% | 89.33% |
| Vintern | 48.98% | 61.59% |

Các số là micro-average; CER/WER bao gồm reading-order và cách transcription theo
policy đã khóa. Hai trang chung quá ít, lại loại khỏi cohort ba trang Vintern lỗi;
không suy ra khả năng trên toàn pilot hoặc chốt ngưỡng quality gate.

Tổng wall trials **973.84 s (~16 phút 14 giây)**. Gồm worker/model local startup,
profile, adapter, normalize và các lần lỗi; không tính nạp Vintern service trước
batch. Caches được giữ. Chưa tách pure inference, peak RAM hoặc warm-up chuẩn hóa;
không xem chênh lệch timing giữa kiến trúc CLI/service là phép đo latency công bằng.

## Ba lỗi Vintern

| Trang | Lỗi | Wall (s) |
| --- | --- | ---: |
| `vi_textbook_41_digital` | `truncated_response`, cấu hình cap 512 tokens | 83.40 |
| `vi_exampaper_0_photo` | HTTP 413 trước inference, ghi `inference_error` | 3.93 |
| `vi_slide_9_digital` | `truncated_response`, cấu hình cap 512 tokens | 71.48 |

Ảnh PNG raster của đề thi có **19,479,068 bytes (~18.58 MiB)**. Riêng base64 đã
~24.77 MiB, vượt request limit 24 MiB; service còn có decoded-image limit 16 MiB.
Không diễn giải HTTP 413 là lỗi đọc chữ hoặc kết luận Vintern xử lý xoay kém trên
trang này, vì model chưa nhận ảnh. Không chấm partial output của hai lượt bị cắt.

Artifact hiện chưa lưu đầy đủ partial response của lượt truncated; chưa đủ bằng
chứng phân biệt thiếu budget với sinh dư/lặp. Tăng token budget đơn thuần chưa
được kiểm chứng là cách khắc phục.

## Deskew và quality gate

Deskew **không áp dụng trên cả 5 trang**: `already_aligned` ở textbook 41/slide
11/slide 9; `insufficient_text_evidence` ở textbook 42/exampaper 0. Hai variant
cho transcript và CER/WER giống nhau. Batch này không đo được hiệu quả của phép
xoay deskew thực sự, không thay kiểm chứng scan nghiêng hoặc perspective correction.
Chênh lệch timing off/on không được coi là tăng tốc có ý nghĩa.

PaddleOCR textbook 41 được quality gate `accept` nhưng CER vẫn **30.03%** với GT
hiện tại. Gate v1 kiểm tra cấu trúc/text nguồn/confidence theo heuristic, không
xác nhận OCR đúng. Confidence và flag không thay thế GT; cần pilot độc lập lớn hơn
để hiệu chỉnh, chưa bật deskew mặc định hoặc đổi ngưỡng dựa trên 5 trang này.

## Artifact, tái lập và kiểm chứng

- Run: `ai/evaluation_runs/diagnostic-vi5-v2/`.
- `report.md`, `summary.json`, `results.jsonl`, `pages.csv`, `attempts.jsonl` và
  từng trial/raw/normalized/artifact nằm riêng trong run.
- `runtime-control.json` ghi model revision, effective service limits, offline
  loading, CPU audit và cleanup service tạm đã xác minh.
- Chấm lại từ `attempts.jsonl` sang `ai/evaluation_runs/diagnostic-vi5-v2-rescore/`:
  metrics, coverage, common cohort và metadata GT giống hệt run gốc.
- Xác nhận cả **20 input copies** khớp hash nguồn; GT/manifest/policy vẫn khớp lock
  sau run. Không sửa source, annotation, `.env` hoặc tài liệu/database ứng dụng.
- Service tạm đã dừng; health không phản hồi và không còn process khớp module/port
  do run tạo. Không dừng service của người dùng.

Runner/rescore exit 1 là kết quả dự kiến vì có failed trials, báo cáo vẫn đầy đủ.
Không chạy lại để chọn điểm đẹp hoặc sửa cấu hình đè lên baseline này.

## Việc tiếp theo

1. Bổ sung budget kích thước ảnh/request ở đường VLM, có encoding/resize được ghi
   nhận, kiểm tra cả image bytes và base64/body trước gửi. Giữ nguồn và geometry
   đúng frame; chạy lại thành variant mới.
2. Lưu finish reason/token usage/partial response hữu hạn khi bị cắt để chẩn đoán,
   rồi đánh giá cấu hình token/patch/prompt được khai báo trước trên cùng GT khóa.
3. Tiếp tục hoàn thiện GT/metric 15 trang còn lại và review độc lập; sau đó mới
   có báo cáo pilot chính thức và căn cứ hiệu chỉnh gate/preprocessing.
