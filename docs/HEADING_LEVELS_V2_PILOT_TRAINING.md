# LightGBM v2 — nhãn pilot và phân tích chuyển miền giữa các engine

**Trạng thái: thí nghiệm phát triển có nhãn nguồn tự kiểm; chưa là benchmark độc lập hoặc model production.**

> Cập nhật sau đối chứng cùng protocol ([STATUS](HEADING_LEVELS_V2_STATUS.md)): với adapter v1 thống nhất, luật v1
> (B1/B2) đạt F1 0,917 và đúng cha 0,750 trên MinerU, không thấp hơn candidate dưới đây; lợi thế của candidate nằm ở
> PaddleOCR. Hồi quy logistic chưa tinh chỉnh cạnh tranh với LightGBM, nhất là trên SGK. Số trong file này không đổi.

## Nhãn đã hoàn thiện

Đã nhìn trực tiếp toàn bộ 59 trang gốc của 12 tài liệu. Có 176 node có nhãn, 101 heading quan sát được và 1 heading ngữ cảnh ngoài đoạn trích.
Phân bố depth quan sát: `{1: 25, 2: 58, 3: 12, 4: 6}`. Role khác gồm tên tài liệu, nhãn khung, caption, header/footer và mẫu body dễ nhầm. Đã tách số bài tập, số điều khoản và chữ trong hình khỏi outline.

Cả 12 annotation có `complete=true`, `status=reviewed`, ghi rõ self-review của cùng agent; không nâng thành independent_review. Bản nhãn draft cũ, bằng chứng text/ảnh và quyết định gán nhãn được giữ local.

## Protocol và phạm vi

Study: `evaluation_runs/heading-v2-pilot-final02`; feature `heading-context-v2.3`. Ba fold chia theo family, giữ hai bài cùng template Đồng Tháp trong một fold. Các split gốc vẫn là development; không chuyển pilot đã xem thành test mù.
Hiện có output đưa vào study của 12 tài liệu, 11 family, engines `['mineru', 'paddleocr']`. Tập rows thuần có 3559 mẫu, 183 mẫu heading. Đây không phải số heading độc lập: cùng heading có nhiều output engine.
Bảng dưới dùng prediction out-of-fold, mỗi family được giữ ngoài train khi chấm. Artifact final được fit lại trên toàn development sau khi chấm, không dùng để tạo điểm OOF.
Các feature đã được phát triển khi xem lỗi pilot, nên điểm CV này là chẩn đoán phát triển; cần tập nguồn mới để xác nhận.

## Thay đổi dựa trên lỗi quan sát

- Đối sánh tiếng Việt có/không dấu và khoảng trắng OCR; giữ nguyên transcription nguồn.
- Bỏ ambiguity giả khi phương án cạnh tranh chỉ thêm block kề vào cùng vị trí; không ghi đè alignment đã duyệt.
- Chặn vùng heading bị mất/tách/gộp rơi thành negative, kể cả output không bbox.
- Chuẩn hóa khối lượng sample weight để regularization/Hessian không làm pilot nhỏ bị underfit.
- Thêm prefix/đánh số chịu lỗi OCR, cấu trúc Chương–Bài–Điều, ngữ cảnh bài tập/callout và đánh số lệch mục cha.
- Thử bỏ engine features và augmentation thiếu bbox chỉ trên train; không sửa bbox/labels của validation.
- Sửa staging đường dẫn ngắn Windows và cache theo source/config/code OCR, tránh chạy lại vì thay code nhãn/ML.

## Kết quả end-to-end trên cohort có output

F1 và đúng mục cha lấy macro theo family. Missing heading vẫn nằm trong mẫu số; split fragment dự đoán trùng không được cộng thêm recall. Các lỗi OCR/alignment được phân tích riêng.

| Phương pháp | Engine | F1 heading | Đúng mục cha | Đúng cấp |
|---|---|---:|---:|---:|
| frozen_wikipedia04 | mineru | 0.376 | 0.107 | 0.136 |
| frozen_wikipedia04 | paddleocr | 0.010 | 0.005 | 0.005 |
| mineru_only | mineru | 0.754 | 0.310 | 0.539 |
| mineru_only | paddleocr | 0.065 | 0.064 | 0.083 |
| paddle_only | mineru | 0.379 | 0.085 | 0.219 |
| paddle_only | paddleocr | 0.454 | 0.165 | 0.196 |
| mixed_baseline | mineru | 0.731 | 0.240 | 0.401 |
| mixed_baseline | paddleocr | 0.512 | 0.197 | 0.232 |
| mixed_full | mineru | 0.783 | 0.404 | 0.710 |
| mixed_full | paddleocr | 0.717 | 0.229 | 0.508 |
| mixed_neutral | mineru | 0.744 | 0.286 | 0.669 |
| mixed_neutral | paddleocr | 0.717 | 0.234 | 0.518 |
| mixed_bbox_dropout | mineru | 0.838 | 0.718 | 0.753 |
| mixed_bbox_dropout | paddleocr | 0.729 | 0.340 | 0.556 |
| mixed_no_rank_dropout | mineru | 0.761 | 0.412 | 0.542 |
| mixed_no_rank_dropout | paddleocr | 0.635 | 0.188 | 0.456 |

`mineru_only`/`paddle_only`: train một engine với feature cũ trên cùng fold. `mixed_baseline`: train cả hai với feature cũ. `mixed_full`: thêm feature mới. `mixed_neutral`: bỏ bốn feature engine trực tiếp, vẫn có đặc trưng gián tiếp phụ thuộc output. `mixed_bbox_dropout`: feature mới + augmentation thiếu hình học với 25% trọng số train.
`mixed_no_rank_dropout`: cùng augmentation nhưng bỏ bảy feature context/rank để đo phụ thuộc tri thức cấu trúc.
`frozen_wikipedia04` là model exploratory cũ để chẩn đoán; baseline chính để so sánh dữ liệu là model một engine retrain cùng protocol.

