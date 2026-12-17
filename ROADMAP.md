# Scanofy - Kế hoạch triển khai

Tài liệu này là checklist làm việc chung của dự án. Sau mỗi hạng mục hoàn thành,
đổi `- [ ]` thành `- [x]` và ghi ngắn gọn kết quả hoặc liên kết tới commit/PR.

## 1. Mục tiêu sản phẩm

Xây dựng hệ thống nhận dạng và tái cấu trúc tài liệu giáo dục tiếng Việt theo
pipeline:

```text
Tài liệu đầu vào
  -> File Profiler
  -> OCR/Parser Router
  -> MinerU / PaddleOCR / Chandra / Vintern-1B
  -> Unified Page-Block-Span Schema
  -> Vietnamese Post-correction
  -> Hierarchy Builder
  -> Interactive Document Workspace
  -> Tóm tắt / Dịch / Câu hỏi / Giải thích / Xuất tài liệu
```

Đầu ra quan trọng nhất:

- Nội dung OCR có thể truy vết về trang và bounding box gốc.
- Cây nội dung `Chương -> Mục -> Block` có thể điều hướng.
- Người dùng thao tác AI trên từng node và luôn thấy nguồn.
- Có benchmark định lượng bằng CER/WER và đánh giá cấu trúc cây.

## 2. Quyết định kỹ thuật đã thống nhất

- Ngày 17/12/2026: hoàn tất nghiên cứu Heading Levels v2 và đánh giá 5 nguồn
  giữ ngoài (25 trang, 55 heading, 8 phương pháp). Nhãn do trợ lý tự kiểm,
  chưa có duyệt độc lập; các nguồn đã mở điểm. Hybrid đạt PaddleOCR F1
  0,804/đúng cha 0,275 và MinerU 0,945/0,960. Chưa thay model production.
  Xem [trạng thái hiện tại](docs/HEADING_LEVELS_V2_STATUS.md) và
  [kết quả đánh giá](docs/HEADING_LEVELS_V2_HELDOUT_ASSESSMENT.md).
  Báo cáo xuất trong `outputs/` được giữ local, ngoài commit code.

- Ngày 10/12/2026: theo yêu cầu người dùng, chuyển cấu hình sinh nội dung sang
  Groq `openai/gpt-oss-120b`; giữ Responses adapter/OCR/API contracts. Sáu tác vụ
  smoke thật 200 trên 404 ký tự tổng hợp, cache/citation/history/export qua,
  6 provider calls và 0 OpenAI calls. Chưa nghiệm thu chất lượng trên tài liệu
  thật; tự luận/giải thích còn thêm ý ngoài nguồn. Xem `docs/GROQ_API_VERIFICATION_20261210.md`.

- Ngày 09/12/2026, batch hoàn thiện tuần 6–7: triển khai metric hierarchy và đủ tác
  vụ AI theo node bằng API bổ sung, giữ OCR pipeline/data contracts hiện có.
  API thật vẫn HTTP 429 trên đoạn tổng hợp 404 ký tự; người dùng chọn tạm giữ gate
  model thật ở trạng thái chờ. Không gọi lại API trả phí trong batch này và không
  coi provider fixture là bằng chứng chất lượng AI thật.

- Ngày 09/12/2026: chuyển ưu tiên xây sản phẩm sang **Hierarchy Builder tuần 6**,
  sau đó AI workspace tuần 7. GT/benchmark tuần 5 vẫn chưa hoàn tất và tiếp tục
  song song; không chờ chốt toàn bộ serializer/benchmark để bắt đầu cây v1.
- Phạm vi đánh giá hiện tại gồm **PaddleOCR, MinerU, Vintern-1B và Chandra** theo
  yêu cầu người dùng. Đề cương ban đầu tập trung ba engine đầu; mở rộng report
  đủ bốn không tự hoàn thành pilot chính thức hoặc review độc lập.
- Chandra local đã kiểm chứng là **OCR 2 Q4_K_M CPU**, bản GGUF cộng đồng có
  projector F16; luôn ghi variant, không coi tương đương checkpoint BF16/FP32 gốc.
- Chandra là engine chuyên biệt cho **chữ viết tay và ảnh có layout phức tạp**.
- MinerU ưu tiên cho PDF/DOCX có text layer hoặc tài liệu số.
- PaddleOCR ưu tiên cho scan và ảnh văn bản in.
- Vintern-1B là fallback/đối chiếu cho tiếng Việt và kết quả chất lượng thấp.
- Mốc vận hành CPU để mở tuần 4: PDF số qua MinerU, scan in qua PaddleOCR và
  ảnh viết tay khai báo hint qua Vintern khi Chandra unavailable, cùng contract
  và persistence. Đây là smoke pipeline, không thay benchmark accuracy tuần 5
  hoặc đóng các mục Chandra/preprocessing/queue chưa hoàn thành.
- Routing CPU `routing-v3`: khi auto chọn Chandra nhưng engine chưa sẵn sàng,
  dùng Vintern nếu endpoint phục vụ đúng model; giữ lựa chọn thủ công. Đây là
  chuyển engine theo availability, chưa phải quality gate. Background jobs dùng
  chung giới hạn CPU mặc định một job trên máy, chưa thay thế durable queue.
- Quality gate `quality-v1`: kiểm tra tập trang, text nguồn bị mất và confidence
  PaddleOCR theo ngưỡng cấu hình; gate reject dùng fallback đã chọn, tối đa hai
  engine. Review không tự gọi model khác. Ngưỡng ban đầu cần hiệu chỉnh ở tuần 5;
  không so confidence giữa engine hoặc tạo quality score giả.
- Deskew `deskew-v1` triển khai trước cho PaddleOCR, opt-in qua
  `PADDLEOCR_DESKEW_ENABLED`; giữ raster nguồn và inverse transform bbox. Chưa bật
  mặc định khi chưa đo pilot trước/sau. Perspective/contrast/denoise vẫn chờ.
- Chandra và Vintern có thể được so sánh riêng trên tập chữ viết tay.
- Mọi engine phải trả về cùng một schema page/block/span.
- Viewer web render tài liệu gốc và overlay bounding box từ JSON; không dùng
  `layout.pdf` hoặc `span.pdf` làm giao diện chính.
- Block overlay bật mặc định; span overlay chỉ bật khi debug/annotation.
- PostgreSQL lưu metadata/cấu trúc; file gốc và artifact OCR lưu ở object storage
  hoặc filesystem trong giai đoạn phát triển.

## 3. Trạng thái hiện tại

### Đã có

- [x] Frontend Next.js có upload, danh sách tài liệu và trạng thái xử lý.
- [x] Backend FastAPI có health check và API document cơ bản.
- [x] SQLAlchemy models cho document, job, OCR output, page, block, tree node,
  chunk và generated feature.
- [x] Alembic initial migration.
- [x] Upload file vào local storage với giới hạn dung lượng.
- [x] Background task placeholder cho pipeline xử lý.
- [x] MinerU CLI adapter cơ bản.
- [x] API đọc OCR output, pages và blocks.
- [x] Đã có artifact MinerU thực tế trong `be/storage/mineru_outputs`.

### Chưa hoàn thiện

- [x] Git monorepo Scanofy đã quản lý `fe`, `be`, `ai` và tài liệu ở thư mục gốc.
- [x] Python 3.11 và các direct dependency đã được chốt phiên bản.
- [x] MinerU 4.2.3 chạy qua `mineru-kit` trong `be/.venv`.
- [x] Docker Compose, backend và README cùng dùng `be/.env`.
- [x] File Profiler v1 đo PDF page/text/image evidence, ảnh và DOCX; chữ viết tay chưa biết giữ null.
- [x] MinerU 4 normalizer giữ Page/Block/Span và bbox 0–1 hợp lệ.
- [x] Chandra service adapter/normalizer và runtime CPU Q4 local đã có; smoke
  ảnh tổng hợp và hai trang bảng qua model thật. Endpoint kiểm chứng đã dừng,
  cấu hình ứng dụng/live service vẫn opt-in. Xem `docs/CHANDRA_CPU.md`.
- [x] PaddleOCR CPU adapter cho ảnh/PDF scan đã chạy thật; Vintern CPU local đã kiểm chứng model thật trên ảnh ngắn.
- [x] Đã có backend unit/API tests và script kiểm tra toàn dự án.
- [x] Có PDF.js viewer cuộn liên tục, block overlay và mục lục heading.
- [x] Hierarchy tree cha–con đã có, điều hướng và chỉnh sửa trong reader;
  có metric offline source-bound; xem `docs/HIERARCHY_BUILDER.md` và
  `docs/HIERARCHY_EVALUATION.md`. Accuracy trên GT thật chưa được công bố.
- [x] Có evaluation harness CER/WER, manifest/GT theo trang, coverage/common cohort
  và runner adapter thật tuần tự; xem `docs/OCR_EVALUATION.md`.
- [ ] Chưa có pilot 20–50 trang thật với ground truth được kiểm duyệt.
  Đã nhập 20 trang thật MDPBench và GT nguồn, audit kỹ thuật qua; transcription
  chưa được duyệt độc lập. Xem `docs/MDPBENCH_PILOT.md`.

