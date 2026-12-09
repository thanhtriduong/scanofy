"use client";

import { useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  Check,
  Clipboard,
  FileSearch,
  Languages,
  ListTree,
  MessageCircleQuestion,
  Sparkles,
  X,
} from "lucide-react";

import { BlockEditor, type SaveCorrection } from "@/components/reader/block-editor";
import { DocumentTreePanel } from "@/components/reader/document-tree-panel";
import { formatBlockType } from "@/components/reader/block-types";
import { hasGeometry } from "@/components/reader/block-region";
import type { DocumentPreviewBlock, DocumentPreviewResponse, TreeNodeDetail } from "@/types/documents";

type DocumentContextPanelProps = {
  preview: DocumentPreviewResponse;
  onRefreshPreview: () => Promise<void>;
  onNavigateTree: (detail: TreeNodeDetail, blockId?: string) => void;
  onSaveCorrection: SaveCorrection;
  pageNumber: number;
  blocks: DocumentPreviewBlock[];
  selectedBlock: DocumentPreviewBlock | null;
  sourceEngine: string | null;
  onNavigate: (block: DocumentPreviewBlock) => void;
  onClearSelection: () => void;
};

export function DocumentContextPanel({
  preview,
  onRefreshPreview,
  onNavigateTree,
  onSaveCorrection,
  pageNumber,
  blocks,
  selectedBlock,
  sourceEngine,
  onNavigate,
  onClearSelection,
}: DocumentContextPanelProps) {
  const outline = useMemo(
    () =>
      blocks.filter((block) =>
        ["doc_title", "paragraph_title", "title", "heading"].includes(block.block_type),
      ),
    [blocks],
  );

  return (
    <aside className="border-t border-border bg-background xl:border-l xl:border-t-0">
      <DocumentTreePanel preview={preview} selectedBlockId={selectedBlock?.id ?? null}
        onNavigate={onNavigateTree} onRefreshPreview={onRefreshPreview}>
        {(treeReady) => <>
      <section aria-label={`Nội dung trang ${pageNumber}`} className="border-b border-border p-3">
        <h2 className="mb-2 text-sm font-semibold">Nội dung trang {pageNumber}</h2>
        <div className="max-h-72 space-y-2 overflow-y-auto">
          {blocks.filter((block) => block.page_number === pageNumber)
            .sort((a, b) => (a.reading_order ?? Number.MAX_SAFE_INTEGER) - (b.reading_order ?? Number.MAX_SAFE_INTEGER))
            .map((block) => (
              <button key={block.id} type="button" onClick={() => onNavigate(block)}
                aria-pressed={selectedBlock?.id === block.id}
                className={`w-full rounded-lg border px-3 py-2 text-left text-sm hover:bg-surface ${selectedBlock?.id === block.id ? "border-primary bg-info-soft" : "border-border"}`}>
                <span className="line-clamp-3 whitespace-pre-wrap">{block.text || "Block không chứa văn bản"}</span>
                <span className="mt-1 block text-xs text-muted-foreground">{formatBlockType(block.block_type)}{!hasGeometry(block) ? " · Chưa có vị trí trên trang" : ""}</span>
                {(block.needs_review || !!block.review_reasons?.length) && <span className="mt-1 block text-xs text-amber-700">Cần kiểm tra</span>}
              </button>
            ))}
          {!blocks.some((block) => block.page_number === pageNumber) && <p className="text-sm text-muted-foreground">Không có block phù hợp trên trang này.</p>}
        </div>
      </section>
      {selectedBlock ? (
        <SelectedBlockPanel
          key={`${selectedBlock.id}:${selectedBlock.correction_revision ?? 0}`}
          onSaveCorrection={onSaveCorrection}
          block={selectedBlock}
          sourceEngine={sourceEngine}
          onClose={onClearSelection}
        />
      ) : !treeReady ? (
        <OutlinePanel outline={outline} blocks={blocks} sourceEngine={sourceEngine} onNavigate={onNavigate} />
      ) : null}
        </>}
      </DocumentTreePanel>
    </aside>
  );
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

      <nav aria-label="Mục lục tài liệu" className="max-h-[calc(100vh-13rem)] overflow-y-auto p-3">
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

function SelectedBlockPanel({
  onSaveCorrection,
  block,
  sourceEngine,
  onClose,
}: {
  block: DocumentPreviewBlock;
  onSaveCorrection: SaveCorrection;
  sourceEngine: string | null;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timeout = window.setTimeout(() => setCopied(false), 1800);
    return () => window.clearTimeout(timeout);
  }, [copied]);

  async function copyText() {
    if (!block.text) return;
    await navigator.clipboard.writeText(block.text);
    setCopied(true);
  }

  return (
    <div className="flex max-h-[calc(100vh-4rem)] flex-col">
      <div className="flex items-start justify-between gap-3 border-b border-border p-4">
        <div>
          <div className="flex items-center gap-2 text-sm font-semibold">
            <FileSearch className="h-4 w-4 text-primary" aria-hidden="true" />
            Nguồn đang chọn
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            Trang {block.page_number} · {formatBlockType(block.block_type)}
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng chi tiết block"
          className="grid h-8 w-8 place-items-center scanofy-control text-muted-foreground hover:bg-surface hover:text-foreground"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div className="overflow-y-auto p-4">
        <div className="rounded-lg border border-primary/20 bg-info-soft p-4">
          <p className="whitespace-pre-wrap text-base leading-7 text-foreground">
            {block.text || "Block này không chứa nội dung chữ."}
          </p>
        </div>

        <ReviewNotice block={block} />
        <BlockEditor block={block} onSave={onSaveCorrection} />
        {!!block.spans?.length && <details className="mt-3 rounded-lg border border-border p-3 text-xs">
          <summary className="cursor-pointer font-medium">Span của block ({block.spans.length})</summary>
          <ol className="mt-3 space-y-3">
            {block.spans.map((span, index) => <li key={index} className="border-t border-border pt-2">
              <p className="text-muted-foreground">Span {index + 1} · {span.span_type} · Thứ tự {span.reading_order}{!hasGeometry(span) ? " · Chưa có vị trí hợp lệ" : ""}</p>
              <p className="mt-1 whitespace-pre-wrap">{span.text || "Span không chứa văn bản"}</p>
            </li>)}
          </ol>
        </details>}

        <button
          type="button"
          onClick={() => void copyText()}
          disabled={!block.text}
          className="mt-3 inline-flex h-9 w-full items-center justify-center gap-2 scanofy-control border border-border text-sm font-medium transition-colors hover:bg-surface disabled:cursor-not-allowed disabled:opacity-40"
        >
          {copied ? (
            <Check className="h-4 w-4 text-success" aria-hidden="true" />
          ) : (
            <Clipboard className="h-4 w-4" aria-hidden="true" />
          )}
          {copied ? "Đã sao chép" : "Sao chép nội dung"}
        </button>

        <div className="mt-6">
          <p className="text-xs font-medium text-muted-foreground">Hành động học tập</p>
          <div className="mt-2 grid gap-2">
            <DeferredAction icon={Sparkles} label="Giải thích đoạn này" />
            <DeferredAction icon={Languages} label="Dịch nội dung" />
            <DeferredAction icon={MessageCircleQuestion} label="Tạo câu hỏi" />
          </div>
          <p className="mt-2 text-xs leading-5 text-muted-foreground">
            Các hành động AI sẽ được nối ở batch Learning; nguồn trang và block đã sẵn sàng.
          </p>
        </div>

        <dl className="mt-6 space-y-2 rounded-lg border border-border p-3 text-xs">
          <MetadataRow label="Engine" value={formatEngine(block.source_engine ?? sourceEngine)} />
          <MetadataRow label="Reading order" value={block.reading_order?.toString() ?? "—"} />
          <MetadataRow label="Tọa độ" value={block.coordinate_system ?? "Không có"} />
        </dl>
      </div>
    </div>
  );
}