## Độ bất định của mức thay đổi

Bootstrap mô tả theo family trên prediction OOF đã cố định; không phải nested CV hoặc kiểm định test mù.

| So với mineru_only | Engine | Delta F1 | Khoảng percentile 95% |
|---|---|---:|---|
| mixed_full | mineru | +0.029 | [-0.040, +0.127] |
| mixed_full | paddleocr | +0.652 | [+0.523, +0.780] |
| mixed_neutral | mineru | -0.010 | [-0.092, +0.086] |
| mixed_neutral | paddleocr | +0.652 | [+0.510, +0.788] |
| mixed_bbox_dropout | mineru | +0.084 | [-0.006, +0.201] |
| mixed_bbox_dropout | paddleocr | +0.664 | [+0.532, +0.791] |
| mixed_no_rank_dropout | mineru | +0.007 | [-0.055, +0.070] |
| mixed_no_rank_dropout | paddleocr | +0.570 | [+0.395, +0.735] |

## Trần coverage của rows thuần

Đối sánh vẫn là proposal tự động sau nhãn nguồn self-review, chưa phải alignment đã duyệt độc lập. Không gán cấp giả cho block gộp heading-body. Nhiều heading nằm trong split/merged, nên classifier trên block thuần chưa giải quyết hết cây end-to-end.

| Engine | Heading nguồn lặp theo run | 1–1 | Split | Merged | Missing |
|---|---:|---:|---:|---:|---:|
| mineru | 101 | 97 | 4 | 0 | 0 |
| paddleocr | 101 | 86 | 15 | 0 | 0 |

## Phân tích lỗi candidate mixed_bbox_dropout

Các nhóm lỗi có thể chồng lấp (một heading vừa sai cấp vừa sai cha). `ocr_or_alignment_missing` chưa phân biệt lỗi OCR với lỗi mapping; không quy hết cho model.

| Engine | Nhóm lỗi | Số ca |
|---|---|---:|
| mineru | model_missed_heading | 13 |
| mineru | false_positive | 9 |
| mineru | wrong_parent | 8 |
| mineru | wrong_level | 5 |
| paddleocr | wrong_parent | 30 |
| paddleocr | model_missed_heading | 28 |
| paddleocr | false_positive | 12 |
| paddleocr | wrong_level | 9 |
| paddleocr | duplicate_fragment | 1 |

Các trường hợp cần tiếp tục xử lý: số 2.1/2.2 trong khung Tư liệu và số 3.1–3.4 của bài tập; heading dài nhiều dòng; header/caption lặp; cha bị OCR bỏ hoặc model không phát hiện. Chỉ đúng cấp từng block chưa bảo đảm đúng cây cha–con.

## Feature importance của candidate

Gain của booster final là mô tả phụ thuộc model/tập train, không phải quan hệ nhân quả. Mô hình vẫn kết hợp tín hiệu học máy và đặc trưng mang tri thức cấu trúc; xem ablation cùng protocol.

| Feature | Tỷ trọng gain |
|---|---:|
| structural_rank_hint | 37.4% |
| ascii_prefix_tier | 16.9% |
| compact_numbering_depth | 7.8% |
| upper_ratio | 5.4% |
| title_ratio | 4.8% |
| engine_level | 3.7% |
| gap_after | 2.4% |
| size_pct | 2.3% |
| n_chars | 2.0% |
| size | 2.0% |

## Vintern/Chandra: chẩn đoán ngoài cohort chính

Dùng lại output trang đầu đã có, kiểm hash PDF cha và chỉ dùng fold không học family đó. Vintern hiện chỉ có một trang thành công không bbox; Chandra có timeout, chưa có output hợp lệ để chấm model. Không suy các ca này thành kết quả đủ 59 trang/bốn engine.
Một heading Vintern bị thiếu cuối tên bài đã được đối chiếu nguồn để xác nhận identity, lưu override kèm hash text. Đây là alignment cấu trúc, không chứng nhận OCR transcription đầy đủ.

| Model | Vintern F1 trên 1 trang | Đúng mục cha |
|---|---:|---:|
| frozen_wikipedia04 | 0.667 | 0.500 |
| mineru_only | 0.667 | 0.500 |
| paddle_only | 0.000 | 0.000 |
| mixed_baseline | 0.000 | 0.000 |
| mixed_full | 0.667 | 0.000 |
| mixed_bbox_dropout | 1.000 | 1.000 |
| mixed_neutral | 0.667 | 0.000 |
| mixed_no_rank_dropout | 1.000 | 1.000 |

## Artifact và giới hạn sử dụng

Model nghiên cứu: `evaluation_runs/heading-v2-pilot-final02/final/`. Metadata lưu feature contract, class map, model hash và family đã học; không tự thay artifact của ứng dụng. `deployment_approved=false` và independent review vẫn mở.
Muốn kết luận tổng quát hóa: thêm family/template mới, duyệt nhãn và alignment độc lập, khóa protocol trước khi chấm test, tăng mẫu depth 3–4, và có cohort Vintern/Chandra đủ chất lượng.

Tái lập: xem [hướng dẫn v2](../ai/heading_levels/v2/README.md). Nguồn/ảnh/OCR/nhãn chi tiết giữ local; báo cáo chỉ công bố thống kê.
