# Bàn giao LightGBM v2 cho Claude

> Tài liệu lưu trữ: mô tả một giai đoạn trước. Trạng thái hiện tại: [STATUS](../../HEADING_LEVELS_V2_STATUS.md); lệnh đang dùng: [README v2](../../../ai/heading_levels/v2/README.md).

Cập nhật: 17/12/2026. Workspace: `D:\EduScan`.

**Bổ sung cuối:** đánh giá 5 nguồn mới đã hoàn tất theo freeze-r1, với nhãn
và alignment do trợ lý tự kiểm. Đọc
[kết quả, lỗi và ranh giới vòng phát triển kế tiếp](../../HEADING_LEVELS_V2_HELDOUT_ASSESSMENT.md)
trước khi tiếp tục. Không chạy lại bộ này như test mù hoặc chọn lại model bằng
điểm của nó. Báo cáo cuối hiện là `outputs/*r4-danh-gia-nguon-moi.docx/.pdf`.

## 1. Ranh giới v1 và phần bổ sung v2

V1 do Claude thực hiện trước đợt này: ứng dụng Scanofy, adapter/normalizer OCR,
bộ dựng cây theo luật kết hợp LightGBM v1, dữ liệu/thí nghiệm Wikipedia và
các luồng LLM, UI, đánh giá OCR đã có. V2 tái sử dụng các thành phần đó;
không nhận chúng là phần xây mới của v2.

Phần bổ sung từ kế hoạch v2:

- Pipeline nghiên cứu `ai/heading_levels/v2/`: contract nguồn/nhãn, validator,
  đăng ký nguồn và chia family, runner OCR, alignment, review UI, feature,
  huấn luyện, decoder thử nghiệm, đánh giá và báo cáo. Không ghi DB ứng dụng.
- Bộ pilot `ai/datasets/local/heading-v2-pilot-r1/`: 12 tài liệu, 59 trang,
  11 family; 3 tài liệu mỗi nhóm SGK, bài báo, báo cáo, pháp luật. Hai bài cùng
  template Đồng Tháp được gom một family. Tất cả vẫn thuộc development.
- Đã đọc ảnh nguồn của toàn bộ 59 trang để hoàn thiện 176 node, gồm 101 heading
  quan sát và 1 ancestor ngữ cảnh. Depth 1/2/3/4 lần lượt 25/58/12/6.
  Phân biệt title, caption, running header, callout và body. Có archive nhãn,
  bằng chứng source lines và trang review; đây là tự kiểm của cùng trợ lý.
- Đã có 24 output hoàn tất: MinerU và PaddleOCR trên cùng 12 nguồn. Thử
  Vintern/Chandra riêng mới có chẩn đoán hạn chế, không đủ cohort bốn engine.
- Feature `heading-context-v2.3`: 55 cột, gồm 29 nền, 12 context, 14 bổ sung
  chịu lỗi OCR/tri thức cấu trúc. Feature extractor không đọc GT.
- Cải thiện alignment chịu mất dấu/khoảng trắng, xử lý cạnh tranh giả giữa
  nhóm block lồng nhau; bảo vệ vùng heading chưa khớp khỏi thành negative.
  Alignment chủ yếu còn là proposal, chưa phải liên kết được duyệt độc lập.
- Huấn luyện trọng số theo family và tần suất lớp, chuẩn hóa khối lượng;
  augmentation thiếu bbox chỉ trên train, bản gốc 0,75 + bản thiếu bbox 0,25.
- Grouped CV 3 fold theo 11 family, các biến thể single/mixed engine,
  engine-feature ablation và structure-feature ablation; lưu snapshot/hash.
- Có beam decoder trong mã, nhưng điểm pilot cuối dùng argmax, `jump_cost=0`.
  Không được gán công cải thiện điểm cho decoder chưa được bật.
