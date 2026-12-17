# Kế hoạch Heading Levels v2 — dữ liệu đa bố cục, đa engine

Ngày lập: 17/12/2026. Đây là kế hoạch gốc, giữ để đối chiếu phạm vi nghiên cứu.
Pilot 12 nguồn đã hoàn tất nhãn tự kiểm, grouped CV, ablation, đối chứng và freeze;
đánh giá 5 nguồn giữ ngoài cũng đã hoàn tất. Chưa có người duyệt độc lập hoặc bộ
chính thức 48 nguồn. Đọc [trạng thái hiện tại](HEADING_LEVELS_V2_STATUS.md) và
[kết quả heldout](HEADING_LEVELS_V2_HELDOUT_ASSESSMENT.md) thay cho các mô tả tương lai bên dưới.

## 1. Mục tiêu và phạm vi

Khôi phục cây tiêu đề từ output OCR không đồng nhất của MinerU, PaddleOCR,
Vintern và Chandra. Đóng góp nghiên cứu dự kiến: bộ dữ liệu chuẩn độc lập engine,
đặc trưng ngữ cảnh cho LightGBM, và suy luận cấu trúc từ xác suất dự đoán.
Không mặc định mô hình mới tốt hơn; chỉ tích hợp sau khi so sánh có kiểm soát.

V2 tập trung tài liệu tiếng Việt in/số và scan. Chữ viết tay là tập thử mở rộng,
không gộp vào kết luận chính nếu chưa đủ dữ liệu. RAG, knowledge graph và UI học
tập không nằm trong hạng mục này.

Nền tảng tái sử dụng:

- `ai/heading_levels/build.py`: tạo đặc trưng và chia theo tài liệu, nhưng hiện
  nhãn gắn với block MinerU và HTML Wikipedia; không dùng nguyên cách khớp đó cho v2.
- `be/app/services/heading_model.py`: đặc trưng dùng chung train/serve; hiện
  trả cấp bằng argmax và chưa cung cấp độ tin cậy cho caller.
- `ai/heading_levels/train.py`: baseline, ablation và CV theo tài liệu.
- `ai/evaluation`: adapter runner, metadata, hashing và contract chuẩn hóa.
- `ai/heading_levels/ood_eval.py`: đánh giá ngoài miền; bộ bốn tài liệu hiện
  đã được xem để sửa hệ thống nên là development/chẩn đoán, không là test mù mới.

## 2. Câu hỏi nghiên cứu

1. Dữ liệu đa bố cục cải thiện đúng mục cha ngoài Wikipedia bao nhiêu?
2. Đặc trưng dùng chung có tổng quát hóa giữa bốn engine không?
3. Ngữ cảnh heading và decoder cấu trúc có tốt hơn argmax từng block không?
4. Bao nhiêu lỗi xuất phát từ OCR/segmentation, phát hiện heading, và xếp cấp?

## 3. Thiết kế bộ dữ liệu

### 3.1. Quy mô theo hai cổng

| Giai đoạn | Tài liệu gốc | Trang mục tiêu | Cấu phần |
|---|---:|---:|---|
| Pilot thiết kế | 12 | khoảng 60 | 3 tài liệu mỗi nhóm, chạy cả 4 engine trên cùng vùng trang |
| Bộ chính thức | tối thiểu 48 | khoảng 240–384 | tối thiểu 12 tài liệu mỗi nhóm; điều chỉnh theo số family độc lập |

Bốn nhóm: (1) SGK/giáo trình; (2) bài báo khoa học; (3) báo cáo/tài liệu đào tạo;
(4) văn bản pháp luật/quy định có cấu trúc. Wikipedia v1 là nguồn train phụ và
regression riêng, không chiếm phần lớn dữ liệu mới. Không đưa v1 test vào train
nếu vẫn báo cáo regression trên test đó.

Trong từng nhóm chọn ít nhất hai kiểu trình bày, phối hợp một/hai cột, có/không
đánh số, tiêu đề ngắn/dài, khung nội dung, bảng/hình/công thức, header/footer lặp.
Mục tiêu ít nhất 1/3 tài liệu có scan/ảnh thật. Bản raster hóa từ PDF số được
đánh dấu synthetic; không tính là tài liệu gốc mới hoặc scan thật độc lập.

Chọn đoạn liên tục khoảng 5–8 trang có ít nhất hai tầng heading nếu có thể.
Đoạn không có heading vẫn hữu ích làm negative nhưng không thay quota cấu trúc.
Giữ cả heading ngữ cảnh ngoài đoạn và đánh dấu không có quan sát; không buộc
một mục con ở trang đầu đoạn trở thành mục cấp cao nhất.

