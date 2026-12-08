# Đánh giá OCR và deskew

Harness nằm tại `ai/evaluation`, gọi lại các adapter/normalizer hiện có trong
`be`. Chạy từ gốc repo bằng Python của `be/.venv`; không cần thêm package.
Không kết nối database ứng dụng, không dùng routing/fallback, không tự sửa OCR.

## Dataset và ground truth

Dùng [manifest mẫu](../ai/datasets/pilot.example.json), đặt tài liệu và text chuẩn
tại `ai/datasets/local/` (Git ignore). Template chưa chạy được cho tới khi bổ sung
file và khai báo đủ trang; chưa có gold pilot 20–50 trang được duyệt độc lập.
Đã có 20 trang MDPBench nguồn thật được nhập tại
`ai/datasets/local/mdpbench-vi20-v1/manifest.json`; GT nguồn còn chờ đọc soát độc lập.
Xem [tập pilot MDPBench và audit](MDPBENCH_PILOT.md).
Đã có [visual review có version](GROUND_TRUTH_REVIEW.md): full manifest 20 trang
và subset hai trang text smoke. Trạng thái GT/review được giữ trong report;
không coi subset hai trang là benchmark gold 20 trang.
Review v2 và [quy ước chấm v1](OCR_SCORING_PROTOCOL.md) đã tăng tập text smoke lên
5 trang, giữ full20 để theo dõi phần còn thiếu. Có `freeze-gt` và `--lock` cho
validate/run/score để ràng buộc input/GT/policy trước inference; đây không phải
xác nhận accuracy hay hoàn thành pilot chính thức.

```json
{
  "version": "scanofy.ocr-eval.v1",
  "dataset_id": "education-pilot-v1",
  "synthetic": false,
  "documents": [{
    "id": "doc01",
    "file": "local/inputs/doc01.pdf",
    "category": "scan_printed",
    "pages": [{
      "page_number": 1,
      "text_file": "local/truth/doc01-page1.txt",
      "blocks": [{
        "reading_order": 0,
        "block_type": "paragraph",
        "text": "Nội dung được người kiểm duyệt xác nhận.",
        "bbox": null
      }]
    }]
  }]
}
```

- `file`/`text_file` là đường dẫn tương đối bên trong thư mục manifest. Không nhận
  URL, đường dẫn tuyệt đối hoặc file ngoài root. ID chỉ gồm chữ ASCII, số, `_`, `-`.
- Khai báo **đủ trang** của từng tài liệu, liên tục từ 1; ảnh chỉ có trang 1.
  Worker so page count PDF đo được với ground truth trước inference. CLI validate
  kiểm tra contract/file/hash, chưa render tài liệu để xác nhận nhãn đúng.
- `text_file`: UTF-8, có thể rỗng nếu trang thực sự trắng. Chép đúng dấu, số, dấu câu
  và reading order. Cần người kiểm duyệt; không lấy output model làm GT chưa duyệt.
- `blocks` có thể bỏ trống cho CER/WER. Nếu có, order liên tục từ 0; lưu text,
  block type và bbox nguồn 0–1 hoặc null. Chưa chấm IoU/block-type/hierarchy.
- Tách category như `digital_pdf`, `scan_printed`, `photo_skew`, `handwritten`,
  `table_formula`. Không trộn synthetic vào kết quả pilot thật. Với bảng/công thức,
  thống nhất cách chép text/markup trước khi chấm; harness không tự bỏ markup.
- Báo cáo giữ SHA-256 manifest, file nguồn và từng file GT để truy vết phiên bản.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation validate --manifest ai/datasets/pilot.example.json
```

## Chạy model thật

Đã có [diagnostic CPU 5 trang GT v2](DIAGNOSTIC_VI5_V2.md): 20 trials,
17 completed/3 failed, Vintern chấm được 2/5 trang; common cohort chỉ 2 trang.
Đây chưa phải pilot chính thức; xem coverage/lỗi trước khi so điểm.

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation run --manifest ai/datasets/pilot.example.json --output ai/evaluation_runs/pilot-v1 --engines mineru paddleocr vintern --paddle-deskew both --timeout 1200
```

