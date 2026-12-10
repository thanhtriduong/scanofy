# Document Reader & Inspector — review report

09/12/2026 · Production UI batch được người dùng duyệt sau Foundation/Shell.
Dùng `ui-ux-pro-max`, Master, reader override và interaction/state contracts.
Phạm vi: Reader/Inspector; chưa chuyển sang batch tính năng workspace khác.

## Kết quả

- Reader dùng chiều cao khả dụng theo chrome thực thay cho fixed viewport offset.
  PDF và Inspector cuộn riêng. Sidebar/compact navigation kế thừa batch Shell.
- Inspector mặc định360px, giới hạn320–400; kéo cạnh, separator với ←/→16px,
  Home/End và slider. Thu gọn để mở rộng vùng đọc, mở lại giữ nội dung/bản nháp.
- Mobile/tablet dùng drawer native modal thay cho context xếp dưới PDF. Close,
  Escape, Tab/Shift+Tab, nền inert và trả focus; cùng một subtree với desktop.
- Mục lục/Nguồn/AI là section navigation sticky; không khai báo tabs giả. Một
  scroll region Inspector, bỏ inner scroll của tree và phần chi tiết đang chọn.
- Source reveal gọi sau callback xác thực hiện có: đóng drawer và focus nguồn
  nếu có bbox; thiếu bbox giữ phần giải thích trong Inspector. Citation vẫn trỏ
  block cụ thể, không thay bằng block đầu nhánh.
- Raw chunks, metadata và khả năng học tập chưa nối nằm trong disclosure. Summary
  đọc16/27, quote14/22, citation text link và divider; model/time ở chi tiết phiên bản.
  Span debug đặt trong Hiển thị nâng cao. Warning/on-primary dùng semantic tokens.

Không đổi backend/API/types/routes, fetch/poll/source guards, correction revision,
OCR pipeline hoặc domain state owners. Không thêm dependency. Chỉnh sửa thumbnail
có sẵn của người dùng vẫn được giữ. Không commit/push/deploy trong batch review.

## Files và ownership

| File trong `fe/components/reader` | Thay đổi |
| --- | --- |
| `inspector-frame.tsx` (mới) | Local UI width/collapse, native dialog, focus/source adapter, separator/slider |
| `reader-workspace.css` (mới) | Layout, pane height, responsive drawer, sticky jumps và touch hit areas |
| `document-reader.tsx` | Reader layout/source classes; cùng frame cho trạng thái phân tích chưa sẵn sàng |
| `document-context-panel.tsx` | Wrap frame, source adapter, source list/excerpt, disclosure cho thông tin phụ |
| `pdf-document-viewer.tsx` | Outer flex sizing; giữ PDF renderer/observer/geometry refs |
| `overlay-controls.tsx` | Thanh công cụ gọn, span debug trong disclosure |
| `node-chunk-panel.tsx`, `node-summary-panel.tsx` | Progressive disclosure/hierarchy/citations; giữ async owners/effects |
| `block-editor.tsx`, `block-region.tsx` | Semantic on-primary/warning; không đổi hitbox tọa độ |

## Kiểm chứng

Các test dùng SQLite và fake provider riêng của browser fixture; không gọi model
hoặc API AI thật, không ghi database người dùng. Test helpers chỉ mở drawer/nguồn
disclosure theo flow mới; các assertion revision, geometry, source và POST vẫn giữ.

| Check | Kết quả |
| --- | --- |
| Full Playwright trên source cuối | **35/35 PASS (2.2 phút)**, fixture sạch; gồm smoke failed/OCR/DOCX mới |
| Retest Inspector + geometry sau review ảnh | 11/11 PASS; sticky navigation, draft/focus và PDF/image geometry |
| Inspector + failed/awaiting OCR/DOCX | 4/4 PASS; bổ sung kiểm computed selected colors light/dark |
| Lint và `npx tsc --noEmit` | PASS trên source cuối |
| `npm run build -- --webpack` | PASS trên source cuối; compile, TypeScript, page generation và build traces |
| Token parity checker + `git diff --check` | PASS |
| Screenshot browser | 6 after captures, không có pageerror |

