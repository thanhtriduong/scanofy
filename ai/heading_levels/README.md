# heading_levels — dữ liệu cho LightGBM dự đoán cấp tiêu đề

V2 có workspace nghiên cứu riêng tại [v2/README.md](v2/README.md), gồm nhãn nguồn
độc lập engine, runner/aligner, feature ngữ cảnh, LightGBM và decoder. Theo dõi
[trạng thái hiện tại](../../docs/HEADING_LEVELS_V2_STATUS.md); kết quả nghiên cứu chưa thay v1.

Engine OCR không cho cấp tiêu đề đáng tin (MinerU gán cấp 2 cho mọi tiêu đề). Gói này dựng bộ dữ liệu có nhãn
tự động: bản PDF của một bài Wikipedia tiếng Việt cho MinerU đọc, bản HTML cùng phiên bản (revid) cho cấp thật.

Chạy từ `ai/` bằng Python của `be/.venv` (MinerU và luật hierarchy-v2 nằm ở backend):

```powershell
cd D:\EduScan\ai
..\be\.venv\Scripts\python.exe -I -X utf8 -c "import sys,runpy; sys.path.insert(0,'.'); sys.argv=['x','datasets/local/heading-levels-v1']; runpy.run_module('heading_levels.fetch', run_name='__main__')"
```

Thay `heading_levels.fetch` bằng `heading_levels.parse` rồi `heading_levels.build` cho hai bước sau.

| Bước | Việc | Đầu ra (trong `datasets/local/heading-levels-v1/`, Git bỏ qua) |
|---|---|---|
| `fetch` | Bài trong `candidates.py` có ≥ 8 mục; PDF cắt 8 trang đầu, HTML cùng revid | `docs/<bài>/source.pdf`, `source.html`, `manifest.json` |
| `parse` | MinerU qua đúng adapter và normalizer của app, không ghi DB; chạy tuần tự, chạy lại được | `docs/<bài>/mineru.normalized.json` |
| `build` | Khớp tiêu đề HTML vào khối theo thứ tự, trích 30 đặc trưng, chia theo tài liệu | `blocks.csv`, `split.json`, `report.json`, `DATASET.md` |

Nhãn: 0 = không phải tiêu đề, 1 = tên bài, 2–4 = h2–h4 (h5 trở xuống gộp vào 4). Khối mà tiêu đề dính liền đoạn
văn, hoặc trùng chữ một tiêu đề nhưng không khớp được, bị loại khỏi tập thay vì gán 0.

Đặc trưng không cần font: `size` là chiều cao dòng ước từ diện tích bbox chia số ký tự, so với đoạn văn của chính
tài liệu, nên dùng được cho cả bản scan. Cột `rule_pattern`/`rule_rank` là kết quả của luật hierarchy-v2.

Huấn luyện: `heading_levels.train` (cần `be/requirements-ml.txt`) ghi `model/` và `results/RESULTS.md`, gồm cross-validation 6 fold theo tài liệu và so sánh với cấp gốc của engine, luật v2, LightGBM một tầng và hai tầng (luật phát hiện, LightGBM xếp cấp tiêu đề không đánh số). Thử trên tài liệu thật: `results/OUT_OF_DOMAIN.md`.

Trong app: backend tính đặc trưng bằng `be/app/services/heading_model.py` (bộ dữ liệu dùng chung hàm này) và đọc mô hình từ `be/app/ml/heading-levels-v1-levels.txt`. Huấn luyện lại thì chép file mô hình mới sang đó và nâng `VERSION` trong `be/app/services/hierarchy.py`.

Giới hạn: bố cục Wikipedia khá đồng nhất. Tập test cuối cần thêm trang SGK, văn bản luật và bài báo gán tay.
