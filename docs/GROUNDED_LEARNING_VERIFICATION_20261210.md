# Tự luận và giải thích bám nguồn — 10/12/2026

Đã triển khai prompt/schema **grounded-v4** cho hai tác vụ và kiểm thử lại Groq.
**5/5 ca kỹ thuật của bản cuối PASS**; rubric đã có, công thức mơ hồ không bị tự
sửa và phần giới hạn không còn prose tự do. **Chưa chốt chất lượng ngữ nghĩa**:
vẫn phát hiện một suy diễn về tốc độ quang hợp cần review, nêu rõ ở dưới.

## Hành vi mới

- Tự luận chỉ hỏi điều nguồn có thể trả lời. Draft provider bắt buộc có đáp án
  gợi ý, danh sách tiêu chí chấm không rỗng, loại giới hạn nguồn và evidence.
- Giải thích trả một item, tách phần diễn giải với công thức/ký hiệu. Prompt yêu
  cầu giữ nguyên mức độ “có thể”, “chủ yếu”, giả thiết và chuỗi OCR chưa rõ; không
  suy từ “có ảnh hưởng” ra chiều tăng/giảm, không gộp câu thành quan hệ mới.
- Giới hạn là danh sách enum: chỉ trong phạm vi nguồn, thiếu công thức, công thức
  chưa rõ, thiếu định nghĩa ký hiệu/đơn vị/giả thiết/bước suy ra/quan hệ định lượng.
  Backend dựng thông báo từ các mã này. Model không thể đưa ví dụ công thức hoặc
  thuật ngữ tùy ý vào trường giới hạn; chọn đúng mã vẫn cần đối chiếu nội dung.
- Schema provider được validate trước khi ghép thành `items[].answer` và
  `points[].text` hiện có. Thiếu rubric, trường trắng, mã lạ, quote sai/ngoài scope
  đều không lưu. Không cắt ngầm nội dung và không tự retry provider.
- Không đổi OCR, database schema, routes, dependency hoặc các field snapshot cũ.
  Public read response thêm metadata tương thích `is_policy_current`; `is_current`
  vẫn chỉ trạng thái nguồn/cây, không bị dùng thay cho phiên bản prompt.

File chính: `be/app/services/node_learning.py`, `be/app/schemas/node_learning.py`,
Reader `node-learning-panel.tsx`, type và fixtures/tests tương ứng.

## Cache và lịch sử

Chỉ policy fingerprint/cache key của essay/explanation đổi sang grounded-v4.
Translation, multiple_choice và flashcards giữ công thức cache cũ. GET không gọi
model. Bản cũ vẫn đọc, export và mở source khi nguồn/cây còn đúng; không áp schema
provider mới ngược lên snapshot legacy.

Reader đưa kết quả có policy cũ vào lịch sử với nhãn **“Cùng nguồn · yêu cầu tạo
đã cập nhật”** và cho tạo mới chủ động qua thông báo phí hiện có. Không tự tạo khi
reload hoặc đổi task, không xóa kết quả cũ. Sau khi tạo mới, cache cùng policy vẫn
không có lượt provider bổ sung. Backend tests xác minh old/new feature IDs khác
nhau và cả hai snapshot còn nguyên.

## Kiểm thử Groq thật của bản cuối

Model `openai/gpt-oss-120b`, endpoint Groq Responses, strict JSON schema,
`store=false`, budget 3.000 output tokens và timeout 90 giây.
Runtime riêng:
`tmp/grounded-learning-live-a6746967-40c5-4745-9782-08747b14952d/`.

| Nguồn tổng hợp | Tác vụ | Provider/API | Kết quả |
| --- | --- | --- | --- |
| Quang hợp, đúng 404 ký tự của lượt trước | Essay | 200/200 | 2 câu, đáp án/rubric/giới hạn, quote/cache/history/export qua |
| Cùng nguồn quang hợp | Explanation | 200/200 | 1 item; không thêm tên công thức, còn suy diễn cần review |
| Chuyển động đều, 326 ký tự | Essay | 200/200 | 2 câu; công thức và ví dụ 5×4=20 đều có sẵn trong nguồn |
| Cùng nguồn công thức đầy đủ | Explanation | 200/200 | Giữ s=v×t, định nghĩa/đơn vị, nêu thiếu bước suy ra |
| OCR mơ hồ, 156 ký tự | Explanation | 200/200 | Giữ Q=m?ΔT trong diễn giải; không tự điền dấu/c/đơn vị/ý nghĩa biến |

