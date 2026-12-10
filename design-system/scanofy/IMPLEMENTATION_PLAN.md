# Implementation Plan — Scanofy Design System

09/12/2026 · **DRAFT — chỉ lập kế hoạch, chờ duyệt trước khi sửa source**.

**Bổ sung sau audit interaction:** đọc [IMPLEMENTATION-PLAN.md](IMPLEMENTATION-PLAN.md)
trước file này. Tài liệu mới thêm Stage0 Interaction Design/UX Architecture và tách
workspace tabs/persistence/undo khỏi phạm vi UI foundation cũ. File này giữ vai trò
chi tiết baseline bốn phase; không có phase triển khai production nào đã bắt đầu.

Kế hoạch dùng [Master](MASTER.md), [Components](COMPONENTS.md),
[Library override](pages/library.md), [Reader override](pages/reader.md),
[21 findings](AUDIT.md), `tokens.json` và bằng chứng audit hiện có. Không thay
thiết kế Master bằng kết quả generator mới. Không phase nào đã được thực hiện.

## 1. Mục tiêu và ranh giới

Triển khai lần lượt **Foundation → Shared Components → Page Redesign → QA**,
chia commit nhỏ có thể review/revert. Foundation có ảnh hưởng toàn cục nhưng không
tái bố trí mọi trang; việc thay markup/layout từng màn chỉ ở phase 3.

| Được thay sau khi kế hoạch được duyệt | Giữ nguyên |
| --- | --- |
| CSS variables, font, typography, spacing, shape, interaction styling | API URLs/methods/payloads, backend, OCR/router/pipeline |
| Presentational components, semantic HTML, aria/focus, responsive layout | Fetch/polling/effect dependencies, retry policy, async cancellation |
| Nội dung trợ giúp và cách nhóm công cụ, vẫn truy cập đủ khả năng có sẵn | Domain state và nơi sở hữu state, persistence, corrections/revisions |
| UI state cục bộ cho mở menu/dialog/tab/sheet, nếu cần | Không thêm store/provider quản lý dữ liệu, React Query, Zustand hoặc context domain |
| Test fixtures UI, screenshot assertions, QA documentation | Routes `/` và `/documents/[id]`, query/navigation contracts |

UI state cục bộ là chi tiết trình bày, không phải thay kiến trúc state management.
Không chuyển `preview`, selected block/node, draft, chunks hoặc summaries sang
owner mới chỉ để đổi bố cục. Nếu một thiết kế không làm được trong ranh giới đó,
đánh dấu phần cần tách scope; không âm thầm sửa business logic.

Không sửa `fe/lib/api.ts`, `fe/types/documents.ts`,
`fe/app/api/backend/[...path]/route.ts` hoặc `be/app/**`. Chúng là hợp đồng regression,
không phải đích refactor. Giữ nguyên các điều kiện disabled, guard source/tree,
upload options, publish/rebuild, tính toán geometry, token budget và lịch sử.

### Những giới hạn đã xác định

- **Settings:** chưa có component/route Settings thật, chỉ có nút disabled ở sidebar.
  Phase 3 chỉ chỉnh cách thể hiện entry chưa khả dụng. Không tạo `/settings`, modal
  cấu hình mới, lưu tùy chọn hoặc API mới trong gói này. Màn Settings cần scope riêng.
- **Dark:** phase 1 có đủ tokens và selector `data-theme`; phase 2–4 kiểm tra cả
  hai bảng màu. Light vẫn là default theo Master. Không thêm theme provider,
  localStorage, auto-system mode hoặc UI chuyển theme trước khi có scope preferences.
- **Upload:** không đổi validation, số file được nhận, engine defaults hoặc xử lý
  dropped files. Có thể bổ sung nhãn “Một file mỗi lượt”. Phần audit yêu cầu đổi
  hành vi multi-file/split error provenance được ghi là deferred, không coi đã sửa.
- **Primitive mới không đồng nghĩa feature mới:** Toast/Table/Dropdown được chuẩn
  hóa và kiểm ở fixture; chỉ đưa vào product khi đã có use case tương đương.
  Không chuyển Library list thành data table hoặc thêm toast cho mọi polling tick.

## 2. Baseline và cách làm từng batch

Baseline code: HEAD `d9827b5`. Working tree có thay đổi riêng của người dùng tại
`fe/components/reader/pdf-document-viewer.tsx` (bỏ chữ “Các trang”, giữ aria-label)
và skill files trong `fe/.agents`. Bảo toàn cả hai; không restore/stage lẫn.

Audit hiện có: 30 file đã ghi hash, 15 ảnh UI ở 5 viewport, 54 cặp màu proposal
đạt phép tính contrast. Regression gần nhất ghi nhận 26 browser tests; con số này
là mốc lịch sử, phải chạy lại khi bắt đầu thực thi. Không coi ảnh fixture cũ hoặc
palette check là chứng nhận accessibility/visual acceptance cho app mới.

