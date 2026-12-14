"use client";

import { useEffect, useState } from "react";
import { getDocumentJobs, reprocessDocument } from "@/lib/api";
import { defaultProcessingOptions, ProcessingOptionsFields } from "@/components/library/processing-options-fields";
import type { DocumentJob, DocumentRecord } from "@/types/documents";

const statusLabels: Record<string, string> = { queued: "Đang chờ", running: "Đang xử lý", completed: "Hoàn tất", failed: "Lỗi", unavailable: "Chưa sẵn sàng" };
const reasonLabels: Record<string, string> = {
  digital_document_or_text_layer: "PDF có text layer",
  mixed_pdf_requires_page_aware_parsing: "PDF kết hợp nội dung số và scan",
  image_requires_ocr_handwriting_unknown: "Ảnh cần nhận dạng văn bản",
  image_pages_without_useful_text: "PDF scan không có text layer hữu ích",
  manual_selection: "Theo engine bạn chọn",
  user_content_hint: "Theo loại nội dung bạn khai báo",
  explicit_handwriting_signal: "Có tín hiệu chữ viết tay",
  docx_document: "Tài liệu DOCX",
  pdf_sparse_or_unknown_requires_parser: "PDF cần phân tích cấu trúc",
  mineru_unavailable_using_paddleocr: "MinerU chưa sẵn sàng, dùng PaddleOCR",
  chandra_unavailable_using_vintern: "Chandra chưa sẵn sàng, dùng Vintern",
};

export function ProcessingTools({ document, onQueued }: { document: DocumentRecord; onQueued: () => void }) {
  const [options, setOptions] = useState(defaultProcessingOptions);
  const [jobs, setJobs] = useState<DocumentJob[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const busy = ["uploaded", "queued", "processing", "normalizing"].includes(document.status);
  useEffect(() => {
    let cancelled = false;
    getDocumentJobs(document.id).then((data) => { if (!cancelled) setJobs(data); })
      .catch(() => { if (!cancelled) setError("Không tải được lịch sử xử lý."); });
    return () => { cancelled = true; };
  }, [document.id, document.status]);
  async function reprocess() {
    setSubmitting(true); setError(null);
    try {
      await reprocessDocument(document.id, options);
      onQueued();
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Không thể phân tích lại."); }
    finally { setSubmitting(false); }
  }
  return <details className="border-b border-border bg-background px-4 py-3 sm:px-6">
    <summary className="cursor-pointer text-sm font-medium">Phân tích tài liệu · đổi engine và lịch sử xử lý</summary>
    <div className="grid gap-6 pb-2 pt-3 lg:grid-cols-2">
      <div>
        <p className="text-xs leading-5 text-muted-foreground">Chạy lại trên file gốc mà không cần upload thêm. Lịch sử kết quả được giữ lại; Workspace dùng kết quả mới khi phân tích thành công.</p>
        <ProcessingOptionsFields value={options} onChange={setOptions} fileType={document.file_type} disabled={busy || submitting} />
        <button type="button" disabled={busy || submitting} onClick={() => void reprocess()} className="scanofy-control mt-4 h-10 bg-primary px-4 text-sm font-medium text-primary-foreground disabled:opacity-40">{busy ? "Tài liệu đang xử lý" : submitting ? "Đang gửi yêu cầu…" : "Phân tích lại"}</button>
        {error && <p role="alert" className="mt-3 text-xs text-danger">{error}</p>}
      </div>
      <div className="max-h-80 overflow-y-auto">
        <h2 className="text-sm font-medium">Lịch sử xử lý</h2>
        {document.router_decision && <p className="mt-2 text-xs text-muted-foreground">Engine: {document.router_decision.engine} · {reasonLabels[document.router_decision.reason] ?? "Theo chính sách định tuyến"}</p>}
        {jobs.length === 0 ? <p className="mt-3 text-xs text-muted-foreground">Chưa có lịch sử.</p> : <ol className="mt-3 space-y-3">{jobs.map((job) => <li key={job.id} className="rounded-lg border border-border p-3 text-xs">
          <p className="font-medium">{statusLabels[job.status] ?? job.status} · {new Date(job.created_at).toLocaleString("vi-VN")}</p>
          <p className="mt-1 text-muted-foreground">Yêu cầu: {job.options?.engine ?? "auto"}{job.options?.fallback_engine ? ` → dự phòng ${job.options.fallback_engine}` : ""}</p>
          {job.attempts?.map((attempt, index) => <div key={index} className="mt-2 border-l-2 border-border pl-3"><p>{index + 1}. {attempt.engine} · {statusLabels[attempt.status] ?? attempt.status}</p>{attempt.error_message && <p className="mt-1 break-words text-danger">{attempt.error_message}</p>}</div>)}
          {job.error_message && !job.attempts?.length && <p className="mt-2 break-words text-danger">{job.error_message}</p>}
        </li>)}</ol>}
      </div>
    </div>
  </details>;
}
