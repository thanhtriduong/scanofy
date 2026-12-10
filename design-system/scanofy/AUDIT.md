# Audit frontend Scanofy

09/12/2026 · Baseline sau `d9827b5` + chỉnh sửa PDF viewer có sẵn của người dùng.
**Không chỉnh source.** Tất cả hướng khắc phục dưới đây là đề xuất chờ duyệt.

## Kết luận

Scanofy đã có nền tốt: neutral sáng, Host Grotesk, một bộ Lucide, semantic colors,
focus outline, reduced-motion CSS, Library dạng list và reader có nguồn chính xác.
Vấn đề chính nằm ở sự tích lũy pattern: pill cho phần lớn control, nhiều section/
card trong inspector, công cụ kỹ thuật cạnh tranh với việc đọc và responsive mới
dừng ở xếp cột. Nên củng cố hệ thống hiện có, không thay nhận diện hoặc dựng lại
thành dashboard có KPI/gradient.

Không chấm điểm tổng kiểu “7/10”: chưa có usability study để tạo điểm đáng tin.
P1 = ảnh hưởng tác vụ/khả năng truy cập/tính nhất quán cần xử lý trước; P2 = polish/
giảm nhiễu; P3 = nền móng và dọn legacy. Không tìm thấy lỗi P0 gây mất dữ liệu trong
phạm vi audit UI này; điều đó không thay kiểm toán an toàn/backend.

## Phạm vi đã đối chiếu

| Nhóm | File/chức năng | Trạng thái kiểm |
| --- | --- | --- |
| Foundation | globals.css, layout/font, package/config | Đọc, đối chiếu computed styles |
| Shell/routes | AppSidebar, `/`, `/documents/[id]`, ModeSwitcher | Đọc và xem desktop/mobile |
| Library | LibraryWorkspace, upload/options, search/filter/status/delete | List/upload/no-results trực tiếp; delete/errors xem code + test hiện có |
| Legacy UI | DocumentList, ProcessingPanel | Đọc; không thấy import trong route/component hiện tại |
| Reader | DocumentReader, PDF/image viewer, thumbnails, BlockRegion/SpanRegions, OverlayControls | PDF/image và resize trực tiếp; geometry implementation/test có sẵn đối chiếu code |
| Context | DocumentContextPanel, tree, tree editor, block editor | Tree/select/edit trực tiếp; correction/conflict xem code + regression đã có |
| AI | chunk panel, summary panel, history/error states | Ready/tóm tắt trực tiếp bằng provider giả lập; stale/error xem code + tests |
| API/display helpers | lib/api, document-ui, block-types, types | Đối chiếu vocabulary và state, không audit backend/API security |

30 file được ghi hash trong `source-baseline.json`; favicon tính như asset, không
như một component. Không đọc/đưa `.env`, key hay nội dung tài liệu riêng vào artifacts.

## Phát hiện và đề xuất