Trước phase 1, sau khi được duyệt:

1. Chụp baseline mới từ fixture riêng: Library/upload, PDF/image, context/tree/edit,
   summary ready/error/history. Cố định giờ, dữ liệu, viewport, DPR, font readiness.
2. Chạy lint/build và bộ browser hiện hành, ghi lỗi có sẵn riêng. Dùng backend test
   fixture/SQLite/provider giả lập; không gọi OCR/API trả phí hoặc sửa `.env` thật.
3. Đọc Next docs được cài theo `fe/AGENTS.md` trước khi viết code; không áp pattern
   Next phiên bản khác hoặc thêm client boundary cho root layout không cần thiết.
4. Mỗi batch chỉ nhận file allowlist bên dưới. Review diff: style/markup so với
   callback/effect/domain behavior. Commit riêng foundation, primitives, từng page.
5. Pass gate từng batch mới đi tiếp. Phase 4 là nghiệm thu tổng; QA cần thiết vẫn
   chạy từ phase 1, không dồn phát hiện lỗi tới cuối dự án.

## 3. Dependencies hiện tại

```mermaid
flowchart TD
  R[RootLayout + globals.css] --> L[LibraryWorkspace]
  R --> D[DocumentReader]
  S[AppSidebar + StatusBadge] --> L
  S --> D
  L --> U[UploadPanel]
  U --> O[ProcessingOptionsFields]
  D --> P[ProcessingTools]
  P --> O
  D --> V[PDF / Image viewer]
  V --> G[BlockRegion + SpanRegions]
  V --> T[PageThumbnail]
  D --> C[DocumentContextPanel]
  C --> E[BlockEditor]
  C --> H[DocumentTreePanel]
  H --> HE[TreeNodeEditor]
  H --> K[NodeChunkPanel]
  K --> A[NodeSummaryPanel]
```

`DocumentList` và `ProcessingPanel` chưa thấy consumer hiện hành: không đưa chúng
thành đích redesign mặc định, không xóa chỉ vì không thấy import trong một lượt search.
Xác minh references/dynamic imports trước khi quyết định dọn, và tách khỏi batch UI chính.

### Nơi sở hữu dữ liệu và phần phụ thuộc nhạy cảm

| Owner | Trạng thái/luồng cần giữ | Hệ quả với thiết kế |
| --- | --- | --- |
| LibraryWorkspace | documents/query/filter/file/options, upload/delete, polling5s | Shared fields phải nhận nguyên value/onChange; không thêm filter/sort/pagination |
| DocumentReader | preview/page/selectedBlock, overlays/filter, correction, polling2s khi cần | Shell/header đổi không remount viewer hoặc thay callback navigation |
| PdfDocumentViewer | PDF lifecycle, zoom, page refs, observers, thumbnail focus | CSS height/width đổi cần kiểm fit/scroll; không sửa transform/raster logic |
| DocumentContextPanel | Outline và block detail; editor identity theo block/revision | Đổi pane không reset draft hoặc mất nguồn đang chọn |
| DocumentTreePanel | chosenNodeId/editing/result/revision, abort/generation guards | Không chuyển state sang inspector để làm tabs; không unmount tree khi ẩn pane |
| NodeChunkPanel → NodeSummaryPanel | Load theo snapshot/set, generation chỉ khi click | Ẩn/show pane không tạo thêm POST, không làm mount churn/fetch lặp |
| ProcessingOptionsFields | Engine catalog và unavailable/input support | Cùng component dùng cả Upload/Reprocess, phải migrate một lần và test hai consumer |

### Dependencies theo thứ tự xây

```mermaid
flowchart LR
  F[1. Tokens + font + states] --> B[2A. Button / fields / badge / feedback]
  B --> X[2B. Overlay / focus / tabs]
  B --> SL[3A-B. Shell + Library + Upload]
  X --> SL
  X --> RD[3C-D. Reader + Inspector]
  B --> RD
  RD --> Q[4. Visual + responsive + a11y + functional sign-off]
  SL --> Q
```

Dialog/focus là prerequisite cho delete dialog, nav mobile và Inspector sheet.
Field primitives là prerequisite cho engine options, tree editor và OCR editor.
Reader layout không bắt đầu trước khi kiểm được overlay focus/mount contract.

## 4. Phase 1 — Design Foundation

### 1A. Tokens và cơ chế tương thích

- Dùng tên semantic hiện tại, bổ sung `secondary-foreground`, `primary-pressed`,
  type/spacing/radius/elevation/motion/size aliases đúng `tokens.json`.
- Tách token variables vào `fe/app/design-tokens.css`; import qua globals, map
  sang Tailwind v4 trong `@theme inline`. Không import JSON runtime vào mọi component.
- `tokens.json` là nguồn spec; CSS là implementation. Kiểm parity bằng script nhỏ
  đọc spec/CSS, không cần token generator/package mới.
