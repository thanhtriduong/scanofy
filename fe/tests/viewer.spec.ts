import { test, expect, type Page } from "@playwright/test";
import path from "node:path";
import { openAiPanel, openOutline, openSelected, pageBlocks } from "./reader-helpers";
import geometry from "./fixtures/geometry.json";
import type { DocumentPreviewBlock } from "../types/documents";

function block(id: string, page: number, bbox: number[] | null): DocumentPreviewBlock {
  return { id, page_number: page, bbox, text: `Nội dung ${id}`, block_type: "paragraph",
    reading_order: 0, source_engine: bbox ? "paddleocr" : "vintern", confidence: null,
    coordinate_system: bbox ? "normalized_0_1" : null, needs_review: !bbox,
    review_reasons: bbox ? [] : ["geometry_missing", "engine_requested_review"] };
}

async function open(page: Page, file: string, blocks: DocumentPreviewBlock[], count = 1) {
  await page.route("**/api/backend/**", async route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/file")) {
      await route.fulfill({ path: path.join(__dirname, "fixtures", file),
        contentType: file.endsWith("pdf") ? "application/pdf" : file.endsWith("png") ? "image/png" : "image/jpeg" });
    } else if (url.pathname.endsWith("/preview")) {
      await route.fulfill({ json: { document: { id: "viewer-test", filename: file,
        file_type: file.endsWith("pdf") ? "pdf" : "png", status: "parsed", router_decision: null },
        pages: Array.from({ length: count }, (_, i) => ({ page_number: i + 1 })), blocks, source_engine: "paddleocr" } });
    } else await route.fulfill({ json: [] });
  });
  await page.goto("/documents/viewer-test");
}

// Compare actual CSS bounds and independently rendered red marker pixels, not style strings.
async function aligned(page: Page, id: string, image = false, span = false) {
  const region = page.locator(span ? `[data-span-block-id="${id}"][data-span-index="0"]` : `[data-block-id="${id}"]`);
  await expect(region).toBeVisible();
  await expect.poll(async () => region.evaluate(async (element, isImage) => {
    const surface = element.parentElement!;
    const source = surface.querySelector(isImage ? "img" : "canvas") as HTMLImageElement | HTMLCanvasElement;
    const scratch = document.createElement("canvas");
    scratch.width = source instanceof HTMLImageElement ? source.naturalWidth : source.width;
    scratch.height = source instanceof HTMLImageElement ? source.naturalHeight : source.height;
    const ctx = scratch.getContext("2d")!;
    ctx.drawImage(source, 0, 0);
    const pixels = ctx.getImageData(0, 0, scratch.width, scratch.height).data;
    let x0 = scratch.width, y0 = scratch.height, x1 = -1, y1 = -1;
    for (let y = 0; y < scratch.height; y++) for (let x = 0; x < scratch.width; x++) {
      const i = (y * scratch.width + x) * 4;
      if (pixels[i] > 200 && pixels[i + 1] < 60 && pixels[i + 2] < 60) {
        x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + 1); y1 = Math.max(y1, y + 1);
      }
    }
    if (x1 < 0) return 999;
    const box = element.getBoundingClientRect(), rect = source.getBoundingClientRect();
    const actual = [box.left - rect.left, box.top - rect.top, box.right - rect.left, box.bottom - rect.top];
    const expected = [x0 / scratch.width * rect.width, y0 / scratch.height * rect.height,
      x1 / scratch.width * rect.width, y1 / scratch.height * rect.height];
    return Math.max(...actual.map((value, i) => Math.abs(value - expected[i])));
  }, image)).toBeLessThan(2);
}

