"use client";

import { useEffect, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { ApiError, buildNodeChunks, getNodeChunks } from "@/lib/api";
import { NodeSummaryPanel } from "@/components/reader/node-summary-panel";
import { NodeLearningPanel } from "@/components/reader/node-learning-panel";
import { NodeExportActions } from "@/components/reader/node-export-actions";
import type { DocumentTree, DocumentTreeNode, NodeChunkSet } from "@/types/documents";

export function NodeChunkPanel({ tree, node, onSource, onReload }: {
  tree: DocumentTree; node: DocumentTreeNode; onSource: (blockId: string) => void; onReload: () => Promise<void>;
}) {
  const [result, setResult] = useState<NodeChunkSet | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const source = tree.source_fingerprint, structure = tree.tree_fingerprint, id = tree.document_id, nodeId = node.id;
  useEffect(() => {
    const controller = new AbortController();
    getNodeChunks(id, nodeId, controller.signal).then((data) => {
      if (controller.signal.aborted) return;
      if (data.source_fingerprint !== source || data.tree_fingerprint !== structure) throw new ApiError("Changed source", 409);
      setResult(data);
    }).catch((reason) => {
      if (!controller.signal.aborted) setError(reason instanceof ApiError && reason.status === 409
        ? "Cây hoặc nguồn đã thay đổi. Hãy tải lại cây trước khi chuẩn bị nội dung."
        : "Chưa tải được nội dung cho AI. Hãy thử tải lại cây.");
    });
    return () => controller.abort();
  }, [id, nodeId, source, structure]);

  async function prepare() {
    if (!structure || busy) return;
    setBusy(true); setError(null);
    try {
      const data = await buildNodeChunks(id, nodeId, source, structure);
      if (data.source_fingerprint !== source || data.tree_fingerprint !== structure) throw new ApiError("Changed source", 409);
      setResult(data);
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 409
        ? "Chưa thể dùng nội dung đã lưu. Hãy tải lại cây và kiểm tra nguồn trước khi tiếp tục."
        : "Chưa chuẩn bị được nội dung. Hãy thử lại.");
    } finally { setBusy(false); }
  }
  return <section aria-label="Nội dung cho AI" className="node-ai-section mt-4 border-t border-border pt-4">
    <h3 className="text-sm font-semibold">Nội dung cho AI</h3>
    <p className="mt-1 break-words text-sm">{node.title}</p>
    {!result && !error && <p role="status" className="mt-2 text-xs text-muted-foreground">Đang kiểm tra nội dung đã chuẩn bị…</p>}
    {result?.status === "empty" && <p className="mt-2 text-xs text-muted-foreground">Mục này chưa có chữ để chuẩn bị nội dung AI.</p>}
    {result && ["not_built", "stale"].includes(result.status) && <>
      <p className="mt-2 text-xs leading-5 text-muted-foreground">{result.status === "stale" ? "Cây đã thay đổi. Cập nhật nội dung trước khi dùng AI." : "Chuẩn bị các phần nội dung kèm nguồn để dùng cho tóm tắt, câu hỏi và giải thích."}</p>
      <button type="button" disabled={busy} onClick={() => void prepare()}
        className="scanofy-control mt-3 inline-flex min-h-9 items-center gap-2 bg-primary px-3 text-sm text-primary-foreground disabled:opacity-50">
        {busy && <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
        {busy ? "Đang chuẩn bị…" : result.status === "stale" ? "Cập nhật nội dung AI" : "Chuẩn bị nội dung AI"}
      </button>
    </>}
    {result?.status === "ready" && <>
      <p role="status" className="mt-2 text-xs text-muted-foreground">Đã chuẩn bị {result.chunks.length} phần nội dung có nguồn.</p>
      <p className="mt-1 text-xs text-muted-foreground">Đây là nội dung nguồn, chưa phải kết quả AI sinh ra.</p>
      <details className="chunk-source-disclosure mt-3"><summary className="cursor-pointer text-sm">Nội dung dùng để tạo AI</summary><div className="mt-3 space-y-2">
        {result.chunks.map((chunk, index) => <details key={chunk.id} className="border-b border-border py-2">
          <summary className="cursor-pointer text-sm">Phần {index+1} · Trang {chunk.page_start}{chunk.page_end !== chunk.page_start ? `–${chunk.page_end}` : ""}</summary>
          <p className="mt-2 text-xs font-medium text-muted-foreground">{chunk.section_title}</p>
          <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6">{chunk.text}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {Array.from(new Map(chunk.references.map((ref) => [ref.block_id, ref])).values()).map((ref, i) =>
              <button key={ref.block_id} type="button" onClick={() => onSource(ref.block_id)}
                className="reader-citation px-1 py-1 text-sm text-info hover:underline">Nguồn {i+1} · Trang {ref.page_number}</button>)}
          </div>
        </details>)}
      </div>
      </details>
      {!!result.empty_block_count && <p className="mt-2 text-xs text-muted-foreground">{result.empty_block_count} block không có chữ chưa được đưa vào nội dung AI.</p>}
      <NodeSummaryPanel key={result.set_id} chunks={result} onSource={onSource} onReload={onReload} />
      <NodeLearningPanel key={`learning:${result.set_id}`} chunks={result} onSource={onSource} onReload={onReload} />
    </>}
    {result && <details className="mt-4 border-t border-border pt-3"><summary className="cursor-pointer text-sm text-muted-foreground">Xuất nội dung nguồn của mục</summary><NodeExportActions chunks={result} /></details>}
    {error && <div className="mt-3"><p role="alert" className="text-sm text-danger">{error}</p>
      <button type="button" onClick={() => void onReload()} className="mt-2 text-sm text-primary underline">Tải lại cây</button></div>}
  </section>;
}
