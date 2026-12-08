# Deskew v1 cho PaddleOCR CPU

Deskew chỉnh nghiêng nhỏ trước detection/recognition, sau đó đưa polygon OCR về
ảnh nguồn để block/span overlay vẫn dùng tọa độ `normalized_0_1` của tài liệu gốc.
Chỉ áp dụng cho PaddleOCR; MinerU, Chandra và Vintern giữ pipeline hiện có.

## Bật cho pilot

Thêm vào `be/.env`, rồi restart backend:

```env
PADDLEOCR_DESKEW_ENABLED=true
```

Mặc định `false` để đo so sánh có/không deskew trước khi bật đại trà. Không tải
model hay thêm dependency; dùng Pillow đã có. Không tự xử lý lại tài liệu cũ.
Chọn PaddleOCR khi upload/reprocess để dùng cấu hình này.

## Cách xử lý

1. Ảnh: EXIF transpose và nền trắng; PDF: render CropBox/native rotation như cũ.
2. Tạo ảnh xám thu nhỏ tối đa 640×640. Ước lượng góc theo độ sắc của projection
   ngang phần pixel tối, tìm thô 0.5°, tinh 0.1° trong khoảng ±5°.
3. Bỏ qua nếu foreground quá ít/nhiều, không có tín hiệu, góc nhỏ hơn 0.3°, góc
   tốt nhất chạm giới hạn hoặc score tăng dưới 15%. Score là tín hiệu hình học,
   không phải confidence OCR/quality score. Đây chưa phải bộ phân loại text.
4. Dùng affine rotation, bicubic và nền trắng trên canvas mở rộng. Nếu canvas
   vượt `PADDLEOCR_MAX_PIXELS`, giữ raster gốc và ghi lý do bỏ qua.
5. OCR trên ảnh đã chỉnh. Áp dụng ma trận nghịch đảo cho từng đỉnh polygon rồi
   lấy bbox và chia theo kích thước raster nguồn. Block và span cùng geometry.

Ảnh trong viewer vẫn là ảnh/PDF nguồn. Góc dương trong metadata là xoay ngược
chiều kim đồng hồ; đầu vào nghiêng +3° trong smoke được sửa bằng −3°.

## Artifact và contract

- `page-NNNN.png`: raster nguồn đã áp dụng EXIF/PDF native transforms, giữ nguyên.
- `page-NNNN-deskew.png`: ảnh OCR riêng, chỉ có khi thật sự xoay.
- `paddleocr.json`: metadata và toàn bộ result; mỗi trang có `preprocessing`
  phiên bản `deskew-v1`, góc, lý do, source/processed dimensions và
  `processed_to_source` (6 hệ số affine theo pixel-edge coordinates).
- `ocr_raster_artifact`: chỉ ảnh thực tế được gửi cho OCR; `raster_artifact`
  vẫn chỉ raster nguồn. `width`/`height` của trang giữ kích thước nguồn.
- `page-NNNN.json`: result engine nguyên bản, polygon ở hệ tọa độ ảnh OCR;
  dùng metadata trong `paddleocr.json` để ánh xạ về nguồn.
- `block.raw_json.polygon`: polygon engine; `source_polygon`: polygon đã ánh xạ;
  `ocr_coordinate_frame`: phân biệt `deskewed_page`/`rendered_page`.

Raw cũ không có `preprocessing` vẫn đọc được. Transform thiếu/sai kích thước,
góc hoặc inverse matrix bị validator từ chối. Polygon không hợp lệ, ngoài ảnh OCR
hoặc ánh xạ ra ngoài trang nguồn → bbox null + `needs_review`, không ép bbox vào
trang để che lỗi. Không cần database migration hoặc thay shared normalized schema.

## Kiểm chứng ngày 04/12/2026

- Regression backend: **135 tests qua**, gồm chiều xoay ±3°, ảnh trắng/đậm/thẳng,
  góc ngoài khoảng tìm kiếm, giới hạn pixel, transform lỗi, worker bật/tắt,
  đảo tọa độ kiểm tra bằng pixel marker thật, EXIF và PDF CropBox/rotation.
- PaddleOCR 3.3.2 CPU thật trên ảnh tiếng Việt tổng hợp nghiêng +3°: correction
  −3°, **1 trang / 3 block / 3 span**, khoảng 19.469 giây cho lượt kiểm thử.
- PDF scan tổng hợp hai trang cùng độ nghiêng: correction −3° cả hai,
  **2 trang / 6 block / 6 span**, khoảng 13.140 giây cho lượt kiểm thử.
- API upload → worker → quality gate → DB/preview, bbox preview trùng persisted
  bbox, artifact raster nguồn/đã chỉnh và delete đều qua. SQLite/storage kiểm thử
  riêng, không thay tài liệu người dùng. Không kiểm chứng giao diện bằng browser.
- Kết quả cục bộ: `tmp/paddleocr-smoke-6afa2e51-c4b7-467b-97b6-69f3bfa51cdb/result.json`.
  Thời gian trên không phải benchmark inference hoặc bằng chứng cải thiện CER/WER.

Chạy lại từ `be`:

```powershell
.\.venv\Scripts\python.exe -m tests.live_paddleocr_smoke --deskew-angle 3
```

Giới hạn: chưa xử lý perspective, denoise/contrast, xoay 90°/180° do nội dung,
trang cong hoặc phát hiện chắc chắn ảnh đồ họa/nhiều cột/viết tay. Deskew có thể
ước lượng sai trên layout không phù hợp; cần pilot so CER/WER trước/sau để chốt
tham số và quyết định bật mặc định.
