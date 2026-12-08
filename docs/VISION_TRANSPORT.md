# VLM transport và diagnostic v1 — 07/12/2026

Cập nhật 09/12: [thí nghiệm chỉ đổi token cap](VINTERN_TOKEN_BUDGET.md) tăng output
chấm được 2/5 → 3/5; hai trang vẫn lặp ở 1024 tokens. Default cap chưa thay đổi.

Áp dụng cho worker Chandra/Vintern. Giữ raw schema `scanofy.vision.v1`, thêm
metadata `vision-transport-v1` và `vision-diagnostic-v1`; không sửa file nguồn,
OCR prompt, token/patch budget hoặc kết quả baseline.

## Giới hạn và encoding

Worker kiểm tra image bytes và **body JSON UTF-8 thực gửi**, gồm base64/prompt.
Không dùng kích thước file PDF upload để suy ra kích thước request ảnh raster.

1. Giữ nguyên PNG raster khi vừa cả hai giới hạn.
2. Nếu vượt, thử JPEG cùng kích thước, quality 95/85/75/60/45, subsampling 0.
3. Nếu vẫn vượt, giảm kích thước giữ aspect ratio theo các bước hữu hạn, không
   xuống dưới minimum long edge đã cấu hình hoặc upscale ảnh nhỏ.
4. Không tìm được encoding vừa budget thì dừng trước POST inference, ghi
   `payload_budget_exceeded`; không tự tăng cap hay retry request quá lớn.

`page-NNNN-transport.json` ghi source raster/hash/dimensions, các lần encode,
file/MIME/quality đã chọn, dimensions/scale_x/scale_y, image hash/bytes và body bytes.
JPEG nằm ở file riêng; PNG nguồn còn nguyên. Không crop/pad/xoay thêm. Tọa độ
normalized theo hai trục giữ nguyên khi resize; Page.width/height vẫn là raster
nguồn. Chandra đã được kiểm chứng geometry bằng HTTP fixture/marker, chưa model
thật. Vintern tiếp tục giữ bbox/confidence null nếu không có dữ liệu.

| Biến môi trường | Mặc định | Ý nghĩa |
| --- | ---: | --- |
| `VISION_MAX_IMAGE_BYTES` | 16,777,216 | Image bytes trước base64 |
| `VISION_MAX_REQUEST_BYTES` | 25,165,824 | Body JSON UTF-8, khớp cap 24 MiB local service |
| `VISION_MIN_IMAGE_LONG_EDGE` | 1024 | Giới hạn dưới khi cần giảm kích thước |
| `VISION_MAX_RESPONSE_BYTES` | 2,097,152 | Response bytes sau HTTP decoding, đọc có giới hạn |
| `VISION_DIAGNOSTIC_TEXT_CHARS` | 16384 | Partial text tối đa được lưu; 0 chỉ giữ metadata |

Các byte budget cần phù hợp endpoint được cấu hình. Deadline được kiểm tra trong
encoding và đọc response; timeout process của adapter vẫn giữ nguyên. Các giới
hạn pixel/page hiện có tiếp tục áp dụng trước bước transport.

## Output cắt hoặc lỗi

`page-NNNN-diagnostic.json` ghi stage/code, HTTP status, requested token budget,
finish reason, usage do service trả, metadata inference được allowlist và thông
tin transport. Khi không accepted, có thêm text length/hash và partial text hữu
hạn. `partial_text_truncated` chỉ nói về giới hạn lưu diagnostic; khác với
`finish_reason=length` của model.

Không lưu Authorization/header, endpoint URL, provider error body hoặc field
không được allowlist vào diagnostic. Partial text được loại literal API key/base
URL đang cấu hình nếu xuất hiện. HTTP non-200 và response quá lớn không được lưu
nguyên body. Không ghi request chứa base64 vào JSON artifact.