- Runner có timeout/provenance/cache, staging ngắn tránh MAX_PATH Windows.
- `be/tests/test_heading_v2.py` có 28 ca; lượt chạy nhóm regression liên quan
  có 93 ca đạt. Không phải 93 ca đều là test mới, không phải toàn test dự án.
- Đã bổ sung tài liệu nghiên cứu và một bản báo cáo Word riêng về kỹ thuật AI.
  V1 production, model đang tích hợp và FE không bị thay bởi candidate v2.

## 2. Nguồn sự thật và đường dẫn cần đọc

Đọc theo thứ tự:

1. `docs/HEADING_LEVELS_V2_PILOT_TRAINING.md`: kết quả pilot mới nhất.
2. `ai/heading_levels/v2/README.md`: workflow và lệnh hiện tại.
3. `ai/heading_levels/v2/ANNOTATION_GUIDE.md`: quy ước role/depth/parent.
4. `ai/evaluation_runs/heading-v2-pilot-final02/protocol.json` và `candidate.json`.
5. `docs/archive/heading-levels-v2/HEADING_LEVELS_V2_IMPLEMENTATION.md`: có cả lịch sử ban đầu;
   không lấy các dòng draft/thiếu nguồn cũ làm trạng thái hiện tại.
6. `docs/HEADING_LEVELS_V2_PLAN.md`: kế hoạch gốc; dòng trạng thái đầu file và
   nhiều mô tả tương lai chưa đồng bộ với triển khai. Không coi là audit mới nhất.
7. `be/app/services/heading_model.py`, `be/app/services/hierarchy.py`,
   `ai/heading_levels/README.md`: hiểu v1 trước khi viết đối chứng.

Artifacts chính:

```text
ai/datasets/local/heading-v2-pilot-r1/
  manifest.json
  split.json
  annotations/
  annotation_history/
  curation/source-review.json
  curation/external-page-alignment.json
  evidence/
  runs/
  alignments/
  reports/source-label-audit.json
  review/index.html

ai/evaluation_runs/heading-v2-pilot-final02/
  protocol.json
  candidate.json
  summary.json
  records.json
  errors.json
  classification.json
  alignment-coverage.json
  paired-deltas.json
  external-pages.json
  dataset-snapshot.json
  manifest-snapshot.json
  annotations/
  code-snapshot/
  fold-0/, fold-1/, fold-2/
  final/mixed_bbox_dropout/model.json
  final/mixed_bbox_dropout/model.txt
```

Dữ liệu nguồn/OCR/model chủ yếu bị Git ignore. Cần cùng workspace hoặc chuyển
artifacts được phép dùng; clone code mới không tự có dữ liệu. Kiểm tra thực tế
trước khi chạy; không tải lại/chạy OCR lại chỉ vì không thấy file trong Git.
Không xóa các lượt exploratory/initial/final trước đó.

## 3. Kết quả hiện tại cần giữ đúng ngữ cảnh

Study đầy đủ mới nhất: `heading-v2-pilot-final02`.
Candidate: `mixed_bbox_dropout`, `deployment_approved=false`.

| Engine | mineru_only F1 | Candidate F1 | Candidate đúng cấp | Candidate đúng cha |
|---|---:|---:|---:|---:|
| MinerU | 0,754 | 0,838 | 0,753 | 0,718 |
| PaddleOCR | 0,065 | 0,729 | 0,556 | 0,340 |

- Đây là prediction ngoài fold trên development đã dùng để phát triển feature;
  chưa là test mù, chưa chứng minh tổng quát hóa bốn engine.
- `mineru_only` là v2 feature cũ retrain cùng fold, không phải v1 production.
- `frozen_wikipedia04` là model nghiên cứu cũ, không phải đối chứng v1 đang
  tích hợp. Không so các điểm khác bộ dữ liệu/quy ước bằng phép trừ trực tiếp.
- Miền yếu nhất là SGK: F1 gộp hai engine khoảng 0,543, đúng cha khoảng 0,313.
- Candidate còn 41 heading bị model bỏ, 21 dự đoán thừa, 14 sai cấp, 38 sai cha,
  1 fragment trùng; nhóm lỗi có thể chồng nhau.
