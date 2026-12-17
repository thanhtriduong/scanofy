# LightGBM v2 — lịch sử gói duyệt và giới hạn test độc lập

> Tài liệu lưu trữ: mô tả một giai đoạn trước. Trạng thái hiện tại: [STATUS](../../HEADING_LEVELS_V2_STATUS.md); lệnh đang dùng: [README v2](../../../ai/heading_levels/v2/README.md).

**Cập nhật cuối 17/12/2026:** theo yêu cầu người dùng giao trợ lý kiểm và làm
tiếp, đã sửa nhãn/alignment theo ảnh nguồn và chạy đánh giá riêng
`heading-v2-heldout-agent-review-r1`. Nhãn do trợ lý tự kiểm; không tạo biên bản
hai người duyệt và không mở gate nghiệm thu chính thức. Điểm đã mở được ghi
trong `reports/assessment-exposure.json`; bộ này không còn là test mù.
Xem [kết quả hoàn tất](../../HEADING_LEVELS_V2_HELDOUT_ASSESSMENT.md).

Các mục dưới đây ghi lại bước chuẩn bị và hướng dẫn duyệt trước khi chạy
assessment. Những câu “chưa mở điểm” chỉ áp dụng ở thời điểm chuẩn bị đó.

## Trạng thái hiện tại

Claude đã có study đối chứng `heading-v2-pilot-compare03`, cải thiện cấu trúc
`heading-v2-pilot-structure05`, demo development và freeze
`heading-v2-freeze-r1`. Vòng này tái dùng các phần đó, không huấn luyện lại,
không sửa file trên đường suy luận đã freeze và không thay model production.

Freeze lập lúc `2026-12-16T20:45:54.373058+00:00`; đã kiểm hash candidate,
logistic/random forest, model v1 và 12 file mã. SHA-256 nội dung freeze:
`b8ca9bd2a0e81761836388bdf68c0afb39e76779815db934fd6d51eb6f87dac1`.

Bộ mới `ai/datasets/local/heading-v2-test-r1`: 5 nguồn, 25 trang, 5 family,
10 output hoàn tất của MinerU/PaddleOCR. Gồm hai tài liệu pháp luật scan,
hai bài báo hai cột và một báo cáo; chưa có SGK. Không gộp điểm pilot/dev
với kết quả test này và không coi số dòng OCR là số mẫu độc lập.

## Phần Codex vừa hoàn thành

Đã xem trực tiếp toàn bộ 25 ảnh trang gốc, lấy lớp text của PDF chỉ để định vị
ở ba nguồn digital; hai nguồn scan không có lớp text, dùng vùng và bản chép
đề xuất từ ảnh nguồn. Không đọc prediction model để quyết định nhãn.

| Nguồn | Node đề xuất | Heading đề xuất |
|---|---:|---:|
| Thông tư 32 | 20 | 12 |
| Nghị định 81 | 18 | 10 |
| Bài báo Cần Thơ | 22 | 10 |
| Bài báo Đà Nẵng | 30 | 17 |
| Báo cáo UNESCO | 14 | 6 |
| Tổng | 104 | 55 |

Các số là đề xuất trước duyệt, chưa phải thống kê GT cuối. Cả năm annotation
giữ `status=draft`, `complete=false`, `reviewer=null`, `review_events=[]`.
Phân bố depth đề xuất: cấp 1 có 16, cấp 2 có 32, cấp 3 có 7, chưa có cấp 4.
Những vai trò khác gồm document title, caption, running header, nhãn tóm tắt
trong chương, chữ trong hình và khoản luật/bước phương pháp không phải mục.

Các ca cần quyết định rõ:

- “Tóm tắt/Abstract” của bài Đà Nẵng là prefix inline cùng paragraph; đề xuất
  là heading nhưng chỉ khoanh vùng prefix. Không gán cả paragraph thành heading.
  Duyệt theo cùng quy ước abstract của pilot, không theo model trả gì.
- “Bạo lực học đường liên quan đến SOGIE là gì?” ở đầu chương 2 UNESCO được
  đề xuất là subtitle/callout, không tạo một cấp mục nằm giữa chương 2 và 2.1.
- Gộp “Chương I/II” với tên chương thành một heading; tiêu đề Điều nhiều dòng
  vẫn là một heading. Các khoản 1/2/a/b không tự trở thành section.
- Kiểm tra heading bị bỏ ngoài danh sách, cả các trang không có heading;
  không chỉ xác nhận 55 node đã được đề xuất.

Đã tạo 10 alignment proposal bằng aligner frozen, không sửa aligner theo
test. Quan hệ trên 110 lượt heading nguồn (55 × hai engine) hiện là:
93 one-to-one, 13 split, 4 merged; không có missing/ambiguous **ở heading**.
Đây là coverage proposal, không chứng minh transcription hoặc mapping đúng.
Các role khác vẫn có missing và một ambiguous phải được người duyệt xử lý.

