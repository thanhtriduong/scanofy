# Hướng dẫn đọc code Scanofy cho người mới

Tài liệu này giải thích dự án theo thứ tự "một tài liệu đi qua hệ thống thế nào", rồi mới đến từng thư mục và từng
script. Không cần đọc hết một lần: đọc mục 1–2 để có bức tranh, rồi tra mục 3–7 khi cần.

---

## 1. Bức tranh lớn: ba phần của dự án

```text
┌──────────────────────┐   HTTP (JSON)   ┌──────────────────────────┐   gọi engine   ┌───────────────────┐
│  fe/  (giao diện)    │ ──────────────► │  be/  (máy chủ FastAPI)  │ ─────────────► │ MinerU, PaddleOCR │
│  Next.js + React     │ ◄────────────── │  xử lý, lưu DB, dựng cây │ ◄───────────── │ (Vintern, Chandra)│
└──────────────────────┘                 └──────────────────────────┘                └───────────────────┘
                                                     ▲
                                                     │ mô hình đã huấn luyện (file .txt LightGBM)
                                         ┌──────────────────────────┐
                                         │  ai/  (nghiên cứu)       │
                                         │  đánh giá OCR, huấn luyện │
                                         │  mô hình cấp heading     │
                                         └──────────────────────────┘
```

| Thư mục | Vai trò | Ngôn ngữ |
|---|---|---|
| `fe/` | Trang web người dùng thấy: tải file, xem trang, cây mục lục, AI theo mục | TypeScript (Next.js, React) |
| `be/` | Máy chủ: nhận file, chọn engine OCR, chuẩn hóa kết quả, dựng cây, tác vụ AI, lưu cơ sở dữ liệu | Python (FastAPI, SQLAlchemy) |
| `ai/` | Phần nghiên cứu, **không chạy trong ứng dụng**: đo chất lượng OCR, huấn luyện LightGBM v1/v2 | Python |
| `shared/contracts/` | "Hợp đồng" dữ liệu chung: hình dạng JSON của tài liệu đã chuẩn hóa | JSON Schema |
| `scripts/` | Lệnh tiện ích: kiểm tra toàn bộ, khởi động model, chạy pilot | PowerShell, Python |
| `docs/` | Ghi chép thiết kế, kế hoạch, kết quả | Markdown |
| `design-system/` | Thiết kế giao diện, prototype, ảnh minh chứng | HTML, CSS |
| `outputs/` | Sản phẩm sinh ra: báo cáo Word, hình vẽ (không phải code ứng dụng) | — |

Quy ước quan trọng: `be/` là thứ **chạy thật**; `ai/` là nơi **thử nghiệm và đo**. Một mô hình từ `ai/` chỉ vào ứng dụng
khi được chép sang `be/app/ml/` và có code dùng nó (`be/app/services/heading_model.py`).

---

## 2. Một tài liệu đi qua hệ thống như thế nào

Đây là phần nên hiểu kỹ nhất. Mỗi bước ghi tên file làm việc đó.

