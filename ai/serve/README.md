# Chạy inference service cho Chandra và Vintern

**Chandra CPU:** đã có variant GGUF Q4_K_M local, runtime llama.cpp CPU Windows
được ghim checksum và smoke thật qua adapter. Xem [Chandra CPU](../../docs/CHANDRA_CPU.md).
Đây là variant cộng đồng quantized, không phải weights BF16/FP32 gốc.

**Cập nhật:** Vintern đã chạy được trên CPU Windows local, không cần GPU cho demo
ảnh ngắn. Xem [hướng dẫn Vintern CPU đã kiểm chứng](VINTERN_CPU.md). Phần GPU bên
dưới vẫn là recipe triển khai chưa được kiểm chứng trong dự án.

Adapter Scanofy dùng HTTP OpenAI-compatible. Vintern CPU hiện có thể chạy thành
service riêng ngay trên máy phát triển; các recipe GPU dưới đây dùng môi trường
inference phù hợp và **chưa được chạy/benchmark trên GPU trong dự án**.
Không có tài nguyên cloud nào được tạo.

## Chandra

Theo upstream, Chandra hỗ trợ vLLM server và Hugging Face. Trên máy GPU có
Docker/NVIDIA runtime, có thể dùng launcher chính thức:

```bash
pip install chandra-ocr==0.3.0
VLLM_MODEL_NAME=chandra chandra_vllm --gpu rtx4090 --port 8011
```

Thay `--gpu` bằng GPU thực tế theo `chandra_vllm --help`. Launcher upstream cấu
hình container/model và giới hạn theo GPU. Mặc định bind loopback; nếu Scanofy ở
máy khác, dùng SSH tunnel hoặc cấu hình endpoint mạng có xác thực phù hợp.

Trong `be/.env` của Scanofy:

```env
CHANDRA_ENABLED=true
CHANDRA_BASE_URL=http://127.0.0.1:8011/v1
CHANDRA_MODEL=chandra
# CHANDRA_API_KEY=... nếu service yêu cầu
```

Giá trị `CHANDRA_MODEL` phải khớp served model name của server, không nhất thiết
là tên checkpoint Hugging Face. Adapter gửi ảnh từng trang và yêu cầu layout HTML
với `data-label`/`data-bbox` trên thang 0–1000. Prompt `ocr-v1` của Scanofy là prompt
riêng tương thích định dạng, không phải toàn bộ prompt mặc định upstream.

## Vintern

Checkpoint được cấu hình là `5CD-AI/Vintern-1B-v3_5`, thuộc họ InternVL2.5.
Trên máy inference có môi trường vLLM hỗ trợ InternVL, recipe khởi đầu:

```bash
vllm serve 5CD-AI/Vintern-1B-v3_5 \
  --trust-remote-code \
  --served-model-name vintern \
  --port 8012 \
  --max-model-len 8192
```

Đây là recipe chưa kiểm chứng với checkpoint cụ thể trên GPU của dự án; cần chốt
phiên bản inference runtime, revision model và thông số VRAM sau lần deploy đầu.
Cũng có thể dùng deployment InternVL của LMDeploy nếu endpoint nhận được
`/v1/chat/completions` với image URL dạng data URI.

```env
VINTERN_ENABLED=true
VINTERN_BASE_URL=http://127.0.0.1:8012/v1
VINTERN_MODEL=vintern
# VINTERN_API_KEY=... nếu service yêu cầu
```

`VINTERN_ENABLED` mặc định false. Adapter yêu cầu chép lại đầy đủ nội dung, không
tóm tắt. Đầu ra Markdown/text không có bbox/confidence nên các field này giữ null.
Không dùng một bbox phủ cả trang để giả làm geometry của đoạn văn.

## Xác nhận service và model thật

1. `GET <BASE_URL>/models` để kiểm tra served model name khi runtime hỗ trợ.
2. Điền `.env`, restart backend, xem `GET /documents/engines`.
3. Tại `be`, chạy model smoke bằng ảnh/PDF tổng hợp có ground truth:

```powershell
.\.venv\Scripts\python.exe -m tests.live_vision_model_smoke --engine chandra --input D:\samples\printed.png
.\.venv\Scripts\python.exe -m tests.live_vision_model_smoke --engine vintern --input D:\samples\vietnamese.png
```

Lệnh sẽ gửi file đã chỉ định tới endpoint cấu hình, lưu output dưới `tmp/`, không
ghi database. Sau khi qua, thử upload/reprocess trên UI và đo CER/WER trên tập pilot.
`available=true` không phải bằng chứng inference thành công. Catalog hiện probe
`/models` cho Chandra/Vintern và xác nhận model ID; MinerU/PaddleOCR vẫn kiểm tra
CLI/dependency. Cần smoke model thật để kiểm chứng transport, output và runtime.

## Nguồn upstream

- [Chandra: chế độ inference và launcher](https://github.com/datalab-to/chandra)
- [Launcher vLLM chính thức của Chandra](https://github.com/datalab-to/chandra/blob/master/chandra/scripts/vllm.py)
- [Vintern-1B-v3.5 model card và API gốc](https://huggingface.co/5CD-AI/Vintern-1B-v3_5)
- [vLLM: supported model architectures](https://docs.vllm.ai/en/stable/models/supported_models/)
- [InternVL2.5 deployment](https://internvl.readthedocs.io/en/latest/internvl2.5/deployment.html)
