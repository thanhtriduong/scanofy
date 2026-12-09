# Đăng ký nhiều bảng trong native output — 09/12/2026

Ba lệnh `import-mineru-tables`, `import-paddle-tables`, `import-chandra-tables`
đã nhận `--registration` cho nhiều bảng trên cùng nguồn PDF. Không suy ra grid
từ GT hoặc OCR lines. Không có file đăng ký thì scope một bảng cũ vẫn hoạt động;
nhiều bảng vẫn bị từ chối để tránh tự ghép theo thứ tự.

Bổ sung: `import-vintern-tables` cho Markdown literal và opt-in
`--serialization html-image-cells-v1` cho ô ảnh; xem `TABLE_SERIALIZATION.md`.
Các chế độ mới vẫn bắt buộc registration, không tự ghép theo điểm.

## Quy tắc ghép

Đối chiếu vị trí/vùng nguồn với output native và ghi lý do từng cặp. Chỉ ghép
khi danh tính vùng rõ ràng; nếu mơ hồ, giữ trạng thái chưa chấm được và lý do,
không thử các cách ghép rồi chọn điểm cao nhất. Khóa hash registration trước
khi chấm. Đây là đăng ký thủ công có kiểm tra, chưa phải matching hình học tự động.

Mỗi trang trong reference được khai báo đúng một lần. `native_table_index` là
chỉ số 0-based trong danh sách **bảng** trên trang: MinerU theo table blocks,
PaddleOCR theo `table_res_list`, Chandra theo thứ tự `<table>` trong HTML.
Không dùng số ô hoặc chữ GT để tìm bảng. MinerU giữ cả block position/bbox thật
trong observation, không coi native table index là block index.

- Mỗi native table phải xuất hiện đúng một lần, kể cả bảng thừa.
- Mỗi reference table phải được ghép một lần hoặc khai báo thiếu một lần.
- Bảng thừa dùng `reference_table_id=null`, tự nhận ID `native-extra-NNN`;
  không bị bỏ khỏi F1/CER. Không dùng các ID này cho reference trên cùng trang.
- Không ghép một native table với nhiều reference hoặc ngược lại. Grid
  merge/split giữ nguyên từ HTML, không được sửa để khớp GT.
- Chỉ các trang đã đăng ký trong reference nằm trong phạm vi; không tuyên bố
  chấm detection toàn tài liệu. Bảng khác trên chính trang đó vẫn phải khai báo.
- Không có table detection chỉ là bảng thiếu khi native page hoàn chỉnh đã
  trả thành công. Thiếu file/trang/provenance không được giả thành detection miss.
- HTML hỏng, nội dung chưa có serialization (SVG, công thức; ảnh ở chế độ plain)
  hoặc raw
  không hợp lệ khiến engine `unsupported_structure`, không xuất điểm partial.

## File đăng ký

Ví dụ cấu trúc dưới đây dùng fingerprint minh họa, không phải artifact đã chạy:

```json
{
  "version": "scanofy.table-registration.v1",
  "reference_sha256": "<sha256 của reference>",
  "engine": "mineru",
  "evidence_kind": "recorded",
  "review_status": "assistant_visual",
  "human_review": "pending",
  "raw_files": [{
    "raw_sha256": "<sha256 của raw output>",
    "source_sha256": "<sha256 của PDF nguồn>",
    "pages": [{
      "page_number": 1,
      "matches": [
        {"native_table_index": 0, "reference_table_id": "dau-giong-minh-hoa", "notes": "Vùng bảng minh họa phía trên, đã đối chiếu nguồn và native output."},
        {"native_table_index": 1, "reference_table_id": null, "notes": "Vùng native khác, không có bảng reference tương ứng."}
      ],
      "missing_reference_table_ids": ["dau-thi-du-ghi-nho", "viet-tu-dau-giong"]
    }]
  }]
}
```

Fingerprint phải là 64 ký tự hex SHA-256 thật. `evidence_kind` là `recorded`
cho output model thật, `synthetic` cho fixture; nhãn được truyền sang báo cáo.
File nguồn và raw phải khớp provenance adapter, không chỉ tên file. Các nguồn
trong reference phải được cung cấp đủ; một PDF có thể có nhiều bảng/trang nhưng
phải dùng cùng document ID. SHA raw trùng, index/ID trùng, bỏ sót, bool index,
hash/engine sai hoặc registration chứa raw ngoài scope đều bị từ chối.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-mineru-tables --reference ai/datasets/table-reference-textbook43-v1.json --raw-output path/to/raw_output.json --registration path/to/registration.json --output ai/evaluation_runs/textbook43-mineru-import-v1
```

`import-report.json` giữ hash registration/converter/reference/raw, review status,
vị trí native và hash từng chuỗi HTML đã chuyển. `runs.json` giữ provenance
registration và đủ bốn hàng engine; engine khác vẫn `not_run` nếu chưa cung cấp
trial. Có thể tổng hợp các trial vào ledger bốn engine bằng contract hiện hành.
File/nguồn/reference cũ không bị sửa; output không được ghi đè.

## Kiểm chứng và phần còn lại

27 tests mới cho cả ba native format: đổi thứ tự, bảng thiếu/thừa, không sửa
chữ/grid theo GT, hash sai, bỏ sót/trùng mapping, hai trang cùng table ID, CLI,
HTML hỏng không có điểm partial và file gốc giữ nguyên. Toàn backend: 346 tests.

Replay saved output thật của MinerU/PaddleOCR/Chandra trên hai bảng cũ qua
registration mới: predictions giữ nguyên nội dung JSON, F1/CER/WER và blank
errors không đổi, raw/report cũ giữ nguyên hash. Artifact:
`ai/evaluation_runs/table-registration-regression-v1/validation.json`.
Đây là kiểm chứng importer, không phải inference mới.

Textbook 43 đã chạy bốn engine và rescore raw bằng serialization mới:
MinerU/PaddleOCR có điểm, Vintern đã đọc được grid Markdown nhưng còn mơ hồ
vùng ghép, Chandra bị cắt response. Xem `TABLE_SERIALIZATION.md`; baseline ban
đầu tại `TEXTBOOK43_FOUR_ENGINE_TRIAL.md`. Metric ký hiệu/duyệt độc lập vẫn
còn thiếu; 8 smoke/10 structured/2 reference pending giữ nguyên.
