# Interaction Stage và kế hoạch triển khai hợp nhất

## Sửa độ tương đồng prototype — 11/12/2026

- [x] Đối chiếu trực tiếp ảnh/mã prototype với bản production trước.
- [x] Full-width canvas; header54/toolbar46/catalog278; bỏ chrome Reader trong Canvas.
- [x] Card tự cao, title nội dung, citation inline, tabs underline, companion400px.
- [x] Test đo bố cục theo prototype; full regression45/45 PASS, visual6/6 và smoke3 engine.
- [x] Lint, typecheck, production Webpack build PASS; ảnh before/after và kết quả ở evidence/canvas-alignment.

[So sánh và phạm vi còn khác prototype](CANVAS-PROTOTYPE-ALIGNMENT.md).

## Production Canvas — được duyệt 11/12/2026

Người dùng yêu cầu tích hợp canvas vào frontend thật, giữ OCR pipeline và API.
Phạm vi này thay thế giới hạn prototype-only trong các ghi chú lịch sử bên dưới.

- [x] Canvas trong route Reader hiện có; catalog đoạn OCR và kết quả AI đã lưu.
- [x] Đưa kết quả Summary/Learning lên canvas, kéo thả/click thêm đoạn trích,
  đọc đầy đủ, chọn nhiều, pan/zoom/fit, thu gọn, di chuyển bằng phím/tọa độ.
- [x] Source companion dùng lại một PDF renderer; giữ source guards và bản nháp.
- [x] Đường nguồn tự động khác đường liên quan thủ công; bỏ placement không xóa nguồn.
- [x] Undo/redo bố cục trong phiên; lưu metadata theo user/document/source snapshot.
- [x] Light/dark, mobile có nút thêm thay drag, mở nguồn thay canvas trên màn hẹp.
- [x] 44/44 regression browser; smoke chỉ đọc 3 tài liệu thật Vintern/PaddleOCR/MinerU.
- [x] Lint, typecheck và production Webpack build PASS; [nghiệm thu và ảnh](CANVAS-INTEGRATION-QA.md).

Không thêm dependency, route hay endpoint; production backend, contracts và OCR
không đổi. Tạo AI tiếp tục dùng owners/callbacks hiện có trong Trình đọc. Chưa có
multi-document board/tabs, note editor, AI từ nhóm block tùy ý hoặc đồng bộ bố cục
qua backend. Không đưa bộ sinh kết quả mẫu của prototype vào ứng dụng.

## Canvas prototype được yêu cầu — 11/12/2026

- [x] Prototype riêng: kéo đoạn trích/kết quả AI, pan/zoom, chọn nhiều, nguồn đúng
  document/snapshot/page/block, nguồn độc lập với placement, manual link riêng.
- [x] Lối bấm/keyboard cho drag, context menu, undo/redo bố cục, source dock mobile,
  metadata persistence có registry version; 22/22 browser checks, không API/OCR.
- [x] Người dùng duyệt tích hợp canvas vào frontend; scope production ghi ở trên.

Ở thời điểm tạo prototype chưa có phê duyệt production. Phê duyệt mới ghi ở trên;
[prototype và dữ liệu mẫu](prototype/canvas/README.md) vẫn được giữ riêng.

## Review bố cục workspace — 10/12/2026

- [x] Đối chiếu feedback “mọi tính năng trong panel phải” với nesting thực tế.
- [x] Đề xuất Explorer / Workbench / source companion / Inspector theo ngữ cảnh.
- [x] Prototype v2 thao tác thật, 14/14 browser checks; không API/OCR hoặc app change.
- [ ] Review hướng phân vùng trước khi tích hợp single-document workbench (A).
- [ ] Sau A ổn định mới review multi-document host (B) và contextual layer (C).

Xem [đề xuất](WORKSPACE-RESTRUCTURE.md) và [prototype](prototype/workspace-v2/index.html).
Đây là review candidate, không ghi đè page override hay mở rộng production scope
ngầm. Phần triển khai đã duyệt trước đây tiếp tục được ghi bên dưới.

09/12/2026 · **Production scope đã duyệt: Foundation, Application Shell và Document Reader & Inspector.**