`--paddle-deskew off|on|both` tạo variant Paddle độc lập; không đổi `be/.env`.
Chandra chỉ chạy khi thêm `--engines ... chandra` và đã có endpoint/model thật.
Vintern cần service chạy sẵn, ví dụ `scripts/start-vintern-cpu.ps1`; harness không
tự khởi động/dừng service hay tải weights. MinerU hiện chỉ hỗ trợ PDF/DOCX;
PNG/JPG được ghi `unsupported_input`, không tự chuyển sang engine khác.

Mỗi trial dùng subprocess, bản copy input và artifact root riêng dưới output.
Chạy tuần tự, dùng cùng CPU slot với background jobs; không xử lý song song model.
Output directory phải mới để tránh ghi đè. `--timeout` gồm cả chờ CPU slot, import,
readiness, profiling và adapter. Timeout dừng cây process do trial tạo; service
Vintern bên ngoài vẫn sống, inference đang chạy có thể cần thời gian tự kết thúc.

Trạng thái được giữ rõ: `completed`, `page_mismatch`, `unsupported_input`,
`unavailable`, `timeout`, `failed`, `invalid_ground_truth` hoặc `not_run`.
Lỗi VLM bị cắt token có `error_code=truncated_response`; chi tiết khác xem log
cục bộ. Báo cáo không sao chép exception body, endpoint hay API key.

## Quy tắc tính CER/WER

- Text lấy từ block OCR theo reading order, hoặc `page.raw_text` nếu không có
  block text. Luôn chấm text gốc từ engine, không dùng `corrected_text`.
- Policy `nfc-whitespace-v1`: Unicode NFC và gộp khoảng trắng; giữ nguyên hoa/thường,
  dấu tiếng Việt, chữ số và dấu câu. CER tính theo Unicode code point sau policy,
  có tính dấu cách. WER dùng token cách nhau bằng whitespace; trong tiếng Việt
  thường gần đơn vị âm tiết hơn từ vựng, chưa có word segmentation.
- CER = Levenshtein ký tự / số ký tự GT; WER tương tự với token. Micro-average
  cộng edit count và denominator toàn tập, không lấy trung bình phần trăm mỗi trang.
  Dùng thuật toán exact, bộ nhớ tuyến tính; thời gian O(m×n), nên chia GT theo trang.
- Trang OCR thiếu được chấm với prediction rỗng; trang thừa tính lỗi chèn so với
  GT rỗng. Document giữ `page_mismatch` để phân biệt OCR text với lỗi cấu trúc trang.
- GT rỗng: CER/WER trang đó là null/N/A, kể cả prediction rỗng; lỗi chèn vẫn được
  cộng khi aggregate có GT khác. Tỷ lệ có thể vượt 100%, không clip về 1.
- Trial failed/unavailable/timeout không có CER/WER; luôn báo coverage và counts.
  Không diễn giải điểm đẹp ở một subset nhỏ là model tốt hơn trên toàn pilot.
- Báo thêm `common_cohort`: đúng các document có output chấm được ở **mọi variant**.
  Nếu một engine offline toàn bộ, cohort rỗng và điểm N/A. Category summary cũng
  giữ coverage. Chưa có split theo dấu cụ thể, kiểm định thống kê hoặc bootstrap CI.
- Quality gate được lưu để phân tích nhưng **không loại kết quả reject khỏi điểm**,
  tránh chỉ chấm những mẫu model đã nhận tốt. Không tự chọn output đẹp nhất/fallback.

## Kết quả và timing

- `attempts.jsonl`: ghi tăng dần sau mỗi trial; còn giữ được nếu dừng trước tổng hợp.
- `results.jsonl`: transcript GT/prediction, metric từng trang, trạng thái, config,
  package/model/revision khi adapter cung cấp, gate report và thời gian.
- `summary.json`: micro CER/WER, common cohort, category, coverage, source hashes,
  hardware/Python và fingerprint mã `ai/evaluation` + `be/app`.
- `pages.csv`: dữ liệu metric theo trang để phân tích bằng bảng tính.
- `report.md`: bảng tổng hợp dễ đọc.
- `trials/<doc>/<variant>/`: `worker.log`, `trial.json`, raw, normalized và artifacts.

