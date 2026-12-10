"use client";

import { useEffect, useRef, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { ApiError, buildNodeSummary, getNodeSummaries } from "@/lib/api";
import { NodeExportActions } from "@/components/reader/node-export-actions";
import { CanvasResultAction } from "./canvas-result-action";
import type { NodeChunkSet, NodeSummaries, NodeSummary } from "@/types/documents";

export function NodeSummaryPanel({ chunks, onSource, onReload }: {
  chunks: NodeChunkSet; onSource: (blockId: string) => void; onReload: () => Promise<void>;
}) {
  const [result, setResult] = useState<NodeSummaries | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mounted = useRef(true);
  const { document_id: id, node_id: nodeId, source_fingerprint: source, tree_fingerprint: tree } = chunks;
  useEffect(() => {
    mounted.current = true;
    const controller = new AbortController();
    getNodeSummaries(id, nodeId, controller.signal).then(data => {
      if (controller.signal.aborted) return;
      if (data.source_fingerprint !== source || data.tree_fingerprint !== tree) throw new ApiError("Nguồn hoặc cây đã thay đổi. Hãy tải lại cây.", 409);
      setResult(data);
    }).catch(reason => {
      if (!controller.signal.aborted) setError(reason instanceof ApiError ? reason.message : "Chưa tải được tóm tắt.");
    });
    return () => { mounted.current = false; controller.abort(); };
  }, [id, nodeId, source, tree]);
  async function generate() {
    if (busy) return;
    setBusy(true); setError(null);
    try {
      const summary = await buildNodeSummary(chunks);
      if (!mounted.current) return;
      if (summary.source_fingerprint !== source || summary.tree_fingerprint !== tree || !summary.is_current)
        throw new ApiError("Nguồn hoặc cây đã thay đổi. Hãy tải lại cây.", 409);
      setResult(current => current ? { ...current, status: "ready", summaries: [summary, ...current.summaries.filter(s => s.id !== summary.id)] } : current);
    } catch (reason) {
      if (mounted.current) setError(reason instanceof ApiError ? reason.message : "Chưa nhận được tóm tắt. Hãy kiểm tra lại trước khi thử lại.");
    } finally { if (mounted.current) setBusy(false); }
  }
  const current = result?.summaries.find(summary => summary.is_current);
  const history = result?.summaries.filter(summary => !summary.is_current) ?? [];
  function renderSummary(summary: NodeSummary, old = false) {
    return <div key={summary.id} className="mt-3 space-y-3">
      {old && <p className="text-xs text-muted-foreground">Phiên bản nguồn/cây cũ</p>}
      <ul className="space-y-3">{summary.points.map((point, index) => <li key={index} className="border-b border-border py-3">
        <p className="whitespace-pre-wrap break-words text-base leading-[27px]">{point.text}</p>
        <div className="mt-2 space-y-2">{point.citations.map((cite, i) => <div key={i}>
          <blockquote className="break-words border-l-2 border-border pl-2 text-sm leading-[22px] text-muted-foreground">{cite.quote}</blockquote>
          {old ? <span className="text-xs text-muted-foreground">Nguồn cũ · Trang {cite.page_number}</span> :
            <button type="button" onClick={() => onSource(cite.block_id)} className="reader-citation mt-1 px-1 py-1 text-sm text-info hover:underline">Xem nguồn {i+1} · Trang {cite.page_number}</button>}
        </div>)}</div>
      </li>)}</ul>
      <details className="text-xs text-muted-foreground"><summary className="cursor-pointer">Thông tin phiên bản</summary>
        <p className="mt-2 break-words">{summary.response_model} · {new Date(summary.created_at).toLocaleString("vi-VN")}</p>
      </details>
      <NodeExportActions summary={summary} />
      <CanvasResultAction result={summary} />
    </div>;
  }
  return <section aria-label="Tóm tắt mục" className="mt-4 border-t border-border pt-3">
    <h4 className="text-sm font-semibold">Tóm tắt mục</h4>
    {!result && !error && <p role="status" className="mt-2 text-xs text-muted-foreground">Đang tải tóm tắt…</p>}
    {result && !result.configured && <p className="mt-2 text-xs leading-5 text-muted-foreground">Chưa cấu hình API tóm tắt. Thiết lập dịch vụ AI trước khi sử dụng.</p>}
    {result?.configured && !current && <>
      <p className="mt-2 text-xs leading-5 text-muted-foreground">Nội dung mục này sẽ được gửi tới API đã cấu hình để tạo tóm tắt. Lượt gọi có thể tính phí.</p>
      <button type="button" disabled={busy} onClick={() => void generate()} className="scanofy-control mt-2 inline-flex min-h-9 items-center gap-2 border border-border px-3 text-sm hover:bg-surface disabled:opacity-50">
        {busy && <LoaderCircle aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />}{busy ? "Đang tóm tắt…" : "Tóm tắt mục này"}
      </button>
    </>}
    {current && <><p className="mt-2 text-xs text-muted-foreground">AI tạo từ nội dung mục. Hãy đối chiếu các ý với nguồn.</p>{renderSummary(current)}</>}
    {!!history.length && <details className="mt-3"><summary className="cursor-pointer text-xs text-muted-foreground">Lịch sử tóm tắt ({history.length})</summary>
      {history.map(summary => renderSummary(summary, true))}</details>}
    {error && <div className="mt-2"><p role="alert" className="text-xs leading-5 text-danger">{error}</p>
      <button type="button" onClick={() => void onReload()} className="mt-1 text-xs text-primary underline">Tải lại cây</button></div>}
  </section>;
}