Scope tiếp theo do người dùng yêu cầu hoàn thiện roadmap tuần 6–7: metric hierarchy
và tác vụ AI theo node, API bổ sung/history/export. Không đổi OCR pipeline. Đây là
batch tính năng được duyệt riêng sau UI-only batch bên dưới; không suy rằng các
workspace tabs/persistence/undo đã được duyệt hoặc triển khai.
Xem [NODE_LEARNING](../../docs/NODE_LEARNING.md) và
[verification](../../docs/WEEK6_7_VERIFICATION.md).

## Tiến độ thực thi được duyệt — Foundation + Application Shell

Người dùng đã duyệt sửa source cho **Phase1 Design Foundation** và **Phase2
Application Shell**, rồi dừng review trước Document Reader & Inspector. Cách đánh
số ở batch thực thi này theo yêu cầu mới; không có nghĩa đã làm toàn bộ Shared
Components trong baseline cũ.

- [x] Foundation: Inter Variable local + OFL, light/dark semantic tokens,
  typography reset, spacing/radius/shadow/motion foundations; token parity checker.
- [x] Shell: navigation link thật, sidebar232/rail56, mobile modal menu có Escape/
  focus return, skip link, Reader h1, bỏ shortcut/mode giả, theme toggle session-only.
- [x] Giữ API/backend/OCR và domain callbacks/effects; giữ sửa thumbnail của user.
- [x] Chụp before/Phase1/after, lint/typecheck/build và browser checks.
- [x] Người dùng cho phép chuyển sang Document Reader & Inspector.
- [ ] Shared Components đầy đủ, workspace tabs/persistence/palette và saved undo:
  chưa triển khai production.

### Batch tiếp theo được duyệt — Document Reader & Inspector

- [x] Reader dùng chiều cao khả dụng thực tế; canvas và Inspector có vùng cuộn riêng.
- [x] Inspector mặc định360px, clamp320–400, kéo cạnh / phím mũi tên16px /
  Home–End và range input; thu gọn/mở lại trên desktop.
- [x] Drawer mobile/tablet có tên, close/Escape, focus loop/return và nền inert.
- [x] Một subtree qua resize/collapse; tree editor, OCR editor, async owners/keys
  không bị tách hay nhân đôi. Test bản nháp qua desktop/mobile và không implicit mutation.
- [x] Mục lục/Nguồn/AI là các nút chuyển tới section trong một vùng cuộn; giữ
  chúng sticky. Không giả tab semantics khi chưa tách lifecycle/domain owners.
- [x] Mobile source reveal sau callback xác thực; block thiếu bbox giữ Inspector
  cùng lý do kiểm tra. Không tạo highlight giả hoặc bỏ source/revision guards.
- [x] Raw chunks và metadata trong disclosure; summary/citation đọc theo hàng,
  không card lồng card; span debug và công cụ chưa có được giấu trong disclosure.
- [x] Light/dark, touch44px (trừ bbox đúng geometry), reduced motion và responsive.
- [x] Playwright full35/35 trên source cuối; retest Inspector/geometry11/11 sau
  review ảnh và smoke Inspector4/4; before/after.
- [x] Lint, typecheck, Webpack production build và token parity checker.
- [ ] User review Reader & Inspector trước batch UI tiếp theo.

Bằng chứng và giới hạn: [READER-INSPECTOR-QA.md](READER-INSPECTOR-QA.md).
Không thêm routes/dependencies/API, không đổi pipeline hoặc state management.
Resize/collapse là UI state trong phiên; không persistence. Chưa có multi-document
tabs, palette/context-action registry, tree drag, focus-mode shortcut hay saved undo.

Kết quả và giới hạn kiểm chứng: [QA_REPORT.md](QA_REPORT.md).
File này dùng tên gạch nối theo deliverable mới. [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)
giữ nguyên làm baseline chi tiết Foundation/Components/Pages/QA trước đây; không có
hai roadmap cạnh tranh. File hiện tại bổ sung stage tương tác đứng trước và chỉ rõ
phần nào cần phê duyệt scope bổ sung trước production.

