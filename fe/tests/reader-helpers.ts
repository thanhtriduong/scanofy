import { expect, type Page } from "@playwright/test";

/** Use the real narrow-screen disclosure before interacting with Inspector. */
export async function openInspector(page: Page) {
  await page.locator(".inspector-frame").waitFor({ state: "attached" });
  const trigger = page.getByRole("button", { name: "Mục lục & nguồn", exact: true });
  if (await trigger.isVisible() && !await page.locator(".inspector-dialog").evaluate((el: HTMLDialogElement) => el.open)) {
    await trigger.click();
  }
  await expect(page.getByRole("dialog", { name: "Inspector tài liệu", exact: true })).toBeVisible();
}