- Gain cao của structural_rank_hint và ablation cho thấy hệ lai phụ thuộc
  đáng kể tri thức cấu trúc thủ công; không mô tả là tự hiểu ngữ nghĩa hoàn toàn.
- Bootstrap F1 MinerU so mineru_only có khoảng chứa 0; không tuyên bố đã có
  cải thiện có ý nghĩa thống kê. Chi tiết nằm trong paired-deltas.json.
- Vintern mới có một trang thành công để chẩn đoán; Chandra chưa có output hợp
  lệ cho cohort cấu trúc. Không trộn với bộ OCR 8 trang lịch sử của báo cáo.

## 4. Prompt để giao Claude thực hiện tiếp

Có thể đưa nguyên phần bên dưới cho Claude trong workspace này:

---

Bạn tiếp tục dự án Scanofy tại D:\EduScan. V1 trước đây do bạn thực hiện;
Codex đã bổ sung pipeline nghiên cứu LightGBM v2 và pilot. Hãy đọc toàn bộ
`docs/archive/heading-levels-v2/HEADING_LEVELS_V2_HANDOFF_CLAUDE.md`, rồi kiểm tra mã và artifacts thật.
Nhiệm vụ là hoàn thiện bằng chứng thực nghiệm của v2 cho đồ án chuyên ngành 2,
không làm lại từ đầu hoặc chỉ trả về một bản kế hoạch.

### A. Xác minh trạng thái và chốt phạm vi

1. Kiểm tra Git working tree, tài liệu và final02; bảo toàn mọi thay đổi chưa
   commit của người dùng. Không reset/clean/ghi đè study, source hoặc nhãn cũ.
2. Lập bảng DONE/PARTIAL/TODO đối chiếu kế hoạch gốc với bằng chứng mới nhất.
   Cập nhật phần trạng thái của plan để người đọc không hiểu nhầm chưa có pilot.
3. Giữ phạm vi kết luận chính ở MinerU/PaddleOCR. Vintern/Chandra là mở rộng
   khi có tài nguyên; không cần thêm deep learning để tăng hình thức đồ án.
4. Xác định metric chính là đúng mục cha end-to-end; giữ F1/đúng cấp/coverage
   và per-domain/per-engine. Chốt protocol và tiêu chí trước đợt test mới;
   không thay tiêu chí sau khi xem điểm. Ngưỡng trong plan gốc chỉ là đề xuất,
   không tự biến thành điều kiện học phần hoặc kết quả đã đạt.

### B. Nâng chất lượng dữ liệu và chuẩn bị kiểm thử mới

1. Audit nhãn nguồn và alignment của pilot, nhất là SGK, cấp 3–4, split và
   hard negatives. Mọi sửa đổi phải có phiên bản/lý do; không đổi GT theo
   output hoặc dự đoán model.
2. Tạo danh sách ca cần thành viên thứ hai duyệt, giao diện/file review và
   công cụ ghi quyết định, đo bất đồng role/depth/parent trước phân xử.
   Bạn được tự kiểm và sửa lỗi có bằng chứng; không tự điền tên người duyệt
   hoặc nâng independent_review. Một lượt Claude kiểm lại không tự thay thế
   việc một người thứ hai đã kiểm thực tế. Nếu chưa có reviewer, tiếp tục
   phần kỹ thuật độc lập và báo đúng mục đang chờ, không dừng toàn dự án.
3. Chuẩn bị revision dataset mới, không sửa split dev của pilot r1. Đề xuất
   thu thập khoảng 8–12 tài liệu thuộc family/template mới cho kiểm thử,
   trải bốn nhóm và ưu tiên SGK/cấp sâu. Đây là mục tiêu thực tế, không là
   ngưỡng đủ mẫu hay đủ đồ án. Dùng nguồn công khai/nguồn được phép dùng,
   kiểm liên hệ nguồn/template và ghi xuất xứ; không nhân bản trang thành
   nguồn độc lập.
