import type {
  DocumentRecord,
  DocumentPreviewResponse,
  DocumentStatusResponse,
  UploadResponse,
  ProcessingOptions,
  EngineInfo,
  DocumentJob,
  DocumentTree,
  TreeNodeDetail,
  TreeNodeUpdate,
  NodeChunkSet,
  NodeSummaries,
  NodeSummary,
  NodeLearning,
  LearningKind,
  LearningFeature,
  NodeAnswer,
  SelectionKind,
  SelectionResult,
  SelectionResults,
} from "@/types/documents";

const API_BASE_URL = "/api/backend";

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let message = `Request failed with ${response.status}`;
    try {
      const body = await response.json();
      message = typeof body.detail === "string" ? body.detail : Array.isArray(body.detail)
        ? body.detail.map((item: { msg?: string }) => item.msg ?? "Dữ liệu không hợp lệ").join("; ") : message;
    } catch {
      message = response.statusText || message;
    }
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function deleteDocument(documentId: string): Promise<void> {
  return request<void>(`/documents/${documentId}`, { method: "DELETE" });
}

export async function uploadDocument(file: File, options?: ProcessingOptions): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (options) {
    formData.append("engine", options.engine);
    formData.append("content_hint", options.content_hint);
    if (options.fallback_engine) formData.append("fallback_engine", options.fallback_engine);
  }

  return request<UploadResponse>("/documents/upload", {
    method: "POST",
    body: formData,
  });
}

export function getEngineCatalog(): Promise<EngineInfo[]> {
  return request<EngineInfo[]>("/documents/engines", { cache: "no-store" });
}

export function getDocumentJobs(id: string): Promise<DocumentJob[]> {
  return request<DocumentJob[]>(`/documents/${id}/jobs`, { cache: "no-store" });
}

export function reprocessDocument(id: string, options: ProcessingOptions): Promise<DocumentStatusResponse> {
  return request<DocumentStatusResponse>(`/documents/${id}/reprocess`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(options),
  });
}

export async function getDocumentStatus(
  documentId: string,
): Promise<DocumentStatusResponse> {
  return request<DocumentStatusResponse>(`/documents/${documentId}/status`, {
    cache: "no-store",
  });
}

export async function listDocuments(): Promise<DocumentRecord[]> {
  return request<DocumentRecord[]>("/documents", {
    cache: "no-store",
  });
}

export async function getDocumentPreview(
  documentId: string,
): Promise<DocumentPreviewResponse> {
  return request<DocumentPreviewResponse>(`/documents/${documentId}/preview`, {
    cache: "no-store",
  });
}

export function getDocumentFileUrl(documentId: string): string {
  return `${API_BASE_URL}/documents/${documentId}/file`;
}

export function retryDocument(documentId: string): Promise<DocumentStatusResponse> {
  return request<DocumentStatusResponse>(`/documents/${documentId}/retry`, { method: "POST" });
}

export type BlockCorrectionUpdate = {
  block_id: string;
  parse_run_id: string | null;
  source_fingerprint: string;
  expected_revision: number;
  corrected_text: string | null;
  corrected_block_type: string | null;
};

export function saveBlockCorrection(documentId: string, update: BlockCorrectionUpdate): Promise<DocumentPreviewResponse> {
  return request<DocumentPreviewResponse>(`/documents/${documentId}/block-corrections`, {
    method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(update),
  });
}

export async function getDocumentTree(id: string, signal?: AbortSignal): Promise<DocumentTree> {
  const tree = await request<DocumentTree>(`/documents/${id}/tree`, { cache: "no-store", signal });
  if (tree.document_id !== id || !["not_built", "ready", "stale"].includes(tree.status) || !Array.isArray(tree.nodes)) {
    throw new Error("Chưa thể tải cây nội dung.");
  }
  return tree;
}

export function buildDocumentTree(id: string, fingerprint: string, discardManualEdits = false): Promise<DocumentTree> {
  return request<DocumentTree>(`/documents/${id}/tree/build`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_source_fingerprint: fingerprint, discard_manual_edits: discardManualEdits }),
  });
}

export function getTreeNode(id: string, nodeId: string, signal?: AbortSignal): Promise<TreeNodeDetail> {
  return request<TreeNodeDetail>(`/documents/${id}/tree/nodes/${encodeURIComponent(nodeId)}`, { cache: "no-store", signal });
}

export function updateTreeNode(id: string, nodeId: string, update: TreeNodeUpdate): Promise<DocumentTree> {
  return request<DocumentTree>(`/documents/${id}/tree/nodes/${encodeURIComponent(nodeId)}`, {
    method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(update),
  });
}

export function getNodeChunks(id: string, nodeId: string, signal?: AbortSignal): Promise<NodeChunkSet> {
  return request<NodeChunkSet>(`/documents/${id}/tree/nodes/${encodeURIComponent(nodeId)}/chunks`, { cache: "no-store", signal });
}

