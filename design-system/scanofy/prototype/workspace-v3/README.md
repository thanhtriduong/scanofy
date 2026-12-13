# Workspace v3 — một màn hình cho Đọc, AI và Canvas

> **Đã triển khai vào `fe/` (12/12/2026).** Những điểm khác prototype được ghi trong
> [WORKSPACE-RESTRUCTURE.md](../../WORKSPACE-RESTRUCTURE.md).

12/12/2026 · **Prototype độc lập để review**, dữ liệu tổng hợp. Không phải frontend
production, không gọi API/OCR/model, không đọc tài liệu người dùng.

## Vấn đề cần giải

Luồng hiện tại trong app (đã xem trên tài liệu 12 trang thật):

1. Tạo một kết quả AI mất 5 bước: chọn mục ở tab *Mục lục* → đổi sang tab *AI*
   (cây biến mất) → bấm *Chuẩn bị nội dung AI* → cuộn xuống → chọn tác vụ trong
   dropdown → *Tạo kết quả*.
2. Trình đọc và Canvas tách rời: chỉ tạo được AI ở Trình đọc; Canvas chỉ đặt
   được kết quả đã có, và danh mục bên trái là danh sách block phẳng, không có cây.
3. PDF bị ép bởi hai sidebar trái và ba hàng thanh công cụ.
4. Panel phải dồn cây, nguồn, chunk, cấu hình, kết quả, lịch sử và xuất file.

## Bố cục

```text
┌ Thư viện / tên tài liệu · MinerU ─────── [Đọc|Canvas] ── Ctrl K · panel · theme ┐
├ Mục lục ──────┬ Tài liệu hoặc Canvas ───────────────┬ AI theo phạm vi ──────────┤
│ Cây nội dung  │ 1 hàng công cụ                       │ Phạm vi: mục/đoạn, trang  │
│  └ kết quả AI │ Trang PDF, bôi đen → thanh nổi       │ Tùy chọn: ngôn ngữ, số câu│
│ kéo được      │ hoặc board kéo/thả, nét đứt = nguồn  │ 6 tác vụ, bấm là chạy     │
│               │                                      │ Kết quả có nguồn/xuất     │
└───────────────┴──────────────────────────────────────┴───────────────────────────┘
```

| Nhu cầu | Cách làm trong v3 | Thay thế khi không kéo được |
| --- | --- | --- |
| Chọn phạm vi | Bấm mục trong cây, bấm đoạn trên trang, hoặc **kéo mục/đoạn vào bảng AI** | Bấm; Enter trên đoạn; Ctrl K → "Đi tới …" |
| Tạo AI | **Một lần bấm** vào 1 trong 6 nút. Tùy chọn (ngôn ngữ, số câu) luôn hiện phía trên, không ẩn trong hộp thoại | Ctrl K → tên tác vụ |
| Hỏi nhanh trên chữ | Bôi đen → **Giải thích / Dịch / Lên Canvas**; phạm vi là đoạn chứa vùng chọn | Bấm đoạn rồi dùng bảng AI |
| Đặt lên Canvas | Kéo mục, đoạn (tay cầm bên phải đoạn) hoặc thẻ kết quả vào board | Nút **Lên Canvas** ở phạm vi, kết quả, thanh nổi |
| Làm việc trên Canvas | Cây và bảng AI vẫn mở: tạo kết quả ngay trên Canvas, rồi kéo thẻ ra cạnh nguồn | Phím mũi tên di chuyển thẻ, Delete gỡ thẻ |
| Đối chiếu nguồn | Chip **Tr.x** ở mọi kết quả và thẻ: mở đúng đoạn, giữ kết quả đang mở | — |
| Tìm lại kết quả | Kết quả nằm ngay dưới mục trong cây và trong bảng AI (lọc *Phạm vi này / Tất cả*) | — |

Kết quả trùng (cùng phạm vi, tác vụ, tùy chọn) sẽ **mở lại bản đã lưu** thay vì
tạo lại; muốn tạo mới phải bấm **Tạo bản mới**, kết quả mới được ghi là *bản 2*.
Chọn mục, kéo thả, mở nguồn hay khôi phục bố cục đều không gọi AI. Ghi chú về
phí nằm ngay dưới các nút tác vụ.

