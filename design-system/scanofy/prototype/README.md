# Interactive workspace prototype

Độc lập với app Scanofy; HTML/CSS/JS không dependency, font Inter/OFL dùng asset
Design System đã có. [Mở prototype](index.html).

Để localStorage và clipboard ổn định, chạy từ root repository:

```powershell
.\be\.venv\Scripts\python.exe -m http.server 8765 --bind 127.0.0.1 --directory design-system/scanofy
```

Mở `http://127.0.0.1:8765/prototype/`. File URL có thể dùng, nhưng storage/clipboard
phụ thuộc browser; không coi file-origin là security model production.

## Kịch bản review 5–10 phút

1. Library → “Xem nhanh” → Escape: tab count không đổi. Mở hai tài liệu.
2. Menu tab → pin; thử close pinned; reorder unpinned bằng drag và nút move.
3. Kéo separator, dùng keyboard arrows, dùng slider. Collapse và focus mode rồi thoát.
4. Chọn region trên trang, chọn block trang2 từ Inspector, “Xem nguồn”. Thử block
   không có bbox: chỉ tới trang, không tạo geometry giả.
5. Sửa đoạn, đổi tab và quay lại. Thử close dirty/cancel. Save mô phỏng → undo/redo.
6. Ctrl/⌘K, gõ tên/lệnh, arrows+Enter; thử input undo không bị workspace bắt.
7. Reload sau khi lưu/đóng draft: tabs/page/layout restore; text edit và undo history
   không lưu. Nút Đặt lại xóa riêng namespace prototype.
8. Mobile390px: dùng buttons thay hover, ··· thay right click, sheet close/Escape.
9. Thêm file: metadata → mô phỏng → mở trang mẫu; không phải kết quả file của bạn.

## Giới hạn minh bạch

Trang gốc là HTML tổng hợp, không render PDF thật. Không OCR/AI/API/network fetch,
không file-content access, không tree drag, không multi-user/account sync, không
saved undo production. Dirty guard/revision mô phỏng không thay thế backend guards.
DOM prototype render đơn giản, không phải kiến trúc React/lifecycle để copy vào app.
Object actions hiện dùng dialog có focus management thay vì popover neo theo con
trỏ; thử được bộ lệnh theo đối tượng, chưa chốt hình thức context menu production.
Không có data cá nhân trong seed. Chỉ UI metadata persist; drafts/edits session-only.

Test bằng Playwright đã cài trong `fe`, không thêm dependency:

```powershell
node design-system/scanofy/prototype/tests.mjs
```

Cần server local ở trên. Kết quả và ảnh lưu trong `prototype/test-results/`;
[TEST-REPORT.md](TEST-REPORT.md) phân biệt phần đã kiểm và giới hạn chưa kiểm.
