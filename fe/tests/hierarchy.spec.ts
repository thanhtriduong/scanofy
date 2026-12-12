import { test, expect, type Page } from "@playwright/test";
import { openAiPanel, openOutline } from "./reader-helpers";

async function openTree(page: Page, id: string) {
  await page.goto(`/documents/${id}`);
  await openOutline(page);
  const panel = page.getByRole("region", { name: "Cây nội dung", exact: true });
  const build = panel.getByRole("button", { name: "Dựng cây nội dung", exact: true });
  await expect(build).toBeVisible();
  await build.click();
  await expect(panel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toBeVisible();
  return panel;
}

test("tree build persists, branches collapse, and source navigation reveals filtered blocks", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const panel = await openTree(page, "viewer-tree-ui");
  const nav = panel.getByRole("navigation", { name: "Cây nội dung", exact: true });
  await expect(panel).toContainText("3 mục · 5 block nguồn");
  await expect(nav.getByRole("button", { name: /1.1 Khái niệm Trang/ })).toHaveCount(0);
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  const section = nav.getByRole("button", { name: /1.1 Khái niệm Trang 3/ });
  await expect(section).toBeVisible();
  await nav.getByRole("button", { name: "Mở rộng 1.1 Khái niệm", exact: true }).click();
  await expect(nav.getByRole("button", { name: /Nội dung mục khái niệm Trang 3/ })).toBeVisible();
  await nav.getByRole("button", { name: "Thu gọn 1.1 Khái niệm", exact: true }).click();
  await expect(nav.getByRole("button", { name: /Nội dung mục khái niệm Trang 3/ })).toHaveCount(0);

  await page.getByText("Hiển thị vùng nội dung", { exact: true }).click();
  await page.getByText(/Bộ lọc loại block ·/).click();
  const headingFilter = page.getByRole("group", { name: "Loại block hiển thị" }).getByRole("checkbox", { name: "Tiêu đề mục (3)", exact: true });
  await headingFilter.uncheck();
  await section.click();
  await expect(headingFilter).toBeChecked();
  const overlay = page.locator('[data-block-id="viewer-tree-ui-section"]');
  await expect(overlay).toHaveAttribute("aria-pressed", "true");
  await expect.poll(async () => overlay.evaluate((element) => {
    const box = element.getBoundingClientRect();
    const scroll = document.querySelector('[data-pdf-scroll]')?.getBoundingClientRect();
    return scroll ? box.top < scroll.bottom && box.bottom > scroll.top : false;
  })).toBe(true);
  await expect(page.getByRole("region", { name: "Nội dung trang 3", exact: true })).toBeVisible();
  await expect(section).toHaveAttribute("aria-current", "true");
  // The chosen node becomes the AI scope; choosing it called no AI.
  const ai = await openAiPanel(page);
  await expect(ai.getByRole("region", { name: "Phạm vi AI", exact: true })).toContainText("1.1 Khái niệm");
  await nav.getByRole("button", { name: "Mở rộng 1.1 Khái niệm", exact: true }).click();
  await nav.getByRole("button", { name: /Đoạn chưa có tọa độ Trang 3/ }).click();
  const selected = ai.getByRole("region", { name: "Đoạn đang chọn", exact: true });
  await expect(selected).toContainText("Cần kiểm tra");
  await selected.getByText(/^Đoạn đang chọn · Trang 3/).click();
  await expect(page.getByRole("region", { name: "Lý do cần kiểm tra", exact: true })).toContainText("Chưa có tọa độ");
  await expect(page.locator('[data-block-id="viewer-tree-ui-no-box"]')).toHaveCount(0);
  await page.screenshot({ path: testInfo.outputPath("hierarchy-reader.png"), fullPage: true });
  await page.reload();
  await expect(panel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toBeVisible();
  await expect(panel.getByRole("button", { name: "Dựng cây nội dung", exact: true })).toHaveCount(0);
});

test("another session's correction prevents stale navigation and offers an explicit rebuild", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-tree-race";
  const panel = await openTree(page, id);
  const nav = panel.getByRole("navigation", { name: "Cây nội dung", exact: true });
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  const preview = await (await page.request.get(`/api/backend/documents/${id}/preview`)).json();
  const block = preview.blocks.find((b: { id: string }) => b.id === `${id}-section`);
  const response = await page.request.patch(`/api/backend/documents/${id}/block-corrections`, { data: {
    block_id: block.id, parse_run_id: null, source_fingerprint: block.source_fingerprint,
    expected_revision: block.correction_revision, corrected_text: "1.1 Khái niệm đã sửa", corrected_block_type: "heading",
  } });
  expect(response.ok()).toBe(true);
  await nav.getByRole("button", { name: /1.1 Khái niệm Trang 3/ }).click();
  await expect(panel.getByRole("button", { name: "Cập nhật cây", exact: true })).toBeVisible();
  await expect(nav).toHaveCount(0);
  await expect(page.locator('[data-block-id="viewer-tree-race-section"][aria-pressed="true"]')).toHaveCount(0);
  await panel.getByRole("button", { name: "Cập nhật cây", exact: true }).click();
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  await expect(nav.getByRole("button", { name: /1.1 Khái niệm đã sửa Trang 3/ })).toBeVisible();
  // A correction made in this reader also hides stale nodes immediately.
  await nav.getByRole("button", { name: /1.1 Khái niệm đã sửa Trang 3/ }).click();
  await (await openAiPanel(page)).getByText(/^Đoạn đang chọn · Trang 3/).click();
  await page.getByRole("button", { name: "Sửa nội dung và loại block", exact: true }).click();
  await page.getByRole("textbox", { name: "Nội dung đã sửa", exact: true }).fill("Nội dung đã đổi trong reader");
  await page.getByRole("combobox", { name: "Loại block", exact: true }).selectOption("paragraph");
  await page.getByRole("button", { name: "Lưu thay đổi", exact: true }).click();
  await expect(panel.getByRole("button", { name: "Cập nhật cây", exact: true })).toBeVisible();
  await expect(nav).toHaveCount(0);
});

