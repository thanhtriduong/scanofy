# Scanofy multi-engine — trạng thái và vận hành

Cập nhật 07/12: [VLM transport/diagnostic v1](VISION_TRANSPORT.md) kiểm tra image/
request byte budget, encoding có provenance và partial response hữu hạn khi lỗi.
Đã kiểm chứng Vintern CPU thật; Chandra mới qua HTTP fixture cho nhánh này.

## Trạng thái ngày 04/12/2026

| Engine | Tích hợp | Runtime đang có | Kiểm chứng |
| --- | --- | --- | --- |
| MinerU | Registry + adapter/normalizer | CLI trong `be/.venv` | Model thật, upload/preview/artifact |
| PaddleOCR | Registry + adapter/normalizer | CPU worker trong cùng venv | Model thật, upload/preview/artifact |
| Chandra | Service adapter + layout normalizer | Cần endpoint inference | Contract/HTTP fixture đã qua; chưa chạy model thật |
| Vintern | Service adapter + text normalizer | CPU local port 8012 trên máy phát triển | Model thật qua ảnh hai dòng + upload/preview/artifact; xem `../ai/serve/VINTERN_CPU.md` |

Cập nhật 05/12/2026: Vintern CPU qua bốn ảnh dòng viết tay thật bằng auto hint,
có reprocess/history/delete. Xem [smoke chữ viết tay và giới hạn](HANDWRITING_SMOKE.md).
Chandra vẫn chưa có endpoint/model smoke thật; không suy ra accuracy từ status parsed.

**Không tuyên bố cả bốn model đã sẵn sàng inference.** Chandra chưa có server/model
smoke thật. Vintern nay đã có service CPU local, dùng weights/cache trên ổ D và
runtime dependency riêng trong thư mục, không tạo thêm venv hay đổi thư viện backend.
Mẫu Vintern đã qua là ảnh ngắn, chưa phải benchmark tài liệu dài/tiếng Việt diện rộng.

## Cách dùng trên web

- Library → Tải tài liệu lên: chọn tự động hoặc một engine cụ thể.
- Có thể khai báo văn bản in / chữ viết tay / hỗn hợp. Hint chỉ ảnh hưởng routing
  tự động; lựa chọn engine cụ thể được ưu tiên.
- Tự động giữ routing cũ cho PDF số/scan, thêm Chandra cho hint viết tay/hỗn hợp.
  DOCX luôn ưu tiên MinerU vì các adapter còn lại chưa có renderer DOCX.
  Policy `routing-v3`: nếu Chandra không sẵn sàng, tự động chọn Vintern khi
  Vintern hỗ trợ đầu vào và đang phục vụ đúng model. Nếu cả hai chưa sẵn sàng và
  không có fallback được người dùng chỉ định, giữ `awaiting_ocr`.
  Chọn Chandra thủ công vẫn giữ nguyên lựa chọn, không tự thay engine.
- Có thể chọn một engine dự phòng, chạy khi lần chính lỗi kỹ thuật/format/normalize
  hoặc bị quality gate từ chối.
  Mỗi engine gọi một lần; tối đa hai engine khác nhau cho một job.
- Reader → “Phân tích tài liệu · đổi engine và lịch sử xử lý”: chạy lại trên file
  đã lưu, xem engine, lý do, từng attempt và lỗi; không cần upload thêm bản sao.
- Engine chưa cấu hình được vô hiệu hóa trong lựa chọn thủ công, có lý do cụ thể.
  Auto routing tới engine chưa sẵn sàng chuyển `awaiting_ocr`; có thể cấu hình hoặc
  chọn engine khác để reprocess.

Quality gate v1 có thể kích hoạt fallback đã chọn khi thiếu trang/text có bằng
chứng hoặc tỷ lệ confidence thấp của PaddleOCR vượt ngưỡng. Kết quả chỉ cần review
vẫn publish với lý do; không tự sửa dấu hoặc so confidence giữa engine. Ngưỡng
ban đầu chưa hiệu chỉnh trên pilot; xem [quy tắc và giới hạn](QUALITY_GATE.md).

## API và lưu trữ