```text
 Người dùng chọn file PDF/ảnh
        │
 (1) fe/components/library/upload-panel.tsx ── gọi uploadDocument() trong fe/lib/api.ts
        │   POST /api/v1/documents/upload
        ▼
 (2) be/app/api/v1/documents.py  upload()      ── lưu file vào be/storage, tạo bản ghi Document + DocumentJob
        │   giao việc chạy nền: run_document_processing(...)
        ▼
 (3) be/app/services/document_processing.py    ── "nhạc trưởng" của cả quy trình
        │
        ├─ (3a) file_profiler.py   đo file: loại file, tỉ lệ trang có lớp chữ, độ "giống scan"
        ├─ (3b) router.py          từ số đo chọn engine: PDF có chữ → MinerU; ảnh/scan → MinerU, dự phòng PaddleOCR
        ├─ (3c) engine_orchestrator.py + ocr_engines/*_adapter.py   gọi engine, nhận kết quả thô
        ├─ (3d) normalizer.py (+ paddleocr_normalizer.py, vision_normalizer.py)
        │        đổi kết quả mỗi engine về MỘT dạng chung: Page → Block → Span (khớp shared/contracts)
        ├─ (3e) quality_gate.py    kiểm tra bằng chứng (trang trống, mất dấu...) → nếu kém, thử engine dự phòng
        └─ (3f) lưu Page/Block/Span vào DB (be/app/models/*)
        ▼
 (4) Người dùng mở tài liệu: fe/app/documents/[id]/page.tsx → components/reader/*
        │   GET /preview (trang + block), GET /tree
        ▼
 (5) be/app/services/hierarchy.py  dựng cây mục lục
        │   luật nhận "Chương/Bài/1./a)" trước; heading không có tiền tố → heading_model.py (LightGBM v1) đoán cấp;
        │   ngăn xếp (stack) gắn mỗi mục vào cha gần nhất
        ▼
 (6) Người dùng chọn một mục trong cây → tác vụ AI
        ├─ node_chunks.py    chia nội dung mục thành đoạn, giữ vị trí nguồn chính xác
        ├─ node_summary.py   tóm tắt;  node_learning.py  flashcard/quiz;  /ask (node_answer.py) hỏi đáp
        ├─ selection_ai.py   AI trên đúng các block người dùng bôi chọn
        └─ text_generation.py   nơi duy nhất gọi API mô hình ngôn ngữ; kết quả phải trích được câu nguồn mới hiển thị
```

Trạng thái tài liệu đi qua các giá trị: `processing` → `normalizing` → `parsed` (thành công), hoặc `failed` /
`awaiting_ocr`. Nếu máy chủ tắt giữa chừng, `job_recovery.py` đánh dấu job bị bỏ dở để người dùng bấm thử lại.

---

## 3. Backend `be/` từng phần

### 3.1 Khởi động và cấu hình
| File | Làm gì |
|---|---|
| `app/main.py` | Tạo ứng dụng FastAPI, gắn router API, chạy vòng phục hồi job bị bỏ dở |
| `app/core/config.py` | Đọc cấu hình từ biến môi trường / `.env` (DATABASE_URL, timeout engine, khóa API...) |
| `app/db/session.py`, `base.py` | Kết nối cơ sở dữ liệu (SQLite khi chạy thử, Postgres khi triển khai) |
| `alembic/versions/*` | Các bước nâng cấp cấu trúc bảng; chạy `alembic upgrade head` sau khi kéo code mới |

### 3.2 API — `app/api/v1/` (cửa vào từ frontend)
| File | Đường dẫn chính |
|---|---|
| `documents.py` | `/upload`, danh sách, `/preview`, `/status`, `/retry`, `/reprocess`, sửa block, `/engines` |
| `document_tree.py` | `/tree`, `/tree/build`, sửa tên hoặc đổi cha của một mục |
| `node_chunks.py` | chia đoạn cho một mục |
| `node_summary.py` | tóm tắt một mục |
| `node_learning.py` | flashcard/quiz, thẻ ôn tập, xuất Markdown/JSON |
| `node_answer.py` | hỏi đáp về một mục |
| `selection_ai.py` | AI trên vùng chọn |
| `router.py` | gom tất cả vào `/api/v1` |

API chỉ nhận yêu cầu và trả lời; logic thật nằm ở `app/services/`.

### 3.3 Dữ liệu — `app/models/` và `app/schemas/`
- `models/` = **bảng trong DB**: `document`, `document_job`, `ocr_output`, `page`, `block`, `span`,
  `document_tree_node`, `chunk`, `generated_feature`, `block_correction`.
- `schemas/` = **hình dạng JSON** gửi/nhận qua API (Pydantic). `schemas/normalized.py` là dạng chung sau chuẩn hóa.

Mô hình dữ liệu cốt lõi: **Document → Page → Block → Span**. Block là một vùng trên trang (đoạn văn, tiêu đề, bảng, hình),
có tọa độ khung (bbox) và chữ. Cây mục lục (TreeNode) trỏ về các Block nguồn, nên mọi thứ AI sinh ra đều truy được về trang.

