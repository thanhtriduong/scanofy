import { test, expect, type Page } from "@playwright/test";
import { openInspector } from "./reader-helpers";

async function selectRoot(page: Page, id: string, title = "Giáo trình cây.pdf") {
  await page.goto(`/documents/${id}`);
  await openInspector(page);
  const panel = page.getByRole("region", { name: "Cây nội dung", exact: true });
  await panel.getByRole("button", { name: "Dựng cây nội dung", exact: true }).click();
  await panel.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: new RegExp(`${title.replaceAll(".", "\\.")} Trang`) }).click();
  await page.locator('section[aria-label="Nội dung cho AI"]').waitFor({ state: "attached" });
  await openInspector(page);
  return page.getByRole("region", { name: "Nội dung cho AI", exact: true });
}

test("node content is prepared on demand, preserves section boundaries, and links citations to exact source blocks", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-chunks-ui";
  let posts = 0;
  page.on("request", request => { if (request.method() === "POST" && request.url().endsWith("/chunks/build")) posts++; });
  const card = await selectRoot(page, id);
  await expect(card.getByRole("button", { name: "Chuẩn bị nội dung AI", exact: true })).toBeVisible();
  expect(posts).toBe(0);
  await card.getByRole("button", { name: "Chuẩn bị nội dung AI", exact: true }).click();
  await expect(card).toContainText("Đã chuẩn bị 3 phần nội dung có nguồn");
  await card.getByText("Nội dung dùng để tạo AI", { exact: true }).click();
  await card.getByText("Phần 2 · Trang 3", { exact: true }).click();
  const part = card.locator(".chunk-source-disclosure > div > details").nth(1);
  await expect(part).toContainText("1.1 Khái niệm");
  await expect(part).toContainText("Nội dung mục khái niệm");
  await part.getByRole("button", { name: "Nguồn 2 · Trang 3", exact: true }).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("region", { name: "Nội dung trang 3", exact: true })).toBeVisible();
  await expect.poll(() => page.locator(`[data-block-id="${id}-body"]`).evaluate(el => {
    const block = el.getBoundingClientRect();
    const viewer = document.querySelector("[data-pdf-scroll]")!.getBoundingClientRect();
    return block.top < viewer.bottom && block.bottom > viewer.top;
  })).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("node-content-desktop.png"), fullPage: true });
  await page.reload();
  await page.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Giáo trình cây.pdf Trang/ }).click();
  await expect(card).toContainText("Đã chuẩn bị 3 phần nội dung có nguồn");
  expect(posts).toBe(1);
});

test("tree edits invalidate prepared content while old chunk snapshots remain retrievable", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-chunks-stale";
  const card = await selectRoot(page, id);
  await card.getByRole("button", { name: "Chuẩn bị nội dung AI", exact: true }).click();
  await expect(card).toContainText("Đã chuẩn bị 3 phần");
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  const old = await (await page.request.get(`/api/backend/documents/${id}/tree/nodes/${tree.root_id}/chunks`)).json();
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Mục đã đổi tên");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(card.getByRole("button", { name: "Cập nhật nội dung AI", exact: true })).toBeVisible();
  await expect(card.locator(".chunk-source-disclosure")).toHaveCount(0);
  await card.getByRole("button", { name: "Cập nhật nội dung AI", exact: true }).click();
  await expect(card).toContainText("Đã chuẩn bị 3 phần");
  const history = await (await page.request.get(`/api/backend/documents/${id}/chunks/${old.chunks[0].id}`)).json();
  expect(history.is_current).toBe(false);
  expect(history.text).toBe(old.chunks[0].text);
  expect(history.references).toEqual(old.chunks[0].references);
  const current = await (await page.request.get(`/api/backend/documents/${id}/tree/nodes/${tree.root_id}/chunks`)).json();
  expect(current.set_id).not.toBe(old.set_id);
  // A later source correction hides the old card until a new tree is chosen.
  const preview = await (await page.request.get(`/api/backend/documents/${id}/preview`)).json();
  const b = preview.blocks[0];
  expect((await page.request.patch(`/api/backend/documents/${id}/block-corrections`, { data: {
    block_id: b.id, parse_run_id: null, source_fingerprint: b.source_fingerprint, expected_revision: b.correction_revision,
    corrected_text: "Chương I. Nguồn mới", corrected_block_type: "heading",
  } })).ok()).toBe(true);
  await card.getByText("Nội dung dùng để tạo AI", { exact: true }).click();
  await card.getByText("Phần 1 · Trang 1", { exact: true }).click();
  await card.locator(".chunk-source-disclosure > div > details").first().getByRole("button", { name: "Nguồn 1 · Trang 1", exact: true }).click();
  await expect(card).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Dựng lại từ nguồn mới", exact: true })).toBeVisible();
});

test("mobile image-only nodes have no fabricated text chunk", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const card = await selectRoot(page, "viewer-chunks-empty", "Ảnh không có chữ.png");
  await expect(card).toContainText("Mục này chưa có chữ");
  await expect(card.getByRole("button", { name: "Chuẩn bị nội dung AI", exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await card.scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath("node-content-mobile.png"), fullPage: true });
});
