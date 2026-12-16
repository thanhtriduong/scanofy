"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { ChevronDown, ChevronRight, ListTree, LoaderCircle, RefreshCw, Pencil, Search } from "lucide-react";

import { ApiError, buildDocumentTree, getDocumentTree, getTreeNode, updateTreeNode } from "@/lib/api";
import { TreeNodeEditor } from "@/components/reader/tree-node-editor";
import { sectionStatus, STATUS_LABEL, useStudy } from "@/lib/study-progress";
import type { DocumentPreviewResponse, DocumentTree, DocumentTreeNode, TreeNodeDetail, TreeNodeUpdate } from "@/types/documents";

type Props = {
  preview: DocumentPreviewResponse;
  selectedBlockId: string | null;
  onNavigate: (detail: TreeNodeDetail, blockId?: string) => void;
  onRefreshPreview: () => Promise<void>;
  /** Reports the tree that matches the current source, or null while none is usable. */
  onTree: (tree: DocumentTree | null) => void;
  scopeNodeId: string | null;
  resultCounts: Record<string, number>;
  children: (ready: boolean) => ReactNode;
};
type Result = { preview: DocumentPreviewResponse; revision: number; tree: DocumentTree | null; error: string | null };

function message(reason: unknown) {
  if (reason instanceof ApiError && reason.status === 409) {
    if (reason.message.includes("Tree changed")) return "Cây đã được chỉnh ở nơi khác. Hãy tải lại cây trước khi tiếp tục.";
    return reason.message.includes("dependent")
      ? "Cây đang được dùng bởi nội dung đã tạo nên chưa thể dựng lại."
      : "Nguồn đã thay đổi. Hãy cập nhật cây trước khi mở mục này.";
  }
  return reason instanceof Error ? reason.message : "Chưa thể tải cây nội dung. Hãy thử lại.";
}

