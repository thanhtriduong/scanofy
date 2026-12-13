import { test, expect, type Page } from "@playwright/test";
import { chooseNode } from "./reader-helpers";

async function selectRoot(page: Page, id: string, title = "Giáo trình cây.pdf") {
  await page.goto(`/documents/${id}`);
  const panel = await chooseNode(page, new RegExp(`${title.replaceAll(".", "\\.")} Trang`));
  const results = panel.getByRole("region", { name: "Kết quả của mục", exact: true });
  await results.getByText("Nội dung nguồn gửi cho AI", { exact: true }).click();
  return { panel, results };
}

test("source content is prepared on demand without AI, keeps section boundaries and links to exact source blocks", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-chunks-ui";
  let posts = 0, aiPosts = 0;
  page.on("request", request => {
    if (request.method() !== "POST") return;
    if (request.url().endsWith("/chunks/build")) posts++;
    if (/\/(summaries|learning)\/build$/.test(request.url())) aiPosts++;
  });
  const { results } = await selectRoot(page, id);
  const prepare = results.getByRole("button", { name: "Chuẩn bị nội dung nguồn", exact: true });
  await expect(prepare).toBeVisible();
  expect(posts).toBe(0);
  await prepare.click();
  await expect(results).toContainText("Đã chuẩn bị 3 phần nội dung có nguồn");
  await results.getByText("Phần 2 · Trang 3", { exact: true }).click();
  const part = results.locator(".ws-chunk-list > details").nth(1);
  await expect(part).toContainText("1.1 Khái niệm");
  await expect(part).toContainText("Nội dung mục khái niệm");
  await part.getByRole("button", { name: "Nguồn 2 · Trang 3", exact: true }).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => page.locator(`[data-block-id="${id}-body"]`).evaluate(el => {
    const block = el.getBoundingClientRect();
    const viewer = document.querySelector("[data-pdf-scroll]")!.getBoundingClientRect();
    return block.top < viewer.bottom && block.bottom > viewer.top;
  })).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("node-content-desktop.png") });
  await page.reload();
  const again = await selectRoot(page, id);
  await expect(again.results).toContainText("Đã chuẩn bị 3 phần nội dung có nguồn");
  expect(posts).toBe(1);
  expect(aiPosts).toBe(0);
});

test("tree edits invalidate prepared content while old chunk snapshots remain retrievable", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-chunks-stale";
  const { results } = await selectRoot(page, id);
  await results.getByRole("button", { name: "Chuẩn bị nội dung nguồn", exact: true }).click();
  await expect(results).toContainText("Đã chuẩn bị 3 phần");
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  const old = await (await page.request.get(`/api/backend/documents/${id}/tree/nodes/${tree.root_id}/chunks`)).json();
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Mục đã đổi tên");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  await results.getByText("Nội dung nguồn gửi cho AI", { exact: true }).click();
  await expect(results).toContainText("Cây đã thay đổi");
  await expect(results.locator(".ws-chunk-list")).toHaveCount(0);
  await results.getByRole("button", { name: "Chuẩn bị nội dung nguồn", exact: true }).click();
  await expect(results).toContainText("Đã chuẩn bị 3 phần");
  const history = await (await page.request.get(`/api/backend/documents/${id}/chunks/${old.chunks[0].id}`)).json();
  expect(history.is_current).toBe(false);
  expect(history.text).toBe(old.chunks[0].text);
  expect(history.references).toEqual(old.chunks[0].references);
  const current = await (await page.request.get(`/api/backend/documents/${id}/tree/nodes/${tree.root_id}/chunks`)).json();
  expect(current.set_id).not.toBe(old.set_id);
  // A later source correction in another tab: opening a source refuses and asks for a rebuilt tree.
  const preview = await (await page.request.get(`/api/backend/documents/${id}/preview`)).json();
  const b = preview.blocks[0];
  expect((await page.request.patch(`/api/backend/documents/${id}/block-corrections`, { data: {
    block_id: b.id, parse_run_id: null, source_fingerprint: b.source_fingerprint, expected_revision: b.correction_revision,
    corrected_text: "Chương I. Nguồn mới", corrected_block_type: "heading",
  } })).ok()).toBe(true);
  await results.getByText("Phần 1 · Trang 1", { exact: true }).click();
  await results.locator(".ws-chunk-list > details").first().getByRole("button", { name: "Nguồn 1 · Trang 1", exact: true }).click();
  await expect(page.getByRole("button", { name: "Dựng lại từ nguồn mới", exact: true })).toBeVisible();
});

test("mobile image-only nodes have no fabricated text chunk", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const { results } = await selectRoot(page, "viewer-chunks-empty", "Ảnh không có chữ.png");
  await expect(results).toContainText("Mục này chưa có chữ");
  await expect(results.getByRole("button", { name: "Chuẩn bị nội dung nguồn", exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("node-content-mobile.png") });
});
