# Scanofy multi-engine — trạng thái và vận hành

## Trạng thái ngày 30/11/2026

| Engine | Tích hợp | Runtime đang có | Kiểm chứng |
| --- | --- | --- | --- |
| MinerU | Registry + adapter/normalizer | CLI trong `be/.venv` | Model thật, upload/preview/artifact |
| PaddleOCR | Registry + adapter/normalizer | CPU worker trong cùng venv | Model thật, upload/preview/artifact |
| Chandra | Service adapter + layout normalizer | Cần endpoint inference | Contract/HTTP fixture đã qua; chưa chạy model thật |
| Vintern | Service adapter + text normalizer | CPU local port 8012 trên máy phát triển | Model thật qua ảnh hai dòng + upload/preview/artifact; xem `../ai/serve/VINTERN_CPU.md` |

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
- Có thể chọn một engine dự phòng, chạy khi lần chính lỗi kỹ thuật/format/normalize.
  Mỗi engine gọi một lần; tối đa hai engine khác nhau cho một job.
- Reader → “Phân tích tài liệu · đổi engine và lịch sử xử lý”: chạy lại trên file
  đã lưu, xem engine, lý do, từng attempt và lỗi; không cần upload thêm bản sao.
- Engine chưa cấu hình được vô hiệu hóa trong lựa chọn thủ công, có lý do cụ thể.
  Auto routing tới engine chưa sẵn sàng chuyển `awaiting_ocr`; có thể cấu hình hoặc
  chọn engine khác để reprocess.

Fallback hiện **không** tự kích hoạt vì sai dấu tiếng Việt hoặc confidence thấp.
Chưa có benchmark đủ để so sánh confidence giữa engine hay tự chọn kết quả tốt nhất.

## API và lưu trữ

- `GET /documents/engines`: capabilities, available và unavailable_reason; không lộ
  API key, URL service hoặc provider response. Available là configuration readiness.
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

Chưa có ensemble, chia engine theo trang/vùng, benchmark CER/WER, durable queue,
cancellation hoặc giới hạn tổng concurrency. Các mục này không được đánh dấu đã
hoàn tất trong roadmap. Multi-engine hiện có scope toàn tài liệu, không tự hứa
hẹn cải thiện OCR tiếng Việt chỉ vì đã thêm adapter.
