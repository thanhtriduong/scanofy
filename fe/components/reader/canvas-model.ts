import type { DocumentPreviewBlock, DocumentPreviewResponse } from "@/types/documents";

export type CanvasRef = { kind: "block"; id: string; version: string } | { kind: "summary" | "learning"; id: string; nodeId: string };
export type Placement = { ref: CanvasRef; x: number; y: number; collapsed: boolean };
export type Board = { items: Placement[]; links: [string, string][] };
export type Camera = { x: number; y: number; zoom: number };
export const EMPTY_BOARD: Board = { items: [], links: [] };
export const INITIAL_CAMERA: Camera = { x: 40, y: 40, zoom: 1 };
export const refKey = (ref: CanvasRef) => `${ref.kind}:${ref.id}`;

// A compact change detector, not a security hash. Never persist source text.
function digest(value: string) {
  let hash = 2166136261;
  for (let i = 0; i < value.length; i++) hash = Math.imul(hash ^ value.charCodeAt(i), 16777619);
  return (hash >>> 0).toString(36);
}
export function blockVersion(block: DocumentPreviewBlock) {
  return digest(JSON.stringify([block.parse_run_id, block.source_fingerprint, block.correction_revision,
    block.page_number, block.text, block.corrected_text, block.block_type, block.corrected_block_type]));
}
export function previewVersion(preview: DocumentPreviewResponse) {
  return digest(JSON.stringify([preview.document.id, preview.parse_run_id, preview.blocks.map(b => [b.id, blockVersion(b)])]));
}
function finite(value: unknown): value is number { return typeof value === "number" && Number.isFinite(value) && Math.abs(value) <= 100000; }
export function restoreBoard(raw: string, snapshot: string): { board: Board; camera: Camera } {
  if(raw.length>100000)throw new Error("Bố cục quá lớn đã được bỏ qua.");
  const data = JSON.parse(raw);
  if (data.version !== 1 || data.snapshot !== snapshot || !Array.isArray(data.items) || data.items.length > 100
    || !Array.isArray(data.links) || data.links.length > 300) throw new Error("Bố cục cũ hoặc không hợp lệ đã được bỏ qua.");
  const keys = new Set<string>();
  for (const item of data.items) {
    const ref = item?.ref;
    if (!ref || typeof ref.id !== "string" || ref.id.length > 200 || !["block", "summary", "learning"].includes(ref.kind)
      || (ref.kind === "block" ? typeof ref.version !== "string" || ref.version.length>100 : typeof ref.nodeId !== "string" || ref.nodeId.length>200)
      || !finite(item.x) || !finite(item.y) || typeof item.collapsed !== "boolean" || keys.has(refKey(ref))) throw new Error("Bố cục không hợp lệ đã được bỏ qua.");
    keys.add(refKey(ref));
  }
  if (data.links.some((link: unknown) => !Array.isArray(link) || link.length !== 2 || link[0] === link[1] || !keys.has(link[0]) || !keys.has(link[1]))) throw new Error("Liên kết bố cục không hợp lệ.");
  const c = data.camera;
  const camera = c && finite(c.x) && finite(c.y) && typeof c.zoom === "number" && c.zoom >= .05 && c.zoom <= 1.8 ? c : INITIAL_CAMERA;
  // Reconstruct an allowlist: storage cannot smuggle raw content back into a save.
  return { board: { items: data.items.map((p: Placement) => ({ ref: p.ref.kind === "block" ? { kind: p.ref.kind, id: p.ref.id, version: p.ref.version } : { kind: p.ref.kind, id: p.ref.id, nodeId: p.ref.nodeId }, x: p.x, y: p.y, collapsed: p.collapsed })), links: data.links.map((l: [string,string]) => [l[0], l[1]]) }, camera };
}
