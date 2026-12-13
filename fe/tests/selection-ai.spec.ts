import { test, expect } from "@playwright/test";

const ID = "viewer-selection-ai";
const region = (page: import("@playwright/test").Page, suffix: string) => page.locator(`[data-block-id="${ID}-${suffix}"]`);

test("selected blocks: floating bar, Shift+click summary, caption for a figure, saved reopen and Esc", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`/documents/${ID}`);
  let builds = 0;
  page.on("request", r => { if (r.url().includes("/selection-ai/build")) builds++; });
  // Selecting is free: no AI call until a task is chosen.
  await region(page, "first").click();
  const bar = page.getByRole("toolbar", { name: "AI cho đoạn đang chọn", exact: true });
  await expect(bar).toHaveAttribute("data-floating", "true");
  await expect(bar).toContainText("Đoạn đang chọn · Trang 1");
  const barBox = (await bar.boundingBox())!, blockBox = (await region(page, "first").boundingBox())!;
  // Above or below the paragraph, never over it.
  expect(barBox.y + barBox.height <= blockBox.y + 2 || barBox.y >= blockBox.y + blockBox.height - 2).toBe(true);
  await region(page, "second").click({ modifiers: ["Shift"] });
  await expect(bar).toContainText("2 đoạn · Tr.1");
  await expect(region(page, "second")).toHaveAttribute("data-multi-selected", "true");
  expect(builds).toBe(0);

  await bar.getByRole("button", { name: "Tóm tắt", exact: true }).click();
  const popover = page.getByRole("region", { name: "Kết quả Tóm tắt", exact: true });
  await expect(popover).toContainText("Mục này trình bày nội dung khái niệm.");
  await expect(popover).toHaveAttribute("data-placed", "true");
  // Beside the page or under the selection: never over the selected text, never over the outline.
  const pop = (await popover.boundingBox())!, first = (await region(page, "first").boundingBox())!, second = (await region(page, "second").boundingBox())!;
  expect(pop.x >= first.x + first.width || pop.y >= second.y + second.height - 2).toBe(true);
  expect(pop.x).toBeGreaterThanOrEqual((await page.locator(".ws-reader").boundingBox())!.x);
  await page.screenshot({ path: test.info().outputPath("selection-popover.png") });
  await page.keyboard.press("Escape");
  await expect(popover).toBeHidden();
  await bar.getByRole("button", { name: /^Tóm tắt/ }).click();
  await expect(popover.getByRole("status")).toContainText("mở lại không tốn phí");
  expect(builds).toBe(1);
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await expect(bar).toHaveCount(0);

  // A figure has no text: the bar says so and offers its caption instead.
  await region(page, "figure").click();
  await expect(bar).toContainText("AI chưa xem được hình.");
  await expect(bar.getByRole("button", { name: "Giải thích", exact: true })).toHaveCount(0);
  await bar.getByRole("button", { name: "Giải thích chú thích", exact: true }).click();
  await expect(region(page, "caption")).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("region", { name: "Kết quả Giải thích", exact: true })).toContainText("Giải thích và đáp án");
  expect(builds).toBe(2);
});

test("phones: the bar sits at the bottom and results open as a bottom sheet", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto(`/documents/${ID}`);
  await region(page, "first").click();
  const bar = page.getByRole("toolbar", { name: "AI cho đoạn đang chọn", exact: true });
  const box = (await bar.boundingBox())!;
  expect(box.y + box.height).toBeGreaterThan(812 - 70);
  await bar.getByRole("button", { name: "Dịch → EN", exact: true }).click();
  const sheet = page.getByRole("region", { name: "Kết quả Dịch → Tiếng Anh", exact: true });
  await expect(sheet).toContainText("Bản dịch có nguồn.");
  const sheetBox = (await sheet.boundingBox())!;
  expect(Math.round(sheetBox.y + sheetBox.height)).toBe(812);
  expect(sheetBox.width).toBe(375);
});
