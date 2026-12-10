# Workspace v2 — bản thử phân vùng công việc

10/12/2026 · Standalone, dữ liệu mẫu; không phải frontend production.
Đặc tả: [WORKSPACE-RESTRUCTURE](../../WORKSPACE-RESTRUCTURE.md).

Từ root repo, chạy server:

```powershell
.\be\.venv\Scripts\python.exe -m http.server 8767 --bind 127.0.0.1 --directory design-system/scanofy
```

[Mở prototype](http://127.0.0.1:8767/prototype/workspace-v2/).

## Thử trong một phút

1. Chọn **1.2 Các yếu tố ảnh hưởng** ở cây trái.
2. **Tóm tắt** → **Tạo bản mẫu**. Kết quả ở giữa, nguồn ở cạnh; kết quả có mục
   riêng trong Explorer.
3. **Nguồn 2 · Tr.2** mở đúng đoạn, giữ kết quả bên cạnh.
4. **Chi tiết** mở Inspector thông tin vùng chọn; lane nguồn đóng để giữ diện tích
   đọc. Đóng Inspector hoặc bật Đối chiếu để đọc tiếp.
5. Chuyển sang Đại số rồi quay lại; scope/kết quả Sinh học còn.
6. Thử Giải thích/Tác vụ khác, Ctrl/Cmd K, Tập trung/Escape, sáng/tối.
7. Mobile: kết quả toàn vùng; citation mở nguồn; **Về kết quả** để tiếp tục.

Không gọi Groq/OpenAI/OCR. Task mô phỏng sau450ms để thử hủy trong khi chờ; output
soạn sẵn, không dùng chứng minh chất lượng AI. Pin ngăn đóng tab; chưa reorder
hoặc đóng tab cuối. Kéo node chỉ chọn scope, có click alternative, không generation.

LocalStorage `scanofy.workspace-direction.v2` chỉ giữ alias demo, scope/view/result
keys và theme, không có dữ liệu người dùng hoặc API key. Không restore modal/
focus mode. Source là HTML tổng hợp; không phải PDF.js hoặc production persistence.

Kiểm thử với server đã chạy:

```powershell
node design-system/scanofy/prototype/workspace-v2/tests.cjs
```

**14/14 PASS**: [results.json](evidence/results.json), kèm ảnh đọc/làm việc/dark/
mobile. Dùng Playwright đã có trong `fe`, không cài package. Không thay thế các
regression backend/browser hoặc nghiệm thu tài liệu thật của ứng dụng.
