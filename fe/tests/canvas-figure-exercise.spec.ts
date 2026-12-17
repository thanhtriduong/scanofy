import { test, expect, type Page } from "@playwright/test";

const id = "viewer-canvas-exercise";
const canvas = (page: Page) => page.getByRole("region", { name: "Canvas tài liệu", exact: true });
const card = (page: Page, title: string) => canvas(page).locator(".canvas-node").filter({ hasText: title });

async function buildTree(page: Page) {
  const tree = await (await page.request.get(`/api/backend/documents/${id}/tree`)).json();
  if (tree.status === "ready") return;
  const built = await page.request.post(`/api/backend/documents/${id}/tree/build`, { data: { expected_source_fingerprint: tree.source_fingerprint, discard_manual_edits: false } });
  expect(built.ok()).toBeTruthy();
}

test("canvas holds a figure cropped from the page and exercises the reader can work through", async ({ page }, info) => {
  const errors: string[] = []; page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1500, height: 1000 });
  await buildTree(page);
  await page.goto(`/documents/${id}`);
  await page.getByRole("button", { name: "Canvas", exact: true }).click();

  // Figures have their own catalog tab; the card draws the region from the source page with its caption.
  await canvas(page).getByRole("button", { name: "Nguồn và kết quả", exact: true }).click();
  const catalog = canvas(page).getByRole("complementary", { name: "Danh mục canvas", exact: true });
  await catalog.getByRole("button", { name: "Hình ảnh", exact: true }).click();
  await expect(catalog.locator(".canvas-catalog-row")).toHaveCount(1);
  await expect(catalog).toContainText("Hình 1. Sơ đồ khái niệm");
  await catalog.getByRole("button", { name: /Thêm/ }).click();
  const figure = canvas(page).locator('[data-canvas-card="block:viewer-canvas-exercise-figure"]');
  await expect(figure.locator(".canvas-card-kind")).toHaveText("Hình ảnhTrang 3");
  await expect(figure).toHaveAttribute("data-kind", "figure");
  await expect(figure.locator(".canvas-figure")).toHaveAttribute("data-state", "ready");
  const drawn = await figure.locator("canvas").evaluate((c: HTMLCanvasElement) => ({ w: c.width, h: c.height }));
  expect(drawn.w).toBeGreaterThan(100); expect(drawn.h).toBeGreaterThan(20);
  await expect(figure.locator(".canvas-figure-caption")).toHaveText("Hình 1. Sơ đồ khái niệm");
  await catalog.getByRole("button", { name: "Đoạn trích", exact: true }).click();
  // Only the caption's own text block is listed there; the figure itself is not.
  await expect(catalog.locator(".canvas-catalog-row").filter({ hasText: "Hình 1. Sơ đồ khái niệm" })).toHaveCount(1);
  await expect(catalog.locator(".canvas-catalog-row").filter({ has: page.locator(".canvas-kind-badge") })).toHaveCount(0);
  await canvas(page).getByRole("button", { name: "Nguồn và kết quả", exact: true }).click();

  // A quiz made from a section card is answered on the board: right and wrong choices show, then it resets.
  await canvas(page).getByRole("button", { name: "Sơ đồ từ cây", exact: true }).click();
  const section = card(page, "1.1 Khái niệm");
  await section.getByRole("button", { name: "Thao tác đối tượng", exact: true }).click();
  await page.getByRole("group", { name: "Tạo bằng AI", exact: true }).getByRole("button", { name: "Trắc nghiệm", exact: true }).click();
  const quiz = canvas(page).getByRole("group", { name: "Bài tập trắc nghiệm", exact: true });
  await expect(quiz).toBeVisible();
  await expect(quiz).toContainText("3 câu · bấm một đáp án");
  const first = quiz.locator("li").first();
  await first.getByRole("button", { name: /Phương án một/ }).click();
  await expect(first.getByRole("button", { name: /Phương án một/ })).toHaveClass(/is-wrong/);
  await expect(first.getByRole("button", { name: /Phương án hai/ })).toHaveClass(/is-correct/);
  await expect(first).toContainText("Chưa đúng, đáp án B.");
  await quiz.locator("li").nth(1).getByRole("button", { name: /Phương án hai/ }).click();
  await expect(quiz).toContainText("Đúng 1/2 câu đã làm");
  await quiz.getByRole("button", { name: "Làm lại", exact: true }).click();
  await expect(quiz).toContainText("3 câu · bấm một đáp án");
  // Keyboard works inside the exercise: Enter picks an option instead of opening the card.
  await first.getByRole("button", { name: /Phương án hai/ }).focus();
  await page.keyboard.press("Enter");
  await expect(first).toContainText("Đúng.");
  await page.screenshot({ path: info.outputPath("canvas-quiz.png") });

  // Flashcards flip and step through.
  await section.getByRole("button", { name: "Thao tác đối tượng", exact: true }).click();
  await page.getByRole("group", { name: "Tạo bằng AI", exact: true }).getByRole("button", { name: "Flashcards", exact: true }).click();
  const deck = canvas(page).getByRole("group", { name: "Flashcards", exact: true });
  await expect(deck).toContainText("Thẻ 1/3");
  await deck.locator(".canvas-flashcard").click();
  await expect(deck.locator(".canvas-flashcard")).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  await deck.getByRole("button", { name: "Sau", exact: true }).click();
  await expect(deck).toContainText("Thẻ 2/3");
  await expect(deck.locator(".canvas-flashcard")).toContainText("Nội dung học tập 2");
  // Kinds have their own colour, and "Xem nguồn" opens the page beside the board instead of leaving it.
  await expect(section).toHaveAttribute("data-kind", "section");
  await expect(canvas(page).locator('[data-canvas-card^="learning:"]').first()).toHaveAttribute("data-kind", "exercise");
  await canvas(page).getByRole("button", { name: "Vừa khung canvas", exact: true }).click();
  await figure.getByRole("button", { name: "Xem nguồn", exact: true }).click();
  const peek = page.getByRole("complementary", { name: "Xem nguồn", exact: true });
  await expect(peek).toContainText("Nguồn · Trang 3/4");
  await expect(peek.locator('[data-peek-block="viewer-canvas-exercise-figure"]')).toBeVisible();
  await expect(peek.locator(".canvas-figure")).toHaveAttribute("data-state", "ready");
  await expect(canvas(page)).toBeVisible();
  await page.screenshot({ path: info.outputPath("canvas-peek.png") });
  await peek.getByRole("button", { name: "Trang sau", exact: true }).click();
  await expect(peek).toContainText("Trang này không có đoạn nguồn");
  await page.keyboard.press("Escape");
  await expect(peek).toHaveCount(0);
  expect(errors).toEqual([]);
});
