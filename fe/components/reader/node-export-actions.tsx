"use client";

import { useState } from "react";
import { exportLearning, exportNode, exportSummary } from "@/lib/api";
import type { LearningFeature, NodeChunkSet, NodeSummary } from "@/types/documents";

export function NodeExportActions({ chunks, feature, summary }: { chunks?: NodeChunkSet; feature?: LearningFeature; summary?: NodeSummary }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function download(format: "markdown" | "json") {
    if (busy) return;
    setBusy(true); setError("");
    try {
      if (feature) await exportLearning(feature, format);
      else if (summary) await exportSummary(summary, format);
      else if (chunks) await exportNode(chunks, format);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Chưa xuất được nội dung."); }
    finally { setBusy(false); }
  }
  return <div className="mt-3">
    <div className="flex flex-wrap gap-3" aria-label={feature || summary ? "Xuất kết quả AI" : "Xuất nội dung mục"}>
      <button type="button" disabled={busy} onClick={() => void download("markdown")} className="reader-citation text-sm text-info hover:underline disabled:opacity-50">{busy ? "Đang xuất…" : "Xuất Markdown"}</button>
      <button type="button" disabled={busy} onClick={() => void download("json")} className="reader-citation text-sm text-info hover:underline disabled:opacity-50">Xuất JSON</button>
    </div>
    {error && <p role="alert" className="mt-2 text-sm text-danger">{error}</p>}
  </div>;
}