## 4. Checklist trước khi phát triển tính năng mới

### 4.1. Bảo toàn mã nguồn

- [x] Kiểm tra toàn bộ thay đổi hiện tại của frontend.
- [x] Khởi tạo Git repository **Scanofy** tại workspace hiện tại để quản lý monorepo.
- [x] Bảo toàn lịch sử frontend trong nhánh `frontend-original` và Git bundle cục bộ.
- [x] Tạo `.gitignore` chung cho `.env`, `.venv`, `node_modules`, `.next`,
  database cục bộ, uploads, OCR outputs và cache.
- [x] Kiểm tra không có API key, mật khẩu database hoặc tài liệu riêng tư trong
  commit.
- [x] Tạo baseline commit `b3f4083` trước khi refactor.

### 4.2. Chuẩn hóa môi trường

- [x] Chọn Python 3.11 làm phiên bản chính thức cho backend trong `be`.
- [x] Tạo lại `be/.venv` từ `requirements-dev.txt`.
- [x] Đồng bộ phiên bản FastAPI trong requirements và virtualenv.
- [x] Chốt `be/.env` và cập nhật README/Docker Compose.
- [x] Kiểm tra kết nối PostgreSQL/Neon.
- [x] Chạy `alembic upgrade head` thành công (`202606270001`, head).
- [x] Cài MinerU 4.2.3 và chạy được local CLI `mineru-kit parse`.
- [x] Chạy frontend trong `fe`: lint và production build.
- [x] Chạy backend trong `be`: health check và OpenAPI qua ASGI smoke test.

### 4.3. Chốt data contract

- [x] Chốt `Page` schema: page number, width, height, source image; rotation nullable, chưa biết giữ null.
- [x] Chốt `Block` schema: canonical type, text, bbox, reading order, confidence, engine; giữ loại gốc trong raw_json.
- [x] Bổ sung `Span` model/schema, quan hệ với block và API lọc theo trang/block.
- [x] Thêm cờ `is_handwritten`, `needs_review` và `quality_score`; không tự suy đoán điểm/chữ viết tay khi thiếu dữ liệu.
- [x] Quy định hệ tọa độ bbox và cách scale lên PDF.js viewer; benchmark rotation/CropBox thực hiện sau.
- [x] Quy định mapping block type giữa MinerU, PaddleOCR, Chandra và Vintern; adapter/kiểm chứng ba engine sau vẫn thuộc tuần 3.
- [x] Tạo JSON Schema và fixture chuẩn dùng chung tại `shared/contracts` cho `be`, `fe` và `ai`.

### 4.4. Thiết lập kiểm thử

- [x] Backend unit test cho File Profiler, Router và Normalizer hiện tại.
- [x] API smoke test cho upload, status, pages, blocks và cleanup khi lỗi.
- [x] Fixture MinerU 4.2.3 từ PDF tổng hợp đã chạy CLI thật để test không cần model.
- [x] Frontend tests cho API client/multipart/errors, upload pending/failure/retry/
  success và editor qua proxy/backend thật với SQLite riêng.
- [x] Có `scripts/check.ps1` chạy backend tests, frontend lint và build.

## 5. Timeline 8 tuần

## Tuần 1 - Nền tảng có thể tái lập

**Mục tiêu:** dựng lại và chạy dự án ổn định trên máy mới.

- [x] Hoàn thành toàn bộ checklist bảo toàn mã nguồn.
- [ ] Hoàn thành chuẩn hóa môi trường `fe`/`be`/`ai`.
- [x] Sửa cấu hình `.env` và Docker Compose.
- [x] Xác nhận migration và database schema trên Neon.
- [x] Hoàn thiện xử lý lỗi upload và cleanup file khi database lỗi.
- [x] Bổ sung test nền tảng.
- [x] Cập nhật hướng dẫn chạy dự án.

**Definition of Done:** clone/cài đặt/chạy được `fe` và `be`; upload file và
theo dõi trạng thái thành công.

## Tuần 2 - File Profiler và MinerU Normalizer

**Mục tiêu:** biến artifact MinerU thành page/block/span thật trong database.

- [x] Phân tích PDF text layer, page count và scan score dựa trên trang có ảnh/thiếu text; heuristic và giới hạn ghi ở `docs/FILE_PROFILER.md`.
- [x] Chọn rõ artifact MinerU theo tên thay vì lấy JSON đầu tiên; lỗi nếu thiếu/trùng/hỏng.
- [x] Parse `middle_json.json` của MinerU 4.2.3 (thay cho tên `original_middle.json` ở kế hoạch cũ).
- [x] Chốt nguồn cấu trúc là middle JSON có `pages[]`; không cần `original_content_list_v2.json` của bản cũ. Legacy import chưa hỗ trợ.
- [x] Chuẩn hóa page, block, span, bbox, reading order và block type.
- [x] Lưu Markdown, ảnh và manifest artifact theo từng lần chạy; có API tải artifact.
- [x] Chuẩn hóa lại Page/Block không tạo dữ liệu trùng, giữ ID theo vị trí trang/reading order; test lặp đã qua.
- [x] Thêm API trả page/block/span theo trang.
- [x] Viết test từ artifact MinerU 4.2.3 thực tế của PDF tổng hợp; có lệnh renormalize dry-run/apply và smoke test CLI thật.

Kiểm chứng pipeline một PDF tổng hợp đã qua; xem `docs/MINERU_PIPELINE.md`
và `docs/diagrams/`. Chưa thay thế benchmark tài liệu dài/tiếng Việt/bảng/công thức
ở tuần 5. Pipeline hiện dùng FastAPI background task, chưa có durable job queue.

**Definition of Done:** upload PDF -> MinerU -> database có đúng số trang và các
block có bbox; API trả dữ liệu đủ để vẽ overlay.

## Tuần 3 - Multi-engine OCR và chữ viết tay

**Mục tiêu:** định tuyến đúng tài liệu sang engine phù hợp.

- [x] Nền tảng Engine Registry/Orchestrator, execution plan và envelope chung; MinerU đi qua luồng chung. Xem `docs/ENGINE_ORCHESTRATION.md`.
- [x] Kiểm chứng engine giả có raw format riêng dùng chung persistence; giữ routing/API hiện có.
- [ ] Khái quát hóa artifact storage, thêm task theo trang/vùng, lịch sử attempts và worker/queue bền vững theo từng batch.
- [x] PaddleOCR adapter cho scan và ảnh văn bản in; worker CPU dùng cùng venv, chuẩn hóa dòng/bbox/confidence. Xem `docs/PADDLEOCR_PIPELINE.md`.
- [x] Chandra adapter cho ảnh/PDF qua inference service; layout normalizer và HTTP fixture đã qua.
- [x] Vintern-1B remote inference wrapper; giữ geometry/confidence null khi model không cung cấp.
- [ ] Triển khai endpoint Chandra/Vintern và chạy model thật trên dữ liệu pilot; xem `ai/serve/README.md`.
  - [x] Vintern CPU local: endpoint và model thật đã qua smoke ảnh hai dòng + upload/preview/artifact. Xem `ai/serve/VINTERN_CPU.md`.
  - [x] Bốn ảnh dòng viết tay thật UIT-HWDB qua auto hint → Vintern CPU, DB/API/
    preview/artifact/delete; một reprocess manual qua. Có từ sai/thêm, chưa chấm accuracy.
    Xem `docs/HANDWRITING_SMOKE.md`.
  - [x] Chandra Q4 CPU: runtime local + endpoint tạm + smoke model thật và hai
    trang bảng đã qua; variant ghi riêng, chưa có pilot viết tay độc lập.
  - [ ] Chạy ba engine chính trên cùng tập pilot, lưu kết quả và thời gian; smoke ngắn chưa thay thế benchmark.
- [x] Thêm lựa chọn upload: tự động, văn bản in, chữ viết tay, hỗn hợp; chọn engine cụ thể và reprocess không upload lại.
- [ ] Tiền xử lý ảnh: rotate, perspective correction, deskew, contrast, denoise.
  - [x] EXIF và PDF native rotation/CropBox.
  - [x] Deskew PaddleOCR CPU opt-in, ánh xạ polygon về nguồn, kiểm chứng model thật
    trên ảnh/PDF scan tổng hợp nghiêng 3°. Xem `docs/DESKEW.md`.
  - [ ] Pilot đo trước/sau deskew để hiệu chỉnh và quyết định bật mặc định.
  - [ ] Perspective correction, contrast, denoise và nhận diện xoay nội dung 90°/180°.
- [x] Router dùng profile thật và lựa chọn người dùng, `routing-v2`; có catalog readiness và lý do.
  Cập nhật `routing-v3` ngày 04/12: auto dùng Vintern khi Chandra unavailable;
  lựa chọn thủ công không đổi. VLM readiness probe `/models` và xác nhận model ID.
- [x] Giới hạn job CPU đồng thời giữa các API process trên cùng máy bằng OS file
  lock; mặc định một job, chờ slot trước khi mở DB session. Chưa có durable queue/recovery.