- Duy trì class `scanofy-control` trong giai đoạn chuyển tiếp, đổi radius qua token.
  Không global override mọi `rounded-*`/`border-*` bằng `!important`.
- Colors light và dark cùng đủ semantic keys; `[data-theme="dark"]` là selector
  test/preview. Không tự đổi default theme của sản phẩm.
- PDF/ảnh là source surface đặc biệt: trắng gốc và color không bị invert/ảnh hưởng
  dark canvas. Nếu cần hardening rule, chỉ thêm class cho surface wrapper, không đổi
  BlockRegion geometry hoặc PDF rendering code.

### 1B. Font và typography

- Dùng `next/font/local` và Inter Variable đang có trong `design-system/scanofy/assets`;
  copy font cùng OFL vào `fe/app/fonts/`. Không cần tải font trong production build.
- RootLayout vẫn là server layout, giữ metadata/lang. Đổi CSS variable font, weight
  roles400/500/600, type scale và Vietnamese glyph checks theo Master.
- Thay reset `font: inherit` đang đè utility bằng reset đặt đúng layer, giữ family
  mà không vô hiệu size/weight/line-height ở control. Kiểm computed styles thực tế.
- Không đổi font trong bản PDF gốc; OCR reflow và UI mới dùng Inter.

### 1C. Geometry UI và states

- Spacing base4; radius control6/row4/surface8; shadow chỉ cho overlay/page.
- Focus2px/offset2, selected/hover/pressed/disabled/loading theo semantic tokens.
- Motion120/160/200ms có vai trò, reduced motion không smooth-scroll/animation dư.
- Không tái bố trí shell, đổi page content hoặc thêm shared component trong phase này.

### File allowlist Phase 1

| File | Thay đổi dự kiến |
| --- | --- |
| `fe/app/globals.css` | Layer/reset, @theme aliases, global typography/focus/motion; giữ compat class |
| `fe/app/layout.tsx` | Inter local font, CSS variable; không thêm domain provider |
| `fe/app/design-tokens.css` **mới** | Light/dark variables, type/spacing/shape/elevation tokens |
| `fe/app/fonts/Inter-variable.ttf`, `fe/app/fonts/Inter-OFL.txt` **mới** | Copy asset/license đã có, không thêm package |
| `fe/components/reader/pdf-document-viewer.tsx`, `image-document-viewer.tsx` **có điều kiện** | Chỉ class source surface nếu cần để dark không đổi màu tài liệu |
| `scripts/check-frontend-design-tokens.py` **mới** | Token parity/contrast/known exceptions, dùng Python sẵn có |
| `fe/tests/design-foundation.spec.ts` **mới** | Computed styles, focus/reduced-motion, explicit light/dark, source surface |
| `SCANOFY_DESIGN.md` | Sau duyệt: thêm chỉ dẫn spec hiện hành, không viết lại lịch sử audit |

### Gate Phase 1

- Token parity không thiếu semantic key; 54 cặp màu spec vẫn đạt; màu trên nền UI
  thực được spot-check, đặc biệt input/focus. Không tuyên bố cả app dark đạt ở đây.
- Control desktop font-size/weight/line-height đúng role, input mobile≥16px;
  Vietnamese có glyph/metric đồng nhất, fallback/loading không gây clipping.
- App vẫn mở hai route; upload/reader layout chưa bị tổ chức lại. PDF/image giữ màu,
  bbox radius0; header/title không bị cắt vì font metrics mới.
- Lint/build, foundation tests và browser regression hiện hành qua; không đổi API
  contract. Chấp nhận ảnh thay font/shape/màu sau review, không auto-update baseline.

Rủi ro lớn nhất: ảnh hưởng toàn cục từ font/reset. Tách commit tokens và font/reset
nếu diff quá rộng; không chữa layout bằng giảm type scale trái Master.

## 5. Phase 2 — Shared Components

### Nguyên tắc tái sử dụng

Giữ React19/Tailwind4/Lucide hiện có. Reuse StatusBadge, native fields, details và
Playwright. Không tự cài shadcn/Radix/Headless UI, clsx, class-variance-authority,
toast package, data-table package hoặc Storybook. Variant map bằng TypeScript/CSS
có sẵn đủ cho phạm vi đầu tiên.

Các primitive không fetch, không biết OCR/document ID, không chứa business labels
hoặc API errors mapper. Giữ native props/ref, form submit behavior và keyboard.
Button mặc định `type="button"`; tại submit consumer phải ghi `type="submit"` như
trước. Không làm mất `disabled`, aria attributes hoặc hidden file-input label.

### 2A. Controls và feedback