4. Nguồn test chưa từng dùng để phát triển hoặc chọn model; loại các nguồn
   đã xem ở pilot và OOD v1 ra khỏi test mới. Người gán nhãn có thể cần xem
   trang nguồn nhưng không được dùng nhãn/lỗi test để điều chỉnh model.
   Khóa nguồn/split/nhãn/cấu hình trước lần chấm cuối, hash và lưu protocol.
   Nếu cần nghiên cứu thêm, dùng train/dev riêng; không xem test để chọn
   feature, tham số, ngưỡng, decoder hoặc mức augmentation.
5. Rà soát sâu các dấu hiệu rò rỉ trước split; sau khi khóa, không dùng test
   để tính class weight hoặc thống kê chuẩn hóa học được. Feature nội tại
   chính tài liệu ở inference vẫn hợp lệ nếu extractor đã chốt từ trước.

### C. Bổ sung đối chứng cùng protocol

1. Dùng chính source GT và source-ID metrics của v2 để chấm:
   - B0: cấp gốc engine.
   - B1: luật.
   - B2: bản tích hợp luật + LightGBM v1 đóng băng.
   - Candidate v2 và các ablation có ý nghĩa.
2. Xử lý rõ khác biệt document title/section/depth giữa v1 và v2 bằng adapter
   đánh giá thống nhất, công khai. Không sửa trọng số v1 hay GT để làm đẹp điểm.
   Không dùng frozen_wikipedia04 thay cho B2. Kiểm tra wrapper B0/B1/B2
   hiện có trước khi tái sử dụng.
3. Bổ sung ít nhất một đối chứng học máy đơn giản, ví dụ hồi quy logistic hoặc
   Random Forest, fit cùng train và chấm cùng nguồn. Preprocessing/scaling
   nếu có chỉ fit train. Chọn tham số bằng dev/CV, không bằng test.
4. So sánh dữ liệu một engine/hai engine, có/không feature engine, có/không
   feature cấu trúc và augmentation trên cùng split. Giữ các mức đã kiểm
   hoặc chọn lại chỉ bằng dev; tránh mở rộng hàng loạt thí nghiệm không cần.

### D. Cải thiện có mục tiêu trên development

1. Ưu tiên lỗi SGK, heading nhiều dòng và sai cha trên PaddleOCR.
2. Thử ghép fragment bằng nội dung/hình học/reading order không dùng GT lúc
   inference, giữ mapping block gốc. Chấm cả ca ghép sai và không ghép.
3. So argmax + stack với decoder cấu trúc đã có, trên cùng model xác suất.
   Chọn tham số decoder trên dev và báo cả sửa sai/sửa đúng thành sai.
   Không bắt buộc bật decoder nếu không tốt hơn. Không ép cây đầy đủ khi
   cha ngoài đoạn hoặc OCR mất heading.
4. Lưu study revision mới, không ghi đè final02. Nếu thêm nguồn/đổi feature,
   tái tạo dataset/alignment theo hash, giữ các bản reviewed và lịch sử.

### E. Đánh giá cuối, demo và báo cáo

1. Khi train/dev và nhãn kiểm thử đã sẵn sàng, freeze candidate + baseline
   và chạy đợt test mới theo protocol. Báo mọi ca đã lên lịch, cả timeout/
   missing/unsupported; không chỉ giữ các trang dễ hoàn tất.
2. Báo per-family, per-engine, per-domain; F1/đúng cấp/đúng cha, lỗi tách/gộp,
   coverage và thời gian có mô tả cách đo. Bootstrap theo family chỉ mang
   tính mô tả nếu ít family; không suy ý nghĩa thống kê từ số block lớn.
3. Báo cáo tách rõ kết quả development đã tối ưu và kết quả test mới. Nếu
   xem test để sửa model, đánh dấu thành dev và cần nguồn test khác.
