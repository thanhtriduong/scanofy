"use client";

import { useMemo, useSyncExternalStore } from "react";
import { BookOpen, GripVertical, ListTree } from "lucide-react";

import "./reader-workspace.css";
import { DocumentTreePanel } from "@/components/reader/document-tree-panel";
import { formatBlockType } from "@/components/reader/block-types";
import { hasGeometry } from "@/components/reader/block-region";
import { formatEngine } from "@/components/reader/selected-block-card";
import { blockVersion } from "@/components/reader/canvas-model";
import type { DocumentPreviewBlock, DocumentPreviewResponse, DocumentTree, TreeNodeDetail } from "@/types/documents";

type Props = {
  preview: DocumentPreviewResponse;
  onRefreshPreview: () => Promise<void>;
  onNavigateTree: (detail: TreeNodeDetail, blockId?: string) => void;
  onTree: (tree: DocumentTree | null) => void;
  scopeNodeId: string | null;
  resultCounts: Record<string, number>;
  pageNumber: number;
  blocks: DocumentPreviewBlock[];
  selectedBlock: DocumentPreviewBlock | null;
  sourceEngine: string | null;
  onNavigate: (block: DocumentPreviewBlock) => void;
};

const PAGE_BLOCKS_KEY = "scanofy.workspace.pageBlocksOpen";

const listeners = new Set<() => void>();
function subscribeListPreference(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; }
function readListPreference() { return window.localStorage.getItem(PAGE_BLOCKS_KEY); }
function saveListPreference(open: boolean) { window.localStorage.setItem(PAGE_BLOCKS_KEY, open ? "1" : "0"); listeners.forEach(listener => listener()); }

/** Left column: the document's structure. Picking here sets the AI scope; it never calls AI. */
export function DocumentExplorer({ preview, onRefreshPreview, onNavigateTree, onTree, scopeNodeId, resultCounts, pageNumber, blocks, selectedBlock, sourceEngine, onNavigate }: Props) {
  const outline = useMemo(() => blocks.filter((block) => ["doc_title", "paragraph_title", "title", "heading"].includes(block.block_type)), [blocks]);
  const original = useMemo(() => new Map(preview.blocks.map((block) => [block.id, block])), [preview.blocks]);
  const pageBlocks = blocks.filter((block) => block.page_number === pageNumber)
    .sort((a, b) => (a.reading_order ?? Number.MAX_SAFE_INTEGER) - (b.reading_order ?? Number.MAX_SAFE_INTEGER));
  // The page itself shows these blocks; once the tree exists it is the navigation, so the list starts folded.
  const saved = useSyncExternalStore(subscribeListPreference, readListPreference, () => null);
  const listOpen = saved === null ? null : saved === "1";
  return <DocumentTreePanel preview={preview} selectedBlockId={selectedBlock?.id ?? null} onNavigate={onNavigateTree}
    onRefreshPreview={onRefreshPreview} onTree={onTree} scopeNodeId={scopeNodeId} resultCounts={resultCounts}>
    {(treeReady) => <>
      <details className="ws-page-blocks" open={listOpen ?? !treeReady}
        onToggle={event => { const open = event.currentTarget.open; if (open !== (listOpen ?? !treeReady)) saveListPreference(open); }}>
        <summary>Đoạn trên trang {pageNumber} · {pageBlocks.length}</summary>
        <section aria-label={`Nội dung trang ${pageNumber}`} className="reader-page-blocks space-y-1">
          {pageBlocks.map((block) => {
            const source = original.get(block.id);
            return <div key={block.id} className="ws-block-row" draggable={!!source}
              onDragStart={event => {
                if (!source) return;
                event.dataTransfer.setData("application/x-scanofy-block", block.id);
                event.dataTransfer.setData("application/x-scanofy-canvas", JSON.stringify({ kind: "block", id: source.id, version: blockVersion(source) }));
                event.dataTransfer.effectAllowed = "copy";
              }}>
              <GripVertical className="ws-grip" size={14} aria-hidden="true" />
              <button type="button" onClick={() => onNavigate(block)} aria-pressed={selectedBlock?.id === block.id}
                className={`reader-block-row w-full rounded-sm border-l-2 px-3 py-2 text-left text-sm hover:bg-surface ${selectedBlock?.id === block.id ? "border-primary bg-info-soft" : "border-transparent"}`}>
                <span className="line-clamp-3 whitespace-pre-wrap">{block.text || "Block không chứa văn bản"}</span>
                <span className="mt-1 block text-xs text-muted-foreground">{formatBlockType(block.block_type)}{!hasGeometry(block) ? " · Chưa có vị trí trên trang" : ""}</span>
                {(block.needs_review || !!block.review_reasons?.length) && <span className="mt-1 block text-xs text-warning">Cần kiểm tra</span>}
              </button>
            </div>;
          })}
          {!pageBlocks.length && <p className="text-sm text-muted-foreground">Không có block phù hợp trên trang này.</p>}
        </section>
      </details>
      {!treeReady && <OutlinePanel outline={outline} blocks={blocks} sourceEngine={sourceEngine} onNavigate={onNavigate} />}
    </>}
  </DocumentTreePanel>;
}