| Primitive / file dự kiến trong `fe/components/ui/` | Tái sử dụng / consumer | Yêu cầu chính |
| --- | --- | --- |
| `button.tsx`, `icon-button.tsx` **mới** | Existing buttons/Lucide; mọi action | Primary/secondary/ghost/danger; loading width ổn định; native disabled |
| `input.tsx`, `textarea.tsx`, `select.tsx`, `field.tsx` **mới** | Native controls; search/upload/editor/options | Controlled/uncontrolled đúng props; label/helper/error IDs, forward ref |
| `badge.tsx` **mới**, `status-badge.tsx` **sửa** | StatusBadge giữ statusStyles/documentStatusLabel mapping | Badge chỉ lo hình thức; không đổi ý nghĩa status/processing |
| `skeleton.tsx`, `loading-state.tsx` **mới** | Skeleton/spinner hiện có | Không progress giả; aria-hidden skeleton, status đúng thời điểm |
| `empty-state.tsx`, `error-state.tsx`, `inline-notice.tsx` **mới** | Library/Reader/tree/AI states | Có slot/action từ consumer; không tự retry hoặc reset form |

### 2B. Navigation, overlays và data presentation

| Primitive / file dự kiến | Phương án không dependency mới | Giới hạn |
| --- | --- | --- |
| `dialog.tsx` | Native dialog cho modal; wrapper controlled open/close, name, Escape, return focus | Chỉ thử thay window.confirm sau khi focus/cancel callback contract qua test |
| `popover.tsx` | Native popover cho nội dung hỗ trợ; capability check và vị trí theo trigger | Fallback phải truy cập được; không sao chép logic floating phức tạp |
| `dropdown.tsx` | Action disclosure dùng buttons/links semantic, keyboard/focus/Escape | Select lựa chọn giá trị vẫn là native Select; không role=menu nếu chưa đủ menu keyboard pattern |
| `tooltip.tsx` | Hover+focus, aria-describedby, Escape; text-only | Không để nội dung/hành động thiết yếu chỉ trong tooltip; touch có cách khác |
| `tabs.tsx` | Controlled value/onValueChange, roving focus, aria tabs/panels | Default giữ panel mounted; không dùng cho mode chưa có route/feature |
| `table.tsx` | Semantic table/caption/th/scope, styling | Không sorting/filtering/pagination; Library tiếp tục là list |
| `toast.tsx` | Presentational controlled notification, close callback từ consumer | Không event bus/provider/store, không thay inline error/draft bằng toast |

Nếu popover/dialog native không đáp ứng browser/focus acceptance, ghi rõ blocker
và phương án tối thiểu trước khi chọn dependency. Không tự thêm một package chỉ
để hoàn tất checklist. Tooltip/Dropdown/Toast/Table chưa có consumer phù hợp được
kiểm ở fixture; không ép vào product để “dùng đủ component”.

### File và cách tích hợp Phase 2

- Tạo/sửa các file ui liệt kê ở trên; có thể thêm `ui/overlay-utils.ts` cho focus,
  dismiss và event cleanup, không chạm domain state.
- `fe/tests/ui-primitives.spec.ts` và `fe/tests/support/ui-harness.mjs` **mới**:
  harness tạo Next fixture app tạm trong `tmp/design-system-ui-*`, dùng Next/React
  đã cài, import đúng primitive nguồn và chạy trên cổng test riêng. Không thêm
  route hoặc nhánh test-only vào `fe/app`, không cài dependency cho harness.
- Spike đầu Phase2 phải chứng minh harness compile/import primitives thật với
  alias/dependency resolution đúng, rồi mới mở rộng matrix. Fixture app tạm là
  công cụ test, không thuộc routes sản phẩm. Không hand-copy HTML/CSS để giả là
  đã kiểm React component. Nếu harness không chạy được với tooling hiện có, gate
  primitive đó còn pending; không tự cài thêm bundler hoặc chuyển sang DOM mock.
- Chỉ migrate `StatusBadge` và một vài control tại consumer thật ít rủi ro để kiểm
  props. Page-wide migration thuộc phase3; không đổi cả frontend trong phase2.
- Không thêm public/test-only app route. Không sửa package/lockfile mặc định.

### Gate Phase 2

- Native form behavior/keyboard/ref/aria giữ đủ; Click/Enter/Space không submit trùng.
- Modal có initial focus, trap khi modal, Escape/cancel, focus restoration; popover/
  dropdown không tạo trap sai. Tabs ẩn panel không làm mất draft/remount effects.
- Tất cả state theo Master được quan sát light/dark/keyboard/coarse pointer;
  text/control contrast, hit target và reduced motion qua kiểm thực tế.
- Toast không che focus/CTA hoặc chỉ hiện quá ngắn; error cần thao tác vẫn inline.
- Components không import `lib/api` hoặc documents domain types; không có dependency
  mới. Lint/build + targeted primitive tests + regressions của consumer đã migrate qua.

## 6. Phase 3 — Page Redesign theo lát cắt

Mỗi lát cắt có ảnh trước/sau, file allowlist và gate riêng. Không bắt đầu Library
và Reader cùng một commit. Không sửa route files chỉ để dồn layout vào chỗ mới.

### 3A. Application Shell

