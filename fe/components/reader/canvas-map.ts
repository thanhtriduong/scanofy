import type { DocumentTree, DocumentTreeNode } from "@/types/documents";
import type { Placement } from "./canvas-model";

/** Map cards have a fixed size, so the layout and its connectors are exact without measuring. */
export const NODE_W = 260, NODE_H = 84, NOTE_W = 220;
const COL = 320, GAP = 14, CHAPTER_GAP = 56;
export const DEPTHS = [{ value: 1, label: "Chương" }, { value: 2, label: "Chương và mục" }, { value: 3, label: "Tất cả cấp" }] as const;
export const KIND_LABEL = ["Tài liệu", "Chương", "Mục", "Mục con"];

const limit = (depth: number) => depth >= 3 ? Infinity : depth;
// Box labels ("Tư liệu", "Học xong bài này") repeat in every lesson: the outline keeps them, the map shows only sections.
const sections = (tree: DocumentTree) => tree.nodes.filter((n) => n.node_type !== "block" && n.heading_basis !== "callout");
export function childrenOf(tree: DocumentTree, id: string) {
  return sections(tree).filter((n) => n.parent_id === id).sort((a, b) => a.order_index - b.order_index);
}
export function ancestorsOf(tree: DocumentTree, id: string) {
  const byId = new Map(tree.nodes.map((n) => [n.id, n]));
  const out: string[] = [];
  for (let n = byId.get(id); n?.parent_id; n = byId.get(n.parent_id)) out.push(n.parent_id);
  return out;
}

/** Sections the map shows at this depth, in reading order (root first). */
export function mapSections(tree: DocumentTree, depth: number): DocumentTreeNode[] {
  const root = tree.nodes.find((n) => n.id === tree.root_id);
  if (!root) return [];
  const out: DocumentTreeNode[] = [];
  const walk = (n: DocumentTreeNode) => { out.push(n); if (n.level < limit(depth)) childrenOf(tree, n.id).forEach(walk); };
  walk(root);
  return out;
}

/** Hidden because a section above it is folded. */
export function folded(tree: DocumentTree | null, id: string, collapsed: string[]) {
  return !!tree && collapsed.length > 0 && ancestorsOf(tree, id).some((a) => collapsed.includes(a));
}

/**
 * Left-to-right tree: each section is centred on its visible children; chapters get extra space.
 * Cards the reader moved keep their place unless `all` is set. The root stays where it already is.
 */
export function layoutMap(tree: DocumentTree, depth: number, collapsed: string[], items: Placement[], all = false): Placement[] {
  const shown = new Set(mapSections(tree, depth).filter((n) => !folded(tree, n.id, collapsed)).map((n) => n.id));
  const target = new Map<string, { x: number; y: number }>();
  const place = (n: DocumentTreeNode, top: number): number => {
    const kids = collapsed.includes(n.id) ? [] : childrenOf(tree, n.id).filter((k) => shown.has(k.id));
    let span = 0;
    if (kids.length) {
      let y = top;
      kids.forEach((k, i) => { if (i) y += n.level === 0 ? CHAPTER_GAP : GAP; y += place(k, y); });
      span = y - top;
    }
    target.set(n.id, { x: n.level * COL, y: kids.length ? top + Math.max(0, (span - NODE_H) / 2) : top });
    return Math.max(NODE_H, span);
  };
  const root = tree.nodes.find((n) => n.id === tree.root_id);
  if (!root) return items;
  place(root, 0);
  // Keep the map where the reader left it: anchor on the root's current position.
  const rootNow = items.find((p) => p.ref.kind === "node" && p.ref.id === root.id);
  const origin = target.get(root.id)!;
  const dx = rootNow ? rootNow.x - origin.x : 0, dy = rootNow ? rootNow.y - origin.y : 0;
  return items.map((p) => {
    if (p.ref.kind !== "node" || !target.has(p.ref.id) || (p.moved && !all)) return p;
    const t = target.get(p.ref.id)!;
    return { ...p, x: t.x + dx, y: t.y + dy, moved: false };
  });
}

/** Estimated note height for connectors; the card itself grows with its text. */
export function noteHeight(text: string) {
  const lines = text.split("\n").reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / 26)), 0);
  return 28 + Math.max(2, lines) * 21;
}