Cả 5 snapshot được lưu trên **SQLite riêng**, quote/offset khớp nguyên văn, gọi
lại đúng cache, GET/history và JSON/Markdown export qua. Không gửi tài liệu OCR
của người dùng hoặc ghi DB ứng dụng. Không gọi OpenAI.

Chạy lại opt-in (tạo runtime mới; có phí provider):

```powershell
cd D:\EduScan\be
.\.venv\Scripts\python.exe tests/live_grounded_learning_smoke.py --run-live --pause-seconds 30
```

Harness gửi tối đa 5 request mới, nghỉ giữa các ca, dừng nếu lỗi provider và không
tự retry. Runtime có source tổng hợp, report, DB và exports để review; không commit
key, provider body lỗi hoặc artifacts raw.

## Đối chiếu nội dung và giới hạn còn mở

- **Q-GROQ-001:** hai câu tự luận có rubric cụ thể; không còn khẳng định rằng
  tăng ánh sáng/CO₂ chắc chắn tăng tốc độ như mẫu trước. Nguồn công thức cho kết
  quả/bước thay số đúng ví dụ gốc, không tạo thang điểm tùy ý.
- **Q-GROQ-002:** không còn Michaelis–Menten hoặc ví dụ “nhiệt dung/quá trình cố
  định” trong phần giới hạn; enum loại bỏ đường ghi prose ngoài nguồn ở phần này.
- **Q-GROUND-003, OPEN:** trong mẫu quang hợp, essay/explanation vẫn thêm “từ đó/
  dẫn đến giảm tốc độ quang hợp” sau việc giảm hoạt động enzyme. Nguồn chỉ nêu
  hoạt động enzyme có thể giảm, chưa khẳng định hệ quả này trực tiếp. Prompt
  không bảo đảm mọi claim đều được chứng minh; schema/quote checks không phát
  hiện entailment. Chưa có semantic verifier hoặc reviewer độc lập trong pipeline.
- Tự luận công thức có tiêu chí nhắc nhận biết biến, trong khi đáp án gợi ý ngắn;
  dữ kiện có trong nguồn nhưng chất lượng rubric/độ đầy đủ vẫn cần người duyệt.

Như vậy đã cải thiện hai lỗi gốc và có guard cấu trúc, nhưng không đánh dấu full
quality gate hoặc các ca U21–U26 trên tài liệu thật là PASS. Cần review từng claim
trên node thật trước khi nghiệm thu nội dung; không suy rộng năm mẫu thành chứng
minh model không hallucinate.

## Các lượt trung gian được giữ để truy vết

- grounded-v2: 5 request; hai ca quang hợp qua, hai ca công thức bị guard định dạng
  chặn trước lưu (API 409), ca cuối Groq 429/API 502. Dừng ngay lượt này, không retry.
  Runtime `tmp/grounded-learning-live-64c67d84-8b35-420d-a8df-f31fb9bd8b7a/`.
- grounded-v3 dùng trường JSON riêng: 5/5 kỹ thuật qua; đọc nội dung phát hiện
  ví dụ ngoài nguồn trong `source_limits` tự do nên thay bằng enum ở v4.
  Runtime `tmp/grounded-learning-live-bb720623-9261-40b1-9b38-cb8c975a7639/`.
- grounded-v4 là 5 request paced cuối nêu trên. **Tổng batch 15 POST Groq**, gồm
  14 HTTP 200 và 1 HTTP 429; các lỗi không bị xóa khỏi báo cáo. Không có automatic
  retry; lượt mới chỉ thực hiện sau thay đổi code có mục đích và giảm nhịp gọi.

## Regression

- **508 backend tests PASS**, thêm 15 ca so với baseline493: schema phần bắt buộc,
  unknown limit code, nonblank, cache có revision đúng phạm vi, legacy/history.
- Lint, `tsc --noEmit`, production build Webpack: **PASS**.
- **39/39 Playwright bản cuối PASS** (3,1 phút); gồm ca mới chứng minh
  history policy cũ không tự generation, còn source hợp lệ và cho tạo mới.
- Có một lần test PDF lazy overlay không unmount đúng kỳ vọng trong lượt v2
  (38 PASS/1 FAIL). Không sửa PDF viewer; lượt v3 kiểm lại 39/39 qua. Trace/context
  cũ giữ tại `tmp/grounded-learning-browser-v2/`; cả lượt v3 và v4 kiểm lại đều qua,
  chưa xác định nguyên nhân lần fail đầu.

Screenshot của fixture giữ trong `fe/test-results/`: `learning-desktop.png`,
`learning-mobile-dark.png`, `updated-policy-history.png`. Đây là dữ liệu browser
fixture, không dùng làm bằng chứng chất lượng model thật.
