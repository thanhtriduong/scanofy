import { test, expect } from "@playwright/test";
import { openAiPanel, openOutline } from "./reader-helpers";

const SECTION = /1\.1 Khái niệm.*Trang 3/;

test("read marks, grounded questions and spaced review all feed one study record", async ({ page }, info) => {
  const errors: string[] = []; page.on("pageerror", e => errors.push(e.message));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/documents/viewer-study");
  const outline = await openOutline(page);
  const build = outline.getByRole("button", { name: "Dựng cây nội dung", exact: true });
  const nav = outline.getByRole("navigation", { name: "Cây nội dung", exact: true });
  await expect(build.or(nav)).toBeVisible();
  if (await build.isVisible()) await build.click();
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  const row = nav.getByRole("button", { name: SECTION });
  await row.click();
  const ai = await openAiPanel(page);
  const scope = ai.getByRole("region", { name: "Phạm vi AI", exact: true });
  await expect(scope).toContainText("1.1 Khái niệm");

  // (2) Progress: nothing read yet; marking the section read shows on its outline row and in the summary bar.
  await expect(row.locator(".ws-study-dot")).toHaveAttribute("data-status", "unread");
  await expect(outline.getByLabel("Tiến độ học")).toContainText(/Đã đọc 0\/\d+ mục/);
  await scope.getByRole("button", { name: "Đánh dấu đã đọc", exact: true }).click();
  await expect(scope.getByRole("button", { name: "Đã đọc", exact: true })).toHaveAttribute("aria-pressed", "true");
  await expect(row.locator(".ws-study-dot")).toHaveAttribute("data-status", "read");
  await expect(outline.getByLabel("Tiến độ học")).toContainText(/Đã đọc 1\/\d+ mục/);

  // (4) Ask: the answer cites its page, and the citation opens that passage in the reader.
  const ask = ai.getByRole("region", { name: "Hỏi về mục này", exact: true });
  await ask.getByRole("textbox", { name: "Câu hỏi", exact: true }).fill("Mục này nói về gì?");
  await ask.getByRole("textbox", { name: "Câu hỏi", exact: true }).press("Enter");
  await expect(ask.locator(".ws-ask-q")).toHaveText("Mục này nói về gì?");
  await expect(ask.locator(".ws-ask-a")).toContainText("Mục này trình bày nội dung khái niệm.");
  const cite = ask.getByRole("button", { name: "Mở nguồn 1, trang 3", exact: true });
  await expect(cite).toHaveText("[1] Tr. 3");
  await cite.click();
  await expect(ai.getByRole("region", { name: "Đoạn đang chọn", exact: true })).toContainText("Trang 3");
  // Selecting the cited passage keeps the same section in scope, so the thread stays.
  await expect(ask.locator(".ws-ask-thread > li")).toHaveCount(1);

  // A follow-up carries the earlier turn. General-knowledge points are labelled; a section with little text cites the one around it.
  let sentHistory: unknown = null;
  await page.route("**/ask", async route => {
    sentHistory = route.request().postDataJSON().history;
    const real = await (await route.fetch()).json();
    await route.fulfill({ json: { ...real, scope_node_id: `${real.node_id}-parent`, scope_title: "Chương I. Cơ sở",
      points: [...real.points, { text: "Ngoài tài liệu: chu trình Calvin cố định CO2 trong chất nền lục lạp.", citations: [] }] } });
  }, { times: 1 });
  await ask.getByRole("textbox", { name: "Câu hỏi", exact: true }).fill("Giải thích kỹ hơn?");
  await ask.getByRole("textbox", { name: "Câu hỏi", exact: true }).press("Enter");
  const second = ask.locator(".ws-ask-thread > li").nth(1);
  await expect(second.locator(".ws-ask-wider")).toContainText("mục “Chương I. Cơ sở”");
  await expect(second.locator(".ws-ask-a > li").nth(1)).toContainText("Ngoài tài liệu");
  await expect(second.locator(".ws-ask-a > li").nth(1).locator(".ws-ask-general")).toHaveText("Kiến thức chung");
  await expect(second.locator(".ws-ask-a > li").first().locator(".ws-ask-general")).toHaveCount(0);
  expect(sentHistory).toEqual([{ question: "Mục này nói về gì?", answer: "Mục này trình bày nội dung khái niệm." }]);
  await expect(ask.locator(".ws-ask-thread > li").first().locator(".ws-ask-wider")).toHaveCount(0);

  // (1) Review: no cards before a quiz exists.
  const review = page.getByRole("button", { name: /^Ôn tập/ });
  await review.click();
  const dialog = page.getByRole("dialog", { name: "Ôn tập" });
  await expect(dialog).toContainText("Chưa có thẻ nào");
  await dialog.getByRole("button", { name: "Đóng ôn tập", exact: true }).click();
  await ai.getByRole("region", { name: "Tạo từ phạm vi này", exact: true }).getByRole("button", { name: /^Trắc nghiệm/ }).click();
  await expect(review).toHaveAccessibleName("Ôn tập · 3 thẻ đến hạn");

  await review.click();
  await dialog.getByRole("button", { name: "Bắt đầu ôn 3 thẻ", exact: true }).click();
  // First card wrong: only "Tiếp" is offered, and the card comes back at the end of the session.
  await dialog.getByRole("button", { name: /Phương án một/ }).click();
  await expect(dialog).toContainText("Chưa đúng, đáp án B.");
  await dialog.getByRole("button", { name: /^Tiếp/ }).click();
  await expect(dialog.getByRole("heading")).toHaveText("Còn 3 thẻ");
  for (let i = 0; i < 3; i++) {
    await dialog.getByRole("button", { name: /Phương án hai/ }).click();
    await expect(dialog).toContainText("Đúng.");
    await expect(dialog.getByRole("button", { name: /^Nhớ/ })).toContainText("1 ngày");
    await dialog.getByRole("button", { name: /^Nhớ/ }).click();
  }
  await expect(dialog).toContainText("Đã ôn 4 lượt: 3 nhớ · 0 khó · 1 quên.");
  await page.screenshot({ path: info.outputPath("study-review-done.png"), animations: "disabled" });
  await dialog.getByRole("button", { name: "Xong", exact: true }).click();
  // 3 of 4 answers were right (75%): read, not yet mastered. Nothing is due any more.
  await openOutline(page);
  await expect(row.locator(".ws-study-dot")).toHaveAttribute("data-status", "read");
  await expect(review).toHaveAccessibleName("Ôn tập");

  // A clean pass keeps the best score: three of three marks the section mastered.
  await review.click();
  await dialog.getByRole("button", { name: "Ôn tất cả 3 thẻ", exact: true }).click();
  for (let i = 0; i < 3; i++) {
    await dialog.getByRole("button", { name: /Phương án hai/ }).click();
    await dialog.getByRole("button", { name: /^Nhớ/ }).click();
  }
  await dialog.getByRole("button", { name: "Xong", exact: true }).click();
  await openOutline(page);
  await expect(row.locator(".ws-study-dot")).toHaveAttribute("data-status", "mastered");
  await openAiPanel(page);
  await expect(scope.getByRole("button", { name: "Đã nắm bài", exact: true })).toBeVisible();

  // Progress survives a reload: it is kept in this browser per document.
  await page.reload();
  await openOutline(page);
  await nav.getByRole("button", { name: "Mở rộng Chương I. Cơ sở", exact: true }).click();
  await expect(nav.getByRole("button", { name: SECTION }).locator(".ws-study-dot")).toHaveAttribute("data-status", "mastered");
  await expect(page.getByRole("button", { name: /^Ôn tập/ })).toHaveAccessibleName("Ôn tập");
  expect(errors).toEqual([]);
});