- [x] Fallback lỗi hữu hạn (tối đa hai engine khác nhau), lưu options/attempts từng job và published snapshot; xem `docs/MULTI_ENGINE.md`.
- [x] Quality gate/fallback v1: thiếu/sai trang, mất text nguồn và tỷ lệ confidence
  thấp PaddleOCR; lưu audit, dùng fallback đã chọn, giữ published snapshot nếu lỗi.
  Ngưỡng chưa hiệu chỉnh pilot. Xem `docs/QUALITY_GATE.md`.
- [x] Normalize output bốn adapter về cùng schema; unit/HTTP fixture qua. Vintern
  đã qua model thật trên chữ in ngắn và ảnh dòng viết tay; Chandra Q4 đã qua
  chữ in tổng hợp và hai trang bảng, chưa kiểm chứng pilot viết tay Chandra.
- [x] Gắn `needs_review` và lý do cho thiếu geometry/type, confidence thấp và text
  bất đồng giữa primary bị gate reject với fallback; chưa có ensemble chủ động.

**Definition of Done:** PDF số, scan in và ảnh viết tay đều đi đúng nhánh; kết quả
đều trả Page/Block/Span theo một schema. Bbox/confidence có thể null khi engine
không cung cấp; không tạo geometry giả. Viết tay hiện dựa vào hint người dùng.

Mốc smoke CPU ba engine đã đạt; có thể triển khai viewer tuần 4. Checklist tuần 3
đầy đủ vẫn chưa đóng vì pilot viết tay Chandra, phần preprocessing còn lại và queue/page-region.

## Tuần 4 - Interactive Document Viewer

**Mục tiêu:** xem trực quan kết quả OCR trên tài liệu gốc.

- [x] Render PDF bằng PDF.js; render ảnh trực tiếp cho image input.
- [x] Vẽ block overlay bằng HTML.
- [x] Overlay cho ảnh đầu vào, chọn block và bật/tắt vùng; kiểm chứng PNG/EXIF 3/6/8.
- [x] Scale bbox khi zoom/resize; kiểm chứng PDF rotation 0/90/180/270 + CropBox
  và DPR 2 bằng pixel marker, sai lệch dưới 2 CSS px. Xem `docs/VIEWER_VERIFICATION.md`.
- [x] Bật/tắt layer theo block type, đồng bộ danh sách/mục lục; có Hiện/Ẩn tất cả.
- [x] Span overlay debug mặc định tắt, bbox độc lập, click mở block nguồn; chưa
  có sửa annotation. Kiểm chứng PDF/PNG zoom/resize trong `docs/VIEWER_VERIFICATION.md`.
- [x] Click block để xem text và metadata; bỏ native hover title theo yêu cầu UX.
- [x] Danh sách block đồng bộ với trang đang xem, sắp theo reading order.
- [x] Hiển thị `needs_review` và lý do review; block thiếu bbox vẫn đọc được trong danh sách.
- [x] Sửa text/block type, lưu correction riêng theo output/source, xem/khôi phục
  OCR gốc và chống ghi đè revision cũ. Xem `docs/BLOCK_CORRECTIONS.md`.
- [x] Chỉ mount block/span overlay trong viewport mở rộng 900 px; điều hướng tới
  block chưa mount vẫn đúng vị trí. Canvas đã render chưa được giải phóng RAM.

**Definition of Done:** người dùng chọn tài liệu, xem từng trang và click được mọi
block OCR tại đúng vị trí.

Checklist chức năng tuần 4 đã hoàn thành ngày 07/12/2026, có kiểm chứng geometry,
UI/API và persistence; xem `docs/VIEWER_VERIFICATION.md`. Bbox thiếu vẫn giữ null
và đọc qua danh sách. Chưa thay benchmark OCR tuần 5 hoặc user testing tuần 8.

## Tuần 5 - Tiếng Việt và benchmark OCR

**Mục tiêu:** đo và cải thiện chất lượng OCR bằng số liệu.

- [ ] Chọn 20-50 trang pilot có ground truth.
  - [x] Nhập 20 trang tiếng Việt MDPBench, 20 source groups khác nhau, 10 bản số/
    10 ảnh chụp, có GT nguồn/provenance, manifest ảnh và PDF lossless không text layer.
  - [ ] Đọc soát transcription và chốt quy ước bảng/công thức/figure trước báo cáo.
    - [x] Policy `scanofy-ocr-scoring-v1`: phân biệt text toàn trang với bảng/
      công thức, chốt reading order sơ đồ; khóa hash input/GT/policy trước chạy.
    - [x] GT review v2: 5 trang text smoke, 10 trang cần metric structured,
      5 trang cần bổ sung reference. Chưa là gold pilot được duyệt độc lập.
      Xem `docs/OCR_SCORING_PROTOCOL.md`.
    - [x] Review v3 bổ sung flowchart academicpaper 19: 6 trang text smoke,
      10 trang cần metric structured, 4 trang cần bổ sung reference; full20/text6
      đã khóa hash. Chưa chạy lại model, vẫn chờ duyệt độc lập.
      Xem `docs/GROUND_TRUTH_REVIEW_V3.md`.
    - [x] Review v4 bổ sung 8 nhãn nhìn thấy của slide 10, không đoán phần bị che:
      7 trang text smoke, 10 trang cần metric structured, 3 cần bổ sung reference.
      Full20/text7 đã khóa và verify; chưa chạy lại model hoặc duyệt độc lập.
      Xem `docs/GROUND_TRUTH_REVIEW_V4.md`.
    - [x] Review v5 bổ sung nhãn A/B/C, thông số máy và thước của ba ảnh SEM
      academicpaper 21: 8 text smoke, 10 cần metric structured, 2 cần reference.
      Full20/text8 đã khóa và verify; chưa chạy model hoặc duyệt độc lập.
      Sửa lỗi ID dataset dài, 23 tests review/protocol qua.
      Xem `docs/GROUND_TRUTH_REVIEW_V5.md`.
    - [x] Review v6 đối chiếu academicpaper 18: banner/ISSN đã có, bổ sung phần
      logo/bìa inset đọc chắc; chữ quá nhỏ vẫn pending, chưa đưa vào text smoke.
      Giữ 8 smoke/12 chưa sẵn sàng, full20/text8 đã verify; nguồn không đổi.
      Xem `docs/GROUND_TRUTH_REVIEW_V6.md`.
    - [x] Review v7 bổ sung trục Y/legend slide 35; ngày trục X nhòe nên giữ
      pending. Vẫn 8 smoke/12 chưa sẵn sàng, full20/text8 đã verify.
      Xem `docs/GROUND_TRUTH_REVIEW_V7.md`.
    - [x] Prototype metric bảng `table-grid.v1`: F1 ô theo row/column/span và
      CER/WER theo anchor riêng, tính bảng thiếu/thừa/ô trống. Reference 50 ô
      textbook 45 đã so ảnh; 233 tests qua. Chưa ghép output engine thật, chưa
      thay policy/GT lock cũ hoặc chốt benchmark. Xem `docs/TABLE_EVALUATION.md`.
    - [x] Metric `table-grid.v2` tách text/blank/graphic; reference textbook 43
      có 3 bảng/81 anchor, 21 ô đồ họa vẫn chấm cấu trúc nhưng chưa chấm nội dung.
      Hai bảng borderless khai báo lưới logic; 319 backend tests qua, số điểm
      hai bảng cũ không đổi. Chưa inference trang mới hoặc duyệt độc lập.
      Xem `docs/TEXTBOOK43_TABLE_REVIEW.md`.
    - [x] Importer nhiều bảng MinerU/PaddleOCR/Chandra: đăng ký exhaustive theo
      native index và hash nguồn/raw/reference; giữ bảng thiếu/thừa, không sửa
      grid theo GT. 27 tests mới, toàn backend 346 tests qua; replay ba engine
      trên hai bảng cũ giữ nguyên predictions/điểm. Chưa inference textbook 43.
      Xem `docs/TABLE_REGISTRATION.md`.
    - [x] Trial textbook 43 đủ bốn engine, một lượt/engine cùng PDF nguyên trang:
      3 completed, Chandra Q4 truncated ở 2048 token. PaddleOCR chấm 1/3 bảng,
      tính cả bảng thiếu: F1 0.2581/CER 80.32%. MinerU đủ 3 vùng nhưng importer
      chưa nhận ô ảnh; Vintern có Markdown chưa có serializer/registration.
      Hiện 1/4 scored trên scope mới; giữ nguyên baseline hai bảng cũ, rescore
      giống từng byte. Xem `docs/TEXTBOOK43_FOUR_ENGINE_TRIAL.md`.
    - [x] Serialization v2 chấm lại saved raw, không inference mới: opt-in ô
      ảnh giữ U+FFFC/metadata; parser Markdown literal có CLI Vintern. MinerU
      3/3 bảng, F1 0.9816/CER 7.94%, Paddle giữ nguyên: scope mới 2/4 scored.
      Vintern đọc được 6×6 nhưng vùng ghép còn mơ hồ, giữ pending; Chandra vẫn
      truncated. 376 tests qua, 95 file cũ giữ hash, rescore byte-identical.
      Xem `docs/TABLE_SERIALIZATION.md`.
    - [x] Reference header exam 1 theo đường viền thật: 1×2 ô multiline, không
      dùng HTML nguồn 5×2 làm topology. Giữ dấu chấm nhìn thấy; synthetic chia
      sai ô cho F1 1/3, chưa chạy model. Xem `docs/EXAM1_TABLE_REVIEW.md`.
    - [x] `compare-tables` bắt buộc đủ 4 engine, cùng scope hai bảng và hash
      input/reference/prediction. Not-run/unavailable/unsupported/failed/timeout
      không có điểm, không giả thành 0. Readiness hiện 0/4 scored; 250 tests qua.
      Chưa có inference benchmark bảng. Xem `docs/FOUR_ENGINE_TABLE_COMPARISON.md`.
    - [x] MinerU 4.2.3 CPU thật trên hai bảng, import raw HTML gắn source hash:
      2/2 bảng, 52/52 ô cấu trúc khớp, cell CER 23.52%, ô trống không lỗi.
      Rescore giống từng byte; report đủ 4 hàng nhưng mới 1/4 có điểm.
      Xem `docs/MINERU_TABLE_PILOT2.md`; chưa benchmark độc lập hoặc đủ 4 engine.
    - [x] Vintern CPU thật cùng hai trang, prompt mặc định/cap 512: textbook 45
      stop nhưng chỉ có một phần bài tập, không grid; exam 1 length/truncated.
      Không chấm partial hoặc dựng ô từ GT. Report mới 2/4 engine đã chạy thật,
      1/4 có điểm; giữ baseline MinerU. Xem `docs/VINTERN_TABLE_PILOT2.md`.
    - [x] Variant PaddleOCR table CPU v1: PicoDet + SLANet Plus, tái dùng OCR
      tiếng Việt. Run v3 trả 1/2 bảng, micro F1 0.9804/CER 54.55%, tính cả header
      bị bỏ sót. Model mới 15.66 MB trên D; 283 tests qua. Hiện 3/4 đã inference,
      2/4 scored; Chandra chưa được chuẩn bị theo người dùng, vẫn unavailable.
      Xem `docs/PADDLE_TABLE_PILOT2.md`; default OCR/API không đổi.
    - [x] Chandra OCR 2 Q4_K_M CPU: tải/verify 3.74 GB GGUF + projector trên D,
      runtime llama.cpp ghim checksum; smoke model thật qua adapter thành công.
      Pilot 2/2 bảng, F1 1.0000/cell CER 11.46%; report ghi rõ variant Q4.
      Hiện 4/4 engine đã inference, 3/4 scored, Vintern chưa có grid hợp lệ.
      Xem `docs/CHANDRA_CPU.md` và `docs/CHANDRA_TABLE_PILOT2.md`.
