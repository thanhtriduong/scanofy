# Tóm tắt theo node v1 — 09/12/2026

**Cập nhật 17/12/2026:** Cấu hình Qwen và quy tắc thử lại transport hiện tại ở
[QWEN_API](QWEN_API.md). Có một lần thử lại cho 429 theo phút nếu thời gian chờ
không quá 10 giây và còn ngân sách thời gian; mô tả “không tự retry” bên dưới là
trạng thái lịch sử trước cập nhật này. Kiểm tra và lưu trích nguồn không đổi.

Đã triển khai luồng backend và reader để tóm tắt mục có trích nguồn, cache và lịch
sử. Đã thử API thật ngày 09/12/2026: khóa được nhận, GET models trả 200 và có
`gpt-4.1-mini`; POST tóm tắt trả HTTP 429, chưa có kết quả model thật thành công.
Kiểm thử chức năng dùng HTTP provider giả lập, không phải chứng cứ về chất lượng
tóm tắt trên giáo trình.

Update batch tuần 6–7: tóm tắt đã có export Markdown/JSON; xem
[NODE_LEARNING](NODE_LEARNING.md). Lượt thử thật mới vẫn 429; người dùng chọn tạm
giữ kiểm chứng API thật chờ. Không đánh dấu gate chất lượng model thật đã xong.

## Cấu hình và sử dụng

Adapter đầu tiên dùng OpenAI **Responses API** với Structured Outputs. Endpoint
Chat Completions, Gemini hoặc Anthropic không được hỗ trợ trực tiếp trong batch này.
Thiết lập trong `be/.env`, giữ khóa ở backend, rồi khởi động lại backend:

```dotenv
SUMMARY_ENABLED=true
SUMMARY_BASE_URL=https://api.openai.com/v1
SUMMARY_MODEL=<model hỗ trợ Responses và Structured Outputs>
SUMMARY_API_KEY=<khóa API của bạn>
```

