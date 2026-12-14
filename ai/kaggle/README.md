# Chạy so sánh 4 engine OCR trên GPU Kaggle

Máy phát triển chỉ có GPU AMD (không CUDA), chạy Vintern và Chandra trên CPU rất chậm và làm máy lag. Thư mục này chạy
đúng harness `ai.evaluation` trên GPU T4 miễn phí của Kaggle, rồi chấm lại kết quả trên máy.

## 1. Đóng gói (trên máy)

```powershell
cd D:\EduScan
.\be\.venv\Scripts\python.exe -I ai/kaggle/pack.py
```

Tạo `ai/kaggle/build/scanofy-ocr-text8.zip` (khoảng 80 MB, Git bỏ qua). Gói chỉ gồm code `be/app` và `ai/evaluation`,
manifest text smoke GT review v7 (8 trang MDPBench, Apache-2.0) cùng ground truth và GT lock. Không có `.env`,
database hay dữ liệu người dùng. `PACK.json` ghi SHA-256 từng file. Nếu đổi notebook: `python ai/kaggle/make_notebook.py`.

## 2. Chạy trên Kaggle

1. kaggle.com → *Datasets → New Dataset*, tải lên `scanofy-ocr-text8.zip`, để **Private**.
2. *Code → New Notebook → File → Import Notebook*, chọn `ai/kaggle/scanofy_ocr_text8_gpu.ipynb`.
3. *Add Input* → dataset vừa tạo. *Settings*: Accelerator **GPU T4 x2**, Internet **On**.
4. *Run All* (khoảng 40–70 phút). Tải `scanofy-kaggle-text8-results.zip` ở tab *Output*.

Nếu một engine lỗi, đặt các engine khác thành `False` trong ô cấu hình rồi chạy lại từ ô đó.

Nếu vLLM không chạy được Chandra 2 trên T4, đặt `chandra=False, chandra_q4=True`: ô "Phương án B" build llama.cpp
b13077 có CUDA và chạy đúng bản GGUF Q4_K_M đang dùng trên máy (kiểm SHA-256 theo `ai/serve/chandra-cpu.lock.json`).
Không bật cả hai cùng lúc: cả hai đều ghi kết quả dưới tên engine `chandra`.

## 3. Gộp và chấm trên máy

Giải nén vào `ai/evaluation_runs/kaggle-text8-gpu-v1/`. Gộp Vintern và Chandra từ Kaggle với MinerU và PaddleOCR đã chạy
CPU trên máy, rồi chấm cả 4 engine một lần bằng code trên máy (không gọi model):

```powershell
Get-Content ai/evaluation_runs/pilot-text8-v2/mineru-paddle/attempts.jsonl, ai/evaluation_runs/kaggle-text8-gpu-v1/predictions.jsonl | Set-Content -Encoding utf8 ai/evaluation_runs/kaggle-text8-gpu-v1/four-engines.jsonl
```

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation score --manifest ai/datasets/local/mdpbench-vi20-v1/manifest-gt-review-v7-text-smoke.json --lock ai/evaluation_runs/gt-protocol-v7-20261209/text8/ground-truth-lock.json --predictions ai/evaluation_runs/kaggle-text8-gpu-v1/four-engines.jsonl --output ai/evaluation_runs/kaggle-text8-gpu-v1/score-four-engines
```

## Khác biệt với lượt CPU (phải ghi trong báo cáo)

| Engine | Lượt CPU trên máy | Lượt Kaggle |
|---|---|---|
| PaddleOCR 3.3.2 | CPU | Không chạy; dùng kết quả CPU |
| MinerU 4.2.3 | CPU | Không chạy; trên GPU nó tự đổi sang pipeline lai có VLM và lỗi lệch cuDNN |
| Vintern-1B-v3.5 | Server CPU riêng, cắt 512–1024 token | vLLM fp16, tối đa 4096 token |
| Chandra OCR 2 | GGUF Q4_K_M qua llama.cpp, cắt 2048 token | Checkpoint gốc 5B qua vLLM fp16, tối đa 4096 token |

T4 không hỗ trợ bf16 nên model chạy fp16. Nếu Chandra cho chữ lặp hoặc rỗng, đó có thể là lỗi số học fp16, cần ghi
nhận chứ không chọn lượt khác. `environment.json` lưu GPU, phiên bản vLLM/MinerU/Paddle/torch và giới hạn token.

Kết quả CPU đã có trên cùng 8 trang (`ai/evaluation_runs/pilot-text8-v2/mineru-paddle`, chấm lại theo GT v7):
MinerU CER 18,50% / WER 20,25%; PaddleOCR CER 56,88% / WER 91,99%.
