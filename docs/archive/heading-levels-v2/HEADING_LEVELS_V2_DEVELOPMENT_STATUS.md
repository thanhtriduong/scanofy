# Heading Levels v2 — audit development trước heldout (lịch sử)

> Trạng thái tại thời điểm trước đánh giá 5 nguồn mới. Đọc [STATUS hiện tại](../../HEADING_LEVELS_V2_STATUS.md) để theo dõi kết quả cuối. Các kiểm tra byte/hash bên dưới chỉ áp dụng cho mã tại thời điểm audit.

Cập nhật: 17/12/2026 (Claude, tiếp nối bàn giao Codex). Mọi số dưới đây là **development, out-of-fold**
trên pilot r1 (12 tài liệu, 11 family, nhãn nguồn tự kiểm). Chưa có test mới, chưa có người duyệt thứ hai.

## 1. Audit trạng thái (chặng A)

Đã kiểm trực tiếp: code v2 hiện tại khớp byte với `code-snapshot` của final02 (21/21 file, gồm
`backend-heading_model.py`); 26 record OCR (24 hoàn tất, 1 failed, 1 interrupted của MinerU, run mới nhất được
chọn); validator chạy qua 12 nguồn/12 annotation `reviewed`, `formal_dataset_ready=false`; kiểm cấu trúc nhãn
(depth–parent, đánh số con–cha, khoảng trống đánh số, node không vùng) cho **0 cờ**. Nạp lại fold models của final02
cho lại đúng điểm OOF của 7 biến thể (sai lệch < 1e-9).

| Hạng mục kế hoạch gốc | Trạng thái | Bằng chứng |
|---|---|---|
| Contract nguồn/nhãn, validator, family split | DONE | `ai/heading_levels/v2/data.py`, `be/tests/test_heading_v2.py` |
| Pilot 12 nguồn/59 trang, 4 nhóm | DONE (dev) | `ai/datasets/local/heading-v2-pilot-r1/manifest.json` |
| Gán nhãn nguồn | PARTIAL | 176 node, self-review cùng agent; chưa có người thứ hai |
| Duyệt độc lập ≥20% + toàn bộ test, đo đồng thuận | TODO (chờ người) | gói duyệt mù `review/second-review-r1/` đã sẵn |
| Runner 4 engine | PARTIAL | MinerU/PaddleOCR đủ 24 output; Vintern 1 trang, Chandra chưa có |
| Alignment theo engine | PARTIAL | tự động `proposed`; 27 ca không phải 1–1 điểm cao đã đưa vào hàng đợi duyệt |
| E1/E2 + ablation engine/size/context/augmentation | DONE (dev) | `evaluation_runs/heading-v2-pilot-final02/` |
| B0/B1/B2 cùng protocol | DONE (dev) | `evaluation_runs/heading-v2-pilot-compare03/` |
| Đối chứng học máy đơn giản | DONE (dev) | logistic, random forest trong compare03 |
| E3 decoder cấu trúc | DONE (dev), không bật | `evaluation_runs/heading-v2-pilot-structure05/` |
| Ghép fragment heading | DONE (dev) | `ai/heading_levels/v2/fragments.py`, structure05 |
| Bộ chính thức 48 nguồn | TODO, ngoài phạm vi đợt này | — |
| Test mới khóa | PARTIAL | freeze + lock/run có sẵn; chưa có nguồn/nhãn test |
| Demo đối chiếu cây | DONE (dev) | `evaluation_runs/heading-v2-demo-r1/index.html` |
| Tích hợp production | Không làm (đúng yêu cầu) | `deployment_approved=false` |

Phạm vi kết luận chính: MinerU và PaddleOCR. Metric chính: **đúng mục cha end-to-end** (heading bị bỏ sót tính sai),
macro theo family, báo riêng từng engine; kèm F1 heading, đúng cấp, coverage, theo domain và thời gian.

## 2. Hàng đợi duyệt và chuẩn bị test mới (chặng B)

- `python -m heading_levels.v2.review_queue packet <dataset> <out> --study <study>` tạo gói **duyệt mù**: người duyệt
  xem ảnh trang có khung vùng nhãn và chữ, tự chọn role/depth/mục cha; nhãn của người gán đầu bị ẩn. Pilot r1:
  93 ca nhãn (44 SGK, 18 depth ≥3, 52 vai trò dễ nhầm như callout/caption/header, 1 ancestor ngữ cảnh, 16 mẫu
  ngẫu nhiên phân tầng 20% phần còn lại) và 27 ca alignment (19 split, 8 one-to-one điểm thấp/chưa duyệt).
- `review_queue agreement <packet> decisions.csv` tính đồng thuận role (kèm Cohen kappa), depth, mục cha **trước
  phân xử**. Công cụ từ chối tên trống, tên người gán đầu hoặc tên agent (Codex/Claude/…); không sửa annotation,
  không nâng `independent_review`. Chưa có quyết định nào của người thứ hai.
