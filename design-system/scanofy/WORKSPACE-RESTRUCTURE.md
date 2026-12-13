# Workspace v2 — đưa công việc ra vùng trung tâm

**12/12/2026 — prototype v3:** người dùng yêu cầu thiết kế lại cho dễ
dùng, có kéo thả và sắp xếp panel hợp lý cho tác vụ AI. V3 gom Đọc, AI và Canvas
vào một màn hình ba vùng: cây (kèm kết quả) bên trái, tài liệu hoặc Canvas ở giữa,
bảng **AI theo phạm vi** cố định bên phải. Tạo một kết quả AI chỉ cần chọn rồi
bấm, thay cho 5 bước như hiện tại. Kéo mục hoặc đoạn vào bảng AI để đổi phạm vi,
kéo vào Canvas để đặt cạnh kết quả. Thao tác nào cũng có cách bấm thay thế.
[README v3](prototype/workspace-v3/README.md) ·
[Mở prototype](prototype/workspace-v3/index.html).

**12/12/2026 — v3 đã triển khai vào `fe/`:** khung ba vùng nằm ở
`fe/components/reader/document-reader.tsx` và `workspace.css`. Mỗi bên dùng một
`<dialog>` (`workspace-panel.tsx`): cố định cạnh tài liệu khi đủ rộng (Mục lục từ
1280px, Bảng AI từ 900px), hẹp hơn thì thành drawer có giữ focus và trả focus.
Bên trái là `document-explorer.tsx` (cây có ô lọc, đoạn trên trang, bộ lọc hiển
thị). Bên phải là `ai-dock.tsx` (phạm vi, đoạn đang chọn, 6 tác vụ, kết quả,
nguồn gửi cho AI). Kéo được bốn kiểu: mục cây → Bảng AI (đổi phạm vi), mục cây →
Canvas (đặt tối đa 8 đoạn của mục), kết quả → Canvas, đoạn → Bảng AI hoặc Canvas.
Các panel cũ (inspector, node-chunk/summary/learning) đã bỏ.

Khác prototype, do backend giữ nguyên:
- Không có “Tạo bản mới” và nút hủy. Backend trả lại kết quả đã có khi cùng tập
  nguồn, loại và tùy chọn, nên bấm tác vụ đã có kết quả sẽ mở bản đã lưu, không
  gọi AI.
- Thao tác nhanh trên đoạn (Giải thích, Dịch) chạy trên mục sâu nhất chứa đoạn đó.
  AI chỉ làm việc theo mục.
- Số kết quả AI cạnh mục cây chỉ hiện cho mục đã mở trong phiên.

Kiểm chứng: `npx playwright test` 47/47 (thêm `tests/workspace.spec.ts`: kéo thả
thật, drawer, giữ bản nháp, khổ hẹp/thấp, trạng thái lỗi), cùng `eslint`, `tsc`
và `next build` sạch.

**11/12/2026 — scope mới được duyệt:** đã tích hợp Canvas cho từng tài liệu theo
prototype canvas: kết quả đã lưu ra vùng trung tâm, source companion, placements,
camera và metadata restore. Tạo AI vẫn theo node trong Trình đọc; đây chưa phải
toàn bộ workbench A bên dưới. Multi-document host B và palette C vẫn là proposal.
Xem [scope thực thi và nghiệm thu](CANVAS-INTEGRATION-QA.md).

10/12/2026 · **Đề xuất để review**, chưa sửa source ứng dụng hoặc thay thế page
override đã duyệt. Căn cứ: phản hồi người dùng về panel phải quá tải.

**Bổ sung 11/12/2026:** người dùng đã yêu cầu canvas prototype để thử trước.
[Canvas có liên kết nguồn](prototype/canvas/README.md) hiện có kéo đoạn/kết quả,
pan/zoom, chọn nhiều, nguồn đúng trang/block, undo và restore bố cục; 22/22 ca
Playwright qua. Đây vẫn là prototype độc lập, chưa duyệt triển khai canvas vào app.

## Vấn đề thực tế

Scanofy hiện có nhiều tính năng, nhưng tổ chức không gian vẫn là Reader với cột
công cụ. `DocumentContextPanel` đặt `DocumentTreePanel` trong `InspectorFrame`;
Tree mount `NodeChunkPanel`, rồi Chunk chứa cả Summary/Learning panels. Cây, chọn
nguồn, chunks, cấu hình tác vụ, đọc kết quả, lịch sử và export cùng chia sẻ vùng
hẹp bên phải. Người dùng khó hình dung đối tượng mình đang làm việc.

Workspace cần thể hiện **phạm vi đang chọn → hành động theo phạm vi → kết quả
có thể mở lại → nguồn để đối chiếu**, cùng tính liên tục của context.

## Phân vùng đề xuất

```text
Tên workspace                          Tìm thao tác / preferences
[Tài liệu A] [Tài liệu B]                           document tabs
───────────────────────────────────────────────────────────────
Explorer            Mục đang chọn / phạm vi / tác vụ
                    ───────────────────────────────────────────
Tài liệu            VÙNG LÀM VIỆC                NGUỒN ĐỐI CHIẾU
  Cây nội dung      PDF hoặc kết quả đang mở     Mở khi cần
  Kết quả của mục   Đọc / luyện tập / xuất       Citation → đúng đoạn
                    Inspector mở theo đối tượng, không chứa AI dài
```

