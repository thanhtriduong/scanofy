import type { DocumentPreviewBlock } from "@/types/documents";

// Coordinates already describe the oriented source page (including PDF CropBox).
// CSS percentages track the displayed surface; devicePixelRatio is raster-only.
export function hasGeometry(block: Pick<DocumentPreviewBlock, "bbox" | "coordinate_system">): boolean {
  const box = block.bbox;
  return block.coordinate_system === "normalized_0_1" && !!box &&
    box.length === 4 && box.every(Number.isFinite) &&
    0 <= box[0] && box[0] < box[2] && box[2] <= 1 &&
    0 <= box[1] && box[1] < box[3] && box[3] <= 1;
}

export function SpanRegions({ blocks, selectedBlockId, onSelectBlock }: {
  blocks: DocumentPreviewBlock[];
  selectedBlockId: string | null;
  onSelectBlock: (id: string) => void;
}) {
  return blocks.flatMap((block) => (block.spans ?? []).map((span, index) => {
    if (!hasGeometry(span)) return null;
    const [left, top, right, bottom] = span.bbox!;
    return (
      <button key={`${block.id}:${index}`} type="button" data-span-block-id={block.id} data-span-index={index}
        aria-label={`Chọn span ${index + 1} trên trang ${block.page_number}`}
        aria-pressed={selectedBlockId === block.id} onClick={() => onSelectBlock(block.id)}
        className={`absolute z-20 border border-warning bg-warning/10 hover:bg-warning/25 focus:z-30 ${selectedBlockId === block.id ? "outline outline-1 outline-warning" : ""}`}
        style={{ left: `${left * 100}%`, top: `${top * 100}%`,
          width: `${(right - left) * 100}%`, height: `${(bottom - top) * 100}%` }}>
        <span className="sr-only">{span.text || "Span không chứa văn bản"}</span>
      </button>
    );
  }));
}

export function BlockRegion({ block, selected, showGeometry, onSelect }: {
  block: DocumentPreviewBlock;
  selected: boolean;
  showGeometry: boolean;
  /** `extend` is true for Shift+click: add to a multi-block selection. */
  onSelect: (extend: boolean) => void;
}) {
  if (!hasGeometry(block)) return null;
  const [left, top, right, bottom] = block.bbox!;
  return (
    <button type="button" onClick={(event) => onSelect(event.shiftKey)} data-block-id={block.id}
      aria-label={`Chọn vùng nội dung trên trang ${block.page_number}`}
      aria-pressed={selected}
      className={`absolute transition-colors focus:z-20 ${selected
        ? "z-10 border-2 border-primary bg-primary/15"
        : showGeometry
          ? "border border-primary/30 bg-info-soft/20 hover:border-primary hover:bg-primary/10"
          : "border border-transparent bg-transparent hover:border-primary/60 hover:bg-primary/10"}`}
      style={{ left: `${left * 100}%`, top: `${top * 100}%`,
        width: `${(right - left) * 100}%`, height: `${(bottom - top) * 100}%` }}>
      <span className="sr-only">{block.text}</span>
    </button>
  );
}