- Nguồn test mới: đề xuất 8–12 tài liệu ở family/template chưa dùng, ưu tiên SGK và cấp sâu: SGK lớp khác bộ
  (Cánh Diều, Chân trời sáng tạo — không dùng Kết nối tri thức đã có ở pilot), tạp chí khoa học khác ĐH Đồng Tháp
  và Tạp chí Giáo dục, báo cáo của tổ chức khác UNICEF Việt Nam, văn bản pháp quy dạng Nghị định/Thông tư/Quy chế
  (có Chương–Mục–Điều). Luật của Quốc hội có template chung với hai luật pilot nên chỉ dùng khi ghi rõ rủi ro đó.
  Cần tải PDF công khai bằng `fetch-sources` (chưa tải: chờ người dùng đồng ý danh sách URL), rồi `register`
  thành revision mới với split `test`; không đụng split dev của r1.
- Danh sách loại trừ nằm trong `freeze.json`: 11 family pilot, hash PDF cha, bốn nguồn OOD v1, Wikipedia của v1 và
  các template nêu trên. `final_test.py` từ chối test có family/PDF cha trùng, nhãn draft/chưa hoàn tất, nguồn
  `development_only`, split khác `test`, hoặc bất kỳ thay đổi nào sau `lock`.

## 3. Đối chứng cùng protocol (chặng C)

`evaluation_runs/heading-v2-pilot-compare03` (`python -m heading_levels.v2.compare`). Cùng 3 fold family, cùng
nhãn nguồn, alignment và `score_source` của final02. Logistic/random forest fit trên đúng fold train với cùng
augmentation, trọng số; one-hot/scaling fit chỉ trên train; tham số cố định trước, không tinh chỉnh.

Adapter v1 thống nhất (`v1-unified-adapter-1`, ghi trong summary): một dự đoán cho mỗi node v1 tại block đầu
(block v1 gộp vào node, như "Bài 1"+tên bài, nhận 0); callout không là section; block `title` của engine mà v1 coi
là chữ thường là tên tài liệu, còn "Chương 4"/"Phần I" vẫn là section; depth = 1 + số tổ tiên section trong cây v1.
B0 xếp hạng dày đặc cấp engine. Wrapper cũ được giữ song song (`*_legacy`) để thấy tác động adapter.

| Phương pháp | MinerU F1 | MinerU đúng cha | MinerU đúng cấp | Paddle F1 | Paddle đúng cha | Paddle đúng cấp |
|---|---:|---:|---:|---:|---:|---:|
| B0 cấp engine | 0.846 | 0.203 | 0.203 | 0.000 | 0.000 | 0.000 |
| B1 luật | 0.917 | 0.750 | 0.757 | 0.203 | 0.079 | 0.073 |
| B2 v1 tích hợp (luật + LightGBM v1) | 0.917 | 0.750 | 0.734 | 0.203 | 0.079 | 0.073 |
| B2 wrapper cũ (tham chiếu) | 0.888 | 0.678 | 0.664 | 0.203 | 0.079 | 0.073 |
| Hồi quy logistic | 0.957 | 0.664 | 0.795 | 0.733 | 0.411 | 0.653 |
| Random forest | 0.883 | 0.749 | 0.768 | 0.622 | 0.181 | 0.483 |
| v2 mineru_only | 0.754 | 0.310 | 0.539 | 0.065 | 0.064 | 0.083 |
| v2 mixed_full | 0.783 | 0.404 | 0.710 | 0.717 | 0.229 | 0.508 |
| v2 candidate mixed_bbox_dropout | 0.838 | 0.718 | 0.753 | 0.729 | 0.340 | 0.556 |
| v2 mixed_no_rank_dropout | 0.761 | 0.412 | 0.542 | 0.635 | 0.188 | 0.456 |

Đọc kết quả:

- **Trên MinerU, luật v1 không thua candidate v2**: đúng cha 0,750 so với 0,718; F1 0,917 so với 0,838 (bootstrap
  family của chênh lệch F1 candidate−B2: −0,079 [−0,160; −0,008]). Lợi thế của candidate nằm ở PaddleOCR, nơi
  engine không gắn loại heading nên luật v1 gần như không thấy heading (F1 0,203).
- Ở v1, LightGBM v1 không đổi cây so với luật thuần trên pilot (đúng cha bằng nhau, đúng cấp thấp hơn 0,023).
- **Hồi quy logistic chưa tinh chỉnh cạnh tranh với LightGBM**: trên PaddleOCR đúng cha 0,411 so với 0,340, đúng cấp
  0,653 so với 0,556; trên SGK (gộp hai engine) đúng cha 0,485 so với 0,313, F1 0,788 so với 0,543. Với 11 family,
  không thể kết luận LightGBM là lựa chọn mô hình tốt hơn; cần kiểm trên test mới (logistic đã được đóng băng).
