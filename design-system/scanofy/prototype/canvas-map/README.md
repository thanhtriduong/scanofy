# Prototype: sơ đồ từ cây, ghi chú và mũi tên trên Canvas

Bản mẫu tĩnh, dùng dữ liệu tự tạo (bài *Quang hợp ở thực vật*) và không gọi API. Tham khảo cách
Heptabase biến tài liệu thành thẻ trên bảng trắng, rồi áp vào cây nội dung của Scanofy.

Chạy từ thư mục gốc của repo:

```powershell
.\be\.venv\Scripts\python.exe -m http.server 8769 --bind 127.0.0.1 --directory design-system/scanofy
```

Mở `http://127.0.0.1:8769/prototype/canvas-map/`.

## Kịch bản thử (5 phút)

1. **Dựng sơ đồ từ cây**: mỗi chương có một khung màu riêng, mỗi mục là một thẻ, đường nối theo
   quan hệ cha–con, xếp từ trái sang phải. Nút ▾ chọn độ sâu: Chương / Chương và mục / Tất cả cấp.
2. Bấm chip **“2 kết quả AI”** trên thẻ 2.1 để đặt các kết quả đã lưu ngay dưới mục đó; bấm lại để
   cất đi. Nút ‹ / **+3** trên thẻ chương dùng để thu gọn hoặc mở các mục con.
3. **Nhấp đúp vào chỗ trống** (hoặc nhấn `N`) để viết ghi chú. Thanh trên ghi chú có 4 màu, Sửa,
   Nối tới…, Tập trung và Xoá. Ghi chú để trống thì tự huỷ khi rời đi.
4. **Nối thẻ**: rê chuột vào một thẻ, kéo một trong 4 chấm ở mép sang thẻ khác. Cách khác cho bàn
   phím và màn hình cảm ứng: chọn thẻ, bấm **Nối tới…** (`C`), gõ để lọc (không cần dấu) rồi Enter.
   Chọn mũi tên để thêm nhãn (“giải thích”, “ví dụ”…), đảo chiều hoặc xoá. Hai thẻ nằm cùng cột
   thì mũi tên vòng ra bên phải, không cắt ngang các thẻ ở giữa.
5. **Tập trung** (`F`): chỉ sáng thẻ đang chọn cùng cha, con, kết quả AI và các thẻ nối với nó;
   phần còn lại mờ đi. `Esc` trả về đúng khung nhìn trước đó.
6. Kéo **nhãn khung chương** để dời cả chương. Kéo một thẻ thì thẻ bám lưới 8px (giữ `Alt` để bỏ
   bám); phím mũi tên dời thẻ đang chọn. **Sắp gọn** xếp lại theo cây nhưng giữ nguyên ghi chú.
7. **Mô phỏng: sửa cây** giả lập việc cây bị sửa sau khi đã dựng sơ đồ (1 mục đổi tên, 1 mục mới).
   Sơ đồ không tự đổi mà hiện thông báo kèm nút **Cập nhật sơ đồ**: tên mới được áp dụng, thẻ mới
   có nhãn “Mới”, còn ghi chú, mũi tên và thẻ bạn đã kéo thì giữ nguyên chỗ.
8. `Ctrl+Z` / `Ctrl+Shift+Z` hoàn tác và làm lại mọi thao tác: dựng, sắp gọn, kéo, ghi chú, mũi
   tên, thu gọn.
9. Bấm một mục trong **cây bên trái** thì Canvas cuộn tới thẻ đó. Nếu mục đang bị ẩn (thu gọn hoặc
   sâu hơn độ sâu đang chọn) thì sơ đồ tự mở ra để hiện nó.
10. Điện thoại (≤767px): thanh công cụ nằm ở đáy, sơ đồ mở ở mức thu phóng đọc được (60%) thay vì
    thu nhỏ cho vừa màn hình.

## Đã kiểm tra trên trình duyệt

Thử ở màn hình 1440×900 và điện thoại 375×812, giao diện sáng và tối: dựng sơ đồ, đặt kết quả AI,
tạo ghi chú, kéo nối, gắn nhãn, chế độ tập trung, thu gọn rồi hoàn tác, cập nhật khi cây đổi, lọc
trong menu nối và tự huỷ ghi chú trống. Không có lỗi console. Bản mẫu này chưa có bộ test tự động.

## Ghi chú khi đưa vào app

- **Phần lớn là frontend.** Sơ đồ dựng từ `DocumentTree` sẵn có, không cần API mới. Bố cục Canvas
  hiện lưu trong `canvas-model.ts` (các `items` kèm `links`), nên cần thêm:
  - ref `node` (id mục + `tree_fingerprint`) và ref `note` (id, chữ, màu);
  - nhãn trên `links`;
  - cờ `moved` cho mỗi thẻ, để dựng lại mà không ghi đè vị trí người dùng đã kéo.
- **Rủi ro chính: id mục có thể đổi khi dựng lại cây.** Cần khớp thẻ cũ với mục mới theo block
  nguồn đầu tiên, rồi mới theo tiêu đề. Mục không khớp được thì giữ lại dưới dạng thẻ “mục cũ”,
  không xoá âm thầm, đúng cách app đang xử lý kết quả AI cũ.
- **Không gọi AI.** Dựng sơ đồ, ghi chú và mũi tên đều không tốn phí. Chip kết quả AI chỉ đặt các
  kết quả đã lưu.
- **Bàn phím và màn hình cảm ứng** dùng “Nối tới…” thay cho kéo chấm nối. Thẻ là phần tử
  `role=group` có `tabindex`, Tab đi qua từng thẻ.
- **Ước tính:** khoảng 1,5–2 ngày (sơ đồ từ cây ~1 ngày; ghi chú và mũi tên có nhãn ~0,5–1 ngày),
  cộng thêm test Playwright.
