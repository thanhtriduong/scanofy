# UX Architecture — Document Intelligence Workspace

**Production update 11/12/2026:** Canvas đã được duyệt và tích hợp cho từng tài
liệu trong route Reader. `DocumentCanvas` sở hữu presentation state (placements,
camera, relation, session undo); `CanvasPlacementContext` chỉ chuyển kết quả đã
lưu từ các AI owners hiện có. `DocumentReader` tiếp tục sở hữu preview, page,
selection, correction và source validation; source companion dùng renderer đang
có. GET tree/summaries/learning hydrate refs đã lưu, không build/generate ngầm.
Persistence có version + source snapshot, key user/document, chỉ lưu ID/ref và
bố cục. Không có backend board schema. Các proposal tabs/palette/multi-document
bên dưới vẫn chưa triển khai. Xem [nghiệm thu](CANVAS-INTEGRATION-QA.md).

**Canvas review update 11/12/2026:** prototype riêng theo yêu cầu người dùng:
[canvas model và invariants](prototype/canvas/README.md). Placement lưu ref +
tọa độ; nội dung/nguồn ở registry bất biến có version. Result source refs độc lập
với việc đoạn trích còn được đặt trên canvas hay không. Manual relation khác với
provenance edge. Không phải schema/state architecture đã triển khai trong app.

**Review update 10/12/2026:** người dùng phản hồi panel phải quá tải, chưa thể
hiện workspace. Candidate chuyển cây sang Explorer, task/kết quả ra workbench,
Inspector chỉ giữ context: [WORKSPACE-RESTRUCTURE](WORKSPACE-RESTRUCTURE.md) và
[prototype v2](prototype/workspace-v2/index.html). Chưa thay source app hoặc các
production contracts bên dưới.

DRAFT · 09/12/2026 · Prototype độc lập; không thêm state layer vào app hiện tại.

Production snapshot 09/12/2026: `InspectorFrame` là adapter presentation cho
Reader đã được duyệt. Một dialog/subtree persistent qua viewport, width/collapse
chỉ local UI state; source reveal gọi sau callback source hiện có thành công.
Tree/chunk/summary/edit owners và snapshot/revision checks giữ nguyên. Không dùng
workspace host/command registry/persistence trong sơ đồ đề xuất dưới đây.

## Workspace model

```mermaid
flowchart TD
  UI[Library / tab strip / Reader / Inspector] --> CMD[Command registry + capability checks]
  CMD --> V[UI workspace state]
  CMD --> AD[Existing domain callback adapters - future integration]
  AD --> D[Current owners: LibraryWorkspace / DocumentReader / Tree / Editors]
  D --> API[Existing API and snapshot/revision guards unchanged]
  V --> P[Versioned local workspace persistence]
```

V là trạng thái trình bày (tab/order/page/panel/focus), D là dữ liệu và mutation
nghiệp vụ. Command có thể thay V mà không gọi API; command domain chỉ đi qua adapter
tới callback hiện có sau user intent. Prototype tự mô phỏng D trong bộ nhớ riêng,
không import module app hoặc gọi API. Production architecture ở đây cần duyệt trước.

## Các lớp state và quyền sở hữu

| Lớp | Nội dung | Persistence / owner đề xuất |
| --- | --- | --- |
| Server/domain | Document, output snapshot, corrected text, revision, tree, generated results | Existing backend và component owners; không mirror thành workspace JSON |
| Workspace shell | Open doc IDs, active ID, pin/order, widths/collapse | Versioned local record, account/workspace namespace; future shell adapter |
| Per-document view | Page, zoom/fit preference, scroll anchor, selection key | Cache view metadata sau revalidation source; không lưu DOM refs/canvas |
| Ephemeral | Modal/menu, focus-return target, hover, drag session, command query, focus mode | Memory only; dismiss khi context invalid; không restore overlay sau reload |
| Draft | Editor text/type + base source/revision | Existing editor owner; memory session; close guard; không persist raw text mặc định |
| Undo history | Local inverse commands có before/after + revision envelope | Session-bound; draft native undo tách saved transaction undo |

Không cần thêm global state package. Tương lai multi-document host là thay đổi
UX architecture đáng kể: trước khi cho vào app phải có lifecycle spike, budget
canvas/memory và route reconciliation. Không được gộp vào Foundation chỉ vì
prototype dùng một object state đơn giản.

## Workspace record v1 (đề xuất)

```json
{
  "schemaVersion": 1,
  "workspaceKey": "account-scope:workspace-id",
  "openTabs": [{"documentId": "id", "pinned": true}],
  "activeDocumentId": "id",
  "panels": {"libraryWidth": 232, "inspectorWidth": 360, "libraryCollapsed": false},
  "views": {"id": {"sourceOutputId": "output-id", "page": 3, "blockId": "block-id", "zoomMode": "fit"}}
}
```

Đây là proposal schema production, không khẳng định backend có workspace API.
Prototype dùng namespace riêng `scanofy.interaction-prototype.v1`, cùng ý tưởng
nhưng schema nhỏ hơn, chỉ seed IDs/metadata; không dùng account hiện tại.

