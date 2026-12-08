# Smoke chữ viết tay thật trên CPU

Kiểm chứng ngày 05/12/2026: **4/4 ảnh dòng chữ viết tay thật qua pipeline** bằng
Vintern CPU, thêm một lượt reprocess trên file đã lưu. Đây là smoke luồng xử lý,
không phải chứng minh độ chính xác hoặc nhận diện handwriting tự động.

## Nguồn và model

- Bốn ảnh ví dụ `images/lines/1.png` đến `4.png` từ repository tác giả
  [UIT-HWDB](https://github.com/nghiangh/UIT-HWDB-dataset), revision
  `f857d38c73615891a1a51f305cab2e53ff752f18`.
- Repository nguồn ghi chỉ dùng cho nghiên cứu phi thương mại; provenance giữ
  link điều kiện nguồn. Không dùng dataset yêu cầu cấp quyền hoặc mirror để vượt gate.
- Input nguyên bản lưu tại `ai/datasets/local/uit-hwdb-smoke-v1/source/`;
  không render lại chữ, không chèn transcript vào ảnh hoặc chọn lại theo output.
- Vintern local checkpoint `5CD-AI/Vintern-1B-v3_5`, revision
  `ec2e328c74b76d17e8ba6abbc1a4308d0a07962b`, CPU float32, 4 threads,
  tối đa 2 patches và 512 tokens theo runtime hiện có. Không tải thêm weights.

## Luồng đã kiểm chứng

`upload engine=auto + content_hint=handwritten/mixed`
→ router chọn Chandra theo hint
→ Chandra chưa có endpoint
→ orchestrator chọn Vintern đang sẵn sàng
→ inference CPU thật
→ normalized Page/Block/Span
→ DB SQLite riêng
→ preview/artifact/history
→ delete.

| Input | Hint | Kết quả | Page / Block / Span | Thời gian case |
| --- | --- | --- | --- | ---: |
| line-1.png | handwritten | parsed, reprocess manual qua | 1 / 1 / 1 | 56.641 s |
| line-2.png | mixed | parsed | 1 / 1 / 1 | 27.234 s |
| line-3.png | handwritten | parsed | 1 / 1 / 1 | 25.203 s |
| line-4.png | handwritten | parsed | 1 / 1 / 1 | 27.235 s |

Case đầu gồm cả upload và reprocess, không so latency trực tiếp với ba case kia.
Các giá trị trên gồm HTTP/polling, lưu DB, artifact và delete, không phải pure
inference. Vintern service đã nạp model trước lượt test.

- Tất cả giữ reason `chandra_unavailable_using_vintern`; chỉ một attempt Vintern.
- Reprocess giữ file nguồn, chọn manual Vintern, reason `manual_selection`,
  tạo output mới và có hai job trong history.
- Preview, pages, blocks, spans và artifact API đọc được; revision model thật lưu lại.
- Bbox/confidence/quality_score giữ null, `needs_review=true`; không tạo geometry
  hoặc điểm chất lượng giả vì có model VLM.
- Delete dọn upload cùng artifact output của cả lần chạy lại.
- Dùng SQLite/storage riêng trong `tmp/`, không nối database hoặc reprocess tài liệu
  người dùng. Không sửa `be/.env`; API/service CPU tạm đã được dừng sau kiểm chứng.

## Giới hạn

Đây là bốn **ảnh dòng**, chưa phải trang viết tay dài, nhiều cột hoặc ảnh chụp
phối cảnh. Hint là do người dùng cung cấp; File Profiler chưa tự phát hiện viết tay.
Chandra vẫn chưa có endpoint/model smoke thật, không được đánh dấu đã triển khai.

Text có chỗ đọc sai; ví dụ model tự hoàn thiện phần cuối dòng bị cắt thay vì chỉ
chép những gì nhìn thấy. `parsed` xác nhận pipeline có output hợp contract, không
khẳng định OCR đúng. Giữ review flag và chưa chốt ngưỡng accuracy/CER/WER.
Các ảnh public có thể đã được model nhìn thấy trong training; không suy ra khả năng
generalize. Cần tập viết tay độc lập có GT được duyệt để đánh giá chất lượng.

## Tái lập

Khởi động Vintern CPU theo `ai/serve/VINTERN_CPU.md`, rồi từ `be`:

```powershell
.\.venv\Scripts\python.exe -m tests.live_handwriting_smoke --input-dir D:\EduScan\ai\datasets\local\uit-hwdb-smoke-v1\source --vintern-url http://127.0.0.1:8012
```

Script nhận 3–5 ảnh `line-*.png`, không tạo inference fixture. Nó khởi động API/
SQLite/storage riêng, giữ source provenance nếu có, lưu kết quả và dọn dữ liệu
upload/output. Service Vintern do người chạy khởi động bên ngoài không tự bị dừng
bởi script; service tạm của lượt kiểm chứng này đã được dừng riêng.

Kết quả cục bộ:
`tmp/handwriting-smoke-3a40e1b6-441c-46e5-a3e7-125177f2c306/result.json`.

Kết luận cho roadmap: nền tảng CPU ba engine đã có chứng cứ routing/persistence
cho PDF số, scan in và ảnh dòng viết tay. Có thể chuyển sang viewer tuần 4;
Chandra thật, tiền xử lý còn lại và đánh giá accuracy tiếp tục theo checklist riêng.
