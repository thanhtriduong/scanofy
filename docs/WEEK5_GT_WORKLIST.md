# Tuần 5 — công việc GT còn lại (09/12/2026)

Nguồn kiểm kê: `ai/datasets/mdpbench-vi20-review-v7.json`. Hiện có **8 trang text
smoke, 10 trang cần metric structured và 2 trang cần bổ sung reference**. Cả 20
trang vẫn chờ người duyệt độc lập. Đây chưa phải benchmark chính thức.

## Thứ tự thực hiện

1. Hai trang reference còn thiếu cần người duyệt đọc độc lập hoặc thay source
   theo quy tắc khai báo trước. Slide 35 đã bổ sung legend/trục Y ở v7, nhưng mốc
   ngày trên cả hai chart vẫn nhòe; không suy luận từ khoảng tháng.
   Academicpaper 18 đã review từng phần ở v6 nhưng bìa inset còn chữ quá mờ,
   giữ pending; cần người duyệt đối chiếu hoặc thay source theo quy tắc khai báo trước.
   Flowchart academicpaper 19 đã bổ sung ở review v3,
   slide 10 ở v4, nhãn SEM academicpaper 21 ở v5.
   So ảnh gốc với annotation, không dùng prediction để điền GT. Chi tiết xem
   `GROUND_TRUTH_REVIEW_V3.md` đến `GROUND_TRUTH_REVIEW_V7.md`.
2. Chốt quy ước bảng trên textbook 45 và exam 1 trước khi áp dụng cho các bảng
   khó hơn. Mỗi ô lưu hàng/cột, nội dung và span; ô trống giữ trống. Plain text
   chỉ là phép chiếu riêng, không thay metric cấu trúc và không so HTML với OCR.
   Đã có prototype `score-tables`, reference 50 ô textbook 45 và header exam 1
   (hai ô có đường viền, khác HTML căn dòng). Tiếp theo adapter/matching output
   engine thật. Xem `TABLE_EVALUATION.md` và `EXAM1_TABLE_REVIEW.md`.
   Đã có report bắt buộc đủ 4 engine và ledger 0/4 chưa chấm trên scope hai bảng;
   xem `FOUR_ENGINE_TABLE_COMPARISON.md`. Không coi fixture là model thật.
   Đã có MinerU thật 2/2 bảng qua importer HTML: F1 cấu trúc 1.0000, cell CER
   23.52%; report hiện 1/4 scored. Xem `MINERU_TABLE_PILOT2.md`.
   Vintern cũng đã chạy hai trang với prompt/cap mặc định: thiếu grid ở trang
   đầu, truncation ở trang sau; không có điểm bảng. Tiếp theo kiểm tra nhánh bảng
   PaddleOCR/runtime Chandra. Xem `VINTERN_TABLE_PILOT2.md`.
   PaddleOCR table v1 đã inference và chấm trên hai trang: trả 1/2 bảng, micro
   F1 0.9804/CER 54.55%, có tính bảng bị bỏ sót. Hiện 3/4 đã inference, 2/4 scored;
   Chandra chưa được chuẩn bị theo xác nhận người dùng. Xem `PADDLE_TABLE_PILOT2.md`.
3. Chốt biểu diễn công thức và metric riêng trước khi mở rộng sang trang toán.
   Không coi LaTeX khác cú pháp nhưng cùng nội dung là lỗi chữ thuần một cách tự động.
4. Mỗi lần sửa tiếp tạo review version mới, giữ nguyên v1–v7; khóa lại input/GT/policy sau duyệt.
   Chạy ba engine trên cùng tập đã đủ điều kiện rồi báo coverage/common cohort.

## Hai trang cần bổ sung reference

| ID | Việc phải đối chiếu trên ảnh |
| --- | --- |
| `vi_academicpaper_18_photo` | V6 xác nhận banner/ISSN đã có; thêm logo/tên tạp chí ở bìa. Subtitle, dòng số phát hành và dấu nhỏ cuối bìa còn không đọc chắc; chưa đủ điều kiện whole-page CER |
| `vi_slide_35_photo` | V7 thêm trục Y/legend đọc chắc; hai dãy ngày trục X còn nhòe, không suy đoán từ khoảng tháng |

## Mười trang cần metric structured

| ID | Phạm vi phải chốt |
| --- | --- |
| `vi_textbook_45_digital` | Đã có reference bảng 50 ô và metric prototype riêng; còn matching output engine và phạm vi toàn trang/dòng điền |
| `vi_exampaper_1_digital` | Đã có reference header 1×2 ô và kiểm chứng synthetic; còn adapter/matching, watermark/footer và phạm vi toàn trang |
| `vi_textbook_43_digital` | Bảng/nhãn dấu thanh dạng hình, thứ tự đọc |
| `vi_textbook_25_photo` | Công thức sin/cos, nhãn trục/tick còn thiếu; trang cong/gấp |
| `vi_academicpaper_16_digital` | Bảng, nhãn giống lúa và biểu đồ; bổ sung figure text trước chấm |
| `vi_academicpaper_22_photo` | Bảng và phổ EDX; tách nhãn quá nhỏ chưa đọc được |
| `vi_exampaper_4_photo` | Phân số, ký hiệu Hy Lạp và phối cảnh |
| `vi_exampaper_5_digital` | Hàm số, hệ phương trình, miền xác định; giữ nguyên chỗ trống |
| `vi_exampaper_3_digital` | Công thức và lựa chọn trống; giữ correction `90 phút` đã có bằng chứng |
| `vi_slide_12_photo` | pKa/pH, công thức và nhãn sơ đồ; ảnh xoay 90° khác deskew |

Nhóm structured cũng có thể thiếu nhãn figure; hai loại công việc có thể cùng
xuất hiện trên một trang. Không tự đánh dấu sẵn sàng chỉ vì đã chuyển HTML thành text.

## Điều kiện đưa vào báo cáo

- Mọi phần chữ trong phạm vi chấm có reference và reading order đã duyệt.
  Đoạn không đọc chắc được ghi nhận rõ; nếu dùng mask/subset phải phiên bản hóa
  policy và báo diện tích/phạm vi bị loại, không loại sau khi xem prediction.
- Duyệt độc lập, lưu người duyệt/quyết định, hash ảnh/GT/policy và phiên bản.
- Báo riêng text, bảng, công thức; chỉ công bố metric đã triển khai và kiểm chứng.
  Không lấy CER/WER hiện tại để tuyên bố chất lượng cấu trúc bảng/công thức.
- Pilot chính thức cần ít nhất 20 trang đủ điều kiện theo protocol; nếu trang
  không thể gán nhãn chắc chắn, thay bằng source group khác theo quy tắc khai báo
  trước, lưu lý do. Tám trang smoke hiện tại chỉ phục vụ exploratory diagnostics.

Sau lượt prompt đã khai báo, dừng mở thêm thử nghiệm Vintern trong batch này.
Ưu tiên tiếp theo là GT và báo cáo lỗi theo loại tài liệu/dấu tiếng Việt; chưa
hiệu chỉnh quality gate hoặc bật post-correction từ tập smoke nhỏ.
