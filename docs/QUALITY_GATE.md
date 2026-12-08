# Quality gate v1

Áp dụng sau normalize, trước publish. Đây là heuristic kiểm tra bằng chứng và
đánh dấu review; không phải CER/WER hay điểm độ chính xác OCR.

## Quyết định

| Kết quả | Quy tắc | Hành vi |
| --- | --- | --- |
| `reject` | Tập số trang khác PDF gốc hoặc ảnh không có đúng trang 1 | Giữ raw, không publish |
| `reject` | Trang có `has_useful_text=true` nhưng normalized text rỗng; DOCX có text nhưng output rỗng | Giữ raw, không publish |
| `reject` | Tỷ lệ block text PaddleOCR có confidence dưới ngưỡng đạt/vượt giới hạn | Giữ raw, không publish |
| `review` | Thiếu bbox, block type unknown, engine yêu cầu review hoặc một số block Paddle confidence thấp | Publish, gắn `needs_review` và lý do |
| `review` | Không thấy text trên scan/ảnh chưa xác định trắng | Publish kèm issue cấp trang; không kết luận OCR lỗi |
| `review` | Text trang fallback khác primary đã bị gate từ chối | Publish fallback kèm cờ bất đồng |
| `accept` | Không có issue/review theo các quy tắc trên | Publish, không khẳng định OCR chính xác |

Trang PDF profiler đo được không text/không image được phép rỗng. Text kiểm tra
lấy từ block theo reading order, hoặc `page.raw_text` nếu block không có text.
Không phát hiện đầy đủ OCR thiếu một phần, sai dấu, sai bảng/công thức hay hallucination.

## Ngưỡng PaddleOCR

```env
OCR_PADDLE_MIN_CONFIDENCE=0.5
OCR_PADDLE_MAX_LOW_CONFIDENCE_RATIO=0.5
```

Ví dụ: ít nhất một nửa các block text có confidence được đo dưới 0.5 → reject.
Block đúng 0.5 không bị xem là thấp. Chỉ tính block text có confidence; không
dùng average confidence và không so thang điểm giữa engine. Vintern/Chandra thiếu
confidence vẫn giữ null; thiếu geometry chỉ yêu cầu review.

Đây là **ngưỡng ban đầu chưa hiệu chỉnh trên pilot**, có thể từ chối nhầm. Đặt
`OCR_PADDLE_MIN_CONFIDENCE=0` để tắt điều kiện confidence; kiểm tra trang/text và
review geometry vẫn hoạt động. Restart backend sau khi đổi cấu hình. Không tự
chạy lại tài liệu cũ hoặc thay quyết định đã lưu khi chỉ xem preview.

## Fallback và lịch sử

Gate reject được ghi thành attempt `failed` với thông báo gồm các mã lỗi. Nếu
người dùng đã chọn `fallback_engine`, thử engine đó một lần; tối đa hai engine
khác nhau. Không tự chọn Vintern theo chất lượng khi chưa khai báo fallback.
Kết quả `review` được publish luôn, không gọi model khác chỉ vì thiếu bbox.

Nếu cả hai bị reject/lỗi, document/job `failed`, giữ `published_output_id` và
snapshot cũ; lần đầu chưa có snapshot thì không publish raw bị từ chối. File gốc
vẫn đọc được. Bất đồng chỉ được so khi fallback thật sự chạy sau quality reject,
theo text từng trang (Unicode NFC, gộp khoảng trắng); không so bbox/block từng cặp,
không ensemble, không tự chọn engine đúng hơn.

Report `quality-v1` lưu ở:

- `ocr_output.raw_output._scanofy.quality_gate`: quyết định, issues, thresholds,
  counts, review theo page/order và `compared_output_id` nếu đã đối chiếu fallback.
- `job.attempts[].quality_gate`: audit từng attempt qua API lịch sử.
- `document.router_decision.quality_gate`: report của snapshot đang publish.
- `block.raw_json._scanofy_quality.review_reasons`: lý do ở block đã lưu.
- Preview API: `needs_review` và `review_reasons` trên mỗi block; issue cấp trang
  nằm trong report của document.

Preview/renormalize giữ cờ từ report đã lưu, kể cả sau khi đổi ngưỡng. Renormalize
không được publish output trước đó đã bị gate reject. Output cũ chưa có report
sẽ được đánh giá khi renormalize; `--reprofile` đánh giá lại theo profile mới.
Không cần migration database hoặc thay schema chuẩn dùng chung.

Regression: `be/tests/test_quality_gate.py` bao gồm fallback hữu hạn, giữ snapshot
cũ, threshold boundaries, unknown confidence, trang trắng, số trang sai, bất đồng,
preview/job history và renormalize. Không thay thế benchmark với model thật.