- [x] Annotation format v1 cho text theo trang, bbox 0–1 nullable, block type và
  reading order; validate file/ID/trang/hash. Chưa có annotation UI hoặc layout metrics.
- [x] CER/WER evaluation harness với Unicode NFC, giữ dấu/case/punctuation,
  micro-average, coverage/common cohort, category và lỗi/trang thiếu/thừa; có runner
  ba engine chính và PaddleOCR deskew off/on. Xem `docs/OCR_EVALUATION.md`.
- [x] Lưu raw text và corrected text riêng cho sửa tay trong viewer qua bảng
  correction theo output/source; automatic post-correction vẫn chưa triển khai.
- [ ] Vietnamese post-correction có giới hạn, không tự ý thay đổi nội dung.
- [ ] Báo cáo lỗi theo dấu tiếng Việt và loại tài liệu.
- [ ] So sánh PaddleOCR, MinerU và Vintern-1B.
  - [x] Diagnostic 5 trang GT v2: 20 trials CPU, 17 completed/3 lỗi Vintern;
    chấm lại prediction khớp, common cohort 2 trang. Xem `docs/DIAGNOSTIC_VI5_V2.md`.
  - [ ] Pilot chính thức với GT được duyệt độc lập; xử lý VLM request budget/
    truncation rồi khai báo variant mới, không ghi đè baseline diagnostic.
    - [x] VLM transport v1: byte budget, PNG/JPEG/resize có metadata, response cap
      và partial diagnostic/usage. Run Vintern mới đủ 5 trang không còn HTTP 413;
      ba lượt truncation vẫn bị từ chối publish. Baseline 195 file giữ nguyên hash.
    - [x] Thử giới hạn token và một candidate prompt dựa trên partial; kết quả
      lưu riêng. Detail/orientation để backlog, không mở thêm trong batch này.
      - [x] Token cap 512 → 1024, controls giữ nguyên, đủ 5 trang: coverage 2/5 → 3/5;
        textbook 41 stop ở 627 tokens, CER 13.99%. Hai trang vẫn length/lặp, hai
        output cũ giữ nguyên. Xem `docs/VINTERN_TOKEN_BUDGET.md`; default chưa đổi.
      - [x] Một candidate prompt literal, cap 1024, đủ 5 trang: coverage 3/5 → 4/5
        nhưng CER cùng 3 trang tăng 28.82% → 80.48%; không chọn làm mặc định.
        Xem `docs/VINTERN_PROMPT_EXPERIMENT.md`. Dừng thử Vintern trong batch này;
        detail/orientation để backlog, ưu tiên GT và báo cáo.
- [ ] So sánh Chandra, Vintern và PaddleOCR trên tập chữ viết tay.
- [ ] Thu thập correction của người dùng làm ground truth có kiểm duyệt.

**Definition of Done:** có báo cáo CER/WER tái lập được và danh sách lỗi ưu tiên.

## Tuần 6 - Hierarchy Builder

**Mục tiêu:** chuyển chuỗi block thành cây nội dung.

- [x] Phát hiện heading/cấp v1: engine level + prefix chương/bài/số mục có giới
  hạn, không dùng chữ HOA/numbered list thuần túy; heuristic có cảnh báo review.
- [x] Xây quan hệ tài liệu -> chương -> mục -> block, không tạo heading giả khi
  nhảy cấp; không có heading thì cây phẳng. Xem `docs/HIERARCHY_BUILDER.md`.
- [x] Node lưu block IDs trực tiếp, page range/order; detail truy đủ nguồn cả
  nhánh theo preview. Fingerprint/version giữ cây stale khỏi nguồn mới.
- [x] API build/read tree/node detail, idempotent/transactional, giữ dữ liệu phụ
  thuộc. Migration `202612090001` đã áp dụng; 396 backend tests qua, dry-run 3
  snapshot thật (gồm 2 tài liệu 12 trang), không ghi node vào tài liệu hiện có.
- [x] Tree viewer trong reader: mở/đóng nhánh, build/load/update, trạng thái
  missing/stale/error và cây phẳng; vẫn dùng được khi mở chi tiết block.
- [x] Click node cuộn/highlight nguồn PDF/ảnh, hiện lại loại block đang bị lọc;
  kiểm tra snapshot, không điều hướng theo cây cũ sau correction. 16 Playwright
  tests qua (4 case cây), lint/build qua; desktop/mobile đã xem screenshot.
- [x] Chỉnh title/parent qua biểu mẫu trong reader; level theo parent và chuyển
  cả nhánh, giữ node/block IDs, tính lại page range/order. Token/revision chống
  ghi đè, giữ draft khi conflict; source mới không tự xóa cây đã chỉnh.
  Migration `202612090002` đã áp dụng; 413 backend/19 Playwright tests, lint/build qua.
- [x] Xây metric hierarchy offline theo source anchors: heading/parent-edge/
  block-ancestor/order PRF, coverage/duplicate, type/depth/page range và exact
  structure; CLI hash input, từ chối khác snapshot/cycle/invalid tree.
  8 tests và fixture cố ý sai parent đã qua; chưa thay đánh giá GT thật độc lập.
  Xem `docs/HIERARCHY_EVALUATION.md`.

**Definition of Done:** tài liệu mẫu có cây điều hướng được và mọi node truy ngược
được về block/trang gốc.

## Tuần 7 - Interactive AI Workspace

**Mục tiêu:** thực hiện tác vụ AI trên node được chọn.

- [x] Chunking theo node và giữ source block IDs. Có phiên bản nguồn/cây,
  offset/citation và thẻ chuẩn bị nội dung trong reader; xem `docs/NODE_CHUNKING.md`.
- [x] Triển khai tóm tắt node: API/reader, trích nguồn, cache/lịch sử và export.
  Giữ contract v1; Groq smoke thật 200, quality review vẫn mở, xem bên dưới.
- [x] Dịch node sang Anh/Việt, giữ dẫn nguồn phủ toàn bộ input fragments;
  không cắt ngầm mục dài/quá 8 fragment. Chọn mục con khi vượt giới hạn.
- [x] Sinh 1–8 câu trắc nghiệm, bốn lựa chọn khác nhau, đáp án/giải thích có nguồn.
- [x] Sinh 1–8 câu tự luận với gợi ý đáp án/tiêu chí trong kết quả.
- [x] Giải thích nội dung và công thức có trong nguồn; giữ text/ký hiệu, không
  tự sửa công thức OCR không rõ hoặc thêm kiến thức ngoài phạm vi.
