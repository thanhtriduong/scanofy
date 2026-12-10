# Scanofy — Canvas có liên kết nguồn

11/12/2026 · **Prototype độc lập để review**. Không phải tính năng production.
Nguồn HTML tổng hợp và kết quả AI mô phỏng, không gọi API/OCR hoặc ghi DB ứng dụng.

## Mở để thử

[Canvas prototype](http://127.0.0.1:8767/prototype/canvas/) ·
[Bố cục sáng](evidence/canvas-light.png) · [Tối](evidence/canvas-dark.png) ·
[Đối chiếu nguồn](evidence/canvas-source.png) · [Mobile](evidence/canvas-mobile.png).

Nếu server chưa chạy, từ root `D:\EduScan`:

```powershell
.\be\.venv\Scripts\python.exe -m http.server 8767 --bind 127.0.0.1 --directory design-system/scanofy
```

## Thử trong một phút

1. Kéo **Các yếu tố ảnh hưởng** ở cột trái vào vùng trống trên canvas. Có nút
   **Thêm** tương đương cho touch/bàn phím.
2. Chuyển sang **Kết quả AI**, kéo một kết quả mẫu vào canvas. Di chuyển khối bằng
   thanh tiêu đề; `Shift + bấm` để chọn nhiều khối và kéo cùng nhau.
3. Bấm **Tr.2** hoặc một citation trên khối: mở đúng tài liệu/trang/block, giữ
   highlight. Có thể kéo chính đoạn trong bản gốc trở lại canvas.
4. Chọn đoạn trích rồi **Tóm tắt mẫu / Giải thích mẫu**. Kết quả mới chỉ tham chiếu
   đúng các đoạn đã chọn, không tự mở rộng sang tài liệu khác. Nội dung soạn sẵn,
   không có model inference, không phải phép đánh giá chất lượng AI.
5. Kéo nền để pan; **Alt + cuộn** hoặc nút ± để zoom. **Vừa khung** tìm lại nội
   dung nếu đi xa. Bấm **Mở** hoặc Enter trên khối để đọc đầy đủ.
6. Thử chuột phải/menu **Đổi vị trí**, **Thu gọn**, **Nối khối**, **Dỡ khỏi canvas**;
   Hoàn tác/Làm lại chỉ ảnh hưởng bố cục, không sửa/xóa nguồn.
7. Reload giữ bố cục. Mobile dùng nút Nguồn & kết quả, tap Thêm và view nguồn
   toàn màn hình; nút đóng quay lại khối đang chọn.

Canvas mở sẵn hai đoạn trích và một kết quả để thấy các đường dẫn nguồn. Khi
kéo/thêm đối tượng đã có, bản thử đưa tới khối đó thay vì tạo bản sao trùng.

## Tương tác và phím

| Thao tác | Điều khiển |
| --- | --- |
| Chọn nhiều | Shift/Ctrl/Cmd + bấm khối |
| Di chuyển khối | Kéo thanh tiêu đề; hoặc mũi tên khi khối có focus, Shift đi64 thay16 |
| Đổi vị trí không kéo | Menu → Đổi vị trí → nhập X/Y → Áp dụng |
| Pan | Kéo nền; Space + kéo; chọn công cụ bàn tay; mũi tên khi canvas có focus |
| Zoom | Alt + cuộn quanh con trỏ; hoặc ±/100% |
| Vừa toàn bộ / vùng chọn | Shift+1 / Shift+2 hoặc nút tương ứng |
| Mở nội dung / menu | Enter / Shift+F10 khi khối có focus |
| Hủy | Escape hủy kéo/đường nối hoặc đóng overlay trên cùng |
| Dỡ khỏi canvas | Delete/Backspace trong canvas hoặc nút/menu; nguồn vẫn còn |
| Hoàn tác / làm lại | Ctrl/Cmd+Z / Ctrl/Cmd+Shift+Z ngoài input/dialog |

Giữ phím trình duyệt Ctrl/Cmd+F/W/T, Ctrl/Cmd+wheel và Alt+Left/Right. Gesture
pinch đa điểm chưa mô phỏng; có touch pan và các nút zoom. Không bắt phím khi nhập.
Ở mobile, **Đặt lại bố cục** nằm trong Hướng dẫn để toolbar không tràn320px.

## Liên kết nguồn và dữ liệu lưu

- Mỗi placement lưu `id/ref/x/y/collapsed`. Ref trỏ vào registry mẫu bất biến;
  registry ánh xạ tới document/snapshot/page/block. Kết quả giữ đúng danh sách
  source refs. Di chuyển/fold không viết lại các ref này.
- Đường **nét đứt “nguồn”** tự dựng từ các ref tới placement đoạn trích nếu placement
  có trên board. Dỡ placement đoạn trích không xóa nguồn; kết quả vẫn mở được nó.
- Đường **nét liền “liên quan”** do người dùng nối, không phải chứng cứ nguồn hoặc
  khẳng định quan hệ nhân quả. Được lưu/undo riêng.
- Namespace `scanofy.canvas-prototype.v1` chỉ giữ metadata bố cục/view/ref cùng
  `registryVersion`, không lưu raw text/file bytes/API key. Nội dung được dựng lại
  từ dữ liệu mẫu cố định. Sai registry/snapshot version thì không rebind vào nguồn
  mới. Không restore modal, vùng chọn hoặc undo history sau reload.
- Corrupt/unknown ref bị từ chối; storage bị khóa/quota vẫn cho thao tác trong
  phiên. Giới hạn80 khối, tối đa4 đoạn cùng một tài liệu cho kết quả mẫu.
- Các phép di chuyển/add/remove/fold/nối/reset có undo trong phiên, tối đa40
  bước. Camera không nằm trong undo. Reset cần xác nhận và không sửa tài liệu.

## Kiểm chứng

Với server chạy, từ root repo:

```powershell
node design-system/scanofy/prototype/canvas/tests.cjs
```

**22/22 Playwright checks PASS**, [kết quả](evidence/results.json). Có native drag
từ danh mục và bản gốc, tọa độ sau zoom, curve khớp mép khối trong sai số2px,
nguồn đúng sau move/remove/undo, scope kết quả, pointer Escape, reset/undo ID,
keyboard, touch pan qua Chromium input, restore, stale registry/storage refusal.
Width320/390/768/1024/1440, height568, light/dark và chuyển dock desktop/mobile
không tràn ngang. 0 pageerror; chỉ GET assets cùng origin, không business API.

Không thay thế QA screen reader/thiết bị touch thật/PDF geometry hoặc nghiệm thu
model. Zoom overview có thể làm chữ nhỏ; Mở khối và bản gốc dùng vùng đọc riêng.
Các lỗi toolbar320 và ID qua reset/undo đã sửa trước lượt cuối. Harness touch dùng
input Chromium thật thay pointer event giả; kết quả cũ không dùng làm PASS cuối.

## Phạm vi

Lấy cảm hứng từ tương tác highlight→whiteboard, pan/zoom và mở lại vị trí nguồn:
[Heptabase UI logic](https://wiki.heptabase.com/user-interface-logic),
[PDF/highlights](https://wiki.heptabase.com/pdf-annotation),
[keyboard/mouse](https://wiki.heptabase.com/keyboard-shortcuts).
Không sao chép giao diện, nội dung hay tài nguyên Heptabase.

Giữ MASTER Inter/neutral/blue, divider, card chỉ dùng cho đối tượng trên canvas.
Skill ui-ux-pro-max: query `dragging movements --domain ux` xác nhận cần lối bấm
tương đương; stack focus-visible dùng cho native controls. Không cài dependency.

Chưa có PDF.js thật, text-selection OCR, upload, editor, collaboration, grouping,
multi-board, undo transaction backend, sync nhiều máy hoặc liên kết khái niệm tự
động. Chưa tích hợp frontend/backend; cần review tương tác này trước scope production.
