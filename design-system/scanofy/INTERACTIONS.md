# Interaction Design — Scanofy

**Production update 11/12/2026:** interaction canvas theo tài liệu đã được duyệt
và tích hợp: catalog/drag/click thêm, multi-selection, move/pan/zoom, full read,
context actions, source companion, metadata restore, undo/redo bố cục và relation
thủ công. [Phạm vi, kiểm thử và giới hạn](CANVAS-INTEGRATION-QA.md). Audit/proposals
09/12 bên dưới được giữ làm lịch sử; không xem mọi proposal là đã triển khai.

09/12/2026 · **DRAFT để review**. Áp dụng cho Document Intelligence Workspace,
không chuyển thành note-taking/whiteboard app. Chưa áp dụng vào frontend.

Đọc cùng [Master](MASTER.md), [UX Architecture](UX-ARCHITECTURE.md),
[Keyboard](KEYBOARD-SHORTCUTS.md) và [kế hoạch có Interaction Stage](IMPLEMENTATION-PLAN.md).
Prototype: [mở workspace](prototype/index.html), dùng dữ liệu tổng hợp, không API/OCR.

## 1. Audit interaction hiện tại

Đối chiếu mã nguồn và 15 ảnh audit trước, không tuyên bố vừa chạy lại toàn bộ app.

| Có trong frontend | Điểm còn thiếu/cần cải thiện | File làm bằng chứng |
| --- | --- | --- |
| Library tìm tên/lọc trạng thái, link mở document, refresh/poll, xác nhận xóa | Chưa có preview nhanh, tabs hay workspace restore; nav/shortcut giả | `library-workspace.tsx`, `app-sidebar.tsx` |
| Upload chọn/thả file khi form đã mở; engine/fallback và busy state | Drag feedback yếu, lấy file đầu khi drop nhiều file, options lộ sớm | `upload-panel.tsx`, `processing-options-fields.tsx` |
| PDF scroll/page tracking, zoom/fit, thumbnails; thumbnail Escape/return focus | Chưa resize/collapse toàn workspace; fixed height; không focus mode | `pdf-document-viewer.tsx`, `page-thumbnail.tsx` |
| Chọn overlay cập nhật selected block/panel; chọn block/tree/citation quay về trang/vùng gốc | Nền tảng **selection hai chiều đã có**, không cần viết lại; thiếu selection model toàn workspace và consistency khi nhiều tab | `document-reader.tsx`, `block-region.tsx`, `document-context-panel.tsx` |
| Tree expand/select/edit, Escape cancel tree draft; conflict giữ draft; manual rebuild warning | Chưa undo/redo lịch sử cây, keyboard navigation phần lớn theo Tab; edit/collapse chưa đồng nhất | `document-tree-panel.tsx`, `tree-node-editor.tsx` |
| OCR inline edit/save/cancel, raw/corrected riêng và restore raw | Restore raw **không phải** undo/redo; chưa có command history/cross-tab dirty guard | `block-editor.tsx` |
| Copy text, nguồn, explicit chunk/summary generation, cache/history/stale | Chưa object menu/floating toolbar/command palette | `node-chunk-panel.tsx`, `node-summary-panel.tsx` |
| Global focus-visible/reduced-motion CSS, một số aria states | Chưa skip link/main heading Reader; nhiều controls nhỏ trên touch | `globals.css`, Audit A02/A05/A07 |

Không thấy localStorage/sessionStorage workspace, tab pin/reorder, splitter UI,
contextmenu handler, global command dispatcher hoặc domain undo/redo trong source
hiện tại. ResizeObserver của PDF là phản hồi thay đổi kích thước, **không phải**
resizable panel của người dùng. Browser-native textarea undo không là undo bản sửa đã lưu.

## 2. Nghiên cứu chính thức và chọn lọc

