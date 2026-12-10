# Nghiệm thu tài liệu thật — chuẩn bị tuần 8

Ngày 10/12/2026. Application checkpoint: **`5399a1b`** (UI + tuần 6–7).
Phạm vi lần này: chuẩn bị dữ liệu và kịch bản, **chưa chạy UAT ứng dụng/OCR**.
Đây là hồ sơ **chuẩn bị** giữ nguyên theo checkpoint. Sau đó đã thực hiện run 01:
**21 PASS / 1 FAIL Major / 6 BLOCKED**, có bổ sung native PDF R06. Xem
[báo cáo thực hiện 10/12/2026](REAL_DOCUMENT_ACCEPTANCE_RUN_20261210.md);
trạng thái MISSING/NOT_RUN bên dưới chỉ mô tả pack ban đầu.
U27 sau đó đã sửa và retest PASS; kết quả tích lũy **22 PASS / 6 BLOCKED**,
xem [recovery verification](JOB_RECOVERY_VERIFICATION_20261210.md).
Các lượt 480 backend/38 browser tests trong [báo cáo trước](WEEK6_7_VERIFICATION.md)
là automated regression, không thay nghiệm thu trên các file thật dưới đây.

## Bộ file đã chuẩn bị

Thư mục local: `tmp/uat-real-20261210-v1/` (Git ignore).

| Alias | File trong `files/` | Nguồn và mục đích |
| --- | --- | --- |
| R01 | `R01.pdf` | Textbook41, trang thật có chữ/câu hỏi; PDF raster 1 trang |
| R02 | `R02.jpg` | Textbook42, ảnh chụp trang có sơ đồ; thử ảnh, missing bbox và mobile |
| R03 | `R03.pdf` | Textbook45, trang bảng; kiểm bố cục và truy vết, không tự chấm table accuracy |
| R04 | `R04.pdf` | Exampaper5, trang công thức; đối chiếu ký hiệu và nguồn |
| R05 | `R05.pdf` | Ghép R01/R03/R04 thành 3 trang để thử scroll/thumbnail/navigation |
| R06 | **MISSING** | Cần PDF số nguyên bản có useful text layer, ưu tiên nhiều trang/heading rõ |

Có **5 file từ 4 trang nguồn thật độc lập**, không phải 5 tài liệu độc lập.
R05 là composite kiểm chức năng, không phải một giáo trình nguyên bản 3 trang và
không được tính thêm vào benchmark. R01/R03/R04/R05 đo được `scanned_pdf`,
`text_layer_ratio=0`; chữ “digital” trong source ID chỉ nguồn capture, không biến
PDF wrapper thành native PDF. R02 được profiler xác nhận là ảnh.

Nguồn MDPBench đã có local, revision pin
`252df132fe1b418dbd5830515ef4b5a06fa7164f`. Hash từng bản copy so với provenance,
hash nguồn trước/sau giống nhau; không tải thêm hoặc sửa source/GT. License trong
manifest chỉ ghi khai báo của dataset. GT và người duyệt độc lập vẫn pending;
không dùng input này để tự công bố CER/WER hoặc accuracy hierarchy.

Trong pack:

- `manifest.json`: alias, source IDs/hash, profile, page mapping của composite,
  hash catalog/script, checkpoint, giới hạn phạm vi và gate AI; không có key hay transcript.
- `case-results.csv`: 28 ca; **21 NOT_RUN, 7 BLOCKED** ban đầu.
- `files/`: 5 file chọn để upload thủ công vào môi trường UAT riêng.

Preflight đã xác minh file/hash, số trang composite, profile và không ghi đè run cũ.
Chuẩn bị pack dùng 0 OCR calls, 0 model calls, 0 database writes. Đây là kiểm tra
toàn vẹn dữ liệu, không phải kết quả PASS của UAT ứng dụng.

## Tạo lại pack

Từ workspace, dùng venv có pypdf/Pillow đã cài; không cần thêm dependency:

```powershell
.\be\.venv\Scripts\python.exe scripts/prepare-uat-data.py --output tmp/uat-real-20261210-v1-run2
```