function OutlinePanel({
  outline,
  blocks,
  sourceEngine,
  onNavigate,
}: {
  outline: DocumentPreviewBlock[];
  blocks: DocumentPreviewBlock[];
  sourceEngine: string | null;
  onNavigate: (block: DocumentPreviewBlock) => void;
}) {
  const pagesWithContent = new Set(blocks.map((block) => block.page_number)).size;
  const geometryCount = blocks.filter(
    hasGeometry,
  ).length;

  return (
    <>
      <div className="border-b border-border p-4">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <ListTree className="h-4 w-4 text-primary" aria-hidden="true" />
          Mục lục tài liệu
        </div>
        <p className="mt-1 text-xs text-muted-foreground">
          Chọn một mục để mở đúng trang và nguồn.
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          Nguồn trích xuất: {formatEngine(sourceEngine)}
        </p>
      </div>

      <nav aria-label="Mục lục tài liệu" className="p-3">
        {outline.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <BookOpen className="mx-auto h-6 w-6 text-muted-foreground" aria-hidden="true" />
            <p className="mt-3 text-sm font-medium">Không tìm thấy tiêu đề</p>
            <p className="mt-1 text-xs leading-5 text-muted-foreground">
              {sourceEngine === "paddleocr"
                ? "Kết quả OCR hiện gồm các dòng văn bản, chưa có phân loại tiêu đề để tạo mục lục."
                : "Dữ liệu trích xuất chưa có tiêu đề để tạo mục lục."}
            </p>
          </div>
        ) : (
          <div className="space-y-1">
            {outline.map((block) => (
              <button
                key={block.id}
                type="button"
                onClick={() => onNavigate(block)}
                className={`w-full rounded-md px-3 py-2.5 text-left transition-colors hover:bg-surface ${
                  block.block_type === "doc_title" ? "font-semibold" : "pl-6 font-medium"
                }`}
              >
                <span className="line-clamp-2 text-sm leading-5 text-foreground">
                  {block.text || "Tiêu đề không có nội dung"}
                </span>
                <span className="mt-1 block text-xs font-normal text-muted-foreground">
                  Trang {block.page_number}
                </span>
              </button>
            ))}
          </div>
        )}

        <details className="mt-4 rounded-lg border border-border bg-surface">
          <summary className="cursor-pointer px-3 py-3 text-sm font-medium">
            Kiểm tra dữ liệu trích xuất
          </summary>
          <dl className="grid grid-cols-2 gap-3 border-t border-border p-3 text-xs">
            <DebugMetric label="Trang có nội dung" value={pagesWithContent} />
            <DebugMetric label="Tổng block" value={blocks.length} />
            <DebugMetric label="Có geometry" value={geometryCount} />
            <DebugMetric label="Thiếu geometry" value={blocks.length - geometryCount} />
          </dl>
        </details>
      </nav>
    </>
  );
}

function DebugMetric({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-1 font-semibold text-foreground">{value}</dd>
    </div>
  );
}