Full regression bao gồm upload, correction persistence/conflict, tree build/edit/
reparent/stale-source, chunk/summary explicit generation/history/config/provider
error và exact citation navigation. Geometry kiểm PDF rotation/CropBox, zoom/fit,
resize, DPR2, image EXIF, span overlays và offscreen culling.

Các test mới kiểm kéo cạnh và phím resize, collapse/restore, một subtree, draft
qua viewport/close/Escape, không implicit mutation, mobile source focus, modal focus
loop và sticky section navigation. Responsive320/390/768/1024/1280/1440 ở height568,
light/dark và reduced motion; không đổi bbox để đạt hit target44px.

Default `npm run build` (Turbopack trong sandbox) không tiến triển tại compile và
đã được dừng. Dùng tùy chọn Webpack chính thức của Next để kiểm production build;
không sửa package scripts/config hoặc thêm dependency. Không báo Turbopack PASS.

## Before / after

| Vùng | Trước batch | Sau batch |
| --- | --- | --- |
| Reader desktop | [1440](implementation-evidence/reader-before-1440.png) | [Light](implementation-evidence/reader-after-light-1440.png), [Dark](implementation-evidence/reader-after-dark-1440.png) |
| Reader mobile | [390](implementation-evidence/reader-before-390.png) | [Canvas](implementation-evidence/reader-after-390.png), [Inspector](implementation-evidence/inspector-after-390.png), [Dark Inspector](implementation-evidence/inspector-after-dark-390.png) |
| Thu gọn Inspector | — | [Collapsed](implementation-evidence/reader-after-collapsed-1440.png) |

Ảnh before desktop bắt tại loading PDF/cây; chỉ dùng đối chiếu bố cục/chrome,
không dùng so thời gian tải hoặc pixel của nội dung. Có thêm baseline đã tải ở
[audit Reader](evidence/reader-context-desktop.png). After đợi citation block vào
viewport, font ready và chụp với finite animations/transitions disabled trong
Playwright; không đổi animation production để chụp ảnh.

Ảnh dùng PDF geometry tổng hợp với hình chữ nhật đỏ; không dùng để đánh giá khả
năng đọc/hiểu tài liệu thật. Dev indicator của Next không thuộc UI production.
Đây là visual review thủ công trước/sau, chưa có bộ golden screenshot CI.

## Audit mapping và giới hạn

| Audit | Kết quả batch |
| --- | --- |
| A03/A04/A17 | Drawer, source reveal/focus, available height; không stack context sau PDF |
| A05 | Mobile controls44px, source list alternative; source bbox giữ geometry thật |
| A09/A11 | Giảm card, chunk/metadata disclosure, reading hierarchy/citation text |
| A14 | Semantic warnings và on-primary; PDF/image gốc luôn trắng |
| A02/A07/A08/A20/A21 | Kế thừa Foundation/Shell; kiểm lại responsive/theme/font/keyboard |

Chưa tách AI sang tab độc lập vì NodeChunk/NodeSummary đang thuộc tree owner;
giữ subtree/lifecycle là điều kiện P0. Không thêm workspace tabs/pin/reorder,
persistence, command palette/context registry, tree drag, saved undo hoặc phím
focus mode. Resize/collapse là state UI trong phiên, không lưu qua reload.

Chưa chứng nhận WCAG toàn ứng dụng, NVDA/VoiceOver, Firefox/WebKit hoặc mọi trạng
thái 200% zoom. Responsive viewport tests không thay native browser zoom test.
Các audit về Library/Upload, shared primitives đầy đủ và legacy cleanup còn theo
Implementation Plan; không coi batch Reader là đã đóng toàn bộ21 finding.

User review Reader/Inspector là gate trước khi chuyển sang batch tiếp theo.
