"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { ChevronDown, ChevronRight, FileText, ListTree, LoaderCircle, RefreshCw, Pencil } from "lucide-react";

import { ApiError, buildDocumentTree, getDocumentTree, getTreeNode, updateTreeNode } from "@/lib/api";
import { TreeNodeEditor } from "@/components/reader/tree-node-editor";
import { NodeChunkPanel } from "@/components/reader/node-chunk-panel";
import type { DocumentPreviewResponse, DocumentTree, DocumentTreeNode, TreeNodeDetail, TreeNodeUpdate } from "@/types/documents";

type Props = {
  preview: DocumentPreviewResponse;
  selectedBlockId: string | null;
  onNavigate: (detail: TreeNodeDetail, blockId?: string) => void;
  onRefreshPreview: () => Promise<void>;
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

export function DocumentTreePanel({ preview, selectedBlockId, onNavigate, onRefreshPreview, children }: Props) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [action, setAction] = useState<{ preview: DocumentPreviewResponse } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ preview: DocumentPreviewResponse; tree: DocumentTree; node: DocumentTreeNode } | null>(null);
  const [lastEdited, setLastEdited] = useState<string | null>(null);
  const [chosenNodeId, setChosenNodeId] = useState<string | null>(null);
  const generation = useRef(0);
  const navigation = useRef<AbortController | null>(null);
  const id = preview.document.id;
  const current = result?.preview === preview && result.revision === revision ? result : null;
  const tree = current?.tree ?? null;
  const ready = tree?.status === "ready" && tree.source_output_id === (preview.parse_run_id ?? null);
  const building = action?.preview === preview;
  const activeEditing = editing?.preview === preview ? editing : null;
  const chosenNode = ready ? tree?.nodes.find((node) => node.id === chosenNodeId) : null;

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
      setChosenNodeId(node.id);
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
    <section aria-label="Cây nội dung" className="border-b border-border p-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-sm font-semibold"><ListTree className="h-4 w-4 text-primary" aria-hidden="true" />Cây nội dung</h2>
        {ready && <button type="button" aria-label="Tải lại cây nội dung" disabled={!!activeEditing}
          onClick={() => { setNotice(null); setRevision((r) => r+1); }}
          className="grid h-8 w-8 place-items-center rounded-md text-muted-foreground hover:bg-surface disabled:opacity-40">
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
        </button>}
      </div>
      {!current && <p role="status" className="mt-3 flex items-center gap-2 text-xs text-muted-foreground"><LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />Đang tải cây nội dung…</p>}
      {current?.error && <div className="mt-3 text-sm"><p role="alert">{current.error}</p><button type="button" onClick={() => setRevision((r) => r+1)} className="mt-2 text-primary hover:underline">Thử tải lại cây</button></div>}
      {tree && !ready && <div className="mt-2">
        <p className="text-xs leading-5 text-muted-foreground">{tree.status === "not_built" ? "Tạo cây để đọc theo chương, mục và nội dung nguồn." : "Nội dung đã thay đổi. Cập nhật cây để dùng đúng nguồn hiện tại."}</p>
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
        <TreeList key={tree.tree_fingerprint ?? `${tree.source_fingerprint}:${tree.builder_version}`} tree={tree}
          focusNodeId={lastEdited} editing={!!activeEditing} selectedBlockId={selectedBlockId} opening={opening}
          onEdit={(node) => { setEditing({ preview, tree, node }); setNotice(null); }} onNavigate={(node) => void navigate(node)} />
        {tree.has_manual_edits && <p className="mt-2 text-xs text-muted-foreground">Đã chỉnh cây · Lần {tree.tree_revision}</p>}
        {tree.warnings.includes("no_headings_detected") && <p className="mt-2 text-xs leading-5 text-muted-foreground">Chưa nhận thấy tiêu đề; nội dung đang được xếp theo thứ tự nguồn.</p>}
        {tree.warnings.includes("heuristic_heading_levels_need_review") && <p className="mt-2 text-xs leading-5 text-muted-foreground">Một số cấp mục cần được đối chiếu với bản gốc.</p>}
      </>}
      {activeEditing && <TreeNodeEditor key={`${activeEditing.node.id}:${activeEditing.tree.tree_fingerprint}`}
        tree={activeEditing.tree} node={activeEditing.node} onSave={saveNode} onCancel={() => setEditing(null)} onReload={reloadAfterEdit} errorMessage={message} />}
      {!activeEditing && ready && tree && chosenNode && <NodeChunkPanel key={`${tree.tree_fingerprint}:${chosenNode.id}`}
        tree={tree} node={chosenNode} onSource={(blockId) => void navigate(chosenNode, blockId)} onReload={reloadAfterEdit} />}
      {notice && <p role="alert" className="mt-3 text-sm text-danger">{notice}</p>}
    </section>
    {children(!!ready)}
  </>;
}

function TreeList({ tree, selectedBlockId, opening, onNavigate, onEdit, focusNodeId, editing }: {
  tree: DocumentTree; selectedBlockId: string | null; opening: string | null; onNavigate: (node: DocumentTreeNode) => void;
  onEdit: (node: DocumentTreeNode) => void; focusNodeId: string | null; editing: boolean;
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
  function row(node: DocumentTreeNode): ReactNode {
    const nested = children.get(node.id) ?? [];
    const open = expanded.has(node.id);
    const selected = !!selectedBlockId && node.block_ids.includes(selectedBlockId);
    const pages = node.page_start === null ? "" : `Trang ${node.page_start}${node.page_end !== node.page_start ? `–${node.page_end}` : ""}`;
    return <li key={node.id}>
      <div className={`flex items-start gap-1 rounded-md ${selected ? "bg-info-soft text-primary" : "hover:bg-surface"}`}>
        {nested.length ? <button type="button" aria-expanded={open} aria-label={`${open ? "Thu gọn" : "Mở rộng"} ${node.title}`}
          onClick={() => setExpanded((current) => { const next = new Set(current); if (next.has(node.id)) next.delete(node.id); else next.add(node.id); return next; })}
          className="mt-1 grid h-8 w-7 shrink-0 place-items-center rounded-md hover:bg-muted">
          {open ? <ChevronDown className="h-4 w-4" aria-hidden="true" /> : <ChevronRight className="h-4 w-4" aria-hidden="true" />}
        </button> : <FileText className="ml-1 mt-3 h-3.5 w-5 shrink-0 text-muted-foreground" aria-hidden="true" />}
        <button type="button" onClick={() => onNavigate(node)} aria-current={selected ? "location" : undefined} aria-busy={opening === node.id}
          className="min-w-0 flex-1 rounded-md px-1 py-2 text-left focus-visible:outline-2 focus-visible:outline-primary">
          <span className={`line-clamp-2 break-words text-sm ${node.node_type === "block" ? "font-normal" : "font-medium"}`}>{node.title}</span>
          <span className="mt-0.5 block text-xs text-muted-foreground">{opening === node.id ? "Đang mở nguồn…" : pages}</span>
        </button>
        <button type="button" aria-label={`Sửa mục ${node.title}`} disabled={editing} onClick={() => onEdit(node)}
          className="mt-1 grid h-8 w-7 shrink-0 place-items-center rounded-md text-muted-foreground hover:bg-muted disabled:opacity-30">
          <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
      {!!nested.length && open && <ul className="ml-3 border-l border-border pl-2">{nested.map(row)}</ul>}
    </li>;
  }
  return <nav aria-label="Cây nội dung" className="max-h-80 overflow-y-auto overscroll-contain"><ul>{(children.get(null) ?? []).map(row)}</ul></nav>;
}
