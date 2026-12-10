"use client";

import { useState } from "react";
import { formatBlockType } from "@/components/reader/block-types";
import type { DocumentPreviewBlock } from "@/types/documents";
import { ApiError } from "@/lib/api";

export type SaveCorrection = (block: DocumentPreviewBlock, text: string | null, type: string | null) => Promise<void>;

const types = ["title", "heading", "paragraph", "list", "table", "image", "equation", "caption", "header", "footer", "page_number", "footnote", "reference", "unknown"];

export function BlockEditor({ block, onSave }: { block: DocumentPreviewBlock; onSave: SaveCorrection }) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(block.text ?? "");
  const [type, setType] = useState(block.block_type);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const rawText = block.original_text === undefined ? block.text : block.original_text;
  const rawType = block.original_block_type ?? block.block_type;
  const corrected = block.corrected_text != null || block.corrected_block_type != null;

  async function save(reset = false) {
    setSaving(true); setError(null);
    try {
      await onSave(block, reset || text === (rawText ?? "") ? null : text, reset || type === rawType ? null : type);
      setEditing(false);
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 409
        ? "Kết quả hoặc bản sửa đã thay đổi. Hãy tải lại bản mới trước khi sửa tiếp."
        : reason instanceof Error ? reason.message : "Không thể lưu thay đổi.");
    } finally { setSaving(false); }
  }

  return <section className="mt-3 space-y-3" aria-label="Chỉnh sửa block">
    {corrected && <p role="status" className="text-xs text-primary">Đang hiển thị bản đã chỉnh sửa · phiên bản {block.correction_revision}</p>}
    {!editing ? <button type="button" onClick={() => { setText(block.text ?? ""); setType(block.block_type); setEditing(true); setError(null); }}
      className="scanofy-control w-full border border-border px-3 py-2 text-sm">Sửa nội dung và loại block</button> :
      <form onSubmit={(event) => { event.preventDefault(); void save(); }} className="space-y-3">
        <fieldset disabled={saving} className="space-y-3">
          <label className="block text-xs">Nội dung đã sửa
            <textarea value={text} onChange={(event) => setText(event.target.value)} maxLength={100000} rows={7}
              className="mt-1 block w-full rounded-lg border border-border bg-background p-2 text-sm" />
          </label>
          <label className="block text-xs">Loại block
            <select value={type} onChange={(event) => setType(event.target.value)} className="mt-1 block w-full rounded-lg border border-border bg-background p-2 text-sm">
              {!types.includes(rawType) && <option value={rawType}>{formatBlockType(rawType)}</option>}
              {types.map((value) => <option key={value} value={value}>{formatBlockType(value)}</option>)}
            </select>
          </label>
          <div className="flex gap-2">
            <button type="submit" className="scanofy-control bg-primary px-3 py-2 text-sm text-primary-foreground">{saving ? "Đang lưu…" : "Lưu thay đổi"}</button>
            <button type="button" onClick={() => setEditing(false)} className="scanofy-control border border-border px-3 py-2 text-sm">Hủy sửa</button>
          </div>
        </fieldset>
      </form>}
    {error && <div><p role="alert" className="text-sm text-danger">{error}</p>
      <button type="button" onClick={() => window.location.reload()} className="mt-2 text-xs text-primary underline">Tải lại bản mới</button></div>}
    {corrected && <>
      <details className="rounded-lg border border-border p-3 text-xs">
        <summary className="cursor-pointer">Bản OCR gốc · {formatBlockType(rawType)}</summary>
        <p className="mt-2 whitespace-pre-wrap">{rawText || "Không có văn bản gốc."}</p>
      </details>
      <button type="button" disabled={saving} onClick={() => void save(true)} className="text-xs text-primary underline disabled:opacity-50">Khôi phục OCR gốc</button>
    </>}
    <p className="text-xs text-muted-foreground">Thay đổi chỉ sửa nội dung và loại block. Vị trí và span vẫn thuộc bản OCR gốc.</p>
  </section>;
}
