# Heading Levels v2

## Đánh giá trên nguồn giữ ngoài đã hoàn tất

Ngày 17/12/2026: 5 nguồn/25 trang, 104 node và 55 heading đã được trợ lý đối
chiếu ảnh nguồn, kiểm 10 alignment rồi đánh giá 8 phương pháp giữ nguyên
freeze-r1. Kết quả, 80 bộ prediction và demo ở
`evaluation_runs/heading-v2-heldout-agent-review-r1/`. Đây là **nhãn tự kiểm,
không phải test nghiệm thu độc lập**. Không huấn luyện lại hoặc đổi production.
Điểm đã mở; nếu dùng các lỗi để cải tiến, phải xác nhận trên nguồn mới khác.
Đọc [kết quả và bàn giao](../../../docs/HEADING_LEVELS_V2_HELDOUT_ASSESSMENT.md).

[Trạng thái hiện tại và tài liệu lịch sử](../../../docs/HEADING_LEVELS_V2_STATUS.md)
là điểm tra cứu chung. Dataset, evaluation runs và `outputs/` được giữ local,
không nằm trong Git. Dọn import trong `pilot_study.py`/`pipeline.py` làm đổi
hash so với freeze-r1; dùng snapshot gốc để tái lập lượt cũ, tạo freeze revision
mới cho thí nghiệm mới. Không sửa hash trong freeze cũ.


## Gói duyệt trước assessment (lịch sử)

`datasets/local/heading-v2-test-r1/review/index.html` có 5 nguồn/25 trang,
55 heading đề xuất trong 104 node draft, form nhập/xuất JSON hai người kiểm
và 10 trang kiểm alignment. Ở thời điểm chuẩn bị chưa mở điểm. Đọc
[hướng dẫn duyệt và release](../../../docs/archive/heading-levels-v2/HEADING_LEVELS_V2_TEST_REVIEW.md).

Module `test_review` bổ sung `packet`, `accept`, `audit`, `finish` quanh scorer
đã freeze; không đổi model/feature/adapter. Chỉ chạy `finish` sau khi có quyết
định duyệt thật và người dùng xác nhận sẵn sàng chấm. Không dùng receipt fixture
hoặc tự đặt tên reviewer. File HTML thường do lệnh `review` tạo không có đầy đủ
form receipt; dùng `test_review packet` cho workflow test.

Pipeline nghiên cứu độc lập database: nguồn PDF → nhãn nguồn → OCR theo engine
→ alignment → feature → LightGBM → decoder → đánh giá theo family.
Xem [kế hoạch](../../../docs/HEADING_LEVELS_V2_PLAN.md).

## Pilot đã gán nhãn và workflow hiện tại

`datasets/local/heading-v2-pilot-r1` đã được nhìn đủ 59 trang và gán 101 heading
quan sát + 1 ancestor ngoài đoạn trích. Có 176 node gồm cả hard negatives/role
khác; 12 annotation là `reviewed`, `complete=true`, **self-review, chưa độc lập**.
Các nhãn cũ được archive; evidence và quyết định source review giữ local.

Pilot vẫn giữ `dev` cho mọi nguồn. Dùng grouped CV để nghiên cứu, không sửa
split sang test mù. Feature hiện tại là `heading-context-v2.3`. Lệnh từ `ai/`:

```powershell
$python = '..\be\.venv\Scripts\python.exe'
$pilot = 'datasets/local/heading-v2-pilot-r1'
& $python -X utf8 -m heading_levels.v2.source_lines $pilot
& $python -X utf8 -m heading_levels.v2.curate $pilot "$pilot/curation/source-review.json"
& $python -X utf8 -m heading_levels.v2 run $pilot --engines mineru paddleocr --timeout 600 --retry
& $python -X utf8 -m heading_levels.v2 align $pilot
& $python -X utf8 -m heading_levels.v2.pilot_study $pilot evaluation_runs/heading-v2-pilot-final02 --baseline evaluation_runs/heading-v2-exploratory04/E1 --external-pages datasets/local/heading-v2-source-samples --ablate-structure
```

Không ghi đè study đã có: chọn tên run mới. Alignment đã tồn tại không tự ghi
đè; khi đổi nhãn/aligner, archive proposal cũ và tạo lại, giữ nguyên bản đã duyệt.
Vintern/Chandra chưa có cohort đầy đủ. External pages là chẩn đoán riêng có
kiểm hash PDF cha, không gộp vào kết quả 59 trang. Không gọi API trả phí.

`mineru_only`/`paddle_only` so sánh chuyển engine trên family giữ ngoài train;
`mixed_baseline` giữ feature v2.0; `mixed_full` thêm ngữ cảnh/lexical chịu lỗi;
`mixed_neutral` bỏ feature engine trực tiếp; `mixed_bbox_dropout` thêm missing
geometry chỉ ở train, với tổng trọng số augmentation không nhân đôi dữ liệu.
`dataset-snapshot.json`, annotation/code snapshots và package versions giúp
truy vết từng study. Final models fit toàn dev sau khi lưu prediction OOF.

