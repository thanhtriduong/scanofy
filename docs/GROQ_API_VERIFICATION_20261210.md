# Kiểm thử Groq API thật — 10/12/2026

**Kết nối và integration: PASS cả 6 tác vụ. Chất lượng nội dung: chưa nghiệm thu.**
Lượt chỉnh tự luận/giải thích sau đó xem
[grounded learning verification](GROUNDED_LEARNING_VERIFICATION_20261210.md):
prompt/schema v4, guard rubric/giới hạn và cache mới; quality từng claim vẫn mở.
Người dùng đã thêm key Groq và cho phép kiểm thử lại. Không gọi OpenAI, không
gửi tài liệu người dùng hoặc ghi database ứng dụng.

## Cấu hình đã kiểm

- Endpoint: `https://api.groq.com/openai/v1`, dùng `/responses` qua adapter hiện có.
- Model: `openai/gpt-oss-120b`; GET `/models` trả 200 và có model này.
- Key lấy từ `SUMMARY_API_KEY`, chỉ kiểm presence; không hiển thị hoặc commit.
- `SUMMARY_ENABLED=true`, timeout 90 giây, output budget 3.000 tokens/request.
- Cấu hình local trước lượt thử có hai khai báo `SUMMARY_MODEL` cùng giữ tên
  OpenAI `gpt-4.1-mini`. Đã đồng bộ cả hai sang model Groq trên; key và mọi giá
  trị cấu hình khác giữ nguyên. `.env` không nằm trong commit.
- Không sửa adapter, API contracts, OCR pipeline, schema hoặc dependency.

Groq hỗ trợ [Responses API](https://console.groq.com/docs/responses-api) và model
trên hỗ trợ [Structured Outputs](https://console.groq.com/docs/structured-outputs).
Lượt thử thực tế dùng nguyên strict JSON schema và `store=false` của Scanofy;
không cần chuyển sang Chat Completions. Không suy diễn chính sách lưu giữ dữ
liệu provider chỉ từ `store=false`.

## Phạm vi và kết quả

Nguồn là **404 ký tự giáo dục tiếng Việt tổng hợp về quang hợp**, cùng nội dung
đã dùng để thử OpenAI trước đây; không phải tài liệu OCR thật hoặc GT benchmark.
SQLite/thư mục lock riêng tại
`tmp/summary-live-69b060f9-bc66-419b-82eb-be70145303c8/` (Git ignore).

| Tác vụ | Provider / API Scanofy | Kết quả lưu | Input/output tokens |
| --- | --- | --- | ---: |
| Tóm tắt | 200 / 200 | 6 ý, 6 citations | 768 / 1813 |
| Dịch sang Anh | 200 / 200 | 3 phần, phủ cả 3 source fragments | 868 / 765 |
| Trắc nghiệm | 200 / 200 | 2 câu, mỗi câu 4 lựa chọn và đáp án | 855 / 935 |
| Tự luận | 200 / 200 | 2 câu và gợi ý đáp án | 843 / 871 |
| Giải thích | 200 / 200 | 1 mục | 872 / 871 |
| Flashcards | 200 / 200 | 2 thẻ | 842 / 786 |

Tổng **6 POST provider**, usage báo về **5.048 input / 6.041 output tokens**.
Một GET danh mục model riêng. Không gặp 429 ở lượt Groq này, không tự retry lỗi
provider hoặc gửi thêm request để cải thiện đáp án. Không chứng minh đã xử lý
quota OpenAI; endpoint OpenAI không được gọi.

Đã xác minh:

- Adapter nhận response hoàn chỉnh, parse strict schema và lưu qua route thực tế.
- Mọi quote khớp nguyên văn source block/offset; bản dịch phủ đủ các fragment.
- Gọi lại cùng input/model/options trả đúng cache, không tăng provider calls.
- Tải lại snapshot và export JSON/Markdown giữ đúng dữ liệu và provenance.
- Đổi title node trên DB smoke làm cả summary và 5 kết quả học tập thành lịch sử
  `is_current=false`; các export lịch sử được gắn đúng trạng thái, không gọi model.
- SQLite smoke cuối lượt có 6 GeneratedFeature thành công.

Một request PATCH trong harness kiểm lịch sử ban đầu thiếu `parent_id`, nhận
422 trước khi thay đổi dữ liệu. Đã sửa request theo contract và kiểm lại history
thành công; không có lỗi sản phẩm hoặc lượt gọi model bổ sung vì việc này.

## Đọc và đối chiếu nội dung tổng hợp

Quote hợp lệ không tự chứng minh claim được nguồn hỗ trợ. Agent đã đọc các kết
quả local, với các nhận xét sau; chưa có reviewer độc lập:

- Bản dịch giữ đủ ba phần và đúng ý chính; flashcards bám các khái niệm trong nguồn.
- Tóm tắt nhìn chung bám nguồn, nhưng một ý gọi mục `1.1` là “Chương”; cần cải
  thiện cách bỏ qua metadata/đề mục ít giá trị khi tóm tắt.
- Trắc nghiệm có đáp án đúng với nội dung thử, nhưng một giải thích thêm chi tiết
  về lục lạp/diệp lục không được nguồn nói trực tiếp.
- **Q-GROQ-001 — tự luận:** đáp án khẳng định tăng ánh sáng/CO₂ làm tăng tốc độ,
  trong khi nguồn chỉ nói các yếu tố có ảnh hưởng. Chưa có tiêu chí chấm rõ dù
  prompt yêu cầu. Đây là vấn đề source faithfulness/chất lượng, không phải lỗi key.
- **Q-GROQ-002 — giải thích:** đã nói nguồn thiếu công thức, nhưng thêm ví dụ
  Michaelis–Menten ngoài nguồn. Cần siết prompt hoặc kiểm tra claim trước publish;
  không gọi lại provider để lấy một mẫu đẹp hơn trong lượt xác minh này.

Do đó chỉ đóng **smoke kỹ thuật của provider Groq**, không đánh dấu các ca
U21–U26 của nghiệm thu tài liệu thật thành PASS. Chúng cần review trên node OCR
thật, đặc biệt nguồn công thức R04, và đánh giá nội dung độc lập. Các ca không
còn bị chặn bởi kết nối Groq nhưng vẫn **PENDING_CONTENT_REVIEW**. Kết quả lịch
sử 22 PASS/6 BLOCKED trong UAT cũ giữ nguyên theo thời điểm thực hiện.

## Artifacts và bước tiếp theo

Trong runtime local: `report.json`, `summary.json`, `learning-report.json`,
`translation.json/.md`, `multiple_choice.json/.md`, `essay.json/.md`,
`explanation.json/.md`, `flashcards.json/.md`, `smoke.db`.
Không có key/header/provider error body trong báo cáo. Script summary:
`be/tests/live_node_summary_smoke.py`; harness bổ sung local ở
`tmp/groq-learning-live-check.py`, chỉ đọc/ghi DB smoke và giới hạn 5 request mới.

Ứng dụng không có source change trong batch API này nên không lặp lint/build
hoặc toàn bộ regression; baseline trước đó 493 backend/38 browser PASS xem
[recovery verification](JOB_RECOVERY_VERIFICATION_20261210.md). Bằng chứng mới
ở đây là call Groq thật qua adapter/routes, không phải provider fixture.

Tiếp theo: cải thiện độ bám nguồn/rubric của prompt, rồi review các tác vụ trên
node nhỏ từ tài liệu thật. Backend đang chạy từ trước cần restart để đọc model
mới trong `.env`; lượt kiểm thử dùng process mới với cấu hình Groq đã xác minh.