- Thời gian suy luận trung bình mỗi tài liệu 5 trang (không gồm OCR, máy này): luật 0,011 s, B2 0,014 s,
  LightGBM 0,023 s, logistic 0,026 s, random forest 0,081 s.

## 4. Cải thiện có mục tiêu trên development (chặng D)

`evaluation_runs/heading-v2-pilot-structure05` (`python -m heading_levels.v2.structure_study`); structure04 là
lượt trước khi sửa lỗi ghép số trong bảng, giữ lại để truy vết.

- **Ghép fragment** (`fragments-v1.1`, chỉ dùng chữ OCR, bbox, thứ tự đọc): tiền tố trần "Bài 1/Chương 4/Chủ đề 1"
  + dòng chữ hoa bên cạnh/bên dưới; tiêu đề chữ hoa nhiều dòng; heading đánh số xuống dòng ngắn không dấu câu.
  Khôi phục 15/15 heading section bị tách trên PaddleOCR và 4/4 trên MinerU; 0 ca ghép sai chạm section; 3 ca ghép
  sai khác (tên tài liệu Việt+Anh liền nhau, keywords, dấu công văn); 40 ca chỉ nối dòng body chưa gán nhãn.
  Candidate + ghép trên PaddleOCR: F1 0,729→0,743, đúng cha 0,340→0,376, đúng cấp 0,556→0,569; sửa 3 cha,
  2 heading, không làm hỏng ca nào; SGK PaddleOCR đúng cha 0,247→0,379. MinerU không đổi. Logistic + ghép thì
  xấu đi (21 cha bị làm sai) nên ghép không phải cải tiến chung cho mọi model.
- **Decoder beam** trên cùng xác suất, jump cost chọn lồng nhau (chọn trên OOF của hai fold kia cho fold đang chấm):
  với candidate, MinerU đúng cha 0,718→0,706, PaddleOCR không đổi; sửa 1/làm hỏng 1 cha. Không bật decoder.
- **Routing** (`hybrid_r1`): engine gắn ≥2 block heading/title → luật v1; còn lại → candidate v2 sau ghép fragment.
  MinerU 0,920/0,750/0,757, PaddleOCR 0,743/0,376/0,569 (F1/đúng cha/đúng cấp). So với B2: PaddleOCR đúng cha
  +0,297 [−0,018; 0,548], MinerU +0,000 [−0,068; 0,068]. Quy tắc này được chọn **sau khi** xem compare03 trên
  cùng dev, nên chỉ là giả thuyết cần test mới xác nhận.
- Lỗi còn mở: SGK MinerU của candidate (đúng cha 0,379) do bài tập 3.1–3.4 bị coi là mục cấp 2 và "Bài 5" bị OCR
  tách khỏi tên bài; nhãn 2.1/2.2 trong khung Tư liệu; báo cáo PaddleOCR đúng cha chỉ 0,167.

## 5. Đóng băng và test (chặng E)

`evaluation_runs/heading-v2-freeze-r1/freeze.json` (`final_test freeze`), lập **trước khi có nguồn/nhãn test**:
hash candidate final02, logistic/random forest fit lại trên toàn dev, model v1, adapter, `fragments-v1.1`, 12 file
mã trên đường chấm điểm; metric chính, các phép so sánh và tiêu chí đặt trước:
`hybrid_r1` được coi là ủng hộ nếu đúng cha ≥ B2 + 0,05 trên PaddleOCR, ≥ B2 − 0,02 trên MinerU và F1 MinerU không
thấp hơn B2 quá 0,01. Đây là tiêu chí nghiên cứu tự đặt, không phải điều kiện học phần.

Quy trình test: tạo revision mới → OCR MinerU/PaddleOCR (`run`) → gán nhãn nguồn và duyệt → `align` →
`final_test lock` → `final_test run` (chỉ một lần; báo mọi ca đã lên lịch, ca failed/timeout giữ toàn bộ heading
trong mẫu số). Đã chạy thử đường ống trên một bản sao giả trong thư mục tạm; không có kết quả test thật.

Demo: `evaluation_runs/heading-v2-demo-r1/index.html` (GT, B2, candidate, hybrid_r1 cho 24 cặp tài liệu × engine,
link trang nguồn). Không thay model production, không ghi cây người dùng.

## 6. Giới hạn còn mở

1. Không có người duyệt thứ hai: nhãn và alignment là self-review của cùng agent.
2. Chưa có test mới; mọi số trên là development, nhiều quyết định (feature v2.3, ghép, routing) đã nhìn dữ liệu này.
3. 11 family: khoảng bootstrap rộng, chỉ mang tính mô tả.
4. Vintern/Chandra không có cohort; kết luận giới hạn ở MinerU/PaddleOCR.

Kiểm thử: `be/tests/test_heading_v2_compare.py` (9 ca mới). Nhóm regression của handoff + file mới: 102 ca đạt.
