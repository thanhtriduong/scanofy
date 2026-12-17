# Heading Levels v2 — kết quả triển khai ban đầu

> Tài liệu lưu trữ: mô tả một giai đoạn trước. Trạng thái hiện tại: [STATUS](../../HEADING_LEVELS_V2_STATUS.md); lệnh đang dùng: [README v2](../../../ai/heading_levels/v2/README.md).

Cập nhật tiếp theo: pilot 12 tài liệu/59 trang đã được gán nhãn nguồn tự kiểm,
chạy đủ MinerU/PaddleOCR và huấn luyện lại. Xem [nhãn, CV và phân tích lỗi](../../HEADING_LEVELS_V2_PILOT_TRAINING.md).
Các số liệu bên dưới giữ trạng thái của lượt triển khai ban đầu.

Ngày: 17/12/2026. **Chưa nghiệm thu mô hình v2; chưa thay mô hình ứng dụng.**

## Phần đã triển khai

- Contract nhãn nguồn, validator, đăng ký nguồn và chia tập theo family/hash.
- Import nhãn kế thừa ở trạng thái draft; giữ riêng nguồn đã xem trong development.
- Runner OCR subprocess tuần tự, timeout, cache, retry và provenance, không ghi DB ứng dụng.
- Alignment text+bbox hỗ trợ split/merged/missing; giữ trạng thái proposed để duyệt.
- Trang duyệt nhãn offline, ảnh nguồn và chỉnh bbox/role/parent/depth.
- Feature extractor dùng chung train/inference; LightGBM, ablation và beam decoder.
- Validation chọn model/decoder; test riêng kiểm hash và từ chối draft mặc định.
- Inference standalone trả cấp/xác suất, không tự dựng lại cây người dùng.

## Dữ liệu thực có

- 61 nguồn materialized, 481 trang, 60 family đã khai báo; cần rà tiếp family/template.
- Split: train 35, validation 9, test dự trữ 9, development 8.
- Annotation: {'draft': 61}; 0 nguồn duyệt độc lập.

| Nhóm | Nguồn hiện có | Pilot mục tiêu | Thiếu tối thiểu |
|---|---:|---:|---:|
| textbook | 3 | 3 | 0 |
| paper | 1 | 3 | 2 |
| report | 0 | 3 | 3 |
| legal | 1 | 3 | 2 |

Có thêm 56 nguồn reference/Wikipedia. Chúng không thay quota đa bố cục ở trên.
Split test của dữ liệu kế thừa không phải test mù mới cho toàn hệ thống: artifact v1 có thể đã học cùng nguồn.

## Thí nghiệm exploratory

Experiment: `evaluation_runs/heading-v2-exploratory04`; cấu hình chọn trên validation: **E1**.
Nhãn kế thừa/partial và quy ước role/depth mới: bảng này kiểm chứng pipeline, không phải kết luận benchmark v2.

| Phương pháp | F1 heading | Đúng mục cha | Đúng cấp |
|---|---:|---:|---:|
| B0 | 0.839 | 0.595 | 0.287 |
| B1 | 0.841 | 0.595 | 0.595 |
| B2 | 0.841 | 0.446 | 0.111 |
| E1 | 0.888 | 0.609 | 0.619 |
| E2 | 0.895 | 0.584 | 0.611 |
| E3 | 0.903 | 0.597 | 0.618 |
| no_engine | 0.881 | 0.513 | 0.621 |
| no_size | 0.907 | 0.514 | 0.488 |

E1: retrain feature v1; E2: thêm context; E3: thêm decoder chọn chi phí trên validation.
E2/E3 chưa vượt E1 về đúng mục cha trong lượt này. Không lấy bảng này để khẳng định mô hình mới tổng quát hơn v1.
Test của experiment đã mở: **False**. Deployment approval: **false**.

## Thử adapter trên cùng hai trang nguồn

Hai trang đầu bài báo/SGK đã được nhìn ảnh nguồn và gán role/cây bằng cùng một agent. Đây là self-review, không phải duyệt độc lập hoặc pilot 12 nguồn.

| Nguồn | Engine | Attempt status |
|---|---|---|
| paper-page1 | mineru | {'completed': 1} |
| paper-page1 | paddleocr | {'completed': 1} |
| paper-page1 | vintern | {'timeout': 1} |
| paper-page1 | chandra | {'unavailable': 1, 'timeout': 1} |
| textbook-page1 | mineru | {'completed': 1} |
| textbook-page1 | paddleocr | {'completed': 1} |
| textbook-page1 | vintern | {'completed': 1} |
| textbook-page1 | chandra | {'unavailable': 1, 'timeout': 1} |

Timeout là ngân sách trial, gồm startup và chờ CPU slot; không phải benchmark latency thuần.
Chandra dùng variant CPU Q4_K_M cộng đồng; Vintern dùng revision local đã ghim. Record/config/runtime declaration hashes và artifact chi tiết giữ trong dataset local.
Smoke inference LightGBM trên trang PaddleOCR bài báo trả 0 heading. Đây là ca thất bại chuyển miền cần giữ lại khi xây tập đa engine; không phải bằng chứng chất lượng đã đạt.

