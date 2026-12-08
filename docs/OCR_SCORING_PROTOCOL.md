# Quy ước ground truth và chấm OCR v1 — 07/12/2026

Sau batch chuẩn bị GT đã có [diagnostic CPU 5 trang](DIAGNOSTIC_VI5_V2.md):
20 trials, 17 completed/3 failed, common cohort 2 trang. Phần "chưa chạy model"
bên dưới ghi trạng thái lúc khóa GT; kết quả chạy được lưu ở báo cáo riêng.

Policy máy đọc được: `ai/evaluation/scoring-policy-v1.json`, ID
`scanofy-ocr-scoring-v1`. Policy và phiên bản GT được khóa trước khi xem prediction.

## Phạm vi điểm

| Nội dung | Quy ước | Trạng thái công cụ |
| --- | --- | --- |
| Text toàn trang | CER/WER trên toàn bộ chữ nhìn rõ, theo reading order đã chốt | Đã có |
| Nhãn sơ đồ | Bao gồm nhãn đọc được; thứ tự nhãn khai báo rõ trong ledger/manifest | Có trong text diagnostic; chưa chấm quan hệ sơ đồ |
| Bảng | Cần GT hàng/cột/ô gộp và text từng ô; đánh giá cấu trúc và text ô riêng | Chưa có metric cấu trúc; chưa đưa trang HTML vào whole-page text cohort |
| Công thức | Cần thống nhất serialization, ghép vùng và chấm transcription riêng | Chưa có metric công thức; không coi LaTeX và OCR chữ thuần là cùng reference |
| Chữ mờ/cắt | Không đoán từ hoặc hoàn thiện câu bị mất; thiếu reference phải được ghi nhận | Chưa đủ nhãn thì chưa đưa vào cohort text |

CER/WER toàn trang đo cả lỗi chữ và lỗi thứ tự đọc. Không đổi thứ tự GT cho khớp
model, sắp từ hoặc chọn output tốt nhất sau khi xem prediction. Không tự bỏ tags
HTML/LaTeX khỏi GT để biến trang bảng/công thức thành reference chữ thuần.

## Chép text và reading order

- Unicode NFC, gộp whitespace; giữ dấu tiếng Việt, case, chữ số, dấu câu, hyphen,
  spelling được in và số lần xuất hiện. Không sửa chính tả theo từ điển.
- Có header/footer, số trang, số câu, lựa chọn và đáp án được in trên ảnh. Không
  giải bài, điền lựa chọn trống hoặc bổ sung kiến thức ngoài trang.
- Reading order ở manifest là reference cố định. Với trang nhiều cột, đọc theo
  cột/khối được khai báo; câu hỏi và đáp án in cùng hàng có thể ghép theo hàng.
- Sơ đồ không có thứ tự tuyến tính duy nhất: ledger phải ghi rõ thứ tự chọn.
  Điểm text sẽ chịu ảnh hưởng lựa chọn này; không diễn giải là metric quan hệ.
- Ký hiệu hiển thị đơn giản vẫn được chép literal trong text đã duyệt. Không
  tự suy luận hai biểu thức toán là tương đương. Bbox chưa xác minh giữ null.
- Dùng input nguyên bản/PDF wrapper lossless chung cho ba engine. Wrapper từ ảnh
  chụp màn hình bản số vẫn là PDF raster, không phải PDF có text layer. Giữ xoay
  nguồn và ghi lại mọi preprocessing; deskew không được gọi là sửa xoay 90°.

## GT review v2

Ledger: `ai/datasets/mdpbench-vi20-review-v2.json`. Phiên bản này được áp từ manifest
upstream gốc, giữ corrections có bằng chứng của v1 và thêm một sửa whitespace
`tan /nước` → `tan/nước` trên `vi_slide_9_digital`.

Đã xem lại đủ text của ba trang đang chờ policy:

