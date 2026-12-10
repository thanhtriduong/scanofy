# Hierarchy Builder v1 — 09/12/2026

Đã có backend dựng/lưu cây và API đọc cây/node theo snapshot nguồn đang được
công bố, kèm cây trong reader và điều hướng nguồn. Không cần chạy lại OCR hoặc
chờ hoàn tất benchmark tuần 5. Đã chỉnh được tên/cha/cấp trong reader; đánh giá
accuracy hierarchy và AI workspace còn ở bước tiếp theo.

Update tuần 6–7: đã có [metric hierarchy offline](HIERARCHY_EVALUATION.md) và
[tác vụ AI theo node](NODE_LEARNING.md). Chưa có kết luận accuracy GT thật;
gate model thật giữ chờ do quota theo lựa chọn người dùng.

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
Chỉnh cây giữ các IDs này và dùng revision/fingerprint cấu trúc riêng.
Dựng lại cùng snapshot trả cùng IDs, không ghi thêm hoặc mất node. Fingerprint
bao gồm output ID, tên tài liệu, thứ tự/block IDs, chữ/type/cấp và correction
revision/source fingerprint. Khi đổi OCR/correction hoặc version builder, cây
cũ được giữ trong DB nhưng API trả `stale` và không đưa nodes cũ ra như cây hiện
tại. Cần POST build lại; GET không tự ghi DB.

Rebuild nằm trong một transaction, flush theo depth để đáp ứng foreign keys
mà không round-trip từng block. Lỗi giữa chừng rollback về cây cũ. Nếu có
chunk legacy/metadata hỏng hoặc generated feature chưa có versioning đang tham chiếu node cũ,
rebuild sang snapshot khác trả 409 để giữ nguồn của dữ liệu đó. Chunk phiên bản
hợp lệ được gỡ FK node cũ và giữ snapshot bất biến; xem [nội dung node](NODE_CHUNKING.md).
Không tự xóa công việc đã sinh. Rebuild cùng snapshot vẫn idempotent.

## API

| Lệnh | Chức năng |
| --- | --- |
| `GET /documents/{id}/tree` | `not_built`, `ready` hoặc `stale`; fingerprint hiện tại, root ID và danh sách node phẳng parent-first |
| `POST /documents/{id}/tree/build` | Dựng/lưu từ snapshot đã parsed/completed, không gọi model |
| `GET /documents/{id}/tree/nodes/{node_id}` | Node và toàn bộ block nguồn trong nhánh |
| `PATCH /documents/{id}/tree/nodes/{node_id}` | Đổi nhãn/mục cha với source token và tree token |

POST nhận JSON `{}` hoặc optimistic check:

```json
{"expected_source_fingerprint": "<fingerprint 64 ký tự lấy từ GET tree>"}
```

Nguồn thay đổi so với fingerprint, tài liệu đang xử lý, không có block hoặc
rebuild có dữ liệu phụ thuộc: 409. Document/node ngoài phạm vi: 404 (node detail
chỉ đọc khi cây ready). Request field/hash sai: 422.
API build theo yêu cầu, chưa tự chèn vào background OCR pipeline.

## Cây trong reader

Mở tài liệu đã xử lý, tìm **Cây nội dung** trong panel bên phải (mobile mở
**Mục lục & nguồn**), bấm **Dựng cây nội dung**. Cây đã lưu được tải lại khi mở tài liệu,
không tự POST/build khi xem trang. Root mở sẵn; các nhánh khác có nút mở/thu gọn
riêng với trạng thái aria-expanded. Tên node là nút đi tới nguồn, không gộp với
nút mở nhánh. Cây vẫn hiện khi đang xem/sửa một block.

Chọn node lấy detail từ backend, kiểm tra snapshot/cấu trúc và block nguồn với
preview hiện tại rồi cuộn tới block riêng của node; root không có block riêng
thì dùng block đầu trong nhánh. PDF cuộn trong viewer; ảnh cuộn tới
vùng tương ứng trên trang. Có geometry thì highlight, thiếu geometry vẫn mở
đúng trang và chi tiết kèm trạng thái thiếu tọa độ. Node không bị bộ lọc overlay
loại khỏi cây; khi chọn nguồn đang bị ẩn, reader hiện lại riêng loại block đó.

Sau correction/reprocess, response cây cũ không ghi đè kết quả cho preview mới.
Cây stale được ẩn và có nút **Cập nhật cây**. Nếu nguồn đổi ở tab khác, API 409
hoặc snapshot detail không khớp sẽ tải lại preview và không highlight nguồn cũ.
Xung đột khi build không tự retry POST: cần bấm lại sau khi đã thấy nguồn mới.

Cây không có heading vẫn đọc được theo block. Lỗi tải cây có nút thử lại;
bản gốc và mục lục phẳng hiện có vẫn dùng được. Dùng GET/POST/node detail qua
proxy cùng origin, không đưa địa chỉ/khóa backend vào client.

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