Các số trên là mục tiêu thu thập, không phải số liệu đã có. Sau pilot đo giờ
gán nhãn, thời gian/RAM OCR và phân bố cấp rồi chốt quy mô; không suy thời gian
48 tài liệu từ throughput MinerU sang VLM CPU.

### 3.2. Kiểm kê nguồn trước khi thu thập thêm

Kiểm kê `ai/datasets/local/{digital,sgk10,mdpbench-vi20-v1,ood-headings}` và v1:
file/hash, xuất xứ, quyền sử dụng, bố cục, phạm vi trang, tài liệu có đủ ngữ cảnh
cây không, nhãn đã duyệt chưa. MDPBench trang rời có thể dùng stress test OCR,
không tự coi là cây chương–mục hoàn chỉnh. Bốn tài liệu OOD đã xem chỉ dùng dev.

Chỉ tái sử dụng file phù hợp với quyền truy cập/sử dụng hiện có. Ghi URL nguồn,
phiên bản/ngày tải và khả năng phân phối; không coi việc đọc được là quyền
phát hành lại. File nguồn và nội dung riêng giữ local theo `.gitignore` hiện tại.

### 3.3. Hai lớp nhãn độc lập

**Lớp A — ground truth trên nguồn:** cây heading chuẩn do người gán trên PDF/ảnh,
không dựa vào cấp engine dự đoán. Một heading có ID bền vững, text nguyên văn,
parent ID, role, depth và một hoặc nhiều vùng bbox/trang. Gán trước khi hiện
gợi ý engine nếu có thể, để giảm lệch theo output OCR.

Quy ước nhãn:

- Root là tài liệu, depth 0; tên tài liệu có role `document_title` riêng, không
  ép tên tài liệu là heading cha của mọi mục trong nội dung.
- Heading cấu trúc có depth từ 1 và parent rõ ràng; cho phép parent ngoài đoạn
  quan sát, giữ tham chiếu ngữ cảnh và phân biệt chỉ số chấm có thể quan sát.
- Lưu depth thật, không gộp mọi cấp sâu vào 4 trong nhãn nguồn. Pilot quyết định
  miền lớp huấn luyện; nếu chưa đủ mẫu cấp sâu thì báo unsupported, không âm thầm gộp.
- Phụ lục/tài liệu tham khảo có thể là section; caption, header/footer, dòng
  mục lục, câu mở đầu in đậm và nhãn khung không mặc định là section heading.
- `role` phân biệt `section_heading`, `document_title`, `callout_title`,
  `caption`, `running_header`, `toc_entry`, `body`, `other`, `uncertain`.
- Heading nhiều dòng là một đơn vị ngữ nghĩa; số và tên bài tách dòng vẫn
  cùng một heading nếu nguồn thể hiện như vậy.
- Nhãn không chắc lưu `uncertain` và lý do, chờ phân xử; không biến thành negative.

**Lớp B — alignment theo engine:** ánh xạ heading nguồn ↔ output block, hỗ trợ
1–1, 1–n, n–1, missing và ambiguous; lưu phương pháp/điểm gợi ý/trạng thái duyệt.
Khớp tự động dùng text, trang, bbox và thứ tự; không chỉ chuỗi giống nhau.

- Block heading thuần đã duyệt được dùng cho bài toán xếp cấp.
- Heading bị gộp với body hoặc nhiều heading khác cấp không nhận một nhãn cấp
  giả; loại khỏi tập cấp thuần nhưng giữ trong mẫu số lỗi end-to-end.
- Heading bị tách có thể ghép bằng preprocessor engine-neutral; lưu block ID
  gốc. Đánh giá có/không ghép, không sửa thủ công output ở tập test.
- Heading bị mất hoàn toàn vẫn là false negative end-to-end.
- Negative phải được xác nhận không giao vùng heading; câu ngắn/in đậm, caption,
  header/footer, mục lục và nhãn khung là hard negatives quan trọng.

### 3.4. Contract dự kiến

