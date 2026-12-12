import { expect, type Page } from "@playwright/test";

async function openPanel(page: Page, button: string, label: string) {
  const panel = page.getByRole("dialog", { name: label, exact: true });
  await page.locator(".ws-panel").first().waitFor({ state: "attached" });
  // Panels dock after the first frame on wide screens; give them that frame before deciding.
  await page.waitForFunction(() => document.querySelectorAll('.ws-panel[data-docked]').length === 2);
  if (!await panel.isVisible()) await page.getByRole("button", { name: button, exact: true }).click();
  await expect(panel).toBeVisible();
  return panel;
}

/** The outline: tree, page paragraphs, display options and processing tools. */
export function openOutline(page: Page) { return openPanel(page, "Mục lục", "Mục lục"); }

/** The AI panel: scope, tasks, results and the selected paragraph. */
export function openAiPanel(page: Page) { return openPanel(page, "Bảng AI", "Bảng AI"); }

/** Build the tree if needed and choose a node; returns the AI panel. */
export async function chooseNode(page: Page, name: RegExp) {
  await openOutline(page);
  const build = page.getByRole("button", { name: "Dựng cây nội dung", exact: true });
  const tree = page.getByRole("navigation", { name: "Cây nội dung", exact: true });
  await expect(build.or(tree)).toBeVisible();
  if (await build.isVisible()) await build.click();
  await tree.getByRole("button", { name }).click();
  const panel = await openAiPanel(page);
  await expect(panel.getByRole("region", { name: "Phạm vi AI", exact: true })).toContainText("Mục đang chọn");
  return panel;
}
