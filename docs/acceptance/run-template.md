# Run nghiệm thu thực tế

- Run ID:
- Ngày/giờ và múi giờ:
- Người thực hiện / người review:
- Application checkpoint: `5399a1b`
- Commit hiện tại / thay đổi source sau checkpoint:
- Pack manifest và SHA256:
- Backend/frontend URL (không ghi khóa):
- Database/storage UAT riêng:
- Browser/version, viewport, zoom, light/dark:
- CPU/RAM và engine/model variant thực tế:
- Gate AI thật: `BLOCKED_USER_DEFERRED_HTTP_429` (chỉ đổi khi người dùng cho mở lại).

## Kết quả

Đính kèm `case-results.csv`. Chưa thực hiện thì giữ `NOT_RUN`, không đổi thành PASS
theo kết quả automated fixture. `BLOCKED` khác FAIL; `NOT_APPLICABLE` phải ghi lý do
và được chấp thuận phạm vi. Không để trống case bị bỏ qua.

- PASS / FAIL / BLOCKED / NOT_RUN / NOT_APPLICABLE:
- Blocker/Major/Minor defects:
- Source document IDs và source/tree fingerprints đã dùng:
- OCR/AI quality observations (không gộp thành correctness của UI):
- Thời gian chờ thực tế và lỗi/timeout (không suy ra từ fixture latency):
- Bằng chứng trước/sau hoặc trước/sau reload:

## Defect

Mỗi lỗi: ID, case ID, input alias/hash, bước tái hiện, expected/actual, ảnh hoặc log
đã loại secret, mức ảnh hưởng, khả năng lặp lại, fix commit và kết quả retest.
Sai doc/page/block, mất draft, ghi đè stale, xóa nhầm hoặc gọi model ngoài thao tác
rõ ràng là Blocker. Lỗi OCR đọc sai được ghi riêng, vẫn tăng mức nếu làm cây hoặc
AI dẫn nguồn sai mà giao diện không báo đúng.

## Quyết định review

- Core workspace: NOT_REVIEWED / ACCEPTED_WITH_LIMITS / REJECTED
- Model thật: BLOCKED / REVIEWED (ghi từng tác vụ, không chấm chung)
- Hierarchy accuracy trên reference độc lập: NOT_EVALUATED / EVALUATED
- Phạm vi chưa có input và không được tuyên bố hỗ trợ đã nghiệm thu:
- Defects còn mở, owner và bước retest:
- Người quyết định / ngày:

Không đổi toàn bộ tuần 8 thành hoàn tất khi mới chuẩn bị dữ liệu/kịch bản hoặc
khi gate AI thật còn chờ. Không thay công việc GT/benchmark tuần 5 bằng run này.
