# Canvas production — nghiệm thu 11/12/2026

**Bản cập nhật sau review:** [Canvas Prototype Alignment](CANVAS-PROTOTYPE-ALIGNMENT.md)
ghi bố cục đã sửa theo prototype và regression45/45. Thông số/ảnh bên dưới lưu lại
batch tích hợp đầu để đối chiếu before/after.

Người dùng duyệt: tích hợp canvas vào frontend thật, giữ OCR pipeline và API hiện
có. Skill ui-ux-pro-max và prototype canvas là nguồn tham chiếu; không đổi palette,
thêm dependency hay dựng lại backend.

## Cách thử

Mở [Scanofy đang chạy](http://localhost:3000), chọn tài liệu đã phân tích →
**Canvas** ở header. Kéo đoạn trích từ danh mục hoặc bấm **Thêm**. Khi đang đọc,
chọn vùng OCR rồi **Đưa đoạn lên canvas**. Kết quả tóm tắt/học tập đã lưu có nút
**Đưa lên canvas**; mục **Kết quả AI** cũng tải kết quả theo mục tài liệu.

Kéo header để di chuyển, Shift+bấm để chọn nhiều, kéo nền/bàn tay để pan, Alt+cuộn
hoặc ± để zoom. Nút ··· có thu gọn/đổi tọa độ/dỡ; Enter mở đầy đủ. Hai khối chọn
có thể nối hoặc bỏ liên quan. Xem nguồn mở renderer đang có bên cạnh; màn hình
dưới1200px chuyển sang nguồn với nút quay lại và trả focus về khối.

## Kết quả kiểm chứng

| Gate | Kết quả |
| --- | --- |
| `npm run lint` | PASS, không lỗi/cảnh báo |
| `npx tsc --noEmit -p tsconfig.viewer.json` | PASS |
| `npx tsc --noEmit` sau build | PASS |
| `npm run build -- --webpack` | PASS; route giữ nguyên |
| Playwright toàn frontend | **44/44 PASS**,0 skipped,0 flaky |
| Nguồn PDF ẩn/hiện, lặp3 lần | **3/3 PASS** trước vòng regression cuối |
| Smoke trên dữ liệu OCR thật | **3/3 PASS**;0 mutation,0 pageerror,0 model call |

[Kết quả browser](evidence/canvas-production/browser-results.json) bao gồm39
regression cũ và5 scenario canvas mới. Các scenario mới kiểm tra:

- Kéo đúng delta ở zoom khác100%, keyboard move, undo/redo/remove/restore; layout
  và camera giữ qua reload, không persist raw OCR/AI hoặc credential.
- Kết quả Summary/Learning qua API thật và provider giả lập của test backend;
  source vẫn mở sau khi excerpt placement đã bị dỡ. Không gọi build khi thêm,
  kéo, nối, đọc, mở nguồn hoặc reload. Không có gọi Groq/OpenAI thật trong test.
- Source/tree fingerprint không khớp bị chặn; output lịch sử có nhãn nguồn cũ và
  nút mở nguồn bị vô hiệu. Quote được kiểm tra bằng offsets Unicode codepoints,
  block fingerprint/revision và page, rồi qua guard preview hiện có.
  Đoạn trích đọc lại preview trước khi mở nguồn để chặn output bị thay ở phiên khác.
- Native HTML drag/drop, nhập X/Y, Shift+F10, Escape/focus return; touch pan thật
  qua Chromium CDP. Width320/390/768/1024/1600, hai theme, màn thấp568 và reduced
  motion được kiểm tra qua canvas scenarios và Reader regression.
- Storage bị chặn/hỏng/source snapshot cũ không gây crash. Mô phỏng storage cũ
  trước hydration để không bị cơ chế flush pagehide ghi đè fixture.
- Chuyển Canvas/Reader và desktop/mobile vẫn giữ bản nháp tree chưa lưu; chỉ có
  một PDF scroll surface/renderer, không nhân đôi owner/generation.

Smoke chỉ đọc trên app đang chạy, context trình duyệt riêng; mọi POST/PATCH/DELETE
bị chặn. [Metadata kết quả](evidence/canvas-production/real-smoke-results.json):

| Tài liệu thật | Engine | Quy mô | Nguồn |
| --- | --- | --- | --- |
| `02_vietnamese_scan.pdf` | Vintern |1 trang/6 blocks | Thiếu bbox: mở trang, không tạo highlight giả |
| `03_low_quality_scan.pdf` | PaddleOCR |1 trang/10 blocks | Đúng block có geometry |
| `Proposal_MultiEduKG_RAG.pdf` | MinerU |12 trang/148 blocks | Đúng block có geometry |

Ảnh dữ liệu thật và script smoke ở `tmp/canvas-real-20261211` và
`tmp/canvas-real-smoke.cjs`, không đưa raw tài liệu thật vào evidence commit.
Nguồn dev dùng `localhost:3000`; origin127.0.0.1 của server đang chạy chặn dev
resources theo cấu hình Next.js. Không thêm allowedDevOrigins hay đổi server.

## Visual evidence

Baseline trước canvas: [Reader/Inspector hiện hành](evidence/reader-context-desktop.png)
đã lưu từ batch Reader; đây là ảnh lịch sử, không tuyên bố chụp lại checkout cũ.
Sau tích hợp, chụp trực tiếp từ frontend + test backend thật:

- [Canvas với kết quả AI](evidence/canvas-production/canvas-results-light.png)
- [Canvas và nguồn PDF](evidence/canvas-production/canvas-source-light.png)
- [Dark](evidence/canvas-production/canvas-dark.png)
- [Mobile](evidence/canvas-production/canvas-mobile.png)

Đã xem ảnh desktop/source/mobile để kiểm tra hierarchy, clipping và overflow.
Card có vai trò đối tượng di chuyển; các phần còn lại dùng divider/neutral tokens.
Vòng visual cuối **5/5 PASS**; dark selected state chờ đúng token `#1C2746` rồi
chụp với animations disabled để tránh ảnh giữa transition đổi theme.
[Kết quả follow-up](evidence/canvas-production/visual-followup.json).

## Kiến trúc và boundary

`DocumentReader` giữ preview/page/selection/correction và source guard. Canvas
thêm presentation state; `CanvasPlacementContext` chuyển object đã lưu, không
chuyển quyền sở hữu business state. Các editor/tree/chunk/AI owners vẫn mounted
qua đổi view. `InspectorFrame.suspended` đóng native modal trước khi ẩn để không
giữ focus trap/inert của Reader trong Canvas.

`PdfDocumentViewer.active` ngừng fit/page tracking khi bị ẩn, rồi đưa nguồn tới
đúng vị trí khi xuất hiện. Scrollend do resize không được hủy target trước khi
đạt trang đích; manual wheel/touch/pointer/keyboard vẫn trả quyền điều hướng cho
người đọc. Source reveal dùng scroll auto để tránh cạnh tranh smooth scroll với
fit/resize. Camera canvas giữ tâm khi khung nguồn làm đổi kích thước.

Mỗi placement giữ ref ID, block version nếu là excerpt, node ID nếu là result,
x/y/collapsed. Manual links chỉ chứa cặp refs. Key localStorage tách theo user ID
nếu có và document ID; record có version và preview snapshot. Không tự đồng bộ
qua tài khoản/thiết bị. Source snapshot thay đổi bỏ qua board cũ; result hydrate
lại từ GET hiện có, không tự gắn vào output thay thế. Debounce200ms, flush khi
pagehide/visibilitychange. Corrupt record được kiểm tra allowlist; không đọc lại
raw body tùy ý từ storage. Block index memoized để pan không băm lại toàn bộ OCR.

Undo/redo tối đa40 bước trong phiên, chỉ placement/fold/relation/reset, không undo
chỉnh OCR/cây hay kết quả đã lưu. Tối đa100 placements,300 relations; danh mục hiện
60 dòng kèm tìm kiếm. Catalog không âm thầm fetch mọi node: đọc node được chọn và
node có placements cần hydrate, abort khi đổi view/node. Lỗi có retry rõ ràng.

Không đổi production `be/app`, API helpers/contracts, routes, OCR engines, model
config hay keys. `be/tests/serve_viewer_backend.py` chỉ thêm tài liệu fixture riêng.
Chưa rerun OCR/model; đây là nghiệm thu frontend và nguồn, không phải đánh giá lại
độ đúng diễn giải của AI. Chưa thực hiện audit screen reader thủ công toàn bộ.

Giới hạn giữ đúng phạm vi: một canvas/tài liệu; tạo AI vẫn theo node trong Trình
đọc, không có AI từ nhóm đoạn tùy ý, note editor, group/board nhiều tài liệu,
command palette hay backend layout sync. Chất lượng semantic AI còn theo báo cáo
grounding trước; không được suy ra từ44 browser tests.
