# AI theo đoạn: thanh nổi + popup kết quả

13/12/2026 · **Prototype độc lập để review.** Dữ liệu tự tạo, kết quả soạn sẵn, không
gọi API, không đọc tài liệu người dùng. Mở bằng:

```powershell
python -m http.server 8769 --directory design-system/scanofy
```

rồi vào `http://127.0.0.1:8769/prototype/block-popover/`.

## Vấn đề

- Bấm **Giải thích** trên một đoạn thật ra gửi cả *mục chứa đoạn*. Với hình (không có chữ),
  AI chỉ nhận được phần chữ khác của mục (ví dụ dòng tên tác giả), nên kết quả vô nghĩa.
- Kết quả hiện ở bảng AI bên phải, cách xa đoạn đang đọc.

## Cách làm

| Tình huống | Thanh nổi cạnh đoạn | Kết quả |
| --- | --- | --- |
| Đoạn văn, công thức | Giải thích · Dịch → EN · Tóm tắt (chỉ khi đoạn đủ dài) · Lên Canvas | Popup cạnh trang, ngang với đoạn nguồn |
| Shift + bấm nhiều đoạn | "3 đoạn · Tr.1–2" · Tóm tắt · Lên Canvas | Popup tóm tắt đúng các đoạn đã chọn |
| Hình | "AI chưa xem được hình" · **Giải thích chú thích** (nếu có chú thích kề bên) | Chuyển sang chú thích và giải thích chú thích |
| Tiêu đề | Dịch · **AI cho cả mục** (đổi phạm vi bảng AI) | Tác vụ theo mục vẫn ở bảng AI |

**Phạm vi là đúng các đoạn được chọn**, không phải cả mục. Trắc nghiệm, tự luận, flashcards
và tóm tắt cả mục vẫn ở bảng AI: kết quả dài và vốn làm theo mục.

### Popup

- Không chặn thao tác (non-modal): vẫn cuộn, đọc, chọn đoạn khác được. Esc đóng popup và trả
  focus về thanh nổi; Esc lần nữa bỏ chọn và trả focus về đoạn.
- Vị trí: **bên phải trang, ngang với đoạn nguồn**, nổi trên mép bảng AI, không bao giờ che chữ
  của tài liệu. Cửa sổ hẹp thì nằm ngay dưới đoạn; thiếu chỗ thì cuộn trang lên, không đè nguồn.
- Đang tạo: khung xương + "thường mất 5–10 giây, bạn vẫn đọc tiếp được".
- Mỗi ý có chip **Tr.x ¶y**: bấm để nháy đoạn nguồn, popup vẫn mở.
- Chân popup: trạng thái lưu ("Vừa tạo · đã kiểm tra trích dẫn" / "● Đã lưu · mở lại không tốn
  phí"), **Ghim vào bảng AI**, **Lên Canvas**, Sao chép. Kết quả không ghim vẫn được lưu và mở lại
  tức thì khi chọn lại cùng đoạn + tác vụ.
- Điện thoại: thanh nổi dính đáy màn hình, popup thành **bottom sheet** cao tối đa 75%.

## Khi đưa vào app (ước lượng ~1 ngày)

Backend
- Thêm phạm vi **"các đoạn được chọn"** bên cạnh phạm vi mục: chunk từ danh sách `block_id`
  (cùng tài liệu, cùng source fingerprint), khóa cache theo tập block + tác vụ + tùy chọn.
- Giữ nguyên kiểm tra trích dẫn, schema JSON, chặn mục quá ít chữ (ngưỡng theo đoạn nên thấp hơn
  ngưỡng theo mục, khoảng 40 ký tự).
- Hình: tìm block `caption`/`image_caption` liền kề trong cùng trang để gợi ý "Giải thích chú thích".

Frontend (`fe/components/reader`)
- Thay thanh "Đoạn đang chọn" ở đầu cột giữa bằng thanh nổi neo theo vùng block trên PDF.
- Popup dùng toạ độ viewport, cập nhật khi cuộn/zoom; bottom sheet dưới 768px.
- Ghim = đưa kết quả vào danh sách kết quả của bảng AI; Canvas dùng lại `placeBlocks`/kết quả có sẵn.
- Không gọi AI khi chỉ chọn, kéo, mở lại; chỉ khi bấm tác vụ.
