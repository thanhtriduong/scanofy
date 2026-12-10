import { test, expect, type Page } from "@playwright/test";
import { openInspector } from "./reader-helpers";

async function prepare(page: Page, id: string) {
  await page.goto(`/documents/${id}`);
  await openInspector(page);
  await page.getByRole("button", { name: "Dựng cây nội dung", exact: true }).click();
  await page.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Giáo trình cây.pdf Trang/ }).click();
  await page.locator('section[aria-label="Nội dung cho AI"]').waitFor({ state: "attached" });
  await openInspector(page);
  await page.getByRole("button", { name: "Chuẩn bị nội dung AI", exact: true }).click();
  return page.getByRole("region", { name: "Tóm tắt mục", exact: true });
}

test("summary generation is explicit, saved, cited and cached after reload", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  let posts = 0;
  page.on("request", req => { if (req.method() === "POST" && req.url().endsWith("/summaries/build")) posts++; });
  const card = await prepare(page, "viewer-summary-ui");
  await expect(card.getByRole("button", { name: "Tóm tắt mục này", exact: true })).toBeVisible();
  expect(posts).toBe(0);
  await expect(card).toContainText("có thể tính phí");
  await card.getByRole("button", { name: "Tóm tắt mục này", exact: true }).click();
  await expect(card).toContainText("Mục này trình bày nội dung khái niệm.");
  await expect(card.getByRole("blockquote")).toContainText("Nội dung mục khái niệm");
  await card.getByRole("button", { name: "Xem nguồn 1 · Trang 3", exact: true }).click();
  const block = page.locator('[data-block-id="viewer-summary-ui-body"]');
  await expect(block).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => block.evaluate(el => {
    const box = el.getBoundingClientRect(), viewer = document.querySelector("[data-pdf-scroll]")!.getBoundingClientRect();
    return box.top < viewer.bottom && box.bottom > viewer.top;
  })).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("summary-desktop.png"), fullPage: true });
  await page.reload();
  await page.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Giáo trình cây.pdf Trang/ }).click();
  await expect(card).toContainText("Mục này trình bày nội dung khái niệm.");
  await expect(card.getByRole("button", { name: "Tóm tắt mục này", exact: true })).toHaveCount(0);
  expect(posts).toBe(1);
});

test("editing the tree keeps old summaries in labelled history", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const card = await prepare(page, "viewer-summary-stale");
  await card.getByRole("button", { name: "Tóm tắt mục này", exact: true }).click();
  await expect(card).toContainText("Mục này trình bày");
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Tài liệu đổi tên");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  await page.getByRole("button", { name: "Cập nhật nội dung AI", exact: true }).click();
  await expect(card).toContainText("Lịch sử tóm tắt (1)");
  await card.getByText("Lịch sử tóm tắt (1)", { exact: true }).click();
  await expect(card).toContainText("Phiên bản nguồn/cây cũ");
  await expect(card.getByRole("button", { name: /Xem nguồn/ })).toHaveCount(0);
  await card.getByRole("button", { name: "Tóm tắt mục này", exact: true }).click();
  await expect(card.getByRole("button", { name: /Xem nguồn/ })).toHaveCount(1);
});

test("provider failures are actionable and never shown as completed summaries", async ({ page }) => {
  const card = await prepare(page, "viewer-summary-error");
  await card.getByRole("button", { name: "Tóm tắt mục này", exact: true }).click();
  await expect(card.getByRole("alert")).toContainText("Kiểm tra cấu hình hoặc hạn mức");
  await expect(card).not.toContainText("private-provider-error");
  await expect(card.getByRole("button", { name: /Xem nguồn/ })).toHaveCount(0);
});

test("summary mobile layout and missing configuration state", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const card = await prepare(page, "viewer-summary-mobile");
  await card.getByRole("button", { name: "Tóm tắt mục này", exact: true }).click();
  await expect(card).toContainText("Mục này trình bày");
  await card.scrollIntoViewIfNeeded();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("summary-mobile.png"), fullPage: true });
  await page.route("**/summaries", async route => {
    const response = await route.fetch();
    const data = await response.json();
    await route.fulfill({ response, json: { ...data, configured: false } });
  });
  const unconfigured = await prepare(page, "viewer-summary-unconfigured");
  await expect(unconfigured).toContainText("Chưa cấu hình API tóm tắt");
  await expect(unconfigured.getByRole("button", { name: "Tóm tắt mục này", exact: true })).toHaveCount(0);
});