## Thứ tự và gate

```mermaid
flowchart LR
  I[Stage 0: Interaction research + prototype] --> A[User review / approval]
  A --> F[Phase1: Foundation]
  F --> C[Phase2: Shared Components]
  C --> P[Phase3: Page Redesign - safe existing flows]
  P --> Q[Phase4: QA]
  A --> S[Separate workspace architecture spike]
  S --> W[Tabs / persistence / command history - later approved batches]
```

Không đưa tabs/persistence/domain undo vào Phase1 hoặc gọi chúng là CSS polish.
Các tính năng mới cần approval kiến trúc riêng; phạm vi production ở trên chỉ cho
đổi UI/presentation, không state management/API. Phê duyệt prototype không tự động
là cho deploy.

## Stage 0 — Interaction Design & UX Architecture

| Batch | Deliverable / việc đã làm trong proposal | Gate review |
| --- | --- | --- |
| 0A | Current interaction inventory + official Heptabase/Linear research | Phân biệt confirmed reference, Scanofy proposal và unknown |
| 0B | Priority/complexity/dependencies I01–I12; P0 invariants | Không lẫn priority UX với incident severity của audit21 |
| 0C | Library/upload/Reader/Inspector flows, source/focus/state contracts | No source mismatch, no dirty loss, no implicit POST, drag có alternative |
| 0D | Standalone interactive prototype | Tương tác thật có tests; ghi giới hạn mô phỏng, không fake backend success |
| 0E | Review scenarios và revision | Người dùng duyệt interaction intent và production boundary trước code |

Deliverables: [INTERACTIONS](INTERACTIONS.md), [UX Architecture](UX-ARCHITECTURE.md),
[Keyboard](KEYBOARD-SHORTCUTS.md), [prototype](prototype/index.html).

## Dependencies cần giải quyết trước integration

| Dependency | Existing production owner | Future integration constraint |
| --- | --- | --- |
| Single source selection | DocumentReader + tree/citation guards | Adapt command tới callback hiện có, không bỏ output/tree/revision check |
| Dirty editor protection | BlockEditor / TreeNodeEditor | Không lift draft để đổi layout khi chưa duyệt architecture |
| Workspace document host | Hiện chỉ một document route/Reader | Spike per-doc view cache, active-route reconcile, canvas budget trước tabs |
| Panels / source reveal | PDF viewer refs/observers + ContextPanel | Một DOM renderer, stable keys, no duplicate desktop/mobile subtree |
| Context actions/palette | Chưa có registry | UI registry nhận capability; mutation qua existing handlers, không thêm API path |
| Workspace persistence | Chưa có schema/store | Chỉ UI metadata versioned; account/permission/source validation, no raw content |
| Undo saved correction | Existing revision-checked PATCH | Native draft undo trước; inverse-command history là feature P2, conflict-safe |

## Register các batch production

1. **P0 contracts + foundation:** dùng plan cũ Phase1; test source/dirty/keyboard
   invariants trước khi đổi layout. Không implement tabs/persistence ở đây.
2. **P1 panel shell và primitives (panel đã làm trong batch Reader):** splitter/disclosure/dialog/focus, keep mounted
   owner, source reveal; primitives từ Phase2. Có slider/tap/keyboard alternatives.
3. **P1 contextual actions:** registry UI + object menu + toolbar; reuse callbacks;
   clipboard lỗi có fallback; commands không chạy khi capability sai.
4. **P1 workspace host spike:** tabs/pin/reorder, restore view/page, browser routing
   semantics, inactive doc budget. Chỉ integrate sau approval mở rộng phạm vi
   state architecture; không tự thêm store hoặc package.
5. **P1 persistence:** schema/version/account isolation, invalid restore/storage
   errors; metadata only. Không giả định backend workspace sync đã có.
6. **P2 saved undo/tree drag:** revision-aware history, cycle/depth/manual-source
   checks, conflict recovery. Delete/upload/OCR/rebuild không nằm trong undo core.
7. **QA:** merge ma trận visual/responsive/a11y/function trong plan cũ với scenarios
   bên dưới. Ghi pending thật, không thay test behavior bằng update screenshots.

