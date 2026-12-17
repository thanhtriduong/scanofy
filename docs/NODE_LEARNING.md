# Interactive AI Workspace v1 — tuần 7

**Cập nhật transport 17/12/2026:** Xem [QWEN_API](QWEN_API.md) cho cấu hình Qwen
và ngoại lệ thử lại một lần khi 429 theo phút yêu cầu chờ tối đa 10 giây. Các mô tả
không retry ở nhật ký cũ bên dưới cần đọc cùng cập nhật này. Không tự chạy lại kết
quả đã lưu khi mở giao diện.

**Cập nhật bám nguồn 10/12/2026:** essay/explanation dùng prompt/schema grounded-v4.
Provider trả các phần riêng (rubric bắt buộc, giới hạn enum); backend ghép lại
answer theo contract cũ. Metadata `is_policy_current` tách khỏi trạng thái nguồn,
Reader giữ bản cũ trong lịch sử và cho tạo mới chủ động. Không đổi cache ba task
còn lại hoặc tự chạy lại API. Xem
[GROUNDED_LEARNING_VERIFICATION_20261210.md](GROUNDED_LEARNING_VERIFICATION_20261210.md).
Các ca thật qua kỹ thuật; còn một suy diễn cần review, chưa đóng quality gate.

Đã triển khai dịch, trắc nghiệm, tự luận, giải thích nội dung/công thức và flashcards
trên node, cùng lưu/cache/lịch sử, dẫn nguồn và export. Tóm tắt v1 vẫn giữ endpoint
và dữ liệu cũ. Không đổi OCR/router/normalizer hoặc thêm dependency/migration.

## Dùng trong Reader

1. Dựng/tải cây, chọn một node; mobile mở **Mục lục & nguồn**.
2. Bấm **Chuẩn bị nội dung AI**. Bước này không gọi model.
3. Mở phần **AI** → **Học cùng tài liệu**, chọn tác vụ. Dịch hỗ trợ đích Anh/Việt;
   câu hỏi/flashcards chọn 1–8 mục. Giải thích trả các phần phù hợp với nội dung.
4. Bấm **Tạo kết quả** sau thông báo gửi nội dung/API có thể tính phí. GET/chọn
   node/tác vụ không tự generation. Không tự retry khi lỗi hoặc reload.
5. Trắc nghiệm chọn phương án rồi mở đáp án/giải thích; tự luận mở gợi ý đáp án;
   flashcards mở mặt sau. Đây là nội dung ôn tập, chưa có điểm/lịch sử làm bài.
6. **Mở nguồn** đi tới đúng block/trang qua source guards hiện có. Kết quả cũ ghi
   rõ nguồn/cây cũ, không mở citation cũ trên bản OCR hiện tại.
7. **Xuất Markdown/JSON** cho kết quả hoặc mở **Xuất nội dung nguồn của mục**.
   Tóm tắt cũng có export. File có provenance và source block/page; lỗi export
   hiển thị tại tác vụ, không tải response lỗi như một file thành công.

Nội dung được React render dưới dạng text; không dùng HTML do model sinh.
Công thức giữ dạng text/ký hiệu trong nguồn, chưa thêm renderer LaTeX. Không có
workspace tabs/persistence/global undo hoặc context actions cho một block riêng.

## Cấu hình và trạng thái model thật

**Cập nhật 10/12/2026:** người dùng đã cho thử Groq thật; dịch/trắc nghiệm/tự
luận/giải thích/flashcards đều trả 200 và qua cache/history/export. Quota OpenAI
không được thử lại. Quality gate vẫn mở vì tự luận/giải thích thêm ý ngoài nguồn;
xem [GROQ_API_VERIFICATION_20261210.md](GROQ_API_VERIFICATION_20261210.md).
Đoạn 429 phía dưới ghi trạng thái lịch sử trước khi chuyển sang Groq.

Dùng lại `SUMMARY_ENABLED`, `SUMMARY_BASE_URL`, `SUMMARY_MODEL`, `SUMMARY_API_KEY`
và fallback khóa OpenAI chính thức đã có; xem [NODE_SUMMARIES](NODE_SUMMARIES.md).
Chưa cấu hình: vẫn đọc/xuất dữ liệu cũ, không hiện nút generation. API key chỉ ở
backend, không nằm trong request từ browser, cache fingerprint hay export.

Lượt thử thật09/12/2026 với404 ký tự giáo dục tổng hợp vẫn trả HTTP 429, API ứng dụng
502 và không lưu. Người dùng chọn **tạm giữ kiểm chứng API thật ở trạng thái chờ**;
không gọi lại model trong batch này. Code/fixture PASS không chứng minh chất lượng
dịch/đáp án/giải thích thật. Gate nghiệm thu nội dung bằng model thật vẫn mở.
Artifact riêng: `tmp/summary-live-ee56ff44-9320-4863-a159-560b073d1766/report.json`.

