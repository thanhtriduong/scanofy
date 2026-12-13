import { test, expect, type Page } from "@playwright/test";
import { chooseNode, openAiPanel } from "./reader-helpers";

const ROOT = /Giáo trình cây.pdf Trang/;
async function prepare(page: Page, id: string) {
  await page.goto(`/documents/${id}`);
  const panel = await chooseNode(page, ROOT);
  return {
    panel,
    tasks: panel.getByRole("region", { name: "Tạo từ phạm vi này", exact: true }),
    results: panel.getByRole("region", { name: "Kết quả của mục", exact: true }),
  };
}
const tile = (tasks: ReturnType<Page["getByRole"]>, label: string) => tasks.getByRole("button", { name: new RegExp(`^${label}`) });

test("one click per task: cited, cached, reopened instead of regenerated, exported through the real proxy", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const id = "viewer-learning-ui";
  let posts = 0;
  page.on("request", req => { if (req.method() === "POST" && req.url().endsWith("/learning/build")) posts++; });
  const { tasks, results } = await prepare(page, id);
  await expect(tile(tasks, "Giải thích")).toBeEnabled();
  expect(posts).toBe(0);
  await tile(tasks, "Giải thích").click();
  await expect(results).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  await expect(tile(tasks, "Giải thích")).toContainText("Đã có kết quả");
  await results.getByRole("button", { name: "Mở nguồn 1 · Trang 3", exact: true }).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toBeInViewport();
  const exportResponse = page.waitForResponse(res => res.url().includes("/learning/") && res.url().includes("/export?format=markdown"));
  const download = page.waitForEvent("download");
  await results.getByRole("button", { name: "Xuất Markdown", exact: true }).click();
  expect((await exportResponse).ok()).toBe(true);
  expect((await download).suggestedFilename()).toBe("scanofy-export.md");
  await tasks.getByRole("combobox", { name: "Số câu / thẻ", exact: true }).selectOption("2");
  await tile(tasks, "Trắc nghiệm").click();
  await expect(results.getByRole("radio")).toHaveCount(8);
  await results.getByRole("radio").first().check();
  await results.getByText("Xem đáp án & giải thích", { exact: true }).first().click();
  await expect(results.getByText("Đáp án: B. Phương án hai", { exact: true }).first()).toBeVisible();
  for (const label of ["Tự luận", "Flashcards", "Dịch"]) {
    await tile(tasks, label).click();
    await expect(tasks.getByRole("status")).toContainText("Đã tạo");
    if (label === "Flashcards") {
      await results.getByText("Lật thẻ · Xem mặt sau", { exact: true }).first().click();
      await expect(results.getByText("Giải thích và đáp án dựa trên nội dung nguồn.", { exact: true }).first()).toBeVisible();
    }
    if (label === "Dịch") await expect(results).toContainText("Bản dịch có nguồn.");
  }
  expect(posts).toBe(5);
  await expect(results.getByRole("heading")).toHaveText("Kết quả · 5");
  await page.screenshot({ path: testInfo.outputPath("learning-desktop.png"), animations: "disabled" });
  await page.reload();
  const again = await prepare(page, id);
  await tile(again.tasks, "Giải thích").click();
  await expect(again.tasks.getByRole("status")).toContainText("không gọi AI");
  await expect(again.results).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  expect(posts).toBe(5);
  await again.results.getByText("Nội dung nguồn gửi cho AI", { exact: true }).click();
  const sourceDownload = page.waitForEvent("download");
  await page.getByLabel("Xuất nội dung mục", { exact: true }).getByRole("button", { name: "Xuất JSON", exact: true }).click();
  expect((await sourceDownload).suggestedFilename()).toBe("scanofy-export.json");
  await page.route("**/tree/nodes/*/export?**", route => route.fulfill({ status: 409, json: { detail: "Nguồn đã thay đổi. Hãy tải lại trước khi xuất." } }));
  const sourceActions = page.getByLabel("Xuất nội dung mục", { exact: true });
  await sourceActions.getByRole("button", { name: "Xuất JSON", exact: true }).click();
  await expect(sourceActions.locator("..").getByRole("alert")).toContainText("Nguồn đã thay đổi");
});

test("results from an edited tree stay labelled read-only, and a new run cites the current source", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const { tasks, results } = await prepare(page, "viewer-learning-history");
  await tile(tasks, "Giải thích").click();
  await expect(results).toContainText("Giải thích và đáp án");
  await page.getByRole("button", { name: "Sửa mục Giáo trình cây.pdf", exact: true }).click();
  const form = page.getByRole("form", { name: "Chỉnh mục trong cây", exact: true });
  await form.getByRole("textbox", { name: "Tên mục", exact: true }).fill("Mục học đã đổi tên");
  await form.getByRole("button", { name: "Lưu mục", exact: true }).click();
  await expect(page.getByRole("region", { name: "Phạm vi AI", exact: true })).toContainText("Mục học đã đổi tên");
  await results.getByRole("button", { name: /Giải thích · bản cũ/ }).click();
  await expect(results).toContainText("phiên bản nguồn/cây cũ");
  await expect(results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(0);
  await expect(tile(tasks, "Giải thích")).not.toContainText("Đã có kết quả");
  await tile(tasks, "Giải thích").click();
  await expect(tasks.getByRole("status")).toContainText("Đã tạo");
  await expect(results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(1);
});

test("updated generation requirements keep source-valid history and allow explicit generation", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const first = await prepare(page, "viewer-learning-policy");
  await tile(first.tasks, "Giải thích").click();
  await expect(first.results).toContainText("Giải thích và đáp án");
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
  const { tasks, results } = await prepare(page, "viewer-learning-policy");
  await expect(tile(tasks, "Giải thích")).not.toContainText("Đã có kết quả");
  await results.getByRole("button", { name: /Giải thích · yêu cầu cũ/ }).click();
  await expect(results).toContainText("Cùng nguồn · yêu cầu tạo đã cập nhật");
  await expect(results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(1);
  expect(posts).toBe(0);
  await page.screenshot({ path: testInfo.outputPath("updated-policy-history.png"), animations: "disabled" });
  await tile(tasks, "Giải thích").click();
  await expect(tasks.getByRole("status")).toContainText("Đã tạo");
  expect(posts).toBe(1);
});

test("mobile AI drawer runs a task and returns to the cited block; provider errors never become success", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const { panel, tasks, results } = await prepare(page, "viewer-learning-mobile");
  await tile(tasks, "Giải thích").click();
  await expect(tasks.getByRole("status")).toContainText("Đã tạo");
  await results.getByRole("button", { name: "Mở nguồn 1 · Trang 3", exact: true }).click();
  await expect(panel).not.toBeVisible();
  await expect(page.locator('[data-block-id="viewer-learning-mobile-body"]')).toBeInViewport();
  await openAiPanel(page);
  await expect(results).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  await page.locator("html").evaluate(el => el.setAttribute("data-theme", "dark"));
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath("learning-mobile-dark.png"), animations: "disabled" });
  const failing = await prepare(page, "viewer-learning-error");
  await tile(failing.tasks, "Giải thích").click();
  await expect(failing.tasks.getByRole("alert")).toContainText("HTTP 429");
  await expect(failing.panel).not.toContainText("private-provider-error");
  await expect(failing.tasks.getByRole("status")).toHaveCount(0);
  await expect(failing.results.getByRole("button", { name: /Mở nguồn/ })).toHaveCount(0);
});