**Files:** `fe/components/shell/app-sidebar.tsx`,
`fe/components/library/library-workspace.tsx`,
`fe/components/reader/document-reader.tsx`.
Thêm `shell/workspace-header.tsx`, `shell/mobile-navigation.tsx` nếu thực sự reuse;
chưa cần tách AppShell lớn hoặc thay cấu trúc data owners.

- Sidebar232, header56, hierarchy/spacing/icon theo Master; Library link về `/`.
- Skip link trỏ main có ID ổn định, Reader filename thành h1 visual14.
- Mobile navigation có menu và đường về Library. Nút search/shortcut chưa hoạt
  động không được hứa Ctrl/⌘K; future features giữ nhãn chưa khả dụng gọn.
- ModeSwitcher không giả tương tác; không tạo route Tri thức/Luyện tập/Settings.

**Gate:** current navigation đúng, back route không đổi, header không che focus,
mobile đủ44px, chỉ một main/h1 đúng nghĩa; không đụng fetch/effect/router handlers.

### 3B. Library và Upload

**Files:** `library/library-workspace.tsx`, `upload-panel.tsx`,
`processing-options-fields.tsx`; `reader/processing-tools.tsx` chỉ vì dùng cùng
options component. Dùng existing `status-badge.tsx` đã chuẩn hóa.

- Layout max1120, rows64, search/filter cùng hàng desktop, wrap mobile; full-name
  disclosure thay title-only. Không thay điều kiện visible/filter/sort hoặc polling.
- Upload chỉ một surface có biên; auto là default, engine/fallback ở disclosure;
  không thay options values/onChange hoặc engine compatibility/unavailable logic.
- Giữ selected file/draft khi lỗi như luồng hiện có. Empty/search-no-results dùng
  đúng copy và action gọi setter đã có; không thêm upload khi chỉ lọc rỗng.
- Delete dialog dùng primitive nếu đã đạt gate2, vẫn gọi callback delete hiện tại
  đúng một lần sau confirm; cancel không gửi DELETE. Không tự thay điều kiện disable.
- Shared error state hiện dùng chung trong Library: chưa split error provenance.
  Không đặt một lỗi chung vào sai form chỉ để giống mockup.

**Gate:** upload bytes/options/navigation, manual engine/fallback, delete confirm/
cancel/failure, query/filter/refresh không đổi; tên dài/mobile/empty/error/loading
đúng; test upload và API client hiện hành qua. Không đổi cách nhận multi-file hoặc
thêm validation mới trong batch UI. A16 chỉ đóng phần hình thức phù hợp.

### 3C. Document Reader, nguồn và responsive frame

**Files:** `reader/document-reader.tsx`, `document-context-panel.tsx`,
`pdf-document-viewer.tsx`, `image-document-viewer.tsx`, `page-thumbnail.tsx`,
`overlay-controls.tsx`; thêm `reader/inspector-frame.tsx` nếu cần reuse.

- Giữ viewer instance, observer/ref/canvas lifecycle. Chỉ đổi chrome, toolbar,
  responsive dimensions và presentation của panes.
- ≥1280px mở inspector360 khi vùng tài liệu còn≥560px; 1024–1279 ưu tiên ẩn/thu
  global nav, context drawer; <768 dùng sheet. Quyết định theo available width,
  không chỉ CSS breakpoint. Viewer height theo vùng khả dụng/dvh, không magic offset.
- Một inspector subtree duy nhất tồn tại qua resize/open/close. Không render hai
  bản tree/AI cho desktop/mobile, không key theo viewport và không conditional-unmount
  domain subtree khi đóng drawer/tab. Focus/scroll được xử lý ở presentation frame.
- Khi chọn citation ở sheet: sau callback source navigation hiện có thành công,
  thu context và đưa bản gốc vào vùng nhìn. Không bỏ token check hoặc đổi selected
  block chỉ để đóng sheet; nếu callback không báo thành công, không đóng như thể đã mở nguồn.
- Span/debug/options chuyển vào nâng cao; không đổi hiddenTypes/showSpans semantics,
  filtered source reveal hoặc khả năng chọn vùng không có bbox.

**Gate:** PDF/ảnh/thumbnail vẫn đúng ở zoom/fit/rotation/CropBox/EXIF/DPR2; resize
không mất page/selection/draft hoặc thêm fetch/POST ngoài luồng. Citation tới đúng
block và nhìn thấy; Escape/focus restore/scroll lock/drawer resize đều qua test.
Giữ chỉnh sửa nút thumbnail người dùng đã có.

### 3D. Inspector, tree, editors và AI presentation

**Files:** `document-context-panel.tsx`, `document-tree-panel.tsx`,
`tree-node-editor.tsx`, `block-editor.tsx`, `node-chunk-panel.tsx`,
`node-summary-panel.tsx`, `processing-tools.tsx`.

- Primitives thay classes lặp; section/list thay card lồng nhau, source reference
  dạng text action, typography reading16/27, caption chỉ metadata ngắn.
