# Library — Overrides

Route `/` · DRAFT · kế thừa [Master](../MASTER.md) và [Components](../COMPONENTS.md).

Interaction supplement: [Library/Upload flows](../INTERACTIONS.md) và
[keyboard/pointer](../KEYBOARD-SHORTCUTS.md). Quick preview/tab/drop feedback là
proposal được thử trong prototype, chưa là tính năng của route Library hiện tại.

## Chỉ thay các thuộc tính sau

| Thuộc tính | Override |
| --- | --- |
| Content width | Max 1120px; căn giữa trong phần còn lại sau sidebar |
| Header | Title 24/32; description 14/22 một dòng; CTA upload bên phải desktop |
| Primary action | “Tải tài liệu lên”; khi upload mở, submit “Tải lên và phân tích” là primary trong vùng form, trigger ngoài đổi thành secondary/close |
| Row spacing | 16px ngang, height≥64; mobile 12px và height≥80 để wrap |
| Search/filter | Cùng một hàng control40 trên desktop; mobile search full-width, filter+refresh hàng sau |
| Upload section | Inline panel radius8 duy nhất có outline; không có card bọc ngoài card |
| Status placement | Cột status ổn định; trên mobile đặt dưới filename cạnh metadata |
| Mobile navigation | Header gọn có brand/menu, không biến mất hoàn toàn khi sidebar ẩn |

## Bố cục đề xuất

```text
Sidebar   Thư viện tài liệu                    [Tải tài liệu lên]
          Mở lại tài liệu và tiếp tục đọc.

          [Tìm theo tên........................] [Trạng thái ▾] [↻]
          -------------------------------------------------------
          file  Filename                        Status     [···]
                ngày · định dạng
          -------------------------------------------------------
```

Mặc định dùng list, không grid card hoặc KPI dashboard. “Mở tài liệu” ở mọi hàng
có thể bỏ khi link/row đã có affordance rõ; filename vẫn truy cập bằng keyboard.

## Upload và xử lý

- Dropzone vừa đủ cho chọn file, tên/size và giới hạn. Default chỉ có chọn file
  và phân tích tự động. Engine/fallback là “Tùy chọn phân tích” đóng mặc định.
- Không thay khả năng chọn engine/fallback; chỉ thay thứ bậc trình bày. Loại file
  không được hỗ trợ, >50MB hoặc nhiều file thả vào cần feedback cụ thể.
- Ghi rõ hiện chỉ xử lý một file/lượt; không im lặng lấy file đầu nếu người dùng
  thả nhiều file. Đây là thay đổi UX cần triển khai sau duyệt, chưa được sửa.
- Upload error ngay cạnh form; refresh library error cạnh list, không gom chung
  một banner làm mất ngữ cảnh. Giữ file/options khi lỗi và cho thử lại.
- Empty library có CTA upload. Filtered empty có “Xóa bộ lọc”, không hướng upload.
- Khi đang xử lý, trạng thái text rõ và không fake tiến độ %. Không ép đợi xử lý
  xong mới mở file gốc nếu reader đã hỗ trợ.

## Nghiệm thu sau triển khai

Kiểm 0/1/50+ file; tên tiếng Việt >120 ký tự; 320/390/768/1024/1440px; 200% zoom;
Tab/Enter/Escape; delete cancel/failure/focus; upload failure/retry; unavailable
engine; filter empty; refresh giữ vị trí và selected context. Không gọi model thật
chỉ để xác minh giao diện.
