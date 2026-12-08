import { test, expect } from "@playwright/test";
import { ApiError, saveBlockCorrection, uploadDocument, deleteDocument } from "../lib/api";

test("API client preserves PATCH conflict status, validation messages and 204", async () => {
  const original = globalThis.fetch;
  const payload = { block_id: "block", parse_run_id: "run", source_fingerprint: "a".repeat(64),
    expected_revision: 2, corrected_text: "Có dấu\nViệt Nam", corrected_block_type: "heading" };
  try {
    globalThis.fetch = async (url, init) => {
      expect(url).toBe("/api/backend/documents/doc/block-corrections");
      expect(init?.method).toBe("PATCH");
      expect(JSON.parse(init?.body as string)).toEqual(payload);
      return Response.json({ detail: "Correction changed" }, { status: 409 });
    };
    await expect(saveBlockCorrection("doc", payload)).rejects.toMatchObject({ status: 409, message: "Correction changed" });
    globalThis.fetch = async () => Response.json({ detail: [{ msg: "Unknown block type" }] }, { status: 422 });
    await expect(saveBlockCorrection("doc", payload)).rejects.toBeInstanceOf(ApiError);
    await expect(saveBlockCorrection("doc", payload)).rejects.toThrow("Unknown block type");
    globalThis.fetch = async (url, init) => {
      expect(url).toBe("/api/backend/documents/doc");
      expect(init?.method).toBe("DELETE");
      return new Response(null, { status: 204 });
    };
    await expect(deleteDocument("doc")).resolves.toBeUndefined();
  } finally { globalThis.fetch = original; }
});

test("upload client sends original bytes and processing options as multipart", async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async (url, init) => {
      expect(url).toBe("/api/backend/documents/upload");
      expect(init?.method).toBe("POST");
      expect(new Headers(init?.headers).has("content-type")).toBe(false);
      const form = init?.body as FormData;
      expect(await (form.get("file") as File).text()).toBe("source bytes");
      expect(form.get("engine")).toBe("paddleocr");
      expect(form.get("content_hint")).toBe("printed");
      expect(form.get("fallback_engine")).toBe("vintern");
      return Response.json({ document: { id: "uploaded" }, job: { id: "job" } });
    };
    const result = await uploadDocument(new File(["source bytes"], "source.png", { type: "image/png" }),
      { engine: "paddleocr", content_hint: "printed", fallback_engine: "vintern" });
    expect(result.document.id).toBe("uploaded");
  } finally { globalThis.fetch = original; }
});
