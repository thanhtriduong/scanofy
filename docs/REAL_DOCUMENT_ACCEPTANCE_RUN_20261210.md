# Nghiệm thu tài liệu thật — run 01, ngày 10/12/2026

**Kết luận: NOT_ACCEPTED — còn một lỗi Major.** Đã thực hiện toàn bộ ca không
phụ thuộc API sinh nội dung: **21 PASS, 1 FAIL, 6 BLOCKED, 0 NOT_RUN**. Đây là
nghiệm thu do agent thao tác trình duyệt và đối chiếu API/dữ liệu, chưa thay thế
user testing hoặc duyệt chất lượng độc lập. Tuần 8 vẫn mở.

**Cập nhật sau run này:** D-RECOVERY-001 đã sửa và U27 retest PASS ở run 02;
xem [báo cáo recovery](JOB_RECOVERY_VERIFICATION_20261210.md). Các số liệu/trạng
thái OPEN bên dưới là lịch sử run 01, giữ nguyên để truy vết.

Ứng dụng: checkpoint `5399a1b`; pack/kịch bản: `7be77f6`.
Không sửa source code ứng dụng, `.env`, dependency hoặc database người dùng
trong lượt này. Các thay đổi correction/tree/delete chỉ tác động bản copy UAT.

## Điều kiện và dữ liệu

- SQLite, uploads, OCR outputs và worker locks riêng tại
  `tmp/uat-real-20261210-v1/runs/run-01/`; backend `127.0.0.1:8320`, frontend
  `127.0.0.1:3105`. Không dùng mock OCR hoặc provider giả lập.
- Windows; Ryzen 7 5800H, 8 cores/16 threads, RAM hệ điều hành thấy 23,4 GiB.
  Chạy OCR local theo lượt; không chủ động chạy đồng thời các job OCR.
- Playwright dùng Chromium `159.0.8154.6`; light/dark, viewport rộng
  390/768/1440, chiều cao ngắn 568 và zoom trình duyệt thật 200% đã kiểm.
  Zoom dùng Chromium với profile/extension tạm trong run, không cài vào browser
  cá nhân; xác nhận `tabs.getZoom=2`, DPR=2, viewport CSS 720×500 sau khi ổn định.
- `SUMMARY_ENABLED=false`, key generation rỗng ở process UAT. **0 request sinh
  nội dung**, bảng `generated_features` có **0 bản ghi**. Giữ nguyên quyết định
  chờ API OpenAI sau HTTP 429 trước đó; không gọi thử quota/model lại.

Pack ban đầu giữ nguyên manifest và trạng thái chuẩn bị. Khi rà đệ quy storage
local, tìm thấy PDF số nguyên bản phù hợp và bổ sung **R06** trong run, kèm
`supplemental-inputs.json`. Chỉ đọc nguồn và upload bản copy, không reprocess
document hiện hữu. Hash nguồn và bản copy cả sáu alias giữ nguyên cuối lượt
(`final-integrity.json`). Không commit PDF, transcript, export nội dung hoặc ảnh
tài liệu thật.

| Alias | Đầu vào | Engine thực tế | Trang | Block | Job wall time |
| --- | --- | --- | ---: | ---: | ---: |
| R01 | PDF raster | PaddleOCR CPU, printed | 1 | 39 | 44,047 s |
| R02 | Ảnh chụp JPEG | PaddleOCR CPU, printed | 1 | 58 | 28,425 s |
| R03 | PDF raster có bảng | PaddleOCR CPU, printed | 1 | 71 | 25,906 s |
| R04 | PDF raster có công thức | PaddleOCR CPU, printed | 1 | 36 | 24,222 s |
| R05 | Composite R01/R03/R04 | PaddleOCR CPU, printed | 3 | 146 | 58,643 s |
| R06 | PDF số nguyên bản, text layer ratio 1,0 | MinerU, auto routing | 12 | 128 | 94,100 s |