## Pilot nguồn mới đã materialize

Đã tạo `datasets/local/heading-v2-pilot-r1`: **12 tài liệu, 59 trang, 11 family**.
Mỗi nhóm SGK/giáo trình, bài báo, báo cáo và văn bản luật có 3 tài liệu. Hai bài cùng template Đồng Tháp được gom chung family. Tất cả ở development để xây guideline, không là test mù.
Bảy nguồn công khai mới được tải với TLS verification, hash, URL và ledger; file giữ local. Phần tải thất bại và nguồn thân bài tiếng Anh không dùng làm nguồn chính vẫn có lịch sử riêng.
Annotation 12 nguồn vẫn draft; chỉ có nhãn nguồn trang đầu của hai tài liệu được chuyển sang dạng partial. Chưa chạy đủ bốn engine trên 59 trang; không coi thu thập xong file là nhãn/benchmark đã hoàn tất.

| ID | Nhóm | Trang gốc chọn | Xuất xứ |
|---|---|---|---|
| textbook-history | textbook | [1, 2, 3, 4, 5] | [Nguồn](https://taphuan.nxbgd.vn/tap-huan/doc-sach/sgk-lich-su-10.4755748913) |
| textbook-geography | textbook | [1, 2, 3, 4] | [Nguồn](https://taphuan.nxbgd.vn/tap-huan/doc-sach/sgk-dia-li-10.4700970617) |
| textbook-math | textbook | [1, 2, 3, 4, 5] | [Nguồn](https://taphuan.nxbgd.vn/tap-huan/doc-sach/sgk-toan-10-tap-mot.4714886467) |
| paper-tcgd | paper | [1, 2, 3, 4, 5] | [Nguồn](https://tcgd.tapchigiaoduc.edu.vn/index.php/tapchi/article/view/6818) |
| legal-education-2019 | legal | [1, 2, 3, 4, 5] | [Nguồn](https://vi.wikisource.org/wiki/Luật_Giáo_dục_nước_Cộng_hòa_xã_hội_chủ_nghĩa_Việt_Nam_2019) |
| paper-dthu-2790 | paper | [1, 2, 3, 4, 5] | [Nguồn](https://dthujs.vn/index.php/dthujs/article/download/2790/1757/14024) |
| paper-dthu-2823 | paper | [1, 2, 3, 4, 5] | [Nguồn](https://dthujs.vn/index.php/dthujs/article/download/2823/1773) |
| report-wb-human-capital | report | [8, 9, 10, 11, 12] | [Nguồn](https://documents1.worldbank.org/curated/en/487991596433786023/pdf/Vietnam-s-Human-Capital-Education-Success-and-Future-Challenges.pdf) |
| report-unicef-child-poverty | report | [8, 9, 10, 11, 12] | [Nguồn](https://www.unicef.org/vietnam/vi/media/17886/file/2022.MDCP%20Viet%20Nam.ENG.pdf) |
| report-unicef-vietnam2045 | report | [9, 10, 11, 12, 13] | [Nguồn](https://www.unicef.org/vietnam/media/19751/file/Final%20-%20Designed%20Viet%20Nam%202045%20Full%20report%20-%20VI.pdf.pdf) |
| legal-higher-education-2025 | legal | [1, 2, 3, 4, 5] | [Nguồn](https://cdnportal.vnu.edu.vn/data/0/documents/2026/07/31/upload_9/1-2-luat125-2025.pdf) |
| legal-teachers-2025 | legal | [1, 2, 3, 4, 5] | [Nguồn](https://cdnportal.vnu.edu.vn/data/0/documents/2026/07/31/upload_9/1-3-73-qh15-signed.pdf) |

## Cổng còn mở

1. Pilot đã đủ số file nếu có revision 12 nguồn ở trên; vẫn phải duyệt bố cục, tiếng Việt và phạm vi cây trên nguồn.
2. Rà và gán nhãn nguồn, alignment, hard negatives; cần người duyệt độc lập, nhất là test.
3. Mở rộng tối thiểu 12 nguồn mỗi nhóm cho bộ chính, giữ test mới chưa dùng sửa mô hình.
4. Huấn luyện trên output nhiều engine sau khi nhãn được duyệt; xử lý thất bại chuyển miền đã quan sát.
5. Hoàn tất four-engine paired coverage; các timeout/unavailable không được coi là kết quả thành công.
6. Chỉ cân nhắc tích hợp ứng dụng khi đánh giá độc lập đạt tiêu chí kế hoạch và đã kiểm regression.

## Kiểm tra

84 test liên quan đã đạt: 19 test v2 và các regression hierarchy, metric, orchestration/multi-engine. Đã chạy huấn luyện thật bằng LightGBM và inference standalone. Không gọi API LLM trả phí.

Hướng dẫn: [v2 README](../../../ai/heading_levels/v2/README.md), [annotation guideline](../../../ai/heading_levels/v2/ANNOTATION_GUIDE.md), [kế hoạch](../../HEADING_LEVELS_V2_PLAN.md).
