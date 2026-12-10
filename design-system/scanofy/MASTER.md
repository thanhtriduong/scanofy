# Scanofy — Design System Master

**Implementation register 11/12/2026:** Foundation, Shell, Reader/Inspector và
Canvas theo từng tài liệu đã được người dùng duyệt triển khai. Các chữ DRAFT/chưa
áp dụng trong proposal gốc dưới đây là trạng thái lịch sử09/12. Trạng thái hiện
hành theo [Implementation Plan](IMPLEMENTATION-PLAN.md) và override từng trang;
[Reader/Canvas](pages/reader.md) bổ sung chế độ canvas, không đổi tokens cơ sở.

Version: 1.0 proposal · 09/12/2026 · **DRAFT — chờ người dùng duyệt**.

Tài liệu này là đặc tả đề xuất, chưa được áp dụng vào ứng dụng. Không tự sửa
`fe/`, dependency hoặc tài liệu thiết kế cũ khi chưa có phê duyệt.

## 1. Phạm vi và thứ tự ưu tiên

Scanofy là workspace đọc, hiểu và học từ tài liệu, với khả năng quay về nguồn.
Hai route hiện có: Library `/` và Reader `/documents/[id]`. Tri thức/Luyện tập
chưa có route riêng; không được trình bày là chức năng đã hoạt động.

Đọc `MASTER.md` → `COMPONENTS.md` → override đúng route trong `pages/`.
Override chỉ thay thuộc tính được ghi rõ; mọi thuộc tính khác kế thừa Master.
Không override accessibility, tính đúng của nguồn, hoặc trạng thái chức năng thật.
`tokens.json` là bảng giá trị có thể chuyển thành CSS sau khi duyệt; chưa import
vào frontend. Nếu bảng token và văn bản mâu thuẫn, phải giải quyết trước triển khai.

`SCANOFY_DESIGN.md` hiện chứa cả spec ban đầu và update v0.2. Proposal này thay thế
các quyết định hình thức đó **chỉ sau khi duyệt**. Trong giai đoạn audit, file cũ
và UI hiện tại được giữ nguyên.

## 2. Định hướng hình thức

**Modern SaaS · Swiss Minimalism · Calm Intelligence.**

1. Tài liệu là trọng tâm; công cụ phục vụ tác vụ, không tranh độ nổi bật.
2. Cấu trúc bằng grid, căn hàng, typography và khoảng trắng trước khi dùng nền/viền.
3. Màu xanh cho thao tác chính, focus và nguồn đang chọn. Nội dung bình thường dùng neutral.
4. Một vùng làm việc chỉ có một hành động primary đang cần thực hiện.
5. Ưu tiên hàng nội dung, section và separator. Card chỉ khi có một đơn vị độc lập
   thực sự cần nền/biên riêng. Không dùng card để bao mọi tiêu đề hoặc từng ý AI.
6. AI có nhãn, nguồn, trạng thái lỗi/stale và thao tác rõ ràng. Không gradient AI,
   glow, icon lấp lánh lặp lại hoặc lời hứa khả năng chưa có.
7. Gọn trên desktop, dễ chạm trên mobile; không ép mật độ desktop vào điện thoại.

### Cách học từ sản phẩm tham khảo

