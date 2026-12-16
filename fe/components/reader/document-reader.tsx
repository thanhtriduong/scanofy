"use client";

import Link from "next/link";
import { useCallback, useMemo, useRef, useState, useEffect } from "react";
import { AlertCircle, ArrowLeft, BookOpen, ExternalLink, LayoutDashboard, ListTree, LoaderCircle, Moon, PanelLeft, PanelRight } from "lucide-react";

import { DocumentExplorer } from "@/components/reader/document-explorer";
import { ProcessingTools } from "@/components/reader/processing-tools";
import { PdfDocumentViewer } from "@/components/reader/pdf-document-viewer";
import { ImageDocumentViewer } from "@/components/reader/image-document-viewer";
import { OverlayControls } from "@/components/reader/overlay-controls";
import { hasGeometry } from "@/components/reader/block-region";
import { formatEngine } from "@/components/reader/selected-block-card";
import { StatusBadge } from "@/components/ui/status-badge";
import { DocumentCanvas, isFigure, type CanvasHandle } from "./document-canvas";
import { CanvasPlacementContext, type CanvasResult } from "./canvas-result-action";
import { blockVersion, previewVersion } from "./canvas-model";
import { WorkspacePanel, type PanelHandle } from "./workspace-panel";
import { AiDock, type TaskRequest } from "./ai-dock";
import type { CanvasRef } from "./canvas-model";
import type { TaskKind } from "./ai-results";
import { resultKey } from "./ai-results";
import { BlockAi } from "./block-ai";
import { ReviewButton } from "./review-session";
import "./reader-workspace.css";
import "./workspace.css";
import { documentStatusLabel } from "@/lib/document-ui";
import { ApiError, getDocumentFileUrl, getDocumentPreview, getDocumentStatus, getTreeNode, retryDocument, saveBlockCorrection } from "@/lib/api";
import type { DocumentPreviewBlock, DocumentPreviewResponse, DocumentTree, DocumentTreeNode, TreeNodeDetail } from "@/types/documents";

type DocumentReaderProps = {
  documentId: string;
};

/** Deepest tree node whose own source contains the block: the AI scope for a paragraph. */
function nodeForBlock(tree: DocumentTree | null, blockId: string | null) {
  if (!tree || !blockId) return null;
  let found: DocumentTreeNode | null = null;
  for (const node of tree.nodes) if (node.block_ids.includes(blockId) && (!found || node.level > found.level)) found = node;
  return found;
}

/** A node's own source plus everything nested under it, in tree order. */
function sectionBlocks(tree: DocumentTree | null, nodeId: string) {
  if (!tree) return [];
  const ids: string[] = [];
  const walk = (id: string) => {
    const node = tree.nodes.find((item) => item.id === id);
    if (!node) return;
    ids.push(...node.block_ids);
    tree.nodes.filter((item) => item.parent_id === id).sort((x, y) => x.order_index - y.order_index).forEach((child) => walk(child.id));
  };
  walk(nodeId);
  return [...new Set(ids)];
}

