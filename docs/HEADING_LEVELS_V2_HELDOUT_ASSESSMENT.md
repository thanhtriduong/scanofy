# LightGBM v2 — kết quả hoàn tất và bàn giao ngày 17/12/2026

Đã hoàn tất vòng đánh giá kỹ thuật trên 5 nguồn chưa dùng huấn luyện, giữ
nguyên model, đặc trưng, adapter và luật ghép của `heading-v2-freeze-r1`.
Người dùng yêu cầu trợ lý kiểm và làm tiếp; nhãn cuối và alignment được trợ lý
đối chiếu ảnh nguồn. **Đây là đánh giá với nhãn tự kiểm, chưa có hai người
duyệt độc lập, không phải benchmark nghiệm thu chính thức.**

## Các phần đã hoàn thành

- Đọc lại toàn bộ 25 trang gốc của 5 nguồn, hoàn thiện 104 node, trong đó
  55 heading (16 cấp 1, 32 cấp 2, 7 cấp 3; không có cấp 4).
- Khôi phục tên tài liệu và Điều 4 của Thông tư 32; sửa vùng Điều 6 và một
  nhãn nội dung của Nghị định 81. Giữ lịch sử nhận xét của người dùng.
- Kiểm 10 alignment MinerU/PaddleOCR, sửa 7 liên kết cụ thể theo chữ/vùng
  nguồn, gồm các heading nhiều dòng bị xen dòng thân bài ở cột bên cạnh.
  Hai heading abstract của bài Đà Nẵng bị gộp vào body trên mỗi engine vẫn
  được giữ trong mẫu số; không loại ca khó để nâng điểm.
- Khóa snapshot nhãn, alignment và input trước prediction; chấm 8 phương
  pháp trên 10 output, lưu đủ 80 bộ prediction. Không fit lại hoặc chỉnh ngưỡng.
- Phân tích lỗi, khoảng bootstrap theo family và tạo demo đối chiếu cây từ
  chính prediction đã lưu.
- Cập nhật báo cáo Word r4, xuất PDF 46 trang bằng WPS, cập nhật mục lục,
  danh mục hình/bảng; kiểm trực quan toàn bộ trang. Giữ bản r3 nguyên vẹn.
- Nhóm regression liên quan đạt 127 ca; sau cập nhật cuối, 25 ca riêng cho
  review/assessment tiếp tục đạt. Đây không phải tổng số test của ứng dụng.

## Kết quả chính

Các điểm là macro theo 5 family. Đúng cấp và đúng cha dùng toàn bộ heading
nguồn làm mẫu số; bỏ sót vẫn tính sai. Không cộng kết quả này với pilot OOF.

| Engine | Phương pháp | F1 heading | Đúng cấp | Đúng cha |
|---|---|---:|---:|---:|
| MinerU | B2: luật + LightGBM v1 | 0,945 | 0,960 | 0,960 |
| MinerU | LightGBM v2 đơn lẻ | 0,945 | 0,894 | 0,725 |
| MinerU | Hybrid đã đóng băng | 0,945 | 0,960 | 0,960 |
| PaddleOCR | B2: luật + LightGBM v1 | 0,440 | 0,000 | 0,071 |
| PaddleOCR | LightGBM v2 đơn lẻ | 0,759 | 0,604 | 0,189 |
| PaddleOCR | V2 + ghép / hybrid | 0,804 | 0,641 | 0,275 |

Hybrid dùng nhánh luật trên MinerU nên kết quả giữ nguyên không phải là
thành tích riêng của classifier v2. V2 đơn lẻ chưa đủ cơ sở thay toàn bộ v1.
Trên PaddleOCR, mô hình và ghép dòng cải thiện phát hiện heading, nhưng cấu
trúc cha–con còn yếu.

Ba tiêu chí số học đặt trước đều đạt. Tuy nhiên, chênh lệch đúng cha trên
PaddleOCR là +0,205 với khoảng bootstrap percentile 95% [-0,031; +0,441];
chênh lệch F1 là +0,365 với khoảng [-0,004; +0,734]. Cả hai chứa 0, chỉ có
5 family và nhãn chưa độc lập: không khẳng định ý nghĩa thống kê hay suy ra
điều kiện đạt học phần từ các ngưỡng nghiên cứu này.

## Lỗi quan trọng để trình bày khi bảo vệ

