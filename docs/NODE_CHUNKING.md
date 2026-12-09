# Nội dung theo node v1 — 09/12/2026

Reader đã chuẩn bị/lưu nội dung theo node để dùng cho tác vụ AI tiếp theo.
Bước này không gọi model, embedding hoặc sinh tóm tắt/câu hỏi.

## Sử dụng

Mở tài liệu đã xử lý → dựng cây nếu chưa có → chọn một node → bấm
**Chuẩn bị nội dung AI** trong thẻ **Nội dung cho AI**. Mở từng phần để đọc
chữ, mục và trang; bấm **Nguồn … · Trang …** để cuộn tới đúng block gốc.
GET không tự tạo dữ liệu. Mở lại node dùng kết quả đã lưu; cây thay đổi yêu cầu
**Cập nhật nội dung AI**. Node chỉ có ảnh/chữ rỗng không tạo chunk giả.

## Quy tắc chia và dẫn nguồn

`node-chunks-v1` lấy toàn bộ nhánh theo thứ tự block nguồn và dùng corrected
text nếu có, kể cả correction rỗng. Không chuẩn hóa Unicode hoặc bỏ khoảng
trắng trong block có chữ. Block chỉ chứa khoảng trắng được bỏ qua và đếm riêng.

- Mặc định tối đa 2.400 Unicode codepoints mỗi chunk; `max_chars` từ 256–8.000.
  Đây là giới hạn ký tự Python, không phải token hoặc offset UTF-16 của JavaScript.
- Không gộp qua ranh giới mục sở hữu block trong cây. Gộp các block vừa ngân sách
  bằng dấu phân cách tổng hợp `\n\n`; dấu này không được gán là chữ của nguồn.
- Block dài được chia ưu tiên xuống dòng, cuối câu hoặc khoảng trắng; fallback
  cắt theo giới hạn. Giữ đầy đủ từng ký tự và cố tránh cắt trước combining mark.
- Mỗi reference giữ block ID, trang, loại, source/correction revision, hash text,
  khoảng `[block_start, block_end)` và `[chunk_start, chunk_end)`. Bbox hợp lệ
  được giữ lại; thiếu hoặc sai geometry giữ null.
- Metadata giữ node/mục, source output, source fingerprint, tree fingerprint,
  version chunker, cấu hình, set ID và ordinal. Không coi preview block ID là
  khóa ngoại của bảng blocks.

## API và phiên bản

| API | Kết quả |
| --- | --- |
| `GET /documents/{id}/tree/nodes/{node_id}/chunks?max_chars=2400` | Trạng thái `not_built`, `ready`, `stale` hoặc `empty`; thống kê và chunks |
| `POST /documents/{id}/tree/nodes/{node_id}/chunks/build` | Chuẩn bị theo yêu cầu, trả lại cache nếu cùng phiên bản |
| `GET /documents/{id}/chunks/{chunk_id}` | Snapshot lịch sử bất biến, kèm `is_current` |

POST bắt buộc `expected_source_fingerprint`, `expected_tree_fingerprint` lấy từ
GET tree, và tùy chọn `max_chars`. Node/document ngoài phạm vi trả 404; thiếu/sai
request trả 422; cây thiếu/stale, token cũ, đang xử lý hoặc snapshot cache thiếu/
sai trả 409. POST khóa document, ghi toàn bộ set trong một transaction và rollback
khi lỗi. GET kiểm tra text/citation, thứ tự, coverage và tính đầy đủ của set trước
khi dùng cache; không tự sửa hoặc ghi đè snapshot hỏng.

Set/chunk IDs xác định theo node + phiên bản nguồn/cây + cấu hình. Thay đổi cây
hoặc nguồn tạo set mới, giữ nguyên text/references cũ. Khi rebuild cây, chunk có
metadata phiên bản hợp lệ được gỡ FK node cũ (`node_id=null`); metadata giữ node ID
ban đầu để đọc lịch sử. Sửa cây không đổi chunk cũ, chỉ làm `is_current=false`.
Chunk legacy/metadata hỏng và GeneratedFeature chưa có versioning còn tham chiếu
vẫn chặn sửa/rebuild để tránh mất nguồn. [Tóm tắt phiên bản](NODE_SUMMARIES.md)
hợp lệ hiện được giữ cùng chunk nguồn và không chặn sửa/rebuild.

Không cần migration mới: dùng `Chunk.meta_data` và FK node nullable sẵn có.
Schema dự án vẫn ở Alembic `202612090002`.

## Xác minh

- **428 backend tests qua**, gồm 15 case mới: exact Unicode/offset/coverage,
  ranh giới mục, correction/geometry, idempotence, lịch sử sau sửa/rebuild cây,
  scope, stale, snapshot thiếu/hỏng và rollback.
- **22 Playwright tests qua**, gồm 3 case mới qua Next proxy/FastAPI/SQLite:
  chuẩn bị theo yêu cầu, cache/reload, bấm nguồn đúng block, phiên bản sau sửa cây,
  correction làm stale và mobile image-only. Lint và production build qua.
- Dry-run chỉ đọc 3 snapshot thật, chia trong bộ nhớ, kiểm tra không mất/lặp chữ:

| Snapshot | Block | Block có chữ | Chunk | Ký tự nguồn | Chunk dài nhất |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 1 | 59 | 59 |
| 2 | 128 | 127 | 22 | 33.334 | 2.287 |
| 3 | 148 | 147 | 29 | 17.239 | 1.760 |

Artifact local: `tmp/node-chunks-live-dry-run-v1.json`. Không ghi chunk lên dữ liệu
thật hoặc gọi OCR/model trong dry-run. Các kết quả này kiểm tra xử lý nội dung,
không phải điểm chất lượng tóm tắt hoặc accuracy hierarchy.