for (const file of ["geometry.pdf", "geometry.png"]) {
  test(`${file}: type filters and span debug share source geometry`, async ({ page }, testInfo) => {
    const image = file.endsWith("png");
    const box = image ? geometry.images["geometry.png"] : geometry.pdf[0];
    const paragraph = block("paragraph", 1, box);
    paragraph.spans = [
      { text: "Span có vị trí", bbox: box, coordinate_system: "normalized_0_1", reading_order: 0, span_type: "text" },
      { text: "Span không có vị trí", bbox: null, coordinate_system: null, reading_order: 1, span_type: "text" },
      { text: "Span tọa độ sai", bbox: [0.8, 0.1, 0.2, 0.5], coordinate_system: "normalized_0_1", reading_order: 2, span_type: "text" },
    ];
    const heading = { ...block("heading", 1, null), block_type: "heading", reading_order: 1,
      spans: [{ text: "Span có vị trí dù block thiếu bbox", bbox: [0.5, 0.5, 0.6, 0.6],
        coordinate_system: "normalized_0_1" as const, reading_order: 0, span_type: "text" }] };
    await page.setViewportSize({ width: 1500, height: 1100 });
    await open(page, file, [paragraph, heading, { ...block("table", 1, [0.02, 0.02, 0.1, 0.1]), block_type: "table", reading_order: 2 }], image ? 1 : 4);
    await page.getByText("Hiển thị vùng nội dung", { exact: true }).click();
  await page.getByText("Hiển thị nâng cao", { exact: true }).click();
    const debug = page.getByRole("checkbox", { name: "Span (debug)", exact: true });
    await expect(debug).not.toBeChecked();
    await expect(page.locator("[data-span-block-id]")).toHaveCount(0);
    await debug.check();
    await expect(page.locator("[data-span-block-id]")).toHaveCount(2);
    await expect(page.getByRole("status").filter({ hasText: "2/4 span" })).toBeVisible();
    await aligned(page, "paragraph", image, true);
    if (!image) {
      await page.getByRole("button", { name: "Phóng to", exact: true }).click();
      await aligned(page, "paragraph", false, true);
    }
    await page.locator('[data-span-block-id="paragraph"]').click();
    await openSelected(page);
    await page.getByText("Span của block (3)", { exact: true }).click();
    await expect(page.getByText("Span không có vị trí", { exact: true })).toBeVisible();
    await expect(page.locator('[data-span-block-id="paragraph"][data-span-index="1"]')).toHaveCount(0);
    await page.getByText(/Bộ lọc loại block ·/).click();
    const types = page.getByRole("group", { name: "Loại block hiển thị" });
    await types.getByRole("checkbox", { name: "Đoạn văn (1)", exact: true }).uncheck();
    await expect(page.locator('[data-block-id="paragraph"], [data-span-block-id="paragraph"]')).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Đóng chi tiết block" })).toHaveCount(0);
    await expect(page.getByRole("region", { name: "Nội dung trang 1", exact: true })).not.toContainText("Nội dung paragraph");
    await expect(page.getByRole("navigation", { name: "Mục lục tài liệu" })).toContainText("Nội dung heading");
    await expect(page.locator('[data-span-block-id="heading"]')).toHaveCount(1);
    await expect(page.locator('[data-block-id="heading"]')).toHaveCount(0);
    await types.getByRole("checkbox", { name: "Tiêu đề mục (1)", exact: true }).uncheck();
    await expect(page.getByRole("navigation", { name: "Mục lục tài liệu" })).not.toContainText("Nội dung heading");
    await expect(page.getByRole("status").filter({ hasText: "chưa có span" })).toBeVisible();
    await page.getByRole("button", { name: "Ẩn tất cả", exact: true }).click();
    await expect(page.locator("[data-block-id], [data-span-block-id]")).toHaveCount(0);
    await expect(page.getByRole("region", { name: "Nội dung trang 1", exact: true })).toContainText("Không có block phù hợp");
    await page.getByRole("button", { name: "Hiện tất cả", exact: true }).click();
    await expect(page.locator("[data-span-block-id]")).toHaveCount(2);
    await page.getByText(/Bộ lọc loại block ·/).click();
    await page.setViewportSize({ width: 600, height: 1000 });
    await aligned(page, "paragraph", image, true);
    await page.screenshot({ path: testInfo.outputPath("span-debug.png"), fullPage: true });
    await openOutline(page);
    await debug.uncheck();
    await expect(page.locator("[data-span-block-id]")).toHaveCount(0);
    await expect(page.locator("[data-block-id]")).toHaveCount(2);
  });
}

