# Scanofy AI

`ai` là workspace dành cho các thành phần OCR, document intelligence và đánh
giá mô hình của Scanofy.

## Phạm vi

- Adapter cho MinerU, PaddleOCR, Chandra và Vintern-1B.
- File profiling và quyết định route OCR.
- Chuẩn hóa output về schema page/block/span dùng chung.
- Hậu xử lý tiếng Việt và quality gate.
- Benchmark CER/WER, layout và hierarchy.
- Fixtures và test dành riêng cho inference/evaluation.

## Ranh giới với các workspace khác

- `fe`: giao diện upload, document viewer, overlay và interactive workspace.
- `be`: API, database, job orchestration, storage và authentication.
- `ai`: inference, normalization, correction và evaluation.

Hiện tại các adapter OCR cũ vẫn nằm trong `be/app/services` để giữ pipeline đang
chạy. Chúng sẽ được tách dần sang `ai` sau khi data contract page/block/span được
chốt; không di chuyển hàng loạt trước khi có test bảo vệ.

Ngày 30/11/2026: MinerU/PaddleOCR chạy local; Vintern CPU đã qua model smoke thật
và luồng upload API. Chandra còn chờ service/model smoke. Xem [cách triển khai service](serve/README.md)
và [trạng thái multi-engine](../docs/MULTI_ENGINE.md). Không cần cài các dependency
GPU/model vào venv backend để dùng adapter HTTP.

Ngày 05/12/2026: có [evaluation harness OCR](../docs/OCR_EVALUATION.md) tại
`ai/evaluation`: manifest/ground truth theo trang, CER/WER, coverage/common cohort,
chạy adapter CPU tuần tự và so PaddleOCR deskew off/on. Kết quả và dataset riêng
đặt ở `ai/evaluation_runs/` và `ai/datasets/local/` (Git ignore). Có generator
synthetic để kiểm chứng công cụ; chưa có pilot 20–50 trang thật đã duyệt.

Đã nhập [pilot MDPBench tiếng Việt 20 trang](../docs/MDPBENCH_PILOT.md) vào
`ai/datasets/local/mdpbench-vi20-v1`. Có ảnh/GT nguồn/PDF lossless và audit kỹ thuật;
chưa đọc soát độc lập toàn bộ transcription, chưa dùng để công bố benchmark.