| Artifact | Trường chính |
|---|---|
| Manifest nguồn | `source_id`, `family_id`, hash, nguồn/quyền sử dụng, nhóm, layout, trang chọn, digital/scan/synthetic |
| Annotation | `annotation_version`, `heading_id`, `role`, `text`, `parent_id`, `depth`, `regions`, trạng thái/người duyệt |
| Engine run | `run_id`, `source_id`, engine/checkpoint/quantization, adapter/normalizer version, input hash, raster config, prompt/config hash, thời gian, lỗi |
| Alignment | `run_id`, `heading_id`, `block_ids`, `relation`, trạng thái duyệt, lý do loại |
| Feature rows | source/family/run/block IDs, label/role, feature version, split, sample weight |

Đường dẫn dự kiến:

```text
ai/datasets/local/heading-levels-v2/
  manifest.json
  split.json
  sources/<source_id>/source.pdf
  annotations/<source_id>.json
  runs/<source_id>/<engine>/<run_id>/normalized.json
  alignments/<source_id>/<run_id>.json
  derived/<feature_version>/blocks.parquet
  reports/{coverage,label-audit,alignment-audit,dataset-card}.md
```

Schema, hướng dẫn, code và báo cáo tổng hợp có thể commit; nguồn/annotation
chứa nội dung và artifact OCR giữ local. Không đưa khóa hoặc cấu hình bí mật
vào metadata. Những tên file/module ở đây là thiết kế, chưa phải công cụ đã có.

### 3.5. Quy trình gán nhãn và QA

1. Viết guideline với ví dụ khó; thử trên 2 tài liệu trước khi gán cả pilot.
2. Gán cây trên nguồn; kiểm parent cycle, depth, bbox, thứ tự và ID.
3. Người thứ hai duyệt độc lập toàn bộ test, nhãn mơ hồ/cấp hiếm và ít nhất
   20% train/dev, chọn có phân tầng theo nhóm/cấp. Nếu chưa có người thứ hai,
   ghi rõ single-review và chưa tuyên bố nhãn được kiểm duyệt độc lập.
4. Đo đồng thuận heading/parent/depth trước phân xử; lưu thay đổi và lý do.
5. Khóa GT rồi mới duyệt alignment từng engine; không sửa GT để khớp engine.
6. Kiểm kê cả thiếu/gộp/tách/loại; công bố coverage thay vì chỉ chấm mẫu dễ.

## 4. Chạy OCR đa engine có kiểm soát

Pilot dùng 12 tài liệu trên cả bốn engine, cùng phạm vi trang. Cung cấp đầu vào
phù hợp adapter nhưng giữ cùng nội dung nguồn: VLM có thể dùng raster cố định;
MinerU có thể đọc PDF gốc. Ghi rõ khác biệt transport/preprocessing, không gọi
đây là so sánh inference đồng nhất nếu đầu vào khác nhau.

Chạy tuần tự trên CPU, timeout/giới hạn ảnh/token rõ ràng; cache theo hash nguồn
và toàn bộ cấu hình, resume theo run ID. Không ghi DB ứng dụng, không reprocess
tài liệu người dùng. Không tự fallback khi đo một engine cụ thể; lỗi vẫn thuộc
engine đó. Chandra phải ghi đúng variant CPU GGUF/Q4 và projector, Vintern ghi
checkpoint/revision. Không chỉ ghi tên họ mô hình.

Sau pilot: mục tiêu MinerU/PaddleOCR phủ bộ chính; VLM phủ tập paired cố định
ít nhất 12 tài liệu hoặc mở rộng nếu ngân sách CPU cho phép. Báo cáo riêng:

- Full cohort mỗi engine: toàn bộ mẫu đã lên lịch, gồm lỗi/timeout.
- Common cohort: cùng mẫu đã hoàn tất ở đủ engine, kèm tỷ lệ coverage.
- Model-only cohort: heading thuần align được, dùng phân tích xếp cấp.

Không nhân 12 nguồn × 4 output thành 48 tài liệu độc lập. Không suy kết quả
four-engine pilot thành kết luận trên toàn bộ 48 nguồn.

## 5. Chia tập và chống rò rỉ

- Mục tiêu khoảng 2/3 train, 1/6 validation, 1/6 test; với 48 family độc lập
  tương ứng 32/8/8. Tỷ lệ được điều chỉnh để giữ group, không ép số đẹp.
- `family_id` gom cùng sách/chương, ấn bản liên quan, bản digital/scan, cùng
  template gần trùng và mọi output engine. Một family chỉ ở một split.
- Hash và kiểm trùng text/layout hỗ trợ kiểm tra; người duyệt kiểm liên hệ nguồn.
- Chia có phân tầng nhóm/bố cục khi đủ family; khóa seed, manifest và split
  trước chọn feature/hyperparameter. Giữ mọi phiên bản augmentation ở train.