- `GET /documents/engines`: capabilities, available và unavailable_reason; không lộ
  API key, URL service hoặc provider response. MinerU/PaddleOCR kiểm tra CLI/package;
  Chandra/Vintern gọi `<BASE_URL>/models` với timeout mặc định 2 giây, kiểm tra
  model ID, không follow redirect và không gọi inference. Endpoint phải cung cấp
  catalog OpenAI-compatible; không phản hồi/sai model/HTTP lỗi → unavailable.
  Readiness không bảo đảm request inference sau đó sẽ thành công hoặc service rảnh.
- `POST /documents/upload`: thêm form `engine`, `content_hint`, `fallback_engine`.
  Không truyền các field này vẫn tương thích luồng upload cũ.
- `POST /documents/{id}/reprocess`: JSON options; từ chối nếu document đang xử lý.
- `POST /documents/{id}/retry`: retry job lỗi với lựa chọn đã lưu của job đó.
- `GET /documents/{id}/jobs`: lịch sử job/options/attempts, timestamp, lỗi và output ID.
- Preview và artifact API giữ contract/endpoint hiện có.

Ví dụ options:

```json
{"engine": "paddleocr", "content_hint": "printed", "fallback_engine": "chandra"}
```

Yêu cầu engine cụ thể/dự phòng chưa sẵn sàng bị từ chối trước khi lưu upload.
Chọn fallback trùng primary bị từ chối; nếu auto resolve cùng engine với fallback,
engine chỉ chạy một lần.

Migration `202611300001` thêm hai cột JSON nullable `document_jobs.options` và
`document_jobs.attempts`; job cũ không bị backfill. Đã upgrade database cấu hình
từ `202611260002` lên head bằng migration additive.

Mỗi attempt giữ plan, engine, thời điểm, status, thông báo lỗi và output ID nếu có
raw hợp lệ. Raw/artifact từng engine được giữ trước khi normalize. Lưu snapshot
chuẩn hóa dùng giao dịch; `router_decision.published_output_id` chỉ đổi khi publish
thành công. Preview không lấy nhầm raw mới nhất chưa qua normalize. Snapshot cũ
được giữ nếu reprocess thất bại; trên UI file gốc vẫn đọc được, trạng thái lỗi và
lịch sử giúp người dùng chọn lại engine. Không tự chạy lại tài liệu hiện có.

## Chandra/Vintern worker

Hai adapter dùng cùng transport worker, `sys.executable` trong venv backend và HTTP
OpenAI-compatible. Không thêm package model nặng vào venv hiện tại. Renderer dùng
EXIF/CropBox/native rotation như PaddleOCR; worker có giới hạn trang/pixel và timeout.

Chandra trả layout HTML → chunks với loại block, text và bbox 0–1000 chuyển về 0–1.
HTML chỉ được parse thành dữ liệu/text, không render trực tiếp vào DOM. Nhãn heading
và heading level được giữ nếu có. Thiếu/không hợp lệ bbox → null + needs_review.

Vintern trả Markdown → các đoạn/heading, truy vết theo trang. Không có geometry hoặc
confidence thật → null; không tự suy đoán chữ viết tay hay điểm chất lượng.

Response bị cắt do token limit, rỗng hoặc sai protocol bị xem là lỗi, không publish.
Worker không tự retry request; orchestrator quản lý fallback hữu hạn. Server body
và API key không được đưa vào job error. Raw response thành công được giữ trong
artifact; `worker.log`/`error.txt` chỉ phục vụ chẩn đoán cục bộ.

Xem [hướng dẫn triển khai inference service](../ai/serve/README.md).

## Luồng tổng thể

Nguồn sơ đồ độc lập cho báo cáo: [multi-engine-orchestration.mmd](diagrams/multi-engine-orchestration.mmd).

```mermaid
flowchart TD
    A[Upload / Reprocess với options] --> B[Job lưu yêu cầu]
    B --> C[Profiler + Routing Policy]
    C --> D[Registry và readiness]
    D -->|Sẵn sàng| E[Attempt engine chính]
    D -->|Chưa cấu hình| W[awaiting_ocr hoặc thử fallback đã chọn]
    E --> F[Raw validator và artifact]
    F --> G[Normalizer riêng → Page / Block / Span]
    G --> H[Contract + số trang + giao dịch snapshot]
    H --> I[Publish output ID và parsed]
    E -->|Lỗi| J{Có fallback khác engine?}
    F -->|Lỗi| J
    G -->|Lỗi| J
    H -->|Lỗi| J
    J -->|Có, một lần| K[Attempt engine dự phòng]
    K --> F
    J -->|Không / đã thử| L[failed, giữ snapshot cũ và file gốc]
    I --> M[Workspace: nguồn, mục lục và lịch sử]
    L --> M
```

