import { test, expect } from "@playwright/test";
import { chooseNode, openAiPanel, openOutline, pageBlocks } from "./reader-helpers";

const ROOT = /Giáo trình cây.pdf Trang/;

test("desktop shows outline, document and AI together; choosing or dragging only changes scope", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/documents/viewer-workspace-scope");
  let mutations = 0;
  page.on("request", request => { if (["POST", "PATCH", "DELETE"].includes(request.method()) && !request.url().endsWith("/tree/build")) mutations++; });
  const outline = await openOutline(page), ai = await openAiPanel(page);
  await expect(outline).toBeVisible(); await expect(ai).toBeVisible();
  await expect(page.locator("[data-pdf-scroll]")).toBeVisible();
  await expect(ai.getByRole("region", { name: "Phạm vi AI", exact: true })).toContainText("Chưa có cây nội dung");
  await outline.getByRole("button", { name: "Dựng cây nội dung", exact: true }).click();
  const nav = outline.getByRole("navigation", { name: "Cây nội dung", exact: true });
  await expect(ai.getByRole("region", { name: "Phạm vi AI", exact: true })).toContainText("Chọn một mục");
  // Clicking a passage puts its section in scope straight away, with no extra "use AI for this section" click.
  await (await pageBlocks(page, 1)).getByRole("button").first().click();
  await expect(ai.getByRole("region", { name: "Phạm vi AI", exact: true })).not.toContainText("Chọn một mục");
  await expect(ai.locator(".ws-use-block-node")).toHaveCount(0);
  // The selected passage belongs to the reading view: Canvas hides it, coming back to Đọc shows it again.
  const views = page.getByRole("group", { name: "Chế độ làm việc", exact: true });
  await expect(ai.getByRole("region", { name: "Đoạn đang chọn", exact: true })).toBeVisible();
  await views.getByRole("button", { name: "Canvas", exact: true }).click();
  await expect(ai.getByRole("region", { name: "Đoạn đang chọn", exact: true })).toHaveCount(0);
  await views.getByRole("button", { name: "Đọc", exact: true }).click();
  await expect(ai.getByRole("region", { name: "Đoạn đang chọn", exact: true })).toBeVisible();
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  // A real mouse drag from the outline onto the AI panel (dragstart → dragover → drop).
  await nav.getByRole("button", { name: /1.1 Khái niệm Trang 3/ }).dragTo(ai.locator(".ws-dock"));
  const scope = ai.getByRole("region", { name: "Phạm vi AI", exact: true });
  await expect(scope).toContainText("1.1 Khái niệm");
  await expect(nav.getByRole("button", { name: /1.1 Khái niệm Trang 3/ })).toHaveAttribute("aria-current", "true");
  await nav.getByRole("button", { name: ROOT }).click();
  await expect(scope).toContainText("Giáo trình cây.pdf");
  await outline.getByLabel("Lọc mục").fill("khai niem");
  await expect(nav.getByRole("button", { name: /1.1 Khái niệm Trang 3/ })).toBeVisible();
  await expect(nav.getByRole("button", { name: /Chương II/ })).toHaveCount(0);
  await outline.getByLabel("Lọc mục").fill("");
  expect(mutations).toBe(0);
  await page.screenshot({ path: testInfo.outputPath("workspace-desktop.png"), animations: "disabled" });
});

test("drag an outline section and a saved result onto the canvas; selected paragraph explains itself in a popover", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/documents/viewer-workspace-drag");
  const ai = await chooseNode(page, ROOT);
  const tasks = ai.getByRole("region", { name: "Tạo từ phạm vi này", exact: true });
  const results = ai.getByRole("region", { name: "Kết quả của mục", exact: true });
  await tasks.getByRole("button", { name: /^Tóm tắt/ }).click();
  await expect(results).toContainText("Mục này trình bày");
  await page.getByRole("group", { name: "Chế độ làm việc", exact: true }).getByRole("button", { name: "Canvas", exact: true }).click();
  const board = page.getByLabel("Vùng canvas", { exact: true });
  const nav = page.getByRole("navigation", { name: "Cây nội dung", exact: true });
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  await nav.getByRole("button", { name: /1.1 Khái niệm Trang 3/ }).dragTo(board, { targetPosition: { x: 120, y: 120 } });
  // The section's heading, paragraph and position-less paragraph: its whole source.
  await expect(page.locator('[data-canvas-card^="block:"]')).toHaveCount(3);
  await results.locator(".ws-result-head").first().dragTo(board, { targetPosition: { x: 520, y: 140 } });
  await expect(page.locator('[data-canvas-card^="summary:"]')).toBeVisible();
  await expect(page.locator(".canvas-source-edge")).toHaveCount(1);
  // Back to reading: pick a paragraph, then Giải thích from the floating bar.
  await page.getByRole("group", { name: "Chế độ làm việc", exact: true }).getByRole("button", { name: "Đọc", exact: true }).click();
  await nav.getByRole("button", { name: "Mở rộng 1.1 Khái niệm", exact: true }).click();
  await nav.getByRole("button", { name: /Nội dung mục khái niệm Trang 3/ }).click();
  const bar = page.locator(".ws-selection-bar");
  await expect(bar).toContainText("Đoạn đang chọn · Trang 3");
  // The result opens beside the source on exactly that paragraph; reopening it makes no second call.
  let builds = 0;
  page.on("request", r => { if (r.url().includes("/selection-ai/build")) builds++; });
  await bar.getByRole("button", { name: "Giải thích", exact: true }).click();
  const popover = page.getByRole("region", { name: "Kết quả Giải thích", exact: true });
  await expect(popover).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  await expect(popover.getByRole("status")).toContainText("Đã lưu kết quả");
  await popover.getByRole("button", { name: /^Xem nguồn trang 3/ }).first().click();
  await page.keyboard.press("Escape");
  await expect(popover).toBeHidden();
  await bar.getByRole("button", { name: /^Giải thích/ }).click();
  await expect(popover.getByRole("status")).toContainText("mở lại không tốn phí");
  expect(builds).toBe(1);
  // "AI cho cả mục" still hands the section to the dock for the longer tasks.
  await bar.getByRole("button", { name: "AI cho cả mục", exact: true }).click();
  await expect(ai.getByRole("region", { name: "Phạm vi AI", exact: true })).toContainText("Nội dung mục khái niệm");
});