export function DocumentReader({ documentId }: DocumentReaderProps) {
  const [preview, setPreview] = useState<DocumentPreviewResponse | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [selectedBlockId, setSelectedBlockId] = useState<string | null>(null);
  // Shift+click additions, valid only while their first block stays selected.
  const [extra, setExtra] = useState<{ primary: string | null; ids: string[] }>({ primary: null, ids: [] });
  const [showGeometry, setShowGeometry] = useState(true);
  const [showSpans, setShowSpans] = useState(false);
  const [hiddenTypes, setHiddenTypes] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [processingError, setProcessingError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [workspaceView, setWorkspaceView] = useState<"reader" | "canvas">("reader");
  const [tree, setTree] = useState<DocumentTree | null>(null);
  const [scopeNodeId, setScopeNodeId] = useState<string | null>(null);
  const [resultCounts, setResultCounts] = useState<Record<string, number>>({});
  const [request, setRequest] = useState<TaskRequest | null>(null);
  const [canvasTask, setCanvasTask] = useState<TaskRequest | null>(null);
  const [notice, setNotice] = useState("");
  const [leftOpen, setLeftOpen] = useState(false);
  /** Canvas keeps one left column: opening its catalog folds the docked outline, closing it brings the outline back. */
  const outlineFolded = useRef(false);
  const onCatalogChange = useCallback((open: boolean) => {
    const docked = window.innerWidth >= 1280;
    if (open && docked && explorer.current && document.querySelector('.ws-panel-left[data-open="true"][data-docked="true"]')) { outlineFolded.current = true; explorer.current.toggle(); }
    else if (!open && outlineFolded.current) { outlineFolded.current = false; if (docked) explorer.current?.open(); }
  }, []);
  // Back in the reader, an outline the catalog folded comes back.
  useEffect(() => { if (workspaceView !== "canvas" && outlineFolded.current) { outlineFolded.current = false; explorer.current?.open(); } }, [workspaceView]);
  const [rightOpen, setRightOpen] = useState(false);
  const canvas = useRef<CanvasHandle>(null);
  const explorer = useRef<PanelHandle>(null);
  const dock = useRef<PanelHandle>(null);
  const knownResults = useRef(new Map<string, CanvasResult>());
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
  const extraIds = extra.primary === selectedBlockId ? extra.ids : [];
  const selection = selectedBlockId ? displayBlocks.filter((block) => block.id === selectedBlockId || extraIds.includes(block.id)) : [];

  function selectBlock(id: string, extend = false) {
    if (extend && selectedBlockId && id !== selectedBlockId) {
      const ids = extraIds.includes(id) ? extraIds.filter((item) => item !== id) : extraIds.length < 11 ? [...extraIds, id] : extraIds;
      if (ids === extraIds) setNotice("Chọn tối đa 12 đoạn một lần.");
      setExtra({ primary: selectedBlockId, ids });
      return;
    }
    setSelectedBlockId(id);
    // Clicking a passage on the page scopes the AI panel to its section; choosing a scope never calls AI.
    const section = nodeForBlock(tree, id);
    if (section) setScopeNodeId(section.id);
  }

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
        const host = image.closest<HTMLElement>(".ws-image-host");
        if (!host) return;
        const bounds = image.getBoundingClientRect(), frame = host.getBoundingClientRect();
        const offset = hasGeometry(target) ? (target.bbox![1] + target.bbox![3]) / 2 : 0.5;
        host.scrollTo({ top: host.scrollTop + bounds.top - frame.top + offset * bounds.height - host.clientHeight / 2,
          behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      });
    }
  }

  const scopeNode = tree?.nodes.find((node) => node.id === scopeNodeId) ?? null;
  const blockNode = useMemo(() => nodeForBlock(tree, selectedBlockId), [tree, selectedBlockId]);
  const onTree = useCallback((next: DocumentTree | null) => setTree(next), []);
  const onResults = useCallback((nodeId: string, results: CanvasResult[]) => {
    for (const result of results) knownResults.current.set(resultKey(result), result);
    setResultCounts((counts) => counts[nodeId] === results.length ? counts : { ...counts, [nodeId]: results.length });
  }, []);
  const onRequestHandled = useCallback(() => setRequest(null), []);
  // A task started from a section card on the canvas: the AI panel runs it, the result lands beside the card.
  function runFromCanvas(nodeId: string, kind: TaskKind) {
    if (canvasTask) return;
    const task = { nodeId, kind, id: Date.now(), toCanvas: true };
    setScopeNodeId(nodeId); setCanvasTask(task); setRequest(task);
  }
  function taskDone(origin: TaskRequest, result: CanvasResult | null, reason?: string) {
    if (!origin.toCanvas) return;
    setCanvasTask((task) => task?.id === origin.id ? null : task);
    if (result) canvas.current?.placeBeside(result, origin.nodeId);
    else if (reason) canvas.current?.notify(reason);
  }
  function pickOnCanvas(ref: CanvasRef) {
    const id = ref.kind === "node" ? ref.id : ref.kind === "summary" || ref.kind === "learning" ? ref.nodeId : ref.kind === "block" ? nodeForBlock(tree, ref.id)?.id : undefined;
    if (id && tree?.nodes.some((node) => node.id === id)) setScopeNodeId(id);
  }
  const clearSelection = useCallback(() => setSelectedBlockId(null), []);

  async function revealNode(nodeId: string, blockId?: string) {
    if (!tree) throw new Error("Cây nội dung chưa sẵn sàng.");
    try {
      const detail = await getTreeNode(documentId, nodeId);
      if (detail.source_fingerprint !== tree.source_fingerprint || detail.tree_fingerprint !== tree.tree_fingerprint) throw new ApiError("Tree changed", 409);
      navigateToTreeSource(detail, blockId);
    } catch (reason) {
      // A changed source reloads the preview, so the outline offers to rebuild the tree.
      if (reason instanceof ApiError && reason.status === 409) await refreshPreview();
      throw reason;
    }
    setWorkspaceView("reader");
    explorer.current?.closeDrawer(); dock.current?.closeDrawer();
  }

  function placeBlocks(ids: string[]) {
    const sources = ids.map((id) => preview?.blocks.find((block) => block.id === id)).filter((block): block is DocumentPreviewBlock => !!block && (!!(block.corrected_text ?? block.text)?.trim() || (isFigure(block) && preview?.document.file_type !== "docx")));
    if (!sources.length) { setNotice("Mục này chưa có đoạn văn để đặt lên Canvas."); return; }
    setWorkspaceView("canvas");
    explorer.current?.closeDrawer(); dock.current?.closeDrawer();
    canvas.current?.placeBlocks(sources.slice(0, 8));
    if (sources.length > 8) requestAnimationFrame(() => canvas.current?.notify(`Đã đặt 8/${sources.length} đoạn đầu của mục. Kéo thêm đoạn từ Mục lục nếu cần.`));
  }

  /** From review: read the section a card came from. */
  function openStudySection(nodeId: string) {
    setScopeNodeId(nodeId);
    const node = tree?.nodes.find((item) => item.id === nodeId);
    const block = node && preview?.blocks.find((item) => node.block_ids.includes(item.id));
    if (block) navigateToBlock(block);
    setWorkspaceView("reader");
    dock.current?.open();
  }

  function openSection() {
    if (!blockNode) return;
    setScopeNodeId(blockNode.id);
    dock.current?.open();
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
  const canvasView = workspaceView === "canvas" && ready;

  function changeHiddenTypes(types: Set<string>) {
    setHiddenTypes(types);
    if (selectedBlock && types.has(selectedBlock.block_type)) setSelectedBlockId(null);
  }

  return (
    <CanvasPlacementContext.Provider value={result => {
      setWorkspaceView("canvas"); dock.current?.closeDrawer(); canvas.current?.placeResult(result);
    }}><div className="ws-shell" data-workspace-view={canvasView ? "canvas" : "reader"}>
      <header className="ws-header">
        <Link href="/" className="ws-back" aria-label="Quay lại thư viện"><ArrowLeft size={16} aria-hidden="true" /><span>Thư viện</span></Link>
        <div className="ws-title">
          <h1 title={preview.document.filename}>{preview.document.filename}</h1>
          <p>{ready ? `${formatEngine(preview.source_engine)} · ${preview.pages.length} trang` : documentStatusLabel(preview.document.status)}</p>
        </div>
        <StatusBadge status={preview.document.status} />
        {ready && <div className="reader-view-switch" role="group" aria-label="Chế độ làm việc">
          <button type="button" aria-label="Đọc" aria-pressed={!canvasView} onClick={() => setWorkspaceView("reader")}><BookOpen size={16} aria-hidden="true"/><span>Đọc</span></button>
          <button type="button" aria-label="Canvas" aria-pressed={canvasView} onClick={() => { setWorkspaceView("canvas"); requestAnimationFrame(() => canvas.current?.focus()); }}><LayoutDashboard size={16} aria-hidden="true"/><span>Canvas</span></button>
        </div>}
        <div className="ws-header-tools">
          {ready && <ReviewButton documentId={documentId} refreshKey={Object.values(resultCounts).reduce((a, b) => a + b, 0)} onOpenSection={openStudySection} />}
          <a href={fileUrl} target="_blank" rel="noreferrer" className="ws-icon-button" aria-label="Mở file gốc" title="Mở file gốc"><ExternalLink size={16} aria-hidden="true" /></a>
          <button type="button" className="ws-icon-button" aria-label="Mục lục" aria-expanded={leftOpen} title="Mục lục" onClick={() => { if (canvasView && !leftOpen) { outlineFolded.current = false; canvas.current?.closeCatalog(); } explorer.current?.toggle(); }}><PanelLeft size={17} aria-hidden="true" /></button>
          <button type="button" className="ws-icon-button ws-ai-toggle" aria-label="Bảng AI" aria-expanded={rightOpen} title="Bảng AI" onClick={() => dock.current?.toggle()}><PanelRight size={17} aria-hidden="true" /><span>AI</span></button>
          <button type="button" className="ws-icon-button" aria-label="Đổi giao diện sáng tối" title="Đổi giao diện sáng tối" onClick={() => {
            document.documentElement.dataset.theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
            window.dispatchEvent(new Event("scanofy-theme"));
          }}><Moon size={16} aria-hidden="true"/></button>
        </div>
      </header>

      <div className="ws-body">
        <WorkspacePanel ref={explorer} side="left" label="Mục lục" title={<><ListTree size={16} aria-hidden="true" />Mục lục</>} dockFrom={1280} onOpenChange={setLeftOpen}>
          {ready ? <DocumentExplorer preview={preview} onRefreshPreview={refreshPreview}
            onNavigateTree={(detail, blockId) => { navigateToTreeSource(detail, blockId); setScopeNodeId(detail.node.id); explorer.current?.closeDrawer(); }}
            onTree={onTree} scopeNodeId={scopeNodeId} resultCounts={resultCounts}
            pageNumber={pageNumber} blocks={visibleBlocks} selectedBlock={selectedBlock} sourceEngine={preview.source_engine}
            onNavigate={(block) => { navigateToBlock(block); const section = nodeForBlock(tree, block.id); if (section) setScopeNodeId(section.id); setWorkspaceView("reader"); explorer.current?.closeDrawer(); }} />
            : <p className="ws-muted p-4">Mục lục xuất hiện khi phân tích hoàn tất.</p>}
          {ready && <details className="ws-display-options"><summary>Hiển thị vùng nội dung</summary>
            <OverlayControls blocks={displayBlocks} hiddenTypes={hiddenTypes} showSpans={showSpans} onHiddenTypesChange={changeHiddenTypes} onShowSpansChange={setShowSpans} />
          </details>}
          <div className="reader-processing-tools"><ProcessingTools document={preview.document} onQueued={() => {
            setPreview((current) => current ? { ...current, document: { ...current.document, status: "uploaded" } } : current);
            setProcessingError(null);
            setSelectedBlockId(null);
          }} /></div>
          <p className="ws-panel-foot">Kéo một mục sang <strong>bảng AI</strong> để đổi phạm vi, hoặc vào <strong>Canvas</strong> để đặt cạnh kết quả.</p>
        </WorkspacePanel>

        <main id="main-content" tabIndex={-1} className="ws-center">
          {ready && <DocumentCanvas key={previewVersion(preview)} ref={canvas} preview={preview} snapshot={previewVersion(preview)} active={canvasView}
            resolveResult={(key) => knownResults.current.get(key)}
            resolveNode={(nodeId) => sectionBlocks(tree, nodeId).slice(0, 8)}
            scopeNodeId={scopeNodeId} aiBusy={canvasTask} onPick={pickOnCanvas} onAiTask={runFromCanvas} onCatalogChange={onCatalogChange}
            onSource={(detail, blockId) => { navigateToTreeSource(detail, blockId); setWorkspaceView("reader"); }}
            onBlockSource={block => { setHiddenTypes(types => { const next=new Set(types); next.delete(block.corrected_block_type ?? block.block_type); return next; }); setShowGeometry(true); navigateToBlock(block); setWorkspaceView("reader"); }} />}
          <div className="ws-reader" hidden={canvasView}>
            {ready && <BlockAi documentId={documentId} version={previewVersion(preview)} blocks={displayBlocks} selection={selection}
              onSelectBlock={(block) => setSelectedBlockId(block.id)} onClear={clearSelection}
              onSource={(blockId) => { const block = displayBlocks.find((item) => item.id === blockId); if (block) navigateToBlock(block); }}
              onPlace={placeBlocks} onSection={blockNode ? openSection : null}
              onDragStart={event => { if (!selectedBlock) return; const original=preview.blocks.find(b=>b.id===selectedBlock.id)!; event.dataTransfer.setData("application/x-scanofy-block", original.id); event.dataTransfer.setData("application/x-scanofy-canvas", JSON.stringify({ kind: "block", id: original.id, version: blockVersion(original) })); event.dataTransfer.effectAllowed = "copy"; }} />}
            {notice && <p role="status" className="ws-center-notice">{notice}<button type="button" onClick={() => setNotice("")} aria-label="Ẩn thông báo">×</button></p>}

            {isPdf ? (
              <PdfDocumentViewer
                active={!canvasView}
                preserveSourceSelection={false}
                fileUrl={fileUrl}
                filename={preview.document.filename}
                pageNumber={pageNumber}
                blocks={visibleBlocks}
                selectedBlockId={selectedBlockId}
                showGeometry={showGeometry}
                showSpans={showSpans}
                onPageChange={changePage}
                onSelectBlock={selectBlock}
                onToggleGeometry={() => setShowGeometry((current) => !current)}
              />
            ) : preview.document.file_type === "docx" ? (
              <div className="m-4 rounded-lg border bg-background p-8 text-sm leading-6"><p>File gốc đã sẵn sàng. Định dạng DOCX chưa hỗ trợ đọc trực tiếp trong trình duyệt.</p><a href={fileUrl} className="mt-4 inline-block text-primary underline">Tải file gốc để đọc</a></div>
            ) : (
              <div className="ws-image-host"><ImageDocumentViewer key={fileUrl} fileUrl={fileUrl} filename={preview.document.filename}
                blocks={visibleBlocks}
                selectedBlockId={selectedBlockId} showGeometry={showGeometry}
                showSpans={showSpans}
                onSelectBlock={selectBlock}
                onToggleGeometry={() => setShowGeometry((current) => !current)} /></div>
            )}
          </div>
        </main>

        <WorkspacePanel ref={dock} side="right" label="Bảng AI" title="AI theo phạm vi" dockFrom={900} onOpenChange={setRightOpen}>
          {ready ? <AiDock tree={tree} node={scopeNode} sourceCount={scopeNode ? sectionBlocks(tree, scopeNode.id).length : 0} selectedBlock={canvasView ? null : selectedBlock} blockNode={canvasView ? null : blockNode} sourceEngine={preview.source_engine}
            onSaveCorrection={saveCorrection} onClearSelection={() => setSelectedBlockId(null)}
            onChooseNode={(nodeId) => { setScopeNodeId(nodeId); dock.current?.open(); }}
            onDropBlock={(blockId) => { const block = displayBlocks.find((item) => item.id === blockId); if (!block) return; navigateToBlock(block); const owner = nodeForBlock(tree, blockId); if (owner) setScopeNodeId(owner.id); }}
            onRevealSource={revealNode} onPlaceNode={(node) => placeBlocks(sectionBlocks(tree, node.id))}
            onOpenExplorer={() => explorer.current?.open()} onReloadTree={refreshPreview}
            onResults={onResults} request={request} onRequestHandled={onRequestHandled} onTaskDone={taskDone} />
          : <section className="ws-status" aria-live="polite" aria-label="Trạng thái phân tích">
            <h3>{preview.document.status === "failed" ? "Phân tích chưa thành công" : preview.document.status === "awaiting_ocr" ? "Đang chờ nhận dạng nội dung" : "Đang chuẩn bị cấu trúc tài liệu"}</h3>
            <p>File gốc đã được lưu. Bạn có thể đọc ngay; mục lục và AI sẽ xuất hiện khi phân tích hoàn tất.</p>
            {preview.document.status === "failed" ? <button type="button" onClick={() => void retry()} disabled={retrying} className="scanofy-control mt-5 h-10 bg-primary px-5 text-sm text-primary-foreground disabled:opacity-50">{retrying ? "Đang gửi yêu cầu…" : "Thử phân tích lại"}</button> : preview.document.status !== "awaiting_ocr" && <div aria-hidden="true" className="mt-6 space-y-4"><div className="h-4 w-4/5 animate-pulse rounded bg-muted" /><div className="h-4 w-3/5 animate-pulse rounded bg-muted" /></div>}
            {processingError && <details className="mt-5 text-xs text-muted-foreground"><summary>Thông tin xử lý nâng cao</summary><p className="mt-2 break-words">{processingError}</p></details>}
          </section>}
        </WorkspacePanel>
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