| ID | Mức | Bằng chứng hiện tại | Tác động | Đề xuất / nghiệm thu |
| --- | --- | --- | --- | --- |
| A01 | P1 | `globals.css:67–73`: unlayered `font: inherit` cho button/input/select/textarea; runtime citation và toolbar đo 16px dù class text-xs/text-sm | Scale và weight khai báo không phản ánh UI; layout mật độ khó kiểm soát | Sửa reset/font roles sau duyệt, assert computed font-size/weight/line-height cho primitive |
| A02 | P1 | `document-reader.tsx:180–195`: filename là p; runtime Reader h1=0, Library h1=1 | Heading navigation của screen reader thiếu đầu trang | Filename h1 semantic, giữ 14px visual; một h1 có ý nghĩa |
| A03 | P1 | Main dùng `xl:grid-cols` nhưng sidebar đã hiện ở lg; ảnh reader-1024 và code panel sau viewer | 1024–1279 mất nhiều chiều ngang cho sidebar, context bị đẩy xuống dưới PDF | Width-aware inspector/drawer; PDF được ưu tiên ≥560px khi mở inspector |
| A04 | P1 | Ảnh reader-context-mobile: PDF nằm xa phía trên; context gồm tree/chunks/AI/page list; header sticky | Đổi qua lại nguồn và nội dung học phải cuộn nhiều | Sheet/drawer theo nhiệm vụ; chọn citation đưa source vào vùng nhìn và trả focus đúng |
| A05 | P1 | Tree expand 28×32, edit32, toolbar36, citation34px cao trong runtime | Target nhỏ trên touch; chưa đạt chuẩn sản phẩm44px | Tách visual size và hit area cho control; giữ bbox nguyên, cung cấp source list thay thế |
| A06 | P1 | globals border `#E0E0DF`, strong `#C8C7C7`; nhiều input trắng trên nền trắng chỉ phân biệt bằng border | Border control có nguy cơ không đủ nhận diện 3:1, cần đánh giá theo từng control | Border-strong đề xuất #888884 cho field biên cần thiết; divider vẫn nhẹ, không ép mọi viền tối |
| A07 | P1 | Không có skip link trong app/layout/shell; header sticky; có nhiều mục cần Tab | Đường keyboard tới nội dung dài, chưa đo che focus toàn luồng | Skip link/main target; focus-visible và scroll-padding; manual keyboard/screen reader nghiệm thu |
| A08 | P2 | `--radius-control:9999px`, search/select rounded-full; ảnh Library/Reader | Nhiều hình capsule ngang nhau làm giảm thứ bậc, lệch Swiss | Control6/row4/surface8; full chỉ dot/avatar |
| A09 | P2 | Context panel: page item border, selection box, debug details; chunks card → details → result card → citation button | Viền/nền lồng nhau tạo nhiễu; raw chunk cạnh tranh với kết quả | Section/list và text references; một inspector theo tác vụ; raw data đóng mặc định |
| A10 | P2 | Upload có 3 select engine/content/fallback và giải thích kỹ thuật luôn mở; ảnh upload-mobile | Người dùng phải hiểu pipeline trước khi tải file | Auto mặc định, nâng cao disclosure; không bỏ chọn engine/fallback |
| A11 | P2 | Summary 14px/6 line-height nhưng quote12; model/time đứng trước kết quả, mỗi ý là bordered li | Nội dung học bị xem như data tile, metadata quá nổi | Reading16/27; evidence14/22; model/version ở chi tiết, ít đường viền |
| A12 | P2 | Sidebar search disabled nhưng hiện `⌘ K`; Thư viện là button không onClick/href; Tri thức/Học tập/Cài đặt disabled | Affordance/shortcut hứa khả năng chưa có, sai platform Windows | Nav links đúng; không show shortcut chưa làm; nhóm roadmap gọn |
| A13 | P2 | ModeSwitcher dùng span “Đọc/Tri thức/Luyện tập”, không action/tab semantics | Trông như control tương tác nhưng chỉ trang trí | Chỉ hiện mode khả dụng; khi có tabs thật bổ sung semantics/keyboard đầy đủ |
| A14 | P2 | `text-amber-*`, `border-amber-*` trong context/span; `text-white` ở OCR save; secondary-foreground chưa map @theme | Tokens không phủ hết trạng thái, dark khó ổn định | Semantic warning/source/on-primary; một đường map token cho Tailwind |
| A15 | P2 | Library tên file truncate không full-name disclosure; Mode/header có title hover | Touch/keyboard khó xem tên dài; thiếu cơ chế không phụ thuộc hover | Wrap mobile + accessible full-name disclosure; tooltip khi focus cho icon |
| A16 | P2 | Library refresh/upload/delete dùng chung error; file thả chỉ lấy index0; window.confirm cho delete | Lỗi xa tác vụ; nhiều file có thể bị bỏ qua mà không báo; confirm khác hệ | Local error scopes, báo một file/lượt; dialog có hậu quả/cancel/focus, không bỏ xác nhận |
| A17 | P2 | PDF fixed `calc(100vh - 10.5rem)` + min560; header mobile wrap thành hai hàng | Chiều cao không theo chrome thực, phát sinh page+viewer scroll | dvh/available layout; một scroll region chính theo pane; test height568/zoom200% |
| A18 | P3 | `SCANOFY_DESIGN.md` v0.2 còn token/typography/radius cũ phía dưới | Hai bộ luật trái nhau; thay UI sau này dễ lệch | Sau duyệt trỏ tài liệu cũ tới Master; hiện giữ nguyên file cũ |
| A19 | P3 | DocumentList/ProcessingPanel chưa thấy import; shell và action class lặp nhiều nơi | Dễ sửa nhầm đường không chạy; drift khi thêm feature | Xác minh references rồi mới bỏ legacy; primitives nhỏ thay copy classes |
| A20 | P3 | Frontend chưa có dark theme; spacing/radius/motion phần lớn là utilities rải rác | Mở rộng thiếu hợp đồng chung | Tokens light/dark + aliases; triển khai light trước, chưa bật dark switch |
| A21 | P1 | Google Fonts metadata Host Grotesk chỉ latin/latin-ext; CSS build font-face không phủ U+1EA0–1EF1, layout đang dùng font này | Chữ có dấu Việt có thể dùng fallback với metric/shape khác phần Latin | Inter Variable có Vietnamese subset cho UI/reflow; giữ font gốc PDF; kiểm chuỗi tiếng Việt và loading sau duyệt |