Giao diện: **16 Playwright tests qua**, gồm bốn case cây chạy qua Next proxy và
FastAPI/SQLite thật: build/reload, collapse, nguồn trang 3 và bộ lọc, block thiếu
bbox, sửa từ tab khác, sửa trong reader, build conflict không auto retry, mobile
390px, cây phẳng và API failure/retry. 25 backend tests cây/correction liên quan
đã kiểm lại; lint không warning và production build qua. Google Font cần network
trong build; lượt build có network đã thành công. Screenshot desktop/mobile đã
xem tại `fe/test-results/hierarchy-*/`; fixture tổng hợp không thay accuracy test.
Các test tự tạo database tạm, không dựng cây lên tài liệu người dùng.

## Chỉnh tên, mục cha và cấp trong reader

Bấm biểu tượng bút cạnh một node → nhập **Tên mục**, chọn **Mục cha** →
**Lưu mục**. Root chỉ đổi tên; node khác chuyển được vào document/chapter/section.
Cấp mới được tính từ cha, không có số cấp độc lập làm lệch quan hệ. Cả nhánh
đi cùng; heading tối đa cấp 6, block nội dung tối đa cấp 7. Dropdown loại chính
node, descendants, block leaf và lựa chọn làm vượt giới hạn cấp. API kiểm tra
lại tất cả, không phụ thuộc việc frontend đã lọc.

Tên là nhãn trong cây (1–512 ký tự, gộp khoảng trắng), không đổi filename,
OCR/correction, content, bbox/span hoặc direct block IDs. Hủy/Escape trước khi
lưu bỏ bản nháp. Chưa có kéo thả, sắp sibling riêng hoặc lịch sử undo cây.

Khi chuyển nhánh, tính lại depth/rank và page range, đánh dấu rank nhánh là
manual. Cập nhật order parent-first bằng DFS, giữ thứ tự sibling trước đó.
Thứ tự đọc trong bản OCR không đổi. Node detail vẫn trả block cả nhánh theo
thứ tự nguồn; có thể source của child nằm trước trang heading cha mới. Điều
hướng ưu tiên block riêng của node nên vẫn tới đúng heading khi trường hợp này xảy ra.

PATCH nhận đủ bốn trường:

```json
{
  "title": "Tên mục đã chỉnh",
  "parent_id": "<ID mục cha hoặc null cho root>",
  "expected_source_fingerprint": "<source_fingerprint từ GET tree>",
  "expected_tree_fingerprint": "<tree_fingerprint từ GET tree>"
}
```

Response trả toàn bộ cây ready với `tree_revision`, `tree_fingerprint` và
`has_manual_edits`. Token cấu trúc gồm revision và dữ liệu node, chống ghi đè
kể cả tên đổi A→B→A. Edit có thay đổi tăng revision root; no-op/idempotent build
giữ revision và chỉnh sửa. Document row lock, transaction và rollback giữ nguyên
cây nếu flush lỗi. Node nguồn, token stale, vòng lặp, parent ngoài tài liệu và
cấp quá sâu được kiểm tra trước khi chấp nhận. Tree stale/busy hoặc token cũ:
409; parent/cycle/depth không hợp lệ: 422; node ngoài tài liệu với token hợp lệ: 404.

Tab cũ lưu sẽ bị từ chối, giữ bản nháp trong biểu mẫu và có nút tải bản mới.
Không tự retry PATCH. Source navigation cũng kiểm tra tree token, tránh mở theo
cấu trúc đã bị tab khác thay đổi. Chunk phiên bản hợp lệ cho phép sửa cây và
trở thành stale; [tóm tắt phiên bản](NODE_SUMMARIES.md) cũng được giữ lịch sử.
Chunk legacy/metadata hỏng hoặc generated feature chưa có versioning tham chiếu
cây vẫn chặn edit có thay đổi bằng 409.

Sau khi source đổi, cây thủ công còn trong DB nhưng bị đánh dấu stale. Build
mặc định không được xóa chỉnh sửa này. Reader giải thích việc thay tên/vị trí
cũ và dùng nút **Dựng lại từ nguồn mới**; chỉ thao tác đó gửi
`discard_manual_edits=true` cùng source token hiện tại. Chưa có tự chuyển chỉnh
sửa sang một OCR snapshot mới. Chỉnh source qua editor block vẫn là luồng riêng.

Migration **202612090002** thêm `edit_revision` mặc định 0, đã áp dụng/xác minh
head trên database dự án. Không tự chỉnh node thật. Tổng **413 backend tests**
và **19 Playwright tests** qua, lint/build qua; screenshot biểu mẫu desktop/mobile
đã xem. 17 backend tests mới gồm đổi tên/move, page range/source closure, sáu cấp,
cross-document, cycle, stale/ABA, no-op, explicit discard, dependency, rollback,
migration giữ dữ liệu. Ba case UI mới kiểm tra reparent/reload, source đúng của
heading sau move, conflict giữ draft và mobile rebuild không tự mất chỉnh sửa.

## Tiếp theo

[Chunking theo node và phiên bản nguồn/cây](NODE_CHUNKING.md) đã có. Tiếp theo
nối tóm tắt, câu hỏi và giải thích có dẫn nguồn. Metric hierarchy/GT và benchmark OCR tuần 5
tiếp tục song song; chưa đánh dấu hoàn tất các mục đánh giá này.
