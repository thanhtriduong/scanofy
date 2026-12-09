# Textbook 43 — lượt CPU bốn engine (09/12/2026)

Đây là baseline v1. Sau lượt này, `TABLE_SERIALIZATION.md` ghi rescore saved raw
bằng serializer mới: 2/4 scored, không chạy lại model; số liệu v1 bên dưới giữ
nguyên để đối chiếu.

Đã chạy một lần mỗi engine trên cùng PDF nguyên trang, không cắt theo GT,
không thay prompt/token rồi chọn kết quả tốt nhất. Có 4 lượt inference:
3 hoàn tất, Chandra bị từ chối vì response bị cắt. **1/4 engine có điểm bảng**
trên toàn phạm vi ba bảng; đây chưa phải benchmark chính thức hoặc ranking.

| Engine/variant | Kết quả native | Trạng thái chấm | F1 cấu trúc | Cell CER |
| --- | --- | --- | ---: | ---: |
| MinerU 4.2.3 CPU | Đủ 3 vùng bảng; bảng đầu có `<img>` trong ô | Chưa hỗ trợ serialization ảnh trong importer | N/A | N/A |
| PaddleOCR table v1 CPU | 1/3 bảng; bỏ sót hai bảng borderless | Chấm đủ phạm vi, tính bảng thiếu | 0.2581 | 80.32% |
| Vintern pinned CPU512 | Một bảng Markdown 6×6, có chuỗi mnemonic lặp; response stop | Chưa có serializer/đăng ký vùng Markdown trong lượt này | N/A | N/A |
| Chandra OCR 2 Q4_K_M CPU | Sinh 2.048 token; finish_reason=length | Failed / truncated_response | N/A | N/A |

N/A là chưa có điểm. Với MinerU/Vintern, giới hạn nằm ở công cụ chuyển đổi và
đăng ký output hiện tại; không kết luận model không có bảng hoặc chấm thành 0.
Riêng Vintern thực sự có Markdown grid, khác output không grid ở scope hai
bảng trước. Không dựng grid từ GT hoặc chấm response partial của Chandra.

## Phạm vi và kết quả PaddleOCR

Reference `ai/datasets/table-reference-textbook43-v1.json`, SHA-256
`619d60104117c86f62d7f73e633e75c80f10aa446c95fda4d9542a6375b3fa00`.
Nguồn `vi_textbook_43_digital`, PDF SHA-256
`8a06fbf5145e6387a6bac4665c4a0144231b6054c94112fe22f7f5d5a42ed54c`.
Assistant visual review, human review pending.

Metric `table-grid.v2`: 81 GT anchor, 56 text/4 blank/21 graphic. Nội dung
21 ô graphic chưa chấm, vẫn tính cấu trúc. Không chấm heading, prose, footer,
không coi cell CER là CER toàn trang hoặc điểm nhận dạng hình/dấu vẽ.

PaddleOCR trả 12 ô ở vùng bảng minh họa phía trên. Bbox layout native là
`[375.0426, 309.5978, 2220.1362, 1364.6497]` trong raster 2503×3253; cell boxes
phủ bốn hàng vùng này. Đăng ký vùng dựa trên nguồn/native coordinates, không
chọn theo điểm. Hai bảng còn lại được khai báo thiếu trước khi chấm.

- Cấu trúc: 12 tuple khớp / 81 reference / 12 prediction, F1 = 24/93.
- Toàn scope: 253 character edits / 315 ký tự = CER 80.32%; WER 96/98 = 97.96%.
- Bảng đầu: 18 edits / 80 ký tự = CER 22.50%.
- Hai bảng thiếu: lần lượt 158/158 và 77/77 ký tự bị deletion.
- 4 lỗi ô trống do các anchor tương ứng trong hai bảng thiếu; 6 anchor
  prediction thuộc vùng graphic bị loại khỏi text scoring, giữ F1 cấu trúc.

## Cấu hình và thời gian

Giữ cấu hình đã dùng trước: MinerU auto/CPU; PaddleOCR PicoDet + SLANet Plus,
144 DPI, 4 threads, không deskew/orientation/unwarping; Vintern revision
`ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`, 4 threads/2 patches/cap512,
192 DPI/ocr_v1; Chandra Q4 pinned GGUF/runtime, 4 threads/context8192,
request/image budget 2048, 192 DPI/reasoning off. Chandra không được coi tương
đương checkpoint BF16/FP32 gốc. Các plan ghim hash cấu hình/nguồn ở
`ai/experiments/*table-textbook43-v1.json`.

Wall time từng worker: MinerU **203.69 s**, PaddleOCR **29.43 s**, Vintern
**63.34 s**, Chandra **328.87 s**. Service readiness ở ngoài thời gian trial;
đây không phải phép đo tốc độ đã kiểm soát cold/warm start giữa engine.
Vintern stop ở 366 token; Chandra length ở 2.048 token, diagnostic giữ 3.260
ký tự để phân tích, không xuất thành prediction hoàn chỉnh.

## Artifact và xác minh

- Báo cáo đủ bốn hàng: `ai/evaluation_runs/textbook43-four-engine-v1/final-v1/`.
- Trial/raw/native HTML riêng tại các thư mục `*-table-textbook43-v1/`.
- Registration nguồn/raw/reference: hai file
  `ai/experiments/{mineru,paddle}-table-textbook43-v1-registration-v1.json`.
- Summary theo dõi trong Git:
  `ai/experiments/table-four-engine-textbook43-v1-results.json`.
- Chấm lại cùng dữ liệu cho JSON giống từng byte; bốn bản input khớp PDF nguồn.
  Reference, policy cũ và hai file báo cáo hai bảng cũ giữ nguyên hash.
  Service Vintern/Chandra tạo riêng đã dừng, health không còn phản hồi.

Không sửa `.env`, cấu hình mặc định, app DB hoặc tài liệu người dùng. Không đổi
metric/importer trong lúc chạy để lấy thêm điểm; backend vẫn ở baseline
346 tests đã qua từ commit `b72e3fb`. Lượt này xác minh artifact và rescore,
không có thay đổi code ứng dụng cần regression mới.

## Bước tiếp theo

1. Chốt serialization ô ảnh và Markdown bằng phiên bản riêng, kiểm chứng parser
   rồi chấm lại **saved raw**; giữ baseline này. Cần đăng ký vùng rõ ràng cho
   Markdown, không tự dựng từ GT. Đây là việc hoàn thiện công cụ chấm trước.
2. Nếu thử budget Chandra lớn hơn, khai báo variant/run mới trước khi chạy;
   không dùng response dở dang hoặc sửa kết quả cũ. Chưa mở thử nghiệm này.
3. Tiếp tục GT/công thức và duyệt độc lập. Bộ GT toàn trang vẫn 8 smoke,
   10 structured, 2 reference pending; chưa dùng lượt này để hiệu chỉnh gate.
