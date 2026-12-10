"use client";

import { formatBlockType } from "@/components/reader/block-types";
import { hasGeometry } from "@/components/reader/block-region";
import type { DocumentPreviewBlock } from "@/types/documents";

export function OverlayControls({ blocks, hiddenTypes, showSpans, onHiddenTypesChange, onShowSpansChange }: {
  blocks: DocumentPreviewBlock[];
  hiddenTypes: Set<string>;
  showSpans: boolean;
  onHiddenTypesChange: (types: Set<string>) => void;
  onShowSpansChange: (show: boolean) => void;
}) {
  const counts = new Map<string, number>();
  for (const block of blocks) counts.set(block.block_type, (counts.get(block.block_type) ?? 0) + 1);
  const types = [...counts.keys()].sort((a, b) => formatBlockType(a).localeCompare(formatBlockType(b), "vi"));
  const visible = blocks.filter((block) => !hiddenTypes.has(block.block_type));
  const spans = visible.flatMap((block) => block.spans ?? []);
  const valid = spans.filter(hasGeometry).length;
  return (
    <section aria-label="Tùy chọn vùng nội dung" className="mb-3 border-b border-border bg-background px-3 py-2 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <details>
          <summary className="cursor-pointer font-medium">Bộ lọc loại block · {visible.length}/{blocks.length} trong tài liệu</summary>
          <fieldset className="mt-3 flex max-w-xl flex-wrap gap-x-4 gap-y-3" aria-label="Loại block hiển thị">
            {types.map((type) => (
              <label key={type} className="inline-flex items-center gap-2">
                <input type="checkbox" checked={!hiddenTypes.has(type)} onChange={() => {
                  const next = new Set(hiddenTypes);
                  if (next.has(type)) next.delete(type); else next.add(type);
                  onHiddenTypesChange(next);
                }} />
                {formatBlockType(type)} ({counts.get(type)})
              </label>
            ))}
          </fieldset>
          <div className="mt-3 flex gap-3">
            <button type="button" onClick={() => onHiddenTypesChange(new Set())} className="text-primary underline">Hiện tất cả</button>
            <button type="button" onClick={() => onHiddenTypesChange(new Set(types))} className="text-primary underline">Ẩn tất cả</button>
          </div>
          <p className="mt-2 text-xs text-muted-foreground">Bộ lọc áp dụng cho vùng trên trang, danh sách block và mục lục.</p>
        </details>
        <details>
          <summary className="cursor-pointer text-muted-foreground">Hiển thị nâng cao</summary>
          <label className="mt-3 inline-flex items-center gap-2 whitespace-nowrap">
          <input type="checkbox" checked={showSpans} onChange={(event) => onShowSpansChange(event.target.checked)} />
          Span (debug)
          </label>
        </details>
      </div>
      {showSpans && <p className="mt-3 text-xs text-muted-foreground" role="status">
        {spans.length ? `${valid}/${spans.length} span có tọa độ hợp lệ trong các block đang hiển thị. Vùng màu cam là span; chọn để xem block chứa nó.`
          : "Các block đang hiển thị chưa có span."}
        {spans.length > valid && " Span thiếu hoặc sai tọa độ chỉ có nội dung trong chi tiết block."}
      </p>}
    </section>
  );
}
