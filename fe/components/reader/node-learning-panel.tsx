"use client";

import { useEffect, useRef, useState } from "react";
import { LoaderCircle } from "lucide-react";
import { ApiError, buildNodeLearning, getNodeLearning } from "@/lib/api";
import { NodeExportActions } from "@/components/reader/node-export-actions";
import { CanvasResultAction } from "./canvas-result-action";
import type { LearningFeature, LearningKind, NodeChunkSet, NodeLearning } from "@/types/documents";

const labels: Record<LearningKind, string> = {
  translation: "Dịch nội dung", multiple_choice: "Câu hỏi trắc nghiệm", essay: "Câu hỏi tự luận",
  explanation: "Giải thích nội dung & công thức", flashcards: "Flashcards",
};

export function NodeLearningPanel({ chunks, onSource, onReload }: {
  chunks: NodeChunkSet; onSource: (blockId: string) => void; onReload: () => Promise<void>;
}) {
  const [result, setResult] = useState<NodeLearning | null>(null);
  const [kind, setKind] = useState<LearningKind>("explanation");
  const [language, setLanguage] = useState<"en" | "vi">("en");
  const [count, setCount] = useState(3);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const mounted = useRef(true);
  const { document_id: id, node_id: nodeId, source_fingerprint: source, tree_fingerprint: tree } = chunks;
  useEffect(() => {
    mounted.current = true;
    const controller = new AbortController();
    getNodeLearning(id, nodeId, controller.signal).then(data => {
      if (controller.signal.aborted) return;
      if (data.document_id !== id || data.node_id !== nodeId || data.source_fingerprint !== source || data.tree_fingerprint !== tree)
        throw new ApiError("Nguồn hoặc cây đã thay đổi. Hãy tải lại cây.", 409);
      setResult(data);
    }).catch(reason => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "Chưa tải được kết quả học tập."); });
    return () => { mounted.current = false; controller.abort(); };
  }, [id, nodeId, source, tree]);
  async function generate() {
    if (busy) return;
    setBusy(true); setError("");
    try {
      const feature = await buildNodeLearning(chunks, kind, language, count);
      if (!mounted.current) return;
      if (feature.document_id !== id || feature.node_id !== nodeId || feature.source_fingerprint !== source
        || feature.tree_fingerprint !== tree || feature.chunk_set_id !== chunks.set_id || !feature.is_current || feature.is_policy_current === false || feature.kind !== kind)
        throw new ApiError("Nguồn hoặc cây đã thay đổi. Hãy tải lại trước khi dùng kết quả.", 409);
      setResult(current => current ? { ...current, features: [feature, ...current.features.filter(item => item.id !== feature.id)] } : current);
    } catch (reason) { if (mounted.current) setError(reason instanceof Error ? reason.message : "Chưa nhận được kết quả AI."); }
    finally { if (mounted.current) setBusy(false); }
  }
  const features = result?.features.filter(feature => feature.kind === kind) ?? [];
  const matching = features.filter(feature => feature.is_current && feature.is_policy_current !== false && (kind !== "translation" || feature.target_language === language)
    && (!["multiple_choice", "essay", "flashcards"].includes(kind) || feature.item_count === count));
  const current = matching[0];
  const history = features.filter(feature => feature.id !== current?.id);
  return <section aria-label="Học cùng tài liệu" className="mt-5 border-t border-border pt-4">
    <h4 className="text-sm font-semibold">Học cùng tài liệu</h4>
    <p className="mt-1 text-xs leading-5 text-muted-foreground">Làm việc trên mục đang chọn. Mỗi kết quả có nguồn để đối chiếu.</p>
    {!result && !error && <p role="status" className="mt-2 text-xs text-muted-foreground">Đang tải kết quả đã lưu…</p>}
    <fieldset disabled={busy} className="mt-3 space-y-3">
      <label className="block text-sm">Tác vụ AI<select value={kind} onChange={event => { setKind(event.target.value as LearningKind); setError(""); }}
        className="mt-1 block min-h-10 w-full border bg-background px-2">
        {Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      {kind === "translation" && <label className="block text-sm">Ngôn ngữ đích<select value={language} onChange={event => setLanguage(event.target.value as "en" | "vi")}
        className="mt-1 block min-h-10 w-full border bg-background px-2"><option value="en">Tiếng Anh</option><option value="vi">Tiếng Việt</option></select></label>}
      {["multiple_choice", "essay", "flashcards"].includes(kind) && <label className="block text-sm">Số lượng<select value={count} onChange={event => setCount(Number(event.target.value))}
        className="mt-1 block min-h-10 w-full border bg-background px-2">{[1,2,3,4,5,6,7,8].map(value => <option key={value} value={value}>{value}</option>)}</select></label>}
      {result && !result.configured && <p className="text-sm text-muted-foreground">Chưa cấu hình dịch vụ AI. Nội dung và kết quả đã lưu vẫn có thể đọc, xuất.</p>}
      {result?.configured && !current && <>
        <p className="text-xs leading-5 text-muted-foreground">Nội dung mục sẽ được gửi tới API đã cấu hình. Lượt gọi có thể tính phí.</p>
        <button type="button" onClick={() => void generate()} className="scanofy-control inline-flex min-h-10 items-center gap-2 bg-primary px-3 text-sm text-primary-foreground disabled:opacity-50">
          {busy && <LoaderCircle size={16} className="animate-spin" aria-hidden="true" />}{busy ? "Đang tạo kết quả…" : "Tạo kết quả"}
        </button>
      </>}
    </fieldset>
    {current && <div role="status" className="mt-3 text-xs text-muted-foreground">Đã lưu kết quả · {labels[kind]}{kind === "translation" ? ` · ${current.target_language === "en" ? "Tiếng Anh" : "Tiếng Việt"}` : ""}</div>}
    {current && <FeatureContent key={current.id} feature={current} onSource={onSource} />}
    {!!history.length && <details className="mt-4"><summary className="cursor-pointer text-sm text-muted-foreground">Lịch sử tác vụ ({history.length})</summary>
      {history.map(feature => <div key={feature.id} className="mt-4 border-t border-border pt-3">
        <p className="text-xs text-muted-foreground">{!feature.is_current ? "Phiên bản nguồn/cây cũ" : feature.is_policy_current === false ? "Cùng nguồn · yêu cầu tạo đã cập nhật" : "Cùng nguồn · tùy chọn khác"}{feature.kind === "translation" ? ` · ${feature.target_language === "en" ? "Tiếng Anh" : "Tiếng Việt"}` : ""} · {feature.items.length} mục</p>
        <FeatureContent feature={feature} onSource={onSource} />
      </div>)}
    </details>}
    {error && <div className="mt-3"><p role="alert" className="text-sm text-danger">{error}</p><button type="button" disabled={busy} onClick={() => void onReload()} className="reader-citation mt-1 text-sm text-info underline">Tải lại cây</button></div>}
  </section>;
}