Read: parse/version/type check → account match → document existence/permission →
snapshot match → clamp page/width → restore valid subset. Stale block selection
bị clear; giữ document/page hợp lệ. ID local không là bằng chứng có quyền truy cập.
Malformed/unavailable/quota storage → defaults + notice, không làm app crash.
Persist debounce sau thao tác UI; không serialize OCR text, draft, file bytes,
clipboard, API keys, error responses hoặc generated output. Logout/account switch
clear namespace liên quan; reset workspace có UI confirm, không delete document.
Cross-device sync và tab coordination nhiều browser window là P2 nghiên cứu thêm,
không làm last-write-wins âm thầm để ghi đè người dùng.

## Selection model và nguồn

Selection key: `{documentId, sourceOutputId/sourceFingerprint, blockId, page}`;
node selection bổ sung tree fingerprint. `origin` chỉ dùng để quyết định scroll/focus
(`pdf`, `block-list`, `tree`, `citation`), không sửa ID nguồn. Một action dispatch
selection, các vùng đọc cùng key; render highlight không dispatch ngược gây loop.

PDF scroll/page tracking không đồng nghĩa chọn block mới. Hover region chỉ preview,
click/Enter mới commit selection. Input focus không bị cướp khi background polling.
Zoom/resize transform chỉ thay renderer coordinates, không thay source bbox.
Nếu renderer block offscreen: scroll tới trang → chờ mount/geometry → highlight,
có fallback lỗi. Missing geometry chỉ page-level reference, không suy ra tọa độ.

Prototype key có doc + demo snapshot + block/page; trang là HTML tổng hợp. Không
dùng prototype để chứng minh rotation/CropBox/EXIF/viewport behavior của PDF thật.

## Panels và renderer lifecycle

Desktop: library192–320, inspector280–440; default232/360. Canvas hữu dụng cần≥560.
Khi không đủ width, chuyển overlay mobile/tablet, không ép canvas thành dải hẹp.
Resize pointer capture + clamping; separator keyboard arrows16px, Home/End bounds;
slider “Kích thước panel” là single-pointer alternative. Chỉ persist final width,
không gọi API hoặc refit toàn bộ document mỗi pixel nếu chưa throttle được.

Production phải giữ **một renderer instance cho active document**, view cache nhẹ
cho tab inactive; không mount hai PDF cho desktop/mobile. Khi cần suspend renderer
inactive vì memory, giữ domain/draft owner và restore view qua explicit lifecycle,
không giả rằng CSS hide giải quyết memory. Không unmount Tree/AI để chuyển panel;
giữ key/effect dependencies/abort logic hiện hành. Routing vẫn dùng `/documents/[id]`
cho active doc; browser Back/Forward cần reconcile không duplicate tab/khôi phục
stale state. Prototype không thay URL và không thử giải quyết production router.

## Focus và overlay stack

1. Native input/selection sở hữu phím khi đang nhập, kể cả IME/AltGraph.
2. Modal dialog/sheet trên cùng xử lý Escape/Tab; dismiss trả về trigger hợp lệ.
3. Command palette là modal có named query + actionable results; arrows di chuyển,
   Enter execute; command khả dụng theo context, không auto-save/generate.
4. Nonmodal desktop inspector không trap focus. Mobile modal panel có name, trap,
   inert background, Close44px; source reveal thành công đưa focus về page/region.
5. Dirty editor guard có ưu tiên trước close document tab, không trước mọi click.
   Tab switch giữ draft; reload có native unload guard nếu browser hỗ trợ.

Native text menu không bị chặn khi text đang selected. Menu theo object dùng cùng
action definitions với toolbar/palette, không có hidden destructive shortcut.
Reduced motion làm thay đổi animation, không thay interaction semantics.

## Undo/redo và direct manipulation boundaries

Draft undo = native editor history. Prototype saved undo = per-document stack trong
memory, mỗi save một transaction; redo clear khi có save mới. Không lưu qua reload.
Production undo saved correction phải gửi inverse qua existing revision-checked
endpoint và nhận revision mới; nếu base đã đổi thì báo conflict, không áp before
text lên snapshot khác. Không undo delete/upload/OCR publish/rebuild trong core.
Tree drag chỉ là proposal P2 vì phải dùng move/cycle/depth/revision rules hiện có.
Không chỉnh geometry bằng kéo bounding box trong design scope.

## Data/operation safety

Không có mutation khi hover, preview, resize, pin, close hoặc mở palette. Closing
workspace tab không gọi DELETE. Mọi AI action cần click/Enter explicit, capability
check và thông báo tương ứng; không giả lập AI thành công trong production. Tác vụ
đang chạy cần trạng thái rõ, không hủy background job chỉ vì đóng panel.

Prototype không có network fetch hoặc package dependency; font local. Chọn file chỉ
đọc metadata; kết quả luôn ghi là mẫu mô phỏng. Raw edits/drafts session-only. Không
đăng nhập Heptabase/Linear, không gửi tài liệu người dùng cho bên thứ ba để review.