- [x] Flashcards 1–8 thẻ; mở mặt sau trong reader, chưa có lịch sử làm bài/SRS.
- [x] Mọi kết quả có quote/block/page và offset source; citation cũ không được
  dùng để điều hướng bản nguồn hiện tại. Mobile đóng drawer để về đúng nguồn.
- [x] Lưu generated feature/cache theo kind/options/model/source/tree; giữ
  history qua edit/rebuild, revalidate sau provider trước khi publish.
- [x] Xuất nguồn node hoặc kết quả/tóm tắt được chọn thành Markdown/JSON có
  provenance; stale token trả 409, bản lịch sử có cảnh báo nguồn cũ.
- [x] Smoke kỹ thuật provider thật: Groq trả 200 cho 6 tác vụ; lưu/cache/quote/
  history/export qua trên dữ liệu tổng hợp, không thay thế nghiệm thu tài liệu thật.
- [ ] **Quality gate model thật:** chưa nghiệm thu nội dung trên tài liệu OCR thật.
  Q-GROQ-001/002 đã cải thiện bằng prompt/schema grounded-v4, rubric và giới hạn
  enum; 5/5 ca Groq tổng hợp qua kỹ thuật. Q-GROUND-003 còn suy diễn nhân quả chưa
  được nguồn nêu trực tiếp; cần review độc lập/node thật, chưa đóng quality gate.
  Xem `docs/GROUNDED_LEARNING_VERIFICATION_20261210.md`.

Các mục đã tick là phần triển khai/kiểm chứng chức năng bằng provider fixture;
không đánh dấu gate model thật hoặc accuracy đã hoàn tất. Chi tiết:
`docs/NODE_LEARNING.md`, `docs/WEEK6_7_VERIFICATION.md`.

**Definition of Done:** chọn một node và chạy được ít nhất tóm tắt, câu hỏi và giải
thích với trích dẫn nguồn.

Luồng DoD đã qua browser/API fixture; sign-off model thật của tuần 7 vẫn giữ chờ
theo lựa chọn người dùng. Tuần 6 đã đóng phần chức năng/công cụ metric; benchmark
hierarchy thật và pilot OCR tuần 5 không được suy thành hoàn tất.

## Tuần 8 - Đánh giá, hoàn thiện và demo

**Mục tiêu:** tạo phiên bản có thể báo cáo và bảo vệ.

- [x] Chuẩn bị checkpoint Git và kịch bản nghiệm thu thực tế: `5399a1b`,
  5 file từ 4 trang nguồn thật, 28 ca kiểm thử, templates/evidence local.
  Pack ban đầu chỉ chuẩn bị/preflight; API thật giữ chờ.
  Xem `docs/REAL_DOCUMENT_ACCEPTANCE.md`.
- [x] Chạy nghiệm thu agent-assisted trên tài liệu thật, môi trường riêng:
  bổ sung native PDF 12 trang; PaddleOCR/MinerU thật, 21 PASS / 1 FAIL / 6 BLOCKED.
  Không có request generation. Xem `docs/REAL_DOCUMENT_ACCEPTANCE_RUN_20261210.md`.
- [x] Sửa và retest **D-RECOVERY-001 (Major)**: job ownership lock, startup/periodic
  recovery về failed/interrupted; browser retry 200 và PaddleOCR thật parsed.
  Snapshot giữ nguyên, không thu hồi nhầm worker sống; single-host, chưa là queue.
  Tích lũy 22 PASS / 6 BLOCKED API; xem `docs/JOB_RECOVERY_VERIFICATION_20261210.md`.

- [ ] Mở rộng benchmark hướng tới 500-1.000 trang.
- [ ] Hoàn thiện báo cáo CER/WER giữa ba engine chính.
- [ ] Báo cáo riêng cho chữ viết tay có Chandra.
- [ ] Đánh giá Hierarchy Builder.
- [ ] User testing cho viewer và AI workspace.
- [ ] Tối ưu latency, cache và xử lý job lỗi.
- [ ] Chuyển background task sang queue bền vững nếu triển khai production.
- [ ] Bảo mật CORS, upload, file access và API key.
- [ ] Docker/deployment.
- [ ] README kiến trúc và hướng dẫn sử dụng.
- [ ] Video demo, báo cáo và kịch bản thuyết trình.

**Definition of Done:** demo end-to-end, có benchmark và tài liệu chứng minh kết
quả theo đề cương.

## 6. Việc triển khai ngay tiếp theo

Rà soát ngày **04/12/2026**: MinerU, PaddleOCR và Vintern đã chạy CPU theo
xác nhận của người phát triển và chứng cứ smoke trong repo. Không cần cài lại
ba engine để bắt đầu batch tiếp theo. Vintern có model
tại `D:\EduScan\ai\models\vintern-1b-v3_5`, PaddleOCR cache tại
`D:\EduScan\be\storage\model_cache\paddleocr`. Kiểm tra cấu hình MinerU thực tế
bằng `mineru.config.get_config().model.base_dir` trả về
`C:\Users\ADMIN\.mineru\models`, thư mục có tồn tại và không phải junction ở
root. Chưa xác nhận bản model tương ứng trên D; không tự di chuyển hay tải lại.
Adapter hiện gọi CLI, không tự cấu hình model root.

### 6.1. Đối chiếu nền tảng đã hoàn thành

1. [x] Thiết lập Git monorepo và baseline commit an toàn.
2. [x] Chuẩn hóa `.env`, Python virtualenv và MinerU CLI.
3. [x] Chốt Page/Block/Span schema; xem `docs/DATA_CONTRACT.md` và `shared/contracts`.
4. [x] Viết fixture từ output MinerU thật; có tests cho adapter/normalizer.
5. [x] Viết MinerU normalizer thật cho Page/Block và bbox chuẩn hóa.
6. [x] Kiểm tra API page/block/span; xem `be/tests/test_span_contract.py`.
7. [x] Làm viewer preview và layout overlay bản tối thiểu.

### 6.2. Thứ tự ưu tiên sau khi có ba engine CPU

Rà soát **09/12/2026**: mốc smoke CPU và checklist chức năng viewer tuần 4 đã đạt.
Tuần 5 đã có scoring policy v1, GT v7 tám trang smoke và diagnostic trên GT v2
năm trang. Batch tuần 6–7 đã có metric cây và đủ tác vụ AI/source/history/export;
**Cập nhật 10/12: Groq smoke kỹ thuật đã qua, quality nội dung vẫn chờ review**.
OpenAI 429 trước đó không được gọi lại. Hoàn thiện GT/metric 12 trang còn lại
và review độc lập tiếp tục song song trước benchmark chính thức. Academicpaper
18 và slide 35 đã bổ sung từng
phần, vẫn pending do chữ nhỏ/mốc ngày nhòe. Đã có metric bảng prototype và reference
textbook 45 và header exam 1, cả bốn engine đã inference trên scope này; ba
engine có điểm bảng, Vintern chưa có output bảng hợp lệ. Chandra là Q4 CPU.
Textbook 43 đã chạy bốn engine và rescore saved raw bằng serialization mới:
MinerU/PaddleOCR có điểm, Vintern đọc được Markdown nhưng vùng ghép còn mơ hồ,
Chandra Q4 truncated. Chưa có metric nội dung dấu vẽ; vẫn 8 smoke/12 chưa sẵn sàng.
Phần benchmark còn duyệt vùng Vintern, GT/metric công thức và review độc lập; không coi
hai bảng là benchmark chính thức hoặc tiếp tục tuning model không giới hạn.
Đã thử thêm một prompt literal nhưng regression; giữ prompt cũ và dừng mở thêm
thí nghiệm Vintern trong batch này. Danh sách từng trang và thứ tự xử lý xem
`docs/WEEK5_GT_WORKLIST.md`.
Token cap 1024 đã giúp thêm một trang, chưa sửa được hai lượt lặp. VLM
payload budget và partial diagnostics v1 đã triển khai, xem `docs/VISION_TRANSPORT.md`.

1. [x] **Hoàn thiện viewer tuần 4.**
   - [x] Kiểm chứng overlay PDF zoom/resize/rotation/CropBox/DPR 2 bằng pixel marker;
     xem `docs/VIEWER_VERIFICATION.md`. Chưa thay user testing trên tài liệu thật.
   - [x] Overlay cho image input, kiểm chứng PNG và JPEG EXIF xoay.
   - [x] Danh sách block theo trang đang xem, gồm cả block không có bbox; hiển thị
     `needs_review` và lý do từ backend, nhất là output Vintern thiếu geometry.
   - [x] Bộ lọc block type và span overlay debug, kiểm chứng PDF/PNG qua browser.
   - [x] Chỉ mount overlay gần viewport; có test điều hướng/unmount block và span.
   - [x] Sửa text/block type với persistence, raw/corrected riêng và revision conflict;
     có test API client/upload và UI → proxy → backend/SQLite thật.
