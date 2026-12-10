# Hợp đồng component — Draft

Kế thừa [MASTER.md](MASTER.md). Đây là đặc tả, chưa tạo React component mới.

## Primitives cần thống nhất sau khi duyệt

| Component | Variants / anatomy | Ràng buộc |
| --- | --- | --- |
| Button | primary / secondary / ghost / danger; sm32 / md36 / lg40 | 6px radius; 44px touch; icon16 + gap8; không đổi width khi loading |
| IconButton | ghost / outlined; 32/36 desktop, 44 touch | Accessible name; tooltip khi focus; không dùng title đơn độc |
| TextField / Select / Textarea | label → control → helper/error | 40px field; border-strong; mobile16px; aria-invalid/describedby |
| Badge | neutral / info / success / warning / danger | Noninteractive; 3px radius; text12/18, height24; text không bị ép mất |
| NavItem | icon16 + label + optional count | 4px radius; current fill neutral/marker + semantic state; link khi chuyển route |
| Tabs | Label + optional count, underline2px | Chỉ dùng tabs nếu panel/keyboard semantics đầy đủ; không fake disabled span |
| Disclosure | chevron + label + optional metadata | Nút/tóm tắt mở riêng, không nhập nhằng với chọn item; expanded state rõ |
| Separator / Section | heading + optional trailing action | Ưu tiên whitespace, chỉ có border khi phân vùng có ý nghĩa |
| EmptyState | icon20 tùy cần + title + description + action | Không minh họa/gradient trang trí; action theo nguyên nhân rỗng |
| InlineNotice | icon + title/content + recovery | Phân biệt warning/error/info bằng text và icon; không dùng màu đơn độc |
| Dialog / Sheet | name, close, content, actions | Modal focus contract; safe inset, Escape, backdrop, focus restoration |
| Skeleton / Busy | placeholder đúng hình hoặc spinner+text | Không fake progress %; reduced-motion không shimmer |

Không thêm component library mới mặc định: hiện có React/Tailwind/Lucide, chưa có
shadcn/Radix. Đánh giá chi phí a11y trước khi chọn primitive cho dialog; quyết định
dependency là một bước triển khai riêng, không được suy ra từ tài liệu này.

## Các component sản phẩm

### DocumentRow

Filename là primary link; metadata là secondary; trạng thái nằm ở cột ổn định;
hành động xóa tách khỏi link, hiện khi hover/focus trong desktop và có nút rõ trên
touch. Mobile title wrap tối đa 2 dòng, metadata xuống hàng; ellipsis action dành
riêng một cột 44px. Tên đầy đủ có disclosure/focus tooltip hoặc màn detail.

Không lồng button trong link. Không đổi thứ tự hàng vì refresh. Row state gồm
normal, hover, keyboard focus, uploading/processing, failed, deleting, deleted.
Xóa phải nêu tên file/hậu quả, cancel là lựa chọn an toàn, đưa focus về hàng gần nhất.

### WorkspaceHeader / AppSidebar

Header location và page action dùng vị trí cố định giữa các route. Sidebar không
được đánh dấu Library current trên mọi mode bất kể route. Search toàn cục chưa có
thì không hiện `⌘K` như tính năng sẵn sàng; khi làm thật dùng Ctrl/⌘ theo nền tảng.
Tri thức/Luyện tập tương lai nằm ở roadmap/help hoặc nhóm sắp có gọn; không rải
các nút chết khắp bố cục. Navigation mobile phải có cách mở và quay về Library.

### ViewerToolbar / ThumbnailPanel

Nhóm trang → zoom/fit → tùy chọn. Icon thống nhất 16px, số trang tabular. Thumbnail
toggle hiện tại đã có aria-label; giữ cách người dùng đã bỏ chữ “Các trang”.
Toolbar không đổi shape giữa PDF và ảnh nếu cùng ý nghĩa. Trên mobile ưu tiên fit
và danh sách trang; debug nằm trong overflow. Nút thumbnail Escape/focus return giữ nguyên.

### SourceReference / DocumentOverlay

