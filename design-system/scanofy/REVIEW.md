# Gói duyệt Design System

**DRAFT — chưa triển khai.** Người dùng yêu cầu duyệt trước khi chỉnh source.
Không có thay đổi React/CSS/config/dependency trong batch này. File PDF viewer
đã có sửa riêng từ trước và các skill mới trong `fe/.agents` được giữ nguyên.

## Tài liệu để duyệt

1. [Master](MASTER.md): hướng chung, tokens và quy tắc.
2. [Audit](AUDIT.md): vấn đề hiện tại, bằng chứng và thứ tự xử lý.
3. [Library override](pages/library.md) và [Reader override](pages/reader.md).
4. [Components](COMPONENTS.md): hợp đồng trạng thái và tương tác.
5. [Bảng xem trực quan](preview.html): specimen độc lập, không phải UI đã áp dụng.
6. [Implementation Plan theo 4 phase](IMPLEMENTATION_PLAN.md): dependencies,
   file allowlists, mapping đủ 21 findings, rủi ro và gates; chờ duyệt, chưa thực thi.
7. [Interaction stage + plan hợp nhất](IMPLEMENTATION-PLAN.md) và
   [interactive workspace prototype](prototype/index.html): review flows thật
   trước integration, không đồng nghĩa đã cho phép sửa source frontend.

Kế hoạch 4 phase mới là đề xuất tổ chức triển khai chi tiết theo yêu cầu tiếp theo;
bảng batch cũ bên dưới chỉ là thứ tự định hướng lịch sử, không là scope thực thi
song song. Các giới hạn mới về API/routes/domain state được nêu trong plan.

## Những quyết định trọng tâm

| Quyết định đề xuất | Tác động sau khi duyệt |
| --- | --- |
| Inter Variable hỗ trợ Vietnamese; giữ xanh #2E5BFF | Giải quyết fallback glyph của Host Grotesk, giữ nhận diện màu |
| Control6px / row4px / surface8px | Bỏ pill mặc định; hình thức sắc nét, ít bo hơn |
| List/section thay card lồng nhau | Nội dung gọn hơn, bớt viền và màu cạnh tranh |
| Inspector theo tác vụ, drawer/sheet khi hẹp | Reader không đẩy mọi công cụ xuống dưới PDF |
| Giấu engine/chunk/span vào nâng cao | Luồng học tập dễ đọc, vẫn giữ công cụ kỹ thuật |
| Light triển khai trước; dark có token proposal | Không mở rộng sang theme switch trước khi light đạt nghiệm thu |

Chỉ bắt đầu triển khai khi người dùng duyệt các quyết định hoặc nêu chỉnh sửa.
Không tự xem im lặng là duyệt. Không cần phê duyệt riêng cho việc đọc tài liệu hoặc
chỉnh bản nháp trong `design-system` nếu người dùng yêu cầu tiếp.

## Thứ tự triển khai đề xuất sau duyệt

| Batch | Phạm vi | Điều kiện hoàn tất |
| --- | --- | --- |
| 1 | Semantic tokens, font role/reset, buttons/fields/badges, shell | Computed style đúng; không phá layout hiện có; contrast/focus đạt |
| 2 | Library + upload/options + error/empty/delete | Desktop/mobile/keyboard; không đổi upload/API behavior |
| 3 | Reader shell + responsive inspector/sheet | Source vẫn trong vùng nhìn; focus/scroll đúng; giữ geometry regression |
| 4 | Tree/editor/source/AI/result/history | Conflict/draft/stale/error đầy đủ, không tự gọi model |
| 5 | Nghiệm thu visual/a11y; dọn legacy có căn cứ | So sánh ảnh, 200% zoom/reduced-motion, không còn token/style lệch |

Không gộp nâng framework, viết model API mới hoặc thay backend schema vào đợt
đổi thiết kế. Hai component legacy chưa được import cần xác minh rồi mới dọn.

## Checklist nghiệm thu thiết kế sau triển khai

- [ ] Tokens khớp Master/JSON, không raw hex/amber/pill ngoài ngoại lệ.
- [ ] Màu chữ/focus/control đạt từng cặp trên nền thực; không chỉ trên swatch.
- [ ] 320/390/768/1024/1280/1440px, landscape height568, 200% zoom.
- [ ] Keyboard: skip link, nav, disclosure, editor, modal, source; focus restoration.
- [ ] Screen reader smoke thật; không thay bằng phép đếm aria attributes.
- [ ] Long title/OCR, empty/errors/stale/history; tiếng Việt và font loading.
- [ ] PDF rotation/CropBox/EXIF/DPR và mọi kiểm tra nguồn/correction giữ nguyên.
- [ ] Không thêm AI gradient, glow, dashboard KPI, card/pill không có chức năng.
- [ ] Không tự generation/retry mất phí khi mount, reload hoặc đổi lựa chọn.

Các checkbox chưa tick là chủ ý: đặc tả chưa được áp dụng nên chưa thể nghiệm thu
ứng dụng theo Design System này.
