# Rà soát ground truth pilot ngày 05/12/2026

Đây là kết quả v1. Ngày 07/12 đã có [review v2 và scoring protocol](OCR_SCORING_PROTOCOL.md):
chốt reading order ba trang sơ đồ, tập text smoke hiện là 5 trang; v1 vẫn giữ nguyên.

Đã xem riêng đủ 20 ảnh MDPBench đã chọn, đối chiếu phần text và phát hiện các
vấn đề ảnh hưởng CER/WER toàn trang. Đây là **assistant visual review**, không
gắn nhãn human verified hoặc coi toàn bộ 20 trang là gold test set.

## Kết quả

| Trạng thái sau review | Trang | Ý nghĩa |
| --- | ---: | --- |
| Text smoke | 2 | Đã đối chiếu toàn bộ text chính; chỉ dùng thử luồng đánh giá |
| Cần metric bảng/công thức | 10 | HTML/LaTeX hoặc chart/formula không thể so trực tiếp như chữ thuần |
| Cần quy ước reading order sơ đồ | 3 | Đã bổ sung nhãn nhìn rõ, nhưng chưa có thứ tự tuyến tính thống nhất |
| Cần bổ sung reference | 5 | Chữ trong figure/plot/banner chưa được gán nhãn đầy đủ hoặc quá mờ |

18 trang chưa sẵn sàng cho cách chấm whole-page CER/WER hiện tại **không có nghĩa
là 18 ảnh hỏng hay dataset MDPBench sai**. Annotation native phục vụ document
parsing; harness hiện ghép text theo trang. Phạm vi nhãn, công thức/table markup
và chữ trong figure phải được xử lý đúng trước khi diễn giải score là lỗi OCR.

Không dùng output MinerU/PaddleOCR/Vintern để quyết định correction hoặc lựa mẫu.

## Correction có bằng chứng

1. `vi_exampaper_3_digital`: source annotation ghi `90 phùt`, ảnh ghi `90 phút`.
   Chỉ sửa dấu ở đoạn này, không giải toán hay điền các lựa chọn trống trong ảnh.
2. `vi_textbook_42_photo`: thêm 21 nhãn chữ/âm ở ba sơ đồ đánh vần bị thiếu.
   Phần chữ bổ sung không được tạo bbox giả trên ảnh chụp.
3. `vi_slide_11_digital`: thêm bốn nhãn trong hình khuếch tán. Giữ đúng chính tả
   in trên ảnh: diagram là `Khuếch`, heading vẫn giữ `KHUYẾCH` như nguồn.
4. `vi_slide_9_digital`: thêm mười nhãn tiếng Anh trong sơ đồ màng tế bào.

Không tự sửa các chi tiết quá mờ, tick label tài chính hoặc ký hiệu toán bị thiếu
trên chính ảnh. Tách "không có trong reference" với "không đọc được từ ảnh".

## File và tính bất biến

Ledger có version và hash:
`ai/datasets/mdpbench-vi20-review-v1.json`.

Kết quả cục bộ bên trong `ai/datasets/local/mdpbench-vi20-v1/`:

- `manifest.json`, `truth/`, `source/selected_annotations.json`: bản nhập upstream,
  giữ nguyên. Manifest SHA-256 vẫn là
  `925e363ac1ff6d05cb35cfaedc1e52d0d6863d6ab2bb3fa774ad706b958f1be0`.
- `manifest-gt-review-v1.json`: đủ 20 trang với trạng thái/notes sau triage.
- `reviews/gt-review-v1/truth/`: snapshot text mới; chỉ bốn trang thay nội dung.
- `manifest-gt-review-v1-text-smoke.json`: chỉ hai trang `vi_textbook_41_digital`
  và `vi_exampaper_0_photo`. Trang ảnh chụp vẫn giữ nguyên input xoay 90°; chỉ
  preview để đọc đã được xoay. Đây là orientation challenge, không phải deskew.
- `reviews/gt-review-v1/decisions.json`: bản sao ledger đã áp dụng.

`apply-review` kiểm tra source manifest hash, từng truth hash và image evidence
hash trước khi ghi. Replacement phải khớp đúng block text cũ; source blocks phải
đại diện đầy đủ source transcript. Version đã tồn tại không được ghi đè. Tất cả
nguồn ảnh/PDF/raw annotation vẫn được giữ nguyên.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation apply-review --manifest ai/datasets/local/mdpbench-vi20-v1/manifest.json --decisions ai/datasets/mdpbench-vi20-review-v1.json
```

Lệnh này dùng khi tái lập từ bản nhập nguồn chưa có `gt-review-v1`; bản local hiện
tại đã áp dụng. Muốn sửa thêm phải tạo review_id mới, không chạy đè bản cũ.

## Báo cáo và phần còn lại

Harness nay đưa `ground_truth_status`, annotation/review status và flags vào
metadata; Markdown report hiển thị trạng thái GT do manifest khai báo. Không tự
ngụ ý reference đã human verified chỉ vì tính được CER/WER.

Regression **185 backend tests đạt**, gồm source bất biến, stale hash/evidence,
unmatched replacement, eligibility, block/transcript mismatch và metadata report.

Chưa chạy model trên tập này, chưa công bố benchmark 20 trang, chưa hiệu chỉnh
quality gate hoặc bật deskew mặc định. Hai trang text smoke quá ít để chốt ngưỡng.
Bước tiếp theo: thống nhất metric native cho bảng/công thức và cách đánh giá figure/
reading order, hoàn thiện reference của các trang còn lại; sau đó chạy benchmark
với phạm vi rõ ràng và chốt phiên bản GT trước khi xem prediction.
