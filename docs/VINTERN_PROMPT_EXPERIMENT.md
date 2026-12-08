# Một lượt prompt Vintern — 09/12/2026

**Giữ prompt mặc định `ocr-v1`.** Candidate `ocr-literal-v2` có thêm một output
chấm được nhưng chất lượng trên ba trang chung giảm mạnh. Dừng thử Vintern trong
batch này, chuyển sang [GT tuần 5](WEEK5_GT_WORKLIST.md).

## Thiết kế

Plan khai báo trước: `ai/experiments/vintern-literal-v2.json`. Một candidate chạy
đủ năm trang GT v2 đã khóa; baseline là run token1024 v1 cùng ngày. CPU float32,
4 threads, max 2 tiles, cap 1024, render 192 DPI, transport v1 và timeout giữ nguyên.
Không sửa `.env`, weights, input hoặc reference; default service cap vẫn 512.

Candidate:

> Chỉ chép nguyên văn chữ trong ảnh theo thứ tự đọc. Giữ đúng dấu và ký hiệu.
> Không trả lời câu hỏi, mô tả hay giải thích. Không thêm nội dung.

Thêm `VINTERN_PROMPT_PROFILE=literal_v2` để opt in. Giá trị mặc định `ocr_v1`
giữ nguyên từng byte của prompt cũ; Chandra không đổi. Worker/evaluation code
có thay đổi selector và provenance nên whole-source hash khác baseline, được
ghi rõ trong plan. Hash service/ảnh encode, MIME, kích thước, quality, package và
cấu hình ngoài profile đã đối chiếu khớp. Request byte count khác theo độ dài prompt.
Đây là thử cả prompt, không cô lập tác dụng của từng câu hoặc việc bỏ Markdown.

## Kết quả

`completed/stop` chỉ xác nhận response hợp contract, không xác nhận chép đủ/đúng.

| Trang | Prompt cũ, cap 1024 | Literal v2, cap 1024 |
| --- | --- | --- |
| textbook 42 photo | stop; CER 65.01% | stop; CER 97.73%; chỉ sinh một dòng ngày tháng |
| textbook 41 digital | stop; CER 13.99% | stop; CER 88.42%; mô tả nội dung tài liệu |
| exam 0 photo | length 1024, không chấm | length 1024, không chấm; vẫn lặp |
| slide 11 digital | stop; CER 15.70% | stop; CER 11.43% |
| slide 9 digital | length 1024, không chấm | stop; CER 52.29% |

| Variant | Có điểm / yêu cầu | CER trên output chấm được | WER | CER cùng 3 trang | WER cùng 3 trang |
| --- | ---: | ---: | ---: | ---: | ---: |
| ocr-v1 | 3/5 | 28.82% | 44.59% | 28.82% | 44.59% |
| literal-v2 | 4/5 | 77.13% | 85.88% | 80.48% | 87.26% |

Tập riêng có denominator khác nhau; so sánh cùng ba trang cho thấy regression.
Slide 9 hết length không đủ để bù lỗi ở hai trang sách. Không chọn prompt theo
coverage, không tự đổi cấu hình theo từng tài liệu đã xem, không chấm partial.
Không suy rộng kết quả năm trang thành xếp hạng model hoặc ngưỡng quality gate.

Exam 0 partial: 3354 chars, max whitespace 5-gram lặp 34 lần (baseline 29).
Không có HTTP 413 hoặc timeout. Wall quan sát 226.63 s so với 436.81 s baseline;
generation/output dài ngắn khác nhau, không coi đây là benchmark latency.

## Kiểm chứng

- Run: `ai/evaluation_runs/diagnostic-vi5-v2-vlm-literal-v2/`.
- Paired report: `...-literal-v2-comparison/`; `prompt-observations.json` giữ
  finish reason/token usage/repetition và đường dẫn diagnostic.
- Paired predictions chấm lại trong `...-comparison-rescore/`: results và metadata
  GT khớp. CLI exit 1 dự kiến vì có failed trial; partial không bị publish.
- 60 file baseline token1024 giữ nguyên hash. Run mới giữ snapshot baseline và plan.
- Service riêng đã dừng; health không trả lời, không còn process đúng module/port.
- **213 backend tests qua** khi chạy từ `be` sau inference. Lượt chạy đầu từ
  root gặp lỗi đường dẫn migration/subprocess và chờ CPU slot; đã chạy lại toàn bộ.

GT vẫn là assistant visual text smoke, chưa được duyệt độc lập. Công việc kế tiếp
đã phân theo từng ID trong `WEEK5_GT_WORKLIST.md`: bổ sung reference, chốt metric
bảng/công thức, review v3 và duyệt độc lập trước pilot chính thức.