export function buildNodeChunks(id: string, nodeId: string, sourceFingerprint: string, treeFingerprint: string): Promise<NodeChunkSet> {
  return request<NodeChunkSet>(`/documents/${id}/tree/nodes/${encodeURIComponent(nodeId)}/chunks/build`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_source_fingerprint: sourceFingerprint, expected_tree_fingerprint: treeFingerprint }),
  });
}

export function getNodeSummaries(id: string, nodeId: string, signal?: AbortSignal): Promise<NodeSummaries> {
  return request<NodeSummaries>(`/documents/${id}/tree/nodes/${encodeURIComponent(nodeId)}/summaries`, { cache: "no-store", signal });
}

export function buildNodeSummary(chunks: NodeChunkSet): Promise<NodeSummary> {
  return request<NodeSummary>(`/documents/${chunks.document_id}/tree/nodes/${encodeURIComponent(chunks.node_id)}/summaries/build`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_source_fingerprint: chunks.source_fingerprint,
      expected_tree_fingerprint: chunks.tree_fingerprint, expected_chunk_set_id: chunks.set_id, max_chars: chunks.max_chars }),
  });
}

export function getNodeLearning(id: string, nodeId: string, signal?: AbortSignal): Promise<NodeLearning> {
  return request<NodeLearning>(`/documents/${id}/tree/nodes/${encodeURIComponent(nodeId)}/learning`, { cache: "no-store", signal });
}

export function buildNodeLearning(chunks: NodeChunkSet, kind: LearningKind, targetLanguage: "en" | "vi", itemCount: number): Promise<LearningFeature> {
  return request<LearningFeature>(`/documents/${chunks.document_id}/tree/nodes/${encodeURIComponent(chunks.node_id)}/learning/build`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
      expected_source_fingerprint: chunks.source_fingerprint, expected_tree_fingerprint: chunks.tree_fingerprint,
      expected_chunk_set_id: chunks.set_id, max_chars: chunks.max_chars, kind, target_language: targetLanguage, item_count: itemCount,
    }),
  });
}

/** Ask about one section, tutor-style: general knowledge plus the section, with citations for what comes from it. Not stored; each call may be billed. */
export function askNode(chunks: NodeChunkSet, question: string, history: { question: string; answer: string }[] = []): Promise<NodeAnswer> {
  return request<NodeAnswer>(`/documents/${chunks.document_id}/tree/nodes/${encodeURIComponent(chunks.node_id)}/ask`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
      expected_source_fingerprint: chunks.source_fingerprint, expected_tree_fingerprint: chunks.tree_fingerprint,
      expected_chunk_set_id: chunks.set_id, max_chars: chunks.max_chars, question, history }),
  });
}

/** Every current quiz and flashcard set of the document, for review. No AI call. */
export function getReviewCards(id: string, signal?: AbortSignal): Promise<LearningFeature[]> {
  return request<LearningFeature[]>(`/documents/${id}/review-cards`, { cache: "no-store", signal });
}

async function downloadExport(path: string, format: "markdown" | "json") {
  const response = await fetch(`${API_BASE_URL}${path}`, { cache: "no-store" });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new ApiError(typeof data.detail === "string" ? data.detail : "Chưa xuất được nội dung. Hãy thử lại.", response.status);
  }
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = `scanofy-export.${format === "json" ? "json" : "md"}`;
  document.body.append(anchor); anchor.click(); anchor.remove();
  // Leave the blob alive while the browser starts its download.
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function exportNode(chunks: NodeChunkSet, format: "markdown" | "json") {
  const query = new URLSearchParams({ expected_source_fingerprint: chunks.source_fingerprint,
    expected_tree_fingerprint: chunks.tree_fingerprint, format });
  return downloadExport(`/documents/${chunks.document_id}/tree/nodes/${encodeURIComponent(chunks.node_id)}/export?${query}`, format);
}

export function exportLearning(feature: LearningFeature, format: "markdown" | "json") {
  return downloadExport(`/documents/${feature.document_id}/learning/${encodeURIComponent(feature.id)}/export?format=${format}`, format);
}

export function exportSummary(summary: NodeSummary, format: "markdown" | "json") {
  return downloadExport(`/documents/${summary.document_id}/summaries/${encodeURIComponent(summary.id)}/export?format=${format}`, format);
}

export function listSelectionResults(documentId: string, signal?: AbortSignal): Promise<SelectionResults> {
  return request<SelectionResults>(`/documents/${documentId}/selection-ai`, { signal });
}

/** Reopens a saved result for free; otherwise one paid call on exactly these blocks. */
export function buildSelectionResult(documentId: string, sourceFingerprint: string, blockIds: string[], kind: SelectionKind, targetLanguage: "en" | "vi" = "en"): Promise<SelectionResult> {
  return request<SelectionResult>(`/documents/${documentId}/selection-ai/build`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ block_ids: blockIds, kind, target_language: targetLanguage, expected_source_fingerprint: sourceFingerprint }),
  });
}
