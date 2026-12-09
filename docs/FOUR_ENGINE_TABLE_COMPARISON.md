# So sánh bảng đủ bốn engine — 09/12/2026

Mục tiêu chung gồm **MinerU, PaddleOCR, Vintern và Chandra**, cùng reference và
metric. Đã thêm CLI `compare-tables`, bắt buộc đủ bốn entry duy nhất; thiếu một
engine không được âm thầm biến thành báo cáo so sánh đủ bốn.

## Trạng thái hiện hành

Scope bổ sung **textbook 43 / ba bảng** đã chạy một lượt cả bốn engine và
rescore saved raw với serializer mới: **2/4 scored** (MinerU F1 0.9816/CER 7.94%;
PaddleOCR F1 0.2581/CER 80.32%, gồm hai bảng bỏ sót). Vintern đã đọc được grid
Markdown nhưng vùng ghép còn mơ hồ; Chandra Q4 bị cắt ở 2048 token.
Xem `TABLE_SERIALIZATION.md`; baseline v1 tại `TEXTBOOK43_FOUR_ENGINE_TRIAL.md`.
Đây là scope khác; không thay điểm hoặc xếp hạng chung với hai bảng bên dưới.

## Scope hai bảng gốc và lịch sử

Cập nhật mới nhất: đã cài/verify Chandra Q4 CPU và inference hai trang thành công,
2/2 bảng, F1 1.0000, cell CER 11.46%. Hiện **4/4 engine đã inference trên scope,
3/4 scored**; Vintern chưa có prediction bảng hợp lệ. Chandra là variant Q4 cộng
đồng, không phải checkpoint BF16/FP32 gốc. Report
`ai/evaluation_runs/chandra-q4-table-pilot2-v1/final-v1/`; xem `CHANDRA_TABLE_PILOT2.md`.

Cập nhật mới nhất: PaddleOCR table v1 đã chạy thật, trả 1/2 bảng; F1 micro 0.9804,
cell CER 54.55% gồm bảng bị bỏ sót. Report
`ai/evaluation_runs/paddle-table-pilot2-v3/combined-v1/comparison/` có 3/4 engine
đã inference, 2/4 scored. Chandra unavailable, người dùng xác nhận chưa chuẩn bị.
Xem `PADDLE_TABLE_PILOT2.md`. Các ledger trước giữ nguyên làm lịch sử.

Cập nhật mới nhất: Vintern đã chạy thật trên cùng hai trang nhưng chưa có điểm
bảng (một response không có grid, một truncated). Report mới ở
`ai/evaluation_runs/vintern-table-pilot2-v1/assessed-v1/comparison/`: 2/4 engine
đã chạy trên scope, 1/4 scored. Xem `VINTERN_TABLE_PILOT2.md`.

Cập nhật: đã có run MinerU thật 2/2 bảng, structure F1 1.0000, cell CER 23.52%;
report `ai/evaluation_runs/mineru-table-pilot2-v1/imported-v1/comparison/` có
1/4 scored. Ba engine còn not_run trên scope bảng. Xem `MINERU_TABLE_PILOT2.md`.
Readiness ledger 0/4 bên dưới được giữ nguyên làm lịch sử, không ghi đè.

Reference `ai/datasets/table-reference-pilot2-v1.json` ghép nguyên hai annotation:
bảng textbook 45 (50 ô) và header exam 1 (2 ô). Giữ source/evidence hashes và hash
hai reference thành phần; assistant visual, human review pending, không phải gold
pilot. Source/GT v7 và điểm diagnostic năm trang cũ không đổi.

Ledger `ai/experiments/table-four-engine-readiness-v1.json` ghi **cả bốn not_run**
trên scope hai bảng. Đây là inventory lượt chạy đã ghi nhận, không phải probe
service đang hoạt động hoặc benchmark mới. Báo cáo ở
`ai/evaluation_runs/table-four-engine-readiness-lf-v1/` có 0/4 engine được chấm.
Đây là bản kiểm tra lại sau khi chuẩn hóa LF; giữ nguyên artifact đầu để tra cứu.

| Engine | Phần còn thiếu để chấm bảng thật |
| --- | --- |
| MinerU | Chạy hai source, đăng ký vùng/table ID, chuyển raw cấu trúc ô sang grid đã khai báo |
| PaddleOCR | Adapter hiện chỉ trả text lines/polygons, chưa có cấu trúc ô; không dựng lưới giả để lấy điểm |
| Vintern | Prompt hiện trả Markdown; chưa có output ô được đăng ký và kiểm chứng trên scope này |
| Chandra | Chưa ghi nhận lượt chạy model thật; HTTP fixtures không thay thế evidence inference |

Không kết luận từ bảng này rằng mọi model/phiên bản của engine đều không hỗ trợ
bảng. Đây là giới hạn pipeline hiện có và evidence trên scope hai bảng.

## Chạy báo cáo

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation compare-tables --reference ai/datasets/table-reference-pilot2-v1.json --runs ai/experiments/table-four-engine-readiness-v1.json --output ai/evaluation_runs/table-four-engine-readiness-v1
```

Output hiện đã tồn tại; muốn chạy lại phải chọn thư mục mới. Exit **1** nghĩa chưa
đủ bốn entry completed; report vẫn được tạo. Exit 0 chỉ xác nhận đủ evidence được
chấm, không xác nhận chất lượng tốt hoặc GT đã được duyệt độc lập.

Ledger version `scanofy.table-runs.v1` yêu cầu `run_kind=synthetic|recorded`,
`reference_sha256` và `engines`. Entry chưa có điểm gồm `engine`, `status`,
`reason`; status là `not_run`, `unavailable`, `unsupported_structure`, `failed`
hoặc `timeout`. Không được kèm predictions vào entry này để chấm partial.

Entry completed cần `predictions_file` tương đối trong thư mục chứa ledger hoặc
bên dưới, `predictions_sha256`, `source_bindings` map document ID → source SHA.
Prediction theo contract `scanofy.table-predictions.v1` còn phải khai báo `engine`
khớp entry. Khi chạy thật, lưu ledger cùng artifact/prediction trong thư mục run
mới; không ghi đè readiness ledger hoặc baseline.

Mọi engine completed đều bị chấm đủ reference tables, gồm bảng thiếu/thừa.
Completed với `tables=[]` là kết quả không nhận ra bảng và bị phạt; engine lỗi
runtime hoặc chỉ có chữ nhưng không có grid là trạng thái khác, **score=null**.
Markdown ghi N/A, không biến thành điểm 0. Lý do chi tiết lưu trong JSON.

## Kiểm chứng và phần tiếp theo

17 tests comparison và 16 tests metric qua; regression toàn bộ **250 backend
tests qua**. Bao gồm đủ bốn engine, năm trạng thái không có điểm, bảng không được
nhận ra, thiếu/trùng engine, sai hash input/reference/prediction, sai engine/path,
không ghi đè và CLI exit khi chưa đủ bốn. Fixtures bốn engine đều ghi synthetic;
không gọi model, database hoặc endpoint.

JSON reference/ledger được ép LF để SHA ổn định sau checkout. Report lưu thêm
hash mã comparison, table metric và text metric. Không đổi scoring policy/lock
v1 cũ hoặc cấu hình model. Tiếp theo là adapter output cấu trúc thật và matching
vùng; sau đó inference trên cùng source. Chandra cần runtime thật trước khi có
điểm, engine thiếu cấu trúc phải báo rõ thay vì được cho lưới từ GT.