Responsive: từ 1280px trở lên hiện đủ 3 vùng. Từ 900 đến 1279px, cây chuyển thành
drawer còn bảng AI vẫn cố định. Dưới 900px, cả hai là drawer, mở bằng thanh
*Mục lục / AI* ở đáy màn hình; nút AI có badge đếm số kết quả của phạm vi đang chọn.

## Mở để thử

Từ root `D:\EduScan`:

```powershell
.\be\.venv\Scripts\python.exe -m http.server 8768 --bind 127.0.0.1 --directory design-system/scanofy
```

[Mở prototype](http://127.0.0.1:8768/prototype/workspace-v3/) ·
[Đọc sáng](evidence/read-light.png) · [Đọc tối](evidence/read-dark.png) ·
[Canvas](evidence/canvas-light.png) · [Mobile](evidence/mobile-ai.png).

## Thử trong một phút

1. Bấm **3. Các yếu tố ảnh hưởng** trong cây, rồi bấm **Tóm tắt** ở bảng phải.
   Kết quả hiện ở bảng AI và dưới mục trong cây.
2. Bấm **Tr.3** trong kết quả: trang 3 cuộn tới đúng đoạn và kết quả vẫn mở.
3. Kéo **2.2. Pha tối** từ cây thả vào ô phạm vi. Phạm vi đổi, không có gì được tạo.
4. Bôi đen một câu trên trang → **Giải thích**.
5. Chuyển sang **Canvas**, bấm **Đặt phạm vi lên Canvas**, rồi kéo thẻ kết quả từ
   bảng AI vào board. Đường nét đứt nối kết quả với nguồn của nó.
6. Thử Ctrl K, giao diện tối, thu hẹp cửa sổ xuống 1024px và 390px.

## Giới hạn

- Kết quả AI là văn bản ghép lại từ chính câu nguồn, sau ~0,9 giây. Không phản
  ánh chất lượng hay độ trễ của Groq/OpenAI.
- Trang tài liệu là HTML tổng hợp, không phải PDF.js. Không chứng minh được
  geometry, rotation/CropBox, hay hiệu năng khi tài liệu dài.
- Phạm vi theo vùng bôi đen được quy về **đoạn chứa vùng chọn**, vì backend hiện
  tạo AI theo node/block, không theo đoạn trích tùy ý.
- Chưa có: chỉnh cây bằng kéo thả, sửa OCR, lịch sử phiên bản đầy đủ, nhiều tài
  liệu cùng lúc, kiểm tra với screen reader, hay persistence đồng bộ giữa các máy.
- LocalStorage `scanofy.workspace-v3` chỉ lưu dữ liệu demo: phạm vi, kết quả mẫu,
  vị trí thẻ, camera và theme. Dữ liệu hỏng thì quay về mặc định.

## Kiểm thử

Với server đã chạy, từ root:

```powershell
node design-system/scanofy/prototype/workspace-v3/tests.cjs
```

**20/20 PASS** ([results.json](evidence/results.json)), dùng Playwright có sẵn
trong `fe`, không cài thêm package. Bộ test gồm: tạo kết quả bằng một lần bấm,
mở lại bản đã lưu và tạo bản 2, hủy khi đang tạo, trắc nghiệm theo số câu,
citation mở đúng đoạn, kéo chuột thật từ cây sang bảng AI và Canvas, kéo đoạn,
thanh nổi khi bôi đen, đường nối nguồn, di chuyển/lưu/gỡ/hoàn tác thẻ, Ctrl K,
xuất file, drawer tablet/mobile có Escape và trả focus, kiểm tra không tràn ngang
ở 320–1440px sáng/tối với chiều cao 568px, storage hỏng, không có lỗi JS và chỉ
có request GET cùng origin.

Lỗi tìm ra và đã sửa trong lúc kiểm thử: lớp phủ thả chặn sự kiện kéo, thẻ đặt
tự động chồng lên nhau hoặc nằm ngoài khung, thẻ bị che mất nút gỡ, trang giấy
tràn ngang trên mobile, font serif mất dấu tiếng Việt, và câu giải thích mẫu
suy diễn nhân quả không có trong nguồn.
