# Recovery job OCR — sửa và kiểm thử lại ngày 10/12/2026

**D-RECOVERY-001: CLOSED trong phạm vi local/single-host đã kiểm.** Ca U27 từ
FAIL chuyển sang PASS sau sửa. Kết hợp với run 01, catalog nghiệm thu hiện có
**22 PASS / 6 BLOCKED API**. Đây là kết quả tích lũy: run 02 kiểm lại recovery,
không chạy lại toàn bộ 28 ca tài liệu thật. User sign-off, GT và tuần 8 vẫn mở.

Lỗi gốc và kết quả bất biến của run 01 xem
[REAL_DOCUMENT_ACCEPTANCE_RUN_20261210.md](REAL_DOCUMENT_ACCEPTANCE_RUN_20261210.md).
Không sửa kết quả lịch sử hoặc sửa DB run 01 để tạo PASS.
Kết quả ca kiểm lại: [CSV U27](acceptance/runs/20261210-run02-recovery/case-results.csv).

## Thay đổi

- Mỗi BackgroundTask giữ OS lock riêng theo database/job trước cả khi chờ CPU.
  Process khác không thu hồi được job đang có chủ sở hữu, kể cả job queued lâu.
- Startup và sweep định kỳ tìm job running không có chủ sở hữu hoặc queued quá
  thời gian dispatch cho phép. Recovery phải giữ được cả job lock lẫn toàn bộ
  CPU slots; CPU đang bận thì bỏ qua và thử ở sweep sau. Bước này cũng bảo vệ
  worker chạy theo protocol CPU slot cũ đang thực thi.
- Job bị bỏ lại chuyển `failed`, `current_step=interrupted`, lưu finished/error;
  attempt đang running cũng được đóng lỗi. Chỉ cập nhật document active nếu job
  đó vẫn là job mới nhất. Không đụng snapshot, corrections, tree hoặc chunks.
- BackgroundTask được gửi trùng hoặc đến muộn chỉ chạy pipeline khi job còn
  queued và giữ được ownership lock. Không chạy lại job terminal/running.
- Retry dùng route/UI hiện có và giữ processing options trước đó; không tự
  chạy inference khi startup. Không thay API contracts, schema hoặc dependencies.

File chính: `be/app/services/job_recovery.py`, `document_processing.py`,
`cpu_slots.py`, `be/app/main.py`, config và `.env.example`.

## Retest trên tài liệu thật

Runtime riêng (Git ignore): `tmp/uat-real-20261210-v1/runs/run-02-recovery/`.
Clone DB và storage run 01 bằng SQLite backup; rewrite đường dẫn upload sang
run mới. Hash DB run 01 không đổi, bản gốc upload hai run khớp hash. Không
reprocess hoặc sửa database/tài liệu đang dùng của người dùng.

| Kiểm tra | Kết quả thực tế |
| --- | --- |
| Startup với job orphan cũ | R01 chuyển failed/interrupted; browser có nút “Thử phân tích lại” |
| Retry từ browser | POST retry 200; giữ PaddleOCR/printed/no fallback, job mới bắt đầu |
| API process thứ hai khởi động trong lúc PaddleOCR chạy | Cùng DB/lock root, job vẫn running; không bị thu hồi nhầm |
| Ngắt owner và Paddle child UAT đã xác minh | Process API thứ hai tiếp tục chạy; sweep định kỳ chuyển job sang interrupted |
| Restart API chính, đối chiếu dữ liệu | Blocks/parse_run_id giữ nguyên; mọi hàng output/page/block/span/correction/tree/chunk/feature khớp trước publish mới |
| Retry sau restart | Browser POST 200, PaddleOCR CPU thật kết thúc parsed, 39 block; parse_run_id mới, Inspector trở lại nội dung |

Job được ngắt: `db30b0d7-692b-4204-b37d-27b641f5dd3d`.
Job retry thành công: `1ed54e31-2883-46a1-95c2-15572f2663bd`.
Job wall time lượt cuối 77,537 s, có chạy kiểm tra build đồng thời; không dùng
để so hiệu năng với run 01. Browser Chromium `159.0.8154.6`, 0 pageerror.

Bằng chứng local: `retest.json`, `interruption-v2.json`,
`periodic-recovery-status.json`, `database-snapshot-before.json`,
`final-status.json`, `final-integrity.json` và screenshots trong `evidence/`:
`recovered-legacy-retry-available.png`, `running-real-paddle.png`,
`after-restart-retry-available.png`, `after-retry-parsed.png`.
Giữ raw input/OCR/screenshot/transcript local, không commit nội dung tài liệu.

**API OpenAI vẫn chờ**: generation disabled trong process UAT, 0 generation
requests, `generated_features=0`; không kiểm quota/model thật. Provider giả lập
của automated regression chỉ chạy ở môi trường fixture riêng.

## Automated regression

- **493 backend tests PASS**; thêm 13 ca recovery, gồm lock giữa process thật,
  owner chết, queued dispatch window, CPU slot bận, superseded job, duplicate
  delivery, retry options và vòng đời startup/sweep/shutdown.
- Frontend lint, `tsc --noEmit`, production build Webpack: **PASS**.
- **38/38 Playwright browser regression PASS** (3,2 phút), backend/provider
  fixture riêng; tách biệt sáu kiểm tra recovery trên tài liệu thật ở trên.
- Không có frontend source change, migration, dependency hoặc `.env` change.

## Cấu hình và giới hạn vận hành

Defaults (không cần đổi `.env` đang dùng):

| Biến | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| `JOB_RECOVERY_INTERVAL_SECONDS` | 5 | Chu kỳ sweep sau startup |
| `JOB_RECOVERY_QUEUED_GRACE_SECONDS` | 30 | Cửa sổ từ commit queued tới BackgroundTask nhận job |

Mọi API process **trên cùng host** phải dùng cùng DATABASE_URL, WORKER_LOCK_DIR
và CPU_MAX_CONCURRENT_JOBS. CPU liên tục bận có thể trì hoãn recovery tới lúc lấy
được tất cả slot. Fresh queued không có worker sẽ được xét sau grace + sweep.

Đây là phục hồi trạng thái để người dùng chủ động retry, chưa phải durable queue,
lease phân tán, tự resume hoặc exactly-once delivery. Không dùng cơ chế file lock
local cho nhiều host chia sẻ một DB. Khi nâng từ bản cũ chưa có job ownership,
drain/dừng các API worker cũ trước khi nhận request mới; không rolling-update với
queued task theo protocol cũ. Việc dừng process trong retest đã kiểm cả API và
OCR child; crash chỉ API có thể để lại subprocess OCR tính toán tới khi kết thúc,
chưa có process supervisor để thu dọn toàn bộ subtree. Các subprocess này không
ghi DB và mỗi attempt dùng artifact directory riêng.

Queue/supervisor cho production vẫn là hạng mục riêng của tuần 8. Sau sửa này
chưa tự nâng trạng thái thành full UAT hoặc nghiệm thu chất lượng OCR/AI.