test("PDF native rotations and CropBox align at zoom/resize/DPR; blocks follow scroll", async ({ browser }, testInfo) => {
  const context = await browser.newContext({ viewport: { width: 1500, height: 1000 }, deviceScaleFactor: 2 });
  const page = await context.newPage();
  const blocks = geometry.pdf.map((box, i) => block(`pdf-${i + 1}`, i + 1, box));
  blocks.push({ ...block("no-box", 2, null), block_type: "heading", reading_order: 1 });
  await open(page, "geometry.pdf", blocks, 4);
  await page.getByRole("navigation", { name: "Mục lục tài liệu" })
    .getByRole("button", { name: /Nội dung no-box/ }).click();
  await expect.poll(() => page.locator('[data-page-number="2"]').evaluate(element => {
    const container = element.closest("[data-pdf-scroll]")!;
    return Math.abs(element.getBoundingClientRect().top - container.getBoundingClientRect().top);
  })).toBeLessThan(300);
  await page.getByRole("button", { name: "Đóng chi tiết block" }).click();
  for (let i = 1; i <= 4; i++) {
    await page.locator(`[data-page-number="${i}"]`).evaluate(element => element.scrollIntoView({ block: "start", behavior: "instant" }));
    await pageBlocks(page, i);
    await aligned(page, `pdf-${i}`);
    await page.getByRole("button", { name: "Phóng to", exact: true }).click();
    await aligned(page, `pdf-${i}`);
    await page.getByRole("button", { name: "Vừa chiều rộng", exact: true }).click();
  }
  await page.getByRole("button", { name: "Phóng to", exact: true }).click();
  await aligned(page, "pdf-4");
  await page.getByRole("button", { name: "Thu nhỏ", exact: true }).click();
  await aligned(page, "pdf-4");
  await page.getByRole("button", { name: "Vừa chiều rộng", exact: true }).click();
  await page.setViewportSize({ width: 900, height: 900 });
  await page.locator('[data-page-number="2"]').evaluate(element => element.scrollIntoView({ block: "start", behavior: "instant" }));
  await aligned(page, "pdf-2");
  await openOutline(page);
  const list = page.getByRole("region", { name: "Nội dung trang 2", exact: true });
  await list.getByRole("button", { name: /Nội dung no-box/ }).click();
  await openAiPanel(page);
  await openSelected(page);
  await expect(page.getByRole("region", { name: "Lý do cần kiểm tra" })).toContainText("Chưa có tọa độ");
  await expect(page.locator('[data-block-id="no-box"]')).toHaveCount(0);
  await page.setViewportSize({ width: 1500, height: 1000 });
  await page.locator('[data-page-number="3"]').evaluate(element => element.scrollIntoView({ block: "start", behavior: "instant" }));
  await pageBlocks(page, 3);
  await page.screenshot({ path: testInfo.outputPath("pdf-viewer.png"), fullPage: true });
  await context.close();
});

for (const [file, box] of Object.entries(geometry.images)) {
  test(`image ${file}: overlay follows displayed pixels and review stays readable`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width: 1500, height: 1000 });
    await open(page, file, [block("image", 1, box), { ...block("missing", 1, null), reading_order: 1 },
      block("invalid", 1, [0.8, 0.2, 0.1, 0.5])]);
    await aligned(page, "image", true);
    await page.locator('[data-block-id="image"]').click();
    await openSelected(page);
    await expect(page.getByRole("button", { name: "Sao chép nội dung" })).toBeVisible();
    await page.getByRole("button", { name: "Vùng block", exact: true }).click();
    await expect(page.getByRole("button", { name: "Vùng block", exact: true })).toHaveAttribute("aria-pressed", "false");
    await page.setViewportSize({ width: 390, height: 844 });
    await aligned(page, "image", true);
    await openOutline(page);
    await (await pageBlocks(page, 1)).getByRole("button", { name: /Nội dung missing/ }).click();
    await openAiPanel(page);
    await openSelected(page);
    await expect(page.getByRole("region", { name: "Lý do cần kiểm tra" })).toContainText("Chưa có tọa độ");
    await expect(page.locator('[data-block-id="missing"], [data-block-id="invalid"]')).toHaveCount(0);
    await page.screenshot({ path: testInfo.outputPath("image-viewer-mobile.png"), fullPage: true });
  });
}

test("PDF overlays unmount away from viewport and outline still navigates to unloaded regions", async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 1100 });
  const blocks = geometry.pdf.map((bbox, index) => ({ ...block(`lazy-${index + 1}`, index + 1, bbox),
    block_type: index === 3 ? "heading" : "paragraph",
    spans: [{ reading_order: 0, span_type: "text", text: "Span", bbox, coordinate_system: "normalized_0_1" as const }] }));
  await open(page, "geometry.pdf", blocks, 4);
  await aligned(page, "lazy-1");
  await expect(page.locator('[data-block-id="lazy-4"]')).toHaveCount(0);
  await page.getByText("Hiển thị vùng nội dung", { exact: true }).click();
  await page.getByText("Hiển thị nâng cao", { exact: true }).click();
  await page.getByRole("checkbox", { name: "Span (debug)", exact: true }).check();
  await expect(page.locator('[data-span-block-id="lazy-4"]')).toHaveCount(0);
  await page.getByRole("navigation", { name: "Mục lục tài liệu" }).getByRole("button", { name: /Nội dung lazy-4/ }).click();
  await expect(page.locator('[data-block-id="lazy-4"]')).toBeInViewport();
  await aligned(page, "lazy-4", false, true);
  // A reader scrolls by wheel, which releases the outline's pending target page.
  await page.locator("[data-pdf-scroll]").dispatchEvent("wheel");
  await page.locator('[data-page-number="1"]').evaluate(element => element.scrollIntoView({ block: "start", behavior: "instant" }));
  await expect(page.getByRole("region", { name: "Nội dung trang 1", exact: true })).toBeVisible();
  await expect(page.locator('[data-block-id="lazy-4"], [data-span-block-id="lazy-4"]')).toHaveCount(0);
  await expect(page.locator('[data-block-id="lazy-1"]')).toBeVisible();
});