- Nâng cao chứa engine, raw chunks, bbox/span/revision/model metadata; không bỏ
  tool có sẵn hoặc đổi chuỗi chuẩn bị nội dung → tạo tóm tắt của backend.
- Tabs theo nhiệm vụ chỉ được dùng khi composition giữ owner/state/mount hiện tại.
  `NodeChunkPanel` hiện nằm trong `DocumentTreePanel` và cần chosenNode: không
  chuyển chosenNode/fetch/effect sang parent. Nếu chưa thể trình bày AI ở tab riêng
  mà không làm thay đổi lifecycle, giữ composition và làm progressive disclosure
  trước; phần tách tab được ghi pending, không “hoàn tất” A09 bằng cách phá ranh giới.
- Corrections/tree draft, manual rebuild confirm, source/tree conflict, stale/history
  labels và provider429 giữ nguyên logic. Error recovery không biến thành auto retry.

**Gate:** không mất draft khi mở/đóng pane/resize, một nguồn selected nhất quán,
summary cache/history unchanged, count POST không tăng vì layout/Tab, show stale
không mở nhầm nguồn. Tests editing/hierarchy/tree-editing/chunks/summary đều qua.

### 3E. Settings và legacy

**File hiện có:** `shell/app-sidebar.tsx` — chỉ presentation entry disabled/future.
Không tạo Settings page, settings state hoặc persistence. Dark selector trong QA
không là tính năng Settings. Nếu muốn Settings thật, cần scope được duyệt riêng;
không coi việc đổi tên entry là đã xây xong Settings.

`document-list.tsx`/`processing-panel.tsx`: reference audit, rồi ghi đề xuất keep/
deprecate. Không xóa trong phase3 mặc định, không sửa component không được render
để báo tiến độ. Dọn legacy chỉ thành commit riêng nếu được chấp thuận trong scope.

## 7. Phase 4 — Quality Assurance và sign-off

### File kiểm thử dự kiến

| File hiện có / mới | Kiểm gì |
| --- | --- |
| `fe/playwright.config.ts` | Nếu cần: projects/viewport/snapshot config, không sửa command sản phẩm |
| `fe/tests/visual-regression.spec.ts` **mới** | Route/state snapshots có fixture/time/font ổn định |
| `fe/tests/accessibility.spec.ts` **mới** | Keyboard/focus/landmarks/names/contrast assertions bằng Playwright sẵn có |
| `fe/tests/design-foundation.spec.ts`, `ui-primitives.spec.ts` | Chạy lại gate1/2 ở light/dark |
| `fe/tests/viewer.spec.ts` | Giữ geometry/rotation/resize/virtualization; thêm responsive pane expectations |
| `editing.spec.ts`, `hierarchy.spec.ts`, `tree-editing.spec.ts` | Correction/conflict/rebuild/draft/source navigation |
| `node-chunks.spec.ts`, `node-summary.spec.ts` | Explicit request/cache/citations/stale/history/provider errors |
| `upload.spec.ts`, `api-client.spec.ts` | Bytes/options/request methods/status/error preservation |
| `fe/tests/__screenshots__/` **mới** | Baselines đã review, không cập nhật tự động để che lỗi |
| `design-system/scanofy/QA_REPORT.md` **mới sau thực thi** | Kết quả PASS/FAIL/pending + bằng chứng theo finding |

Không cần sửa `be/tests/serve_viewer_backend.py` mặc định: reuse fixture sẵn có,
mock responses ở Playwright cho edge cases. Không viết app route phục vụ tests.
Không thêm axe dependency tự động; nếu sau này dùng, nêu lý do ở review riêng.

### Ma trận nghiệm thu

| Trục | Ca bắt buộc | Điều kiện đạt |
| --- | --- | --- |
| Visual | Library empty/list/no-results/upload; Reader PDF/image/tree/edit/AI/history/error | Review ảnh theo Master/overrides; không approve diff chỉ vì test chạy xanh |
| Responsive | 320,390,768,1024,1280,1440px; landscape height568; DPR1/2 theo geometry | Không document overflow ngang; PDF internal pan hợp lệ; control không chồng hoặc clip |
| Theme | Light default + dark explicit | UI text/control/focus đạt contrast; PDF gốc không invert; các semantic colors không raw amber |
| Typography | Vietnamese, long filenames/headings, OCR dài, font loading, zoom200% | Không mất dấu/clipping/CTA; measured roles đúng, input mobile≥16px |
| Keyboard/a11y | Skip link, tabs, disclosures, upload label, dialog/menu/sheet close/restore | Name/role/value đúng, order hợp lý, không trap ngoài modal hoặc che focus |
| Screen reader | NVDA trên Windows với browser phù hợp trong môi trường hiện có | Thao tác chính và notices có nghĩa; ghi manual result, không suy ra từ aria count |
| Motion | prefers-reduced-motion | Không smooth-scroll/stagger/shimmer dư; loading vẫn hiểu được |
| Functional | Upload/retry/delete/options, processing, viewer/source, corrections/tree, AI/history | API payload/status/guards/polling giữ nguyên; error/stale giữ draft và bản gốc |
| Request lifecycle | Mở/đóng tab/sheet, resize, navigate, reload | Không thêm POST/generation; GET không tăng do remount mới so với baseline cùng thao tác |
| Render lifecycle | PDF scroll, viewport culling, overlay visibility | Không nhân đôi canvas/observer/subscription; không đổi rotation/CropBox/EXIF transforms |

