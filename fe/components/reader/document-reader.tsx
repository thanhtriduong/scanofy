"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, ArrowLeft, BookOpen, FileText, LayoutDashboard, LoaderCircle, Moon, X } from "lucide-react";

import { DocumentContextPanel } from "@/components/reader/document-context-panel";
import { InspectorFrame } from "@/components/reader/inspector-frame";
import { ProcessingTools } from "@/components/reader/processing-tools";
import { PdfDocumentViewer } from "@/components/reader/pdf-document-viewer";
import { ImageDocumentViewer } from "@/components/reader/image-document-viewer";
import { OverlayControls } from "@/components/reader/overlay-controls";
import { hasGeometry } from "@/components/reader/block-region";
import { AppSidebar } from "@/components/shell/app-sidebar";
import { StatusBadge } from "@/components/ui/status-badge";
import { DocumentCanvas, type CanvasHandle } from "./document-canvas";
import { CanvasPlacementContext } from "./canvas-result-action";
import { previewVersion } from "./canvas-model";
import { blockVersion } from "./canvas-model";
import { documentStatusLabel } from "@/lib/document-ui";
import { ApiError, getDocumentFileUrl, getDocumentPreview, getDocumentStatus, retryDocument, saveBlockCorrection } from "@/lib/api";
import type {
  DocumentPreviewBlock,
  DocumentPreviewResponse,
  TreeNodeDetail,
} from "@/types/documents";

type DocumentReaderProps = {
  documentId: string;
};

