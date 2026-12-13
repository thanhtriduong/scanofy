import { test, expect, type Page } from "@playwright/test";

const id = "viewer-canvas-task";
const canvas = (page: Page) => page.getByRole("region", { name: "Canvas tài liệu", exact: true });
const card = (page: Page, title: string) => canvas(page).locator(".canvas-node").filter({ hasText: title });

async function buildTree(page: Page) {
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  if (tree.status === "ready") return;
  const built = await page.request.post(`/api/backend/documents/${id}/tree/build`, { data: { expected_source_fingerprint: tree.source_fingerprint, discard_manual_edits: false } });
  expect(built.ok()).toBeTruthy();
}

test("canvas AI: a card sets the AI scope, its menu runs a task, the wait is visible and the result lands beside it", async ({ page }, info) => {
  const errors: string[] = []; page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1500, height: 1000 });
  await buildTree(page);
  let posts = 0, release = () => {};
  const gate = new Promise<void>((resolve) => { release = resolve; });
  await page.route("**/summaries/build", async (route) => { posts++; await gate; await route.continue(); });
  await page.goto(`/documents/${id}`);
  await page.getByRole("button", { name: "Canvas", exact: true }).click();
  await canvas(page).getByRole("button", { name: "Dựng sơ đồ từ cây", exact: true }).click();

  // Choosing a card moves the AI panel to that section. No AI call.
  const section = card(page, "1.1 Khái niệm");
  await section.locator("h2").click();
  const scope = page.getByRole("region", { name: "Phạm vi AI", exact: true });
  await expect(scope).toContainText("1.1 Khái niệm");
  await expect(section.locator(".canvas-scope-tag")).toBeVisible();
  await card(page, "Chương I.").locator("h2").click();
  await expect(scope).toContainText("Chương I. Cơ sở");
  await section.locator("h2").click();
  await expect(scope).toContainText("1.1 Khái niệm");
  expect(posts).toBe(0);

  // The card menu runs a task; while it runs the card and the panel both say so.
  await section.getByRole("button", { name: "Thao tác đối tượng", exact: true }).click();
  const tasks = page.getByRole("group", { name: "Tạo bằng AI", exact: true });
  await expect(tasks).toContainText("có thể tính phí");
  await tasks.getByRole("button", { name: "Tóm tắt", exact: true }).click();
  await expect(section).toHaveAttribute("aria-busy", "true");
  await expect(section).toContainText("Đang tạo tóm tắt…");
  await expect(page.locator("#ws-result-pending")).toBeInViewport();
  await page.screenshot({ path: info.outputPath("canvas-ai-waiting.png") });

  // The result sits right of the card, joined by an arrow named after the task, and is shown in the panel.
  release();
  const result = canvas(page).locator("article.is-result");
  await expect(result).toHaveCount(1);
  await expect(result).toContainText("Mục này trình bày nội dung khái niệm.");
  await expect(section).not.toHaveAttribute("aria-busy", "true");
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(1);
  await expect(canvas(page).locator("svg text").filter({ hasText: "Tóm tắt" })).toHaveCount(1);
  const from = await section.boundingBox(), to = await result.boundingBox();
  expect(to!.x).toBeGreaterThan(from!.x + from!.width);
  const opened = page.getByRole("region", { name: "Kết quả của mục", exact: true }).locator('.ws-result[data-open="true"]');
  await expect(opened).toContainText("Mục này trình bày nội dung khái niệm.");
  await expect(opened).toBeInViewport();
  expect(posts).toBe(1);
  await page.screenshot({ path: info.outputPath("canvas-ai-placed.png") });

  // Asking again reuses the saved result: no new call, no second card or arrow.
  await section.getByRole("button", { name: "Thao tác đối tượng", exact: true }).click();
  await tasks.getByRole("button", { name: "Tóm tắt", exact: true }).click();
  await expect(canvas(page).getByRole("status").filter({ hasText: "Đã đặt tóm tắt" })).toBeVisible();
  await expect(result).toHaveCount(1);
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(1);
  expect(posts).toBe(1);

  // The layout survives a reload.
  await page.reload();
  await page.getByRole("button", { name: "Canvas", exact: true }).click();
  await expect(canvas(page).locator("article.is-result")).toHaveCount(1);
  await expect(canvas(page).locator(".canvas-relation-edge")).toHaveCount(1);
  expect(errors).toEqual([]);
});