Reference mặc định dạng text action “Trang 3 · Nội dung mục”, icon nhỏ tùy chọn;
không tạo pill/viền cho từng reference. Click mở đúng snapshot/block và đưa nguồn
vào vùng nhìn; có highlight 2px + fill nhẹ và `aria-pressed` trên overlay.

Bbox luôn radius0, không tự nới hit region gây chồng lấn tọa độ. Block quá nhỏ hoặc
thiếu geometry vẫn chọn được qua danh sách nguồn; thiếu bbox chỉ điều hướng trang,
không vẽ tọa độ giả. Overlay control không dùng như thứ tự tab chính cho hàng trăm
vùng; cần đường điều hướng qua page/outline/source list. Không che văn bản gốc bằng
fill quá đậm. Span debug dùng warning token, mặc định đóng.

### DocumentTree / TreeNodeEditor

Node disclosure, node selection và edit là ba hành động riêng. Label wrap tối đa
2 dòng, page caption dòng phụ khi cần. Selected node khác focused node; state và
source selected phải nhất quán. Nút edit không hiện như điểm nhấn ở mọi hàng;
chỉ giảm visual weight, không mất khả năng truy cập bằng keyboard/touch.

Editor inline theo ngữ cảnh, field dùng primitives; Save primary/Hủy secondary,
Escape hủy draft trước lưu. Conflict giữ draft và giải thích tải bản mới sẽ làm
gì. Move/rebuild safeguards hiện có phải giữ. Không thêm drag-and-drop trước khi có
pointer/keyboard alternative tương đương.

### ContextInspector

Một inspector cho selection hiện tại: section theo nhiệm vụ, không xếp tree,
chunk preview, page list, block details, raw data và AI actions thành nhiều card
luôn mở. Ưu tiên “Mục lục / Chi tiết / AI” khi đủ dữ liệu/khả năng thực tế; chỉ tab
đang chọn có một vùng scroll chính. Không auto mở AI chỉ vì bấm nguồn.

Mobile: sheet mở theo yêu cầu, có tên và nút đóng 44px, đầu đề nhắc nguồn/mục đang
chọn. Chọn reference → đóng/thu sheet và hiển thị nguồn, không đẩy người dùng xuống
một vùng xa bản PDF. Khi đóng, trả focus về control gọi sheet.

### AIResult / SummaryHistory

Heading “Tóm tắt” + label “AI tạo” + source scope. Mỗi ý là list item, paragraph
16/27, evidence disclosure hoặc quote phụ 14/22 và reference text. Dùng separator
giữa kết quả độc lập, không card cho từng ý. Metadata model/time nằm trong lịch sử/
chi tiết; không đứng trước nội dung như heading quan trọng.

Luồng hiện tại cần chuẩn bị chunk là giới hạn backend: vẫn cho thấy bước theo tiến
trình “Chuẩn bị nội dung → Tạo tóm tắt”; chunk raw/ID chỉ ở disclosure “Nội dung dùng
để tạo”. Chưa gộp request/cắt bỏ guard nếu backend chưa hỗ trợ. Cấu hình thiếu:
giải thích ngắn, không bắt người học đọc tên biến env.

Lịch sử cũ có nhãn “Nguồn đã thay đổi”; không mở reference cũ vào nguồn hiện tại.
Loading có text đang làm, error có recovery đúng lỗi, 429 không gắn nhãn thành công,
không retry trả phí tự động. Không thêm biểu tượng success nghĩa “AI đã đúng”.

## Ma trận trạng thái bắt buộc nghiệm thu

| Surface | Các state cần thiết |
| --- | --- |
| Library | initial loading, empty, populated, filtered empty, fetch error/stale, deleting |
| Upload | idle, drag-over, selected, invalid/unsupported/too large, sending, failure, success/navigation |
| Reader | loading, ready PDF/image, DOCX download fallback, missing doc, file render error, processing/failed |
| Tree | not built, ready, flat warning, empty source, building, stale, manual rebuild warning, edit/conflict |
| Corrections | raw, draft, saving, saved, restore, source/revision conflict |
| AI | unconfigured, source empty, prepare, ready, generating, saved, provider error/429, stale, historical |

Các state chưa quan sát trực tiếp phải đánh dấu chưa kiểm, không tự tick PASS bằng
spec hoặc bằng việc đã có unit test.