`page-NNNN.json` của lượt thành công giữ content đầy đủ và metadata response được
allowlist. `vision.json`/Markdown chỉ được tạo sau khi mọi trang accepted. Một
trang bị cắt/empty/invalid/oversized không được publish thành tài liệu hoàn chỉnh;
snapshot đã publish trước đó vẫn tuân theo cơ chế giữ nguyên hiện có.

Evaluation ghi `failure_diagnostics` với finish/usage/transport/path, không đưa
partial text vào summary metrics. `artifact` trong mỗi entry là đường dẫn tương
đối với thư mục trial: ghép `run_root / record.trial_dir / entry.artifact` để đọc.
Partial vẫn là artifact local, không có CER/WER và không trở thành ground truth.

## Kiểm chứng

**211 backend tests qua**, gồm budget UTF-8/base64 chính xác, PNG nguyên bytes,
JPEG trước resize, pixel marker/normalized geometry, preflight không gọi endpoint
khi không vừa, response limit, redaction/allowlist, metadata-only diagnostic và
multi-page truncation không publish tài liệu dở dang.

Replay chính raster từng lỗi HTTP 413 đã qua decoder của local service. Đã chạy
Vintern thật trên **cả 5 trang** với cùng GT lock/model revision, render 192 DPI,
4 threads, max 2 tiles và cap 512 tokens; run riêng:
`ai/evaluation_runs/diagnostic-vi5-v2-vlm-transport-v1/`.

| Chỉ tiêu | Baseline | Transport v1 |
| --- | ---: | ---: |
| Completed | 2/5 | 2/5 |
| HTTP 413 | 1 | 0 |
| Truncated | 2 | 3 |

Ảnh đề thi giữ kích thước **4096 × 5462**, từ PNG **19,479,068 bytes** thành JPEG
quality 95 **5,696,896 bytes**, body thực **7,596,370 bytes**. Service trả HTTP 200
và inference chạy; lượt đó sau cùng chạm token cap. Lỗi payload đã được tách
khỏi giới hạn generation, chưa có cải thiện về số trang OCR hoàn chỉnh.

Ba diagnostics đều có `finish_reason=length`, `completion_tokens=512`:

| Trang | Partial chars đã lưu | Diagnostic tự cắt text? | Quan sát |
| --- | ---: | --- | --- |
| `vi_textbook_41_digital` | 1492 | Không | Chạm cap, chưa đủ bằng chứng quy toàn bộ lỗi cho thiếu budget |
| `vi_exampaper_0_photo` | 1234 | Không | Có cụm lặp; n-gram 5 từ lặp nhiều nhất 14 lần |
| `vi_slide_9_digital` | 1850 | Không | Sinh giải thích ngoài yêu cầu chép text; có dòng lặp 6 lần, n-gram 5 từ lặp 19 lần |

Các đếm lặp là quan sát chẩn đoán trên partial, chưa phải thuật toán tự sửa hay
reject repetition. Chưa kết luận tăng token sẽ giải quyết những trường hợp này.

Hai prediction completed giống hệt baseline, nên CER/WER trên cùng hai trang
vẫn 48.98%/61.59%. Không dùng điểm này để xếp hạng trên pilot chính thức. Tổng
wall 5 trials mới ~278.95 s, gồm cả lượt trước đây bị HTTP 413 nay thực sự inference;
không suy ra tốc độ được cải thiện từ timing giữa hai run.

Chấm lại từ saved predictions khớp metrics/coverage/cohort; GT/input/policy còn
khớp lock. **195 file baseline giữ nguyên hash**. Service tạm đã dừng, health và
process/module/port đã kiểm tra. Không đổi `.env`, database, source hoặc weights.

## Phần tiếp theo

Tách thí nghiệm tăng token cho thiếu budget khỏi thí nghiệm prompt/detail/
orientation cho sinh giải thích hoặc lặp; khai báo cấu hình và run mới trước khi
chạy. Giữ các failed trials của baseline. Tiếp tục hoàn thiện GT/metric 15 trang
để tiến tới pilot độc lập; transport thành công không phải bằng chứng OCR đúng.