### 3.4 Dịch vụ — `app/services/`
| Nhóm | File |
|---|---|
| Điều phối xử lý | `document_processing.py`, `engine_orchestrator.py`, `cpu_slots.py` (giới hạn số job chạy cùng lúc), `job_recovery.py` |
| Chọn engine | `file_profiler.py`, `router.py`, `engine_readiness.py` (engine nào đang dùng được) |
| Engine | `ocr_engines/mineru_adapter.py`, `paddleocr_adapter.py`, `vision_adapter.py` (Vintern/Chandra qua máy chủ cục bộ) |
| Chuẩn hóa | `normalizer.py`, `paddleocr_normalizer.py`, `vision_normalizer.py`, `block_types.py`, `deskew.py` (chỉnh ảnh nghiêng) |
| Kiểm tra chất lượng | `quality_gate.py` |
| Cây mục lục | `hierarchy.py` (luật + ngăn xếp), `heading_model.py` (LightGBM v1) |
| Sửa tay | `block_corrections.py` (người dùng sửa chữ OCR, bản gốc vẫn giữ) |
| Tác vụ AI | `node_chunks.py`, `node_summary.py`, `node_learning.py`, `selection_ai.py`, `text_generation.py` |
| Lưu file | `artifact_storage.py` |

### 3.5 Lệnh chạy riêng — `app/commands/`
Các tiến trình con, chạy mỗi tài liệu một tiến trình để engine nặng không làm treo máy chủ:
`paddle_worker.py`, `vision_worker.py`, `ocr_evaluation_worker.py` (dùng cho nghiên cứu), `engine_status.py`
(xem engine nào sẵn sàng), `renormalize.py` (chuẩn hóa lại từ kết quả thô đã lưu, không chạy OCR lại).

### 3.6 Kiểm thử — `be/tests/`
Mỗi file `test_*.py` kiểm một phần. Chạy toàn bộ: `.\.venv\Scripts\python.exe -m pytest` trong `be/`.

---

## 4. Frontend `fe/`

| Chỗ | Làm gì |
|---|---|
| `app/page.tsx` | Trang thư viện (danh sách tài liệu) |
| `app/documents/[id]/page.tsx` | Trang đọc một tài liệu |
| `app/api/backend/[...path]/route.ts` | Chuyển tiếp mọi lời gọi `/api/backend/...` sang máy chủ `be` |
| `lib/api.ts` | **Tất cả** hàm gọi API ở một chỗ (`uploadDocument`, `getDocumentTree`, `buildNodeSummary`...) |
| `components/library/*` | Tải file, chọn tùy chọn xử lý, thẻ tài liệu |
| `components/reader/*` | Không gian đọc: xem PDF/ảnh (`pdf-document-viewer.tsx`), khung block (`block-region.tsx`), cây (`document-tree-panel.tsx`), sửa block (`block-editor.tsx`), AI (`ai-dock.tsx`, `node-ask.tsx`), ôn tập (`review-session.tsx`), canvas (`document-canvas.tsx`) |
| `tests/` | Kiểm thử giao diện bằng Playwright |

Muốn biết một nút gọi API nào: tìm tên hàm trong `lib/api.ts`, rồi tìm đường dẫn tương ứng trong `be/app/api/v1/`.

---

## 5. Nghiên cứu `ai/`

### 5.1 `ai/evaluation/` — đo chất lượng OCR
Dùng để so sánh MinerU, PaddleOCR, Vintern, Chandra trên trang tiếng Việt có đáp án chuẩn.

| File | Làm gì |
|---|---|
| `dataset.py`, `protocol.py` | Định nghĩa bộ dữ liệu và **khóa đáp án trước khi chạy** (tránh sửa đáp án theo kết quả) |
| `runner.py` | Chạy từng engine trên từng trang, tuần tự, ghi lại thời gian và lỗi |
| `metrics.py`, `vietnamese.py` | Tính CER (tỉ lệ lỗi ký tự) và lỗi dấu tiếng Việt |
| `tables.py`, `table_*.py` | Chấm riêng bảng biểu |
| `hierarchy.py` | Chấm cây mục lục |
| `report.py` | Tổng hợp kết quả |
| `__main__.py` | Điểm vào: `python -m evaluation ...` |