| Nội dung | Vị trí đích | Hành vi |
| --- | --- | --- |
| Tài liệu/cây/phạm vi | Explorer trái | Chọn mục đổi scope rõ; giữ kết quả của mục |
| Tóm tắt/câu hỏi/giải thích/dịch/flashcards | Toolbar theo scope ở giữa | Chọn task → xác nhận scope/options/phí → chạy explicit |
| Kết quả AI | Vùng làm việc trung tâm | Đối tượng có provenance/history/export, mở lại từ Explorer |
| PDF/ảnh nguồn | Nội dung chính khi đọc; lane đối chiếu khi làm với kết quả | Một active renderer; citation mở đúng đoạn, kết quả vẫn bên cạnh |
| Chi tiết block/correction/metadata | Inspector đóng mặc định | Chỉ ngữ cảnh của đối tượng được chọn |
| OCR raw dài | View đọc văn bản trong workbench | Kỹ thuật ở disclosure, không đẩy hàng chục block trước editor |
| Chọn engine/reprocess/jobs | Thao tác cấp document | Không trộn OCR và tác vụ học trên node |
| Export | Cạnh đối tượng/kết quả đang mở | Giữ snapshot/source guards hiện có |

Không mở Inspector cùng lane đối chiếu khi nội dung quá hẹp. Lane nguồn là một
phần workbench có thể bật/tắt. Ở mobile, Nguồn/Kết quả là hai view chính với đường
quay lại rõ; drawer dành cho điều hướng/chi tiết.

## Luồng prototype

1. Chọn mục trong cây; scope hiện trên workbench.
2. Chọn task, xác nhận. Kết quả ở giữa và có mục riêng trong Explorer.
3. Bấm citation mở đúng đoạn/trang nguồn; scope kết quả không bị đổi theo highlight.
4. Chuyển tài liệu rồi quay lại giữ mục/kết quả đang mở, không generation lại.
5. Tập trung ẩn chrome phụ; Inspector chỉ mở khi cần xem thông tin vùng chọn.

Tính interactive nằm ở vòng chọn–thao tác–tạo đối tượng–đối chiếu–tiếp tục. Tabs
hỗ trợ context; chỉ thêm tabs lên bố cục cũ chưa giải quyết vòng làm việc.

[Mở prototype v2](prototype/workspace-v2/index.html) ·
[Hướng dẫn thử](prototype/workspace-v2/README.md) ·
[Sáng](prototype/workspace-v2/evidence/work-light.png) ·
[Tối](prototype/workspace-v2/evidence/work-dark.png) ·
[Mobile](prototype/workspace-v2/evidence/work-mobile.png).

Prototype thao tác được: chọn node/block, tạo/mở kết quả mẫu, citation đối chiếu,
chuyển/ghim/đóng tab, restore metadata, focus, Ctrl/Cmd K, kéo node (có click
alternative), export mẫu và mobile source/result back path. Không gọi API/OCR.
Nguồn HTML/kết quả cố định, không dùng chứng minh geometry PDF hoặc chất lượng
AI. Chưa mô phỏng editor/dirty guard, undo, reorder tabs, upload hoặc canvas tự do.
Prototype v1 được giữ nguyên.

## Tích hợp production theo từng bước

**A — Single-document workbench, ưu tiên review.** Giữ `/documents/[id]`, đưa cây
sang Explorer và task/kết quả ra giữa. Tách presentation launcher/result viewer
khỏi owner chunks/learning; không nhân bản state hoặc request. Giữ một renderer
PDF qua đổi Nguồn/Kết quả, không mount bản PDF thứ hai để đối chiếu.

Cần integration spike cho selection/owners; không xem đây là sửa CSS. Pending
generation, draft tree/correction, history policy cũ, manual tree warning và stale
source guards phải giữ qua chuyển view. Citation cũ không được dẫn tới OCR mới.

**B — Multi-document host.** Sau A ổn định mới tích hợp tabs/pin/order/restore,
Browser Back/Forward và route reconciliation. Chỉ document active có canvas; tab
inactive giữ metadata nhẹ. Không thêm state package hoặc route chỉ để làm tabs.

**C — Contextual/keyboard layer.** Action registry gọi callback hiện có; palette,
floating actions và drag theo scope. Không implicit paid call khi chọn node, kéo,
mở citation hoặc restore. Saved undo vẫn là scope riêng có revision guards.

Nghiệm thu A: task/kết quả không còn trong Inspector; trọn vòng node→AI→citation→
source→result giữ đúng scope/draft, không double generation; desktop/mobile/theme/
keyboard và regression qua. B/C cần review phạm vi riêng.

## Design System và kiểm chứng

Kế thừa MASTER: Inter, neutral/link blue, reading16/27, radius nhỏ, divider thay
card; trang nguồn giữ màu. Đây là candidate override, chưa ghi đè quy tắc “AI
trong Inspector” của Reader hiện hành trước khi review hướng mới.

Skill ui-ux-pro-max được dùng cho vai trò drawer, context, disclosure và focus.
CLI query drawer trả off-topic cả sau retry nên không dùng ranking làm chứng cứ;
dùng guidance trực tiếp trong SKILL và audit nesting/flow. Stack search xác nhận
focus-visible; prototype dùng native controls, không cài Tailwind/dependency.

**14/14 Playwright prototype checks PASS**, không pageerror, chỉ GET asset cùng
origin và không business API request. Width320/390/768/1100/1440, height568,
light/dark không overflow; chưa thay screen-reader review/PDF geometry thật.
Escape trong search dialog được sửa và retest trước khi chốt. Không sửa `fe/`
hoặc `be/`; không chạy lại regression ứng dụng cho thay đổi chỉ ở design-system.