| Trang | Thứ tự được khóa |
| --- | --- |
| `vi_textbook_42_photo` | Header, mục A; ba nhóm đánh vần trái-trên/phải-trên/dưới, mỗi nhóm cột đầu vào → âm giữa → cột kết quả; câu in hoa, mục B, phần nghe hiểu; câu hỏi/đáp án in sẵn theo hàng, số trang |
| `vi_slide_11_digital` | Title; bốn nhãn sơ đồ trái theo thứ tự trong manifest; nội dung cơ chế/đặc điểm phía phải trên, điều kiện phía phải dưới. Giữ `KHUYẾCH` ở title như ảnh |
| `vi_slide_9_digital` | Title; mười nhãn sơ đồ theo chuỗi được ghi trong ledger; mục 1 rồi 2 phía trái dưới, kết luận phía phải dưới |

Kết quả hiện tại: **5/20 trang đủ cho exploratory text smoke**, gồm hai trang v1
và ba trang trên; **10 trang chờ metric/serialization bảng-công thức**, **5 trang
chờ bổ sung reference**. Đây vẫn là assistant visual review, human review pending;
chưa phải gold pilot 20 trang hay xác nhận độc lập về accuracy.

Local manifests:

- `ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v2.json`: đủ 20 trang, trạng thái còn thiếu được giữ.
- `ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v2-text-smoke.json`: chỉ 5 trang text diagnostic.

Manifest gốc vẫn có SHA-256
`925e363ac1ff6d05cb35cfaedc1e52d0d6863d6ab2bb3fa774ad706b958f1be0`;
20 PDF input không đổi. GT v1 được giữ nguyên; so v1 chỉ transcript slide 9 đổi
một khoảng trắng. Không dùng prediction của engine để sửa/lựa GT trong batch này.

## Khóa phiên bản và kiểm tra trước inference

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation freeze-gt --manifest ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v2-text-smoke.json --output ai/evaluation_runs/gt-protocol-20261207/text5
```

Lệnh đã chạy tại local; không chạy đè output đó. Muốn tái lập hãy dùng thư mục mới.
Output gồm `ground-truth-lock.json`, bản policy, `readiness.json` và `readiness.md`.
Cũng đã khóa full20 tại `ai/evaluation_runs/gt-protocol-20261207/full20/`.

Kiểm tra lại mà không gọi model:

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation validate --manifest ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v2-text-smoke.json --lock ai/evaluation_runs/gt-protocol-20261207/text5/ground-truth-lock.json
```

`run` và `score` đều nhận `--lock`. Hash manifest, input, truth hoặc policy khác
thì dừng trước inference/scoring; report lưu policy ID và hash lock. Lock không
biến reference chưa kiểm duyệt thành đúng. Nó là kiểm soát phiên bản tại thời
điểm kiểm tra, không phải cơ chế chống thay file đồng thời trong lúc model chạy.

Audit đánh giá điều kiện pilot chính thức riêng: ít nhất 20 trang text đã có
attestation `text_benchmark_ready`/`independently_verified`, review độc lập complete,
source groups khai báo không trùng và không có lỗi kỹ thuật về scope. Đây là
attestation cần bằng chứng review, không phải bằng chứng accuracy do tool tự đo.
Hiện cả full20 lẫn text5 đều có `formal_pilot_ready=false`. Inference diagnostic
vẫn có thể chạy; không dùng số của nó để chốt ngưỡng quality gate hoặc xếp hạng chung.

## Kiểm chứng và bước tiếp theo

50 tests evaluation/review/protocol qua, gồm source bất biến, stale lock/input/
truth/policy, markup hoặc block/transcript lệch không bị coi là text-ready,
phân biệt smoke/formal và CLI từ chối gọi runner khi lock sai. Hai lock local
đã được verify, chưa chạy model trên GT v2 trong batch này.

Tiếp theo chạy diagnostic ba engine trên 5 trang đã khóa; song song hoàn thiện
reference/metric của 15 trang còn lại và review độc lập trước báo cáo pilot chính thức.
Sau khi Vintern service sẵn sàng, lệnh diagnostic dự kiến là:

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation run --manifest ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v2-text-smoke.json --lock ai/evaluation_runs/gt-protocol-20261207/text5/ground-truth-lock.json --output ai/evaluation_runs/diagnostic-vi5-v2 --engines mineru paddleocr vintern --paddle-deskew both --timeout 1200
```

Đây là 5 trang × 4 variants (MinerU, Paddle off/on, Vintern), không phải kết quả
benchmark đã chạy. Service và thời gian tải model tuân theo `docs/OCR_EVALUATION.md`.
