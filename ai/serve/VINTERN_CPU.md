# Vintern CPU local trên Windows

## Kết quả đã kiểm chứng ngày 30/11/2026

Máy Ryzen 7 5800H, RAM hệ thống khả dụng 23,4 GiB, không dùng CUDA. Vintern chạy
CPU float32 thật với checkpoint `5CD-AI/Vintern-1B-v3_5`, revision cố định
`ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`.
Nguồn: [checkpoint cố định trên Hugging Face](https://huggingface.co/5CD-AI/Vintern-1B-v3_5/tree/ec2e328c74b76d17e8ba6abbc1a4308d0a07962b).

- Weights: 3.752.849.256 byte, lưu trong `ai/models/` trên ổ D.
- Service RAM quan sát khoảng 3,1 GiB sau nạp model, khoảng 4,5 GiB khi chạy mẫu.
  Đây là working set quan sát của tiến trình, không phải cam kết RAM tối đa.
- Ảnh tổng hợp hai dòng được đọc đúng: `SCANOFY` và `Tiếng Việt có dấu: học tập.`
- HTTP inference trực tiếp: khoảng 20,8 giây, 15 token sinh ra, kết thúc `stop`.
- Upload → orchestrator → worker → CPU service → database → preview/artifact:
  khoảng 23,3 giây, `parsed`, 1 trang / 2 block. SQLite/storage kiểm thử riêng,
  không chạy lại hay sửa tài liệu người dùng.
- Chưa benchmark PDF dài, tốc độ nhiều trang hoặc CER/WER trên tập dữ liệu pilot.

Cập nhật 05/12/2026: đã qua [smoke bốn ảnh dòng viết tay thật](../../docs/HANDWRITING_SMOKE.md)
với model CPU, routing auto theo hint, persistence/preview/artifact và một reprocess.
Có từ nhận sai/thêm; chưa phải benchmark accuracy hoặc trang viết tay dài.

Cập nhật 07/12/2026: [diagnostic 5 trang PDF raster thật](../../docs/DIAGNOSTIC_VI5_V2.md)
với cấu hình CPU 2 tiles/512 tokens: 2/5 completed, hai lượt truncated và một
HTTP 413 do raster/base64 vượt giới hạn request. Chưa có benchmark PDF dài;
giới hạn runtime/payload cần được xử lý trước khi suy rộng từ smoke ảnh ngắn.
Sau đó [worker transport v1](../../docs/VISION_TRANSPORT.md) đã qua run mới đủ
5 trang: 413 được loại bỏ, ba lượt chạm 512 tokens có partial/usage để chẩn đoán.
Coverage hoàn chỉnh vẫn 2/5, không nâng token/patch budget trong run này.
Ngày 09/12 đã [thử riêng cap 1024](../../docs/VINTERN_TOKEN_BUDGET.md): 3/5 output
chấm được; textbook 41 dừng ở 627 tokens, hai lượt còn lại tiếp tục lặp/length.
Mặc định 512 giữ nguyên, không thay cấu hình service của người dùng.

## Cách chạy trên máy hiện tại

Service đã được thử ở `http://127.0.0.1:8012`. Nếu service đã dừng, chạy từ gốc repo:

```powershell
.\scripts\start-vintern-cpu.ps1
```

Giữ terminal này mở. Service nạp model một lần, chạy một inference tại một thời
điểm. Không bật nhiều workers hoặc `--reload`, vì sẽ nạp thêm bản model vào RAM.

`be/.env` trên máy phát triển đã được cập nhật ba field sau; secrets/cấu hình khác
được giữ lại:

```env
VINTERN_ENABLED=true
VINTERN_BASE_URL=http://127.0.0.1:8012/v1
VINTERN_MODEL=vintern
```

Restart backend để nạp cấu hình, refresh frontend. Trong Library chọn Vintern khi
upload, hoặc trong Reader mở phần phân tích lại và chọn Vintern. Bắt đầu với ảnh
ít chữ. Vintern không cung cấp bbox/confidence; panel có danh sách đoạn trích để
đọc/chọn nội dung khi không có geometry, không tạo bbox giả.

Kiểm tra readiness model thực tế bằng `GET http://127.0.0.1:8012/health`. Từ batch
04/12/2026, catalog backend còn probe `/v1/models` và kiểm tra model ID; service
đã dừng sẽ báo unavailable. Probe không chạy inference và không bảo đảm service
đang rảnh; chạy lại service trước khi gửi tài liệu nếu chưa sẵn sàng.

## Vì sao không tạo thêm venv

Backend hiện có Torch CPU, torchvision, accelerate, NumPy, einops và safetensors
từ môi trường MinerU. Service dùng lại interpreter `be/.venv/Scripts/python.exe`.
Riêng các package cần tương thích model được cài vào `ai/runtime/vintern-cpu`:

- Transformers 4.44.2;
- tokenizers 0.19.1;
- huggingface-hub 0.36.0;
- timm 1.0.12.

`vintern_cpu_bootstrap.py` thêm thư mục này vào `sys.path` **chỉ trong tiến trình
service/download**. Không đặt PYTHONPATH hệ thống, không đổi package trong venv.
Backend vẫn dùng Transformers 5.23.0; `pip check` của backend qua.

## Tái lập cài đặt

Recipe này yêu cầu môi trường backend đã có Torch CPU/torchvision tương thích,
accelerate, einops, NumPy và safetensors; không phải bộ cài sạch tự chứa mọi dependency.
Chạy từ gốc repo:

```powershell
.\be\.venv\Scripts\python.exe -m pip install `
  --target D:\EduScan\ai\runtime\vintern-cpu --no-deps `
  --cache-dir D:\EduScan\ai\.cache\pip `
  -r ai/serve/requirements-vintern-cpu.txt

.\be\.venv\Scripts\python.exe ai/serve/download_vintern_cpu.py
.\scripts\start-vintern-cpu.ps1
```

Thay đường dẫn D nếu clone repo ở nơi khác. Model tải vào `ai/models`, cache Hub,
custom Python modules và Xet đều đặt ở `ai/.cache` của workspace. Chỉ tải revision
đã pin; custom model code tải cùng revision. `auto_map` trong config bản local được
chuyển sang module local để loader không lấy code ở Hub `main`.
Sau download, inference dùng `local_files_only=True` và không cần mạng.
Model/runtime/cache đều bị Git ignore, không push weights lên repo.

## Giới hạn vận hành CPU

Biến môi trường của terminal chạy service:

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `VINTERN_CPU_THREADS` | 4 | Số thread Torch CPU |
| `VINTERN_CPU_MAX_PATCHES` | 2 | 1–4 tile, thêm thumbnail nếu có nhiều tile |
| `VINTERN_CPU_MAX_TOKENS` | 512 | Giới hạn token sinh, cho phép 16–2048 |
| `VINTERN_CPU_TIMEOUT_SECONDS` | 300 | Thời gian xử lý một ảnh/trang |

Request yêu cầu token lớn hơn giới hạn sẽ được giới hạn lại; service trả
`finish_reason=length` khi thực sự hết budget. Worker Scanofy từ chối publish output
bị cắt. Có thể tăng token budget sau khi đo thời gian, nhưng không bảo đảm PDF nhiều
chữ phù hợp tốc độ CPU. Giới hạn patch thấp cũng có thể làm giảm chất lượng OCR
trang nhiều chi tiết; kết quả mẫu hai dòng chưa chứng minh chất lượng cả trang A4.

Ảnh chỉ nhận PNG/JPEG/WEBP dạng base64, không fetch URL bên ngoài; tối đa 16 MiB
ảnh nén, 25 triệu pixel và request body 24 MiB. Chỉ nhận một ảnh/một user message,
không streaming. Request thứ hai khi bận trả 429. Service bind loopback và chưa có
auth phục vụ LAN, vì vậy script không mở ra mạng bên ngoài.

Timeout native inference là cooperative giữa các bước sinh token, không phải
hard-kill ngay giữa một phép tính Torch. Service giữ khóa đến khi inference kết
thúc kể cả client disconnect. Đây là runtime demo CPU, chưa phải worker production.

## Tests

```powershell
.\be\.venv\Scripts\python.exe -m pytest ai/serve/test_vintern_cpu.py -q
cd be
.\.venv\Scripts\python.exe -m tests.live_vintern_cpu_smoke
```

Test đầu kiểm tra preprocessing/API bằng generate giả, không nạp model. Smoke test
thứ hai bắt buộc service model thật ở port 8012, upload qua API với database/storage
riêng và giữ model revision trong raw output.