4. Làm demo nghiên cứu đối chiếu cây baseline/candidate với liên kết trang
   gốc; không cần thay model production. Nếu đề xuất tích hợp sau xác nhận,
   chuẩn bị adapter/feature flag và rollback có kiểm thử, không ghi đè
   cây người dùng hoặc thay artifact mặc định trong bước nghiên cứu này.
5. Cập nhật README, báo cáo thực nghiệm và phần AI của báo cáo đồ án bằng
   số thực tế. Giữ bản Word gốc. Không bịa kết quả bốn engine, nhãn người
   duyệt, rubric LLM hoặc độ đúng ngữ nghĩa từ trích dẫn nguyên văn.

### Cách làm việc và giới hạn

- Làm tuần tự các bước phụ thuộc, chủ động hoàn thành phần đã được phép;
  không dừng chỉ để hỏi xác nhận các thao tác đọc, code, test hoặc tạo
  artifact nghiên cứu có thể đảo ngược. Báo ngắn các phần thực sự bị chặn.
- Không tự gọi API trả phí, cài model lớn, tải lại bộ model, dùng tài liệu
  riêng ngoài phạm vi được phép hoặc xóa artifacts để tiết kiệm dung lượng.
- Dùng môi trường Python hiện có; OCR CPU chạy tuần tự và tái dùng output
  đúng hash/config. Không fallback engine khi đang đo engine cụ thể.
- Không nhận một feature như size proxy là font chính xác; không gọi điểm
  phát triển là test độc lập; không gọi một trang VLM là benchmark engine.
- Chạy kiểm thử phù hợp phần thay đổi. Từ `D:\EduScan\be` có thể dùng:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_heading_v2.py tests/test_hierarchy.py tests/test_hierarchy_v2.py tests/test_hierarchy_metrics.py tests/test_multi_engine.py tests/test_engine_orchestrator.py
```

- Lệnh v2 chạy từ `D:\EduScan\ai` với
  `..\be\.venv\Scripts\python.exe -X utf8 -m heading_levels.v2 ...`.
- Khi kết thúc mỗi chặng, báo: việc đã đổi, bằng chứng/đường dẫn, kết quả,
  giới hạn còn mở và bước tiếp theo. Nếu chưa có reviewer hoặc test đủ chất
  lượng, không tự đánh dấu nghiệm thu để hoàn thành checklist.

Hãy bắt đầu bằng audit trạng thái thật, sau đó triển khai chặng A–C có thể
làm ngay. Tiếp tục D–E khi đủ dữ liệu và điều kiện; giữ ranh giới test đã khóa.

---

## 5. Báo cáo Word đã bổ sung

`outputs/BaoCaoDACN2_23AI049_23AI034.bo-sung-ky-thuat-AI.docx`

Đã bổ sung phát biểu bài toán, LightGBM/softmax/loss, thiết kế dữ liệu/55 feature,
weights/augmentation, protocol/ablation/kết quả pilot và giới hạn kiểm chứng LLM;
giữ bản gốc ở D:\HK8. Chỉ document.xml/settings.xml thay đổi, 20 phần package
còn lại giữ byte-identical; 5 công thức OMML, 7 bảng thêm mới. Chưa render kiểm
phân trang vì không có Word/LibreOffice trong môi trường. Mục lục/danh mục
cần cập nhật fields khi mở Word. Không mô tả file này đã được QA hình thức
toàn bộ hoặc đã có kết quả test mới.

## 6. Điểm kết thúc phù hợp cho đồ án

Ưu tiên dữ liệu được duyệt, test mới, đối chứng, phân tích sai cha và demo
tái lập. Bộ chính thức 48 nguồn/bốn engine là mục tiêu nghiên cứu mở rộng,
không phải quy định nghiệm thu học phần đã được xác minh. Rubric và phạm vi
thống nhất với giảng viên vẫn là căn cứ đánh giá đồ án.
