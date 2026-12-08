# Pilot tiếng Việt MDPBench: 20 trang

Đã nhập ngày 05/12/2026 vào `ai/datasets/local/mdpbench-vi20-v1/` (Git ignore).
Nguồn: [Delores-Lin/MDPBench](https://huggingface.co/datasets/Delores-Lin/MDPBench),
revision cố định `252df132fe1b418dbd5830515ef4b5a06fa7164f`.
Dataset card khai báo Apache-2.0; provenance giữ URL/revision/hash và annotation gốc.

## Tập đã chọn

| Nhóm | Số trang |
| --- | ---: |
| Sách giáo khoa | 5 |
| Bài báo học thuật | 5 |
| Đề thi | 5 |
| Slide | 5 |

Tổng 20 source page khác nhau: 10 ảnh trang số và 10 ảnh chụp, 20 image hash
khác nhau. Không chọn nhiều biến thể ảnh của cùng trang gốc. Chọn bằng seed
`scanofy-20261205`, xếp hạng SHA-256 theo nhóm, không dùng kết quả OCR để chọn.
Loại slide có rất ít nhãn text (dưới 150 ký tự), vì phần nội dung lớn nằm trong hình.
Đây là tập pilot phát triển, chưa phải test set độc lập để công bố kết quả cuối.

Cập nhật: đã hoàn thành visual triage 20 trang, sửa/bổ sung reference ở bốn
trang bằng version mới và tách hai trang text smoke. Xem
[kết quả review và các giới hạn](GROUND_TRUTH_REVIEW.md). Nguồn import vẫn giữ nguyên.

## File sử dụng

- `manifest.json`: 20 PDF một trang để cả MinerU/PaddleOCR/Vintern có cùng đầu vào.
  PDF chỉ bọc ảnh RGB bằng Flate lossless ở 144 DPI, **không có text layer**;
  không phải PDF số gốc và không dùng để đánh giá khả năng trích xuất native text.
- `manifest-images.json`: 20 ảnh nguyên bản cho các engine hỗ trợ ảnh. MinerU
  hiện sẽ ghi unsupported_input nếu dùng manifest này.
- `images/`: đúng ảnh tải từ upstream, không sửa bytes.
- `pdf/`: PDF wrapper đã áp dụng EXIF như browser; không deskew/denoise/crop.
- `truth/`: transcript ghép từ annotation nguồn, giữ nguyên dấu, công thức/markup.
- `source/selected_annotations.json`: đúng 20 record nguồn, không sửa.
- `source/provenance.json`: URL, revision, hashes, chính sách chọn/chuyển và flags.
- `audit.json`: kiểm tra file/hash, RGB embed, render dimensions/color và text layer.
- `contact-sheet.jpg`, `REVIEW.md`: ảnh tổng quan và link ảnh/PDF/transcript từng trang.

## Kiểm chứng và việc cần review

**176 backend tests đạt**, bao gồm importer bằng fixture offline. Tập thật đã
qua audit đủ 20 trang: input/GT/PDF hash khớp, RGB embedding nguyên vẹn, render
đúng kích thước/chiều, PDF không có text layer. Đã xem contact sheet toàn tập;
chưa đọc soát độc lập toàn bộ khoảng 31.000 ký tự transcription.

Các quyết định chuyển annotation đều được ghi lại:

- Bbox ảnh chụp giữ null: upstream tái dùng polygon từ trang canonical. Không chia
  polygon canonical theo kích thước ảnh chụp để tạo bbox sai.
- Bản số: normalized bbox theo ảnh nguồn; bbox sai/thiếu giữ null và có flag.
- Body giữ `order` nguồn. Header/footer thiếu order được xếp theo vị trí trên/dưới
  trang canonical, có `header_footer_order_inferred` (13 trang).
- Giữ text, hoặc latex/html nếu text không có; 10 trang có markup/công thức/bảng.
  CER/WER ký tự thô không nên được diễn giải như độ chính xác chữ thuần khi các
  engine biểu diễn công thức/bảng khác nhau. Cần chốt quy ước trước báo cáo chính thức.
- 14 trang có figure, phần chữ trong figure có thể chưa có annotation đầy đủ;
  4 trang có quan hệ truncated của upstream được giữ riêng, chưa tự gộp lại text.
- Contact sheet cho thấy `vi_exampaper_0_photo`, `vi_slide_10_photo`,
  `vi_slide_12_photo` có nội dung nằm ngang/xoay khoảng 90° so với chiều đọc;
  đây là challenge của orientation, không phải nghiêng nhỏ mà deskew ±5° xử lý được.

Trạng thái GT hiện là `upstream_pending_transcription_review`, không tự gắn nhãn
"human verified" cho phần nhập này. Chưa chạy benchmark model hoặc hiệu chỉnh
quality gate bằng tập này. Bước tiếp theo là đọc soát GT với ảnh, xử lý quy ước
formula/table/figure và ghi mọi correction thành phiên bản mới, không sửa annotation
gốc. Sau đó mới dùng kết quả để quyết định chất lượng/deskew.

## Tái lập và kiểm tra

Từ gốc repo, output phải là thư mục mới:

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-mdpbench --output ai/datasets/local/mdpbench-vi20-v1
.\be\.venv\Scripts\python.exe -m ai.evaluation validate --manifest ai/datasets/local/mdpbench-vi20-v1/manifest.json
```

Importer chỉ tải metadata và các ảnh đã chọn, không tải toàn bộ dataset 7,52 GB.
Cache ở `ai/.cache/datasets/mdpbench/<revision>/`; cả cache lẫn dữ liệu local đều
Git ignore. Script không thực thi mã/nội dung từ dataset, không gọi model hoặc DB.
