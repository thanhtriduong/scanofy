# Vintern 512 → 1024 tokens — 09/12/2026

Thí nghiệm đã khai báo trước trong
`ai/experiments/vintern-token1024-v1.json`. Chạy mới đủ 5 trang, chỉ đổi service cap
`VINTERN_CPU_MAX_TOKENS` từ 512 lên 1024. **Coverage output chấm được tăng 2/5 → 3/5**;
hai trang còn lại tiếp tục sinh lặp và chạm cap. Không đổi mặc định của ứng dụng.

## Controls

- Cùng GT v2/policy lock và năm source groups; đây vẫn là exploratory assistant
  review, `formal_pilot_ready=false`.
- Mã app/evaluation có cùng source-tree SHA-256 với baseline transport v1. Plan
  lưu thêm SHA các file service. Config worker và package versions khớp từng trial.
- Giữ model revision `ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`, CPU float32,
  4 threads, max 2 tiles cùng cách thêm thumbnail, prompt `ocr-v1`, render 192 DPI.
- Backend vẫn request 8192 tokens; service cap là biến thay đổi. Timeout service
  300 s, worker 900 s, trial 1200 s; các byte budget/transport v1 giữ nguyên.
- Hash ảnh đã encode, MIME/quality/dimensions và request byte count đều khớp
  baseline trên cả 5 trang. Không đổi input, GT, prompt, patches hay orientation.
- Baseline 512 là run ngày 07/12; candidate ngày 09/12. Timing/cache/hệ thống
  không được chuẩn hóa thành phép đo latency, dù cấu hình generation được giữ.

## Kết quả từng trang

`stop` nghĩa là generation kết thúc hợp contract, không tự xác nhận chép đủ/đúng.

| Trang | Cap 512 | Cap 1024 | Nhận xét |
| --- | --- | --- | --- |
| `vi_textbook_42_photo` | stop, 170 tokens | stop, 170 tokens | Text giữ nguyên; CER 65.01%, thiếu chất lượng không được giải quyết bằng tăng cap |
| `vi_textbook_41_digital` | length, 512 tokens | stop, 627 tokens | Có thêm output hoàn chỉnh để chấm: CER **13.99%**, WER **32.39%** |
| `vi_exampaper_0_photo` | length, 512 tokens | length, 1024 tokens | Tiếp tục lặp; vẫn bị từ chối publish |
| `vi_slide_11_digital` | stop, 157 tokens | stop, 157 tokens | Text giữ nguyên; CER 15.70% |
| `vi_slide_9_digital` | length, 512 tokens | length, 1024 tokens | Tiếp tục giải thích/lặp; vẫn bị từ chối publish |

Text ở cap 1024 đều bắt đầu bằng toàn bộ phần text đã giữ ở cap 512. Hai trang
vốn completed giống hệt từng chuỗi text, phù hợp việc chỉ nới giới hạn dừng.
Textbook 41 chứng minh cap cũ cắt generation trước điểm stop của lượt này; nó
vẫn có lỗi với GT và không được gọi là OCR hoàn hảo.

## Lặp trong hai lượt vẫn thất bại

Đếm dòng nonempty sau strip; 5-gram là năm token tách theo whitespace, giữ case/
punctuation. Đây là quan sát được khai báo trước, không phải ngưỡng tự reject.
Các partial đều được lưu đầy đủ trong giới hạn diagnostic, không bị cắt thêm.

| Trang | Partial chars 512 → 1024 | Max số lần lặp một dòng | Max số lần lặp một 5-gram |
| --- | ---: | ---: | ---: |
| `vi_exampaper_0_photo` | 1234 → 2465 | 1 → 2 | 14 → 29 |
| `vi_slide_9_digital` | 1850 → 3673 | 6 → 13 | 19 → 40 |

Trên hai trang này, thêm token kéo dài chuỗi đang lặp mà chưa tạo được output
hoàn chỉnh. Chưa xác định nguyên nhân gốc là prompt, chi tiết ảnh hay orientation;
cần thí nghiệm riêng cho từng yếu tố. Không chấm CER/WER của partial.

## CER/WER và coverage

| Cấu hình | Chấm / yêu cầu | CER trên output chấm được | WER trên output chấm được |
| --- | ---: | ---: | ---: |
| Cap 512 | 2/5 | 48.98% | 61.59% |
| Cap 1024 | 3/5 | 28.82% | 44.59% |

Bảng trên có denominator khác nhau. **Trên cùng hai trang chung**, cả hai cap
đều CER **48.98%**, WER **61.59%**; prediction giữ nguyên. Phần cải thiện ở đây
là coverage thêm textbook 41, không phải cải thiện nhận dạng của hai trang cũ.
Chưa dùng tập nhỏ này để xếp hạng chung, chốt ngưỡng gate hoặc đổi cap mặc định.

Wall trials quan sát: 278.95 s ở baseline, 436.81 s ở candidate. Bao gồm worker
startup/profile/adapter và các lượt failed; không gồm nạp service trước run.
Không coi đây là benchmark latency được kiểm soát giữa hai ngày chạy.

## Artifact và kiểm chứng

- Baseline: `ai/evaluation_runs/diagnostic-vi5-v2-vlm-transport-v1/`.
- Candidate: `ai/evaluation_runs/diagnostic-vi5-v2-vlm-token1024-v1/`.
- Paired report: `ai/evaluation_runs/diagnostic-vi5-v2-vlm-token1024-v1-comparison/`.
- `budget-observations.json` giữ số liệu/prefix check và đường dẫn từng diagnostic.
- `paired-predictions.jsonl` giữ cả hai variant, cả completed/failed; `source_run`
  chỉ run gốc để ghép với trial-relative artifact path. Không ghi đè baseline.
- Rescore paired predictions sang `...-comparison-rescore/`: metrics/coverage/
  cohort và metadata GT giống hệt. CLI exit 1 dự kiến vì có failed trials.
- Xác nhận code/config/package/encoded images như controls, GT lock còn hợp lệ,
  **250 file của hai baseline giữ nguyên hash**. Snapshot hashes được giữ trong
  candidate `baseline-file-hashes-before.json`.
- Service tạm cap 1024 đã dừng; health không phản hồi và không còn process đúng
  module/port. Không sửa `.env`, database, weights hay default cap 512.

Không có thay đổi mã inference trong batch này nên không chạy lại unit suite;
kiểm chứng bằng năm inference thật, đối chiếu controls/hashes và paired rescore.

## Quyết định tiếp theo

Cập nhật sau lượt thử cuối trong batch: prompt literal làm CER cùng ba trang
tăng 28.82% → 80.48%, không được chọn. Xem `VINTERN_PROMPT_EXPERIMENT.md`.
Ưu tiên hiện hành là `WEEK5_GT_WORKLIST.md`, tạm dừng mở thêm thí nghiệm Vintern.

Giữ cap mặc định hiện tại. Có bằng chứng một trường hợp thiếu token, đồng thời
có hai trường hợp cần xử lý chất lượng generation thay vì chỉ nới budget. Thử
prompt/detail/orientation theo từng factor được khai báo trước, hoặc quay lại
hoàn thiện GT/metric 15 trang còn lại để tiến tới pilot độc lập. Không đưa partial
đang lặp vào kết quả người dùng hoặc ground truth.