### Production file candidates khi được duyệt riêng

Existing: `document-reader.tsx`, `document-context-panel.tsx`, `pdf-document-viewer.tsx`,
`document-tree-panel.tsx`, editors, `library-workspace.tsx`, upload/options, shell.
Candidate mới: `shell/workspace-tabs.tsx`, `reader/inspector-frame.tsx`,
`ui/panel-splitter.tsx`, `ui/context-actions.tsx`, `ui/command-palette.tsx`.
Workspace record/adapter module chỉ xuất hiện sau spike/approval; chưa chọn state
package hoặc persistence library. API/types/backend/routes tiếp tục ngoài allowlist
của gói UI cũ; không thêm `/workspace` hoặc `/settings` để làm tabs/preferences.

## Mapping audit21 với interaction stage

| Audit | Interaction liên quan | Bổ sung cần review |
| --- | --- | --- |
| A01,A21 | I12 | Font/reset không làm hit target và vị trí anchor trôi |
| A02,A07 | I07,I12 | Landmarks, keyboard, focus restore/skip |
| A03,A04,A17 | I02,I10 | Width clamp, mobile panels, focus mode, source reveal |
| A05,A06,A08 | I02,I05,I06,I12 | Touch44px/contrast/radius, bbox geometry exception |
| A09,A11 | I04,I05,I06 | Selection/Inspector rõ, kết quả và metadata đúng thứ bậc |
| A10,A16 | I08,I09 | Upload feedback/preview/dirty guard; behavior changes vẫn scope riêng |
| A12,A13,A15 | I01,I05,I07,I09 | Tab semantics, no fake shortcut, full title disclosure |
| A14,A20 | I12 | Semantic states tokenized, không tạo theme preference ngầm |
| A18,A19 | Tất cả | Một plan precedence, no legacy edits hoặc business owner refactor trái scope |

## Risks và acceptance scenarios

| Scenario | Acceptance |
| --- | --- |
| Open docs A/B; đổi tab; reload | Thứ tự/pin/active/page phục hồi hợp lệ, không duplicate tab; không restore draft text |
| Close dirty tab | Confirm xuất hiện; cancel giữ draft; discard đóng tab, document còn ở Library |
| Pin/reorder | Pin partition ổn định; drag và move buttons cho cùng kết quả, no drag-only |
| Resize/collapse/focus | Width clamp, keyboard resize, restore panel state, không mất source/draft |
| PDF→OCR→source | Đúng doc/page/block, missing bbox không highlight giả; no selection loop |
| Context menu/toolbar/palette | Có keyboard/tap alternative; command scope/capability đúng; no hidden API call |
| Input/IME/native shortcuts | Không intercept text undo hoặc browser tab/address/history commands |
| Preview | Escape trả trigger, không thay active tab/reading position |
| Mobile | Không overflow; modal focus/inert/close; không phụ thuộc hover/drag/long press |
| Undo/redo prototype | Per-doc, session-only, redo clear sau save mới; không giả persistence/backend revision |
| Storage blocked/corrupt | Defaults có thể dùng, no crash, reset rõ; production cần account/source revalidation |

Rủi ro cao: route reconciliation, memory khi nhiều PDF, source staleness, cross-tab
draft loss, overlay focus, native key collisions. Prototype không thể đóng các
rủi ro backend/router/renderer thật; phải giữ chúng làm gate integration.

## Review checklist

- [ ] Người dùng thử prototype và duyệt cấu trúc workspace/tab/panel.
- [ ] Duyệt shortcut scopes, mouse/touch alternatives và dirty/close policy.
- [ ] Duyệt metadata persistence boundary, không lưu raw nội dung mặc định.
- [ ] Đồng ý tách workspace host/undo thật khỏi Foundation và UI polish.
- [ ] Integration plan cập nhật sau review; chưa sửa frontend khi checklist còn mở.

Không thêm production dependency. Không deploy/push, không đổi nguồn/DB/keys. Tất
cả stage0 artifacts ở `design-system/scanofy`; production progress theo register
ở đầu tài liệu, không theo các giới hạn lịch sử của stage0.
