# Scanofy Design System

**Bản đề xuất chờ duyệt — chưa áp dụng vào frontend.**

Bắt đầu với [bản xem trực quan](scanofy/preview.html),
[Master](scanofy/MASTER.md) và [Audit frontend](scanofy/AUDIT.md).

[Implementation Plan 4 phase](scanofy/IMPLEMENTATION_PLAN.md) trình bày dependencies,
file cần đổi, rủi ro và tiêu chí nghiệm thu; **chưa thực thi, chờ duyệt kế hoạch**.

Bổ sung mới: [Interaction Design](scanofy/INTERACTIONS.md),
[UX Architecture](scanofy/UX-ARCHITECTURE.md),
[Keyboard](scanofy/KEYBOARD-SHORTCUTS.md),
[plan có Interaction Stage](scanofy/IMPLEMENTATION-PLAN.md) và
[prototype workspace thao tác được](scanofy/prototype/index.html).

```text
design-system/
  scanofy/
    MASTER.md          Quy tắc chung, foundations, interaction, accessibility
    COMPONENTS.md      Component/state contracts
    tokens.json        Giá trị light/dark, type, spacing, radius, motion
    pages/
      library.md       Overrides cho /, gồm upload và trạng thái thư viện
      reader.md        Overrides cho /documents/[id], gồm tree/source/AI
    AUDIT.md           Findings có ưu tiên và bằng chứng
    RESEARCH.md        Skill searches, nguồn tham khảo và giới hạn
    REVIEW.md          Những quyết định cần duyệt và lộ trình sau duyệt
    IMPLEMENTATION_PLAN.md  Kế hoạch triển khai 4 phase và mapping 21 findings
    preview.html       Specimen độc lập, không import vào ứng dụng
    assets/            Inter Variable + OFL license cho specimen
    evidence/          Ảnh UI, số đo, contrast, source hashes, tooling audit
```

Thứ tự áp dụng sau khi duyệt: Master → Components → override đúng route.
Override không nhắc tới thuộc tính nào thì kế thừa Master. Dark là proposal,
không phải tính năng đã có. Không bắt đầu chỉnh mã nguồn khi chưa được duyệt.
