# Reader — Overrides

## Production override — Canvas, 11/12/2026

**Alignment update:** Canvas dùng toàn chiều ngang, ẩn application sidebar và
processing tools; header54px/toolbar46px/catalog278px, card tự cao/citation inline.
Companion400px (360px ở1024–1199). [Đối chiếu](../CANVAS-PROTOTYPE-ALIGNMENT.md).

Người dùng đã duyệt tích hợp canvas trong route `/documents/[id]`. Bổ sung chế độ
**Trình đọc / Canvas** vào header. Canvas có catalog trái, bàn làm việc giữa và
source companion chỉ mở khi yêu cầu. Dưới1024px, source thay canvas và có nút quay
lại; dưới1024px, catalog là disclosure. Không có renderer PDF thứ hai.

Card chỉ dùng cho placement có thể di chuyển của đoạn trích/kết quả đã lưu.
Kế thừa semantic tokens, Inter, Lucide, neutral/link blue, radius control4–6/card7 theo prototype. Đường nét
đứt biểu thị citation nguồn; nét liền là liên quan thủ công, không phải chứng cứ.
Tạo AI giữ trong Trình đọc bằng flow hiện có; kết quả có nút **Đưa lên canvas**.
Inspector/tree/editor không remount khi đổi view. Lưu metadata cục bộ, không lưu
raw OCR/AI; nguồn/cây cũ không mở nhầm vào phiên bản mới.

Override này bổ sung Canvas, không tuyên bố đã hoàn thành toàn bộ workbench v2,
multi-document tabs hoặc command palette. [Nghiệm thu](../CANVAS-INTEGRATION-QA.md).

Route `/documents/[id]` · DRAFT · kế thừa [Master](../MASTER.md).

Production update 09/12/2026: batch Reader/Inspector đã được duyệt; tiến độ và
giới hạn ở [Implementation Plan](../IMPLEMENTATION-PLAN.md) và
[QA](../READER-INSPECTOR-QA.md). Spec bên dưới vẫn là hướng đích.

Interaction supplement: [Reader/Inspector flows](../INTERACTIONS.md) và
[state/source architecture](../UX-ARCHITECTURE.md). Multi-document host, persistent
view state và undo saved changes cần scope integration riêng; không gộp vào CSS.

## Chỉ thay các thuộc tính sau

| Thuộc tính | Override |
| --- | --- |
| Content max-width | Không dùng max1120 của Library; dùng hết workspace cho tài liệu |
| Header title | 14/20 weight600, 1 dòng visual; vẫn có một h1 semantic |
| Reading surface | PDF trắng nguyên bản trên canvas neutral; radius0 cho trang/bbox |
| Context | Inspector360 khi canvas còn≥560px; nếu không đủ thì drawer, không stack toàn bộ context sau PDF |
| Mobile | Header tối thiểu56 + toolbar; sheet cho Mục lục/Nguồn/AI; không tự chiếm toàn bộ trang |
| Primary action | Theo tác vụ đang mở: dựng/cập nhật cây, lưu edit hoặc tạo tóm tắt; không tất cả cùng primary |
| Height/scroll | Viewer dùng chiều cao khả dụng thực tế/dvh; bỏ giả định một header cố định 10.5rem cho mọi state |
| Document shadow | Chỉ page shadow theo Master; inspector section không shadow/card |

## Bố cục đề xuất

```text
Desktop đủ rộng:
Nav    tên tài liệu / Thư viện                          status · actions
       ---------------------------------------------------------------
       Trang / Zoom / Fit / Tùy chọn        | Mục lục · Chi tiết · AI
                                            | active section
                 TÀI LIỆU GỐC               | one main scroll region

Mobile / tablet:
       [Về]  tên tài liệu                    [···]
       [Trang] [Fit/Zoom] [Mục lục] [Nguồn/AI]
                 TÀI LIỆU GỐC
       context mở trong sheet khi được yêu cầu, đóng để về nguồn
```

Ẩn global sidebar khi đọc nếu nó làm tài liệu quá hẹp; giữ đường về Library.
Mục lục thật giữ ở inspector, thumbnail là navigation trang riêng; không tạo hai
cây outline trùng nhau. Khi chưa dựng cây vẫn dùng fallback hiện có nhưng nhãn rõ.

## Ưu tiên nội dung

1. File gốc và công cụ đọc.
2. Mục/đoạn đang chọn, source navigation.
3. Tóm tắt hoặc hành động học theo lựa chọn.
4. Processing, engine, geometry/span/revision trong “Nâng cao”.

Trạng thái processing/retry có thể mở dễ tìm nhưng không là hàng kỹ thuật thường
trực trước nội dung chính sau khi xử lý đã xong. “Tri thức/Luyện tập” chưa hoạt
động thì không được tạo mode switch giả có vẻ bấm được.

## Nguồn, AI và chỉnh sửa

- Bấm mục tới block của mục; bấm citation tới đúng block được dẫn; không làm đổi
  selection sang block đầu nhánh. Giữ mọi source/tree token checks hiện có.
- Chọn nguồn trên mobile phải đưa bản gốc vào vùng nhìn và feedback rõ; không
  để người dùng tự cuộn ngược qua PDF + nhiều panel để tìm highlight.
- Tree editor và OCR editor không mở chồng nhau. Chỉ một Save primary; cancel/
  conflict giữ đúng draft/focus. Metadata geometry ở disclosure sau nội dung.
- Tóm tắt nằm trong inspector AI, không trộn với raw chunks ngay trong tree.
  Vẫn yêu cầu bước chuẩn bị nếu backend chưa hỗ trợ gộp; dữ liệu chunk đặt ở
  disclosure phụ. Thông báo gửi nội dung/API phí giữ ở thời điểm tạo phù hợp.
- Error API không làm biến mất PDF/cây. Tóm tắt lịch sử ghi nguồn cũ; không hiển
  thị như bản hiện tại. Không tự retry generation khi reload hoặc chọn node.

## Nghiệm thu sau triển khai

PDF có rotation/CropBox, ảnh EXIF, zoom/fit/resize/DPR2; DOCX fallback; missing bbox;
long heading; flat tree; source correction/rebuild/manual-edit warning; stale tab;
summary unconfigured/429/history; keyboard tab/close sheet/focus restoration;
width320–1440, height568, 200% zoom, reduced motion. Giữ 26 browser regressions đã
có và mở rộng assertions layout/state đúng thay đổi đã duyệt; không coi con số
test cũ là chứng cứ nghiệm thu Design System mới.

## Implementation note — batch Reader/Inspector

Inspector dùng một native dialog: nonmodal trên desktop đủ rộng, modal drawer
trên mobile/tablet; cùng subtree, không đổi key của editor/tree/AI. Nút
Mục lục/Nguồn/AI cuộn tới section, không khai báo role tab. Chunk source đặt trong
disclosure phụ và summary có thứ bậc riêng; vẫn nằm trong owner NodeChunkPanel
hiện có để giữ snapshot/abort lifecycle. Chưa tách thành ba tab độc lập.

Chiều rộng360 mặc định,320–400, kéo cạnh hoặc dùng separator ←/→, Home/End và
slider. Thu gọn chỉ thay UI layout. Không ghi localStorage hoặc domain draft.
Đóng drawer sau source navigation có tọa độ; thiếu bbox giữ lý do trong panel.
Metadata và khả năng học tập chưa nối được đặt trong disclosure.
