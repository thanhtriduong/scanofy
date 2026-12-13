"use client";

import { useState } from "react";
import { BlockRegion, SpanRegions } from "@/components/reader/block-region";
import type { DocumentPreviewBlock } from "@/types/documents";

export function ImageDocumentViewer({ fileUrl, filename, blocks, selectedBlockId,
  showGeometry, showSpans, onSelectBlock, onToggleGeometry }: {
  fileUrl: string;
  filename: string;
  blocks: DocumentPreviewBlock[];
  selectedBlockId: string | null;
  showGeometry: boolean;
  showSpans: boolean;
  onSelectBlock: (id: string, extend?: boolean) => void;
  onToggleGeometry: () => void;
}) {
  const [loadedUrl, setLoadedUrl] = useState<string | null>(null);
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  return (
    <div className="overflow-auto rounded-lg border border-border bg-muted p-4 sm:p-8">
      <div className="mb-3 flex justify-end">
        <button type="button" aria-pressed={showGeometry} onClick={onToggleGeometry}
          className="scanofy-control border border-border bg-background px-3 py-2 text-sm">
          Vùng block
        </button>
      </div>
      {failedUrl === fileUrl && <p role="alert">Không thể tải ảnh gốc. Hãy thử mở file gốc.</p>}
      <div className="relative mx-auto w-fit max-w-full bg-white text-black [color-scheme:light] shadow-[var(--shadow-document)]" data-image-surface>
        {/* Original document images retain browser EXIF orientation, matching OCR rasterization. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={fileUrl} alt={`Bản gốc ${filename}`}
          className="block h-auto max-h-[calc(100vh-14rem)] w-auto max-w-full"
          onLoad={() => { setLoadedUrl(fileUrl); setFailedUrl(null); }}
          onError={() => { setFailedUrl(fileUrl); setLoadedUrl(null); }} />
        {loadedUrl === fileUrl && blocks.filter((block) => block.page_number === 1).map((block) => (
          <BlockRegion key={block.id} block={block} selected={block.id === selectedBlockId}
            showGeometry={showGeometry} onSelect={(extend) => onSelectBlock(block.id, extend)} />
        ))}
        {loadedUrl === fileUrl && showSpans && <SpanRegions blocks={blocks.filter((block) => block.page_number === 1)}
          selectedBlockId={selectedBlockId} onSelectBlock={onSelectBlock} />}
      </div>
    </div>
  );
}