- Không dùng test cho early stopping, chọn ngưỡng, calibrate hoặc sửa decoder.
- Group CV chỉ trên train/dev; benchmark cuối chạy test đã khóa. Nếu đã dùng
  test để sửa mô hình, đánh dấu test thành dev và tạo test mới.
- Bộ kiểm thử mới cần có nguồn/template chưa xem. Bộ OOD cũ giữ regression.

## 6. Mô hình và thí nghiệm v2

### 6.1. Chuẩn hóa nhiệm vụ

Giữ baseline hai tầng luật + LightGBM hiện tại. Thử classifier phát hiện heading
riêng để xử lý trường hợp engine gắn nhầm heading thành paragraph/header; không
thay thế luật trước khi có bằng chứng. Candidate generation phải được đo recall,
không chỉ đưa các block engine gọi là heading vào mô hình.

Role document title/callout và depth section là hai loại nhãn khác nhau. Chốt
cách mô hình hóa sau pilot: role/detection trước, rồi level classifier trên
section. Lưu xác suất thay vì chỉ argmax. Engine-native level/type là tín hiệu
phụ, có ablation; `engine_id` chỉ là biến thử nghiệm, không mặc định cần thiết.

### 6.2. Nhóm đặc trưng

- Giữ baseline bbox/text/size proxy và numbering; thêm cờ missing thay vì coi
  thiếu bbox là giá trị quan sát bình thường.
- Chuẩn hóa khoảng cách theo chiều cao dòng/body và vùng cột; không lấy block
  liền trước theo reading order làm hàng xóm hình học nếu nằm cột khác.
- So ứng viên với heading lân cận: tỷ lệ kích thước, chênh indent, kiểu numbering,
  khoảng cách và lượng body ở giữa; ở inference không dùng nhãn heading thật.
- Độ lặp style trong tài liệu, header/footer lặp, độ gần hình/bảng và khung.
- Size proxy hiện phụ thuộc số ký tự/bbox; đo độ nhạy khi OCR sai chữ, split/merge
  hoặc bbox nhiễu. Augmentation chỉ train và theo mức nhiễu quan sát được.
- Không dùng node/cấp/cây GT hoặc output dựng bằng GT làm feature. Feature
  cần heading dự đoán phải dùng dự đoán out-of-fold khi tạo train.

### 6.3. Decoder cấu trúc

Baseline là argmax + stack. Bản thử nghiệm dùng xác suất cấp, quan hệ style,
numbering và chi phí chuyển cấp để chọn chuỗi bằng dynamic programming hoặc
beam search. Chọn giải pháp đơn giản sau khi định nghĩa state/chi phí.

Ràng buộc mềm cho nhảy cấp vì nguồn cắt trang/mất heading có thể thiếu cha.
Document root/title xử lý tách biệt; không ép mọi cây bắt đầu từ title nhìn thấy.
Đo tốc độ và mức sửa sai/sửa đúng thành sai. Decoder không giải quyết được
heading đã bị OCR mất; vẫn tính lỗi đó trong kết quả pipeline.

### 6.4. Ma trận thí nghiệm tối thiểu

| ID | Phương pháp | Mục đích |
|---|---|---|
| B0 | Cấp gốc từng engine | Baseline đầu vào |
| B1 | Luật hiện tại | Baseline heuristic |
| B2 | Hai tầng v1 đóng băng | Baseline đang tích hợp |
| E1 | Retrain LightGBM, feature v1, dữ liệu v2 | Hiệu quả dữ liệu |
| E2 | E1 + ngữ cảnh | Hiệu quả feature |
| E3 | E2 + decoder | Hiệu quả cấu trúc |

Ablation: bỏ engine features; bỏ size proxy; bỏ context; bỏ decoder; train
single-engine so với mixed-engine trên cùng nguồn. Thử giữ một engine khỏi
train khi đủ dữ liệu, đánh giá trên nguồn test độc lập của engine đó.
Giới hạn tổng trọng số theo source/family để tài liệu có nhiều block hoặc
nhiều engine không tự chi phối loss. Dùng class weights nếu validation ủng hộ.

## 7. Đánh giá và tiêu chí quyết định

Metric chính: đúng mục cha end-to-end, trung bình theo tài liệu/family để tránh
tài liệu dài chi phối. Missing heading tính sai; parent cần đối chiếu qua ID
nguồn, không qua vị trí block riêng từng engine. Báo cáo cả heading detection
P/R/F1, macro-F1 cấp, level accuracy trên heading align được, depth accuracy,
coverage, segmentation failures và runtime. Báo cáo per-engine/per-domain,
micro và macro riêng; khoảng tin cậy bootstrap theo family, không theo block.

