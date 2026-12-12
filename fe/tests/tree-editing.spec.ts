import { test, expect, type Page } from "@playwright/test";
import { openOutline } from "./reader-helpers";

async function build(page: Page, id: string) {
  await page.goto(`/documents/${id}`);
  await openOutline(page);
  const panel = page.getByRole("region", { name: "Cây nội dung", exact: true });
  await panel.getByRole("button", { name: "Dựng cây nội dung", exact: true }).click();
  await expect(panel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toBeVisible();
  return panel;
}

test("rename and reparent a branch persist, update depths, and keep each node's own source navigation", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-tree-edit";
  const panel = await build(page, id);
  const nav = panel.getByRole("navigation", { name: "Cây nội dung", exact: true });
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  const chapter2 = tree.nodes.find((node: { title: string }) => node.title === "Chương II. Vận dụng");
  const section = tree.nodes.find((node: { title: string }) => node.title === "1.1 Khái niệm");
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  await nav.getByRole("button", { name: "Sửa mục 1.1 Khái niệm", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  const parents = form.getByRole("combobox", { name: "Mục cha", exact: true });
  await expect(parents.locator(`option[value="${section.id}"]`)).toHaveCount(0);
  await expect(parents).not.toContainText("Nội dung mục khái niệm");
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Khái niệm đã đặt tên");
  await parents.selectOption(chapter2.id);
  await page.screenshot({ path: testInfo.outputPath("tree-editor-desktop.png"), fullPage: true });
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  await expect(nav).toContainText("Khái niệm đã đặt tên");
  await expect(nav.getByRole("button", { name: "Thu gọn Chương II. Vận dụng", exact: true })).toBeVisible();
  await nav.getByRole("button", { name: /Chương II. Vận dụng Trang 3–4/ }).click();
  await expect(page.locator(`[data-block-id="${id}-chapter2"]`)).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("region", { name: "Nội dung trang 4", exact: true })).toBeVisible();
  const source = await (await page.request.get(`/api/backend/documents/${id}/preview`)).json();
  expect(source.blocks.find((b: { id: string }) => b.id === `${id}-section`).text).toBe("1.1 Khái niệm");
  await page.reload();
  await nav.getByRole("button", { name: "Mở rộng Chương II. Vận dụng", exact: true }).click();
  await nav.getByRole("button", { name: "Sửa mục Khái niệm đã đặt tên", exact: true }).click();
  await form.getByRole("combobox", { name: "Mục cha", exact: true }).selectOption(tree.root_id);
  await expect(form).toContainText("Cấp sau khi lưu: 1");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  const moved = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  expect(moved.nodes.find((n: { id: string }) => n.id === section.id)).toMatchObject({ parent_id: tree.root_id, level: 1 });
  expect(moved.nodes.find((n: { block_ids: string[] }) => n.block_ids.includes(`${id}-body`)).level).toBe(2);
  expect(moved.tree_revision).toBe(2);
});

test("stale tab cannot overwrite a tree edit and keeps its unsaved draft", async ({ page, context }) => {
  const id = "viewer-tree-edit-conflict";
  const panel = await build(page, id);
  const other = await context.newPage();
  await other.goto(`/documents/${id}`);
  const otherPanel = other.getByRole("region", { name: "Cây nội dung", exact: true });
  await panel.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  await otherPanel.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  const otherForm = other.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Tên được lưu trước");
  await otherForm.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Bản nháp cần giữ");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  await otherForm.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(otherForm.getByRole("alert")).toContainText("Cây đã được chỉnh ở nơi khác");
  await expect(otherForm.getByRole("textbox", { name: "Tên mục", exact: true })).toHaveValue("Bản nháp cần giữ");
  const stored = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  expect(stored.nodes[0].title).toBe("Tên được lưu trước");
  expect(stored.tree_revision).toBe(1);
  await otherForm.getByRole("button", { name: "Tải lại cây để xem bản mới", exact: true }).click();
  await expect(otherPanel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toContainText("Tên được lưu trước");
  await expect(otherForm).toHaveCount(0);
});

test("mobile edits remain until explicit rebuild replaces them after a source change", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const id = "viewer-tree-edit-source";
  const panel = await build(page, id);
  await panel.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Cây riêng của tôi");
  await expect(form.getByRole("combobox")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await form.scrollIntoViewIfNeeded();
  await page.screenshot({ path: testInfo.outputPath("tree-editor-mobile.png"), fullPage: true });
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(form).toHaveCount(0);
  const preview = await (await page.request.get(`/api/backend/documents/${id}/preview`)).json();
  const block = preview.blocks[0];
  expect((await page.request.patch(`/api/backend/documents/${id}/block-corrections`, { data: {
    block_id: block.id, parse_run_id: null, source_fingerprint: block.source_fingerprint, expected_revision: block.correction_revision,
    corrected_text: "Chương I. Nội dung đã đổi", corrected_block_type: "heading",
  } })).ok()).toBe(true);
  await panel.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Chương I. Cơ sở Trang/ }).click();
  await expect(panel).toContainText("sẽ thay các tên mục và vị trí bạn đã chỉnh");
  const current = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  expect(current.has_manual_edits).toBe(true);
  await openOutline(page);
  const request = page.waitForRequest(request => request.method() === "POST" && request.url().endsWith(`/documents/${id}/tree/build`));
  await panel.getByRole("button", { name: "Dựng lại từ nguồn mới", exact: true }).click();
  expect((await request).postDataJSON().discard_manual_edits).toBe(true);
  await expect(panel.getByRole("navigation", { name: "Cây nội dung", exact: true })).toContainText("Chương I. Nội dung đã đổi");
  await expect(panel).not.toContainText("Cây riêng của tôi");
});
