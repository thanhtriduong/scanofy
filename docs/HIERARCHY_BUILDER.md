# Hierarchy Builder v1 — 09/12/2026

Đã có backend dựng/lưu cây và API đọc cây/node theo snapshot nguồn đang được
công bố. Không cần chạy lại OCR hoặc chờ hoàn tất benchmark tuần 5. Giao diện
cây, chỉnh parent/level/title và đánh giá accuracy hierarchy còn ở bước tiếp theo.

## Cách dựng cây

`hierarchy-v1` dùng block trong cùng preview của reader, áp dụng correction
text/type hiện có. Sắp theo trang/reading order, giữ thứ tự input khi hòa;
reading order thiếu đặt sau các block có order trên cùng trang.

- Root là tài liệu; đoạn trước heading nằm trực tiếp dưới root.
- `Chương/Phần/Bài` kèm số hoặc số La Mã, tiêu đề ngắn, tạo chapter cấp 1.
- Heading có cấp engine 1–6 dùng cấp đó. Nếu có prefix chapter thì ưu tiên
  chapter cấp 1. Heading không có cấp dùng số mục nếu rõ, nếu không thì cấp 1.
- Paragraph/unknown chỉ được nâng thành heading với prefix chapter rõ hoặc
  số mục nhiều thành phần như `1.1 Khái niệm`, phần tên bắt đầu bằng chữ hoa.
  Không tự nâng dòng `1. Đáp án`, số thập phân trong câu hoặc chữ HOA thuần túy.
- Table/image/equation/list/caption/header/footer không bị nâng thành heading.
  Document title chưa được dùng làm cấp chương tự động.
- Heading bằng/thấp hơn đóng nhánh trước; heading nhảy cấp gắn vào ancestor
  gần nhất, không tạo heading giả để lấp khoảng trống. `heading_level` giữ rank
  suy ra; `level` là độ sâu thực trong cây, root=0.
- Không có heading thì trả root + các block, cảnh báo `no_headings_detected`.
  Cấp dùng heuristic được báo `heuristic_heading_levels_need_review`.

Đây là heuristic có giới hạn, không tuyên bố nhận dạng đúng mọi giáo trình.
Corrected type khác heading ngăn tự nâng heading; corrected text rỗng giữ rỗng.
Raw/correction/bbox/span không bị thay đổi bởi bước dựng cây.

## Liên kết nguồn và lưu trữ

Mỗi block nguồn xuất hiện đúng một lần trong `block_ids` trực tiếp của một
node: heading nằm ở node chapter/section, block khác ở node block. Root không
có block trực tiếp. Node detail trả `source_block_ids`/`source_blocks` của cả
nhánh, theo thứ tự nguồn, để reader điều hướng và chuẩn bị chunking theo node.
Page range của node cha là hợp của chính nó và descendants, dựa trên trang có
block; không suy diễn nội dung của trang trắng.

Block IDs khớp `/preview`, bao gồm dạng `<output-id>:page-…-block-…` cho snapshot
OCR; không giả chúng là khóa primary của bảng `blocks`. Detail giữ bbox/span
và thông tin correction hiện có của preview. Source output là output được
công bố, không tự chọn attempt mới nhất nếu attempt đó chưa được publish.

Node ID xác định bởi document/source fingerprint/builder version/source block.
Dựng lại cùng snapshot trả cùng IDs, không ghi thêm hoặc mất node. Fingerprint
bao gồm output ID, tên tài liệu, thứ tự/block IDs, chữ/type/cấp và correction
revision/source fingerprint. Khi đổi OCR/correction hoặc version builder, cây
cũ được giữ trong DB nhưng API trả `stale` và không đưa nodes cũ ra như cây hiện
tại. Cần POST build lại; GET không tự ghi DB.

Rebuild nằm trong một transaction, flush theo depth để đáp ứng foreign keys
mà không round-trip từng block. Lỗi giữa chừng rollback về cây cũ. Nếu có
chunk/generated feature đang tham chiếu node cũ, rebuild sang snapshot khác
trả 409 để giữ nguồn của dữ liệu đó; version handling sẽ đi cùng AI workspace.
Không tự xóa công việc đã sinh. Rebuild cùng snapshot vẫn idempotent.

## API

| Lệnh | Chức năng |
| --- | --- |
| `GET /documents/{id}/tree` | `not_built`, `ready` hoặc `stale`; fingerprint hiện tại, root ID và danh sách node phẳng parent-first |
| `POST /documents/{id}/tree/build` | Dựng/lưu từ snapshot đã parsed/completed, không gọi model |
| `GET /documents/{id}/tree/nodes/{node_id}` | Node và toàn bộ block nguồn trong nhánh |

POST nhận JSON `{}` hoặc optimistic check:

```json
{"expected_source_fingerprint": "<fingerprint 64 ký tự lấy từ GET tree>"}
```

Nguồn thay đổi so với fingerprint, tài liệu đang xử lý, không có block hoặc
rebuild có dữ liệu phụ thuộc: 409. Document/node ngoài phạm vi: 404 (node detail
chỉ đọc khi cây ready). Request field/hash sai: 422. Chưa có endpoint sửa cây.
API build theo yêu cầu, chưa tự chèn vào background OCR pipeline.

## Migration và xác minh

Alembic `202612090001` thêm năm cột nullable vào `document_tree_nodes`:
`source_output_id`, `source_fingerprint`, `builder_version`, `heading_level`,
`heading_basis`. Đã áp dụng thành công trên database cấu hình của dự án.
Migration không tự dựng cây cho tài liệu cũ; node legacy thiếu metadata là stale.

20 tests hierarchy qua; tổng **396 backend tests qua**. Bao gồm chapter/section,
skip level, preface, không nhận nhầm list/table/caption, corrected source, page
range/coverage, idempotency, stale output, published-vs-unpublished output,
cross-document scope, optimistic check, chunk/feature dependencies, foreign keys,
rollback khi rebuild lỗi, document deletion và migration upgrade/downgrade giữ node.

Đã dry-run bằng dữ liệu thật trong bộ nhớ, không ghi node hoặc gọi OCR:

| Snapshot | Block | Node | Heading | Trang |
| --- | ---: | ---: | ---: | --- |
| 1 | 1 | 2 | 0 | 1 |
| 2 | 128 | 129 | 12 | 1–12 |
| 3 | 148 | 149 | 28 | 1–12 |

Kiểm tra đủ nguồn cho từng block; các số này không phải metric accuracy cây.
Artifact local không chứa nội dung tài liệu:
`tmp/hierarchy-live-dry-run-v1.json`.

## Tiếp theo

Gắn tree viewer vào reader: mở/đóng nhánh, chọn node để cuộn/highlight nguồn,
nút dựng/cập nhật khi cây missing/stale. Sau đó chỉnh cấu trúc cây và chunking
theo node để mở tóm tắt/câu hỏi/giải thích có dẫn nguồn. GT/benchmark OCR tuần 5
tiếp tục song song, không là điều kiện chặn giao diện cây v1.
