# Sửa nội dung trong viewer — tuần 4

## Hành vi

Chọn block từ trang hoặc danh sách, bấm **Sửa nội dung và loại block**, sửa text/
loại rồi lưu. Viewer, nội dung sao chép, mục lục và bộ lọc dùng bản đã sửa.
Mở **Bản OCR gốc** để đối chiếu; **Khôi phục OCR gốc** lưu việc bỏ correction.
Refresh trình duyệt vẫn giữ bản đã lưu. Khi lỗi lưu, draft còn trong form.

Text rỗng là một correction hợp lệ; null nghĩa là dùng lại bản OCR gốc. Sửa text
không tự thay span/bbox/confidence hay xác nhận chất lượng. Span debug vẫn là
span của OCR gốc. Chức năng này chưa phải annotation UI sửa geometry.

## Lưu trữ và source identity

Migration `202612070001` thêm bảng `block_corrections`, tách khỏi `ocr_outputs`,
normalized blocks và file nguồn. Không ghi đè raw output. Backend preview giữ
`text`/`block_type` gốc, thêm `corrected_text`, `corrected_block_type`,
`correction_revision` và `source_fingerprint`; frontend chọn bản corrected khi có.

Correction gắn với document, preview block ID, output và fingerprint nguồn
(text/type/page/order/bbox/spans). Preview IDs khác persisted Block IDs. Nếu
source đổi khi re-normalize hoặc một output mới được publish, correction cũ
không tự áp vào block cùng vị trí. Failed/unpublished output không làm mất bản
sửa trên snapshot đang publish. Xóa tài liệu cũng xóa correction qua cascade.

Mỗi source lưu correction hiện tại và revision tăng dần, chưa có đầy đủ lịch sử
từng lần sửa hoặc người duyệt. Dữ liệu sửa chưa được tự gán là ground truth.
`GET /documents/{id}/blocks` vẫn trả normalized snapshot gốc; consumer tuần 5/6
cần dùng cùng quy tắc áp correction nếu muốn lấy nội dung hiệu lực của viewer.
Cột `Block.corrected_text` cũ không bị dùng thay cho bảng correction của viewer.

## API

`PATCH /documents/{id}/block-corrections` nhận:

- `block_id`, `parse_run_id`, `source_fingerprint`: lấy từ preview hiện tại.
- `expected_revision`: lấy từ block, mặc định 0 khi chưa sửa.
- `corrected_text`: UTF-8 text tối đa 100.000 ký tự, hoặc null để khôi phục.
- `corrected_block_type`: một canonical type trong contract, hoặc null.

Response là preview mới, vẫn có source text/type và correction tách riêng.
Request bắt buộc đủ trường và không nhận trường ngoài schema. Loại không hợp lệ
trả 422. Source/output/revision đổi hoặc document đang xử lý trả 409. Khóa row
document tuần tự hóa PATCH với PATCH/reprocess trên PostgreSQL. Giao diện giữ
draft, thông báo xung đột và có nút **Tải lại bản mới**, không tự ghi đè tab khác.
Next.js proxy đã hỗ trợ PATCH.

## Cài đặt và kiểm chứng

Từ `be`, dùng môi trường đã chuẩn hóa:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m pytest -q
```

Ngày 07/12/2026 đã xác thực schema và revision môi trường phát triển là
`202612070001 (head)`. Migration mới được kiểm tra upgrade/downgrade/upgrade
trên SQLite tạm. API tests kiểm tra lưu/đọc lại, text rỗng/null, khôi phục,
raw bất biến, source/output/revision conflict, legacy source và delete cascade.

Browser test chạy UI → Next PATCH proxy → FastAPI → SQLite riêng, kiểm tra reload,
hai tab xung đột, OCR gốc còn nguyên và khôi phục. Không cần inference/model.
Xem `docs/VIEWER_VERIFICATION.md` để chạy cả bộ frontend.
