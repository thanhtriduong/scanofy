"use client";

import { useId, useState, type FormEvent } from "react";
import { LoaderCircle } from "lucide-react";
import { ApiError } from "@/lib/api";
import type { DocumentTree, DocumentTreeNode, TreeNodeUpdate } from "@/types/documents";

export function TreeNodeEditor({ tree, node, onSave, onCancel, onReload, errorMessage }: {
  tree: DocumentTree; node: DocumentTreeNode;
  onSave: (update: TreeNodeUpdate) => Promise<void>;
  onCancel: () => void; onReload: () => Promise<void>; errorMessage: (reason: unknown) => string;
}) {
  const fieldId = useId();
  const [title, setTitle] = useState(node.title);
  const [parentId, setParentId] = useState(node.parent_id ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  const branch = new Set([node.id]);
  for (const item of tree.nodes) if (item.parent_id && branch.has(item.parent_id)) branch.add(item.id);
  const parents = tree.nodes.filter((candidate) => candidate.node_type !== "block" && !branch.has(candidate.id)
    && tree.nodes.every((item) => !branch.has(item.id) || candidate.level + 1 + item.level - node.level <= (item.node_type === "block" ? 7 : 6)));
  const nextLevel = node.parent_id === null ? 0 : (parents.find((item) => item.id === parentId)?.level ?? 0) + 1;
  async function save(event: FormEvent) {
    event.preventDefault();
    if (!title.trim() || !tree.tree_fingerprint || saving) return;
    setSaving(true); setError(null); setConflict(false);
    try {
      await onSave({ expected_source_fingerprint: tree.source_fingerprint, expected_tree_fingerprint: tree.tree_fingerprint,
        title: title.trim(), parent_id: node.parent_id === null ? null : parentId });
    } catch (reason) {
      setError(errorMessage(reason));
      setConflict(reason instanceof ApiError && reason.status === 409 && !reason.message.includes("dependent"));
    } finally { setSaving(false); }
  }
  return <form aria-label="Chỉnh mục trong cây" onSubmit={(event) => void save(event)}
    onKeyDown={(event) => { if (event.key === "Escape" && !saving) onCancel(); }}
    className="mt-3 space-y-3 rounded-lg border border-primary/25 bg-surface p-3">
    <h3 className="text-sm font-semibold">Chỉnh mục trong cây</h3>
    <div>
      <label htmlFor={`${fieldId}-title`} className="block text-xs font-medium">Tên mục</label>
      <input id={`${fieldId}-title`} autoFocus value={title} onChange={(event) => setTitle(event.target.value)} required maxLength={512} disabled={saving}
        className="mt-1 w-full rounded-md border border-border bg-background px-2 py-2 text-sm" />
    </div>
    {node.parent_id === null ? <p className="text-xs text-muted-foreground">Gốc tài liệu · Cấp 0</p> : <>
      <div>
        <label htmlFor={`${fieldId}-parent`} className="block text-xs font-medium">Mục cha</label>
        <select id={`${fieldId}-parent`} value={parentId} onChange={(event) => setParentId(event.target.value)} disabled={saving}
          className="mt-1 w-full rounded-md border border-border bg-background px-2 py-2 text-sm">
          {parents.map((item) => <option key={item.id} value={item.id}>{`${"— ".repeat(item.level)}${item.title}`}</option>)}
        </select>
      </div>
      <p className="text-xs text-muted-foreground">Cấp sau khi lưu: {nextLevel}. Chọn mục cha để chuyển cả nhánh.</p>
    </>}
    <p className="text-xs leading-5 text-muted-foreground">Tên chỉ dùng trong cây. Nội dung và liên kết về bản gốc được giữ nguyên.</p>
    {error && <div role="alert" className="text-sm text-danger"><p>{error}</p>
      {conflict && <><p className="mt-1 text-xs">Thay đổi bạn nhập vẫn được giữ trong biểu mẫu.</p><button type="button" onClick={() => void onReload()} className="mt-2 font-medium underline">Tải lại cây để xem bản mới</button></>}
    </div>}
    <div className="flex gap-2">
      <button type="submit" disabled={saving || !title.trim()} className="scanofy-control inline-flex min-h-9 items-center gap-2 bg-primary px-3 text-sm text-primary-foreground disabled:opacity-50">
        {saving && <LoaderCircle className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}{saving ? "Đang lưu…" : "Lưu mục"}
      </button>
      <button type="button" onClick={onCancel} disabled={saving} className="scanofy-control min-h-9 border border-border px-3 text-sm disabled:opacity-50">Hủy</button>
    </div>
  </form>;
}