Chạy `npm run lint`, `npm run build`, `npm run test:viewer` trong `fe`.
Backend suite chỉ cần nếu phát hiện thay đổi ngoài phạm vi hoặc lỗi nghi ngờ contract;
không chạy model benchmark để nghiệm thu CSS. Build font local phải không cần tải
Google Font. Nếu Turbopack gặp lỗi process như phiên audit, ghi môi trường và dùng
tham số test/webpack tạm khi phù hợp, không âm thầm sửa Next config/package.

Mục tiêu accessibility WCAG2.2 AA, không chứng nhận bằng vài assertion. Focus2px
là chuẩn thiết kế; không gọi yêu cầu Focus Appearance AAA thành AA. Hit target44px
là chuẩn touch sản phẩm; overlay geometry dùng source list làm alternative.

### Release gate

- 26 regression cases lịch sử hoặc phiên bản thay thế tương đương phải qua; không
  bỏ assertion behavior cũ chỉ vì markup thay đổi. Baseline mới có reviewer xác nhận.
- Không còn P1 nằm trong scope đang mở; finding deferred phải được liệt kê rõ.
- Toàn bộ implementation diff không có API/backend/route/store changes; không có
  dependency mới hoặc global handler không được duyệt.
- QA report phân biệt “đã áp dụng”, “đã kiểm”, “pending”, “ngoài scope”. Không đánh
  dấu 21/21 hoàn tất nếu A16 behavior và A19 cleanup vẫn được hoãn có chủ đích.

## 8. Mapping đầy đủ 21 findings

| Finding | Dependency | Phase/batch | Bằng chứng đóng / trạng thái dự kiến |
| --- | --- | --- | --- |
| A01 Font reset | Token/type roles → fields/buttons → consumers | 1B,2A,4 | Computed role size/weight/line-height đúng ở primitive và page |
| A02 Reader h1 | Header semantic giữ filename contract | 3A,4 | Một h1 có nghĩa, visual14/20, filename không mất accessible text |
| A03 Breakpoint mismatch | Shell sizing → InspectorFrame → viewer fit | 3A,3C,4 | 1024/1280 đủ vùng đọc, context không bị xếp sau PDF dài |
| A04 Mobile context | Dialog/focus → stable mounted inspector → source callback | 2B,3C-D,4 | Sheet/context tới nguồn nhìn thấy, close/return focus, không reset state |
| A05 Target sizes | Size tokens → primitives → toolbar/tree/citations | 1C,2,3C-D,4 | Touch44px controls; bbox giữ chính xác + alternative source list |
| A06 Control contrast | Semantic border roles → fields → actual backgrounds | 1A,2A,4 | Required control/focus boundary3:1, không làm mọi divider đậm |
| A07 Skip/focus | Global focus → overlay behavior → shell/main target | 1C,2B,3A,4 | Skip link/manual keyboard và sticky focus checks |
| A08 Pill overuse | Radius tokens → compat class → remove page hardcodes | 1C,2,3,4 | Không rounded-full ngoài exceptions được ghi; không broad !important |
| A09 Nested cards | Section primitives → composition/mount constraints | 2,3D,4 | Giảm wrapper/card, task hierarchy rõ; tab separation conditional nếu không đổi state owner |
| A10 Upload complexity | Select/disclosure → shared options with reprocess | 2A,3B,4 | Advanced đóng mặc định, values/fallback behavior không đổi |
| A11 AI hierarchy | Reading roles → result/citation presentation | 1B,3D,4 | Reading16/27, evidence readable, metadata phụ; sources/history đúng |
| A12 Dead nav/shortcut | Nav link/icon contracts → shell | 2,3A/E,4 | Existing route links hoạt động, không shortcut giả; Settings không giả thành page mới |
| A13 Fake mode switch | Available feature boundary → tab contract | 2B,3A,4 | Không span giả button; không thêm route/mode chưa tồn tại |
| A14 Token gaps | Semantic map → consumer color migration | 1A,3C-D,4 | Không raw amber/on-primary mismatch; kiểm dark actual backgrounds |
| A15 Long-name access | Tooltip/disclosure → row/header | 2B,3A-B,4 | Full name truy cập keyboard/touch, không chỉ title-hover |
| A16 Error/drop/delete UX | Feedback/dialog primitives → existing error/callback owners | 2,3B,4 | **Partial:** dialog/copy/styles; split error provenance, multi-file behavior deferred vì đổi logic |
| A17 Fixed reader height | Shell geometry → viewer layout/observers | 3C,4 | Height568/zoom200%, không clip toolbar; scroll/fit/source vẫn đúng |
| A18 Competing specs | Approval → spec precedence/docs links | 1A,4 | Old doc trỏ Master sau duyệt; token parity check, không sửa lịch sử audit |
| A19 Legacy/duplication | Import inventory → primitives → consumers | 2,3E,4 | Duplication giảm; **cleanup legacy deferred**, không xóa mà thiếu reference review |
| A20 Theme/tokens | Foundation aliases → primitives → consumers | 1A-C,2-4 | Light/dark token parity + UI QA; preference UI/persistence ngoài scope |
| A21 Vietnamese font | Existing Inter/OFL asset → local font → metrics | 1B,4 | Inter Vietnamese loaded, đúng glyph/role; PDF font không đổi |

