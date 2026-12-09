# Chandra OCR 2 Q4 CPU trên hai bảng — 09/12/2026

Đã chạy model thật cùng hai PDF/hash của reference bảng. Variant
**`chandra_ocr2_q4_k_m_cpu`**, GGUF cộng đồng Q4_K_M + projector F16, runtime
llama.cpp CPU `b13077`. Không gộp kết quả này với checkpoint BF16/FP32 gốc.
Nguồn weights, revision/checksum và cách khởi động ở `CHANDRA_CPU.md`.

## Kết quả

| Bảng | Ô GT / prediction | Structure F1 | Cell CER | Cell WER |
| --- | ---: | ---: | ---: | ---: |
| textbook 45 | 50 / 50 | 1.0000 | 1.01% | 3.41% |
| exam 1 header | 2 / 2 | 1.0000 | 26.44% | 5.13% |
| Micro cả hai | 52 / 52 | **1.0000** | **11.46%** | **3.94%** |

Tổng 58 character edits / 506 reference chars, 5 word edits / 127 whitespace
words. Bốn ô trống giữ đúng. Ba lỗi chữ ở bảng đếm số là `mốt` → `một` ở các ô
21/31/41. Header chép đúng chữ nhưng rút ngắn dòng chấm họ tên từ 51 xuống 5,
năm học từ 14 xuống 5: 55 character edits. Quy tắc chấm dấu chấm giữ nguyên,
không sửa prediction hoặc GT sau khi xem output.

F1 chỉ đo lưới row/column/span của bảng đã ghép ID, không xác nhận geometry hoặc
chất lượng cả trang. Chỉ hai bảng đơn giản, không có ô gộp thật, GT vẫn assistant
visual và human review pending. Không xếp hạng chất lượng chung từ tập nhỏ này.

## Controls và native import

- Plan trước inference: `ai/experiments/chandra-q4-table-pilot2-v1.json`.
  Runtime lock SHA và source/reference SHA được gắn trong plan.
- CPU 4 threads, context 8192, max image tokens 2048, request 2048 output tokens,
  reasoning off, một slot, server loopback riêng. Full-page render 192 DPI,
  worker timeout 900 s/trial 1200 s, không crop từ GT hoặc fallback.
- Prompt `ocr-v1` hiện có của Scanofy, không phải toàn bộ prompt upstream.
  Hai response hoàn chỉnh: textbook 1746 tokens, exam 1424 tokens; không chạm cap.
- Wall trial 267.03 s và 234.83 s, tổng 501.86 s; service được nạp trước trial.
  Không coi là latency benchmark công bằng với pipeline khác/render khác.
- Raw worker không tự gán revision model khi server không cung cấp; revision
  GGUF và runtime được chứng minh bằng lock, checksum và control của run.

CLI `import-chandra-tables` nhận raw `scanofy.vision.v1`, source fingerprint từ
adapter và đúng alias Q4. Trích native `<table>` từ response HTML hoàn chỉnh;
giữ nội dung/entities/spans/ô trống. HTML layout không có table/label Table là
detection miss; prose hoặc label Table không có grid hợp lệ là unsupported.
Nhiều candidate/nested table chưa đăng ký không bị bỏ bớt để chọn điểm tốt.
Không suy ra ô từ text hoặc đánh giá partial.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation import-chandra-tables --reference ai/datasets/table-reference-pilot2-v1.json --raw-output ai/evaluation_runs/chandra-q4-table-pilot2-v1/trials/vi_textbook_45_digital/chandra_q4_cpu/raw_output.json ai/evaluation_runs/chandra-q4-table-pilot2-v1/trials/vi_exampaper_1_digital/chandra_q4_cpu/raw_output.json --output ai/evaluation_runs/chandra-q4-table-reimport-v1
```

Chọn output mới; import thành công không nghĩa đã có đủ bốn engine có điểm.

## Báo cáo bốn engine

Report hiện hành: `ai/evaluation_runs/chandra-q4-table-pilot2-v1/final-v1/`.

| Engine/variant | Bảng trả về / yêu cầu | F1 cấu trúc | Cell CER |
| --- | ---: | ---: | ---: |
| MinerU HTML v1 | 2/2 | 1.0000 | 23.52% |
| PaddleOCR table v1 | 1/2 | 0.9804 | 54.55% |
| Vintern default CPU512 | Không có prediction bảng hợp lệ | N/A | N/A |
| Chandra OCR 2 Q4 CPU | 2/2 | 1.0000 | 11.46% |

**4/4 engine đã chạy inference thật trên scope, 3/4 có điểm bảng**. Vintern
không bị biến thành điểm 0: một response không có grid, một response truncated.
`compare-tables` vẫn exit 1 vì chưa có đủ bốn entry scored. Report Markdown ghi
variant ngay ở tên engine có điểm để không nhầm Chandra Q4 với checkpoint gốc.

Model/source/reference hashes đã recheck; prediction cũ được copy nguyên byte
và baseline không ghi đè. Report chấm lại khớp từng byte với cùng phiên bản mã.
Hai service Chandra dùng cho smoke/pilot đều đã dừng, health không trả lời và
không còn process đúng module/port; không sửa `.env` hoặc database.
Regression **304 backend tests qua**; sau cập nhật cách hiển thị variant trong
report, chạy lại **64 tests** comparison/importer/launcher liên quan đều qua.

Phần còn lại của tuần 5 vẫn gồm GT/metric 12 trang, công thức và review độc lập.
Nếu thử Vintern với prompt/cap/serialization khác phải khai báo variant mới;
không coi phần đó đã đạt chỉ vì bốn engine đều khởi động được.
