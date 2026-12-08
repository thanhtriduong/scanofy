# Viewer tuần 4 — batch ngày 07/12/2026

## Phạm vi

- PDF và ảnh dùng chung block overlay, chỉ nhận bbox hợp lệ `normalized_0_1`.
  Kích thước overlay đúng theo bbox, không nới vùng nhỏ thành hình lớn hơn.
- PDF giữ kích thước CSS viewport dạng số thực; devicePixelRatio chỉ dùng cho
  backing canvas. Không xoay bbox lần nữa: adapter phải đưa tọa độ về trang đã
  áp dụng native rotation/CropBox trước khi khai báo normalized.
- Ảnh render theo kích thước thực hiển thị, không đặt overlay trên vùng letterbox.
  Browser áp dụng EXIF như raster nguồn OCR. Có bật/tắt vùng block và chọn block.
- Sidebar liệt kê block của trang đang xem theo reading order, kể cả block thiếu
  bbox; click xem đầy đủ text, engine và lý do cần review từ API preview.
- PDF cập nhật trang đang xem từ bounds hiện tại khi scroll/resize, dùng rAF để
  gộp sự kiện; không giữ intersection ratio cũ sau zoom. Navigation tới block
  thiếu bbox cuộn về trang nguồn; không tự tạo vị trí block.
- `review_reasons` là trường additive của frontend. Preview cũ không có trường
  này vẫn đọc được; `needs_review` hoặc thiếu geometry có thông báo dự phòng.
- Bộ lọc theo block type có Hiện/Ẩn tất cả; áp dụng đồng thời cho overlay, danh
  sách và mục lục. Ẩn loại của block đang chọn sẽ bỏ selection. Dữ liệu nguồn
  không bị thay đổi, có thể hiện lại mọi loại.
- Span debug mặc định tắt, vẽ vùng màu cam từ bbox riêng của span, dùng cùng quy
  tắc scale PDF/ảnh. Click span mở block chứa nó. Span thiếu/sai bbox không mượn
  bbox block; text/thứ tự/type vẫn đọc được trong phần "Span của block". Span có
  bbox hợp lệ vẫn vẽ được khi block chứa nó thiếu bbox. Đây là UI kiểm tra,
  chưa phải công cụ sửa annotation.
- PDF chỉ mount block/span overlay trong viewport mở rộng 900 px. Canvas đã
  render vẫn được giữ như trước; đây là tối ưu DOM overlay, chưa phải giải phóng
  toàn bộ canvas/RAM. Điều hướng dùng tọa độ nguồn, hoạt động cả khi overlay đích
  chưa mount; block không có bbox vẫn điều hướng về trang.
- Sửa text/block type, lưu correction riêng, đọc lại sau reload, xem/khôi phục
  bản OCR gốc và kiểm tra revision trước khi lưu. Xem `docs/BLOCK_CORRECTIONS.md`.

## Kiểm chứng tái lập

Từ `fe`:

```powershell
npm ci
npx playwright install chromium
npm run test:viewer
npm run lint
npm run build
```

Playwright chạy Next.js riêng trên `127.0.0.1:3104`, distDir `.next-viewer-test`
và tsconfig riêng; không dừng server dev đang mở. Các ca geometry/upload dùng API
mock. Ca editor gọi proxy và FastAPI thật tại `127.0.0.1:8314`, với database SQLite,
file nguồn và bản ghi tổng hợp riêng trong `tmp/viewer-browser-*`; không inference.
Backend helper cần `be/.venv` đã cài dependencies. Nó chỉ chạy trong `main()`,
kiểm tra engine là SQLite và path DB đúng runtime riêng trước khi tạo bảng;
import helper không có side effect và có regression test cho điều này.

Fixture trong `fe/tests/fixtures` là PDF/ảnh tổng hợp có hình chữ nhật đỏ, không
phải output model hoặc tài liệu thật. Có thể tạo lại từ root:

```powershell
.\be\.venv\Scripts\python.exe fe/tests/make_viewer_fixtures.py
```

- Một ca PDF gồm bốn trang native rotation 0/90/180/270 và CropBox lệch MediaBox;
  zoom, fit-width, resize, DPR 2; kiểm tra sidebar theo trang và điều hướng block
  không có bbox từ mục lục.
- Bốn ca ảnh: PNG, JPEG EXIF 3/6/8, desktop và viewport mobile 390 px; chọn block,
  toggle vùng, đọc review, không render bbox sai hoặc null.
- So bounds overlay với pixel đỏ thực trong canvas/ảnh browser, sai lệch mỗi cạnh
  phải dưới 2 CSS px. Reference bbox PDF sinh độc lập từ PDFium; PDF.js render
  trong browser. Không chỉ so chuỗi CSS với bbox đầu vào.
- Screenshot nằm trong `fe/test-results/` (ignored), trace giữ lại khi lỗi.
- Hai ca PDF/PNG kiểm tra lọc theo loại, ẩn/hiện tất cả, bỏ selection đã ẩn,
  mục lục/danh sách đồng bộ, span mặc định tắt, bbox span độc lập, thiếu/sai bbox,
  pixel marker sau zoom/resize và nội dung span trong panel.
- Một ca kiểm tra overlay/span của trang xa được unmount và điều hướng mục lục
  tới block chưa mount vẫn đúng vị trí.
- Một ca UI/proxy/backend thật kiểm tra lưu text + loại, reload, raw bất biến,
  stale tab bị 409 và khôi phục; một ca UI upload pending/failure/retry/success.
- Hai ca API client kiểm tra multipart/bytes/options, PATCH JSON, error status,
  validation message và DELETE 204.

Kết quả batch bộ lọc/span ngày 07/12/2026: **7/7 browser tests qua (35.7 s)**,
ESLint và production build/TypeScript qua. Batch trước đã qua 5 ca nền tảng; screenshot PDF
desktop, ảnh EXIF mobile và span debug đã được xem.

Lượt đóng tuần 4 ngày 07/12/2026: **12/12 frontend tests qua (53.1 s)**,
**190 backend tests qua**, ESLint và production build/TypeScript qua. Đã xem
screenshot bản sửa cùng OCR gốc; database phát triển ở revision `202612070001`.

Trong lượt đầu, tên helper cũ khớp quy tắc pytest và code khởi tạo ở top-level
đã tạo bảng cùng một fixture trong DB phát triển. Đã xác minh/dọn đúng fixture
đó, kiểm tra schema tương đương migration rồi đồng bộ revision. Helper đã đổi
tên, chạy trong main và bắt buộc engine/path SQLite riêng. Regression sau sửa
qua và đã xác nhận fixture không xuất hiện lại trong DB phát triển.

## Giới hạn và phần tiếp theo

Đây là kiểm chứng viewer với geometry đã được chuẩn hóa đúng, không chứng minh
mọi engine đặt bbox đúng trên mọi tài liệu. Vẫn cần user testing trên tài liệu
thật; nhánh MinerU thiếu metadata frame không được tự suy đoán rotation.

Checklist chức năng tuần 4 đã có triển khai và kiểm thử. User testing trên tài
liệu thật tiếp tục ở giai đoạn demo/tuần 8; chất lượng OCR/GT thuộc tuần 5.