Study hoàn tất: `evaluation_runs/heading-v2-pilot-final02`, 24 output thành công
cho 12 nguồn trên MinerU/PaddleOCR. Candidate `mixed_bbox_dropout` có F1 heading
OOF 0.838/0.729 và đúng cấp 0.753/0.556 (MinerU/PaddleOCR); đây là số phát triển
trên nhãn tự kiểm. `mixed_no_rank_dropout` đo phần phụ thuộc bảy feature cấu trúc.
Xem [báo cáo lỗi và ablation](../../../docs/HEADING_LEVELS_V2_PILOT_TRAINING.md).

Runner dùng staging ngắn `tmp/hv2-ocr` để tránh MAX_PATH của thư viện native
Windows; record giữ `artifact_root`. Cache OCR dựa nguồn/config/code OCR,
không bị vô hiệu chỉ vì đổi code nhãn hoặc mô hình heading.

Chạy từ `D:\EduScan\ai`, dùng Python `..\be\.venv\Scripts\python.exe`.
Không dùng Python hệ thống khác vì cần LightGBM/PDF/adapter dependencies hiện có.

```powershell
$python = '..\be\.venv\Scripts\python.exe'
$dataset = 'datasets/local/heading-levels-v2'
& $python -m heading_levels.v2 bootstrap $dataset --include-v1
& $python -m heading_levels.v2 validate $dataset
& $python -m heading_levels.v2 review $dataset --sources bao-tcgd lich-su-10
& $python -m heading_levels.v2 run $dataset --sources dia-li-10 --engines mineru paddleocr vintern chandra --timeout 600
& $python -m heading_levels.v2 align $dataset --sources dia-li-10
& $python -m heading_levels.v2 audit $dataset
& $python -m heading_levels.v2 build $dataset
& $python -m heading_levels.v2 train $dataset "$dataset/derived/heading-context-v2.3/dataset.json" evaluation_runs/heading-v2-run01
& $python -m heading_levels.v2 test $dataset "$dataset/derived/heading-context-v2.3/dataset.json" evaluation_runs/heading-v2-run01
```

`bootstrap` refuse overwrite và chỉ nhập nhãn cũ thành **draft**. Dataset này
chưa đáp ứng quota đa bố cục; nhóm Wikipedia là train phụ, không thay nhóm báo cáo.
Nguồn đã xem gán `development_only`; mọi biến thể cùng family ở cùng split.
Không sửa manifest sau khi khóa split; tạo revision mới nếu thêm nguồn.

## Quy trình annotation

Mở `review/<source_id>/index.html` trên máy: có ảnh trang thật và bbox nhãn.
Chọn node để sửa text/role/parent/depth. Thêm node và click hai góc trên trang
để gán bbox. Export JSON ra file riêng; soát/validate trước khi thay annotation
trong dataset. File export giữ draft/complete=false, không tự nhận đã duyệt.

GT nguồn có root ngầm depth 0; `section_heading` bắt đầu depth 1. Tên tài liệu
là `document_title`, không là section cha. Cha ngoài đoạn phải có node
`context_only`; không đẩy mục con thành mục gốc. Caption/header/footer/nhãn khung
phân biệt với mục nội dung. Nhãn không chắc dùng role `uncertain`.

Ghi `annotator`, người duyệt `reviewer`, `status` và `complete` trung thực. Muốn
`independent_review` cần hai người khác nhau. Người duyệt thứ hai là yêu cầu
chất lượng nghiên cứu, không thể thay bằng việc chạy lại cùng script/agent.

Alignment `proposed` chỉ là gợi ý text+geometry. Duyệt links và `negatives_reviewed`
riêng. Không gán cấp cho block gộp heading-body hoặc nhiều heading khác cấp.
Missing vẫn nằm trong mẫu số metric pipeline. Sau sửa annotation phải tạo lại
alignment theo hash mới, giữ bản cũ để truy vết; lệnh align không ghi đè file.

## Thử nghiệm exploratory

Để kiểm chứng pipeline bằng nhãn cũ khi chưa có nhãn duyệt:

```powershell
& $python -m heading_levels.v2 build $dataset --allow-draft
& $python -m heading_levels.v2 train $dataset "$dataset/derived/heading-context-v2.3/exploratory.json" evaluation_runs/heading-v2-exploratory01
```

Mọi kết quả này ghi exploratory, không phải benchmark độc lập hay bằng chứng
đã đạt v2. `test --allow-exploratory` chỉ dành cho chẩn đoán dữ liệu draft,
không dùng trong báo cáo nghiệm thu. Test mặc định từ chối draft.

E1 retrain feature v1; E2 thêm context; no_engine/no_size là ablation. E3 thử
beam decoder với chi phí nhảy cấp, chọn trên validation. Test là lệnh riêng,
kiểm hash model/dataset và không chạy lại cùng experiment. Không tự triển khai.
`Predictor` là API inference dùng cùng feature extractor, trả xác suất/cấp;
`confidence` là max probability thô, chưa được calibration.

CLI inference độc lập:

```powershell
& $python -m heading_levels.v2 predict evaluation_runs/heading-v2-pilot-final02/final/mixed_bbox_dropout normalized.json predictions.json
```

