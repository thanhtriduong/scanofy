import type { DocumentPreviewBlock, DocumentPreviewResponse } from "@/types/documents";

export const NOTE_COLORS = ["yellow", "green", "blue", "pink"] as const;
export type NoteColor = typeof NOTE_COLORS[number];
export type CanvasRef = { kind: "block"; id: string; version: string } | { kind: "summary" | "learning"; id: string; nodeId: string }
  /** A tree section placed by "Dựng sơ đồ từ cây"; its title is always read from the current tree. */
  | { kind: "node"; id: string }
  /** The reader's own words: the only text a layout stores. */
  | { kind: "note"; id: string; text: string; color: NoteColor };
/** `moved` marks a map card the reader dragged, so rebuilding the map keeps it where they put it. */
export type Placement = { ref: CanvasRef; x: number; y: number; collapsed: boolean; moved?: boolean };
/** The map's own settings: the tree it was built from, how deep, and which sections are folded. */
export type MapState = { tree: string; depth: number; collapsed: string[] };
export type Board = { items: Placement[]; links: [string, string][]; labels?: Record<string, string>; map?: MapState };
export const MAX_ITEMS = 300;
export const NOTE_MAX = 2000;
export const LABEL_MAX = 40;
export const linkKey = (a: string, b: string) => `${a}>${b}`;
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
  if (data.version !== 1 || data.snapshot !== snapshot || !Array.isArray(data.items) || data.items.length > MAX_ITEMS
    || !Array.isArray(data.links) || data.links.length > 300) throw new Error("Bố cục cũ hoặc không hợp lệ đã được bỏ qua.");
  const keys = new Set<string>();
  for (const item of data.items) {
    const ref = item?.ref;
    const valid = ref && typeof ref.id === "string" && ref.id.length <= 200 && (
      ref.kind === "block" ? typeof ref.version === "string" && ref.version.length <= 100
      : ref.kind === "summary" || ref.kind === "learning" ? typeof ref.nodeId === "string" && ref.nodeId.length <= 200
      : ref.kind === "node" ? true
      : ref.kind === "note" ? typeof ref.text === "string" && ref.text.length <= NOTE_MAX && NOTE_COLORS.includes(ref.color)
      : false);
    if (!valid || !finite(item.x) || !finite(item.y) || typeof item.collapsed !== "boolean" || (item.moved !== undefined && typeof item.moved !== "boolean")
      || keys.has(refKey(ref))) throw new Error("Bố cục không hợp lệ đã được bỏ qua.");
    keys.add(refKey(ref));
  }
  if (data.links.some((link: unknown) => !Array.isArray(link) || link.length !== 2 || link[0] === link[1] || !keys.has(link[0]) || !keys.has(link[1]))) throw new Error("Liên kết bố cục không hợp lệ.");
  const labels: Record<string, string> = {};
  if (data.labels !== undefined) {
    if (typeof data.labels !== "object" || data.labels === null || Array.isArray(data.labels)) throw new Error("Nhãn liên kết không hợp lệ.");
    for (const [key, value] of Object.entries(data.labels))
      if (typeof value === "string" && value.length <= LABEL_MAX && data.links.some((l: [string, string]) => linkKey(l[0], l[1]) === key)) labels[key] = value;
  }
  const m = data.map;
  const map: MapState | undefined = m && typeof m.tree === "string" && m.tree.length <= 200 && [1, 2, 3].includes(m.depth)
    && Array.isArray(m.collapsed) && m.collapsed.length <= MAX_ITEMS && m.collapsed.every((id: unknown) => typeof id === "string" && id.length <= 200)
    ? { tree: m.tree, depth: m.depth, collapsed: [...m.collapsed] } : undefined;
  const c = data.camera;
  const camera = c && finite(c.x) && finite(c.y) && typeof c.zoom === "number" && c.zoom >= .05 && c.zoom <= 1.8 ? c : INITIAL_CAMERA;
  // Reconstruct an allowlist: storage cannot smuggle raw content back into a save.
  const copy = (r: CanvasRef): CanvasRef => r.kind === "block" ? { kind: r.kind, id: r.id, version: r.version }
    : r.kind === "node" ? { kind: r.kind, id: r.id }
    : r.kind === "note" ? { kind: r.kind, id: r.id, text: r.text, color: r.color }
    : { kind: r.kind, id: r.id, nodeId: r.nodeId };
  return { board: { items: data.items.map((p: Placement) => ({ ref: copy(p.ref), x: p.x, y: p.y, collapsed: p.collapsed, ...(p.moved ? { moved: true } : {}) })),
    links: data.links.map((l: [string,string]) => [l[0], l[1]]), labels, ...(map ? { map } : {}) }, camera };
}