2. [ ] **Các việc vận hành CPU còn lại.** Không chặn viewer.
   - [x] Catalog VLM probe endpoint/model ID với timeout và thông báo lỗi an toàn.
   - [x] Auto `handwritten`/`mixed`: Chandra unavailable → Vintern nếu sẵn sàng;
     không tự thay lựa chọn engine thủ công.
   - [x] Giới hạn một background job CPU mặc định bằng OS file lock giữa processes.
   - [x] Thêm lệnh `python -m app.commands.engine_status` và hướng dẫn vận hành.
   - [ ] Xác nhận đường dẫn bản model MinerU trên D so với config hiện trỏ C.
   - [x] Vintern model thật đã qua smoke chữ in và bốn ảnh dòng viết tay ngày
     05/12, gồm auto routing, persistence và manual reprocess; xem
     `docs/HANDWRITING_SMOKE.md`. Service tạm đã dừng; cần khởi động khi sử dụng.
   Gate dùng fallback người dùng đã chọn; chưa tự chọn Vintern theo chất lượng.
3. [ ] **Hoàn thiện pilot để đo chất lượng ở tuần 5.** (song song, không chặn cây v1)
   - [x] Manifest/GT, validation/hash, CER/WER harness, báo cáo coverage/common
     cohort/category và runner tuần tự cho ba engine/PaddleOCR deskew off/on.
   - [x] Dataset tổng hợp ba trang tiếng Việt để smoke, không xem là pilot thật.
   - [x] Chọn/nhập 20 trang tiếng Việt MDPBench: sách giáo khoa, bài báo, đề thi,
     slide; giữ input gốc và PDF wrapper chung cho ba engine. Audit đủ 20 trang qua.
   - [ ] Kiểm duyệt GT nguồn, bổ sung PDF số native/viết tay nếu cần và chạy ba
     engine trên cùng đầu vào được hỗ trợ. Tập hiện tại chưa có chữ viết tay riêng.
     Review v2 ngày 07/12 đã chốt reading order sơ đồ, có 5 trang text smoke và
     policy/GT lock; 15 trang vẫn cần metric structured hoặc bổ sung reference.
     Chưa có gold set 20 trang được duyệt độc lập. Xem `docs/OCR_SCORING_PROTOCOL.md`.
   - [ ] Báo cáo pilot và hiệu chỉnh chất lượng. MinerU hiện chỉ hỗ trợ PDF/DOCX;
     muốn so ba engine phải dùng PDF, không tự coi PNG là input MinerU hỗ trợ.
   - [x] Diagnostic 5 trang GT v2 qua 20 trials, rescore khớp; common cohort chỉ
     2 trang vì Vintern 3 lỗi. Chưa dùng để hiệu chỉnh gate hoặc bật deskew mặc định.
   Harness ghi adapter/wall time, errors/timeout/truncation, config và revision
   khi engine cung cấp; chưa tách model-load khỏi inference hoặc đo peak RAM.
4. [ ] **Hiệu chỉnh quality gate và deskew bằng pilot.** V1 đã có kiểm tra trang/text mất,
   confidence PaddleOCR, `needs_review`/lý do và fallback hữu hạn; xem
   `docs/QUALITY_GATE.md`. Cần đo lỗi nhận nhầm/bỏ sót trên pilot để chốt ngưỡng,
   bổ sung kiểm tra lỗi tiếng Việt và so sánh chất lượng có ground truth. Không
   dùng confidence các engine như cùng một thang chất lượng, không tạo điểm/bbox giả.
   Đo PaddleOCR deskew off/on trước khi quyết định bật mặc định. Vietnamese
   post-correction tiếp tục ở tuần 5 sau khi có baseline và dữ liệu sửa tách riêng.
5. [x] **Hierarchy Builder v1 và công cụ metric tuần 6.** Backend dựng/lưu cây,
   API/source binding, tree viewer, sửa parent/level/title và metric offline đã có.
   Xem `docs/HIERARCHY_EVALUATION.md`; chưa có kết luận accuracy trên GT thật.
   Với OCR chưa có heading/cấp đáng tin cậy, dùng quy tắc có giới hạn hoặc giữ
   cây phẳng kèm cảnh báo. Xem `docs/HIERARCHY_BUILDER.md`.
6. [ ] **AI workspace tuần 7 — chức năng đã xong, quality model thật chờ.** Chunking,
   summary/dịch/trắc nghiệm/tự luận/giải thích/flashcards, source/history và export
   đã triển khai/test. Groq smoke thật 6 tác vụ trả 200; cần siết độ bám nguồn và
   rubric rồi review tài liệu thật. OpenAI vẫn chờ, không gọi lại. Xem
   `docs/GROQ_API_VERIFICATION_20261210.md`.

Chandra Q4 đã có model thật; pilot viết tay và tiền xử lý ảnh còn thiếu ở tuần 3.
Ưu tiên tiền xử lý theo lỗi đo được trên pilot; mọi phép deskew/perspective phải
ánh xạ bbox về tài liệu gốc. Cần kiểm chứng Chandra trên viết tay để đóng nhánh
này; các lần smoke chữ in/bảng không thay thế phép đo đó.
Durable queue, cancellation và recovery sau restart cần làm trước khi triển khai
production; với demo CPU cần ưu tiên giới hạn concurrency và quan sát job lỗi.

## 7. Quy tắc cập nhật checklist

- Chỉ đánh dấu hoàn thành khi đạt Definition of Done hoặc có test/chứng cứ chạy.
- Hạng mục đang làm vẫn giữ `- [ ]` và thêm hậu tố `(đang làm)`.
- Nếu thay đổi phạm vi, ghi quyết định vào mục 2 trước khi sửa timeline.
- Mỗi tuần ghi thêm một đoạn ngắn: đã làm, chưa làm, blocker và việc tuần sau.
- Không đưa khóa bí mật, thông tin cá nhân hoặc tài liệu benchmark có bản quyền vào
  repository công khai.

## 8. Nhật ký tiến độ

### Tuần hiện tại

- Bám nguồn ngày 10/12/2026: tự luận/giải thích dùng grounded-v4, draft JSON riêng
  bắt buộc đáp án/rubric/giới hạn enum, ghép về answer v1; không sửa OCR/schema DB.
  Cache revision chỉ hai task, bản cũ đọc/export/mở nguồn được; Reader cho tạo mới
  khi yêu cầu thay đổi mà không tự gọi API. 508 backend/39 browser tests, lint/typecheck/build
  qua; 5/5 ca Groq bản cuối kỹ thuật PASS. Batch gồm cả lần format reject/429 được
  giữ lại; Q-GROUND-003 về suy diễn vẫn mở, chưa nghiệm thu nội dung trên tài liệu
  thật. Xem `docs/GROUNDED_LEARNING_VERIFICATION_20261210.md`.

- Groq ngày 10/12/2026: người dùng thêm key và cho kiểm thử; phát hiện tên model
  OpenAI cũ trong hai khai báo local, đồng bộ sang `openai/gpt-oss-120b`. GET models
  200, sáu POST Responses thật 200 trên nội dung tổng hợp 404 ký tự; cache, quote,
  lưu/reload, exports và history stale qua. Không sửa source, dependency hoặc DB
  người dùng, không gọi OpenAI. Quality Q-GROQ-001/002 còn mở; U21–U26 tài liệu
  thật chờ review, chưa biến smoke tổng hợp thành nghiệm thu. Xem báo cáo Groq.

- Recovery ngày 10/12/2026: đóng D-RECOVERY-001 bằng job lock từ trước CPU wait,
  startup/periodic sweep, dispatch grace và terminal/duplicate guard. Retest run 02
  trên clone giữ nguyên bằng chứng run 01: API process thứ hai không fail nhầm job
  sống; ngắt worker, recovery interrupted, restart/retry UI 200 và PaddleOCR thật
  parsed 39 block. 493 backend tests, 38 browser tests, lint/typecheck/build qua; không đổi
  schema/API/dependencies. API thật vẫn chờ, 0 generation requests. Chưa đóng GT,
  user sign-off hoặc queue production; xem `docs/JOB_RECOVERY_VERIFICATION_20261210.md`.

- Nghiệm thu thật ngày 10/12/2026, sau bước chuẩn bị: sáu input UAT copy, gồm
  native PDF 12 trang tìm thấy trong storage local; không sửa nguồn/DB người dùng.
  PaddleOCR và MinerU chạy thật; 21 PASS, 1 FAIL Major, 6 BLOCKED API theo yêu cầu.
  Reader/Inspector/correction/tree/export/chunks đã qua các ca trong scope;
  restart làm job kẹt (D-RECOVERY-001), snapshot OCR cũ còn nguyên. Chưa chấp nhận
  tổng thể hoặc đóng tuần 8; ưu tiên recovery rồi retest, GT/user review vẫn chờ.
  Xem `docs/REAL_DOCUMENT_ACCEPTANCE_RUN_20261210.md` và CSV kết quả kèm theo.

- Ngày 10/12/2026: chốt checkpoint `5399a1b` cho UI và tuần 6–7, không push.
  Chuẩn bị pack MDPBench real-page offline, kiểm hash/profile và nguồn không đổi;
  không gọi OCR/model hoặc ghi DB. 28 ca bắt đầu ở 21 NOT_RUN/7 BLOCKED;
  R06 native PDF còn thiếu, gate AI thật giữ chờ theo người dùng. Đây chưa phải
  user testing đã PASS hoặc hoàn tất tuần 8. Xem `docs/REAL_DOCUMENT_ACCEPTANCE.md`.