| Nguồn đã đọc | Pattern được xác nhận | Scanofy nhận / không nhận |
| --- | --- | --- |
| [Heptabase — User Interface Logic](https://wiki.heptabase.com/user-interface-logic) | Tabs, pinned tabs và panel tham chiếu theo ngữ cảnh | Nhận tài liệu mở song song và inspector; không lấy Card Library/Journal/whiteboard làm mô hình sản phẩm |
| [Heptabase — Keyboard Shortcuts](https://wiki.heptabase.com/keyboard-shortcuts) | Keyboard/mouse theo vùng; search mở đối tượng; PDF có thao tác theo selection | Nhận scope và đường phím; không chép CtrlW/CtrlTab/CtrlL vì browser có quyền ưu tiên |
| [Heptabase — PDF/highlight changelog](https://wiki.heptabase.com/changelog/page/2) | Có thao tác quay tới nguồn highlight, outline làm context | Nhận nguồn có thể điều hướng; không tạo highlight card/ghi chú/AI chat mới |
| [Linear — calmer interface](https://linear.app/now/behind-the-latest-design-refresh) | Actions/header nhất quán, navigation lùi thị giác để nội dung nổi bật | Nhận tốc độ feedback và vị trí action; không sao chép hình thức issue tracker |

Resizable/persistent state schema/undo transaction và browser-safe shortcuts bên
dưới là **đề xuất Scanofy**, không khẳng định Heptabase dùng đúng cơ chế đó.
Không đủ bằng chứng chính thức đã đọc để sao chép cơ chế sync/undo nội bộ của họ.
Linear docs command-menu/keyboard không truy cập được trong lần nghiên cứu này;
không dùng nguồn mirror hoặc tự suy diễn danh sách phím Linear.

Skill `ui-ux-pro-max`: query `dragging movements` khớp hướng có alternative cho drag;
query `keyboard shortcuts` trả guidance keyboard/skip link phù hợp. Chỉ nhận nguyên
tắc đã khớp, không regenerate palette/Master hoặc cài dependency.

## 3. Ưu tiên, complexity và dependencies

P0 = điều kiện an toàn/tính đúng bắt buộc trước release interaction, **không phải
tuyên bố app đang có incident P0**. P1 = core workspace; P2 = mở rộng sau core.
S = localized UI; M = nhiều component; L = state/lifecycle cross-component cần spike.

| ID | Pattern | Hiện trạng | Priority / complexity | Dependencies / thứ tự |
| --- | --- | --- | --- | --- |
| I01 | Multi-document tabs/pin/close/reorder | Mới | P1/L | Workspace host, per-doc view state, dirty guard; pin boundary; restore validation |
| I02 | Resize/collapse panels | Cải thiện + mới splitter | P1/M | Stable viewer mount, available width, focus, keyboard resize, width clamp |
| I03 | Persistent workspace state | Mới | P1/L | Versioned schema, account namespace, storage failure/reset, source revalidation |
| I04 | Bidirectional source selection | Đã có, cần thống nhất | P0/L | Doc/output/block identity, geometry validation, no feedback loops, page fallback |
| I05 | Object context menu | Mới | P1/M | Command registry, capability resolver, focus return, visible ··· alternative |
| I06 | Floating toolbar | Mới | P1/M | Selection model, clipping/scroll/zoom anchoring; touch action strip; no auto AI |
| I07 | Shortcuts/command palette | Mới (ngoài native/local Esc) | P1/M | Scoped registry, editable/IME/AltGraph guards, native browser ownership |
| I08 | Drag and drop | Upload đã có; tab/tree mới | P1/M tab; P2/L tree | Keyboard/tap alternatives, pin boundary, stable identity; tree move guards |
| I09 | Quick document preview | Mới | P1/M | Read-only preview state, no tab/history change, permissions/errors |
| I10 | Focus mode | Mới | P1/S–M | Restore panel layout, visible exit, no source/data change |
| I11 | Inline edit + undo/redo | Edit có; domain history mới | P0 dirty guards; P2/L saved undo | Native draft undo trước; revision-aware inverse commands sau; no undo upload/delete/OCR |
| I12 | Micro-interactions/states | Có một phần | P1/M | Master state tokens, reduced motion, pointer/keyboard parity, no layout jitter |

Cross-cutting P0: draft không mất khi close/resize/tab switch; không mở nguồn khác
snapshot; command không gửi POST ngầm; browser/OS shortcuts và input undo được giữ.

## 4. Object/action contracts

| Đối tượng | Hành động phù hợp | Không làm / invalidation |
| --- | --- | --- |
| Library document | Open tab, quick preview, pin; delete chỉ nếu existing conditions cho phép | Close tab không delete document; prototype không có delete tài liệu thật |
| Workspace tab | Activate, pin/unpin, close, move left/right, drag trong nhóm | Tab ghim cần unpin trước close; không kéo qua pin boundary ngầm |
| PDF/OCR region | Reveal source, copy, edit text/type theo khả năng có sẵn, show inspector | Không kéo bbox để thay geometry; không fake missing coordinates |
| Tree node | Navigate, rename/change parent bằng editor hiện có, chuẩn bị/tóm tắt khi đủ điều kiện | Chưa drag tree trong core; không bỏ cycle/depth/manual rebuild checks |
| Generated result | Current source citation, history/read-only old snapshot | Không mở citation cũ vào output mới; không gọi AI lại vì menu mở |
| Read-only/native text selection | Native Copy/selection controls | Không chặn right-click hoặc CtrlZ trong input để áp command workspace |

Context menu là presentation của cùng registry mà button/palette sử dụng. `···`
được phép có focus/tap, ShiftF10 mở menu object đã focus. Right click chỉ chặn
native menu khi object có action và không có text selection/native field.

## 5. Flows theo vùng

### Library → quick preview → workspace

```mermaid
flowchart LR
  L[Library] -->|Space / Xem nhanh| Q[Read-only preview]
  Q -->|Esc / Đóng| L
  Q -->|Mở trong workspace| W[Activate or open document tab]
  L -->|Enter / click filename| W
  W --> R[Restore page and validated selection]
```

Quick preview không đổi active doc/tab/reading position. Mở tài liệu đã mở chỉ
activate tab, không tạo duplicate. Tab pin đứng trước unpinned, thứ tự ổn định;
drag/drop và Move left/right cùng dùng một reorder operation. Đóng active tab
chọn hàng xóm gần nhất; đóng tab cuối quay Library, không unload tài liệu trên server.

### Upload

Chọn file/drop → metadata/unsupported/error rõ → options nâng cao nếu cần → explicit
submit → existing processing state → mở document mới khi có ID. Chưa có % đo thật
thì không hiển thị % giả. Multi-file handling khác hiện tại là scope tương lai,
không thay bằng prototype validation để tuyên bố đã sửa production.

Prototype: chỉ đọc tên/size, mô phỏng các bước và dùng trang mẫu bất kể file được
chọn; không đọc nội dung file, không upload, không inference. File tạm không restore
sau reload. Validation trong prototype chỉ để thử feedback, không sửa API/production.

### Reader ↔ Inspector

Click/tap region → selection key duy nhất → row highlight và detail. Click row →
page/region gốc vào vùng nhìn; không phát selection event lần hai. Origin không
đổi source identity. Missing bbox → tới trang + nhãn thiếu tọa độ, không vẽ rectangle.
Click citation từ mobile sheet → validate source → reveal → thu sheet → focus vùng
nguồn (hoặc page nếu missing bbox). Nếu stale/failure, giữ sheet và giải thích.

Floating toolbar neo theo region đang chọn, clamp vào viewport, không che text quan
trọng; hide/reposition khi scroll/zoom/selection/source đổi. Đóng toolbar không xóa
selection. Trên mobile dùng action strip/Inspector, không long-press-only.

### Edit và close

Edit → draft theo document/block/revision → save explicit hoặc cancel. Switch tab
giữ draft trong phiên; không serialize draft nhạy cảm vào localStorage mặc định.
Close dirty tab mở confirm: tiếp tục sửa hoặc bỏ draft/đóng; lưu có thể làm ở editor
trước khi đóng. Cancel giữ focus/content. Undo trong textarea là native editing;
undo bản sửa đã lưu là command khác, phải kiểm expected revision nếu làm production.

## 6. State và micro-interactions

- Pending state giữ nguyên kích thước control; feedback mục tiêu trong100ms cho
  thao tác UI cục bộ. Đây là mục tiêu, chưa có performance benchmark production.
- Hover gợi action nhưng actions vẫn có khi focus/touch; selected ≠ focused.
- Pin/reorder/collapse không đổi nội dung; có announce một câu khi thao tác thành công.
- Selection color `info-soft/primary`, ring2px; radius0 cho source; không glow/pill AI.
- Motion120/160/200ms theo Master; reduced-motion bỏ transition/smooth-scroll.
- Focus mode tạm, khôi phục panel state trước đó khi thoát; không persist focus mode.
- Không auto-save vào backend, không auto-generate hoặc retry mất phí từ palette/menu.

## 7. Prototype coverage và giới hạn

Tương tác thật ở prototype: tabs/pin/close/reorder; desktop drag và nút thay thế;
panel pointer/keyboard resize + sliders; layout restore; quick preview; command
search; two-way sample selection; block menu; floating toolbar; focus mode; local
edit/save/undo/redo; dirty close dialog; mobile panels; upload simulation.

Không bao gồm: PDF.js thật, OCR thật, source conflict backend thật, tree drag,
multi-user/cross-device sync, production undo revisions, screen reader certification.
Test report ở `prototype/TEST-REPORT.md`; không coi prototype là implementation frontend.