Mặc định tính năng tắt và model trống; không tự chọn model hoặc dùng khóa OCR.
Nếu bỏ trống `SUMMARY_API_KEY`, endpoint chính thức `https://api.openai.com/v1`
dùng `OPENAI_API_KEY` có sẵn; endpoint tùy chỉnh vẫn bắt buộc khóa riêng, không nhận
khóa OpenAI chung. `SUMMARY_API_KEY` không rỗng luôn được ưu tiên.
Không cần gửi khóa vào chat. Các mục cấu hình còn lại nằm trong `be/.env.example`.
Tạo khóa theo [OpenAI quickstart](https://developers.openai.com/api/docs/quickstart).
Model cần quyền truy cập trên tài khoản API; không suy ra từ việc có ChatGPT.

Trong reader: chọn node → **Chuẩn bị nội dung AI** → **Tóm tắt mục này**.
Giao diện thông báo nội dung sẽ được gửi tới API và lượt gọi có thể tính phí.
Không tự gọi model khi mở tài liệu hoặc chọn node. Thiếu cấu hình thì không có
nút tạo. Mỗi ý có câu trích nguyên văn và nút tới block/trang nguồn. Mở lại dùng
kết quả đã lưu. AI có thể diễn giải sai dù trích dẫn tồn tại; cần đối chiếu nguồn.

## Hợp đồng API

| Endpoint | Chức năng |
| --- | --- |
| `GET /documents/{id}/tree/nodes/{node_id}/summaries` | Trạng thái, configured boolean, kết quả hiện tại và lịch sử của node |
| `POST /documents/{id}/tree/nodes/{node_id}/summaries/build` | Tạo theo yêu cầu hoặc trả cache cùng input/policy |
| `GET /documents/{id}/summaries/{summary_id}` | Đọc snapshot lịch sử thuộc tài liệu, kể cả sau rebuild cây |

POST cần `expected_source_fingerprint`, `expected_tree_fingerprint`,
`expected_chunk_set_id` và `max_chars` tùy chọn (mặc định 2400). Nội dung phải được
chuẩn bị trước; không tự tạo chunk hoặc đọc một phần mục để giả là tóm tắt toàn mục.
GET trả `not_built`, `ready`, `stale` hoặc `empty`. `configured` chỉ phản ánh cấu
hình đầy đủ, không chứng minh khóa/model còn hoạt động; GET không probe API trả phí.

Sai request: 422; document/node ngoài phạm vi: 404; nguồn/cây/set cũ, nguồn trống,
quá dài, cache hỏng hoặc lượt trùng đang chạy: 409; thiếu cấu hình: 503; lỗi provider,
timeout, output bị cắt/từ chối/sai schema: 502. Không đưa body lỗi hoặc khóa provider
ra client. Nếu client mất kết nối sau khi API đã nhận request, provider vẫn có thể
tính phí; nên tải lại trước khi thử lại. Không tự retry.

## Dẫn nguồn và giới hạn

`node-summary-v1` gửi các phần chữ theo từng reference với chunk ID/block ID.
Không gửi PDF/ảnh, khóa, geometry hoặc lịch sử cuộc trò chuyện. Chỉ dẫn tài liệu
được coi là dữ liệu không đáng tin cậy; không có tools được cấp cho model.

Output JSON có tối đa 8 ý, mỗi ý tối đa 1200 ký tự và 1–4 evidence. Evidence phải
trỏ tới đúng chunk/block trong set gửi đi và có quote nguyên văn 4–400 ký tự.
Backend kiểm tra bằng substring trên đúng source slice, suy ra offset block và
lưu geometry/revision/hash của nguồn. Không chấp nhận nguồn ngoài scope hoặc quote
bịa. Đây là kiểm tra tồn tại/vị trí nguồn, **không xác minh suy luận của model**.

Mặc định giới hạn 24.000 Unicode codepoints nội dung nguồn/lượt, 3.000 output
tokens, HTTP timeout 90 giây, body request 512.000 bytes và response 256.000 bytes.
Không cắt ngầm mục quá dài; yêu cầu chọn mục con. Không có map/reduce hay ước lượng
tokenizer theo model trong v1; API có thể vẫn từ chối context budget của model.
Request dùng `store=false`, strict JSON schema và chỉ chấp nhận response/message
completed, không refusal. Tham khảo [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
`store=false` không phải cam kết về mọi chính sách lưu giữ dữ liệu của provider.

## Cache, transaction và lịch sử

ID/cache theo chunk set + prompt version + endpoint/model/output budget; khóa API
không nằm trong fingerprint hay dữ liệu trả về. Lưu model yêu cầu/model phản hồi,
response ID và usage nếu provider trả. Không ép kết quả giống nhau khi gọi lại model.

Khóa OS theo document/node/set chặn lượt trùng trên các process cùng máy và cùng
thư mục lock; không phải distributed lock giữa nhiều máy. Nhả DB transaction khi
chờ provider, rồi khóa document và kiểm tra lại source/tree/set trước khi lưu.
Nếu tài liệu đổi hoặc bị xóa lúc chờ thì không publish kết quả. Ghi snapshot trong
một transaction; lỗi lưu rollback. Chỉ cache thành công; không lưu output lỗi.

Sửa cây giữ kết quả cũ nhưng đánh dấu stale. Sau chuẩn bị lại nội dung, reader có
**Lịch sử tóm tắt**; bản cũ ghi rõ phiên bản nguồn/cây cũ và không mở block của nguồn
mới. Rebuild gỡ FK node cũ, giữ content và source chunk IDs. Các snapshot lịch sử
vẫn truy cập bằng API theo ID. Cây mới không tự nhận lịch sử của node ID cũ.
GeneratedFeature legacy, loại khác hoặc metadata/citation hỏng vẫn chặn sửa/rebuild.
Chưa có undo, xóa riêng kết quả hoặc nút tạo lại cùng input/model trong reader.

Không cần migration: dùng JSON `GeneratedFeature.content`, `source_chunk_ids` và
node FK nullable sẵn có; Alembic head giữ `202612090002`. Không sửa `.env` thật hoặc
ghi kết quả lên tài liệu người dùng trong batch kiểm thử.

## Xác minh

**Cập nhật 10/12/2026:** Groq `openai/gpt-oss-120b` qua Responses API đã smoke
thật 200, lưu/cache/citations PASS. Cả 5 tác vụ học tập cũng 200; nội dung tự
luận/giải thích còn thêm ý ngoài nguồn nên chưa đóng quality gate. Xem
[Groq verification](GROQ_API_VERIFICATION_20261210.md). Không gọi lại OpenAI;
HTTP 429 ngày 09/12 bên dưới là lịch sử của provider OpenAI.

452 backend tests qua, gồm 24 case mới kiểm tra transport/schema/refusal/incomplete,
quote/source scope, Unicode offsets dựa trên chunk, cache, budget, request stale,
thay nguồn/cây lúc API đang chạy, lock, lịch sử sau edit/rebuild, corruption và rollback.
Toàn bộ **26 Playwright tests**, lint và production build qua. Bốn case mới qua proxy/FastAPI/SQLite thật
với HTTP provider giả lập: tạo/cache/reload/citation, lịch sử, provider lỗi và mobile/
thiếu cấu hình. Đã xem screenshot desktop/mobile. Cần smoke API thật trên mục ngắn
và duyệt nội dung/trích dẫn trước khi đóng checklist tóm tắt tuần 7.

### Kiểm tra khóa/API thật ngày 09/12/2026

- Cấu hình local đã bật tóm tắt và chọn `gpt-4.1-mini`, dùng `OPENAI_API_KEY` người
  dùng đã thêm. Không sao chép/hiển thị khóa; `.env` không được commit.
- Script `be/tests/live_node_summary_smoke.py` dùng SQLite/thư mục lock riêng,
  không truy cập database/tài liệu ứng dụng. Chỉ gửi đoạn học tập tổng hợp tiếng
  Việt 404 ký tự. Một POST provider trả HTTP 429; API ứng dụng trả 502 và không
  lưu tóm tắt. Không tự retry.
- GET `/models` riêng trả 200, có model đã chọn. Điều này xác nhận quyền truy cập
  danh mục model; chưa chứng minh quota sinh nội dung còn khả dụng. Chưa xác định
  nguyên nhân cụ thể của 429 là tần suất hay quota, cần kiểm tra tài khoản API.
- Artifact local không có khóa: `tmp/summary-live-72506b67-3c7e-431a-b7f1-b11893437b10/report.json`.
  25 test tóm tắt qua sau khi thêm fallback khóa; smoke thành công vẫn còn mở.
