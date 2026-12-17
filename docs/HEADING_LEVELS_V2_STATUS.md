# Heading Levels v2 — trạng thái hiện tại

Cập nhật: 17/12/2026. V2 là pipeline nghiên cứu; ứng dụng vẫn dùng luật và
LightGBM v1. Hướng dẫn lệnh được duy trì tại [README v2](../ai/heading_levels/v2/README.md).

## Kết quả đã hoàn tất

- Pilot development: 12 tài liệu, 59 trang, 11 family; 176 node với 101 heading
  quan sát và 1 ancestor ngữ cảnh. Nhãn tự kiểm, chưa duyệt độc lập.
- MinerU/PaddleOCR có đủ 24 output pilot. Đã chạy grouped CV, ablation,
  đối chứng B0/B1/B2, logistic/random forest, ghép fragment và thử decoder.
  Xem [báo cáo pilot](HEADING_LEVELS_V2_PILOT_TRAINING.md).
- Đánh giá nguồn giữ ngoài: 5 nguồn, 25 trang, 104 node/55 heading, 10 output
  OCR và 8 phương pháp theo freeze-r1. Hybrid đạt PaddleOCR F1 0,804/đúng cha
  0,275; MinerU F1 0,945/đúng cha 0,960 nhờ nhánh luật.
  Xem [kết quả, lỗi và giới hạn](HEADING_LEVELS_V2_HELDOUT_ASSESSMENT.md).
- Đã có demo đối chiếu cây và báo cáo cuối trong artifact local.

## Giới hạn và việc còn mở

Nhãn/alignment do trợ lý tự kiểm; đánh giá trên 5 nguồn chưa phải nghiệm thu
độc lập. Điểm đã mở, không dùng lại bộ này như test mù cho cải tiến tiếp theo.
Chưa có bộ chính thức 48 nguồn hoặc cohort Vintern/Chandra đầy đủ. Chưa triển
khai v2 vào production. Nếu phát triển tiếp, ưu tiên SGK/cấp sâu, duyệt độc lập
và xác nhận cấu hình đã khóa trên nguồn mới.

## Artifact local và tái lập

`ai/datasets/local/`, `ai/evaluation_runs/` và `outputs/` nằm ngoài Git.
Clone repo chỉ có mã, test và tài liệu; cần khôi phục artifact tương ứng để chạy
lại nghiên cứu. Bản báo cáo cuối là
`outputs/BaoCaoDACN2_23AI049_23AI034.ban-nop.docx` và PDF cùng tên.
Các bản trung gian vẫn giữ trên máy để các script `ai/report/` có đầu vào.

Đợt dọn code đã bỏ import không dùng trong `pilot_study.py` và `pipeline.py`.
Logic không đổi nhưng hash file khác freeze-r1. Freeze/model/snapshot cũ được
giữ nguyên; dùng snapshot mã gốc khi tái lập lượt đánh giá cũ. Với thí nghiệm
mới, tạo freeze revision mới; không cập nhật hash để hợp thức hóa freeze cũ.

## Tài liệu lịch sử

- [Audit development, đối chứng và freeze](archive/heading-levels-v2/HEADING_LEVELS_V2_DEVELOPMENT_STATUS.md).
- [Triển khai ban đầu](archive/heading-levels-v2/HEADING_LEVELS_V2_IMPLEMENTATION.md).
- [Chuẩn bị gói duyệt test](archive/heading-levels-v2/HEADING_LEVELS_V2_TEST_REVIEW.md).
- [Bàn giao và prompt cũ](archive/heading-levels-v2/HEADING_LEVELS_V2_HANDOFF_CLAUDE.md).
- [Kế hoạch gốc](HEADING_LEVELS_V2_PLAN.md).