`wall_seconds` gồm subprocess/chờ slot/profile/inference/normalize. `adapter_seconds`
đo đoạn gọi adapter, bao gồm khởi tạo process/model local nếu có. Thời gian nạp
Vintern service trước trial không nằm trong số này; chưa tách model-load/inference
hoặc đo peak RAM. Cấu hình inference hiện tại được dùng, không tự đổi thiết bị
MinerU; device/revision không có bằng chứng thì null. Cache được giữ nguyên,
không có warm-up chuẩn hóa. Không dùng số này để khẳng định latency công bằng
giữa các kiến trúc server/CLI khác nhau.

Exit code: 0 khi mọi trial completed và đủ trang; 1 nếu có failed/skipped/page
mismatch nhưng báo cáo đã ghi; 2 nếu manifest/CLI sai. Lưu ý đọc report sau exit 1.
Benchmark output chứa text tài liệu: đặt tại `ai/evaluation_runs/` hoặc `tmp/`,
không commit dữ liệu riêng tư hoặc tài liệu thiếu quyền sử dụng.

## Chấm prediction đã lưu, không gọi model

Mỗi dòng JSONL chứa một cặp document/variant:

```json
{"document_id":"doc01","variant":"paddleocr_deskew_off","status":"completed","pages":[{"page_number":1,"text":"Nội dung OCR"}]}
```

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation score --manifest ai/datasets/pilot.example.json --predictions saved-predictions.jsonl --variants mineru paddleocr_deskew_off vintern --output ai/evaluation_runs/rescore-v1
```

Cặp thiếu được giữ `not_run`, không biến mất khỏi denominator coverage. ID/trang
trùng bị từ chối. Có thể dùng `attempts.jsonl` hoặc `results.jsonl` để tính lại;
metric đầu vào luôn được tính lại từ transcript, không tin score đã ghi sẵn.

## Smoke tổng hợp và giới hạn

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation make-synthetic --output tmp/eval-synthetic
.\be\.venv\Scripts\python.exe -m ai.evaluation run --manifest tmp/eval-synthetic/manifest.json --output ai/evaluation_runs/synthetic-v1 --paddle-deskew both
```

Generator tạo một ảnh in, một PDF scan thẳng và một PDF scan nghiêng +3°, cùng
text tiếng Việt do dự án tạo và nhãn `synthetic=true`. Đây là ba trang lặp nội dung
để kiểm chứng phần mềm, không phải pilot có tính đại diện hoặc bằng chứng model
tốt nhất. Regression kiểm tra edit distance, accents/Unicode, blank/missing/extra
pages, coverage/cohort, dataset validation, timeout, CLI, worker và gate rejection.

Việc còn cần hoàn thành: chọn/duyệt 20–50 trang thật, chạy ba engine trên cùng tập,
hiệu chỉnh ngưỡng quality gate và quyết định deskew theo số liệu trước/sau;
Chandra thật, layout metrics và lỗi dấu tiếng Việt chi tiết vẫn thuộc batch sau.

## Kiểm chứng ngày 05/12/2026

- **166 backend tests đạt**, gồm 31 test evaluation cho metrics, dataset,
  báo cáo/cohort, CLI, timeout và worker. Tests dùng fixture, không thay model smoke.
- Chạy adapter thật trên ba trang synthetic: ảnh in, PDF scan và PDF scan nghiêng
  3°. **11/12 trial completed**, một trial MinerU/PNG `unsupported_input` đúng
  capability hiện tại. Hai PDF có kết quả ở đủ MinerU, PaddleOCR off/on và Vintern.
- CER/WER trên **hai PDF cùng tập**: MinerU 0%/0%; PaddleOCR off và on đều
  16.47%/77.78%; Vintern 0%/0%. Đây là text ngắn lặp lại, không suy ra xếp hạng
  engine hoặc hiệu quả deskew trên tài liệu thật. Ở mẫu này deskew chưa giảm CER/WER.
- Chấm lại prediction đã lưu cho kết quả giống hệt về metrics, coverage, common
  cohort và categories, không gọi model.
- Vintern CPU dùng checkpoint local revision
  `ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`; service tạm dùng cổng loopback riêng
  đã dừng sau lượt chạy. Không thay `be/.env`, model files hoặc database người dùng.
- Báo cáo cục bộ: `ai/evaluation_runs/synthetic-20261205/report.md` và
  `summary.json`; dataset tại `tmp/ocr-eval-smoke-20261205/manifest.json`.