Line numbers là vị trí baseline audit; token và finding ID là tham chiếu bền hơn
sau refactor. A06 là rủi ro có căn cứ từ màu/đường biên, không tuyên bố mọi field
đều vi phạm WCAG vì còn phụ thuộc semantics và dấu nhận diện khác.

## Những phần cần giữ

- Library đã dùng list và hierarchy tiêu đề hợp lý; không cần chuyển thành card grid.
- One icon family, focus global, `lang=vi`, reduced-motion và nhiều aria-label đã có.
- PDF/ảnh gốc, geometry không giả, aria-pressed nguồn, thiếu bbox có fallback.
- Lazy/near-viewport PDF rendering, thumbnail navigation và restore focus khi đóng.
- Async states, token checks, draft giữ khi conflict, source history không bị ghi đè.
- Không tự gọi AI khi mở tài liệu, có thông báo gửi nội dung/phí, lỗi provider không
  thành success. Audit không thay thế phần đánh giá chất lượng AI còn mở.

## Bằng chứng trực quan

| Ảnh | Điều được quan sát |
| --- | --- |
| [Library desktop](evidence/library-desktop.png) | Pill search/control, list rows, sidebar hierarchy |
| [Upload mobile](evidence/upload-mobile.png) | Options và thuật ngữ kỹ thuật chiếm phần lớn màn hình |
| [Reader context desktop](evidence/reader-context-desktop.png) | Inspector nhiều lớp và lượng card/nền/viền |
| [Reader 1024](evidence/reader-1024.png) | Sidebar vẫn hiện, context chuyển xuống dưới |
| [Reader mobile](evidence/reader-390.png) | Header/toolbar và viewer chiếm chiều cao |
| [Context mobile](evidence/reader-context-mobile.png) | Công cụ/nội dung AI nằm sau PDF trong luồng trang |
| [Tree editor](evidence/tree-edit-desktop.png) | Form inline và controls hiện có |
| [Image reader](evidence/image-reader-desktop.png) | Hợp đồng source chung với PDF |
| [Reader error](evidence/reader-error.png) | Recovery về thư viện |

15 captures, không thấy document-level overflow ngang trên các fixture đã đo.
`runtime-metrics.json` có computed sizes và scroll regions. Các ảnh dùng PDF geometry
tổng hợp (hình chữ nhật đỏ), **không** dùng để chấm khả năng đọc/hiểu giáo trình.
Dev indicator “N” là của Next development, không nằm trong finding UI sản phẩm.

## Giới hạn audit

Đã audit mọi component hiện có bằng code, không có nghĩa mọi state đều được chạy
thủ công. Chưa làm screen reader, axe scan, contrast toàn trang tự động, network/
performance benchmark, 320px/200% zoom hoặc usability study. Không chứng nhận AA.
Contrast palette mới được tính độc lập; overlay alpha trên tài liệu bất kỳ cần
kiểm tra thêm. Regression 26 browser tests trước đây không là nghiệm thu thiết kế
mới vì chưa có thay đổi app trong batch này.
