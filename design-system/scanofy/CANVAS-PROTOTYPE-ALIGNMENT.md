# Căn Canvas production theo prototype — 11/12/2026

Người dùng phản hồi bản tích hợp chưa giống prototype. Đối chiếu trực tiếp
[prototype đã duyệt](prototype/canvas/index.html),
[ảnh prototype](prototype/canvas/evidence/canvas-light.png) và
[bản tích hợp trước](evidence/canvas-production/canvas-results-light.png).

Lần tích hợp trước kiểm chứng thao tác/dữ liệu nhưng thiếu gate đo mức tương đồng
bố cục. Sidebar ứng dụng, thanh xử lý OCR, thẻ cao cố định và selection toolbar
trên board đã làm mất cấu trúc của prototype.

## Các điểm đã sửa

| Thành phần | Bản trước | Bản căn theo prototype |
| --- | --- | --- |
| Workspace | Canvas trong khung Reader/sidebar232px | Toàn chiều ngang; sidebar và processing tools ẩn riêng trong Canvas |
| Header | Header Reader và breadcrumb nhiều tầng |54px, brand Scanofy, tên tài liệu, chuyển view và theme |
| Toolbar | Hành động tách thành2 vị trí |46px; select/hand, undo/redo, selection actions cùng hàng |
| Catalog | Tabs dạng ô trước search | Heading → search → tabs underline → danh mục → hướng dẫn footer |
| Mật độ | Text/action lớn, border/shadow mạnh | Catalog278px; divider, type12px, metadata11px; border/shadow nhẹ |
| Card | Title chung theo trang, body cố định160px | Title nội dung; kind label; body tự cao, tối đa220px; width310/300px |
| Citation | Một nút Xem nguồn chung | Link trang/trích dẫn ngay footer từng card; nguồn cũ vẫn disabled |
| Connections | Curve chỉ một hướng, không nhãn | Nét đứt có nhãn nguồn, chọn mép theo vị trí; quan hệ thủ công tách riêng |
| Companion |42% chiều ngang, chrome Reader |400px/360px, bắt đầu cùng catalog; source header/footer gọn, dùng PDF thật |
| Mobile | Header/sidebar và chiều cao kế thừa Reader | Header54px, toolbar2 hàng88px, catalog có nút đóng, source thay canvas dưới1024px |

Canvas dùng tokens/font/icons hiện có. Local token `--canvas-surface` mix các
surface/border hiện có; `--canvas-card` dùng background hoặc surface-raised theo
theme. Không thêm global palette, dependency, route hoặc contract.

## Kiểm chứng

- Full regression **45/45 PASS**:39 regression trước canvas và6 canvas scenarios.
- Visual/source-edge follow-up **6/6 PASS**,0 skipped/flaky/pageerror. Kiểm tra
  endpoint đường nguồn theo bounding box thẻ thực và SVG screen matrix tại zoom
  khác100%, không chỉ so chuỗi path với công thức implementation.
- Test đo ở1440×1000: header54px, toolbar46px, catalog x0/y100/width278px,
  board x278/y100/width1162/height874px. Selection actions thuộc toolbar.
- Card đoạn ngắn cao dưới230px, không blank body cố định; source Tr.3/title nội
  dung. Dark dùng surface-raised; width mobile300px, không overflow.
- Companion giữ selection qua fit/resize tới khi người dùng wheel/touch/pointer/
  keyboard trong PDF. Chỉ áp dụng trong companion; Reader giữ page tracking cũ.
  Một renderer và các owners/drafts được giữ qua đổi view.
- Smoke chỉ đọc3 tài liệu thật: Vintern thiếu bbox, PaddleOCR, MinerU12 trang;
  cả3 PASS,0 pageerror,0 mutation,0 model call. Không rerun OCR.
- Lint/typecheck và production Webpack build PASS; routes/dependencies không đổi.

Evidence ở `evidence/canvas-alignment`; giữ nguyên ảnh trước để review:

- [Board với nguồn/kết quả](evidence/canvas-alignment/canvas-linked-source-light.png)
- [Header/catalog ở cùng viewport prototype](evidence/canvas-alignment/canvas-prototype-aligned-light.png)
- [Dark](evidence/canvas-alignment/canvas-prototype-aligned-dark.png)
- [Mobile](evidence/canvas-alignment/canvas-prototype-aligned-mobile.png)
- [Source companion](evidence/canvas-alignment/canvas-source-light.png)
- [Regression](evidence/canvas-alignment/browser-results.json),
  [visual follow-up](evidence/canvas-alignment/visual-followup.json),
  [real data smoke](evidence/canvas-alignment/real-smoke-results.json)

Browser tests dùng proxy/backend thật với provider giả lập; không chứng minh lại
chất lượng suy luận AI. Screenshot chờ theme ổn định và tắt transition lúc chụp.

## Khác biệt có chủ đích với demo

Canvas production lấy đoạn/kết quả đã lưu theo tài liệu thật, nên không tự chèn
ba card demo hoặc gán citation mẫu. Tạo AI chạy theo mục qua flow/API hiện có;
toolbar dẫn tới tác vụ thật. Không gán AI cho nhóm đoạn tùy ý bằng cách âm thầm
mở rộng nguồn sang toàn mục. Companion hiển thị PDF/image thật thay HTML mô phỏng.

Không thay business owners, API/backend/OCR, model config hoặc keys. Chưa có
multi-document tabs, note editor, palette hay backend layout sync. Các khác biệt
dữ liệu/scope được ghi rõ thay vì đưa chức năng mẫu vào production.