function DeferredAction({
  icon: Icon,
  label,
}: {
  icon: typeof Sparkles;
  label: string;
}) {
  return (
    <button
      type="button"
      disabled
      title="Sẽ có trong batch Learning"
      className="flex h-10 cursor-not-allowed items-center gap-3 scanofy-control border border-border px-3 text-sm text-muted-foreground opacity-60"
    >
      <Icon className="h-4 w-4" aria-hidden="true" />
      {label}
    </button>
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

function MetadataRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-3">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="break-all text-right font-medium text-foreground">{value}</dd>
    </div>
  );
}

function formatEngine(engine: string | null): string {
  const labels: Record<string, string> = {
    mineru: "MinerU",
    paddleocr: "PaddleOCR",
    chandra: "Chandra",
    vintern: "Vintern",
  };
  return engine ? labels[engine] ?? engine : "Chưa xác định";
}

function ReviewNotice({ block }: { block: DocumentPreviewBlock }) {
  const labels: Record<string, string> = {
    geometry_missing: "Chưa có tọa độ để đánh dấu trên trang.",
    unknown_block_type: "Chưa xác định được loại nội dung.",
    low_recognition_confidence: "Độ tin cậy nhận dạng thấp; cần đối chiếu bản gốc.",
    engine_text_disagreement: "Nội dung khác kết quả từ engine trước đó.",
    engine_requested_review: "Engine đề nghị kiểm tra nội dung.",
  };
  const reasons = [...new Set(block.review_reasons ?? [])];
  if (!block.needs_review && reasons.length === 0 && hasGeometry(block)) return null;
  return (
    <section aria-label="Lý do cần kiểm tra" className="mt-3 rounded-lg border border-amber-500/40 bg-amber-50 p-3 text-sm text-amber-900">
      <h3 className="font-medium">Cần kiểm tra với bản gốc</h3>
      <ul className="mt-2 list-disc space-y-1 pl-4">
        {!hasGeometry(block) && !reasons.includes("geometry_missing") && <li>{labels.geometry_missing}</li>}
        {reasons.map((reason) => <li key={reason}>{labels[reason] ?? "Engine yêu cầu đối chiếu nội dung với bản gốc."}</li>)}
        {block.needs_review && reasons.length === 0 && hasGeometry(block) && <li>Engine đánh dấu nội dung cần được kiểm tra.</li>}
      </ul>
    </section>
  );
}
