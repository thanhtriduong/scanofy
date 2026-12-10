import { test, expect } from "@playwright/test";
import { openInspector } from "./reader-helpers";

test("Inspector resizes, collapses and changes viewport without losing the tree draft or issuing a mutation", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/documents/viewer-tree-ui");
  await openInspector(page);
  let mutations = 0;
  page.on("request", request => { if (["POST", "PATCH", "DELETE"].includes(request.method())) mutations++; });
  const build = page.getByRole("button", { name: "Dựng cây nội dung", exact: true });
  if (await build.isVisible()) { await build.click(); await expect(build).toHaveCount(0); mutations = 0; }
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const draft = page.getByRole("textbox", { name: "Tên mục", exact: true });
  await draft.fill("Bản nháp chưa lưu");
  const splitter = page.getByRole("separator", { name: "Thay đổi chiều rộng Inspector", exact: true });
  await splitter.focus();
  await page.keyboard.press("End");
  await expect(splitter).toHaveAttribute("aria-valuenow", "400");
  expect(await page.locator(".inspector-dialog").evaluate(el => Math.round(el.getBoundingClientRect().width))).toBe(400);
  const box = (await splitter.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + 100);
  await page.mouse.down(); await page.mouse.move(box.x + 60, box.y + 100); await page.mouse.up();
  expect(Number(await splitter.getAttribute("aria-valuenow"))).toBeLessThan(400);
  await page.getByRole("button", { name: "Thu gọn Inspector", exact: true }).click();
  const trigger = page.getByRole("button", { name: "Mục lục & nguồn", exact: true });
  await expect(trigger).toBeFocused();
  await expect(page.locator(".inspector-dialog")).not.toBeVisible();
  await trigger.click();
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  await page.setViewportSize({ width: 390, height: 844 });
  await openInspector(page);
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  await page.getByRole("button", { name: "Nguồn", exact: true }).click();
  await expect(page.getByRole("navigation", { name: "Vùng trong Inspector", exact: true })).toBeInViewport();
  await page.getByRole("button", { name: "Mục lục", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Cây nội dung", exact: true })).toBeInViewport();
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
  await openInspector(page);
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await expect(draft).toBeVisible();
  await expect(draft).toHaveValue("Bản nháp chưa lưu");
  await expect(page.locator(".inspector-dialog")).toHaveCount(1);
  expect(mutations).toBe(0);
});

test("mobile source reveal returns to the exact PDF block and the modal traps and restores focus", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/documents/viewer-tree-ui");
  await openInspector(page);
  const modal = page.getByRole("dialog", { name: "Inspector tài liệu", exact: true });
  await expect(modal).toBeVisible();
  for (let i = 0; i < 35; i++) {
    await page.keyboard.press("Tab");
    expect(await modal.evaluate(el => el.contains(document.activeElement))).toBe(true);
  }
  await page.getByRole("region", { name: "Nội dung trang 1", exact: true }).getByRole("button", { name: /Chương I. Cơ sở/ }).click();
  await expect(modal).not.toBeVisible();
  const block = page.locator('[data-block-id="viewer-tree-ui-chapter"]');
  await expect(block).toHaveAttribute("aria-pressed", "true");
  await expect(block).toBeInViewport();
  await expect.poll(() => block.evaluate(el => el === document.activeElement)).toBe(true);
  await openInspector(page);
  await page.mouse.move(0, 0);
  const selectedRow = page.locator('.reader-block-row[aria-pressed="true"]');
  for (const theme of ["dark", "light"]) {
    await page.locator("html").evaluate((el, value) => el.setAttribute("data-theme", value), theme);
    await expect(selectedRow).toHaveCSS("background-color", theme === "dark" ? "rgb(28, 39, 70)" : "rgb(238, 242, 255)");
    await expect(selectedRow).toHaveCSS("color", theme === "dark" ? "rgb(244, 244, 245)" : "rgb(32, 31, 32)");
  }
  await page.getByRole("button", { name: "Đóng Inspector", exact: true }).click();
  await expect(page.getByRole("button", { name: "Mục lục & nguồn", exact: true })).toBeFocused();
});

test("Reader is usable at narrow widths and short heights in both themes with reduced motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/documents/viewer-tree-ui");
  for (const width of [320, 390, 768, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 568 });
    for (const theme of ["light", "dark"]) {
      await page.locator("html").evaluate((el, value) => el.setAttribute("data-theme", value), theme);
      await expect(page.getByRole("button", { name: "Danh sách trang", exact: true })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      expect(await page.locator("[data-pdf-scroll]").evaluate(el => el.clientHeight)).toBeGreaterThan(100);
      await openInspector(page);
      await expect(page.getByRole("region", { name: "Cây nội dung", exact: true })).toBeVisible();
      if (width < 1280) { await page.keyboard.press("Escape"); }
    }
  }
});

test("failed/waiting analysis and DOCX fallback remain accessible in the new panel layout", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 568 });
  let status = "failed", fileType = "pdf";
  await page.route("**/documents/viewer-tree-ui/preview", async route => {
    const response = await route.fetch();
    const data = await response.json();
    await route.fulfill({ response, json: { ...data, document: { ...data.document, status, file_type: fileType } } });
  });
  for (status of ["failed", "awaiting_ocr"]) {
    await page.goto("/documents/viewer-tree-ui");
    const trigger = page.getByRole("button", { name: "Trạng thái phân tích", exact: true });
    await trigger.click();
    const panel = page.getByRole("dialog", { name: "Inspector tài liệu", exact: true });
    await expect(panel.getByRole("heading", { name: status === "failed" ? "Phân tích chưa thành công" : "Đang chờ nhận dạng nội dung", exact: true })).toBeVisible();
    if (status === "failed") await expect(panel.getByRole("button", { name: "Thử phân tích lại", exact: true })).toBeEnabled();
    await expect(panel.getByRole("navigation", { name: "Vùng trong Inspector", exact: true })).toHaveCount(0);
    await page.keyboard.press("Escape");
    await expect(trigger).toBeFocused();
    expect(await page.locator("[data-pdf-scroll]").evaluate(el => el.clientHeight)).toBeGreaterThan(100);
  }
  status = "parsed"; fileType = "docx";
  await page.goto("/documents/viewer-tree-ui");
  await expect(page.getByRole("link", { name: "Tải file gốc để đọc", exact: true })).toBeVisible();
  await openInspector(page);
  await expect(page.getByRole("region", { name: "Cây nội dung", exact: true })).toBeVisible();
});