### 5.2 `ai/heading_levels/` — LightGBM v1 (đang chạy trong ứng dụng)
Quy trình 5 bước, mỗi bước một script:

```text
fetch.py  →  parse.py  →  build.py  →  train.py  →  ood_eval.py
tải bài      chạy MinerU    gán nhãn cấp     huấn luyện       thử trên tài liệu
Wikipedia    như ứng dụng   từ HTML gốc      LightGBM         thật ngoài Wikipedia
```
Kết quả: `model/heading-levels-v1-levels.txt` → chép sang `be/app/ml/` để `heading_model.py` dùng.

### 5.3 `ai/heading_levels/v2/` — LightGBM v2 (nghiên cứu, chưa vào ứng dụng)
Mọi lệnh chạy từ `ai/`: `..\be\.venv\Scripts\python.exe -m heading_levels.v2 <lệnh> ...`. Vài module có lệnh riêng,
chạy bằng `-m heading_levels.v2.<tên module> ...` (ghi rõ trong bảng).

**Thứ tự công việc và script tương ứng:**

| Bước | Lệnh / module | Ý nghĩa |
|---|---|---|
| 1. Chọn nguồn | `test-source-selection.*.json` | Danh sách nguồn công khai, mỗi nguồn một family |
| 2. Tải | `fetch-sources` (`fetch_sources.py`) | Tải PDF từ link https đã duyệt, ≤ 40 MB, ghi mã băm |
| 3. Đăng ký | `register` (`register.py`) | Cắt đúng các trang đã chọn, tạo `manifest.json`, `split.json`, nhãn rỗng |
| 4. Chạy OCR | `run` (`runner.py`) | MinerU, PaddleOCR trên từng nguồn, lưu kết quả vào `runs/` |
| 5. Gán nhãn | `review` (`review.py`, `source_lines.py`) | Trang HTML xem ảnh trang, gán cây heading đúng |
| 6. Người thứ hai duyệt | `-m heading_levels.v2.review_queue packet` / `agreement` | Gói duyệt mù + đo độ đồng thuận |
| 7. Đối sánh | `align` (`alignment.py`) | Khớp từng heading trong nhãn với block OCR (1–1, tách, gộp, thiếu) |
| 8. Đặc trưng | `features.py`, `fragments.py` | 55 đặc trưng mỗi block; ghép heading bị OCR tách đôi |
| 9. Huấn luyện + so sánh | `-m heading_levels.v2.pilot_study`, `.compare`, `.structure_study` (dùng `experiment.py`) | Chia fold theo family, so với B0/B1/B2, logistic, random forest |
| 10. Đóng băng + test một lần | `-m heading_levels.v2.final_test freeze` → `lock` → `run` | `freeze` → `lock` → `run` chấm đúng một lần |
| 11. Báo cáo + demo | `pilot_report.py`, `report.py`, `demo.py` | Bảng số, trang so sánh cây |

Các file nền: `data.py` (đọc/ghi, kiểm tra split không lẫn family), `pipeline.py` (gom dữ liệu, tính điểm),
`decoder.py` (giải mã cấp có xét cấu trúc), `bootstrap.py`/`prepare_*.py`/`curate.py` (dựng và sửa bộ dữ liệu pilot).

**Dữ liệu nằm ở đâu:** `ai/datasets/local/<tên-bộ>/` (bị git bỏ qua) gồm `sources/` (PDF), `annotations/` (nhãn),
`runs/` (kết quả OCR), `alignments/`. Kết quả thí nghiệm: `ai/evaluation_runs/heading-v2-*`.

