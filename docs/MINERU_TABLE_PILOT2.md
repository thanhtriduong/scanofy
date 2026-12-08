# MinerU thật trên hai bảng — 09/12/2026

Đã chạy MinerU **4.2.3** trên hai PDF nguồn của reference bảng, bằng CPU và
chấm từ HTML ô thật. **2/2 bảng, 52/52 tuple cấu trúc khớp; cell CER 23.52%.**
Đây là exploratory diagnostic trên hai vùng bảng assistant visual review, chưa
là benchmark độc lập, chưa có kết quả đủ bốn engine.

## Kết quả

| Vùng bảng | Ô GT / prediction | Structure F1 | Cell CER | Cell WER |
| --- | ---: | ---: | ---: | ---: |
| textbook 45, đếm số | 50 / 50 | 1.0000 | 19.46% | 39.77% |
| exam 1, header | 2 / 2 | 1.0000 | 29.33% | 41.03% |
| Tổng micro | 52 / 52 | 1.0000 | 23.52% | 40.16% |

Tổng text: 119 character edits / 506 reference characters, 51 word edits / 127
reference words. Bốn ô trống của bảng đếm số được giữ đúng; không có lỗi ô trống.
Textbook có nhiều từ `muoi` thay `mươi`, `bôn` thay `bốn`. Header có `TIÊU` thay
`TIỂU`, nối các dòng chữ không có dấu cách và rút ngắn dòng chấm điền thông tin.
Đã kiểm tra chuỗi nối dòng tồn tại ngay trong raw HTML, không phải mất separator
khi converter xử lý. Không sửa text hoặc nới quy tắc dấu chấm sau khi xem output.

F1 này đo row/column/span của ô đã ghép ID, không xác nhận bbox pixel, hiểu đúng
tài liệu hoặc text chính xác. Chỉ hai bảng đơn giản, không có ô gộp thực tế.

## Inference và provenance

- Plan trước chạy: `ai/experiments/mineru-table-pilot2-v1.json`; cùng hai source
  SHA và reference hash đã khai báo. OCR mode auto, timeout adapter 900 s/trial
  1200 s, mỗi lần một job qua CPU slot; không fallback, không gọi database.
- Torch `2.12.1+cpu`, CUDA build null, cuda unavailable; dùng CLI/runtime đã cài
  và cache có sẵn, offline flags. Không thay `.env`, weights hoặc GT.
- Wall quan sát: 150.60 s và 179.70 s, tổng 330.31 s, gồm worker/CLI/model startup.
  Không phải đo inference thuần hoặc benchmark latency giữa engine.
- Artifact: `ai/evaluation_runs/mineru-table-pilot2-v1/`. Giữ raw JSON, bản copy
  PDF hash khớp, log, trial metadata và plan snapshot. Import ở `imported-v1/`,
  chấm lại ở `rescore-v1/`, kiểm chứng ở `verification.json`.
- Snapshot code trong plan là lúc bắt đầu inference. Converter/CLI được hoàn
  thiện riêng; report lưu hash converter/metric thực dùng. Không có thay đổi
  `be/app` inference trong batch, không coi đây là thí nghiệm so hai variant code.

## Converter và chạy lại không gọi model

`import-mineru-tables` chỉ nhận raw `docvortex.middle` v2.0 với `_scanofy`
ghi engine/source SHA. Mỗi source có một table reference. Một table block được
ghép theo scope đã khai báo; nhiều table blocks cần đăng ký vùng riêng, không
âm thầm bỏ bớt. Không có table block là detection miss; có block nhưng không có
HTML ô hợp lệ là unsupported_structure, không chấm partial.

Giữ rowspan/colspan, ô trống, inline text và xuống dòng rõ trong HTML. Từ chối
lưới hổng/chồng, thẻ đóng sai, bảng lồng, caption text ngoài ô, hình/công thức
sup/sub chưa có quy ước, hoặc nhiều bảng chưa đăng ký. Không dựng lưới từ text.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-mineru-tables --reference ai/datasets/table-reference-pilot2-v1.json --raw-output ai/evaluation_runs/mineru-table-pilot2-v1/trials/vi_textbook_45_digital/mineru/raw_output.json ai/evaluation_runs/mineru-table-pilot2-v1/trials/vi_exampaper_1_digital/mineru/raw_output.json --output ai/evaluation_runs/mineru-table-reimport-v1
```

Chọn output mới, không ghi đè. Lệnh import exit 0 nghĩa MinerU chuyển đổi/chấm
được; báo cáo so sánh vẫn chỉ **1/4** scored. Chạy `compare-tables` trên ledger
này exit 1 vì ba engine còn not_run, report vẫn có đủ bốn hàng.

Raw/source/reference hashes giữ nguyên, chấm lại cho JSON report giống từng byte.
Regression 272 backend tests qua; sau đó thêm kiểm tra entry point CLI, toàn bộ
23 tests converter/importer qua trên cùng mã implementation.
Các tests gồm HTML/entities/multiline, spans, ô trống, thiếu/trùng/sai source, raw
bất biến, structure unsupported không có điểm, CLI và comparison bốn engine.

Tiếp theo: xử lý output thực của Vintern/Chandra theo contract được khai báo và
khả năng table structure của adapter PaddleOCR. Không dùng text hoặc ô GT dựng
prediction; Chandra cần runtime thật. Không xếp hạng bốn engine từ kết quả này.