Script chỉ đọc dataset pin, copy file và ghép PDF bằng pypdf. Output bắt buộc là
thư mục mới trong `tmp`; run đã tồn tại bị từ chối để giữ bằng chứng. Nếu lỗi trước
khi ghi `manifest.json`, folder chưa được coi là pack hoàn chỉnh. Không xóa run
cũ để chạy lại; chọn tên mới.

## Mở môi trường UAT riêng khi thực hiện

Các lệnh bên dưới **chưa được chạy trong lần chuẩn bị**. Dùng terminal riêng,
chỉ một lượt OCR CPU tại một thời điểm; không dùng database/tài liệu hiện hữu để
thử correction, conflict hoặc delete. Thư mục pack phải tồn tại trước.

Terminal backend:

```powershell
Set-Location D:\EduScan
$uatRoot = (Resolve-Path .\tmp\uat-real-20261210-v1).Path
$env:DATABASE_URL = "sqlite:///" + (Join-Path $uatRoot "app.db").Replace("\", "/")
$env:UPLOAD_DIR = Join-Path $uatRoot "uploads"
$env:OCR_OUTPUT_DIR = Join-Path $uatRoot "ocr_outputs"
$env:MINERU_OUTPUT_DIR = Join-Path $uatRoot "mineru_outputs"
$env:WORKER_LOCK_DIR = Join-Path $uatRoot "worker_locks"
$env:SUMMARY_ENABLED = "false"
Set-Location .\be
.\.venv\Scripts\python.exe -c "from pathlib import Path; from app.core.config import get_settings; s=get_settings(); expected=(Path('..')/'tmp'/'uat-real-20261210-v1'/'app.db').resolve(); assert s.database_url=='sqlite:///'+expected.as_posix() and not s.summary_enabled; print('Isolated UAT database; text generation disabled')"
if ($LASTEXITCODE -ne 0) { throw "UAT preflight failed" }
.\.venv\Scripts\python.exe -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "UAT migration failed" }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8320
```

Terminal frontend riêng (dừng frontend/Playwright cùng workspace trước khi dùng
chung build folder này; không dừng process không xác định):

```powershell
Set-Location D:\EduScan\fe
$env:SCANOFY_API_BASE_URL = "http://127.0.0.1:8320"
$env:SCANOFY_VIEWER_TEST = "1"
npm run dev -- --webpack --hostname 127.0.0.1 --port 3105
```

Mở `http://127.0.0.1:3105`. `SCANOFY_VIEWER_TEST` chỉ tách dist/tsconfig theo
`next.config.ts`; không bật fake provider. OCR vẫn dùng adapter/model cấu hình
local. Với PDF raster/ảnh, ưu tiên PaddleOCR CPU nếu catalog báo sẵn sàng; ghi
đúng engine/variant/options thực tế. Engine không sẵn sàng thì BLOCKED có lý do,
không cài/tải model hoặc đổi lựa chọn ngầm để lấy PASS.

Env chỉ áp dụng cho terminal UAT; không sửa `.env`. Giữ `SUMMARY_ENABLED=false`
để server từ chối generation, kể cả khi khóa có sẵn trong `.env`. Không gọi lại
API thật hoặc probe quota trong lúc người dùng còn giữ gate chờ. Đóng các terminal
UAT sau buổi làm; không tái dùng chúng làm môi trường production.

## Thực hiện theo flow

Catalog đầy đủ: [cases.csv](acceptance/cases.csv). Tạo run log từ
[run-template.md](acceptance/run-template.md) vào thư mục pack; kết quả, ảnh/log
và file export giữ local, không commit raw input hoặc transcript.

1. **Upload/Library — U01–U05.** Upload từng alias, ghi document ID, xem queue/
   trạng thái, tìm tên/lọc/refresh và mở lại. Chỉ drag một file vì UI hiện xử lý
   một file/lượt. Dùng bản copy UAT khi cần lặp.