test("mobile flat tree works and API failure can retry without losing the original", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/documents/viewer-tree-flat/tree", route => route.fulfill({ status: 503, json: { detail: "Chưa kết nối được cây nội dung." } }));
  await page.goto("/documents/viewer-tree-flat");
  await openOutline(page);
  const panel = page.getByRole("region", { name: "Cây nội dung", exact: true });
  await expect(panel.getByRole("alert")).toContainText("Chưa kết nối");
  await expect(page.locator('img[alt="Bản gốc Nội dung ảnh.png"]')).toBeVisible();
  await page.unroute("**/documents/viewer-tree-flat/tree");
  await panel.getByRole("button", { name: "Thử tải lại cây", exact: true }).click();
  await panel.getByRole("button", { name: "Dựng cây nội dung", exact: true }).click();
  await expect(panel).toContainText("Chưa nhận thấy tiêu đề");
  await panel.evaluate((element) => element.scrollIntoView({ block: "start", behavior: "instant" }));
  await panel.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Đoạn văn trong cây phẳng Trang 1/ }).click();
  await expect(page.locator('[data-block-id="viewer-flat-body"]')).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => page.locator('[data-block-id="viewer-flat-body"]').evaluate((element) => {
    const box = element.getBoundingClientRect();
    return box.top >= 64 && box.bottom <= window.innerHeight;
  })).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await openOutline(page);
  await panel.scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath("hierarchy-mobile.png"), fullPage: true });
});

test("source change before build returns conflict, refreshes, and waits for another explicit build", async ({ page }) => {
  const id = "viewer-tree-build-conflict";
  let builds = 0;
  page.on("request", request => { if (request.method() === "POST" && request.url().endsWith(`/documents/${id}/tree/build`)) builds++; });
  await page.goto(`/documents/${id}`);
  await openOutline(page);
  const panel = page.getByRole("region", { name: "Cây nội dung", exact: true });
  const button = panel.getByRole("button", { name: "Dựng cây nội dung", exact: true });
  await expect(button).toBeVisible();
  const preview = await (await page.request.get(`/api/backend/documents/${id}/preview`)).json();
  const block = preview.blocks[0];
  const changed = await page.request.patch(`/api/backend/documents/${id}/block-corrections`, { data: {
    block_id: block.id, parse_run_id: null, source_fingerprint: block.source_fingerprint,
    expected_revision: block.correction_revision, corrected_text: "Chương I. Nguồn mới", corrected_block_type: "heading",
  } });
  expect(changed.ok()).toBe(true);
  await button.click();
  await expect(panel.getByRole("alert")).toContainText("Nguồn đã thay đổi");
  await expect(button).toBeEnabled();
  expect(builds).toBe(1);
  await expect(panel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toHaveCount(0);
  await button.click();
  await expect(panel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toContainText("Chương I. Nguồn mới");
  expect(builds).toBe(2);
});
