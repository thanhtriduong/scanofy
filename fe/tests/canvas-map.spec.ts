import { test, expect, type Page } from "@playwright/test";

const id = "viewer-canvas-map";
const canvas = (page: Page) => page.getByRole("region", { name: "Canvas tài liệu", exact: true });
const card = (page: Page, title: string) => canvas(page).locator(".canvas-node").filter({ hasText: title });

async function buildTree(page: Page) {
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  if (tree.status === "ready") return tree;
  const built = await page.request.post(`/api/backend/documents/${id}/tree/build`, { data: { expected_source_fingerprint: tree.source_fingerprint, discard_manual_edits: false } });
  expect(built.ok()).toBeTruthy();
  return built.json();
}

test("canvas map: tree to map, notes, labelled arrows, focus, undo, tree change and reload without AI calls", async ({ page }, info) => {
  const errors: string[] = []; page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await buildTree(page);
  await page.goto(`/documents/${id}`);
  await page.getByRole("button", { name: "Canvas", exact: true }).click();
  let writes = 0; page.on("request", (r) => { if (["POST", "PATCH", "DELETE"].includes(r.method())) writes++; });

  // Build: one card per section, chapters framed, parent-child connectors.
  const build = canvas(page).getByRole("button", { name: "Dựng sơ đồ từ cây", exact: true });
  await expect(build).toBeEnabled(); await build.click();
  await expect(canvas(page).locator(".canvas-node")).toHaveCount(4);
  await expect(canvas(page).locator(".canvas-frame")).toHaveCount(2);
  await expect(canvas(page).locator(".canvas-tree-edge")).toHaveCount(3);
  await expect(card(page, "1.1 Khái niệm")).toContainText("Tr.3 · 2 đoạn");
  const chapter = await card(page, "Chương I.").boundingBox(), section = await card(page, "1.1 Khái niệm").boundingBox();
  expect(section!.x).toBeGreaterThan(chapter!.x + chapter!.width);

  // Depth and folding.
  const depth = canvas(page).getByRole("combobox", { name: "Độ sâu sơ đồ", exact: true });
  await depth.selectOption({ label: "Chương" }); await expect(canvas(page).locator(".canvas-node")).toHaveCount(3);
  await depth.selectOption({ label: "Chương và mục" }); await expect(canvas(page).locator(".canvas-node")).toHaveCount(4);
  await card(page, "Chương I.").getByRole("button", { name: "Thu gọn mục con", exact: true }).click();
  await expect(canvas(page).locator(".canvas-node")).toHaveCount(3);
  await card(page, "Chương I.").getByRole("button", { name: "Mở 1 mục con", exact: true }).click();
  await expect(canvas(page).locator(".canvas-node")).toHaveCount(4);

  // A note from the keyboard; an empty one is discarded.
  await canvas(page).getByLabel("Vùng canvas", { exact: true }).focus();
  await page.keyboard.press("n"); await page.keyboard.press("Escape");
  await expect(canvas(page).locator(".canvas-note")).toHaveCount(0);
  await page.keyboard.press("n");
  await page.keyboard.type("Ghi nhớ: khái niệm trước vận dụng");
  await page.keyboard.press("Escape");
  const note = canvas(page).locator(".canvas-note");
  await expect(note).toHaveCount(1); await expect(note).toContainText("Ghi nhớ");

  // Drag the handle onto a chapter to draw an arrow, then label it.
  await note.click();
  const handle = await note.getByRole("button", { name: "Nối tới thẻ khác", exact: true }).boundingBox();
  const target = await card(page, "Chương II").boundingBox();
  await page.mouse.move(handle!.x + handle!.width / 2, handle!.y + handle!.height / 2); await page.mouse.down();
  await page.mouse.move(target!.x + 60, target!.y + 40, { steps: 10 }); await page.mouse.up();
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(1);
  const label = canvas(page).getByRole("textbox", { name: "Nhãn mũi tên", exact: true });
  await label.fill("ví dụ"); await label.press("Enter");
  await expect(canvas(page).locator(".canvas-edges text").filter({ hasText: "ví dụ" })).toHaveCount(1);

  // Keyboard alternative: C opens "Nối tới…", filtering ignores diacritics.
  await card(page, "1.1 Khái niệm").click(); await page.keyboard.press("c");
  const search = canvas(page).getByRole("textbox", { name: "Tìm thẻ để nối", exact: true });
  await search.fill("chuong ii"); await search.press("Enter");
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(2);
  // The new arrow's label field takes focus; Esc skips labelling.
  await expect(canvas(page).getByRole("textbox", { name: "Nhãn mũi tên", exact: true })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(canvas(page).getByRole("group", { name: "Mũi tên đang chọn", exact: true })).toHaveCount(0);

  // Focus dims everything unrelated; Esc restores.
  await card(page, "1.1 Khái niệm").click(); await page.keyboard.press("f");
  await expect(canvas(page).getByRole("status").filter({ hasText: "Đang tập trung" })).toBeVisible();
  await expect(note).toHaveClass(/is-dim/);
  await expect(card(page, "Chương I.")).not.toHaveClass(/is-dim/);
  await page.keyboard.press("Escape");
  await expect(canvas(page).locator(".canvas-object.is-dim")).toHaveCount(0);

  await page.screenshot({ path: info.outputPath("canvas-map.png") });
  // Undo removes the last arrow; redo brings it back.
  await canvas(page).getByRole("button", { name: "Hoàn tác bố cục", exact: true }).click();
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(1);
  await canvas(page).getByRole("button", { name: "Làm lại bố cục", exact: true }).click();
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(2);
  expect(writes).toBe(0);

  // The tree changes after the map was built: titles follow the tree, the map offers an update and keeps the reader's work.
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  const node = tree.nodes.find((n: { title: string }) => n.title === "1.1 Khái niệm");
  const renamed = await page.request.patch(`/api/backend/documents/${id}/tree/nodes/${node.id}`, { data: { expected_source_fingerprint: tree.source_fingerprint, expected_tree_fingerprint: tree.tree_fingerprint, title: "1.1 Khái niệm cơ bản", parent_id: node.parent_id } });
  expect(renamed.ok()).toBeTruthy();
  await page.getByRole("button", { name: "Đọc", exact: true }).click();
  await page.getByRole("button", { name: "Canvas", exact: true }).click();
  await expect(canvas(page).getByText("Cây nội dung đã thay đổi sau khi dựng sơ đồ.")).toBeVisible();
  await expect(card(page, "1.1 Khái niệm cơ bản")).toBeVisible();
  await canvas(page).getByRole("button", { name: "Cập nhật sơ đồ", exact: true }).click();
  await expect(canvas(page).getByText("Cây nội dung đã thay đổi sau khi dựng sơ đồ.")).toHaveCount(0);
  await expect(note).toHaveCount(1); await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(2);

  // Everything survives a reload, from this browser's storage.
  await page.waitForTimeout(400); await page.reload();
  await page.getByRole("button", { name: "Canvas", exact: true }).click();
  await expect(canvas(page).locator(".canvas-node")).toHaveCount(4);
  await expect(canvas(page).locator(".canvas-note")).toContainText("Ghi nhớ");
  await expect(canvas(page).locator(".canvas-edges text").filter({ hasText: "ví dụ" })).toHaveCount(1);
  await expect(canvas(page).getByText("Cây nội dung đã thay đổi sau khi dựng sơ đồ.")).toHaveCount(0);
  await page.screenshot({ path: info.outputPath("canvas-map-phone.png") });
  expect(errors).toEqual([]);
});

test("canvas map: phone layout keeps the map tools reachable", async ({ page }, info) => {
  const errors: string[] = []; page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 375, height: 812 });
  await buildTree(page);
  await page.goto(`/documents/${id}`);
  await page.getByRole("button", { name: "Canvas", exact: true }).click();
  const build = canvas(page).getByRole("button", { name: "Sơ đồ từ cây", exact: true });
  await expect(build).toBeEnabled(); await build.click();
  await expect(canvas(page).locator(".canvas-node").first()).toBeVisible();
  for (const name of ["Sắp gọn sơ đồ", "Thêm ghi chú"]) {
    const box = await canvas(page).getByRole("button", { name, exact: true }).boundingBox();
    expect(box!.x).toBeGreaterThanOrEqual(0); expect(box!.x + box!.width).toBeLessThanOrEqual(375);
  }
  await page.screenshot({ path: info.outputPath("canvas-map-phone.png") });
  expect(errors).toEqual([]);
});
