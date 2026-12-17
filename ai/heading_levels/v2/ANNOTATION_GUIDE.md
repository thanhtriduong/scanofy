# Gán nhãn cây tiêu đề v2

## Đơn vị gán nhãn

Đọc trang gốc trước output OCR. Nhãn thuộc PDF nguồn và revision hash của nó,
không thuộc block của engine. Mỗi đơn vị có ID bền vững, text nguyên văn và
vùng normalized `[x0,y0,x1,y1]`. Giữ nhiều regions nếu một heading trải nhiều dòng
hoặc vùng rời; không tạo heading mới chỉ vì OCR tách dòng.

## Quy tắc phân loại

| Trường hợp | Role và cách xử lý |
|---|---|
| Tên bài báo/sách | `document_title`, depth/parent null |
| Chương, Bài, mục đánh số hoặc không đánh số thuộc outline | `section_heading`, depth/parent theo cây |
| Abstract, phụ lục, tham khảo | Section nếu là mục nội dung thực sự; không chỉ suy từ cỡ chữ |
| Khung “Em có biết”, mục tiêu học tập | `callout_title`, không tự chiếm cấp của outline |
| “Luyện tập”, “Vận dụng” | Xét mục lục/ngữ cảnh: có thể section kết bài hoặc nhãn khung; ghi lý do nếu mơ hồ |
| Chữ trong sơ đồ, chú thích hình/bảng | `caption` hoặc `other`, không là outline heading |
| Tên chương lặp trên đầu trang | `running_header`, trừ lần thực sự mở chương |
| Heading xuất hiện trong mục lục | `toc_entry`, không nhân đôi node outline |
| Dòng in đậm đầu đoạn | `body` nếu không mở một đơn vị nội dung |
| Chưa phân xử được | `uncertain`, không dùng làm negative |

Root tài liệu ngầm depth 0; section đầu tiên depth 1. Tên tài liệu không cộng
thêm một tầng vào depth. Parent phải là section; depth bằng parent.depth + 1.
Không ép cấp theo font toàn bộ tài liệu khi mục lục/đánh số cho thấy khác.

Nếu đoạn PDF bắt đầu giữa chương, tạo ancestor `context_only=true` không có
regions. Parent đó giữ độ sâu thật nhưng không được tính như một heading
quan sát được. Chấm parent cho con trực tiếp của ancestor ngoài đoạn báo riêng.

## Ca split/merge và mất nội dung

- “Bài 1” và tên bài in cạnh/dưới nó là một heading nguồn, không hai tầng.
- Một block OCR chứa heading + đoạn văn: alignment `merged`; không gán cấp
  heading cho toàn block khi huấn luyện classifier cấp thuần.
- Heading nguồn khớp nhiều block: `split`; lưu đầy đủ block IDs. Chưa có bước
  ghép tự động được nghiệm thu thì loại khỏi train cấp, vẫn chấm pipeline.
- Hai heading nguồn rơi vào một block: mỗi link ghi merged, không nhân bản
  block thành hai mẫu cấp khác nhau.
- Engine bỏ sót: `missing`, block_ids rỗng. Không xóa node khỏi GT.
- Có vài cách khớp tương đương: `ambiguous`, người duyệt phân xử bằng ảnh gốc.

## Hoàn tất và kiểm duyệt

`complete=true` nghĩa đã rà toàn vùng trang về heading, role và parent, kể cả
heading OCR bỏ sót. Không nghĩa chỉ những node đang hiện đều đúng.

Ghi tên/người hoặc tác nhân gán nhãn, reviewer và basis. `reviewed` cho phép
self-review có khai báo. `independent_review` chỉ khi người khác thực sự duyệt;
không đổi tên cùng tác nhân để tạo cảm giác có hai người.

Alignment được duyệt riêng sau GT. `negatives_reviewed=true` chỉ khi đã kiểm
vùng không khớp heading và hard negatives; mọi node nguồn vẫn phải có link
hoặc missing. Sửa GT làm đổi hash, vì vậy alignment cũ phải được rà lại.

Test cần nguồn/family mới và duyệt độc lập. Nếu đã xem lỗi test để sửa feature,
prompt, luật hoặc decoder, chuyển nó thành dev và lập test mới cho kết luận cuối.
