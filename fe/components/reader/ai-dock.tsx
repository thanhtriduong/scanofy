"use client";

import { useEffect, useRef, useState, type DragEvent } from "react";
import { AlignLeft, ArrowUpRight, Check, ChevronDown, Crosshair, GripVertical, Languages, LayoutDashboard, Lightbulb, ListChecks, LoaderCircle, PenLine, SquareStack, X } from "lucide-react";

import { ApiError, buildNodeChunks, buildNodeLearning, buildNodeSummary, getNodeChunks, getNodeLearning, getNodeSummaries } from "@/lib/api";
import { NodeExportActions } from "@/components/reader/node-export-actions";
import { NodeAsk } from "./node-ask";
import { markRead, sectionStatus, STATUS_LABEL, useStudy } from "@/lib/study-progress";
import { SelectedBlockPanel } from "@/components/reader/selected-block-card";
import { hasGeometry } from "@/components/reader/block-region";
import type { SaveCorrection } from "@/components/reader/block-editor";
import { isPolicyOld, kindOf, resultKey, resultMeta, ResultBody, TASK_LABELS, type TaskKind } from "./ai-results";
import type { CanvasResult } from "./canvas-result-action";
import type { DocumentPreviewBlock, DocumentTree, DocumentTreeNode, NodeChunkSet, NodeLearning, NodeSummaries } from "@/types/documents";

/** A task asked for outside the panel; `toCanvas` results are also handed back for the canvas. */
export type TaskRequest = { nodeId: string; kind: TaskKind; id: number; toCanvas?: boolean };
type Props = {
  tree: DocumentTree | null;
  node: DocumentTreeNode | null;
  /** Source blocks in the section, its sub-sections included: what AI reads. */
  sourceCount: number;
  selectedBlock: DocumentPreviewBlock | null;
  /** True when the reader picked the paragraph itself (not via the outline): show its details. */
  blockNode: DocumentTreeNode | null;
  sourceEngine: string | null;
  onSaveCorrection: SaveCorrection;
  onClearSelection: () => void;
  onChooseNode: (nodeId: string) => void;
  onDropBlock: (blockId: string) => void;
  onRevealSource: (nodeId: string, blockId?: string) => Promise<void>;
  onPlaceNode: (node: DocumentTreeNode) => void;
  onOpenExplorer: () => void;
  onReloadTree: () => Promise<void>;
  onResults: (nodeId: string, results: CanvasResult[]) => void;
  request: TaskRequest | null;
  onRequestHandled: () => void;
  /** A task asked for from elsewhere (the canvas) finished: its result, or why it did not. */
  onTaskDone?: (origin: TaskRequest, result: CanvasResult | null, error?: string) => void;
};
type Data = { key: string; chunks: NodeChunkSet; summaries: NodeSummaries; learning: NodeLearning };

const TASKS: { kind: TaskKind; icon: typeof AlignLeft }[] = [
  { kind: "summary", icon: AlignLeft }, { kind: "translation", icon: Languages }, { kind: "multiple_choice", icon: ListChecks },
  { kind: "essay", icon: PenLine }, { kind: "explanation", icon: Lightbulb }, { kind: "flashcards", icon: SquareStack },
];
const COUNTED = ["multiple_choice", "essay", "flashcards"];

function errorText(reason: unknown, fallback: string) {
  if (reason instanceof ApiError && reason.status === 409 && /Changed source|Source changed|Tree changed/.test(reason.message))
    return "Cây hoặc nguồn đã thay đổi. Hãy tải lại cây trước khi dùng AI.";
  return reason instanceof Error ? reason.message : fallback;
}

