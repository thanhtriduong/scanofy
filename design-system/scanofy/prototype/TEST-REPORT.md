# Prototype test report

09/12/2026 · **17/17 automated scenarios PASS** trên Chromium với Playwright đã có.
Test command: `node design-system/scanofy/prototype/tests.mjs` với local server8765.
Không gọi application backend, OCR hoặc API trả phí; không cài dependency.

Kết quả chi tiết: [results.json](test-results/results.json).
Ảnh đã xem: [desktop](test-results/workspace-desktop.png),
[mobile](test-results/workspace-mobile.png).

| Nhóm | Điều đã kiểm |
| --- | --- |
| Preview | Không tạo tab, Escape trả focus đúng trigger |
| Tabs | Open/activate không duplicate, pin protection, move và drag reorder trong partition |
| Selection | Paper→block list; list→page/region; missing bbox chỉ page fallback |
| Editing | Draft qua tab switch, dirty close cancel/discard, local save/undo/redo |
| Keyboard | Palette query/arrows/Enter, ShiftF10 menu, native input undo không đổi saved record |
| Browser ownership | Synthetic key events CtrlW/L/F/T không bị preventDefault; không thử đóng browser thật |
| Panels | Pointer/keyboard resize, collapse/focus-mode restoration; mobile focus wrap/Escape/inert |
| Persistence | Tab/page/selection/size restore; raw edits không serialize; demo snapshot stale clear |
| Upload | Metadata-only simulation; không gửi mutation request |
| Storage | Invalid JSON, sai schema shape, write failure vẫn dùng được |
| Responsive | 320/390/768/1024/1280/1440 trong các scenarios; ≥1280 canvas≥560 trong ca đo |

Trong quá trình kiểm có sửa timing assertion cho toolbar, cách inject stale storage
để tránh beforeunload ghi đè fixture, và header overflow3px ở320px. Lượt cuối pass
trên source prototype cuối cùng; không bỏ ca kiểm thất bại để có kết quả xanh.

## Chưa được chứng minh

- PDF.js/rotation/CropBox/EXIF/DPR, backend source/revision conflict, OCR accuracy.
- Memory khi nhiều PDF thật, router Back/Forward, cross-account/device sync.
- Production persistent undo, multi-file upload semantics, tree drag.
- NVDA/VoiceOver, Firefox/Safari, mọi hệ điều hành/IME/layout keyboard.
- WCAG conformance, accessibility certification hoặc latency benchmark.

Prototype là công cụ review interaction, không phải code để copy nguyên vào React.
Frontend hiện tại không được đổi bởi những tests này.
Đã smoke thêm chế độ mở trực tiếp `file://`: mở Reader và selection hai chiều chạy,
không có page error trong ca đó. Object actions dùng dialog, chưa kiểm popover
neo theo pointer/viewport collision như một context menu production hoàn chỉnh.