## Cách người dùng tiếp tục

Mở:

`ai/datasets/local/heading-v2-test-r1/review/index.html`

1. Người A mở từng tài liệu, xem đủ năm trang, sửa/thêm/xóa node và kiểm
   role/depth/cha/vùng. Điền tên thật, xác nhận từng trang, xuất JSON.
2. Người B mở cùng trang, nạp JSON của A, kiểm lại đủ năm trang và xuất bản
   tiếp. Form ghi đúng tên người đã làm; đây là duyệt có xem nhãn đề xuất,
   không phải hai người tự gán nhãn mù. Không báo Cohen kappa như thí nghiệm
   gán nhãn độc lập trước phân xử từ quy trình này.
3. Lưu 5 bản sau lượt B vào `review/submissions/source/`, import rồi tạo lại
   packet để alignment khớp hash của nhãn đã duyệt. Nhãn đã sửa làm alignment
   cũ mất hiệu lực, kể cả khi chỉ metadata/trạng thái thay đổi.
4. Kiểm 10 trang alignment: mỗi node có vùng nguồn đỏ, block OCR xanh, chữ/ID
   để sửa liên kết. Kiểm cả các vùng negative của mọi trang. Xuất JSON và lưu
   vào `review/submissions/alignment/`.
5. Import alignment, audit và kiểm blocker. Chỉ sau khi người dùng xác nhận
   sẵn sàng chấm mới chạy `finish`.

File JSON người dùng xuất không tự ghi vào dataset, tránh thao tác web vô tình
đổi GT. Import kiểm nguồn/hash/ID/parent/depth/receipt rồi archive bản cũ.
Công cụ kiểm tra receipt được cung cấp, không thể chứng minh người có tên
trong file thực sự đã đọc; khai báo phải trung thực.

Lệnh từ `D:\EduScan\ai`:

```powershell
$python = '..\be\.venv\Scripts\python.exe'
$test = 'datasets/local/heading-v2-test-r1'
$freeze = 'evaluation_runs/heading-v2-freeze-r1'

# Sau khi hai người kiểm nhãn nguồn:
& $python -X utf8 -m heading_levels.v2.test_review accept $test "$test/review/submissions/source"
& $python -X utf8 -m heading_levels.v2.test_review packet $test $freeze

# Sau khi người kiểm alignment đã xuất đủ file:
& $python -X utf8 -m heading_levels.v2.test_review accept $test "$test/review/submissions/alignment"
& $python -X utf8 -m heading_levels.v2.test_review audit $test $freeze

# CHỈ sau khi có xác nhận sẵn sàng chấm; chưa chạy trong vòng chuẩn bị này:
& $python -X utf8 -m heading_levels.v2.test_review finish $test $freeze evaluation_runs/heading-v2-test-final01
```

Lệnh `finish` yêu cầu hai người khác nhau đã kiểm đủ trang nguồn, receipt còn
khớp nodes, toàn bộ alignment và negatives được kiểm và không còn ambiguous.
Lệnh kiểm nguyên vẹn source/OCR/freeze rồi mới gọi `final_test lock/run` đã
đóng băng, ghi `test.json`, `records.json` và `REPORT.md`. Nếu output đã tồn
tại sẽ không ghi đè. Không dùng trực tiếp scorer cũ để bỏ qua gate review mới.

## Bằng chứng kiểm tra

- 16 test mới trong `be/tests/test_heading_v2_test_review.py` kiểm receipt
  giả/thiếu/stale, cùng tên khác hoa thường, trang chưa duyệt, negative chưa
  kiểm, ambiguous, hash OCR thay đổi và không ghi dữ liệu khi batch lỗi.
- Nhóm regression heading/hierarchy/engine: **118 ca đạt**, gồm 102 đã có và
  16 ca mới; không phải toàn bộ test ứng dụng.
- Kiểm giao diện bằng Edge headless với fixture: danh sách 5 nguồn, chặn
  xuất khi thiếu xác nhận trang, xuất/import hai lượt source, reset checkbox,
  overlay alignment, chặn xuất alignment chưa kiểm và hash JS/Python khớp.
  Các receipt fixture nằm riêng trong `tmp/heading-test-review-ui-fixtures/`,
  tuyệt đối không được dùng làm quyết định người thật hoặc import vào dataset.
- Audit thật `reports/release-readiness.json` hiện có 15 blocker theo file:
  5 nguồn chờ hai người kiểm và 10 alignment chờ kiểm. Không phải 15 lỗi model.
- Test thật chưa có `test-lock.json`, chưa có điểm mới, không gọi lại OCR
  hoặc API trả phí. Bản nhãn trước đề xuất và mọi thay đổi đều có history.

Sau khi có quyết định duyệt thật mới tiếp tục đợt chấm, phân tích sai số và
cập nhật báo cáo/demo bằng điểm test. Không có kết luận độ chính xác mới ở
tài liệu chuẩn bị này.