2. **Reader/Inspector — U06–U12.** R05 kiểm 3 trang/thumbnail/zoom/fit, nguồn offscreen;
   R02 kiểm ảnh/mobile. So highlight với bản gốc: có bbox phải đúng vị trí;
   thiếu bbox phải có lý do và không dựng khung giả. Bật/tắt filter phải đồng bộ
   selection/list. Thử draft qua collapse/resize/drawer; Tab/Shift+Tab/Escape;
   light/dark 390/768/1440, height 568 và browser zoom 200% khi thực hiện.
3. **Tree/correction — U13–U17.** Dựng cây trên OCR gốc trước; cây phẳng được cho
   phép khi heading chưa biết. Ghi vấn đề heading riêng để đánh giá chất lượng.
   Nếu không có nhánh cho U14, dùng **một document UAT copy riêng**: sửa type các
   block đọc rõ thành heading qua editor, rebuild explicit rồi kiểm rename/reparent.
   Ghi `manual-assisted`; không lấy cây đã trợ giúp làm kết quả accuracy raw.
   Hai tab cùng document kiểm stale revision; draft bị từ chối phải còn nguyên.
   Lưu raw/corrected trước khi restore; thay nguồn không tự xóa cây thủ công.
4. **Export/AI hold — U18–U19.** So Markdown/JSON với nhánh chọn, block/page và
   fingerprints. Chỉ chuẩn bị chunks/chọn task, xác nhận không có POST generation
   hoặc provider call. API generation đang tắt phải hiện cấu hình chưa sẵn sàng.
   Nếu thử token cũ, response phải lỗi và UI không tải JSON lỗi thành export thành công.
5. **Recovery/delete — U27–U28.** Chỉ dùng UAT duplicate. Cancel delete phải giữ
   dữ liệu; confirm chỉ xóa đúng document được chọn. Retry không mất published
   source. Với ca restart đang xử lý, operator kiểm soát server/job riêng và ghi
   rõ hành vi; job bị kẹt không có recovery phải FAIL/Major, không đổi thành PASS
   vì đã ghi log. Durable recovery hiện còn ở roadmap tuần 8.

U20 bị chặn vì thiếu native PDF. U21–U26 bị chặn vì gate model thật: lần thử gần
nhất 09/12 trả 429 và người dùng chọn chờ, không có lượt thử mới 10/12. Khi được mở
lại, cần review nội dung độc lập cho từng tác vụ, không chỉ kiểm quote tồn tại.
Handwriting, DOCX và mixed text/scan chưa nằm trong pack này; không suy rộng kết quả.

## Tiêu chí quyết định

- `PASS` cần expected/actual và bằng chứng trên đúng alias/hash, checkpoint,
  source/tree revision; test fixture cũ không đổi trạng thái một ca thực tế.
- Sai doc/page/block, mất draft, ghi đè stale, xóa nhầm hoặc implicit paid call:
  Blocker. Phải sửa và retest trước khi chấp nhận core flow.
- OCR sai chữ/bảng/công thức ghi defect chất lượng riêng; UI phải thể hiện đúng
  nguồn/giới hạn. Không tự biến correction của người kiểm thử thành ground truth.
- Demo local chỉ được ghi `ACCEPTED_WITH_LIMITS` nếu core flows trong scope đã
  thực hiện, không còn Blocker/Major chưa xử lý và các gate/input thiếu được công
  bố rõ. Không trình diễn response fixture như generation thật.
- Full UAT/model sign-off và tuần 8 vẫn mở khi ca cần thiết bị BLOCKED/NOT_RUN.
  Bảo mật, queue production, deployment và benchmark độc lập là các gate khác.

## Bước tiếp theo sau chuẩn bị

Thực hiện U01–U19/U27–U28 trên môi trường riêng, ghi defects và sửa theo tác động.
Bổ sung PDF số nguyên bản R06 để kiểm nhánh native và một tài liệu nhiều trang
nguyên bản cho hierarchy reference độc lập. Không mở rộng 500–1.000 trang trước
khi pilot/GT được duyệt. API thật tiếp tục giữ chờ đến khi người dùng cho mở lại.
