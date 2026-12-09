# Serialization bảng và chấm lại saved raw — 09/12/2026

Đã bổ sung hai cách chuyển đổi có tên phiên bản riêng. Đây là thay đổi công cụ
chấm, không phải đổi model hoặc cải thiện OCR bằng một lượt inference mới.
Mặc định `plain-html-v1` và các report cũ giữ nguyên; metric vẫn `table-grid.v2`.

## Ô ảnh: html-image-cells-v1

Opt-in bằng `--serialization html-image-cells-v1`, bắt buộc có registration.
Giữ toàn bộ hàng/cột/span/chữ native; mỗi `<img>` trong ô thêm một ký tự đối
tượng U+FFFC vào text. `cell_images` ở cấp bảng giữ `row`, `column`, `src`,
`alt` của từng ảnh. Alt text/tên file không được dùng như chữ OCR. Không mở,
tải hoặc OCR ảnh tham chiếu, kể cả src là URL. Không dựng nội dung từ GT.

Ảnh không bị biến thành ô trống. Nếu anchor thuộc vùng graphic của reference,
text của nó bị loại theo policy v2 đã có; cấu trúc vẫn chấm. Nếu ảnh nằm tại
anchor text/blank, U+FFFC vẫn tham gia edit distance và blank errors. Vì vậy
prediction không thể tự dùng ảnh để giấu lỗi ở ô chữ. Mixed text + image giữ
nguyên thứ tự chữ/ký tự đối tượng. Nội dung hình chưa được chấm đúng/sai.

Image ngoài cell, span/ragged grid sai, ảnh có attribute trùng/quá dài, nội dung
SVG/math/sup/sub vẫn bị từ chối. Có giới hạn HTML 2 MB, 10.000 image/table và
giới hạn ô/grid cũ. Prediction variant thêm `_image_cells_v1`, tách khỏi bản
chuyển đổi plain HTML ban đầu.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-mineru-tables --reference ai/datasets/table-reference-textbook43-v1.json --raw-output ai/evaluation_runs/mineru-table-textbook43-v1/trials/vi_textbook_43_digital/mineru/raw_output.json --registration ai/experiments/mineru-table-textbook43-v1-registration-v1.json --serialization html-image-cells-v1 --output ai/evaluation_runs/mineru-image-candidate-v1
```

## Markdown: markdown-pipe-literal-v1

Lệnh mới `import-vintern-tables` nhận raw `scanofy.vision.v1`/Vintern pinned
revision/model alias, captured source fingerprint và registration bắt buộc.
Giữ header thành một hàng, bỏ duy nhất hàng phân cách `---/:---/---:`.
Giữ ô trống, dấu tiếng Việt, chữ lặp, thứ tự và số hàng/cột native; span đều 1.

V1 này chỉ hỗ trợ hàng có pipe đầu/cuối rõ ràng và số cột bằng nhau. Giải escape
`\|` và `\\`; nội dung khác được giữ dạng literal, không phải Markdown renderer
đầy đủ. Không sửa chữ hoặc xóa câu lặp. Inline code/HTML, bảng trong code fence,
bảng ragged, nhiều separator dính nhau hoặc pipe syntax không có viền bị từ
chối. Không lấy bullet/prose làm ô; không đoán colspan từ khoảng trắng.
Tối đa 100 bảng/trang, 200 hàng/cột, 10.000 ô và 4.096 ký tự/ô.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-vintern-tables --reference path/to/reference.json --raw-output path/to/raw_output.json --registration path/to/registration.json --output ai/evaluation_runs/vintern-markdown-candidate-v1
```

Parser đọc được grid chưa có nghĩa ghép được vùng nguồn. Registration vẫn phải
đủ native tables, bảng thiếu/thừa và hash, theo `TABLE_REGISTRATION.md`.
Không tự gán một grid mơ hồ cho bảng có điểm tốt nhất hoặc gọi nó là bảng thừa
để né việc ghép. CLI được kiểm chứng với fixture có danh tính vùng rõ ràng.

## Chấm lại textbook 43: hai engine có điểm

Plan khóa trước chấm:
`ai/experiments/table-four-engine-textbook43-serialization-v2.json`.
Không gọi model mới; dùng đúng raw của lượt bốn engine, giữ registration MinerU
đã khóa ở v1. Reference/metric/policy không đổi.

| Engine | Kết quả scope 3 bảng | F1 cấu trúc | Cell CER |
| --- | --- | ---: | ---: |
| MinerU / image-cells-v1 | 3/3 bảng, chấm được sau chuyển đổi ô ảnh | 0.9816 | 7.94% |
| PaddleOCR table v1 | Giữ nguyên 1/3 bảng và điểm cũ, tính hai bảng thiếu | 0.2581 | 80.32% |
| Vintern / Markdown | Đọc được grid 6×6; chưa ghép chắc chắn với một vùng nguồn | N/A | N/A |
| Chandra Q4 | Giữ failed/truncated_response ở cap2048 | N/A | N/A |

MinerU khớp 80 tuple / 81 GT / 82 prediction. Bảng giữa giữ header native bốn
ô, trong khi GT khai báo `Ghi nhớ` gộp hai cột theo lưới logic; không sửa grid
native. Hai bảng còn lại có cấu trúc khớp. Text tổng: 25 edits/315 ký tự =
7.94%, 15 word edits/98 từ = 15.31%; không lỗi blank. Riêng ba bảng CER lần
lượt 1.25%, 9.49%, 11.69%. Cả 21 graphic anchor vẫn chưa chấm nội dung;
không gọi đây là CER toàn trang hoặc kết quả nhận dạng dấu vẽ.

Vintern giữ một grid 6×6 gồm nhãn và mnemonic từ nhiều vùng nguồn, có nhiều
chuỗi lặp. Chưa có căn cứ vị trí đủ rõ để đăng ký với một bảng riêng; không
ép ghép dựa vào chữ GT hoặc chạy các cách ghép để chọn điểm. Candidate giữ tại
`ai/evaluation_runs/textbook43-serialization-v2/vintern-unregistered.json`,
`status=pending_region_registration`, `scored=false`. Giới hạn parser đã được
xử lý; việc còn lại ở đây là duyệt/đăng ký vùng nguồn độc lập.

## Xác minh và phần còn lại

- 30 tests mới cho image marker/metadata, blank/text penalties, strict legacy
  behavior, escaped pipe, header/blank/Unicode/repeats, grid sai, provenance,
  incomplete raw, source-bound import và CLI. Toàn backend: **376 tests qua**.
- Chấm lại hai lần cho JSON giống từng byte; hàng PaddleOCR giữ nguyên toàn bộ.
- Replay chế độ plain trên saved output ba engine của hai bảng cũ cũng giữ
  nguyên predictions/điểm; artifact `table-registration-regression-v2`.
- **95 file** raw/partial/report/GT/policy cũ giữ nguyên hash. Không có inference
  mới, không khởi động service, không đổi `.env`, database hoặc reader.
- Báo cáo đủ bốn hàng:
  `ai/evaluation_runs/textbook43-serialization-v2/final-v1/`.
  Summary theo dõi trong Git:
  `ai/experiments/table-four-engine-textbook43-serialization-v2-results.json`.

Hiện 2/4 scored trên scope này; chưa xếp hạng chung hoặc hiệu chỉnh quality gate.
Vintern còn duyệt vùng, Chandra còn một trial bị cắt nếu muốn thử budget mới
thì phải khai báo run riêng. Metric ký hiệu, GT/công thức và duyệt độc lập còn
tiếp tục; toàn bộ GT vẫn 8 smoke/10 structured/2 reference pending.
