# Keyboard, pointer và focus contract

## Đã triển khai cho Canvas — 11/12/2026

Scope chỉ trong canvas, ngoài input/select/textarea/dialog và khi không có IME.

| Phím | Hành vi | Alternative |
| --- | --- | --- |
| Enter trên khối | Đọc đầy đủ, dialog native | Mở đầy đủ |
| Shift+F10 | Mở thao tác đối tượng | Nút ··· / chuột phải |
| ←/→/↑/↓ trên khối | Dịch16 đơn vị; Shift64 | Kéo header hoặc nhập X/Y |
| Mũi tên khi focus nền | Pan50px | Kéo nền / công cụ bàn tay |
| Space+kéo, Alt+cuộn | Pan; zoom quanh con trỏ | Bàn tay; nút ±/100% |
| Shift+1 / Shift+2 | Vừa toàn bộ / vùng chọn | Nút vừa khung / vừa vùng chọn |
| Delete / Backspace | Dỡ placement đã chọn, giữ domain object | Dỡ / Dỡ khỏi canvas |
| Mod+Z / Mod+Shift+Z | Undo/redo bố cục trong phiên | Nút hoàn tác/làm lại |
| Escape | Hủy gesture, đóng thao tác/dialog | Nút đóng |

Shift/Ctrl/Cmd+bấm header chọn nhiều; chọn2 khối để nối/bỏ liên quan. Không bắt
Ctrl/Cmd+wheel, Ctrl/Cmd+F/W/T, Alt+Left/Right hoặc text undo. Dialog dùng modal
native; đóng/quay từ nguồn trả focus về khối hoặc canvas nếu khối đã dỡ.
Đây không phải phê duyệt các shortcut global còn ở proposal bên dưới.

DRAFT · 09/12/2026 · Đây là mapping **Scanofy đề xuất**, không phải phím đã có
trong frontend hiện tại hoặc bản sao shortcut của Heptabase.

Production snapshot 09/12/2026: chỉ các phím native editing, modal Tab/Shift+Tab,
Escape và separator ←/→ (16px), Home320/End400 đã được nối trong batch Reader.
Collapse có button, resize có pointer drag và slider; chưa bind phím global cho
tabs/palette/focus mode/undo saved. Các hàng còn lại tiếp tục là proposal/prototype.

`Mod` = Ctrl Windows/Linux, Command macOS. Phím context chỉ hoạt động trong vùng
liên quan và khi không nhập text/IME; mọi shortcut đều có button/menu alternative.

| Scope | Shortcut đề xuất / prototype | Hành động | Mouse/touch alternative |
| --- | --- | --- | --- |
| Workspace | Mod+K | Tìm tài liệu/lệnh | Nút “Tìm tài liệu / Lệnh” |
| Library, ngoài input | `/` | Focus tìm tên | Tap/click ô tìm |
| Library document focused | Enter | Open/activate workspace tab | Filename button |
| Library document focused | Space | Quick preview | “Xem nhanh” |
| Tab strip focused | ←/→, Home/End | Di chuyển focus giữa tabs, Enter mới activate | Click/tap tab |
| Tab focused | P | Pin/unpin | Tab ··· → Ghim/Bỏ ghim |
| Tab focused | Delete | Close **unpinned** tab, dirty guard | Nút × hoặc ··· → Đóng |
| Tab focused | Alt+Shift+←/→ | Reorder trong pinned/unpinned partition | Kéo tab hoặc Move left/right buttons |
| Splitter focused | ←/→ | Đổi width16px, hướng theo mép panel | Pointer drag hoặc slider trong “Kích thước panel” |
| Splitter focused | Home/End | Width min/max | Slider và cỡ mặc định |
| Reader, ngoài editable/overlay | F | Toggle focus mode, khôi phục bố cục khi thoát | Nút “Tập trung” |
| Workspace, ngoài editable/overlay | `[` / `]` | Toggle document list / Inspector | Nút “Tài liệu” / “Inspector” |
| Object focused | Shift+F10 / ContextMenu | Open object actions | Right click hoặc nút ··· |
| Palette query | ↑/↓, Enter | Chọn/execute result | Click/tap result |
| Overlay on top | Escape | Đóng overlay trên cùng và trả focus | Nút Đóng |
| Reader, ngoài editable | Mod+Z / Mod+Shift+Z | Undo/redo bản sửa **mô phỏng** trong phiên | Buttons “Hoàn tác” / “Làm lại” |
| Native editor | Mod+Z / redo theo OS | Native draft editing history, không chặn | Browser/editor controls |
| Workspace, ngoài editable | `?` | Help / discovery | Nút Hướng dẫn |

