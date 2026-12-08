# Chấm bảng theo lưới ô v1 — 09/12/2026

Đã có `compare-tables` để báo cáo đủ MinerU, PaddleOCR, Vintern và Chandra,
phân biệt lỗi runtime/thiếu cấu trúc với điểm 0. Scope hai bảng chưa chạy model;
xem `FOUR_ENGINE_TABLE_COMPARISON.md`.

Đã có CLI `score-tables` để chấm **cấu trúc ô và chữ trong ô riêng biệt**, không
so HTML với plain text. Đây là metric nội bộ `scanofy.table-grid.v1`, không phải
TEDS, metric phát hiện bảng hoặc benchmark ba engine đã chạy.

## Contract

Reference JSON: `version=scanofy.table-reference.v1`, `review_status`
(`assistant_visual` hoặc `independently_verified`), `human_review` (`pending`
hoặc `complete`) và `tables`.

Mỗi bảng khai báo `document_id`, `page_number` bắt đầu từ 1, `table_id`, `rows`,
`columns`, `cells`. Reference còn có `source_file/source_sha256` và
`evidence_file/evidence_sha256`. File phải nằm trong thư mục reference hoặc bên
dưới, hash được kiểm tra trước khi chấm. Không cần database, network hoặc model.

Mỗi ô có đủ năm trường:

```json
{"row": 0, "column": 0, "rowspan": 1, "colspan": 1, "text": "hai mươi"}
```

Hàng/cột bắt đầu từ 0, gốc trái trên. Lưới phải được phủ kín; không chồng ô,
không thiếu ô, span không vượt biên. Ô trống có `text=""`, không được bỏ đi.
Ô gộp khai báo một anchor và span, không thêm ô phụ bên trong span đó.
Tối đa 100 bảng, mỗi chiều 200, 10.000 vị trí lưới/bảng, 4.096 ký tự/ô.

Prediction JSON: `version=scanofy.table-predictions.v1`, `variant` và `tables`
cùng contract lưới; không cần các trường file/hash nguồn. ID bảng phải được gán
trước theo document/page/table; hiện chưa có ghép bảng tự động theo hình học.
ID không có trong reference bị tính là bảng thừa, không bị bỏ qua.

## Cách tính

- **Cấu trúc:** mỗi ô là tuple `(row, column, rowspan, colspan)` trong bảng đã
  ghép ID. Precision/recall/F1 từ số tuple trùng, tổng ô reference và tổng ô
  prediction. Tổng hợp bằng tổng số ô, không lấy trung bình F1 từng bảng.
  `grid_exact` còn kiểm tra số hàng/cột; metric này không đo khoảng cách pixel.
- **Chữ:** ghép theo anchor `(row, column)`, cố ý không xét span để tách khỏi
  cấu trúc. Tính Levenshtein riêng từng ô rồi cộng tử/mẫu cho CER/WER; NFC/gộp
  whitespace, giữ hoa/thường/dấu/câu. Không nối cả bảng thành chuỗi để cho phép
  chữ ở sai ô khớp bù. Anchor thiếu coi text rỗng, anchor thừa tính insertion.
- **Ô trống:** báo riêng `empty_cell_errors` khi ô trống reference bị mất anchor
  hoặc có text prediction. Blank-only có CER N/A vẫn bị phạt cấu trúc/ô trống.
- Bảng thiếu/thừa vẫn nằm trong điểm. `returned_reference_tables/requested_tables`
  cho biết coverage ID, không xác nhận nội dung hoàn chỉnh. Có bảng vẫn có thể sai
  toàn bộ cấu trúc/text. Lỗi runtime của engine phải giữ riêng, không giả thành
  prediction `tables=[]`; chưa có adapter thực thi engine cho CLI này.

Ví dụ gộp hai ô thành một nhưng chữ tại anchor đầu đúng có thể CER=0 trong khi
structure F1=0 và mất ô trống. Phải đọc các chỉ số cùng nhau, không gọi CER=0 là
bảng hoàn hảo. Không làm fuzzy row alignment hay xét tương đương công thức.

## Reference đã đối chiếu

Reference thứ hai: `ai/datasets/table-reference-exampaper1-v1.json`, header
exam 1 với 1 hàng × 2 ô có đường viền, text nhiều dòng. HTML nguồn 5×2 dùng
căn dòng. Xem `EXAM1_TABLE_REVIEW.md` về convention và kiểm chứng chia sai ô.

`ai/datasets/table-reference-textbook45-v1.json`: bảng đếm số của
`vi_textbook_45_digital`, **10 hàng × 5 cột, 50 ô, 4 ô trống, không ô gộp**.
Đã chép trực tiếp sau khi xem ảnh, không dùng thứ tự đếm số để suy ra chữ hoặc
strip HTML nguồn. Phạm vi chỉ bảng, không gồm bài tập điền dòng và hình minh họa.
Assistant visual review, human review pending. Trang vẫn `needs_structured_metric`
trong GT toàn trang; chưa được tự chuyển thành text-smoke hoặc gold pilot.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation score-tables --reference ai/datasets/table-reference-textbook45-v1.json --predictions path/to/table-predictions.json --output ai/evaluation_runs/table-candidate-v1
```

`table-report.json` lưu điểm từng bảng/tổng hợp, review status, SHA-256 của
reference, predictions và mã metric/text metric. Output đã tồn tại không bị ghi đè.
Exit 0 nghĩa chấm thành công, không phải vượt quality gate. Giữ report cũ khi sửa
reference; mỗi version mới cần kiểm tra nguồn và khai báo trước khi xem prediction.

## Kiểm chứng và giới hạn

16 tests bảng qua: Unicode, mất dấu, chữ sai ô, text tự thêm vào ô trống, ô gộp,
bảng thiếu/thừa, blank-only, span vượt biên, chồng ô, thiếu ô, ID trùng, hash/path,
không ghi đè và CLI. Regression toàn bộ **233 backend tests qua**.

Đã chạy CLI bằng **prediction tổng hợp cố tình làm sai**, variant
`synthetic_damaged_reference`: `20` → `XX` và thêm `999` vào một ô trống.
Kết quả đúng dự kiến: cấu trúc F1=1, 5 character edits, 1 lỗi ô trống. Artifact ở
`ai/evaluation_runs/table-grid-synthetic-check-v1/`. Đây chỉ kiểm chứng công cụ,
không phải kết quả của MinerU, PaddleOCR hoặc Vintern.

Scoring policy v1/GT lock cũ giữ nguyên hash và vẫn ghi bảng chưa triển khai trong
phạm vi policy đó. CLI mới là prototype riêng; chưa thay policy đã khóa hoặc
ghép điểm này vào báo cáo CER toàn trang. Cần mở rộng annotation ô gộp,
adapter output thật và matching trước benchmark structured.
Công thức vẫn chưa có metric riêng. Không dùng output tổng hợp để hiệu chỉnh gate.
