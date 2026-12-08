# Vintern CPU thật trên hai trang bảng — 09/12/2026

Đã chạy cùng hai PDF/hash của reference bảng, giữ prompt mặc định `ocr-v1` và
service cap mặc định **512 tokens**. Có evidence model thật cho cả hai lượt,
nhưng **chưa có điểm bảng hợp lệ cho Vintern**; không dựng grid từ GT/text hoặc
chấm partial. Đây là kết quả của cấu hình/pipeline hiện tại, không phải kết luận
mọi cấu hình Vintern đều không nhận bảng.

## Kết quả từng trang

| Trang | Generation | Output quan sát | Điểm bảng |
| --- | --- | --- | --- |
| textbook 45 | stop, 85 tokens, 221 raw chars | Chỉ chép một phần bài tập, lặp heading; không có bảng đếm số hoặc HTML/pipe grid | N/A, thiếu cấu trúc |
| exam 1 | length, 512 tokens | Worker từ chối `truncated_response`; chỉ giữ diagnostic partial | N/A, trial thất bại |

`completed` ở trang đầu chỉ nghĩa response hợp contract; không xác nhận chép
đủ/đúng. Output 85 tokens dưới cap nên tăng cap không tự giải quyết trường hợp
này. Trang thứ hai bị cắt, nhưng batch không mở retry/prompt/token tuning hoặc
coi nới cap là cách sửa chung. Không chấm text toàn trang bằng GT chứa HTML.

Status tổng hợp của Vintern trong ledger hai bảng là `failed` vì có một trial
bị từ chối; `assessment.json` giữ riêng trạng thái từng trang và việc trang đầu
không có cấu trúc. Score=null, không phải điểm 0 hoặc prediction bảng rỗng giả.

## Controls và artifact

- Plan khai báo trước: `ai/experiments/vintern-table-pilot2-v1.json`.
  Same source PDFs/reference SHA với MinerU, không crop/đổi orientation hoặc GT.
- Model revision `ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`, CPU, 4 threads,
  max 2 tiles theo runtime hiện có; service timeout 300 s. Backend request 8192,
  render 192 DPI, worker timeout 900 s, trial 1200 s, CPU job slot 1.
- Service loopback riêng, offline cache, không thay `.env`/weights/database.
  Lưu health revision/device/limits và hash các file service trong plan.
- Run: `ai/evaluation_runs/vintern-table-pilot2-v1/`. Giữ raw response hoàn chỉnh
  trang đầu, partial diagnostic trang sau, input copies, token usage, transport,
  log và `runtime-control.json`. Partial không có `raw_output.json` đã publish.
- Wall trial quan sát 29.03 s và 96.54 s, tổng 125.57 s; không tính nạp service.
  Không so latency với MinerU vì coverage, output và execution path khác nhau.

## Báo cáo đủ bốn engine

`assessed-v1/comparison/` có đủ bốn hàng:

| Engine | Trạng thái trên hai bảng | Có điểm |
| --- | --- | --- |
| MinerU | completed, giữ nguyên prediction cũ | Có: F1 cấu trúc 1.0000, cell CER 23.52% |
| PaddleOCR | not_run structured-table scope | Chưa |
| Vintern | đã chạy thật; aggregate failed, chi tiết thiếu grid/truncation | Chưa |
| Chandra | not_run, chưa có model trial thật | Chưa |

Như vậy **2/4 engine đã chạy thật trên scope này, 1/4 có điểm bảng**, không gọi
là đã hoàn thành benchmark bốn engine. `compare-tables` exit 1 đúng dự kiến.
Readiness/baseline trước được giữ nguyên, không ghi đè.

## Kiểm chứng và tiếp theo

Source copies/reference còn đúng hash; **32 file baseline MinerU không đổi**.
Prediction MinerU được copy nguyên byte vào run ledger mới. Chấm lại ở
`rescore-v1/` cho JSON comparison giống từng byte. Service riêng đã dừng, health
không trả lời và không còn process đúng module/port. `verification.json` giữ
kết quả kiểm tra. Batch chỉ thêm plan/tài liệu và inference artifact, không đổi
mã inference hoặc metric; không chạy lại unit suite không liên quan.

Tiếp theo kiểm tra nhánh nhận cấu trúc bảng của PaddleOCR và runtime Chandra.
Vintern cần một variant xuất cấu trúc được khai báo riêng nếu thử tiếp; chưa tự
đổi prompt/cap mặc định hoặc dùng reference để phân chia lại output thành ô.