/** Right column: AI for the chosen scope. Only a task button sends content to the AI service. */
export function AiDock(props: Props) {
  const { tree, node, selectedBlock, blockNode, request, onRequestHandled, onResults } = props;
  const key = tree && node && tree.tree_fingerprint ? `${tree.document_id}:${node.id}:${tree.source_fingerprint}:${tree.tree_fingerprint}` : null;
  const [data, setData] = useState<Data | null>(null);
  const [loadError, setLoadError] = useState<{ key: string; text: string } | null>(null);
  const [language, setLanguage] = useState<"en" | "vi">("en");
  const [count, setCount] = useState(3);
  const [busy, setBusy] = useState<TaskKind | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [openKey, setOpenKey] = useState<string | null>(null);
  const [dropping, setDropping] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [reload, setReload] = useState(0);
  const [fresh, setFresh] = useState<string | null>(null);
  const live = useRef(key);
  useEffect(() => { live.current = key; }, [key]);
  const current = data && data.key === key ? data : null;
  const study = useStudy(tree?.document_id ?? "");
  const status = node ? sectionStatus(study, node.id) : "unread";

  useEffect(() => {
    if (!tree || !node || !key) return;
    const controller = new AbortController();
    Promise.all([getNodeChunks(tree.document_id, node.id, controller.signal), getNodeSummaries(tree.document_id, node.id, controller.signal), getNodeLearning(tree.document_id, node.id, controller.signal)])
      .then(([chunks, summaries, learning]) => {
        if (controller.signal.aborted) return;
        for (const item of [chunks, summaries, learning]) {
          if (item.document_id !== tree.document_id || item.node_id !== node.id || item.source_fingerprint !== tree.source_fingerprint || item.tree_fingerprint !== tree.tree_fingerprint)
            throw new ApiError("Tree changed", 409);
        }
        setData({ key, chunks, summaries, learning });
        setLoadError(null); setError(""); setNotice("");
        setOpenKey(null);
      }).catch(reason => { if (!controller.signal.aborted) setLoadError({ key, text: errorText(reason, "Chưa tải được AI cho mục này.") }); });
    return () => controller.abort();
  }, [key, tree, node, reload]);

  const results: CanvasResult[] = current ? [...current.summaries.summaries, ...current.learning.features]
    .sort((a, b) => Number(b.is_current) - Number(a.is_current) || b.created_at.localeCompare(a.created_at)) : [];
  useEffect(() => { if (current && node) onResults(node.id, results); });

  function matching(kind: TaskKind): CanvasResult | undefined {
    if (!current) return undefined;
    if (kind === "summary") return current.summaries.summaries.find(summary => summary.is_current);
    return current.learning.features.find(feature => feature.kind === kind && feature.is_current && feature.is_policy_current !== false
      && (kind !== "translation" || feature.target_language === language) && (!COUNTED.includes(kind) || feature.item_count === count));
  }

  /** Prepare the section's source text for AI. Local work on the backend; never calls the AI service. */
  async function ensureChunks(allowEmpty = false) {
    if (!current || !node || !tree) throw new Error("Chưa chọn mục.");
    let chunks = current.chunks;
    if (chunks.status === "empty") { if (allowEmpty) return chunks; throw new Error("Mục này chưa có chữ để gửi cho AI."); }
    if (chunks.status !== "ready") {
      chunks = await buildNodeChunks(tree.document_id, node.id, tree.source_fingerprint, tree.tree_fingerprint!);
      if (chunks.source_fingerprint !== tree.source_fingerprint || chunks.tree_fingerprint !== tree.tree_fingerprint || chunks.status !== "ready") throw new ApiError("Changed source", 409);
      const scope = current.key;
      setData(previous => previous && previous.key === scope ? { ...previous, chunks } : previous);
    }
    return chunks;
  }
  async function prepare() {
    if (busy) return;
    const scope = current?.key;
    setError(""); setPreparing(true);
    try { await ensureChunks(); }
    catch (reason) { if (live.current === scope) setError(errorText(reason, "Chưa chuẩn bị được nội dung. Hãy thử lại.")); }
    finally { setPreparing(false); }
  }

  /** Bring a result (or the pending slot) into view, so a click is always followed by something visible. */
  function reveal(id: string) {
    const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    requestAnimationFrame(() => document.getElementById(`ws-result-${id}`)?.scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "auto" }));
  }
  function show(result: CanvasResult) {
    const id = resultKey(result);
    setOpenKey(id); setFresh(id); reveal(id);
  }

  async function run(kind: TaskKind, origin: TaskRequest | null = null) {
    if (!current || !node || !tree || busy) return;
    setError(""); setNotice("");
    const saved = matching(kind);
    if (saved) {
      show(saved);
      setNotice(`Đã có ${TASK_LABELS[kind].toLocaleLowerCase("vi")} với tùy chọn này. Mở bản đã lưu, không gọi AI.`);
      if (origin) props.onTaskDone?.(origin, saved);
      return;
    }
    const scope = current.key;
    setBusy(kind); setFresh(null); reveal("pending");
    try {
      const chunks = await ensureChunks();
      const summary = kind === "summary" ? await buildNodeSummary(chunks) : null;
      const feature = kind === "summary" ? null : await buildNodeLearning(chunks, kind, language, count);
      const result: CanvasResult = (summary ?? feature)!;
      if (live.current !== scope) return;
      if (result.node_id !== node.id || result.source_fingerprint !== tree.source_fingerprint || result.tree_fingerprint !== tree.tree_fingerprint || !result.is_current
        || (feature && (feature.kind !== kind || feature.chunk_set_id !== chunks.set_id || feature.is_policy_current === false)))
        throw new ApiError("Changed source", 409);
      setData(previous => {
        if (!previous || previous.key !== scope) return previous;
        if (feature) return { ...previous, chunks, learning: { ...previous.learning, features: [feature, ...previous.learning.features.filter(item => item.id !== feature.id)] } };
        return { ...previous, chunks, summaries: { ...previous.summaries, status: "ready", summaries: [summary!, ...previous.summaries.summaries.filter(item => item.id !== summary!.id)] } };
      });
      show(result);
      setNotice(`Đã tạo ${TASK_LABELS[kind].toLocaleLowerCase("vi")} · lưu dưới “${node.title}”.`);
      if (origin) props.onTaskDone?.(origin, result);
    } catch (reason) {
      const text = errorText(reason, "Chưa nhận được kết quả AI. Hãy kiểm tra lại trước khi thử lại.");
      if (live.current === scope) setError(text);
      if (origin) props.onTaskDone?.(origin, null, text);
    } finally { setBusy(null); }
  }

  // A quick action from the document (e.g. "Giải thích" on a selected paragraph) runs once its scope has loaded.
  const handled = useRef(0);
  useEffect(() => {
    if (request && handled.current !== request.id && request.nodeId === node?.id && loadError?.key === key) {
      handled.current = request.id;
      const failed = request, text = loadError.text;
      Promise.resolve().then(() => { onRequestHandled(); props.onTaskDone?.(failed, null, text); });
      return;
    }
    if (!request || handled.current === request.id || !current || busy || request.nodeId !== node?.id) return;
    handled.current = request.id;
    const kind = request.kind;
    Promise.resolve().then(() => { onRequestHandled(); void run(kind, request); });
  });

  function accepts(event: DragEvent) { return event.dataTransfer.types.includes("application/x-scanofy-node") || event.dataTransfer.types.includes("application/x-scanofy-block"); }
  function drop(event: DragEvent) {
    setDropping(false);
    if (!accepts(event)) return;
    event.preventDefault();
    const nodeId = event.dataTransfer.getData("application/x-scanofy-node");
    if (nodeId) props.onChooseNode(nodeId);
    else props.onDropBlock(event.dataTransfer.getData("application/x-scanofy-block"));
  }

  const configured = current ? current.summaries.configured || current.learning.configured : true;
  const configuredFor = (kind: TaskKind) => !current || (kind === "summary" ? current.summaries.configured : current.learning.configured);
  const pages = node?.page_start == null ? "" : `Tr.${node.page_start}${node.page_end !== node.page_start ? `–${node.page_end}` : ""}`;
  const error409 = /tải lại cây/i.test(error) || /tải lại cây/i.test(loadError?.key === key ? loadError.text : "");
  return <div className="ws-dock" data-dropping={dropping}
    onDragOver={event => { if (accepts(event)) { event.preventDefault(); event.dataTransfer.dropEffect = "copy"; if (!dropping) setDropping(true); } }}
    onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget as Node)) setDropping(false); }}
    onDrop={drop}>
    <div className="ws-drop-hint" aria-hidden="true">Thả để đổi phạm vi AI</div>

    <section className="ws-scope" aria-label="Phạm vi AI">
      {!tree ? <>
        <p className="ws-eyebrow">Phạm vi</p>
        <p className="ws-scope-title">Chưa có cây nội dung</p>
        <p className="ws-muted">AI làm việc theo từng mục. Dựng cây nội dung trong Mục lục để bắt đầu.</p>
        <button type="button" className="ws-link-button" onClick={props.onOpenExplorer}>Mở Mục lục</button>
      </> : !node ? <>
        <p className="ws-eyebrow">Phạm vi</p>
        <p className="ws-scope-title">Chọn một mục</p>
        <p className="ws-muted">Bấm một mục trong Mục lục, hoặc kéo mục hay đoạn văn vào đây. Chọn mục không gọi AI.</p>
        <button type="button" className="ws-link-button" onClick={props.onOpenExplorer}>Mở Mục lục</button>
      </> : <>
        <p className="ws-eyebrow"><Crosshair size={13} aria-hidden="true" />Mục đang chọn</p>
        <p className="ws-scope-title">{node.title}</p>
        <p className="ws-muted">{[pages, `${props.sourceCount} đoạn nguồn`].filter(Boolean).join(" · ")}</p>
        <div className="ws-scope-actions">
          <button type="button" onClick={() => void props.onRevealSource(node.id).catch(reason => setError(errorText(reason, "Không thể mở nguồn.")))}><ArrowUpRight size={15} aria-hidden="true" />Mở nguồn</button>
          <button type="button" onClick={() => props.onPlaceNode(node)}><LayoutDashboard size={15} aria-hidden="true" />Lên Canvas</button>
          <button type="button" className="ws-read-toggle" data-status={status} aria-pressed={status !== "unread"}
            title={status === "mastered" ? "Đã làm trắc nghiệm đạt từ 80%" : undefined}
            onClick={() => markRead(tree.document_id, node.id, status === "unread")}>
            <Check size={15} aria-hidden="true" />{status === "unread" ? "Đánh dấu đã đọc" : STATUS_LABEL[status]}</button>
        </div>
      </>}
    </section>

    {selectedBlock && <section className="ws-selected" aria-label="Đoạn đang chọn">
      {tree && blockNode && blockNode.id !== node?.id && <button type="button" className="ws-use-block-node" onClick={() => props.onChooseNode(blockNode.id)}>
        Dùng AI cho mục chứa đoạn này: <strong>{blockNode.title}</strong></button>}
      {/* The page already shows this text; the dock keeps only what the page cannot: OCR fixes, copy, spans. */}
      <div className="ws-selected-row">
      <details className="ws-selected-details" key={selectedBlock.id}>
        <summary>Đoạn đang chọn · Trang {selectedBlock.page_number} · <span className="ws-muted">Xem / sửa OCR</span>{(selectedBlock.needs_review || !!selectedBlock.review_reasons?.length || !hasGeometry(selectedBlock)) && <span className="ws-review"> · Cần kiểm tra</span>}</summary>
        <SelectedBlockPanel key={`${selectedBlock.id}:${selectedBlock.correction_revision ?? 0}`} block={selectedBlock}
          onSaveCorrection={props.onSaveCorrection} sourceEngine={props.sourceEngine} />
      </details>
      <button type="button" className="ws-selected-close" onClick={props.onClearSelection} aria-label="Đóng chi tiết block"><X size={14} aria-hidden="true" /></button>
      </div>
    </section>}

    {tree && node && <NodeAsk key={key ?? node.id} nodeTitle={node.title} disabled={!current || !configuredFor("summary")}
      ensureChunks={() => ensureChunks(true)} errorText={errorText}
      onSource={(scope, blockId) => void props.onRevealSource(scope, blockId).catch(reason => setError(errorText(reason, "Không thể mở nguồn.")))} />}

    {tree && node && <section className="ws-tasks" aria-label="Tạo từ phạm vi này">
      <h3>Tạo từ phạm vi này</h3>
      <div className="ws-options">
        <label>Dịch sang<select value={language} onChange={event => setLanguage(event.target.value as "en" | "vi")}><option value="en">Tiếng Anh</option><option value="vi">Tiếng Việt</option></select></label>
        <label>Số câu / thẻ<select value={count} onChange={event => setCount(Number(event.target.value))}>{[1, 2, 3, 4, 5, 6, 7, 8].map(value => <option key={value} value={value}>{value}</option>)}</select></label>
      </div>
      {!current && !(loadError?.key === key) && <p role="status" className="ws-muted">Đang tải kết quả đã lưu…</p>}
      {current && (!configured || !configuredFor("summary") || !configuredFor("explanation")) && <p className="ws-note">{!configured ? "Chưa cấu hình dịch vụ AI ở backend." : !configuredFor("summary") ? "Chưa cấu hình dịch vụ AI cho tóm tắt ở backend." : "Chưa cấu hình dịch vụ AI cho các tác vụ học tập ở backend."} Kết quả đã lưu vẫn đọc và xuất được.</p>}
      <div className="ws-task-grid">{TASKS.map(({ kind, icon: Icon }) => {
        const saved = matching(kind);
        const meta = saved ? "Đã có kết quả" : kind === "translation" ? (language === "en" ? "→ Tiếng Anh" : "→ Tiếng Việt")
          : kind === "flashcards" ? `${count} thẻ` : COUNTED.includes(kind) ? `${count} câu` : "Có trích nguồn";
        return <button key={kind} type="button" className="ws-task" data-saved={!!saved} aria-busy={busy === kind}
          disabled={!current || !!busy || (!configuredFor(kind) && !saved)} onClick={() => void run(kind)}>
          {busy === kind ? <LoaderCircle className="animate-spin" size={16} aria-hidden="true" /> : <Icon size={16} aria-hidden="true" />}
          <span className="ws-task-label">{TASK_LABELS[kind]}</span>
          <span className="ws-task-meta">{meta}</span>
        </button>;
      })}</div>
      {busy && <p role="status" className="ws-progress"><LoaderCircle className="animate-spin" size={14} aria-hidden="true" />Đang tạo {TASK_LABELS[busy].toLocaleLowerCase("vi")}… Có thể mất vài chục giây.</p>}
      {notice && !busy && <p role="status" className="ws-muted">{notice}</p>}
      {(error || loadError?.key === key) && <div className="ws-error"><p role="alert">{error || loadError?.text}</p>
        {error409 ? <button type="button" onClick={() => void props.onReloadTree()}>Tải lại cây</button>
          : !current && <button type="button" onClick={() => setReload(value => value + 1)}>Thử tải lại</button>}</div>}
      <details className="ws-cost"><summary>Mỗi lượt tạo có thể tính phí</summary>
        <p>Mỗi lượt tạo gửi nội dung của mục tới dịch vụ AI đã cấu hình. Chọn mục, kéo thả hay mở nguồn không gọi AI. Yêu cầu đã có kết quả sẽ mở lại bản đã lưu.</p></details>
    </section>}

    {tree && node && current && <section className="ws-results" aria-label="Kết quả của mục">
      <h3>Kết quả · {results.length}</h3>
      {!results.length && !busy && <p className="ws-muted">Chưa có kết quả cho mục này. Chọn một tác vụ ở trên.</p>}
      <ul>{busy && <li id="ws-result-pending" className="ws-result ws-result-pending" aria-hidden="true">
        <div className="ws-result-head"><LoaderCircle className="animate-spin" size={14} /><span className="ws-result-title">Đang tạo {TASK_LABELS[busy].toLocaleLowerCase("vi")}…</span></div>
        <div className="ws-skeleton"><span /><span /><span /></div>
      </li>}{results.map(result => {
        const id = resultKey(result), open = openKey === id;
        return <li key={id} id={`ws-result-${id}`} className="ws-result" data-open={open} data-fresh={fresh === id || undefined}
          onAnimationEnd={() => { if (fresh === id) setFresh(null); }}>
          <div className="ws-result-head" draggable
            onDragStart={event => { event.dataTransfer.setData("application/x-scanofy-result", id); event.dataTransfer.effectAllowed = "copy"; }}>
            <GripVertical className="ws-grip" size={14} aria-hidden="true" />
            <button type="button" aria-expanded={open} onClick={() => setOpenKey(open ? null : id)}>
              <span className="ws-result-title">{TASK_LABELS[kindOf(result)]}{!result.is_current ? " · bản cũ" : isPolicyOld(result) ? " · yêu cầu cũ" : ""}</span>
              <span className="ws-result-meta">{resultMeta(result)}</span>
              <ChevronDown size={16} aria-hidden="true" />
            </button>
          </div>
          {open && <ResultBody result={result} onSource={blockId => void props.onRevealSource(node.id, blockId).catch(reason => setError(errorText(reason, "Không thể mở nguồn.")))} />}
        </li>;
      })}</ul>
      <details className="ws-source-chunks">
        <summary>Nội dung nguồn gửi cho AI</summary>
        {current.chunks.status === "ready" ? <>
          <p role="status" className="ws-muted mt-2">Đã chuẩn bị {current.chunks.chunks.length} phần nội dung có nguồn. Đây là nguồn, chưa phải kết quả AI.</p>
          <div className="ws-chunk-list">{current.chunks.chunks.map((chunk, index) => <details key={chunk.id}>
            <summary>Phần {index + 1} · Trang {chunk.page_start}{chunk.page_end !== chunk.page_start ? `–${chunk.page_end}` : ""}</summary>
            <p className="ws-muted mt-1">{chunk.section_title}</p>
            <p className="whitespace-pre-wrap break-words text-sm leading-6">{chunk.text}</p>
            <div className="flex flex-wrap gap-2">{Array.from(new Map(chunk.references.map(ref => [ref.block_id, ref])).values()).map((ref, i) =>
              <button key={ref.block_id} type="button" className="reader-citation text-sm text-info hover:underline"
                onClick={() => void props.onRevealSource(node.id, ref.block_id).catch(reason => setError(errorText(reason, "Không thể mở nguồn.")))}>Nguồn {i + 1} · Trang {ref.page_number}</button>)}</div>
          </details>)}</div>
        </> : current.chunks.status === "empty" ? <p className="ws-muted mt-2">Mục này chưa có chữ để gửi cho AI.</p> : <>
          <p className="ws-muted mt-2">{current.chunks.status === "stale" ? "Cây đã thay đổi; nội dung sẽ được chuẩn bị lại." : "Nội dung được chuẩn bị tự động ở lượt tạo đầu tiên."} Bước này không gọi AI.</p>
          <button type="button" className="ws-link-button" disabled={preparing || !!busy} onClick={() => void prepare()}>{preparing ? "Đang chuẩn bị…" : "Chuẩn bị nội dung nguồn"}</button>
        </>}
        {!!current.chunks.empty_block_count && <p className="ws-muted">{current.chunks.empty_block_count} block không có chữ chưa được đưa vào nội dung AI.</p>}
        {current.chunks.status !== "not_built" && <NodeExportActions chunks={current.chunks} />}
      </details>
    </section>}
  </div>;
}
