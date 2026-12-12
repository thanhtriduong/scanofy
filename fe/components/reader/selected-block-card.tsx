"use client";

import { useEffect, useState } from "react";
import { Check, Clipboard, FileSearch, X } from "lucide-react";

import { BlockEditor, type SaveCorrection } from "@/components/reader/block-editor";
import { formatBlockType } from "@/components/reader/block-types";
import { hasGeometry } from "@/components/reader/block-region";
import type { DocumentPreviewBlock } from "@/types/documents";

export function SelectedBlockPanel({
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
    <div className="selected-source flex flex-col">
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

      <div className="p-4">
        <div className="source-excerpt border-l-2 border-primary pl-4">
          <p className="whitespace-pre-wrap break-words text-base leading-7 text-foreground">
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


        <details className="mt-4 border-t border-border pt-3">
          <summary className="cursor-pointer text-sm text-muted-foreground">Thông tin trích xuất</summary>
        <dl className="mt-3 space-y-2 text-xs">
          <MetadataRow label="Engine" value={formatEngine(block.source_engine ?? sourceEngine)} />
          <MetadataRow label="Reading order" value={block.reading_order?.toString() ?? "—"} />
          <MetadataRow label="Tọa độ" value={block.coordinate_system ?? "Không có"} />
        </dl>
        </details>
      </div>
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

export function formatEngine(engine: string | null): string {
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
    <section aria-label="Lý do cần kiểm tra" className="mt-3 rounded-lg border border-warning/40 bg-warning-soft p-3 text-sm text-warning">
      <h3 className="font-medium">Cần kiểm tra với bản gốc</h3>
      <ul className="mt-2 list-disc space-y-1 pl-4">
        {!hasGeometry(block) && !reasons.includes("geometry_missing") && <li>{labels.geometry_missing}</li>}
        {reasons.map((reason) => <li key={reason}>{labels[reason] ?? "Engine yêu cầu đối chiếu nội dung với bản gốc."}</li>)}
        {block.needs_review && reasons.length === 0 && hasGeometry(block) && <li>Engine đánh dấu nội dung cần được kiểm tra.</li>}
      </ul>
    </section>
  );
}
