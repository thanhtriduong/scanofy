import { test, expect, type Page } from "@playwright/test";
import { chooseNode } from "./reader-helpers";

async function prepare(page: Page, id: string) {
  await page.goto(`/documents/${id}`);
  const panel = await chooseNode(page, /Giáo trình cây.pdf Trang/);
  const tasks = panel.getByRole("region", { name: "Tạo từ phạm vi này", exact: true });
  return { panel, tasks, results: panel.getByRole("region", { name: "Kết quả của mục", exact: true }), summarize: tasks.getByRole("button", { name: /^Tóm tắt/ }) };
}

test("summary is one explicit click, saved, cited and reopened after reload without a new call", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  let posts = 0;
  page.on("request", req => { if (req.method() === "POST" && req.url().endsWith("/summaries/build")) posts++; });
  const { tasks, results, summarize } = await prepare(page, "viewer-summary-ui");
  await expect(summarize).toBeEnabled();
  expect(posts).toBe(0);
  await expect(tasks).toContainText("có thể tính phí");
  await summarize.click();
  await expect(results).toContainText("Mục này trình bày nội dung khái niệm.");
  await expect(results.getByRole("blockquote")).toContainText("Nội dung mục khái niệm");
  await results.getByRole("button", { name: "Mở nguồn 1 · Trang 3", exact: true }).click();
  const block = page.locator('[data-block-id="viewer-summary-ui-body"]');
  await expect(block).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => block.evaluate(el => {
    const box = el.getBoundingClientRect(), viewer = document.querySelector("[data-pdf-scroll]")!.getBoundingClientRect();
    return box.top < viewer.bottom && box.bottom > viewer.top;
  })).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("summary-desktop.png") });
  await page.reload();
  const again = await prepare(page, "viewer-summary-ui");
  await expect(again.summarize).toContainText("Đã có kết quả");
  await again.results.getByRole("button", { name: /^Tóm tắt/ }).click();
  await expect(again.results).toContainText("Mục này trình bày nội dung khái niệm.");
  expect(posts).toBe(1);
});

test("editing the tree keeps old summaries labelled and read-only", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const { results, summarize } = await prepare(page, "viewer-summary-stale");
  await summarize.click();
  await expect(results).toContainText("Mục này trình bày");
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Tài liệu đổi tên");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  await results.getByRole("button", { name: /Tóm tắt · bản cũ/ }).click();
  await expect(results).toContainText("phiên bản nguồn/cây cũ");
  await expect(results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(0);
  await summarize.click();
  await expect(results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(1);
});

test("provider failures are actionable and never shown as completed summaries", async ({ page }) => {
  const { tasks, results, summarize } = await prepare(page, "viewer-summary-error");
  await summarize.click();
  await expect(tasks.getByRole("alert")).toContainText("Kiểm tra cấu hình hoặc hạn mức");
  await expect(tasks).not.toContainText("private-provider-error");
  await expect(results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(0);
});

test("summary on mobile and the missing configuration state", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const { results, summarize } = await prepare(page, "viewer-summary-mobile");
  await summarize.click();
  await expect(results).toContainText("Mục này trình bày");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("summary-mobile.png") });
  await page.route("**/summaries", async route => {
    const response = await route.fetch();
    const data = await response.json();
    await route.fulfill({ response, json: { ...data, configured: false } });
  });
  const unconfigured = await prepare(page, "viewer-summary-unconfigured");
  await expect(unconfigured.tasks).toContainText("Chưa cấu hình dịch vụ AI");
  await expect(unconfigured.summarize).toBeDisabled();
});
