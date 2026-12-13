import { test, expect } from "@playwright/test";

test("foundation: measured typography, token themes and skip link", async ({ page }) => {
  await page.goto("/");
  const field = page.getByRole("searchbox");
  await expect(field).toBeVisible();
  expect(await field.evaluate(e => getComputedStyle(e).fontSize)).toBe("14px");
  expect(await field.evaluate(e => getComputedStyle(e).borderRadius)).toBe("6px");
  expect(await page.locator("body").evaluate(e => getComputedStyle(e).fontFamily.toLowerCase())).toContain("inter");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Tới nội dung chính" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
  await page.getByRole("button", { name: "Chuyển sang giao diện tối", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(await page.locator("html").evaluate(e => getComputedStyle(e).colorScheme)).toBe("dark");
  await page.getByRole("button", { name: "Chuyển sang giao diện sáng", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("shell: desktop collapse keeps named navigation, without fake shortcuts", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Thu gọn thanh điều hướng", exact: true }).click();
  await expect(page.locator(".app-sidebar")).toHaveAttribute("data-collapsed", "true");
  await expect(page.getByRole("link", { name: "Thư viện", exact: true })).toBeVisible();
  expect(await page.locator(".app-sidebar").evaluate(e => e.getBoundingClientRect().width)).toBe(56);
  await expect(page.getByText("⌘ K", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "Mở rộng thanh điều hướng", exact: true }).click();
  expect(await page.locator(".app-sidebar").evaluate(e => e.getBoundingClientRect().width)).toBe(232);
});

test("shell: mobile menu is modal, keyboard accessible and returns focus", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Mở điều hướng workspace", exact: true });
  await trigger.click();
  const menu = page.getByRole("dialog", { name: "Không gian Scanofy", exact: true });
  await expect(menu).toBeVisible();
  await expect(menu.getByRole("button", { name: "Đóng điều hướng workspace", exact: true })).toBeFocused();
  await menu.getByRole("button", { name: "Chuyển sang giao diện tối", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.keyboard.press("Escape");
  await expect(menu).not.toBeVisible();
  await expect(trigger).toBeFocused();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("shell: Reader heading, compact navigation and original page colors", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 900 });
  await page.goto("/documents/viewer-tree-ui");
  await expect(page.getByRole("heading", { level: 1, name: "Giáo trình cây.pdf", exact: true })).toBeVisible();
  // The workspace replaces app navigation with one compact header: back to the library, panels, theme.
  await expect(page.getByRole("link", { name: "Quay lại thư viện", exact: true })).toBeVisible();
  await expect(page.locator(".app-sidebar")).toHaveCount(0);
  await page.getByRole("button", { name: "Đổi giao diện sáng tối", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const paper = page.locator("[data-overlay-active]").first();
  await expect(paper).toBeVisible();
  expect(await paper.evaluate(e => getComputedStyle(e).backgroundColor)).toBe("rgb(255, 255, 255)");
  await expect(page.getByRole("button", { name: "Danh sách trang", exact: true })).toBeVisible();
});

test("shell: responsive widths and reduced motion keep navigation operable", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const width of [320, 768, 1280, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Thư viện tài liệu", exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
});
