# Foundation + Application Shell — review report

Batch Reader/Inspector tiếp theo: [READER-INSPECTOR-QA.md](READER-INSPECTOR-QA.md).
Báo cáo bên dưới giữ kết quả và phạm vi tại checkpoint Foundation/Shell.

09/12/2026. Triển khai theo phê duyệt mới: Phase1 Foundation, Phase2 Application
Shell. Dừng ở đây để review, chưa đổi layout/flows của Document Reader & Inspector.

## Đã thay đổi

- `fe/app/design-tokens.css`: semantic light/dark, type roles, spacing, radius,
  sizes, motion và shadows theo token spec. `globals.css` map aliases, sửa reset
  font/cascade fields, focus/reduced-motion và compat control6px.
- `layout.tsx` + `app/fonts/`: Inter local variable100–900 và OFL; build không cần
  tải Google Font. Skip link tới main.
- `app-sidebar.tsx` + `shell.css`: navigation có link thật, active state đúng route,
  sidebar232/rail56 có accessible names, mobile modal menu với native focus trap/
  Escape/return focus. Theme toggle dùng DOM theme/session, không store/persistence.
- Library chỉ đổi outer shell/main target; Reader chỉ đổi outer shell/header,
  h1/main landmarks và bỏ mode switch giả. Không đổi fetch/poll/state/source guards.
- PDF/image chỉ thêm source white surface và document shadow để dark không đổi màu
  file gốc. Geometry/rendering/selection untouched; sửa thumbnail có sẵn được giữ.
- ESLint bỏ `.agents/**`: skill scripts ngoài application từng làm lint lỗi; không
  sửa các third-party scripts. Không thêm dependency hoặc sửa package/lockfile.

## Kiểm chứng

| Check | Kết quả |
| --- | --- |
| `npm run lint` | PASS sau khi exclude local skill tooling |
| `npx tsc --noEmit` | PASS |
| `npm run build` | PASS; local font, routes giữ nguyên |
| `python scripts/check-frontend-design-tokens.py` | PASS colors/radius/shadows parity |
| Existing regression | 26 cases qua ở lượt đầu; luồng upload/correction/tree/chunk/summary và PDF/image giữ nguyên |
| Foundation/Shell tests mới | 5/5 PASS trên source cuối: computed typography/radius, theme, skip, collapse, mobile modal, Reader source, responsive/reduced motion |

Không báo một full run31/31 khi chưa có: các lượt full tìm lỗi foundation và một
lỗi artifact ở geometry khi chạy hai runner chung output. Đã sửa field cascade,
đưa nút collapse tránh dev badge, so font-family không phân biệt case của font loader.
Geometry được kiểm lại riêng với output directory riêng: **1/1 PASS**, gồm
rotation/CropBox/zoom/resize/DPR và điều hướng nguồn. Không thay assertion nghiệp vụ để bỏ qua lỗi. App test dùng backend fixture
SQLite/provider giả lập; không gọi model/API thật hoặc sửa database người dùng.

## Before/after

| Vùng | Trước | Sau |
| --- | --- | --- |
| Library desktop | [Before](implementation-evidence/before-library.png) | [Light](implementation-evidence/after-library-light.png), [Dark](implementation-evidence/after-library-dark.png) |
| Mobile shell | [Before](implementation-evidence/before-mobile.png) | [After](implementation-evidence/after-mobile.png), [Menu](implementation-evidence/after-mobile-menu.png) |
| Reader outer shell | [Before](implementation-evidence/before-reader.png) | [Light](implementation-evidence/after-reader-light.png), [Dark](implementation-evidence/after-reader-dark.png) |
| Foundation checkpoint | — | [Phase1 light](implementation-evidence/phase1-light.png), [Phase1 dark](implementation-evidence/phase1-dark.png) |

Ảnh dùng fixture tổng hợp; một số before/checkpoint đang ở loading. Ảnh after cuối
đã chờ dữ liệu/font. Không xem fixture geometry là tài liệu để chấm khả năng đọc.

## Ranh giới review / còn mở

Foundation và Shell đã hỗ trợ sáng/tối; chưa tuyên bố dark toàn bộ Reader/Inspector
đạt AA: raw amber styles, editor/citation layouts thuộc batch tiếp theo. Không làm
tabs workspace, resizable Inspector, floating toolbar, command palette, saved undo,
Settings hoặc persistent theme/workspace. Prototype vẫn là bản thử độc lập.

Responsive Shell kiểm320/390/768/1024/1280/1440, reduced motion và keyboard/menu
focus bằng browser; chưa screen reader NVDA/VoiceOver hoặc mọi browser. Full a11y
certification và redesigned Inspector nằm ngoài sign-off này.