export function DocumentTreePanel({ preview, selectedBlockId, onNavigate, onRefreshPreview, onTree, scopeNodeId, resultCounts, children }: Props) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [action, setAction] = useState<{ preview: DocumentPreviewResponse } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ preview: DocumentPreviewResponse; tree: DocumentTree; node: DocumentTreeNode } | null>(null);
  const [lastEdited, setLastEdited] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const generation = useRef(0);
  const navigation = useRef<AbortController | null>(null);
  const id = preview.document.id;
  const current = result?.preview === preview && result.revision === revision ? result : null;
  const tree = current?.tree ?? null;
  const ready = tree?.status === "ready" && tree.source_output_id === (preview.parse_run_id ?? null);
  const building = action?.preview === preview;
  const activeEditing = editing?.preview === preview ? editing : null;
  const usable = ready && tree ? tree : null;
  useEffect(() => { onTree(usable); }, [usable, onTree]);

  useEffect(() => {
    const controller = new AbortController();
    const token = ++generation.current;
    getDocumentTree(id, controller.signal).then(async (tree) => {
      if (!controller.signal.aborted && token === generation.current && tree.source_output_id !== (preview.parse_run_id ?? null)) {
        await onRefreshPreview();
        return;
      }
      if (!controller.signal.aborted && token === generation.current) setResult({ preview, revision, tree, error: null });
    }).catch((reason) => {
      if (!controller.signal.aborted && token === generation.current) setResult({ preview, revision, tree: null, error: message(reason) });
    });
    return () => { controller.abort(); navigation.current?.abort(); generation.current = token + 1; };
  }, [id, preview, revision, onRefreshPreview]);

  async function build() {
    if (!tree || building) return;
    const request = { preview };
    const token = generation.current;
    setAction(request);
    setNotice(null);
    navigation.current?.abort();
    try {
      const updated = await buildDocumentTree(id, tree.source_fingerprint, tree.status === "stale" && tree.has_manual_edits);
      if (token === generation.current) {
        if (updated.source_output_id !== (preview.parse_run_id ?? null)) await onRefreshPreview();
        else setResult({ preview, revision, tree: updated, error: null });
      }
    } catch (reason) {
      if (token === generation.current) {
        setNotice(message(reason));
        if (reason instanceof ApiError && reason.status === 409 && !reason.message.includes("dependent")) {
          try { await onRefreshPreview(); } catch (refreshError) { setNotice(message(refreshError)); }
        }
      }
    } finally { setAction((current) => current === request ? null : current); }
  }

  async function navigate(node: DocumentTreeNode, blockId?: string) {
    if (!tree || !ready || building) return;
    navigation.current?.abort();
    const controller = new AbortController();
    navigation.current = controller;
    const token = generation.current;
    setOpening(node.id);
    setNotice(null);
    try {
      const detail = await getTreeNode(id, node.id, controller.signal);
      if (controller.signal.aborted || token !== generation.current) return;
      if (detail.source_fingerprint !== tree.source_fingerprint) throw new ApiError("Source changed", 409);
      if (detail.tree_fingerprint !== tree.tree_fingerprint) throw new ApiError("Tree changed", 409);
      onNavigate(detail, blockId);
    } catch (reason) {
      if (!controller.signal.aborted && token === generation.current) {
        setNotice(message(reason));
        if (reason instanceof ApiError && reason.status === 409 && !activeEditing) {
          try { await onRefreshPreview(); } catch (refreshError) { setNotice(message(refreshError)); }
        }
      }
    } finally { if (navigation.current === controller) setOpening(null); }
  }

  async function saveNode(update: TreeNodeUpdate) {
    if (!activeEditing) return;
    const token = generation.current;
    const updated = await updateTreeNode(id, activeEditing.node.id, update);
    if (token === generation.current) {
      setResult({ preview, revision, tree: updated, error: null });
      setLastEdited(activeEditing.node.id);
      setEditing(null);
      setNotice(null);
    }
  }

  async function reloadAfterEdit() {
    setEditing(null); setNotice(null);
    try { await onRefreshPreview(); } catch (reason) { setNotice(message(reason)); }
  }

  return <>
    <section aria-label="Cây nội dung" className="ws-tree-section">
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><ListTree className="h-4 w-4 text-primary" aria-hidden="true" />Cây nội dung</h3>
        {ready && <button type="button" aria-label="Tải lại cây nội dung" disabled={!!activeEditing}
          onClick={() => { setNotice(null); setRevision((r) => r+1); }}
          className="grid h-8 w-8 place-items-center rounded-md text-muted-foreground hover:bg-surface disabled:opacity-40">
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
        </button>}
      </div>
      {!current && <p role="status" className="mt-3 flex items-center gap-2 text-xs text-muted-foreground"><LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />Đang tải cây nội dung…</p>}
      {current?.error && <div className="mt-3 text-sm"><p role="alert">{current.error}</p><button type="button" onClick={() => setRevision((r) => r+1)} className="mt-2 text-primary hover:underline">Thử tải lại cây</button></div>}
      {tree && !ready && <div className="mt-2">
        <p className="text-xs leading-5 text-muted-foreground">{tree.status === "not_built" ? "Tạo cây để đọc theo chương, mục và nội dung nguồn."
          : tree.built_source_fingerprint === tree.source_fingerprint ? "Cách dựng cây đã được nâng cấp. Dựng lại cây để dùng các công cụ AI."
          : "Nội dung đã thay đổi. Cập nhật cây để dùng đúng nguồn hiện tại."}</p>
        {tree.status === "stale" && tree.has_manual_edits && <p className="mt-2 text-xs leading-5 text-muted-foreground">Dựng lại từ nguồn mới sẽ thay các tên mục và vị trí bạn đã chỉnh trong cây cũ.</p>}
        <button type="button" onClick={() => void build()} disabled={building || tree.block_count === 0}
          className="scanofy-control mt-3 inline-flex min-h-9 items-center gap-2 bg-primary px-3 text-sm font-medium text-primary-foreground disabled:opacity-50">
          {building && <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
          {building ? "Đang dựng cây…" : tree.status === "not_built" ? "Dựng cây nội dung" : tree.has_manual_edits ? "Dựng lại từ nguồn mới" : "Cập nhật cây"}
        </button>
        {tree.block_count === 0 && <p className="mt-2 text-xs text-muted-foreground">Chưa có nội dung nguồn để dựng cây.</p>}
      </div>}
      {ready && tree && <>
        <p className="mb-2 mt-1 text-xs text-muted-foreground">{tree.heading_count} mục · {tree.block_count} block nguồn</p>
        <StudySummary tree={tree} />
        <label className="ws-filter"><span className="sr-only">Lọc mục</span><Search size={15} aria-hidden="true" />
          <input type="search" value={filter} onChange={event => setFilter(event.target.value)} placeholder="Lọc mục" /></label>
        <TreeList key={tree.tree_fingerprint ?? `${tree.source_fingerprint}:${tree.builder_version}`} tree={tree} filter={filter}
          scopeNodeId={scopeNodeId} resultCounts={resultCounts}
          focusNodeId={lastEdited} editing={!!activeEditing} selectedBlockId={selectedBlockId} opening={opening}
          onEdit={(node) => { setEditing({ preview, tree, node }); setNotice(null); }} onNavigate={(node) => void navigate(node)} />
        {tree.has_manual_edits && <p className="mt-2 text-xs text-muted-foreground">Đã chỉnh cây · Lần {tree.tree_revision}</p>}
        {tree.warnings.includes("no_headings_detected") && <p className="mt-2 text-xs leading-5 text-muted-foreground">Chưa nhận thấy tiêu đề; nội dung đang được xếp theo thứ tự nguồn.</p>}
        {tree.warnings.includes("heuristic_heading_levels_need_review") && <p className="mt-2 text-xs leading-5 text-muted-foreground">Một số cấp mục cần được đối chiếu với bản gốc.</p>}
      </>}
      {activeEditing && <TreeNodeEditor key={`${activeEditing.node.id}:${activeEditing.tree.tree_fingerprint}`}
        tree={activeEditing.tree} node={activeEditing.node} onSave={saveNode} onCancel={() => setEditing(null)} onReload={reloadAfterEdit} errorMessage={message} />}
      {notice && <p role="alert" className="mt-3 text-sm text-danger">{notice}</p>}
    </section>
    {children(!!ready)}
  </>;
}

