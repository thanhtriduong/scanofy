# Qwen cho các tác vụ học tập — 17/12/2026

Sáu tác vụ và hỏi đáp dùng chung transport `be/app/services/text_generation.py`.
Cấu hình trong `be/.env` hiện dùng `qwen/qwen3.8-27b` qua Groq, Responses API,
JSON schema strict và `SUMMARY_REASONING_EFFORT=none`. Khóa chỉ lưu ở backend.
Tham số `none` tắt suy luận nội bộ để dành ngân sách đầu ra cho kết quả học tập.
Nếu đổi lại GPT-OSS phải dùng `low`, `medium` hoặc `high`.

Tài liệu nhà cung cấp: [Qwen trên Groq](https://console.groq.com/docs/model/qwen/qwen3.8-27b),
[Structured Outputs](https://console.groq.com/docs/structured-outputs).

## Lỗi đã xác nhận

- Nhật ký `real-v1-ratelimited` có 13 phản hồi HTTP 429. Các lượt sau cũng gặp
  `json_validate_failed` và trích dẫn không khớp. Đây là các lỗi khác nhau,
  không đủ bằng chứng để kết luận khóa API hết hạn.
- Lượt gọi Qwen thật đã tái hiện 429, báo hạn mức 1.000 token/phút và thời gian
  chờ khoảng 4 giây. Đổi model không loại bỏ hạn mức tài khoản.
- Timeout kết nối/đọc trước đây cùng bị gom thành lỗi kết nối chung.
  Nay thông báo phân biệt timeout, khóa/quyền truy cập, hạn mức và JSON không hợp lệ.
- Smoke phát hiện Qwen trả sai số câu tự luận. Đã đưa số câu/thẻ yêu cầu vào
  `minItems=maxItems` trong schema cho trắc nghiệm, tự luận và flashcards;
  kiểm tra số lượng sau sinh và trước lưu vẫn giữ nguyên.

Transport chỉ tự thử lại một lần khi 429 xác định là hạn mức theo phút và
thời gian nhà cung cấp yêu cầu chờ không quá 10 giây. Không tự lặp khi hết
hạn mức ngày, chờ dài, lỗi khóa hoặc JSON không hợp lệ. Lượt thử lại và lần
giảm ngân sách khi yêu cầu quá lớn dùng chung thời hạn của yêu cầu ban đầu.
Không lưu phản hồi thiếu, bị cắt hoặc trích dẫn không hợp lệ.

## Kiểm tra

Chạy nhóm kiểm thử trong backend, đặt thư mục tạm ở workspace trên Windows:

```powershell
cd be
.venv/Scripts/python.exe -m pytest tests/test_text_generation_transport.py tests/test_node_summary.py tests/test_node_learning.py tests/test_node_answer.py tests/test_selection_ai.py --basetemp=D:/EduScan/tmp/qwen-tests
```

Lệnh sau gọi API thật với đoạn văn mẫu tự viết, không đọc tài liệu người dùng
và không ghi cơ sở dữ liệu. Sáu lượt cách nhau 60 giây; dừng nếu vẫn chạm 429:

```powershell
be/.venv/Scripts/python.exe -m ai.llm_evaluation.smoke_qwen --output ai/llm_evaluation/runs/qwen-smoke-20261217-paced
```

Đây chỉ là kiểm tra JSON và trích nguồn trên một đoạn mẫu, không phải đánh giá
chất lượng ngữ nghĩa hoặc chạy lại bộ 60 yêu cầu. Kết quả GPT-OSS trong báo cáo
và các thư mục `real-v1`, `real-v2`, `real-v3` vẫn là kết quả lịch sử, không được
đổi tên model hoặc thay bằng số liệu smoke. Model có trong khóa cache nên kết quả
cũ được giữ lại trong lịch sử và không bị nhận nhầm là kết quả Qwen.

Kết quả kiểm tra ngày 17/12/2026:

- Nhóm kiểm thử phần mềm: **97/97 đạt**, JUnit tại `tmp/qwen-tests.xml`.
- Smoke giãn cách: **4/6 đạt** (tóm tắt, dịch, trắc nghiệm, flashcards).
  Tự luận trả sai số câu; giải thích có câu trích không khớp nguồn. Không gặp
  timeout/429 trong sáu lượt đã giãn cách.
- Sau sửa schema số lượng, gọi lại riêng tự luận: **đạt**, đúng ba câu và
  trích nguồn khớp. Nhật ký tại
  `ai/llm_evaluation/runs/qwen-smoke-20261217-count-fix/`.
- Lỗi trích dẫn của lượt giải thích vẫn được ghi nhận; chưa khẳng định đã khắc phục.
  Backend tiếp tục từ chối kết quả này, không hạ kiểm tra trích dẫn để tăng số đạt.

Nhật ký ban đầu (gọi liên tiếp và chạm 429) tại `qwen-smoke-20261217/`;
lượt sáu tác vụ giãn cách tại `qwen-smoke-20261217-paced/`, cùng thư mục `runs`.

Khởi động lại backend để nạp thay đổi `.env`; sửa file môi trường không tự xóa
cache `get_settings()` của tiến trình đang chạy. Nếu tiếp tục chạm hạn mức,
giảm tần suất gọi/chọn mục nhỏ hoặc tăng hạn mức tại nhà cung cấp.