## 9. Risk register và rollback

| Rủi ro | Mức | Giảm thiểu / rollback |
| --- | --- | --- |
| Reset/font đổi mọi control, wrap và fit khác | Cao | Tách commit foundation; measured styles + visual diff; revert font/reset riêng nếu cần |
| Dark selector nhuộm PDF/page source | Cao | Source white surface exception, screenshot PDF/image light/dark; không filter/invert |
| Drawer/tabs remount tree/AI làm mất draft/gọi lại API | Cao | Một subtree, giữ owner/key/effects; lifecycle tests; nếu không đáp ứng thì hoãn tách tab |
| Move DOM/portal làm sai observer root/scroll refs | Cao | Không đổi viewer root/ref contract; regression fit/culling/source; không duplicate viewer |
| Dialog thay confirm làm delete chạy sớm/hai lần | Cao | Test confirm/cancel/Enter/async disabled; giữ callback guard; revert chỉ dialog integration |
| Native overlay support/focus trên browser khác | Vừa–cao | Target browser matrix, feature checks; không thêm dependency trước khi có lý do cụ thể |
| Primitive mất native props/ref/form behavior | Cao | Consumer thật + keyboard/form tests; không tự render generic div thay control |
| CSS class cũ và tokens mới cùng tồn tại | Vừa | Compat có thời hạn tới phase3, token scan exceptions rõ; không patch CSS toàn cục |
| Error/Toast che chi tiết hoặc gây announce lặp | Vừa | Inline error giữ nguyên; toast controlled, không subscribe vào polling; screen reader smoke |
| Scope nở sang Settings/theme persistence/API validation | Cao | Không tạo routes/store/backend; deferred register A16/Settings; dừng nhánh vượt scope |
| Golden screenshots bị dùng để hợp thức hóa regression | Cao | Review behavior trước update ảnh; fixture/time/fonts deterministic; giữ source assertions |
| Đè chỉnh sửa PDF viewer của người dùng | Cao | Chụp baseline working diff; không restore file; patch chỉ dòng đã cần và review riêng |

Rollback theo commit đơn vị: Foundation1A/1B/1C → primitives2A/2B → shell3A →
library/upload3B → reader3C → inspector3D. Không rollback cả working tree hoặc
động tới `.env`, user files, database hoặc OCR artifacts. QA là gate của từng commit,
không phải một commit lớn làm mất khả năng truy nguyên.

## 10. Phạm vi cần duyệt và kết quả của lần lập kế hoạch này

Cần duyệt kế hoạch 4 phase và các ranh giới đã nêu, đặc biệt: UI state cục bộ chỉ
cho presentation; Settings thật chưa làm; dark chưa có preferences; A16 behavior/
A19 cleanup hoãn; composition Inspector chỉ đổi khi bảo toàn lifecycle.

Sau duyệt bắt đầu **Phase1**, không đồng thời thực hiện cả Phase2–3. Cuối mỗi phase
báo file đã đổi, bằng chứng gate, rủi ro/pending và diff đủ để review trước bước kế.
Không có thời lượng cam kết ở đây: overlay/lifecycle spike và baseline runtime cần
được xác minh trước khi ước lượng triển khai đáng tin cậy.

Lần này chỉ thêm tài liệu plan và link từ mục lục/review; không sửa source, package,
lockfile, routes hoặc backend, không chạy model/API, không tự tick checklist thực thi.

### Cách sử dụng skill ở bước kế hoạch

Tra cứu `ui-ux-pro-max` theo concern thay vì regenerate toàn bộ Master: modal/focus
và html-tailwind keyboard. Kết quả stack về focus-visible phù hợp với primitives.
Hai query `modal focus trap` → retry `focus trap dialog` chỉ trả generic focus
appearance/states, **không có verified match cho focus trapping**; không dùng chúng
để chứng minh dialog implementation đúng. Hợp đồng dialog/focus lấy từ Master;
khả năng native phải được kiểm trên runtime ở Phase2. Không cài thêm package hoặc
ghi đè Master bằng output search.