- Batch hoàn thiện tuần 6–7 ngày 09/12/2026: metric hierarchy source-anchored có
  CLI/fixture/tests; thêm năm tác vụ học theo node, lưu/cache/history, source
  validation và Markdown/JSON export cho nguồn/kết quả/summary. Giữ pipeline OCR,
  không thêm dependency hoặc migration; dùng DB/provider fixture riêng. Browser
  regression38/38, lint/typecheck/build Webpack qua. Xem
  `docs/WEEK6_7_VERIFICATION.md`. Lượt API thật 404 ký tự vẫn 429, không lưu; người
  dùng chọn giữ gate thật chờ. Không coi tuần 5 GT hoặc quality AI đã nghiệm thu.

- Kiểm tra khóa tóm tắt ngày 09/12/2026: nhận `OPENAI_API_KEY` có sẵn cho endpoint
  OpenAI chính thức, bật local và chọn `gpt-4.1-mini`. GET models 200/có model;
  một lượt tóm tắt đoạn tổng hợp 404 ký tự trả HTTP 429, không lưu kết quả, không
  retry. Chưa đóng smoke thật; 25 test tóm tắt qua, xem `docs/NODE_SUMMARIES.md`.

- Batch tóm tắt node ngày 09/12/2026: thêm OpenAI Responses adapter opt-in, kiểm tra
  quote nguyên văn/block scope, cache và lịch sử bất biến, kiểm tra lại token sau
  lượt gọi, khóa chống lượt trùng cùng máy, reader có nút tóm tắt và nguồn.
  452 backend/26 Playwright tests, lint/build qua; 4 browser case mới dùng provider giả lập.
  Chưa cấu hình model/key, chưa gọi API trả phí hoặc đánh giá chất lượng tóm tắt.
  Xem `docs/NODE_SUMMARIES.md`; smoke thật còn mở trước khi đóng mục tuần 7.

- Batch nội dung node ngày 09/12/2026: chia theo mục, giữ chữ/offset và block/trang
  nguồn, cache theo source/tree version, giữ snapshot cũ sau sửa/rebuild cây.
  Reader có chuẩn bị nội dung và điều hướng citation; chưa gọi model sinh nội dung.
  428 backend/22 Playwright tests, lint/build qua; dry-run 3 snapshot thật đủ chữ.
  Xem `docs/NODE_CHUNKING.md`. Tiếp theo nối tóm tắt theo node có dẫn nguồn.

- Batch token budget ngày 09/12/2026: plan khai báo trước, chỉ đổi cap 512 → 1024
  trên đủ 5 trang; mã app/evaluation, config/package và encoded input đều khớp.
  Coverage 2/5 → 3/5; textbook 41 hoàn tất ở 627 tokens (CER 13.99%, WER 32.39%).
  Hai trang còn lại lặp tăng và vẫn length; hai output cũ giống hệt. Common cohort
  2 trang có cùng điểm. Paired rescore khớp; 250 file baseline không đổi; service
  tạm đã dừng, default/.env/database không đổi. Xem `docs/VINTERN_TOKEN_BUDGET.md`.

- Batch VLM transport ngày 07/12/2026: thêm budget ảnh/body/response, giữ PNG khi
  vừa, JPEG trước resize, metadata frame và partial response/usage hữu hạn; vẫn
  reject output bị cắt. 211 backend tests qua. Run Vintern riêng 5 trang/512 tokens:
  2 completed, 3 truncated, 0 HTTP 413; ảnh lỗi cũ giữ resolution, JPEG 5.70 MB.
  Partial chỉ ra sinh lặp/giải thích ở hai trang. Rescore khớp, GT lock hợp lệ,
  baseline 195 file không đổi, service tạm đã dừng. Xem `docs/VISION_TRANSPORT.md`.

- Batch diagnostic tuần 5 ngày 07/12/2026: chạy đủ MinerU, PaddleOCR off/on và
  Vintern trên 5 trang khóa, 20 trials/17 completed. Vintern hai truncated và một
  HTTP 413, chấm được 2/5 trang. Deskew bỏ qua cả 5 trang nên transcript off/on
  giống nhau. Rescore metrics/coverage/cohort khớp; hash 20 input copies/GT/policy
  hợp lệ; service tạm đã dừng, không sửa database/.env/tài liệu người dùng.
  Xem `docs/DIAGNOSTIC_VI5_V2.md`. Ưu tiên tiếp: VLM payload budget và quan sát
  truncation, sau đó hoàn thiện GT/metric 15 trang trước pilot chính thức.

- Batch mở tuần 5 ngày 07/12/2026: chốt scoring policy v1, đọc lại ba trang sơ đồ,
  GT review v2 tăng text smoke 2 → 5; thêm freeze/verify GT lock cho validate/run/
  score. Full20 và text5 đã khóa, formal pilot vẫn false. 50 tests evaluation/
  review/protocol qua; input gốc/v1 giữ nguyên. Chưa chạy model/hiệu chỉnh gate
  trong batch này. Tiếp theo diagnostic 5 trang và hoàn thiện GT/metric 15 trang.

- Đóng checklist chức năng tuần 4 ngày 07/12/2026: overlay theo viewport, sửa/lưu/
  khôi phục text và loại block, source/revision conflict, PATCH proxy và tests
  upload/API client đã hoàn tất. 12 frontend tests, 190 backend tests, lint và
  production build qua. Schema correction đã xác thực và ở head `202612070001`.
  Lỗi helper test bị import đã sửa, fixture tạo nhầm đã dọn và có regression
  ngăn tái diễn. Xem `docs/VIEWER_VERIFICATION.md`, `docs/BLOCK_CORRECTIONS.md`.
  Việc tiếp theo: tuần 5 — chốt GT/quy ước bảng/công thức rồi benchmark ba engine.

- Batch bộ lọc/span ngày 07/12/2026: lọc loại block đồng bộ overlay/danh sách/
  mục lục, bỏ selection khi ẩn loại; span debug có bbox riêng và giữ text của
  span thiếu geometry trong panel. Bảy browser tests và production build qua;
  xem `docs/VIEWER_VERIFICATION.md`. Tiếp theo: tối ưu overlay theo viewport,
  rồi sửa text/block type có persistence và test upload/API client.

- Batch viewer ngày 07/12/2026: overlay ảnh/PDF dùng chung geometry validation;
  danh sách block theo trang, review reasons và điều hướng block thiếu bbox đã có.
  Sửa đồng bộ trang sau scroll/zoom/resize; PDF rotation/CropBox/DPR 2 và PNG/EXIF
  qua 5 browser tests, lint và production build qua. Mẫu kiểm thử tổng hợp dùng
  API mock, không gọi model/DB. Xem `docs/VIEWER_VERIFICATION.md`. Tiếp theo là
  lọc block type, span debug, tối ưu overlay và sửa text/block type có persistence;
  chưa đóng toàn bộ tuần 4.

- Batch viết tay ngày 05/12/2026: bốn ảnh dòng thật từ ví dụ công khai UIT-HWDB
  qua HTTP upload `auto + handwritten/mixed`, Chandra unavailable → Vintern CPU
  thật, 1 page/1 block/1 span mỗi ảnh. Preview/artifact/history/delete đều qua;
  một lượt manual reprocess không upload lại cũng qua. Có lỗi từ/hoàn thiện text,
  chưa benchmark accuracy và chưa có handwriting detector. API/DB/storage riêng,
  service tạm đã dừng, `.env` và dữ liệu người dùng không đổi. Xem
  `docs/HANDWRITING_SMOKE.md`; mốc vận hành CPU đủ để chuyển viewer tuần 4,
  không đánh dấu Chandra/preprocessing/queue đã hoàn tất.

- Batch GT review ngày 05/12/2026: xem riêng 20 ảnh, visual triage theo phạm vi
  whole-page text. Bốn trang có correction/bổ sung nhãn được ghi version mới,
  giữ upstream input/GT/hash bất biến. Chỉ hai trang vào text smoke; 10 trang cần
  metric bảng/công thức, 3 cần quy ước sơ đồ, 5 cần hoàn thiện reference. Metadata
  report giữ trạng thái GT, không tự gắn human verified. **185 backend tests qua**.
  Chưa chạy benchmark/hiệu chỉnh gate; xem `docs/GROUND_TRUTH_REVIEW.md`.

- Batch MDPBench ngày 05/12/2026: nhập 20 trang tiếng Việt từ revision
  `252df132fe1b418dbd5830515ef4b5a06fa7164f`, 5 trang/nhóm textbook, academicpaper,
  exampaper, slide; 10 bản số + 10 ảnh chụp, không lặp source page. Có GT nguồn,
  provenance/hash, manifest ảnh/PDF, review index/contact sheet và audit đủ 20 PDF
  lossless không text layer. **176 backend tests qua**. Bbox photo giữ null, 10 trang
  có markup và 3 photo xoay nội dung khoảng 90° cần phân biệt với deskew. GT chưa
  duyệt độc lập; chưa chạy model hay hiệu chỉnh gate trên tập này.

