# Nguồn và cách dùng skill

Ngày 09/12/2026. Skill được yêu cầu:
[`ui-ux-pro-max`](../../fe/.agents/skills/ui-ux-pro-max/SKILL.md).
Skill local đầy đủ: `D:/EduScan/fe/.agents/skills/ui-ux-pro-max/SKILL.md`.

## CLI đã tra cứu và kiểm duyệt

Python dự án: `be/.venv/Scripts/python.exe`; script skill:
`fe/.agents/skills/ui-ux-pro-max/scripts/search.py`. Không cài thêm package.

| Query / mode | Kết quả | Quyết định |
| --- | --- | --- |
| `document productivity SaaS Swiss minimalism --design-system` | Flat Design, teal/orange, Plus Jakarta Sans, Product Demo + Features | Không nhận toàn bộ: landing pattern/palette không khớp workspace và brief |
| `knowledge workspace minimalism --design-system` (retry) | Minimalism & Swiss Style, neutral/link blue, FAQ landing, Atkinson font | Nhận nguyên tắc Swiss/neutral; từ chối landing pattern và đổi font không cần thiết |
| `Swiss minimalism --domain style` | `minimalism-and-swiss-style`, active | Khớp enterprise web/SaaS; nhận grid, sans, hierarchy, no decorative effects |
| `focus not obscured --domain ux` | Phân biệt WCAG AA minimum/AAA enhanced | Nhận phân biệt scope và yêu cầu không che focus bằng sticky UI |
| `accessibility semantic components --stack nextjs` | Không match | Retry như skill yêu cầu |
| `accessible --stack nextjs` | Chỉ match public env vars | Không dùng như chứng cứ accessibility; không có match phù hợp sau retry |

Không persist output generator nguyên bản vì cả hai lần đều có phần landing
không phù hợp. Master/Overrides được biên soạn từ guidance đã kiểm duyệt, audit
mã nguồn và brief, không đưa raw FAQ/video landing vào spec. Đây là lựa chọn có
chủ đích thay vì xem kết quả ranking là chỉ dẫn bắt buộc. Cấu trúc lưu trữ tuân
Master + page overrides của skill; không chạy `--force` lên tài liệu cũ.

Skill có ví dụ 44pt iOS/48dp Android; Scanofy là web: proposal dùng CSS px và
44px làm chuẩn touch của sản phẩm, không gán đơn vị native hoặc gọi đó là mức
AA duy nhất. Quy tắc GSAP/spring/scale/stagger không được áp dụng vì không phục
vụ hướng Calm Intelligence ở đây.

## Tham khảo chính thức

- [Linear — A calmer interface for a product in motion](https://linear.app/now/behind-the-latest-design-refresh),
  12/03/2026: yếu tố hỗ trợ nên giảm nổi bật; header/location/action có cấu trúc.
- [Raycast — Action Panel](https://manual.raycast.com/action-panel): contextual
  actions theo item đang chọn, dùng bàn phím và khả năng khám phá thao tác.
- [Notion — Navigate with the sidebar](https://www.notion.com/help/navigate-with-the-sidebar):
  cấu trúc phân cấp, open/close và navigation theo workspace.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/): đối chiếu tiêu chuẩn AA khi triển khai.
- Metadata Google Fonts [Host Grotesk](https://raw.githubusercontent.com/google/fonts/main/ofl/hostgrotesk/METADATA.pb)
  chỉ latin/latin-ext; [Inter](https://raw.githubusercontent.com/google/fonts/main/ofl/inter/METADATA.pb)
  có Vietnamese. Kết hợp CSS build thực tế, đây là căn cứ đổi đề xuất ban đầu từ
  giữ Host Grotesk sang Inter. Không áp font vào ứng dụng trong audit.

Không lấy token/font/gradient của trang marketing làm token sản phẩm. Không
đăng nhập tài khoản Linear/Raycast/Notion hoặc tuyên bố đã audit toàn bộ sản phẩm
của họ. Nguồn tham khảo không thay thế việc xem UI thực tế của Scanofy.

## Phương pháp audit

Đọc toàn bộ 30 file trong app/components/lib/types (bao gồm favicon như inventory,
không như UI component); đọc thêm CSS/font/layout/package/config và test browser
liên quan. Chụp 15 trạng thái/viewport bằng Playwright trên frontend hiện tại,
backend fixture/SQLite riêng; provider summary giả lập, không dùng khóa API thật.

Viewport: 1440×1000, 1280×1000, 1024×1000, 768×1000, 390×844. Không thấy overflow
ngang của document trong 15 ảnh đo; PDF có cuộn nội bộ hợp lệ. Không từ đó suy ra
đã pass 320px, 200% zoom, mọi dữ liệu dài, screen reader hoặc hiệu năng thực tế.

Turbopack audit session bị lỗi tạo process CSS; dùng tham số `--webpack` cho phiên
dev riêng để quan sát UI. Không sửa next config/package/source nhằm khắc phục lỗi
môi trường. Vấn đề này không được tính là lỗi thiết kế. Badge Next dev ở ảnh là
dev tooling, không phải thành phần sản phẩm.

Bằng chứng: [AUDIT.md](AUDIT.md), `evidence/runtime-metrics.json`, screenshots;
`source-baseline.json` + kiểm tra hash cuối phiên chứng minh không sửa frontend.