Nếu parent nằm ngoài vùng quan sát, báo riêng phần evaluable và contextual;
không tự quy thành root để tăng điểm. Chấm engine và mô hình trên cùng GT,
cùng quy ước role/depth; không lấy số từ các báo cáo v1 khác quy ước để trừ nhau.

Mục tiêu lựa chọn trên validation (đề xuất, chốt sau pilot trước test):

- Tăng ít nhất 5 điểm phần trăm parent accuracy macro so với B2 trên dữ liệu mới.
- Detection F1 không giảm quá 1 điểm phần trăm; không bỏ qua regression theo
  domain/engine và công bố khoảng bất định nếu mẫu nhỏ.
- Audit split/GT/alignment qua; công bố rõ lỗi và coverage đủ bốn engine pilot.
- Decoder có giá trị bổ sung qua ablation; nếu không cải thiện thì giữ E2.

Các mức này là mục tiêu, không bảo đảm kết quả. Không đạt vẫn có thể báo cáo
nghiên cứu trung thực; không thay v1 đang chạy chỉ để mang tên v2.

## 8. Các batch triển khai và đầu ra

| Batch | Công việc | Đầu ra / điều kiện kết thúc |
|---|---|---|
| 0 | Kiểm kê nguồn, snapshot baseline/config, kiểm độc lập dữ liệu | Inventory, danh sách 12 nguồn pilot và family map |
| 1 | Contract, guideline, validator, nhãn mẫu 2 tài liệu | Kiểm role/parent/depth/bbox/split chạy được; xử lý rõ ca khó |
| 2 | Gán nhãn pilot 12 nguồn; runner bốn engine và alignment | GT pilot, ledger run/lỗi, alignment audit, đo thời gian/RAM |
| 3 | Sửa guideline rồi khóa; thu thập bộ chính và chia tập | Dataset card, split khóa, báo cáo QA và coverage |
| 4 | E1/E2, feature dùng chung train/serve, ablation | Kết quả validation tái lập, error analysis theo nguồn/engine |
| 5 | E3, chọn ngưỡng và phiên bản trên validation | So sánh decoder; chốt cấu hình trước mở test |
| 6 | Test khóa, báo cáo, tích hợp opt-in và regression | Model card, metrics, failure cases, artifact hashes, rollback |

Ước lượng ban đầu 5–7 tuần: tuần 1 batch 0–1; tuần 2 pilot; tuần 3–4 dữ liệu
chính; tuần 5 mô hình; tuần 6 decoder/đánh giá; tuần 7 dự phòng/tích hợp. Đây là
ước lượng cho người thực hiện có thời gian gán nhãn và reviewer hỗ trợ, phải
cập nhật sau pilot; không cam kết thời gian CPU hay nguồn dữ liệu chưa có.

## 9. Thay đổi mã dự kiến và nghiệm thu tích hợp

Thêm workspace `ai/heading_levels/v2/` hoặc package tương đương cho manifest,
annotation validation, runner, alignment, split, feature build, train/evaluate
và decoder; không ghi đè pipeline/artifact v1. Chọn tên module thực tế ở batch 1.

Backend giữ một hàm feature versioned dùng chung train/serve. Artifact model
đi kèm feature order, label map, split/dataset hash, config và metric. V2 opt-in,
v1 làm fallback khi artifact thiếu/không hợp contract. Giữ provenance và
fingerprint tree, không tái dựng cây hoặc chạy OCR của người dùng tự động.

Kiểm tra có ý nghĩa: validator bắt leakage/cycle/annotation hỏng; feature parity
train/serve; decoder với chuỗi/parent khó; metric alignment 1–n và missing;
backend tree regression và một browser flow dựng/mở nguồn cây nếu tích hợp UI.
Không gọi API trả phí trong việc lập kế hoạch hoặc kiểm tra hợp đồng dữ liệu.

## 10. Hành động đầu tiên sau kế hoạch

Thực hiện batch 0–1 trước: kiểm kê nguồn local, tạo schema/guideline/validator,
chọn 12 nguồn pilot và gán mẫu 2 nguồn. Chưa chạy hàng loạt bốn engine hoặc
huấn luyện lại trước khi nhãn và split có contract rõ ràng. Không coi các mục
trong kế hoạch này là công việc đã hoàn thành.