| Nguồn | Áp dụng cho Scanofy | Giới hạn |
| --- | --- | --- |
| [Linear: calmer interface](https://linear.app/now/behind-the-latest-design-refresh) | Header/action có vị trí ổn định; navigation giảm độ nổi bật; density có thứ bậc | Không lấy marketing gradient hoặc sao chép giao diện issue tracker |
| [Raycast: Action Panel](https://manual.raycast.com/action-panel) | Hành động theo item được chọn; đường dùng bàn phím có thể khám phá | Không hiện phím tắt giả hoặc đưa mọi thao tác vào command palette chưa có |
| [Notion: sidebar](https://www.notion.com/help/navigate-with-the-sidebar) | Cây phân cấp dễ mở/đóng, nội dung được ưu tiên, navigation có thể thu gọn | Không biến PDF thành block editor hoặc dùng emoji làm hệ icon |

Đây là nguyên tắc được chọn cho Scanofy, không phải bộ token chính thức của ba sản phẩm.
Nguồn/đánh giá skill xem [RESEARCH.md](RESEARCH.md).

## 3. Color tokens

Light là theme triển khai trước. Dark dưới đây là hợp đồng đề xuất để tránh hardcode;
chưa có dark theme trong ứng dụng và chưa được nghiệm thu qua toàn bộ màn hình.

| Token | Light | Dark proposal | Mục đích |
| --- | --- | --- | --- |
| `background` | `#FFFFFF` | `#141414` | Canvas nội dung |
| `surface` | `#F7F6F6` | `#1B1B1B` | Sidebar/canvas phụ |
| `surface-raised` | `#FFFFFF` | `#242424` | Menu/dialog, không tự có shadow |
| `muted` | `#F0EFEF` | `#2A2A2A` | Hover neutral/track |
| `foreground` | `#201F20` | `#F4F4F5` | Nội dung chính |
| `secondary-foreground` | `#494949` | `#D0D0D0` | Nội dung phụ còn cần đọc |
| `muted-foreground` | `#606060` | `#B0B0B0` | Metadata/caption, không giảm opacity tiếp |
| `border` | `#E0E0DF` | `#383838` | Separator trang trí; không làm dấu hiệu duy nhất của control |
| `border-strong` | `#888884` | `#888884` | Biên input/control khi cần nhận diện hình dạng |
| `primary` | `#2E5BFF` | `#8AA4FF` | Primary action/focus/source |
| `primary-hover` | `#2449D6` | `#A6B8FF` | Hover primary |
| `primary-pressed` | `#1D3BB0` | `#7895F5` | Pressed primary |
| `primary-foreground` | `#FFFFFF` | `#111827` | Chữ/icon trên primary |
| `info` / `info-soft` | `#2449D6` / `#EEF2FF` | `#A6B8FF` / `#1C2746` | Thông tin/source selected |
| `success` / `success-soft` | `#15803D` / `#F0FDF4` | `#84DCA4` / `#142A1D` | Hoàn tất; không đồng nghĩa đã xác minh nội dung AI |
| `warning` / `warning-soft` | `#8A5700` / `#FFF8E6` | `#F0CE80` / `#302710` | Cần kiểm tra/stale |
| `danger` / `danger-soft` | `#B91C1C` / `#FEF2F2` | `#FF9C9C` / `#351B1B` | Lỗi/xóa |

Các cặp màu được tính tại [contrast.json](evidence/contrast.json). Chữ thường:
tối thiểu 4.5:1; chữ lớn đủ điều kiện: 3:1; dấu nhận diện control/focus cần 3:1
với nền liền kề. Không áp yêu cầu 3:1 lên mọi divider trang trí. Không dùng màu
làm tín hiệu duy nhất; selected có hình/weight + trạng thái semantic.

Không thêm palette mới theo engine. Warning và debug span có token semantic riêng;
không còn `amber-*` rải rác. Khi theme dark, bản PDF/ảnh gốc vẫn giữ màu nguồn,
không invert tài liệu hoặc đổi geometry.

## 4. Typography

Đề xuất **Inter Variable** cho UI và nội dung reflow, có subset Vietnamese.
Audit phát hiện Host Grotesk hiện tại chỉ khai báo latin/latin-ext, CSS font-face
không phủ dải U+1EA0–U+1EF1; một phần dấu tiếng Việt cần fallback. Đổi font nhằm
đồng nhất glyph/metric tiếng Việt, không nhằm trang trí. Nguồn:
[Host Grotesk metadata](https://raw.githubusercontent.com/google/fonts/main/ofl/hostgrotesk/METADATA.pb),
[Inter metadata](https://raw.githubusercontent.com/google/fonts/main/ofl/inter/METADATA.pb).
Fallback: Arial, Helvetica, sans-serif. Monospace: Consolas, Liberation Mono,
monospace cho ID, số liệu kỹ thuật; không dùng mono cho nội dung học tiếng Việt.

| Role | Size / line-height | Weight | Dùng |
| --- | --- | --- | --- |
| `title` | 24 / 32 | 600 | Tiêu đề route Library |
| `section` | 18 / 26 | 600 | Section cấp cao |
| `subheading` | 16 / 24 | 600 | Tiêu đề inspector/nhóm |
| `ui` | 14 / 20 | 400 | Nhãn, hàng, toolbar desktop |
| `label` | 14 / 20 | 500 | Button/tab/field label |
| `caption` | 12 / 18 | 400 | Trang, ngày, trợ giúp ngắn |
| `reading` | 16 / 27 | 400 | OCR reflow, tóm tắt, giải thích |
| `input-mobile` | 16 / 24 | 400 | Input/textarea/select dưới 768px |
| `code` | 12 / 18 | 400 | Diagnostics đã mở có chủ ý |

Weight 400/500/600 là bộ mặc định. Body letter-spacing 0; title tối đa -0.02em,
không siết chữ body tiếng Việt. Sentence case; không dùng chữ HOA cho nhãn hàng loạt.
Reading measure tối đa 72ch, mục tiêu 60–72ch trên vùng đọc rộng; panel hẹp ưu tiên
wrap tự nhiên. Không sửa typography nhúng trong PDF gốc.

Một `h1` có nghĩa cho mỗi route, dù tên Reader phải giới hạn một dòng về mặt thị giác.
Tên file truncate được khi có cách mở tên đầy đủ bằng bàn phím/tap; không chỉ `title`.
Giữ text input ít nhất 16px trên mobile. Nội dung AI/OCR không dùng caption 12px.

Khi triển khai, bỏ hiệu ứng override ngoài ý muốn từ global `font: inherit` lên
font-size/weight/line-height của control. Mọi font role phải kiểm tra computed style.
Kiểm tra chuỗi “Tiếng Việt — Nguyễn, trường, cộng hưởng, ă â ê ô ơ ư đ” và 200% zoom.

## 5. Spacing, grid và density

Đơn vị cơ sở 4px; scale: **0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64**.
2px chỉ cho stroke, focus offset hoặc chỉnh quang học; không làm layout spacing tự do.

| Alias | Giá trị |
| --- | --- |
| `inline-gap` / `field-gap` | 8 / 16px |
| `control-padding-x` | 12px |
| `section-gap` | 24px |
| `page-gutter` | 16 mobile / 24 tablet / 32 desktop |
| `sidebar-width` | 232px expanded / 56px rail nếu triển khai |
| `header-height` | 56 desktop / tối thiểu 56 mobile, tăng theo nội dung |
| `inspector-width` | 360px default, 320–400px khi có resize |
| `reading-max-width` | 72ch |

Button/control desktop: compact 32, default 36, prominent 40px; field default 40px.
Coarse pointer/mobile: vùng chạm 44×44px tối thiểu theo chuẩn sản phẩm. Không ép
overlay PDF thành hình 44px làm sai tọa độ; dùng hàng nguồn/page list thay thế.
Desktop web giữ target tối thiểu 24×24px hoặc ngoại lệ hợp lệ; 44px không phải tên
một yêu cầu WCAG AA chung. Hàng Library 64px desktop; mobile tối thiểu 80px khi wrap.

| Viewport | Hợp đồng layout |
| --- | --- |
| 320–767px | Một vùng chính; menu navigation mở theo yêu cầu; Reader có context sheet |
| 768–1023px | Không sidebar thường trực; Reader có context drawer |
| 1024–1279px | Sidebar thu gọn/ẩn khi đọc; PDF ưu tiên chiều rộng, context drawer |
| ≥1280px | Sidebar + nội dung; Reader có inspector khi vùng PDF còn ≥560px |

Đây là breakpoint đề xuất, không mô tả UI hiện có. Kiểm tra thêm chiều cao 568px,
landscape, 200% zoom và tên dài; đừng chỉ dựa vào width preset.

## 6. Border radius, borders và elevation

| Token | Giá trị | Dùng |
| --- | --- | --- |
| `radius-none` | 0 | PDF page, block/span bbox, separator |
| `radius-xs` | 3px | Status tag |
| `radius-sm` | 4px | Hover row, nav item, source reference |
| `radius-control` | 6px | Button/input/select/textarea |
| `radius-surface` | 8px | Menu, dialog, independent upload panel |
| `radius-full` | 9999px | Dot/avatar; không là mặc định cho button/search/tab |
| `stroke-default` | 1px | Borders |
| `stroke-selected` | 2px | Source highlight; không làm layout nhảy |

Default shadow = **none**. Card/table/list/workspace không có shadow.
Popover: `0 4px 16px rgba(20,20,20,.12)`; dialog:
`0 12px 40px rgba(20,20,20,.18)`; PDF page:
`0 1px 3px rgba(20,20,20,.12)`. Chỉ overlay thật dùng elevation.
Dark dùng alpha .32/.48/.32 tương ứng. Không ambient glow hoặc shadow có màu brand.
Không dùng blur ở header mặc định; scrim cho dialog dùng neutral 40% light/60% dark.

## 7. Iconography

Giữ một bộ **Lucide** SVG, stroke 1.75 thống nhất. Kích thước 16px control/list,
18px toolbar quan trọng, 20px empty/error; logo chữ S hiện có chưa được redesign.
Icon trang trí cạnh nhãn: `aria-hidden`; icon-only control: tên truy cập + tooltip
hiện khi hover **và focus**, có label/tap alternative trên touch.

Mapping: Library → Library; file → FileText; source → FileSearch; hierarchy → ListTree;
search → Search; edit → Pencil; refresh → RefreshCw; upload → Upload; overflow → Ellipsis;
close → X. Không dùng Sparkles làm dấu trang trí lặp lại trên mọi AI action.
Spinner chỉ cho đang thực hiện, không cho empty hoặc chưa cấu hình.

## 8. Interaction states và motion

| State | Visual | Behavior/semantics |
| --- | --- | --- |
| Default | Nền neutral, chữ rõ, primary có nền xanh | Nhãn mô tả thao tác |
| Hover | Neutral `muted`; primary `primary-hover` | Không dịch chuyển hoặc đổi kích thước |
| Pressed | Primary `primary-pressed`; secondary `muted` | Không scale control hoặc gây layout shift |
| Focus-visible | Ring 2px primary + offset 2px | Không clip/che focus; giữ focus khi đổi trạng thái |
| Selected/current | Neutral fill + weight 500/marker; source dùng info-soft | `aria-current`/`aria-selected`/`aria-pressed` theo loại control |
| Disabled | Nền muted + chữ secondary; không hover/press | Native disabled hoặc aria-disabled có lý do nếu cần khám phá |
| Loading/submitting | Giữ nhãn/width, spinner + động từ đang làm | Chặn submit trùng, thông báo status theo tác vụ |
| Empty | Một mô tả ngắn + đúng một bước tiếp theo | Phân biệt thư viện trống, lọc rỗng, OCR rỗng, chưa chọn node |
| Error | Text + icon/error token, action phục hồi tại chỗ | Giữ draft; không bắt reload mọi trường hợp |
| Stale/conflict | Warning + giải thích thay đổi và bước cập nhật | Không mở nguồn sai hoặc ghi đè bản mới |
| Success | Xác nhận ngắn, trạng thái ổn định | Không confetti/toast lặp lại sau polling |

Motion tokens: instant 0ms cho reduced motion; fast 120ms cho hover/color;
standard 160ms menu fade; panel 200ms enter / 140ms exit.
Easing `cubic-bezier(.2,0,0,1)`; transform/opacity khi cần mở overlay.
Không thêm GSAP, animation trang vào lần triển khai đầu. Không smooth-scroll
khi prefers-reduced-motion; không stagger hàng dữ liệu hoặc shimmer kéo dài.

## 9. Accessibility và nội dung

- Chuẩn nghiệm thu mục tiêu: WCAG 2.2 AA; đây là mục tiêu, không chứng nhận hiện tại.
- Có skip link tới main; heading/landmark có nghĩa; language vi đã có cần giữ.
- Dùng link cho navigation, button cho action; không để nút “Thư viện” bấm không làm gì.
- Không gán `role=tree` nếu chưa có đầy đủ keyboard tree pattern. List + disclosure
  + named buttons là lựa chọn hợp lệ; không nâng role chỉ để trông chuyên nghiệp.
- Dialog/sheet có accessible name, initial focus, trap khi modal, Escape và trả focus.
- Lỗi field liên kết bằng aria-describedby/aria-invalid; lỗi tổng hợp đưa focus
  có chủ ý, không giật focus khi polling. Status announcements chỉ khi có thay đổi.
- Copy thống nhất tiếng Việt: “Thư viện”, “Đọc”, “Tóm tắt”, “Nguồn”, “Lịch sử”.
  Dùng “mục/đoạn/vùng nội dung” trong luồng thường; block/span/engine/revision nằm ở nâng cao.
- HTTP 429: “Dịch vụ AI đang giới hạn lượt dùng. Kiểm tra hạn mức hoặc thử lại sau.”
  Không lộ khóa, URL nội bộ hoặc stack trace trong UI.

## 10. Ranh giới không được phá khi triển khai

Giữ upload/retry/delete, corrections/revision conflict, cây edit/rebuild safeguards,
PDF rotation/CropBox/EXIF/DPR, viewport rendering, source navigation và immutable
summary history. Không sửa bbox để làm đẹp. Không hứa AI hoạt động khi provider lỗi.

Lộ trình chuyển đổi và danh sách điều cần duyệt nằm trong [REVIEW.md](REVIEW.md).

## 11. Interaction Design & UX Architecture — bổ sung chờ duyệt

Trước triển khai frontend, đọc [INTERACTIONS](INTERACTIONS.md),
[UX-ARCHITECTURE](UX-ARCHITECTURE.md), [KEYBOARD-SHORTCUTS](KEYBOARD-SHORTCUTS.md)
và [IMPLEMENTATION-PLAN](IMPLEMENTATION-PLAN.md). Đây là interaction layer bổ sung,
không thay palette/type/geometry/accessibility foundations bên trên.

Action menu, toolbar và palette dùng cùng capability/command definitions; browser
shortcuts và native editing được ưu tiên. Drag luôn có button/keyboard alternative.
Workspace persistence chỉ UI metadata sau source/account validation, không raw OCR/
draft/keys. Source identity và dirty guard là P0 invariants trước workspace release.
Prototype độc lập chỉ để review, không tự phê duyệt state architecture hay routes mới.