| Nguồn trên PaddleOCR | B2 F1 → hybrid F1 | B2 đúng cha → hybrid đúng cha |
|---|---:|---:|
| Thông tư 32 | 0,000 → 0,957 | 0,000 → 0,333 |
| Nghị định 81 | 0,000 → 0,824 | 0,000 → 0,000 |
| Bài báo Cần Thơ | 0,571 → 0,667 | 0,000 → 0,200 |
| Bài báo Đà Nẵng | 0,828 → 0,667 | 0,353 → 0,176 |
| Báo cáo UNESCO | 0,800 → 0,909 | 0,000 → 0,667 |

Nghị định 81 nhận ra nhiều Điều nhưng bỏ sót heading Chương cần làm cha,
nên F1 khá mà đúng cha bằng 0. Thông tư 32 cũng mất Chương I. Đây là lý do
không dùng accuracy cấp hoặc F1 nhận diện làm đại diện cho chất lượng cây.

Bài báo hai cột bộc lộ lỗi thứ tự đọc: các dòng của một heading có thể bị
xen bởi body ở cột đối diện. Alignment nguồn đã được sửa, còn luật ghép
suy luận giữ nguyên freeze nên không giải quyết hết. Trên MinerU, d)/đ)
hoặc các khoản 2./3. có thể bị nhầm thành mục.

Hybrid có 24 lượt sai cha, 17 lượt bỏ heading, 4 sai cấp, 5 dự đoán thừa và
4 lỗi segmentation. Các nhóm có thể chồng lấp; toàn bộ 24 sai cha ở PaddleOCR.
Hồi quy logistic từng cạnh tranh trên development nhưng sinh 84/152 heading
trên hai bài báo PaddleOCR (nguồn có 10/17); F1 chỉ 0,191/0,178. Phải giữ đối
chứng trên nguồn mới, không chọn thuật toán chỉ từ kết quả pilot.

## Tệp cần dùng

- Báo cáo Word cuối (local): `outputs/BaoCaoDACN2_23AI049_23AI034.ban-nop.docx`.
- PDF cuối (local): `outputs/BaoCaoDACN2_23AI049_23AI034.ban-nop.pdf`.
- `outputs/`, dataset và evaluation runs không nằm trong Git; các liên kết bằng chứng bên dưới cần artifact local tương ứng.
- [Demo 5 nguồn × 2 engine](../ai/evaluation_runs/heading-v2-heldout-agent-review-r1/index.html).
- [Bảng đủ 8 phương pháp](../ai/evaluation_runs/heading-v2-heldout-agent-review-r1/REPORT.md).
- [Số liệu và bootstrap](../ai/evaluation_runs/heading-v2-heldout-agent-review-r1/assessment.json).
- [Snapshot trước prediction](../ai/evaluation_runs/heading-v2-heldout-agent-review-r1/assessment-lock.json).
- [Phân tích từng lỗi](../ai/evaluation_runs/heading-v2-heldout-agent-review-r1/errors.json).
- Audit sửa nhãn: `ai/datasets/local/heading-v2-test-r1/reports/assistant-completion-r1.json`.
- Audit sửa alignment: `ai/datasets/local/heading-v2-test-r1/curation/assistant-alignment-review-r1.json`.

Mã bổ sung: `ai/heading_levels/v2/agent_assessment.py`,
`ai/report/update_docx_heldout_assessment.py` và test tương ứng. Gate human
của `test_review` vẫn từ chối dùng receipt trợ lý thay người duyệt; audit
nhận biết điểm đã mở qua `reports/assessment-exposure.json`.

## Ranh giới hoàn tất và công việc sau đồ án

Vòng hiện tại đã có dữ liệu đa bố cục, nhiều engine, mô hình tự huấn luyện,
đối chứng cùng protocol, ablation, đánh giá nguồn giữ ngoài, phân tích lỗi và
demo truy nguyên. Có thể dùng làm phần thực nghiệm đồ án với các giới hạn
được công bố; quyết định đạt học phần thuộc giảng viên và rubric của trường.

Nếu phát triển tiếp: ưu tiên dữ liệu SGK/cấp 3–4 và duyệt độc lập; sau đó
khôi phục heading tổ tiên, ghép dòng có xét cột và mô hình hóa quan hệ cha–con.
Thử trên development trước, giữ đối chứng luật/logistic/RF; khóa cấu hình rồi
xác nhận trên nguồn mới khác. Chưa có bằng chứng v2 cho cohort Vintern/Chandra.

Không huấn luyện lại bằng 5 nguồn vừa chấm rồi gọi điểm đó là kiểm định mù.
Chúng đã được đánh dấu exposed. Không thay model ứng dụng trong vòng này;
`formal_test=false`, `independent_labels=false`, `models_retuned=false`,
`deployment_approved=false` được giữ rõ trong artifact.