const fold = (value: string) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLocaleLowerCase("vi");

function TreeList({ tree, selectedBlockId, opening, onNavigate, onEdit, focusNodeId, editing, filter, scopeNodeId, resultCounts }: {
  tree: DocumentTree; selectedBlockId: string | null; opening: string | null; onNavigate: (node: DocumentTreeNode) => void;
  onEdit: (node: DocumentTreeNode) => void; focusNodeId: string | null; editing: boolean;
  filter: string; scopeNodeId: string | null; resultCounts: Record<string, number>;
}) {
  const [expanded, setExpanded] = useState(() => {
    const initial = new Set(tree.root_id ? [tree.root_id] : []);
    const indexed = new Map(tree.nodes.map((node) => [node.id, node]));
    let current = focusNodeId ? indexed.get(focusNodeId) : undefined;
    while (current) { initial.add(current.id); current = current.parent_id ? indexed.get(current.parent_id) : undefined; }
    return initial;
  });
  const children = new Map<string | null, DocumentTreeNode[]>();
  for (const node of tree.nodes) {
    const list = children.get(node.parent_id) ?? [];
    list.push(node);
    children.set(node.parent_id, list);
  }
  // A filter keeps every match and the ancestors that lead to it, expanded.
  const query = fold(filter.trim());
  const shown = new Set<string>();
  if (query) {
    const indexed = new Map(tree.nodes.map((node) => [node.id, node]));
    for (const node of tree.nodes) if (fold(node.title).includes(query)) {
      let current: DocumentTreeNode | undefined = node;
      while (current && !shown.has(current.id)) { shown.add(current.id); current = current.parent_id ? indexed.get(current.parent_id) : undefined; }
    }
  }
  const study = useStudy(tree.document_id);
  function row(node: DocumentTreeNode, depth: number): ReactNode {
    if (query && !shown.has(node.id)) return null;
    const nested = children.get(node.id) ?? [];
    const open = query ? true : expanded.has(node.id);
    const scoped = node.id === scopeNodeId;
    const selected = scoped || (!!selectedBlockId && node.block_ids.includes(selectedBlockId));
    const count = resultCounts[node.id] ?? 0;
    const status = node.node_type === "block" ? null : sectionStatus(study, node.id);
    const pages = node.page_start === null ? "" : `${node.page_start}${node.page_end !== node.page_start ? `–${node.page_end}` : ""}`;
    // Depth drives weight and tone: chapters read first, sections next, source blocks recede.
    const tier = node.node_type === "block" ? "block" : depth <= 1 ? "1" : depth === 2 ? "2" : "3";
    return <li key={node.id}>
      <div className="ws-tree-row" data-tier={tier} data-selected={selected || undefined}>
        {nested.length ? <button type="button" aria-expanded={open} aria-label={`${open ? "Thu gọn" : "Mở rộng"} ${node.title}`}
          onClick={() => setExpanded((current) => { const next = new Set(current); if (next.has(node.id)) next.delete(node.id); else next.add(node.id); return next; })}
          className="ws-tree-toggle">
          {open ? <ChevronDown size={14} aria-hidden="true" /> : <ChevronRight size={14} aria-hidden="true" />}
        </button> : <span className="ws-tree-leaf" aria-hidden="true" />}
        <button type="button" onClick={() => onNavigate(node)} aria-current={scoped ? "true" : selected ? "location" : undefined} aria-busy={opening === node.id}
          draggable data-tree-node={node.id}
          onDragStart={event => { event.dataTransfer.setData("application/x-scanofy-node", node.id); event.dataTransfer.setData("text/plain", node.title); event.dataTransfer.effectAllowed = "copy"; }}
          className="ws-tree-label">
          {status && <span className="ws-study-dot" data-status={status} title={STATUS_LABEL[status]} aria-hidden="true" />}
          {status && status !== "unread" && <span className="sr-only">{STATUS_LABEL[status]}: </span>}
          <span className="ws-tree-title" title={node.title}>{node.title}</span>
          {count > 0 && <span className="ws-tree-count"><span className="sr-only"> · </span>{count}<span className="sr-only"> kết quả AI</span></span>}
          {opening === node.id
            ? <span className="ws-tree-pages"> Đang mở…</span>
            : pages && <span className="ws-tree-pages"><span className="sr-only"> Trang </span>{pages}</span>}
        </button>
        <button type="button" aria-label={`Sửa mục ${node.title}`} disabled={editing} onClick={() => onEdit(node)} className="ws-tree-edit">
          <Pencil size={13} aria-hidden="true" />
        </button>
      </div>
      {!!nested.length && open && <ul className="ws-tree-children">{nested.map(child => row(child, depth + 1))}</ul>}
    </li>;
  }
  const rows = (children.get(null) ?? []).map(node => row(node, 0));
  return <nav aria-label="Cây nội dung"><ul>{rows}</ul>{query && !shown.size && <p className="px-2 py-3 text-xs text-muted-foreground">Không có mục khớp “{filter.trim()}”.</p>}</nav>;
}

/** How far the reader is through this document's sections, from their own study record in this browser. */
function StudySummary({ tree }: { tree: DocumentTree }) {
  const study = useStudy(tree.document_id);
  const sections = tree.nodes.filter(node => node.node_type !== "block" && node.id !== tree.root_id);
  if (!sections.length) return null;
  const mastered = sections.filter(node => sectionStatus(study, node.id) === "mastered").length;
  const read = sections.filter(node => sectionStatus(study, node.id) !== "unread").length;
  return <div className="ws-study-summary" aria-label="Tiến độ học">
    <div className="ws-study-bar" aria-hidden="true"><span className="is-read" style={{ width: `${read / sections.length * 100}%` }} /><span className="is-mastered" style={{ width: `${mastered / sections.length * 100}%` }} /></div>
    <p>Đã đọc {read}/{sections.length} mục · nắm bài {mastered}</p>
  </div>;
}
