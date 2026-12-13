"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { FileText, Plus, RefreshCw } from "lucide-react";
import { AppSidebar } from "@/components/shell/app-sidebar";
import { UploadPanel } from "@/components/library/upload-panel";
import { DocumentCard } from "@/components/library/document-card";
import { deleteDocument, listDocuments, uploadDocument } from "@/lib/api";
import type { DocumentRecord } from "@/types/documents";
import { defaultProcessingOptions } from "@/components/library/processing-options-fields";

export function LibraryWorkspace() {
  const router = useRouter();
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [showUpload, setShowUpload] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [options, setOptions] = useState(defaultProcessingOptions);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  async function removeDocument(doc: DocumentRecord) {
    if (!window.confirm(`Xóa “${doc.filename}”? File gốc, kết quả phân tích và dữ liệu liên quan sẽ bị xóa vĩnh viễn.`)) return;
    setDeletingId(doc.id);
    try {
      await deleteDocument(doc.id);
      setDocuments((current) => current.filter((item) => item.id !== doc.id));
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể xóa tài liệu.");
    } finally { setDeletingId(null); }
  }
  const refresh = useCallback(async () => {
    try { setDocuments(await listDocuments()); setError(null); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Không thể tải thư viện."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => {
    const initial = window.setTimeout(() => void refresh(), 0);
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => { window.clearTimeout(initial); window.clearInterval(timer); };
  }, [refresh]);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || uploading) return;
    setUploading(true); setError(null);
    try {
      const result = await uploadDocument(file, options);
      router.push(`/documents/${result.document.id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không thể tải tài liệu lên.");
      setUploading(false);
    }
  }
  const visible = documents.filter((doc) =>
    doc.filename.toLocaleLowerCase().includes(query.toLocaleLowerCase()) &&
    (filter === "all" || (filter === "ready" ? ["parsed", "completed"].includes(doc.status) : filter === "failed" ? doc.status === "failed" : !["parsed", "completed", "failed"].includes(doc.status))),
  );

  return (
    <div className="application-shell min-h-screen bg-background">
      <AppSidebar />
      <main id="main-content" tabIndex={-1} className="min-w-0 px-4 py-8 sm:px-8">
        <div className="mx-auto max-w-6xl">
          <header className="flex flex-wrap items-center justify-between gap-4">
            <div><h1 className="text-2xl font-medium">Thư viện tài liệu</h1><p className="mt-2 text-sm text-muted-foreground">Mở tài liệu để tiếp tục đọc, khám phá và học.</p></div>
            <button type="button" onClick={() => setShowUpload(!showUpload)} aria-expanded={showUpload} className="scanofy-control inline-flex h-10 items-center gap-2 bg-primary px-5 text-sm font-medium text-primary-foreground hover:bg-primary-hover"><Plus className="h-4 w-4" />Tải tài liệu lên</button>
          </header>
          {error && <p role="alert" className="mt-5 rounded-lg bg-danger-soft p-4 text-sm text-danger">{error}</p>}
          {showUpload && <div className="mt-6" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); if (!uploading) setFile(event.dataTransfer.files[0] ?? null); }}>
            <UploadPanel selectedFile={file} isUploading={uploading} options={options} onOptionsChange={setOptions} onFileChange={(event) => setFile(event.target.files?.[0] ?? null)} onSubmit={upload} />
          </div>}
          <div className="my-6 flex flex-wrap items-end gap-3">
            <label className="min-w-48 flex-1 text-xs text-muted-foreground">Tìm tài liệu<input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Tìm theo tên tài liệu" className="mt-2 block h-10 w-full rounded-full border bg-background px-4 text-sm text-foreground" /></label>
            <label className="text-xs text-muted-foreground">Trạng thái<select value={filter} onChange={(event) => setFilter(event.target.value)} className="mt-2 block h-10 rounded-full border bg-background px-4 text-sm text-foreground"><option value="all">Tất cả</option><option value="ready">Đã phân tích</option><option value="pending">Chờ phân tích</option><option value="failed">Phân tích lỗi</option></select></label>
            <button type="button" aria-label="Làm mới thư viện" onClick={() => void refresh()} className="scanofy-control grid h-10 w-10 place-items-center border hover:bg-surface"><RefreshCw className="h-4 w-4" /></button>
          </div>
          {loading ? <p role="status" className="rounded-lg border p-8 text-sm text-muted-foreground">Đang tải thư viện…</p>
            : visible.length === 0 ? <div className="rounded-lg border p-12 text-center"><FileText className="mx-auto h-6 w-6 text-muted-foreground" /><p className="mt-3 text-sm">{documents.length ? "Không có tài liệu phù hợp." : "Thêm tài liệu đầu tiên để bắt đầu đọc."}</p></div>
            : <ul aria-label="Tài liệu" className="library-grid">
                {visible.map((doc) => <DocumentCard key={doc.id} doc={doc} deleting={deletingId === doc.id} disabled={deletingId !== null} onDelete={(item) => void removeDocument(item)} />)}
              </ul>}
        </div>
      </main>
    </div>
  );
}
