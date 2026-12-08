import { test, expect } from "@playwright/test";
import path from "node:path";

test("upload keeps pending controls disabled, shows API failure, then retries and navigates", async ({ page }) => {
  let attempts = 0;
  let release: () => void = () => {};
  await page.route("**/api/backend/**", async route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/engines")) return route.fulfill({ json: ["paddleocr", "vintern"].map(name => ({
      name, role: "OCR", input_types: ["png"], available: true, unavailable_reason: null })) });
    if (url.pathname.endsWith("/upload")) {
      attempts++;
      const body = route.request().postDataBuffer()!.toString();
      expect(body).toContain('name="file"; filename="geometry.png"');
      expect(body).toMatch(/name="engine"\r\n\r\npaddleocr/);
      expect(body).toMatch(/name="content_hint"\r\n\r\nprinted/);
      expect(body).toMatch(/name="fallback_engine"\r\n\r\nvintern/);
      if (attempts === 1) {
        await new Promise<void>(resolve => { release = resolve; });
        return route.fulfill({ status: 413, json: { detail: "File vượt giới hạn thử nghiệm" } });
      }
      return route.fulfill({ json: { document: { id: "uploaded" }, job: { id: "job" } } });
    }
    if (url.pathname.endsWith("/preview")) return route.fulfill({ json: {
      document: { id: "uploaded", filename: "geometry.png", file_type: "png", status: "parsed", router_decision: null },
      pages: [{ page_number: 1 }], blocks: [], source_engine: "paddleocr",
    } });
    if (url.pathname.endsWith("/file")) return route.fulfill({ path: path.join(__dirname, "fixtures", "geometry.png"), contentType: "image/png" });
    return route.fulfill({ json: [] });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Tải tài liệu lên", exact: true }).click();
  await expect(page.getByRole("button", { name: "Tải lên", exact: true })).toBeDisabled();
  await page.locator("#document-upload").setInputFiles(path.join(__dirname, "fixtures", "geometry.png"));
  await page.getByRole("combobox", { name: "Engine xử lý", exact: true }).selectOption("paddleocr");
  await page.getByRole("combobox", { name: "Nội dung tài liệu", exact: true }).selectOption("printed");
  await page.getByRole("combobox", { name: "Engine dự phòng khi xử lý lỗi", exact: true }).selectOption("vintern");
  await page.getByRole("button", { name: "Tải lên", exact: true }).click();
  await expect(page.getByRole("button", { name: "Đang tải lên", exact: true })).toBeDisabled();
  await expect(page.locator("#document-upload")).toBeDisabled();
  await expect(page.getByRole("combobox", { name: "Engine xử lý", exact: true })).toBeDisabled();
  await expect.poll(() => attempts).toBe(1);
  release();
  await expect(page.getByRole("alert").filter({ hasText: "File vượt giới hạn" })).toContainText("File vượt giới hạn");
  await expect(page.getByRole("button", { name: "Tải lên", exact: true })).toBeEnabled();
  await expect(page.locator("#document-upload")).toBeEnabled();
  await page.getByRole("button", { name: "Tải lên", exact: true }).click();
  await expect(page).toHaveURL(/\/documents\/uploaded$/);
  await expect(page.getByAltText("Bản gốc geometry.png", { exact: true })).toBeVisible();
  expect(attempts).toBe(2);
});
