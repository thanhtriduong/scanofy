# Metric hierarchy v1 — tuần 6

Đã có công cụ offline `ai/evaluation/hierarchy.py`; không gọi model, OCR, API
hoặc database ứng dụng. Đánh giá cây dự đoán với cây reference **cùng snapshot**.
Đây là công cụ đo, chưa phải kết luận accuracy trên giáo trình thật đã duyệt.

## Input và cách khớp

Hai JSON dùng `source_fingerprint` SHA256 và `nodes[]` theo GET tree hiện có:
`id`, `parent_id`, `node_type`, `block_ids` trực tiếp, `order_index`, `level`
và `page_start/page_end` nếu đã biết. Có thể giữ các field khác của response.
Reference nên có `review_status`; thiếu thì report ghi `unreviewed`, không tự
đánh dấu verified. Reference phải gán mỗi block đúng một lần và bao phủ nguồn.

Khớp node theo tập **direct source block IDs**, root có identity riêng; không
khớp theo UUID/tên mục. Vì vậy rename/ID khác không tự làm sai metric. Phải dùng
GT bound vào cùng output/correction fingerprint; khác nguồn thì từ chối so sánh.
Chưa có matching bbox/fuzzy text giữa hai OCR output khác nhau.

Refuse cây sai cấu trúc: ID/order trùng, thiếu parent, cycle, nhiều root, document
node ngoài root, nonroot không có source anchor, depth khai báo sai, page range
không hợp lệ hoặc quá giới hạn depth 64/nodes 100000. Không biến lỗi input thành
score0. Duplicate ownership trong prediction được đếm/phạt; reference trùng thì
không hợp lệ. CLI trả exit2 khi input không hợp lệ.

## Các metric

| Metric | Ý nghĩa |
| --- | --- |
| Heading precision/recall/F1 | Chapter/section có đúng direct source anchors không; không dùng label |
| Parent-edge precision/recall/F1 | Quan hệ cha–con theo source anchor, gồm cả block leaves |
| Block–ancestor precision/recall/F1 | Mỗi block có đúng các chapter/section bao quanh; gồm heading node sở hữu block |
| Order-adjacency precision/recall/F1 | Các cặp node kề nhau theo order; độc lập với UUID |
| Source coverage | Tỷ lệ block reference được gán đúng một lần trong prediction |
| Missing/unexpected/duplicate assignments | Nguồn bị thiếu, ngoài reference, hoặc bị gán lặp |
| Node-type/depth accuracy | Số node cùng anchor có đúng type/depth chia tổng node reference, gồm root |
| Page-range accuracy | So khoảng trang trên node khớp mà reference có đủ range; không có thì null |
| Exact structure | Toàn bộ heading/edge/order, ownership, type/depth và số node khớp; không chấm tên mục |

PRF dùng multiset nên lặp prediction không được cộng điểm miễn phí. Hai tập
rỗng đúng nhau cho 1; prediction rỗng khi reference không rỗng cho 0. Exact structure
không gộp page-range score; cần đọc metric range riêng.

## Chạy lại

```powershell
.\be\.venv\Scripts\python.exe -m ai.evaluation.hierarchy `
  --reference ai/datasets/hierarchy/synthetic.reference.json `
  --prediction ai/datasets/hierarchy/synthetic.prediction.json `
  --output tmp/hierarchy-metrics-week6/report.json
```

Fixture được viết tay, **tổng hợp**, cố ý đặt sai parent một section và đổi depth
cả nhánh. Heading F1=1, parent-edge F1=2/3, ancestor F1≈0.75, depth accuracy=0.5,
source coverage=1, exact=false. Như vậy phát hiện sai cấu trúc dù heading/coverage
đều đủ. Input hashes và trạng thái reference nằm trong report; report không chứa
text hoặc nodes của tài liệu.

8 tests kiểm matching, sai parent/depth, thiếu/lặp/ngoài nguồn, malformed/cycle,
snapshot mismatch và CLI/hash. Cần reference hierarchy trên tài liệu thật được
review độc lập trước khi công bố accuracy; không lấy cây tự sinh làm GT cho nó.