Thời gian tính từ `latest_job.started_at` đến `finished_at` của **lượt thành công
ban đầu**, gồm overhead job/model/profiling; không phải pure inference hoặc
benchmark latency. R01 sau đó được reprocess để thử restart và bị kẹt như mô tả
bên dưới. R03 đã xóa bản upload UAT ở U28; file đầu vào/nguồn vẫn nguyên vẹn.

Có 6 file đầu vào, 19 trang được xử lý trong các lượt ban đầu, nhưng chỉ **16
trang nguồn khác nhau**: 4 trang MDPBench và 12 trang PDF nguyên bản. R05 lặp
3 trang, không được tính thành benchmark độc lập. Revision MDPBench giữ pin
`252df132fe1b418dbd5830515ef4b5a06fa7164f`.

## Kết quả theo flow

Chi tiết từng ca: [case-results.csv](acceptance/runs/20261210-run01/case-results.csv).
Catalog/expected ban đầu: [cases.csv](acceptance/cases.csv).

| Ca | Kết quả | Bằng chứng chính |
| --- | --- | --- |
| U01–U05 | PASS | Isolation/hash; file picker/drop JPEG thật; job thành công; search/filter/refresh/reopen đúng document |
| U06–U09 | PASS | Thumbnail trang 3; truy vết đúng page/block; overlay khớp bbox lưu trong sai số <2px sau zoom/fit/resize; file gốc hash không đổi |
| U10–U12 | PASS | Draft qua resize/collapse/mobile; focus trap/Escape/trả focus; light/dark/responsive/zoom 200% |
| U13–U14 | PASS | R05 cây phẳng phủ 146 block một lần; R06 có heading thật để rename/reparent, giữ source IDs và lưu qua reload |
| U15–U17 | PASS | Lưu/raw/restore correction; hai tab stale revision bị từ chối và giữ draft; cây thủ công chỉ rebuild khi xác nhận explicit |
| U18 | PASS | JSON/Markdown đúng nhánh/source/fingerprint; concurrent edit gây 409, UI báo lỗi và không tải response lỗi thành export |
| U19 | PASS | Chuẩn bị/cache chunks trên nguồn thật, chọn task/reload; hiện trạng thái chưa cấu hình generation; không gọi provider |
| U20 | PASS | R06 native 12 trang, MinerU auto hoàn thành 128 block; Reader/cây có dữ liệu thật |
| U21–U26 | BLOCKED | Người dùng giữ API thật chờ; chưa nghiệm thu chất lượng summary/translation/MCQ/essay/explanation/flashcards |
| U27 | **FAIL — Major** | Restart trong reprocess khiến document/job kẹt; retry 409, published snapshot giữ nguyên |
| U28 | PASS | Cancel giữ dữ liệu; confirm chỉ xóa bản upload R03 UAT; nguồn và các document khác không đổi |

Không có `pageerror` trong browser run. Các kiểm tra correction chờ PATCH 200
trước khi so DB/API. Một lần harness đọc quá sớm lúc UI còn “Đang lưu…” được
chạy lại có chờ response và PASS; không ghi thành lỗi sản phẩm. Tương tự, native
zoom chỉ được PASS sau khi đo zoom thật và chờ responsive layout ổn định.

## D-RECOVERY-001 — job bị bỏ lại khi process dừng

**Mức độ: Major. Trạng thái: OPEN.**

1. Upload R01 vào môi trường UAT riêng, chờ PaddleOCR thành công và lưu baseline
   preview với `parse_run_id`/blocks.
2. Reprocess qua UI với PaddleOCR/printed/no fallback; chờ job
   `8cb98a10-0811-4afe-abe1-cbde83566755` chuyển `running`/`paddleocr_parsing`.
3. Xác minh PID backend và worker con, command line/đầu vào thuộc run riêng;
   terminate hai process đó để mô phỏng gián đoạn, không dừng process người dùng.