Không trỏ model exploratory vào ứng dụng production. Test cuối báo cáo B0/B1/B2
trên cùng nguồn/quy ước với model đã freeze. Baseline B2 dùng artifact v1 hiện
có; khi dùng dữ liệu Wikipedia kế thừa, có thể trùng nguồn v1 đã học, nên bảng
exploratory không thay thế so sánh trên nguồn test mới.

Runner chỉ dùng endpoint local, không fallback, không tải model hay khởi động
service tự động. Nó dùng worker subprocess/admission lock đã có, timeout và
cache theo cấu hình/hash. `--retry` lưu attempt mới; không xóa bằng chứng cũ.
Model variants phải kiểm từ record gốc; legacy run ghi unknown, không dùng để
kết luận so sánh bốn engine. Raw artifacts/nội dung nằm trong thư mục Git ignore.

## Đối chứng, ghép fragment, freeze và test khóa

Kết quả và giới hạn: [STATUS](../../../docs/HEADING_LEVELS_V2_STATUS.md). Mỗi lệnh từ chối ghi đè thư mục đã có.

```powershell
$ref = 'evaluation_runs/heading-v2-pilot-final02'
& $python -X utf8 -m heading_levels.v2.compare $pilot $ref evaluation_runs/heading-v2-pilot-compare03
& $python -X utf8 -m heading_levels.v2.structure_study $pilot $ref evaluation_runs/heading-v2-pilot-structure05
& $python -X utf8 -m heading_levels.v2.review_queue packet $pilot "$pilot/review/second-review-r1" --study $ref
& $python -X utf8 -m heading_levels.v2.review_queue agreement "$pilot/review/second-review-r1" decisions.csv
& $python -X utf8 -m heading_levels.v2.demo $pilot $ref evaluation_runs/heading-v2-demo-r1
& $python -X utf8 -m heading_levels.v2.final_test freeze $pilot $ref evaluation_runs/heading-v2-freeze-r1
& $python -X utf8 -m heading_levels.v2.final_test lock datasets/local/heading-v2-test-r1 evaluation_runs/heading-v2-freeze-r1
& $python -X utf8 -m heading_levels.v2.final_test run datasets/local/heading-v2-test-r1 evaluation_runs/heading-v2-freeze-r1 evaluation_runs/heading-v2-test-r1
```

`compare` nạp lại fold models của study tham chiếu (kiểm hash, kiểm tái lập OOF) và chấm B0/B1/B2 qua adapter
v1 công khai, cùng logistic/random forest fit trên đúng fold train. `structure_study` chọn jump cost lồng nhau theo
fold. `freeze` khóa hash model, adapter, luật ghép và mã chấm điểm; sửa một file trên đường chấm sẽ làm `run` từ
chối, cần freeze mới. Gói duyệt mù không tự điền tên người duyệt và không đổi trạng thái nhãn.

## Bổ sung nguồn mới

`register NEW_DATASET_ROOT selection.json` tạo revision riêng, materialize trang
được chọn và ghi hash PDF cha. File selection gồm `dataset_id` và `sources`:

```json
{
  "dataset_id": "heading-v2-pilot-r1",
  "sources": [{
    "source_id": "report-01", "family_id": "report-family-01",
    "path": "local-report.pdf", "pages": [1, 2, 3, 4, 5],
    "domain": "report", "layout": "numbered_single_column",
    "input_kind": "digital", "development_only": false,
    "provenance": {"origin": "local authorized copy", "redistribution": "not_declared"}
  }]
}
```

Đường dẫn PDF tương đối với selection hoặc tuyệt đối. Phải gom đúng family
giữa các ấn bản/scan/excerpt; validator bắt trùng hash và cùng PDF cha, không
tự nhận ra mọi template/sách liên quan. Selection chứa nội dung riêng giữ local.

`prepare-samples NEW_ROOT` tạo hai mẫu first-page đã nhìn nguồn của bài báo/SGK;
chúng là development, self-review, không phải independent GT hoặc đủ pilot.

## Pilot 12 nguồn

Lệnh khởi tạo tạo corpus 12 tài liệu/59 trang/11 family, 3 tài liệu mỗi nhóm,
với annotation draft ở development. R1 đã được gán nhãn source review như phần
đầu hướng dẫn; tạo revision mới vẫn bắt đầu từ draft, không tự mang nhãn reviewed:

```powershell
& $python -m heading_levels.v2 fetch-sources heading_levels/v2/public-source-selection.json datasets/local/heading-v2-public-inbox
& $python -m heading_levels.v2 prepare-pilot datasets/local/heading-v2-pilot-r2
& $python -m heading_levels.v2 review datasets/local/heading-v2-pilot-r2
```

Downloader kiểm TLS, giới hạn 40 MiB/file, giữ lịch sử lỗi, không dùng tài khoản
và không bypass trang không có PDF công khai. Metadata quyền phân phối giữ rõ
trạng thái chưa xác minh nếu nhà xuất bản chưa công bố. Một PDF tải được vẫn
cần kiểm ngôn ngữ, bố cục và phạm vi nội dung trước khi đưa vào train.
