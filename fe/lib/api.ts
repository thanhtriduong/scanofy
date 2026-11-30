import type {
  DocumentRecord,
  DocumentPreviewResponse,
  DocumentStatusResponse,
  UploadResponse,
  ProcessingOptions,
  EngineInfo,
  DocumentJob,
} from "@/types/documents";

const API_BASE_URL = "/api/backend";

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
      message = body.detail ?? message;
    } catch {
      message = response.statusText || message;
    }
    throw new Error(message);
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