export function DocumentReader({ documentId }: DocumentReaderProps) {
  const [preview, setPreview] = useState<DocumentPreviewResponse | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  const [showGeometry, setShowGeometry] = useState(true);
  const [showSpans, setShowSpans] = useState(false);
  const [hiddenTypes, setHiddenTypes] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [processingError, setProcessingError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [workspaceView, setWorkspaceView] = useState<"reader" | "canvas">("reader");
  const [canvasSource, setCanvasSource] = useState(false);
  const canvas = useRef<CanvasHandle>(null);
  const [viewLoaded, setViewLoaded] = useState(false);
  const viewKey = `scanofy.workspace-view.v1:${preview?.document.user_id ?? "local"}:${documentId}`;
  useEffect(() => {
    let cancelled=false;
    Promise.resolve().then(() => {
      if(cancelled)return;
      try { if(localStorage.getItem(viewKey)==="canvas")setWorkspaceView("canvas"); } catch { /* Reading remains available with blocked storage. */ }
      setViewLoaded(true);
    });
    return()=>{cancelled=true;};
  },[viewKey]);
  useEffect(()=>{if(viewLoaded){try{localStorage.setItem(viewKey,workspaceView);}catch{ /* The canvas reports placement persistence failures. */ }}},[viewLoaded,viewKey,workspaceView]);

  useEffect(() => {
    if (!preview || ["parsed", "completed", "failed", "awaiting_ocr"].includes(preview.document.status)) return;
    let cancelled = false;
    const timer = window.setInterval(async () => {
      try {
        const status = await getDocumentStatus(documentId);
        if (cancelled) return;
        setProcessingError(status.latest_job?.error_message ?? null);
        if (["parsed", "completed"].includes(status.status)) {
          const result = await getDocumentPreview(documentId);
          if (!cancelled) setPreview(result);
        } else {
          setPreview((current) => current ? { ...current, document: { ...current.document, status: status.status } } : current);
        }
      } catch { /* Keep the original readable during temporary status failures. */ }
    }, 2000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [documentId, preview]);

  async function retry() {
    setRetrying(true);
    try {
      await retryDocument(documentId);
      setPreview((current) => current ? { ...current, document: { ...current.document, status: "uploaded" } } : current);
      setProcessingError(null);
    } catch (reason) { setProcessingError(reason instanceof Error ? reason.message : "Không thể thử lại."); }
    finally { setRetrying(false); }
  }

  useEffect(() => {
    let cancelled = false;
    getDocumentPreview(documentId)
      .then((result) => {
        if (cancelled) return;
        setPreview(result);
        setPageNumber(result.pages[0]?.page_number ?? 1);
      })
      .catch((reason) => {
        if (!cancelled) {
          setError(
            reason instanceof Error
              ? reason.message
              : "Không thể tải bản xem trước.",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [documentId]);

  const displayBlocks = (preview?.blocks ?? []).map((block) => ({ ...block,
    original_text: block.text, original_block_type: block.block_type,
    text: block.corrected_text ?? block.text,
    block_type: block.corrected_block_type ?? block.block_type,
  }));
  const selectedBlock = displayBlocks.find((block) => block.id === selectedBlockId) ?? null;

  async function saveCorrection(block: DocumentPreviewBlock, text: string | null, type: string | null) {
    if (!block.source_fingerprint) throw new Error("Kết quả cũ chưa hỗ trợ sửa. Hãy tải lại tài liệu.");
    const updated = await saveBlockCorrection(documentId, {
      block_id: block.id, parse_run_id: block.parse_run_id ?? null,
      source_fingerprint: block.source_fingerprint, expected_revision: block.correction_revision ?? 0,
      corrected_text: text, corrected_block_type: type,
    });
    setPreview(updated);
    const saved = updated.blocks.find((item) => item.id === block.id);
    if (saved && hiddenTypes.has(saved.corrected_block_type ?? saved.block_type)) setSelectedBlockId(null);
  }

  const changePage = useCallback((nextPage: number) => {
    setPageNumber(nextPage);
    setSelectedBlockId((current) => preview?.blocks.find((block) => block.id === current)?.page_number === nextPage ? current : null);
  }, [preview]);

  const navigateToBlock = useCallback((block: DocumentPreviewBlock) => {
    setPageNumber(block.page_number);
    setSelectedBlockId(block.id);
  }, []);

  const refreshPreview = useCallback(async () => {
    const updated = await getDocumentPreview(documentId);
    setPreview(updated);
    setSelectedBlockId(null);
    setPageNumber((current) => updated.pages.some((page) => page.page_number === current) ? current : updated.pages[0]?.page_number ?? 1);
  }, [documentId]);

  function navigateToTreeSource(detail: TreeNodeDetail, blockId?: string) {
    if (!preview || (preview.parse_run_id ?? null) !== detail.source_output_id) throw new ApiError("Source changed", 409);
    const indexed = new Map(preview.blocks.map((block) => [block.id, block]));
    const sameSource = detail.source_blocks.every((block) => {
      const current = indexed.get(block.id);
      return current && current.page_number === block.page_number && current.text === block.text && current.block_type === block.block_type
        && (current.source_fingerprint ?? null) === (block.source_fingerprint ?? null)
        && (current.correction_revision ?? 0) === (block.correction_revision ?? 0)
        && (current.corrected_text ?? null) === (block.corrected_text ?? null)
        && (current.corrected_block_type ?? null) === (block.corrected_block_type ?? null)
        && (current.heading_level ?? null) === (block.heading_level ?? null);
    });
    if (!sameSource) throw new ApiError("Source changed", 409);
    if (blockId && !detail.source_blocks.some((block) => block.id === blockId)) throw new ApiError("Source changed", 409);
    const ownSource = new Set(detail.node.block_ids);
    const target = (blockId ? detail.source_blocks.find((block) => block.id === blockId) : null)
      ?? detail.source_blocks.find((block) => ownSource.has(block.id)) ?? detail.source_blocks[0];
    if (!target) throw new Error("Mục này chưa có block nguồn để mở.");
    const type = target.corrected_block_type ?? target.block_type;
    setHiddenTypes((current) => { if (!current.has(type)) return current; const next = new Set(current); next.delete(type); return next; });
    setShowGeometry(true);
    navigateToBlock(target);
    if (!["pdf", "docx"].includes(preview.document.file_type)) {
      window.requestAnimationFrame(() => {
        const image = document.querySelector("[data-image-surface] img");
        if (!image) return;
        const bounds = image.getBoundingClientRect();
        const offset = hasGeometry(target) ? (target.bbox![1] + target.bbox![3]) / 2 : 0.5;
        window.scrollTo({ top: window.scrollY + bounds.top + offset * bounds.height - window.innerHeight / 2,
          behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      });
    }
  }

  if (error) {
    return <ReaderError message={error} />;
  }

  if (!preview) {
    return <ReaderLoading />;
  }

  const fileUrl = getDocumentFileUrl(documentId);
  const isPdf = preview.document.file_type === "pdf";
  const ready = ["parsed", "completed"].includes(preview.document.status);
  const visibleBlocks = ready ? displayBlocks.filter((block) => !hiddenTypes.has(block.block_type)) : [];

  function changeHiddenTypes(types: Set<string>) {
    setHiddenTypes(types);
    if (selectedBlock && types.has(selectedBlock.block_type)) setSelectedBlockId(null);
  }

  return (
    <CanvasPlacementContext.Provider value={result => {
      setWorkspaceView("canvas"); setCanvasSource(false); canvas.current?.placeResult(result);
    }}><div className="application-shell reader-shell min-h-screen bg-background" data-workspace-view={workspaceView === "canvas" && ready ? "canvas" : "reader"}>
      <AppSidebar />
      <div className="min-w-0">
        <header className="workspace-header sticky top-0 z-30 flex min-h-14 flex-wrap items-center gap-3 border-b border-border bg-background px-4 py-3 sm:px-6">
          <Link
            href="/"
            aria-label="Quay lại thư viện"
            className="reader-back grid h-9 w-9 shrink-0 place-items-center scanofy-control border border-border text-muted-foreground transition-colors hover:bg-surface hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          </Link>
          <Link href="/" className="canvas-brand" aria-label="Scanofy — Thư viện"><span>S</span>Scanofy</Link>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-sm font-semibold" title={preview.document.filename}>
              {preview.document.filename}
            </h1>
            <p className="text-xs text-muted-foreground"><span className="reader-breadcrumb">Thư viện / Trình đọc</span><span className="reader-status-mobile">{documentStatusLabel(preview.document.status)}</span></p>
          </div>
          {ready && <div className="reader-view-switch" role="group" aria-label="Chế độ làm việc">
            <button type="button" aria-label="Trình đọc" aria-pressed={workspaceView === "reader"} onClick={() => setWorkspaceView("reader")}><BookOpen size={17} className="reader-mode-icon" aria-hidden="true"/><span>Trình đọc</span></button>
            <button type="button" aria-label="Canvas" aria-pressed={workspaceView === "canvas"} onClick={() => { setWorkspaceView("canvas"); setCanvasSource(false); }}><LayoutDashboard size={17} className="reader-mode-icon" aria-hidden="true"/><span>Canvas</span></button>
          </div>}
          <StatusBadge status={preview.document.status} />
          {workspaceView === "canvas" && ready && <button type="button" className="canvas-theme" aria-label="Đổi giao diện sáng tối" onClick={() => {
            document.documentElement.dataset.theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
            window.dispatchEvent(new Event("scanofy-theme"));
          }}><Moon size={16} aria-hidden="true"/></button>}
        </header>

        <div className="reader-processing-tools"><ProcessingTools document={preview.document} onQueued={() => {
          setPreview((current) => current ? { ...current, document: { ...current.document, status: "uploaded" } } : current);
          setProcessingError(null);
          setSelectedBlockId(null);
        }} /></div>
        <main id="main-content" tabIndex={-1} className={`canvas-workspace ${workspaceView === "canvas" && ready ? "is-canvas" : ""}`}>
        {ready && <DocumentCanvas key={previewVersion(preview)} ref={canvas} preview={preview} snapshot={previewVersion(preview)} active={workspaceView === "canvas"}
          onReader={() => setWorkspaceView("reader")}
          onSource={(detail, blockId) => { navigateToTreeSource(detail, blockId); setCanvasSource(true); }}
          onBlockSource={block => { setHiddenTypes(types => { const next=new Set(types); next.delete(block.corrected_block_type ?? block.block_type); return next; }); setShowGeometry(true); navigateToBlock(block); setCanvasSource(true); }} />}
        <div className="workspace-reader-host" hidden={workspaceView === "canvas" && ready && !canvasSource}>
        {workspaceView === "canvas" && ready && <button type="button" aria-label="← Quay lại canvas" className="canvas-source-close" onClick={() => { setCanvasSource(false); canvas.current?.focus(); }}><span><small>Liên kết nguồn</small>Tài liệu gốc</span><X size={18} aria-hidden="true"/></button>}
        <div tabIndex={-1} className="reader-layout">
          <section className="reader-source min-w-0 bg-surface p-3 sm:p-5" aria-label="Tài liệu gốc">
            <div className="mb-3 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-sm font-medium">
                <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
                Tài liệu gốc
              </div>
              <a
                href={fileUrl}
                target="_blank"
                rel="noreferrer"
                className="text-sm font-medium text-primary hover:underline"
              >
                Mở file gốc
              </a>
            </div>

            {ready && selectedBlock && <div className="mb-3 flex items-center justify-between gap-2 border-b border-border pb-2 text-sm" draggable
              onDragStart={event => { const original=preview.blocks.find(b=>b.id===selectedBlock.id)!; event.dataTransfer.setData("application/x-scanofy-canvas", JSON.stringify({ kind: "block", id: original.id, version: blockVersion(original) })); event.dataTransfer.effectAllowed = "copy"; }}>
              <span className="truncate">Đoạn đang chọn · Trang {selectedBlock.page_number}</span>
              <button type="button" className="scanofy-control min-h-10 shrink-0 border border-border px-3 hover:bg-muted" onClick={() => {
                setWorkspaceView("canvas"); setCanvasSource(false); canvas.current?.placeBlock(selectedBlock);
              }}>Đưa đoạn lên canvas</button>
            </div>}

            {ready && <OverlayControls blocks={displayBlocks} hiddenTypes={hiddenTypes}
              showSpans={showSpans} onHiddenTypesChange={changeHiddenTypes} onShowSpansChange={setShowSpans} />}

            {isPdf ? (
              <PdfDocumentViewer
                active={workspaceView === "reader" || canvasSource}
                preserveSourceSelection={workspaceView === "canvas" && canvasSource}
                fileUrl={fileUrl}
                filename={preview.document.filename}
                pageNumber={pageNumber}
                blocks={visibleBlocks}
                selectedBlockId={selectedBlockId}
                showGeometry={showGeometry}
                showSpans={showSpans}
                onPageChange={changePage}
                onSelectBlock={setSelectedBlockId}
                onToggleGeometry={() => setShowGeometry((current) => !current)}
              />
            ) : preview.document.file_type === "docx" ? (
              <div className="rounded-lg border bg-background p-8 text-sm leading-6"><p>File gốc đã sẵn sàng. Định dạng DOCX chưa hỗ trợ đọc trực tiếp trong trình duyệt.</p><a href={fileUrl} className="mt-4 inline-block text-primary underline">Tải file gốc để đọc</a></div>
            ) : (
              <ImageDocumentViewer key={fileUrl} fileUrl={fileUrl} filename={preview.document.filename}
                blocks={visibleBlocks}
                selectedBlockId={selectedBlockId} showGeometry={showGeometry}
                showSpans={showSpans}
                onSelectBlock={setSelectedBlockId}
                onToggleGeometry={() => setShowGeometry((current) => !current)} />
            )}
          </section>

          {["parsed", "completed"].includes(preview.document.status) ? <DocumentContextPanel
            suspended={workspaceView === "canvas"}
            preview={preview}
            onRefreshPreview={refreshPreview}
            onNavigateTree={navigateToTreeSource}
            pageNumber={pageNumber}
            onSaveCorrection={saveCorrection}
            blocks={visibleBlocks}
            selectedBlock={selectedBlock}
            sourceEngine={preview.source_engine}
            onNavigate={navigateToBlock}
            onClearSelection={() => setSelectedBlockId(null)}
          /> : <InspectorFrame ref={null} navigation={false} label="Trạng thái phân tích"><aside className="p-6" aria-live="polite">
            <h2 className="text-lg font-medium">{preview.document.status === "failed" ? "Phân tích chưa thành công" : preview.document.status === "awaiting_ocr" ? "Đang chờ nhận dạng nội dung" : "Đang chuẩn bị cấu trúc tài liệu"}</h2>
            <p className="mt-3 text-sm leading-6 text-muted-foreground">File gốc đã được lưu. Bạn có thể đọc ngay; mục lục và vùng nội dung sẽ xuất hiện khi phân tích hoàn tất.</p>
            {preview.document.status === "failed" ? <button type="button" onClick={() => void retry()} disabled={retrying} className="scanofy-control mt-5 h-10 bg-primary px-5 text-sm text-primary-foreground disabled:opacity-50">{retrying ? "Đang gửi yêu cầu…" : "Thử phân tích lại"}</button> : preview.document.status !== "awaiting_ocr" && <div aria-hidden="true" className="mt-6 space-y-4"><div className="h-4 w-4/5 animate-pulse rounded bg-muted" /><div className="h-4 w-3/5 animate-pulse rounded bg-muted" /><div className="h-4 w-4/5 animate-pulse rounded bg-muted" /></div>}
            {processingError && <details className="mt-5 text-xs text-muted-foreground"><summary>Thông tin xử lý nâng cao</summary><p className="mt-2 break-words">{processingError}</p></details>}
          </aside></InspectorFrame>}
        </div>
        </div></main>
      </div>
    </div></CanvasPlacementContext.Provider>
  );
}

function ReaderLoading() {
  return (
    <main id="main-content" tabIndex={-1} className="grid min-h-screen place-items-center bg-surface">
      <div className="text-center">
        <LoaderCircle className="mx-auto h-6 w-6 animate-spin text-primary" aria-hidden="true" />
        <p className="mt-3 text-sm font-medium">Đang chuẩn bị trình đọc</p>
      </div>
    </main>
  );
}

function ReaderError({ message }: { message: string }) {
  return (
    <main id="main-content" tabIndex={-1} className="grid min-h-screen place-items-center bg-surface p-6">
      <div className="max-w-md rounded-lg border border-danger/20 bg-background p-6 text-center">
        <AlertCircle className="mx-auto h-6 w-6 text-danger" aria-hidden="true" />
        <h1 className="mt-3 text-lg font-semibold">Không thể mở tài liệu</h1>
        <p className="mt-2 text-sm leading-6 text-muted-foreground">{message}</p>
        <Link
          href="/"
          className="mt-5 inline-flex h-9 items-center scanofy-control bg-primary px-4 text-sm font-semibold text-primary-foreground"
        >
          Về thư viện
        </Link>
      </div>
    </main>
  );
}
