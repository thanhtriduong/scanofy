# Tuần 6–7 — implementation và nghiệm thu

09/12/2026. Rà `ROADMAP.md` theo source hiện tại, không đánh dấu phần cũ đã có
thành việc mới làm. Tuần 6 còn metric; tuần 7 còn các tác vụ ngoài summary,
source/history/export và kiểm chứng model thật.

## Kết quả theo tuần

| Hạng mục | Kết quả |
| --- | --- |
| Tuần 6 hierarchy/source/edit | Đã có trước batch; regression giữ nguyên |
| Tuần 6 metric | Hoàn tất công cụ offline, input hashes/validation, 8 tests và fixture parent sai |
| Tuần 7 summary | Giữ contract v1; thêm export |
| Dịch Anh/Việt | API/Reader/cache/history/source/export; từ chối dịch thiếu fragment |
| Trắc nghiệm/tự luận | 1–8 câu; 4 options/1 index với MCQ; đáp án/gợi ý trong disclosure |
| Giải thích nội dung/công thức | Có nguồn, hiển thị text/ký hiệu; không thêm thư viện math |
| Flashcards | 1–8 thẻ, mở mặt sau, có nguồn; chưa có SRS hoặc chấm điểm/lịch sử làm bài |
| Generated feature/history | Immutable chunk/source/tree snapshots; cache theo policy, recheck trước publish |
| Export | Markdown/JSON cho nhánh nguồn, kết quả và summary; provenance/stale label/error inline |
| Model thật | **CHỜ theo lựa chọn người dùng**; lượt thử tổng hợp vẫn HTTP 429, không lưu |

Tuần 6 đã đóng phần triển khai theo roadmap; không suy ra accuracy trên GT thật.
Tuần 7 hoàn tất phần code và fixture validation, **chưa sign-off model thật**.
Không công bố chất lượng AI hoặc hoàn tất benchmark tuần 5 từ kết quả này.

## Kiểm chứng

| Check | Kết quả |
| --- | --- |
| Backend full suite trên source cuối | **480/480 PASS**, 15.43s; JUnit `tmp/week6-7-backend.xml` |
| Frontend full suite | **38/38 PASS**, 1.6 phút |
| Ba luồng AI mới | PASS; tạo đủ các loại, cache/reload, source, export, history/stale, mobile và HTTP 429 |
| Final AI retest | **3/3 PASS**, canonical cache options và lỗi export sau full run |
| `npm run lint` | PASS |
| `npx tsc --noEmit` | PASS |
| `npm run build -- --webpack` | PASS; compile/typecheck/pages/traces, routes giữ nguyên |
| Metric CLI | PASS trên fixture hash-bound cố ý sai parent; report `tmp/hierarchy-metrics-week6/report.json` |
| `git diff --check` | PASS |

Backend tests mới kiểm đủ 5 kinds, cache không gọi lại provider, không tạo paid
variant vì tùy chọn không dùng, quotes/source scope, JSON/schema/count/options sai,
stale tokens/unconfigured, history qua edit/rebuild, source đổi trong lúc provider
đang chạy, corrupt cache chặn tree edit, export scope/token/summary datetime,
translation coverage và fragment công thức một ký tự. Transport được tái sử dụng
với regression summary/refusal/incomplete/budget/rollback hiện có.

Browser suite giữ toàn bộ geometry PDF/image, rotation/CropBox/DPR/EXIF,
overlay culling, upload, correction conflict, tree editing, summary history,
Inspector draft/focus/resize và light/dark/responsive. Test mới đi qua proxy cùng
origin và FastAPI/SQLite thật, fake HTTP provider; không dùng model thật để giả
chứng cứ nội dung. Lỗi export không được tải thành file thành công.

## API thật và giới hạn nghiệm thu

Đã gọi đúng **một** POST summary trên đoạn giáo dục tổng hợp 404 ký tự với SQLite
và lock directory riêng; provider trả 429, API trả 502, `saved=false`. Không truy cập
DB hoặc gửi tài liệu người dùng. Artifact:
`tmp/summary-live-ee56ff44-9320-4863-a159-560b073d1766/report.json`.

Người dùng chọn **tạm giữ kiểm chứng API thật ở trạng thái chờ**. Không retry,
không chạy thêm live learning calls. Sau khi quota/model phục vụ được, cần kiểm
tra summary, câu hỏi và explanation có nguồn, rồi review translation/MCQ/essay/
flashcards trên đoạn ngắn; đây vẫn là gate riêng, không được tick bằng fixture.

Quote/offset/coverage hợp lệ chỉ xác minh truy vết, không xác minh đáp án hoặc
suy luận. Metric hierarchy cần reference thật cùng source fingerprint được duyệt
độc lập; các số synthetic không phải accuracy sản phẩm.

## UI review

Tiếp tục Design System hiện có và `ui-ux-pro-max`: native labels/select/radio/details,
loading/disabled/error gần hành động, một vùng chọn tác vụ, kết quả theo hàng,
không thêm card/gradient/dependency. Summary là action phụ; generation trong
form đang chọn là primary. Source lifecycle/focus/drawer vẫn dùng owner cũ.

| Vùng | Before | After |
| --- | --- | --- |
| Reader/Inspector | [Reader batch trước](../design-system/scanofy/implementation-evidence/reader-after-light-1440.png) | [Learning desktop](evidence/week6-7/learning-desktop.png) |
| Mobile | [Inspector trước](../design-system/scanofy/implementation-evidence/inspector-after-dark-390.png) | [Learning mobile dark](evidence/week6-7/learning-mobile-dark.png) |

Đã xem ảnh. Dùng PDF geometry tổng hợp và response fixture để review UI; không
dùng các ảnh này để đánh giá nội dung giáo trình/model. Chưa có golden visual
regression CI hoặc chứng nhận screen reader/WCAG toàn ứng dụng.

## Phạm vi source

- Mới: hierarchy evaluator/fixtures; learning schemas/service/API; NodeLearningPanel,
  NodeExportActions và tests.
- Reuse: Responses transport, immutable source/citation validator, source/tree locks,
  GeneratedFeature JSON + nullable node FK, source navigation/Inspector hiện có.
- Mở rộng API bằng route learning/export; không thay payload endpoints summary cũ.
- Không thêm dependency/migration/routes trang mới, không sửa `.env`, không reprocess
  OCR, không gọi model thêm sau khi người dùng chọn chờ, không commit/push/deploy.
- Bảo toàn thay đổi Design Foundation/Shell/Reader đã có và sửa thumbnail của user.

Hướng dẫn: [Hierarchy metric](HIERARCHY_EVALUATION.md), [Learning/API](NODE_LEARNING.md),
[Summary](NODE_SUMMARIES.md), [Roadmap](../ROADMAP.md).
