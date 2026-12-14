# Kết quả LightGBM dự đoán cấp tiêu đề (heading-levels-v1)

Tập dữ liệu: 36/9/9 bài (train/val/test), 2782/685/675 khối. Tham số chọn trên val: `{'leaves': 15, 'lr': 0.03, 'min_child': 25, 'balanced': True}`, 425 vòng.

## Cross-validation 6 fold theo tài liệu (54 bài, trung bình ± độ lệch chuẩn)

| | Phát hiện tiêu đề F1 | Đúng cấp | Đúng mục cha | Macro F1 |
|---|---|---|---|---|
| Cấp gốc của engine (MinerU) | 0.966 ± 0.014 | 0.356 ± 0.056 | 0.114 ± 0.041 | 0.318 ± 0.030 |
| Luật hierarchy-v2 | 0.967 ± 0.012 | 0.069 ± 0.016 | 0.097 ± 0.038 | 0.223 ± 0.005 |
| LightGBM, bỏ đặc trưng luật | 0.984 ± 0.011 | 0.941 ± 0.030 | 0.900 ± 0.029 | 0.934 ± 0.023 |
| LightGBM, đủ đặc trưng | 0.982 ± 0.011 | 0.936 ± 0.030 | 0.892 ± 0.025 | 0.930 ± 0.022 |
| Hai tầng: luật phát hiện + LightGBM xếp cấp | 0.967 ± 0.012 | 0.942 ± 0.025 | 0.884 ± 0.061 | 0.896 ± 0.035 |

## So sánh trên tập test cố định (9 bài)

| | Phát hiện tiêu đề F1 | Precision | Recall | Đúng cấp | Đúng mục cha | Macro F1 |
|---|---|---|---|---|---|---|
| Cấp gốc của engine (MinerU) | 0.977 | 0.962 | 0.992 | 0.403 | 0.116 | 0.311 |
| Luật hierarchy-v2 | 0.977 | 0.962 | 0.992 | 0.062 | 0.116 | 0.222 |
| LightGBM, bỏ đặc trưng luật | 1.000 | 1.000 | 1.000 | 0.961 | 0.930 | 0.934 |
| LightGBM, đủ đặc trưng | 1.000 | 1.000 | 1.000 | 0.953 | 0.922 | 0.930 |
| Hai tầng: luật phát hiện + LightGBM xếp cấp | 0.977 | 0.962 | 0.992 | 0.922 | 0.876 | 0.891 |

## Ablation (bỏ từng nhóm đặc trưng, cùng tham số)

| | Phát hiện tiêu đề F1 | Precision | Recall | Đúng cấp | Đúng mục cha | Macro F1 |
|---|---|---|---|---|---|---|
| đầy đủ | 1.000 | 1.000 | 1.000 | 0.953 | 0.922 | 0.930 |
| bỏ cỡ chữ (size) | 0.985 | 0.970 | 1.000 | 0.837 | 0.783 | 0.809 |
| bỏ hình học | 0.981 | 0.970 | 0.992 | 0.961 | 0.938 | 0.936 |
| bỏ văn bản | 0.996 | 0.992 | 1.000 | 0.961 | 0.930 | 0.921 |
| bỏ engine | 1.000 | 1.000 | 1.000 | 0.953 | 0.922 | 0.930 |
| bỏ luật v2 | 1.000 | 1.000 | 1.000 | 0.961 | 0.930 | 0.934 |

## Đặc trưng quan trọng nhất (gain)

| Đặc trưng | Tỉ lệ gain |
|---|---|
| `size` | 31.3% |
| `rule_pattern` | 17.4% |
| `gap_after` | 12.4% |
| `size_pct` | 10.2% |
| `gap_before` | 7.4% |
| `est_lines` | 6.1% |
| `prev_type` | 4.4% |
| `x0` | 1.8% |
| `n_chars` | 1.7% |
| `rule_rank` | 1.4% |
| `y0` | 1.2% |
| `width` | 1.2% |

## Ma trận nhầm lẫn trên test (hàng = thật, cột = dự đoán)

| | Không | Cấp 1 | Cấp 2 | Cấp 3 | Cấp 4 |
|---|---|---|---|---|---|
| Không | 546 | 0 | 0 | 0 | 0 |
| Cấp 1 | 0 | 8 | 0 | 0 | 0 |
| Cấp 2 | 0 | 0 | 50 | 3 | 0 |
| Cấp 3 | 0 | 0 | 0 | 61 | 2 |
| Cấp 4 | 0 | 0 | 0 | 1 | 4 |

## Theo môn (test)

| Môn | F1 | Đúng cấp | Đúng mục cha |
|---|---|---|---|
| dia | 1.000 | 0.889 | 0.889 |
| hoa | 1.000 | 0.944 | 0.944 |
| ly | 1.000 | 1.000 | 1.000 |
| sinh | 1.000 | 0.944 | 0.833 |
| su | 1.000 | 1.000 | 1.000 |
| tin | 1.000 | 1.000 | 1.000 |
| toan | 1.000 | 0.938 | 0.938 |
| van | 1.000 | 0.941 | 0.941 |

Mỗi môn chỉ có 1–2 bài test: bảng theo môn để tham khảo, không đủ để kết luận riêng từng môn.