## API bổ sung

| Endpoint dưới `/documents/{id}` | Chức năng |
| --- | --- |
| `GET /tree/nodes/{node}/learning` | Configured và các snapshot/tùy chọn/lịch sử của node |
| `POST /tree/nodes/{node}/learning/build` | Generation explicit hoặc trả cache đúng policy |
| `GET /learning/{feature}` | Snapshot có source validation, kể cả sau rebuild |
| `GET /learning/{feature}/export?format=markdown\|json` | Xuất kết quả có provenance và cảnh báo stale |
| `GET /summaries/{summary}/export?format=markdown\|json` | Xuất tóm tắt hiện có |
| `GET /tree/nodes/{node}/export?...` | Xuất nguồn của nhánh với source/tree token hiện tại |

POST nhận `expected_source_fingerprint`, `expected_tree_fingerprint`,
`expected_chunk_set_id`, `max_chars` như chunk/summary; thêm:

```json
{"kind":"multiple_choice","item_count":3,"target_language":"en"}
```

`kind`: `translation`, `multiple_choice`, `essay`, `explanation`, `flashcards`.
`item_count` chỉ quy định số câu/thẻ; translation/explanation chia phần theo nguồn.
`target_language` chỉ quy định đích dịch; tác vụ học còn lại trả tiếng Việt.
Export nguồn cần query `expected_source_fingerprint` và `expected_tree_fingerprint`;
khác snapshot trả 409. Format ngoài markdown/json trả 422. File download dùng tên
ASCII cố định, attachment/no-store/nosniff qua proxy cùng origin.

## Validation, publication và history

- Cùng transport Responses/strict JSON/store=false/timeout/byte limits hiện có;
  không cấp tool cho model. Source instructions được coi là dữ liệu không tin cậy.
- Mỗi item có prompt/answer và evidence. Evidence giữ chunk/block, quote nguyên
  văn 1–400 ký tự (cho phép fragment công thức một ký tự), offset Unicode, hash,
  revision và bbox nếu có. Không tự suy bbox hoặc đổi nguồn sang block đầu nhánh.
- Trắc nghiệm phải có 4 lựa chọn không trống/khác nhau và index đúng 0–3. Essay và
  flashcards phải đúng số lượng; loại khác không nhận options/correct_option.
- Dịch phải có dẫn nguồn phủ tất cả cặp chunk/block đầu vào; nhiều hơn 8 fragment
  thì yêu cầu chọn mục con trước khi gọi model. Không cắt ngầm để giả dịch cả node.
  Coverage/quote đúng không chứng minh bản dịch giữ đủ mọi ý hoặc đáp án đúng.
- Dùng lại source budget 24.000 codepoints và output budget cấu hình (mặc định 3000
  tokens), không map/reduce. Output bị cắt/refusal/schema sai không được lưu.
- Cache key theo source chunk set + version/kind/ngôn ngữ/số lượng + endpoint/
  model/output budget. Không gộp bản dịch hai ngôn ngữ hoặc số câu khác nhau.
- OS task lock chặn duplicate cùng tác vụ/node/set trên máy. Nhả transaction
  lúc chờ provider, khóa/check lại nguồn/cây/chunk set trước khi commit.
  Không publish khi tài liệu thay đổi/xóa lúc chờ. Không implicit retry.
- `GeneratedFeature` giữ `node-learning-v1`, items và points/citations cùng index;
  answer phải khớp point.text. Summary snapshot v1 giữ nguyên. Managed snapshot
  hợp lệ được giữ khi edit/rebuild, gỡ FK node cũ; corrupt/legacy vẫn chặn thao tác
  phá nguồn. History API đọc snapshot riêng; node ID mới không tự nhận history cũ.

HTTP:404 ngoài scope;422 request sai;409 stale/budget/duplicate/citation hoặc nội
dung không hợp lệ;503 chưa cấu hình;502 provider/timeout/schema/refusal. Lỗi provider
không lộ raw body/key. API409 không có nghĩa model chưa tính phí nếu provider đã chạy.

## Kiểm chứng

Xem [WEEK6_7_VERIFICATION](WEEK6_7_VERIFICATION.md) cho regression, screenshots,
metric fixture và giới hạn nghiệm thu thật. Tests dùng DB/storage/provider giả lập;
không sửa dữ liệu người dùng hoặc đổi `.env`. UI giữ light/dark, drawer/focus và
render lifecycle trong Design System; không thêm production dependency.