### 5.4 Các thư mục còn lại trong `ai/`
- `serve/`: chạy Vintern và Chandra trên CPU như máy chủ cục bộ (`vintern_cpu_server.py`, `chandra_cpu_launcher.py`).
- `kaggle/`: đóng gói bộ 8 trang để chạy trên GPU Kaggle (`pack.py`, `make_notebook.py`).
- `report/`: script cập nhật báo cáo Word (`update_docx*.py`).
- `experiments/`, `llm_evaluation/`: ghi chép và kết quả các lần thử trước.

---

## 6. `scripts/` và các lệnh hay dùng

| Script | Làm gì |
|---|---|
| `scripts/check.ps1` | Chạy toàn bộ kiểm thử backend + lint + build frontend |
| `scripts/start-vintern-cpu.ps1`, `start-chandra-cpu.ps1` | Bật máy chủ model cục bộ |
| `scripts/run-ocr-pilot.ps1` | Chạy 4 engine trên bộ 8 trang đã khóa đáp án |
| `scripts/prepare-uat-data.py` | Chuẩn bị gói trang thật để kiểm thử chấp nhận |
| `scripts/check-frontend-design-tokens.py` | Kiểm màu/khoảng cách giao diện đúng thiết kế |

Lệnh thường dùng (PowerShell):

```powershell
# Backend
cd D:\EduScan\be
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

# Frontend (cửa sổ khác)
cd D:\EduScan\fe
npm run dev

# Kiểm thử
cd D:\EduScan\be ; .\.venv\Scripts\python.exe -m pytest

# Nghiên cứu v2 (từ thư mục ai)
cd D:\EduScan\ai
..\be\.venv\Scripts\python.exe -m heading_levels.v2 --help
```

Báo cáo đồ án: `outputs/report-r3/ve_hinh_r3.py` (vẽ hình) và `build_r3.py` (dựng file Word r3).

---

## 7. Thuật ngữ

| Từ | Nghĩa |
|---|---|
| OCR | Nhận dạng chữ từ ảnh |
| Engine | Một hệ OCR/phân tích tài liệu (MinerU, PaddleOCR, Vintern, Chandra) |
| Block / Span | Vùng nội dung trên trang / đoạn chữ nhỏ trong vùng đó |
| bbox | Khung chữ nhật tọa độ của block |
| Normalize | Đổi kết quả mỗi engine về một dạng chung |
| Quality gate | Bước kiểm bằng chứng chất lượng trước khi chấp nhận kết quả |
| Heading level | Cấp tiêu đề: 1 = Chương, 2 = Bài, 3 = mục "1.", 4 = "a)" |
| Family | Nhóm tài liệu cùng mẫu trình bày (cùng bộ sách, cùng tạp chí); không được nằm cả ở train và test |
| Fold / OOF | Chia dữ liệu thành phần để luân phiên huấn luyện và thử; OOF = dự đoán trên phần chưa thấy |
| B0 / B1 / B2 | Mốc so sánh: cấp do engine trả / luật / bản tích hợp v1 trong ứng dụng |
| Freeze / lock | Khóa mô hình và khóa tập test trước khi chấm, để chấm đúng một lần |
| CER | Tỉ lệ lỗi ký tự |

---

## 8. Nên đọc code theo thứ tự nào

1. `be/app/services/router.py` (50 dòng, dễ): hiểu cách chọn engine.
2. `be/app/services/document_processing.py`: quy trình chính, đọc hàm `run_pipeline`.
3. `shared/contracts/normalized-document.schema.json` + `be/app/schemas/normalized.py`: dạng dữ liệu chung.
4. `be/app/services/hierarchy.py`: hàm `classify`, `build_nodes` — trái tim của cây mục lục.
5. `be/app/services/heading_model.py`: cách LightGBM v1 được dùng.
6. `fe/lib/api.ts` rồi `fe/components/reader/document-reader.tsx`: phía giao diện.
7. `ai/heading_levels/v2/__main__.py`: danh sách lệnh nghiên cứu, rồi đọc từng module theo bảng ở mục 5.3.