Mọi engine đi qua cùng service, không thêm `if engine == ...` trong persistence.
Thêm engine cần adapter, validator/normalizer, spec/readiness ở composition root,
routing policy và tên trong lựa chọn API/UI. Chưa có plugin discovery động.

## Kiểm chứng

- 80 backend tests: bốn registry entries, raw format, parser Unicode/bbox/heading,
  thiếu geometry, truncated/empty response, manual selection, readiness, fallback
  khi inference/normalize lỗi, giữ snapshot cũ, API history và reprocess busy guard.
- Frontend lint, TypeScript và production build qua; tái sử dụng control/token hiện có.
- `python -m tests.live_multi_engine_smoke`: HTTP + subprocess + migration trên
  SQLite/storage riêng. MinerU/PaddleOCR chạy thật; Chandra/Vintern dùng HTTP fixture
  được đánh dấu rõ. Fallback endpoint 503 → PaddleOCR thật và reprocess thất bại
  giữ published snapshot đều qua. **Không phải bằng chứng chất lượng hai VLM mới.**
- `python -m tests.live_vision_model_smoke --engine ... --input ...`: đã chạy với
  Vintern CPU thật; Chandra chưa chạy model thật.
- `python -m tests.live_vintern_cpu_smoke`: Vintern CPU thật qua API upload,
  database, worker, normalizer, preview và artifact; khoảng 23,3 giây cho mẫu hai dòng.

Chưa có ensemble, chia engine theo trang/vùng, benchmark CER/WER, durable queue
hoặc cancellation. Các mục này không được đánh dấu đã
hoàn tất trong roadmap. Multi-engine hiện có scope toàn tài liệu, không tự hứa
hẹn cải thiện OCR tiếng Việt chỉ vì đã thêm adapter.

## Vận hành CPU và admission control

Chạy từ `be` để kiểm tra trạng thái mà không tải model hoặc xử lý tài liệu:

```powershell
.\.venv\Scripts\python.exe -m app.commands.engine_status
```

Lệnh in JSON trạng thái, đường dẫn model/cache và giới hạn job; exit 1 nếu một
trong MinerU/PaddleOCR/Vintern chưa sẵn sàng. Dùng `--require mineru paddleocr`
nếu chỉ cần hai engine đó. Model directory tồn tại không chứng minh weights đầy đủ.
Vintern dừng thì chạy `scripts/start-vintern-cpu.ps1` từ gốc repo, sau đó khởi động
backend bằng `be/.venv`. Không cần tải lại model.

`CPU_MAX_CONCURRENT_JOBS=1` mặc định: background job đợi OS file lock trước khi
mở database session; job giữ trạng thái `queued` khi chờ. Cùng
`WORKER_LOCK_DIR=storage/worker_locks` và cùng giới hạn thì nhiều API process trên
máy dùng chung các slot. OS giải phóng lock khi tiến trình kết thúc; không xóa
file lock khi server đang chạy. Khóa bao trọn pipeline, kể cả primary/fallback.
Restart toàn bộ API processes khi đổi giới hạn. Việc gọi adapter hoặc service
trực tiếp bằng script nằm ngoài giới hạn này.

Đây chưa phải durable queue: restart có thể để lại job queued/running, chưa có
recovery/cancellation/FIFO hoặc phối hợp nhiều máy. Vintern service vẫn chỉ chạy
một inference mỗi lần; tăng slot tổng không tăng concurrency của Vintern.

Regression ngày 04/12/2026: 98 backend tests qua, gồm service offline/sai model,
auth/timeout/redirect và thông báo lỗi đã loại thông tin nhạy cảm; auto/manual
routing; khóa CPU giữa threads/processes và giải phóng slot sau exception/process
exit. Không chạy lại model thật trong batch này.