4. Khởi động lại backend với cùng DB/storage riêng.
5. Document vẫn `processing`, job vẫn `running` dù worker đã mất. Retry trả 409
   `Only failed analysis can be retried.`; reprocess cũng bị chặn bởi active status.
   UI tiếp tục hiện đang phân tích và chưa có thao tác khôi phục được hỗ trợ.

Published snapshot trước/sau bằng nhau khi so toàn bộ blocks và `parse_run_id`;
không thấy mất OCR đã xuất bản. Tuy vậy, document bị kẹt và Inspector không mở
lại nội dung đã xử lý như trạng thái parsed. Không được tính PASS chỉ vì dữ liệu
cũ còn trong DB/API.

Đối chiếu source: `be/app/main.py` chưa có reconciliation job bỏ lại lúc startup;
job dùng FastAPI BackgroundTasks, retry chỉ nhận trạng thái failed tại
`be/app/api/v1/documents.py`. OS CPU lock hiện tại không phải durable queue.

Bằng chứng local trong run:

- `interruption.json`: process/job đã kiểm trước khi dừng.
- `recovery-after-restart.json`: status, retry response và đối chiếu snapshot.
- `evidence/U27-before-interruption.png`, `evidence/U27-after-restart-stuck.png`.

Tiêu chí đóng lỗi: phân biệt được worker còn sống với job đã mất chủ sở hữu;
job bị bỏ lại chuyển trạng thái có thể phục hồi hoặc được tiếp tục an toàn; UI
có retry/reprocess hợp lệ; không double-run khi nhiều API process; giữ snapshot
đã publish. Retest cả job đang chạy thật, restart và retry thành công trên bản
copy UAT. Không đổi mọi job running thành failed một cách mù quáng khi startup.

## Quan sát chất lượng và giới hạn

- PaddleOCR còn nhiều lỗi dấu/chữ tiếng Việt thấy được khi đối chiếu bản gốc.
  Gate accept không chứng minh OCR chính xác; cần GT/người duyệt độc lập để
  chấm CER/WER. Bảng/công thức đã kiểm khả năng đọc/truy vết, chưa chấm semantics.
- R05 có 0 heading được nhận diện nên cây phẳng là kết quả chức năng hợp lệ;
  chưa chứng minh chất lượng phân cấp. R06 có 12 heading, dùng để kiểm thao tác
  cây; chưa có hierarchy reference độc lập để tính accuracy.
- Danh sách block dài đẩy phần chi tiết/editor xuống dưới fold; có thể cải thiện
  độ tiện dụng ở lượt UX riêng. Không có mất selection/source được tái hiện.
- Chưa chạy Vintern/Chandra trong UAT này; chưa phủ handwriting, DOCX, mixed
  native/scan, screen reader hoặc chất lượng generation. Không suy rộng kết quả
  thành nghiệm thu cả bốn engine, production recovery hay toàn bộ tuần 8.

## Bằng chứng và bước tiếp theo

Runtime local: `tmp/uat-real-20261210-v1/runs/run-01/` (Git ignore), gồm
`execution.json`, CSV kết quả, baseline preview/tree, screenshots, exports,
supplemental provenance và integrity checks. Paths `evidence/`/`exports/` trong
CSV được resolve từ runtime này; repository chỉ giữ kết quả tổng hợp.
Trường `started_at` trong CSV được harness ghi lúc ghi nhận kết quả cuối của ca,
không phải đồng hồ bắt đầu thao tác; timing OCR dùng timestamp job như bảng trên.

Ưu tiên sửa **D-RECOVERY-001**, rồi retest U27 và regression job/snapshot. Tiếp
đó cần người dùng duyệt core flows và GT OCR/hierarchy. API thật tiếp tục BLOCKED
đến khi người dùng mở gate; không lặp request kiểm quota. Không có thay đổi code
ứng dụng nên không chạy lại toàn bộ lint/build/480 backend/38 fixture browser
tests trong lượt nghiệm thu này; kết quả baseline xem
[WEEK6_7_VERIFICATION.md](WEEK6_7_VERIFICATION.md).