Các phím đơn không hoạt động khi target ở input/textarea/select/contenteditable;
bỏ qua `isComposing`, AltGraph và modified combinations không được khai báo.
Mod+K là shortcut mở command rõ ràng, có thể dùng trong editor; không chạy khi IME
đang compose. Keyboard handlers chỉ preventDefault khi thật sự xử lý được command.
Không bind chữ “S/A/D” để mô phỏng tính năng highlight/note chưa có của Scanofy.

## Browser và OS sở hữu trước

Không intercept Ctrl/⌘W, CtrlTab, Ctrl/⌘L, Ctrl/⌘N/T, Alt←/→, Ctrl/⌘F hoặc browser
zoom. Tab tài liệu trong Scanofy khác browser tab. Không sao chép phím desktop app
Heptabase vào web rồi hứa browser sẽ nhường phím. Global shortcut xung đột extension/
screen reader/keyboard layout cần có khả năng tắt hoặc remap trong scope tương lai;
prototype cung cấp button alternatives, chưa có settings remap.

Không global capture wheel để zoom PDF: pinch/browser zoom vẫn dùng được. Reader
chỉ page/region navigation nếu focus đúng vùng, không nuốt arrow của select/input.
Trong prototype, nút trang và select là đường chắc chắn; chưa có PDF search/zoom thật.

## Focus management cụ thể

- Open doc: focus heading Reader programmatically; keyboard tab activation vẫn
  có thể quay tab strip. Preview close: trả button/row đã mở; preview không thay tab.
- Pin/reorder: focus giữ tab identity, announce kết quả, không chuyển sang tab khác.
- Close: focus tab active mới hoặc Library search nếu không còn tab. Dirty guard
  cancel trả trigger; discard chỉ bỏ draft tab đó, không gọi DELETE.
- Select block bằng pointer/keyboard: giữ focus ở vùng điều khiển đã chọn; explicit
  “Xem nguồn” mới chuyển focus tới region/page. Render highlight không tự giật focus.
- Modal dialog/mobile panel: name, initial focus, trap, Escape, inert background.
  Desktop inspector là landmark không modal, không trap Tab.
- Resize desktop: focus separator không mất; slider là alternative không kéo.
- Floating toolbar: có button focusable, không cướp focus khi xuất hiện; khi bị ẩn,
  focus nếu đang nằm bên trong phải trả region/inspector có liên quan.
- Lỗi/revision stale không tự focus vào một block không còn hợp lệ; announce lý do,
  giữ draft và action phục hồi. Không retry mutation khi đóng error.

## Tương đương mobile và pointer

| Desktop behavior | Mobile alternative |
| --- | --- |
| Right click menu | Nút ···44px, không đòi long press |
| Drag reorder tab | Tab menu “Chuyển sang trái/phải”; không long-press-only |
| Drag resize panel | Panels overlay theo viewport; sliders/collapse dùng được |
| Hover/floating toolbar | Action strip/Inspector của selection, labels rõ |
| Space quick preview | “Xem nhanh” button |
| Keyboard focus mode | Nút “Tập trung” luôn có đường thoát |
| View source từ Inspector | Reveal page/region rồi thu panel, giữ orientation |

Prototype keyboard tests chỉ xác minh event/focus semantics trong Chromium test,
không chứng minh browser-reserved shortcuts hoặc mọi OS/screen reader đã pass.
Production cần Windows keyboard và NVDA, macOS/VoiceOver nếu là target support.
