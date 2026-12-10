import { test, expect, type Page } from "@playwright/test";
import { openInspector } from "./reader-helpers";

async function prepare(page: Page, id: string) {
  await page.goto(`/documents/${id}`);
  await openInspector(page);
  await page.getByRole("button", { name: "Dựng cây nội dung", exact: true }).click();
  await page.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Giáo trình cây.pdf Trang/ }).click();
  await page.locator('section[aria-label="Nội dung cho AI"]').waitFor({ state: "attached" });
  await openInspector(page);
  await page.getByRole("button", { name: "Chuẩn bị nội dung AI", exact: true }).click();
  return page.getByRole("region", { name: "Học cùng tài liệu", exact: true });
}

test("learning tasks are explicit, cited, cached and exported through the real proxy", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-learning-ui";
  let posts = 0;
  page.on("request", req => { if (req.method() === "POST" && req.url().endsWith("/learning/build")) posts++; });
  const panel = await prepare(page, id);
  await expect(panel.getByRole("button", { name: "Tạo kết quả", exact: true })).toBeVisible();
  expect(posts).toBe(0);
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  await panel.getByRole("button", { name: "Mở nguồn 1 · Trang 3", exact: true }).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toBeInViewport();
  const exportResponse = page.waitForResponse(res => res.url().includes("/learning/") && res.url().includes("/export?format=markdown"));
  const download = page.waitForEvent("download");
  await panel.getByRole("button", { name: "Xuất Markdown", exact: true }).click();
  expect((await exportResponse).ok()).toBe(true);
  expect((await download).suggestedFilename()).toBe("scanofy-export.md");
  const select = panel.getByRole("combobox", { name: "Tác vụ AI", exact: true });
  await select.selectOption("multiple_choice");
  await panel.getByRole("combobox", { name: "Số lượng", exact: true }).selectOption("2");
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel.getByRole("radio")).toHaveCount(8);
  await panel.getByRole("radio").first().check();
  await panel.getByText("Xem đáp án & giải thích", { exact: true }).first().click();
  await expect(panel.getByText("Đáp án: B. Phương án hai", { exact: true }).first()).toBeVisible();
  for (const kind of ["essay", "flashcards", "translation"]) {
    await select.selectOption(kind);
    await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
    await expect(panel.getByRole("status")).toContainText("Đã lưu kết quả");
    if (kind === "flashcards") {
      await panel.getByText("Lật thẻ · Xem mặt sau", { exact: true }).first().click();
      await expect(panel.getByText("Giải thích và đáp án dựa trên nội dung nguồn.", { exact: true }).first()).toBeVisible();
    }
    if (kind === "translation") await expect(panel).toContainText("Bản dịch có nguồn.");
  }
  expect(posts).toBe(5);
  await page.screenshot({ path: testInfo.outputPath("learning-desktop.png"), fullPage: true, animations: "disabled" });
  await page.reload();
  await page.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Giáo trình cây.pdf Trang/ }).click();
  await expect(panel).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  expect(posts).toBe(5);
  await page.getByText("Xuất nội dung nguồn của mục", { exact: true }).click();
  const sourceDownload = page.waitForEvent("download");
  await page.getByLabel("Xuất nội dung mục", { exact: true }).getByRole("button", { name: "Xuất JSON", exact: true }).click();
  expect((await sourceDownload).suggestedFilename()).toBe("scanofy-export.json");
  await page.route("**/tree/nodes/*/export?**", route => route.fulfill({ status: 409, json: { detail: "Nguồn đã thay đổi. Hãy tải lại trước khi xuất." } }));
  const sourceActions = page.getByLabel("Xuất nội dung mục", { exact: true });
  await sourceActions.getByRole("button", { name: "Xuất JSON", exact: true }).click();
  await expect(sourceActions.locator("..").getByRole("alert")).toContainText("Nguồn đã thay đổi");
});

test("learning history after tree edits remains labelled and cannot navigate stale citations", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const panel = await prepare(page, "viewer-learning-history");
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel).toContainText("Đã lưu kết quả");
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Mục học đã đổi tên");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await page.getByRole("button", { name: "Cập nhật nội dung AI", exact: true }).click();
  await panel.getByText("Lịch sử tác vụ (1)", { exact: true }).click();
  await expect(panel).toContainText("Phiên bản nguồn/cây cũ");
  await expect(panel.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(0);
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(1);
});

test("updated generation requirements retain source-valid history and allow explicit generation", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const panel = await prepare(page, "viewer-learning-policy");
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel).toContainText("Đã lưu kết quả");
  let posts = 0;
  page.on("request", request => { if (request.method() === "POST" && request.url().endsWith("/learning/build")) posts++; });
  // Exercise the additive API metadata. Backend tests separately verify the
  // old/new policy IDs, genuine cache miss and preservation of both snapshots.
  await page.route("**/tree/nodes/*/learning", async route => {
    const response = await route.fetch();
    const body = await response.json();
    body.features = body.features.map((feature: Record<string, unknown>) => ({ ...feature, is_policy_current: false }));
    await route.fulfill({ response, json: body });
  });
  await page.reload();
  await page.getByRole("navigation", { name: "Cây nội dung", exact: true }).getByRole("button", { name: /Giáo trình cây.pdf Trang/ }).click();
  await expect(panel.getByRole("button", { name: "Tạo kết quả", exact: true })).toBeVisible();
  await panel.getByText("Lịch sử tác vụ (1)", { exact: true }).click();
  await expect(panel).toContainText("Cùng nguồn · yêu cầu tạo đã cập nhật");
  await expect(panel.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(1);
  expect(posts).toBe(0);
  await page.screenshot({ path: testInfo.outputPath("updated-policy-history.png"), fullPage: true, animations: "disabled" });
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel).toContainText("Đã lưu kết quả");
  expect(posts).toBe(1);
});

test("mobile learning keeps the panel stable and returns from citations; provider errors never become success", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const panel = await prepare(page, "viewer-learning-mobile");
  await panel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(panel).toContainText("Đã lưu kết quả");
  await panel.getByRole("button", { name: "Mở nguồn 1 · Trang 3", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Inspector tài liệu", exact: true })).not.toBeVisible();
  await expect(page.locator('[data-block-id="viewer-learning-mobile-body"]')).toBeInViewport();
  await openInspector(page);
  await expect(panel).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  await page.locator("html").evaluate(el => el.setAttribute("data-theme", "dark"));
  await panel.scrollIntoViewIfNeeded();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("learning-mobile-dark.png"), fullPage: true, animations: "disabled" });
  const errorPanel = await prepare(page, "viewer-learning-error");
  await errorPanel.getByRole("button", { name: "Tạo kết quả", exact: true }).click();
  await expect(errorPanel.getByRole("alert")).toContainText("HTTP 429");
  await expect(errorPanel).not.toContainText("private-provider-error");
  await expect(errorPanel.getByRole("status")).toHaveCount(0);
  await expect(errorPanel.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(0);
});