test("tablet keeps AI docked and the outline as a drawer; mobile uses two drawers that trap and restore focus", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.goto("/documents/viewer-tree-ui");
  const ai = await openAiPanel(page);
  await expect(page.locator(".ws-panel-right")).toHaveAttribute("data-docked", "true");
  await expect(page.locator(".ws-panel-left")).toHaveAttribute("data-docked", "false");
  const toggle = page.getByRole("button", { name: "Mục lục", exact: true });
  await toggle.click();
  const outline = page.getByRole("dialog", { name: "Mục lục", exact: true });
  await expect(outline).toBeVisible();
  for (let i = 0; i < 20; i++) {
    await page.keyboard.press("Tab");
    await expect.poll(() => outline.evaluate(el => el.contains(document.activeElement))).toBe(true);
  }
  await page.keyboard.press("Escape");
  await expect(outline).toBeHidden();
  await expect(toggle).toBeFocused();
  await expect(ai).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(ai).toBeHidden();
  const aiToggle = page.getByRole("button", { name: "Bảng AI", exact: true });
  await aiToggle.click();
  await expect(ai).toBeVisible();
  await page.getByRole("button", { name: "Đóng Bảng AI", exact: true }).click();
  await expect(ai).toBeHidden();
  await expect(aiToggle).toBeFocused();
  await openOutline(page);
  await (await pageBlocks(page, 1)).getByRole("button", { name: /Chương I. Cơ sở/ }).click();
  await expect(outline).toBeHidden();
  const block = page.locator('[data-block-id="viewer-tree-ui-chapter"]');
  await expect(block).toHaveAttribute("aria-pressed", "true");
  await expect(block).toBeInViewport();
});

test("a docked panel collapses and reopens without losing an unsaved tree draft or issuing a mutation", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/documents/viewer-tree-draft-ui");
  const outline = await openOutline(page);
  const build = outline.getByRole("button", { name: "Dựng cây nội dung", exact: true });
  if (await build.isVisible()) { await build.click(); await expect(build).toHaveCount(0); }
  let mutations = 0;
  page.on("request", request => { if (["POST", "PATCH", "DELETE"].includes(request.method())) mutations++; });
  await outline.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const draft = page.getByRole("textbox", { name: "Tên mục", exact: true });
  await draft.fill("Bản nháp chưa lưu");
  await page.getByRole("button", { name: "Đóng Mục lục", exact: true }).click();
  await expect(outline).toBeHidden();
  await expect.poll(async () => (await page.locator("[data-pdf-scroll]").boundingBox())?.x ?? 999).toBeLessThan(40);
  await page.getByRole("button", { name: "Mục lục", exact: true }).click();
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  await page.setViewportSize({ width: 390, height: 844 });
  await openOutline(page);
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expect(draft).toBeVisible();
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  expect(mutations).toBe(0);
});

test("reader stays usable at narrow widths and short heights in both themes with reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/documents/viewer-tree-ui");
  for (const width of [320, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 568 });
    for (const theme of ["light", "dark"]) {
      await page.locator("html").evaluate((el, value) => el.setAttribute("data-theme", value), theme);
      await expect(page.getByRole("button", { name: "Danh sách trang", exact: true })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      expect(await page.locator("[data-pdf-scroll]").evaluate(el => el.clientHeight)).toBeGreaterThan(100);
      await openOutline(page);
      await expect(page.getByRole("region", { name: "Cây nội dung", exact: true })).toBeVisible();
      if (width < 1280) await page.keyboard.press("Escape");
    }
  }
});

test("failed/waiting analysis and DOCX fallback remain accessible in the AI panel", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 568 });
  let status = "failed", fileType = "pdf";
  await page.route("**/documents/viewer-tree-ui/preview", async route => {
    const response = await route.fetch();
    const data = await response.json();
    await route.fulfill({ response, json: { ...data, document: { ...data.document, status, file_type: fileType } } });
  });
  for (status of ["failed", "awaiting_ocr"]) {
    await page.goto("/documents/viewer-tree-ui");
    const panel = await openAiPanel(page);
    await expect(panel.getByRole("heading", { name: status === "failed" ? "Phân tích chưa thành công" : "Đang chờ nhận dạng nội dung", exact: true })).toBeVisible();
    if (status === "failed") await expect(panel.getByRole("button", { name: "Thử phân tích lại", exact: true })).toBeEnabled();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("button", { name: "Bảng AI", exact: true })).toBeFocused();
    expect(await page.locator("[data-pdf-scroll]").evaluate(el => el.clientHeight)).toBeGreaterThan(100);
  }
  status = "parsed"; fileType = "docx";
  await page.goto("/documents/viewer-tree-ui");
  await expect(page.getByRole("link", { name: "Tải file gốc để đọc", exact: true })).toBeVisible();
  await openOutline(page);
  await expect(page.getByRole("region", { name: "Cây nội dung", exact: true })).toBeVisible();
});