- Batch evaluation ngày 05/12/2026: thêm `ai/evaluation`, manifest/GT text + bbox/type
  theo trang, CER/WER exact theo Unicode NFC/whitespace, micro-average, coverage,
  common cohort và category; runner subprocess tuần tự dùng CPU slot, artifact
  riêng, không nối DB ứng dụng/fallback hoặc loại gate-reject khỏi điểm. Có CLI
  validate/run/score/make-synthetic và template `ai/datasets/pilot.example.json`.
  Chưa có 20–50 trang pilot thật đã duyệt; dataset synthetic chỉ kiểm chứng công cụ.
  **166 backend tests qua**. Adapter thật: 11/12 trial completed trên ba trang
  synthetic; MinerU/PNG unsupported đúng capability. Hai PDF đủ ba engine và
  PaddleOCR deskew off/on; rescore từ saved predictions cho metrics giống hệt.
  Service Vintern CPU tạm đã dừng, không sửa `.env` hoặc DB người dùng. Xem
  `docs/OCR_EVALUATION.md` và báo cáo tại `ai/evaluation_runs/synthetic-20261205`.

- Batch deskew tuần 3 ngày 04/12/2026: PaddleOCR có tiền xử lý nghiêng nhỏ opt-in,
  giữ nguồn + ảnh đã chỉnh, lưu inverse affine và normalize bbox về nguồn; geometry
  không hợp lệ giữ null/review. **135 backend tests qua**. Smoke PaddleOCR CPU thật
  với tiếng Việt nghiêng +3° sửa −3°: ảnh 1 trang/3 block/3 span, PDF 2 trang/6
  block/6 span; upload, preview, bbox, artifacts và delete qua trên DB/storage riêng.
  Chưa benchmark CER/WER, browser QA, perspective/contrast/denoise hoặc Chandra thật.

- Batch quality gate tuần 3 ngày 04/12/2026: triển khai `quality-v1`, lưu report
  theo output/attempt/published snapshot, review reasons qua block/preview API.
  Reject kích hoạt fallback đã chọn, tối đa hai engine; giữ snapshot cũ khi lỗi.
  Preview giữ quyết định cũ khi đổi ngưỡng; renormalize chặn output đã bị reject.
  Chưa có pilot để hiệu chỉnh ngưỡng hoặc chứng minh cải thiện CER/WER; không chạy
  model thật hay reprocess tài liệu người dùng trong batch này.
  Regression **114 backend tests qua**; shared contract không đổi, không cần migration.

- Rà soát 04/12/2026: cập nhật mục 6 theo mã nguồn và chứng cứ CPU hiện có;
  Span/schema/API/fixture đã hoàn thành. MinerU, PaddleOCR, Vintern đã có smoke
  model thật; Chandra chỉ mới có adapter/HTTP fixture. Chưa có pilot CER/WER,
  quality gate, hierarchy service/API hay AI workspace. Kiểm tra health Vintern
  tại `127.0.0.1:8012` trong lần rà soát này chưa nhận phản hồi; cần khởi động
  service trước khi dùng, không đồng nghĩa model chưa cài. Không chạy lại model
  nặng hoặc reprocess tài liệu người dùng trong lần rà soát.

- Batch tuần 3 ngày 04/12/2026: thêm readiness VLM qua `/models`, `routing-v3`
  tự chuyển Chandra unavailable sang Vintern ready, giữ manual selection và fallback
  hữu hạn hiện có. Thêm OS file lock cho background jobs CPU giữa nhiều API process,
  chờ trước khi mở DB; mặc định một job. Có lệnh diagnostics không inference/tải model.
  Cấu hình thực tế MinerU đang trỏ C, PaddleOCR/Vintern trỏ D. Vintern service hiện
  chưa phản hồi; Chandra chưa cấu hình endpoint. Chưa đóng quality gate, pilot,
  durable queue, preprocessing hoặc kiểm chứng model thật Chandra.
  Regression: **98 backend tests qua**; kiểm tra diff không có lỗi whitespace.
  Bộ test dùng SQLite/storage tạm; cần chạy ngoài sandbox Windows vì asyncio
  bị chặn socket nội bộ trong sandbox. Không sửa tài liệu hoặc database người dùng.

Các ghi chép bên dưới là lịch sử từng batch; trạng thái hiện hành xem mục 3–6.

- File Profiler v1: pypdf/Pillow đo trang, CropBox, rotation, text và image count; bỏ tỷ lệ giả định, giữ handwriting unknown. Router dùng bằng chứng đo, scan/ảnh chờ PaddleOCR, PDF hỗn hợp giữ MinerU. 40 backend tests đạt; hai PDF thật đo 17 và 12 trang, text ratio 1.0. Không tự cập nhật hồ sơ tài liệu cũ.

- Data contract v1: `docs/DATA_CONTRACT.md`; model/API Span và migration `202611260001` đã áp dụng. Span giữ nội dung, thứ tự, tham chiếu OCR output; geometry thiếu giữ null. Fixture tổng hợp tiếng Việt và test normalize lặp, cascade, API filters, migration lên/xuống đạt. Tài liệu cũ chưa backfill; text layer, version capture và rotation transforms vẫn đang chờ.

- Reader thumbnail panel: thay nút trước/sau bằng nút “Các trang”, ảnh thu nhỏ PDF tải gần viewport, chọn thumbnail cuộn tới trang; panel đóng/mở và đánh dấu trang hiện tại. Browser QA xác nhận mở, chọn trang 3 và đóng; console không có lỗi.

- Batch 2026-11-26: chốt luồng Library/upload/Workspace/retry/delete; 23 backend tests và frontend lint/build đạt. Sửa normalize lặp giữ Page/Block IDs, kiểm tra bbox hữu hạn 0–1, preview thêm parse_run_id và heading_level. Reader cuộn đến đúng block nguồn và chỉ bắt đầu render canvas gần viewport. Browser QA xác nhận heading trang 2 được highlight và đưa vào vùng nhìn; console không có lỗi.
- Chưa hoàn tất: Span model/API, PDF text layer, giải phóng canvas xa viewport, benchmark rotation/CropBox và kiểm thử upload end-to-end với MinerU thật trong lần chốt này.

- UX update 2026-11-25: Library là danh sách chính có tìm kiếm/lọc, upload thu gọn và kéo thả; upload lưu thành công mở thẳng Document Workspace. Workspace đọc file gốc khi đang phân tích hoặc lỗi, polling mở mục lục khi sẵn sàng; thêm retry API có kiểm tra trạng thái và giữ file gốc.

- Đã làm:
  - Khảo sát lại cấu trúc và trạng thái dự án.
  - Đọc và đối chiếu đề cương chính thức với roadmap cũ.
  - Chốt vai trò Chandra cho nhánh chữ viết tay.
  - Đổi tên sản phẩm và repository thành Scanofy.
  - Khởi tạo Git monorepo, bảo toàn lịch sử frontend và tạo baseline commit.
  - Chuẩn hóa ba thư mục chính của monorepo thành `fe`, `be`, `ai`.
  - Chốt Python 3.11, dependency backend và Node.js tối thiểu.
  - Thống nhất cấu hình backend tại `be/.env`; xác nhận migration Neon ở head.
  - Thêm backend tests, upload cleanup và script kiểm tra toàn dự án.
  - Chạy thành công backend tests, frontend lint và production build.
  - Cập nhật adapter cho MinerU 4.2.3 và xác minh PDF thật đi đến `parsed`.
  - Chốt `SCANOFY_DESIGN.md` theo hướng Calm Intelligence, lấy cảm hứng có chọn lọc từ Heptabase.
  - Xây design tokens, app shell và refactor màn Library thành các component dùng chung.
  - Kiểm tra trực quan Library ở desktop 1440×900 và mobile 390×844.
  - Chuẩn hóa output MinerU 4 thành Page/Block, giữ bbox `normalized_0_1` và nội dung span.
  - Thêm API phục vụ file gốc và preview; thêm proxy cùng origin ở frontend.
  - Xây Document Reader với PDF gốc, bản đồ layout, chọn block và chuyển trang.
  - Kiểm tra Reader với PDF thật gồm 12 trang và 128 block ở desktop/mobile.
  - Nâng Reader lên PDF.js canvas với overlay block trực tiếp và zoom/fit-width.
  - Thay panel block map bằng mục lục heading và chi tiết nguồn đang chọn.
  - Đồng bộ mục lục, trang PDF và block selection; giữ layout diagnostics trong disclosure.
  - Chuyển PDF viewer sang cuộn liên tục toàn bộ trang, tự cập nhật trang đang đọc và bỏ native hover title trên block.
- Đang làm:
  - Chốt data contract Span và phép biến đổi bbox theo rotation/CropBox.
- Blocker:
  - Chưa có text-layer/Span chuẩn để đồng bộ highlight trực tiếp trên PDF canvas.
  - `npm audit` phát hiện Next.js 16.2.9 có advisory nghiêm trọng; cần nâng framework ở batch bảo trì riêng.
- Tiếp theo:
  - Bổ sung Span schema/text layer và nâng Next.js lên bản vá an toàn sau khi chạy regression.
