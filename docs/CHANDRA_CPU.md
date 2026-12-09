# Chandra OCR 2 Q4 trên CPU Windows — 09/12/2026

Đã chuẩn bị model/runtime độc lập trong workspace ổ D và chạy smoke model thật
qua adapter OpenAI-compatible của Scanofy. Variant là **`chandra_ocr2_q4_k_m_cpu`**,
không gọi đây là checkpoint BF16/FP32 gốc hoặc bỏ nhãn quantization khi so sánh.

## Lựa chọn theo máy thực tế

Máy được kiểm tra: Ryzen 7 5800H, 8 cores/16 logical processors, khoảng 24 GB RAM;
lúc kiểm tra còn khoảng 11 GB RAM và 46,5 GiB ổ D. GPU là Radeon RX 5500M 4 GB
và Radeon tích hợp, không có GPU NVIDIA trong inventory.

Checkpoint `datalab-to/chandra-ocr-2` tại revision
`9f4aae71e1d68e40f99af49362db6c8ad3c6d551` có safetensors 10.591.220.088 bytes.
[Backend HF upstream](https://github.com/datalab-to/chandra/blob/master/chandra/model/hf.py)
dùng FP32 khi chạy CPU; ước lượng weights FP32 khoảng gấp đôi bytes BF16, chưa
tính bộ nhớ inference. Chưa thử nạp full FP32 trên máy này.

Đã chọn bản GGUF cộng đồng
[`prithivMLmods/chandra-ocr-2-GGUF`](https://huggingface.co/prithivMLmods/chandra-ocr-2-GGUF),
revision `abbe13142e5af96a4ebb65b609c510557c38d52f`:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `chandra-ocr-2.Q4_K_M.gguf` | 3.066.384.992 | `bde0505fda04eb1a89e122b2112e60b10c8c9697db5ca90a2e03635984f3a07d` |
| `chandra-ocr-2.mmproj-f16.gguf` | 675.568.928 | `a270372d5d47a36be9fc8bd9b4ef1cd9333a4b2599b21ece9480934d055ae57f` |

Tổng 3.741.953.920 bytes; model card khai báo base model Chandra OCR 2. Chưa
chứng minh bản chuyển đổi khớp chính xác revision safetensors hiện hành ở trên;
`base_revision_equivalence_verified=false` được giữ trong lock. Không coi điểm
Q4 là bằng chứng accuracy của checkpoint BF16 gốc.

Model nằm ở `ai/models/chandra-ocr-2-gguf/<revision>/`. Không có weights/binary
trong Git, không thêm dependency vào môi trường Python backend cho runtime này.

## Runtime và khởi động

Dùng binary CPU Windows chính thức của
[`ggml-org/llama.cpp`](https://github.com/ggml-org/llama.cpp/releases/tag/b13077),
release `b13077`, executable tự báo build 13077 / commit `9b2d8001a`.
Archive 25.640.500 bytes, SHA-256
`19dacdc381efc6791e5100e12ffa7708591a4c2ef22fac3149d135e0e036df26`
khớp digest GitHub. Giải nén có kiểm tra path/size, lưu dưới
`ai/runtime/chandra-cpu/b13077/`. Lock `ai/serve/chandra-cpu.lock.json` gắn hash
từng file runtime, model và projector; launcher kiểm tra lại trước khi chạy.

```powershell
.\be\.venv\Scripts\python.exe ai/serve/chandra_cpu_launcher.py --verify-only
.\be\.venv\Scripts\python.exe ai/serve/chandra_cpu_launcher.py --port 8011 --threads 4 --context 8192 --tokens 2048 --image-tokens 2048
```

Launcher chỉ bind `127.0.0.1`, alias `chandra-ocr-2-q4-k-m`, ép CPU cho cả model
và projector, không op/GPU offload, một slot, reasoning off, web UI off.
`--tokens` là server default, API request có thể khai báo riêng; phải cấu hình
request budget phù hợp context. Ctrl+C dừng đúng subprocess do launcher tạo,
có terminate/kill fallback để không để service ngầm.

Nếu muốn backend dùng service local này, cấu hình tương ứng trong môi trường
backend rồi khởi động backend/service:

```dotenv
CHANDRA_ENABLED=true
CHANDRA_BASE_URL=http://127.0.0.1:8011/v1
CHANDRA_MODEL=chandra-ocr-2-q4-k-m
VISION_MAX_TOKENS=2048
```

`VISION_MAX_TOKENS` là request budget chung của VLM; service Vintern vẫn có cap
riêng. Batch kiểm chứng chỉ override env của trial, **không sửa `be/.env`** hoặc
tự để service chạy thường trực. Health/catalog pass không thay inference pass.

## Smoke đã chạy

Run `ai/evaluation_runs/chandra-q4-cpu-smoke-v1/`: ảnh tổng hợp 1000×340 chứa hai
dòng tiếng Việt, font Arial. Chạy qua registry/adapter/worker/normalizer thật,
prompt `ocr-v1` hiện có của Scanofy, request 256 tokens, không gọi DB.

Response kết thúc bình thường; text khớp 29 ký tự/6 whitespace tokens sau NFC và
gộp whitespace, CER/WER 0 trên **một ảnh tổng hợp nhỏ**. Không suy ra chất lượng
bảng, handwriting hoặc toàn trang từ smoke này. Model/projector hashes khớp;
service riêng đã được dừng sau smoke. Artifact gồm plan, raw output, diagnostic,
`smoke-result.json` và runtime control.

Lock artifact có `model_inference_verified=false` tại thời điểm chuẩn bị file;
đó là snapshot trước inference, không phải trạng thái live. Evidence inference
nằm trong run smoke/report, và `--verify-only` luôn chỉ xác nhận file/command.

Pilot hai trang bảng đã hoàn tất ở
`ai/evaluation_runs/chandra-q4-table-pilot2-v1/`, với Q4, request 2048 tokens,
image max 2048, context 8192 và full-page PDF không crop GT. Chỉ chấm native HTML
ô hợp lệ; output cắt dở hoặc thiếu cấu trúc không được dựng lại từ reference.
Kết quả 2/2 bảng, structure F1 1.0000, cell CER 11.46%; xem `CHANDRA_TABLE_PILOT2.md`.