function FeatureContent({ feature, onSource }: { feature: LearningFeature; onSource: (id: string) => void }) {
  return <div className="mt-3">
    <p className="text-xs leading-5 text-muted-foreground">AI tạo từ nguồn. Trích dẫn khớp văn bản chưa bảo đảm mọi diễn giải hoặc đáp án đều đúng.</p>
    <ol className="mt-3 space-y-4">{feature.items.map((item, index) => <li key={index} className="border-b border-border pb-4">
      <p className="whitespace-pre-wrap break-words text-base font-medium leading-7">{index+1}. {item.prompt}</p>
      {feature.kind === "multiple_choice" && <fieldset className="mt-2 space-y-2"><legend className="sr-only">Chọn đáp án câu {index+1}</legend>
        {item.options.map((option, i) => <label key={i} className="flex min-h-11 items-start gap-2 text-sm leading-6"><input type="radio" name={`${feature.id}-${index}`} value={i} className="mt-1.5" />{String.fromCharCode(65+i)}. {option}</label>)}
      </fieldset>}
      {["multiple_choice", "essay", "flashcards"].includes(feature.kind) ? <details className="mt-3">
        <summary className="cursor-pointer text-sm text-info">{feature.kind === "flashcards" ? "Lật thẻ · Xem mặt sau" : "Xem đáp án & giải thích"}</summary>
        {item.correct_option !== null && <p className="mt-2 text-sm font-medium">Đáp án: {String.fromCharCode(65+item.correct_option)}. {item.options[item.correct_option]}</p>}
        <p className="mt-2 whitespace-pre-wrap break-words text-base leading-7">{item.answer}</p>
      </details> : <p className="mt-2 whitespace-pre-wrap break-words text-base leading-7">{item.answer}</p>}
      <div className="mt-3 space-y-2">{feature.points[index]?.citations.map((cite, i) => <div key={i}>
        <blockquote className="break-words border-l-2 border-border pl-2 text-sm leading-6 text-muted-foreground">{cite.quote}</blockquote>
        {feature.is_current ? <button type="button" onClick={() => onSource(cite.block_id)} className="reader-citation text-sm text-info hover:underline">Mở nguồn {i+1} · Trang {cite.page_number}</button>
          : <span className="text-xs text-muted-foreground">Nguồn cũ · Trang {cite.page_number}</span>}
      </div>)}</div>
    </li>)}</ol>
    <details className="mt-3 text-xs text-muted-foreground"><summary className="cursor-pointer">Thông tin kết quả</summary><p className="mt-2 break-words">{feature.response_model} · {new Date(feature.created_at).toLocaleString("vi-VN")}</p></details>
    <NodeExportActions feature={feature} />
    <CanvasResultAction result={feature} />
  </div>;
}
