"use client";

import { useEffect, useRef, useState, type DragEvent } from "react";
import { Copy, FileText, Languages, LayoutDashboard, Lightbulb, ListTree, LoaderCircle, X } from "lucide-react";

import { buildSelectionResult, listSelectionResults } from "@/lib/api";
import type { DocumentPreviewBlock, SelectionKind, SelectionResult } from "@/types/documents";

const HEADINGS = new Set(["title", "doc_title", "heading", "paragraph_title"]);
const CAPTION = /^\s*(hình|figure|fig\.|bảng|table)\s*\d/i;
const MIN_TEXT = 40; // until the backend reports its per-selection minimum; translation has none
const SUMMARY_FROM = 300;
const LABELS: Record<SelectionKind, string> = { explanation: "Giải thích", translation: "Dịch → Tiếng Anh", summary: "Tóm tắt" };

type Popover = { key: string; kind: SelectionKind; blockIds: string[]; status: "loading" | "ready" | "error"; result?: SelectionResult; error?: string };
type Place = { left: number; top: number; width?: number; maxHeight?: number; below?: boolean; anchored?: boolean } | null;

const keyOf = (kind: SelectionKind, ids: string[]) => `${kind}:${kind === "translation" ? "en" : "vi"}:${ids.join(",")}`;
const textOf = (block: DocumentPreviewBlock) => (block.text ?? "").trim();
const narrow = () => window.matchMedia("(max-width: 767px)").matches;
const region = (id: string) => document.querySelector<HTMLElement>(`[data-block-id="${CSS.escape(id)}"]`);

/** Screen box around every visible region of the given blocks; null when none is on screen. */
function anchorBox(ids: string[]) {
  const boxes = ids.map(region).filter((el): el is HTMLElement => !!el && el.offsetParent !== null).map((el) => el.getBoundingClientRect());
  const reader = document.querySelector(".ws-reader")?.getBoundingClientRect();
  const visible = boxes.filter((box) => reader && box.bottom > reader.top + 8 && box.top < reader.bottom - 8 && box.width > 0);
  if (!visible.length || !reader) return null;
  const page = region(ids.find((id) => region(id)) ?? ids[0])?.parentElement?.getBoundingClientRect();
  return { reader, page, left: Math.min(...visible.map((b) => b.left)), right: Math.max(...visible.map((b) => b.right)),
    top: Math.min(...visible.map((b) => b.top)), bottom: Math.max(...visible.map((b) => b.bottom)) };
}

/** A figure's caption: the nearest captioned text block on the same page, if OCR produced one. */
function captionFor(blocks: DocumentPreviewBlock[], block: DocumentPreviewBlock) {
  const index = blocks.findIndex((item) => item.id === block.id);
  const near = [...blocks.slice(index + 1, index + 3), ...blocks.slice(Math.max(0, index - 2), index).reverse()];
  return near.find((item) => item.page_number === block.page_number && textOf(item)
    && (item.block_type === "caption" || CAPTION.test(textOf(item)))) ?? null;
}

export function BlockAi({ documentId, version, blocks, selection, onSelectBlock, onSource, onPlace, onSection, onClear, onDragStart }: {
  documentId: string;
  /** Changes whenever the source changes, so saved results are re-read. */
  version: string;
  /** Every block of the document in reading order (corrected text and type). */
  blocks: DocumentPreviewBlock[];
  /** Selected blocks in reading order; the first is the one clicked first. */
  selection: DocumentPreviewBlock[];
  onSelectBlock: (block: DocumentPreviewBlock) => void;
  onSource: (blockId: string) => void;
  onPlace: (ids: string[]) => void;
  onSection: (() => void) | null;
  onClear: () => void;
  onDragStart: (event: DragEvent<HTMLDivElement>) => void;
}) {
  const [saved, setSaved] = useState<{ version: string; fingerprint: string; configured: boolean; minChars: number; results: Map<string, SelectionResult> } | null>(null);
  const [popover, setPopover] = useState<Popover | null>(null);
  const [barPlace, setBarPlace] = useState<Place>(null);
  const [popPlace, setPopPlace] = useState<Place>(null);
  const [copied, setCopied] = useState(false);
  const bar = useRef<HTMLDivElement>(null);
  const pop = useRef<HTMLElement>(null);
  const ids = selection.map((block) => block.id);
  const idsKey = ids.join(",");
  const popoverIds = popover?.blockIds.join(",") ?? "";

  useEffect(() => {
    const abort = new AbortController();
    listSelectionResults(documentId, abort.signal).then((list) => {
      const results = new Map<string, SelectionResult>();
      for (const item of [...list.results].reverse()) if (item.is_current) results.set(keyOf(item.kind, item.block_ids), item);
      setSaved({ version, fingerprint: list.source_fingerprint, configured: list.configured, minChars: list.min_text_chars, results });
    }).catch(() => { /* Tasks still work; they report their own errors. */ });
    return () => abort.abort();
  }, [documentId, version]);

  // Follow the source while the page scrolls or the panels open; phones use fixed bottom placement instead.
  useEffect(() => {
  const place = () => {
    // Shift+click extras are marked here: regions are re-created as PDF pages scroll in and out.
    const extra = new Set(idsKey.split(",").slice(1));
    document.querySelectorAll<HTMLElement>("[data-multi-selected]").forEach((el) => { if (!extra.has(el.dataset.blockId ?? "")) delete el.dataset.multiSelected; });
    extra.forEach((id) => { const el = region(id); if (el) el.dataset.multiSelected = "true"; });
    if (narrow()) { setBarPlace(null); setPopPlace(null); return; }
    const box = idsKey ? anchorBox(idsKey.split(",")) : null;
    const width = bar.current?.offsetWidth ?? 320;
    const frame = document.querySelector(".ws-reader")?.getBoundingClientRect();
    // Always out of the page flow, so showing it never shifts the document. Without a visible
    // region (no coordinates, or scrolled away) it waits at the reader's top edge.
    setBarPlace(box ? { anchored: true, left: Math.max(box.reader.left + 8, Math.min(box.left, box.reader.right - width - 8)),
      // Above the source; under it when the source is at the top edge, never over its text.
      top: box.top - 46 >= box.reader.top + 8 ? box.top - 46 : Math.min(box.bottom + 6, box.reader.bottom - 48) }
      : frame ? { left: frame.left + 8, top: frame.top + 8 } : null);
    if (!popoverIds) return;
    const target = anchorBox(popoverIds.split(","));
    const reader = document.querySelector(".ws-reader")?.getBoundingClientRect();
    if (!reader) return;
    const w = Math.min(380, window.innerWidth - 24);
    if (!target) { setPopPlace({ left: reader.right - w - 12, top: reader.top + 56, maxHeight: window.innerHeight - reader.top - 72 }); return; }
    const page = target.page ?? target;
    const top = Math.max(reader.top + 8, Math.min(target.top, window.innerHeight - 260));
    // Beside the page (it may float over the AI panel's edge), down to a 300px-wide card.
    const right = Math.min(w, window.innerWidth - page.right - 24);
    if (right >= 300) setPopPlace({ left: page.right + 12, top, width: right, maxHeight: window.innerHeight - top - 12 });
    else if (page.left - reader.left >= w + 20) setPopPlace({ left: page.left - w - 12, top, maxHeight: window.innerHeight - top - 12 });
    else {
      // No room beside the page: sit under the source rather than cover it.
      const below = Math.min(target.bottom + 10, window.innerHeight - 220);
      setPopPlace({ left: Math.max(reader.left + 8, Math.min(target.left, reader.right - w - 8)), top: below, maxHeight: window.innerHeight - below - 12, below: true });
    }
  };
    let raf = requestAnimationFrame(place);
    const schedule = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(place); };
    window.addEventListener("scroll", schedule, true);
    window.addEventListener("resize", schedule);
    const observer = new ResizeObserver(schedule);
    const center = document.querySelector(".ws-center");
    if (center) observer.observe(center);
    return () => { cancelAnimationFrame(raf); window.removeEventListener("scroll", schedule, true); window.removeEventListener("resize", schedule); observer.disconnect(); };
  }, [idsKey, popoverIds]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      const target = event.target as HTMLElement | null;
      if (target?.closest("input, textarea, select, [role=dialog], [contenteditable=true]")) return;
      if (popover) { setPopover(null); bar.current?.querySelector<HTMLButtonElement>("button")?.focus(); event.preventDefault(); }
      else if (idsKey) { const first = idsKey.split(",")[0]; onClear(); region(first)?.focus(); event.preventDefault(); }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [popover, idsKey, onClear]);

  /** When the card must sit under its source, scroll the page so source and card both fit. */
  function makeRoom(blockIds: string[]) {
    requestAnimationFrame(() => {
      if (narrow()) return;
      const box = anchorBox(blockIds), el = region(blockIds[0]);
      const host = el?.closest<HTMLElement>("[data-pdf-scroll], .ws-image-host");
      if (!box || !host) return;
      const w = Math.min(380, window.innerWidth - 24);
      const page = box.page ?? box;
      if (window.innerWidth - page.right - 24 >= 300 || page.left - box.reader.left >= w + 20) return;
      const overflow = box.bottom + 10 + 280 - window.innerHeight;
      const room = box.top - box.reader.top - 56;
      if (overflow > 0 && room > 0) host.scrollBy({ top: Math.min(overflow, room), behavior: "auto" });
    });
  }

  async function run(kind: SelectionKind, blockIds: string[]) {
    const key = keyOf(kind, blockIds);
    makeRoom(blockIds);
    const known = saved?.results.get(key);
    setCopied(false);
    if (known) { setPopover({ key, kind, blockIds, status: "ready", result: { ...known, cached: true } }); return; }
    setPopover({ key, kind, blockIds, status: "loading" });
    try {
      // Without a fingerprint yet, read it first; reading is free.
      const fingerprint = saved?.fingerprint ?? (await listSelectionResults(documentId)).source_fingerprint;
      const result = await buildSelectionResult(documentId, fingerprint, blockIds, kind, "en");
      setSaved((current) => current && { ...current, results: new Map(current.results).set(key, result) });
      setPopover((current) => current?.key === key ? { ...current, status: "ready", result } : current);
    } catch (reason) {
      const error = reason instanceof Error ? reason.message : "Không thể tạo kết quả.";
      setPopover((current) => current?.key === key ? { ...current, status: "error", error } : current);
    }
  }

  function flash(blockId: string) {
    const el = region(blockId);
    if (!el) { onSource(blockId); return; }
    el.scrollIntoView({ block: "center", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    el.classList.remove("ws-block-flash");
    void el.offsetWidth;
    el.classList.add("ws-block-flash");
    window.setTimeout(() => el.classList.remove("ws-block-flash"), 1400);
  }

  function roving(event: React.KeyboardEvent<HTMLDivElement>) {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    const buttons = [...event.currentTarget.querySelectorAll<HTMLButtonElement>("button:not(:disabled)")];
    const at = buttons.indexOf(document.activeElement as HTMLButtonElement);
    const next = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1
      : (at + (event.key === "ArrowRight" ? 1 : -1) + buttons.length) % buttons.length;
    buttons[next]?.focus();
    event.preventDefault();
  }

  const first = selection[0];
  const minText = saved?.minChars ?? MIN_TEXT;
  const multi = selection.length > 1;
  const text = selection.map(textOf).join(" ");
  const heading = !multi && first && HEADINGS.has(first.block_type);
  const caption = !multi && first && !textOf(first) ? captionFor(blocks, first) : null;
  const pages = selection.map((block) => block.page_number);
  const label = multi ? `${selection.length} đoạn · Tr.${Math.min(...pages)}${Math.max(...pages) !== Math.min(...pages) ? `–${Math.max(...pages)}` : ""}`
    : first ? `Đoạn đang chọn · Trang ${first.page_number}` : "";
  const isSaved = (kind: SelectionKind) => saved?.results.has(keyOf(kind, ids));
  const task = (kind: SelectionKind, icon: React.ReactNode, name = LABELS[kind]) =>
    <button type="button" onClick={() => void run(kind, ids)} aria-pressed={popover?.key === keyOf(kind, ids)}>
      {icon}{name}{isSaved(kind) && <span className="ws-saved-dot" title="Đã lưu, mở lại không tốn phí" aria-label="(đã lưu)" />}
    </button>;

  const result = popover?.result;
  return <>
    {first && <div ref={bar} className="ws-selection-bar" role="toolbar" aria-label="AI cho đoạn đang chọn" draggable
      data-floating={barPlace?.anchored ? "true" : "false"} data-placed={barPlace ? "true" : "false"} onDragStart={onDragStart} onKeyDown={roving}
      style={barPlace ? { left: barPlace.left, top: barPlace.top } : undefined}>
      <span className="ws-selection-label">{label}</span>
      {!text ? <>
        <span className="ws-selection-hint">AI chưa xem được hình.</span>
        {caption && <button type="button" onClick={() => { onSelectBlock(caption); void run("explanation", [caption.id]); }}><Lightbulb size={15} aria-hidden="true" />Giải thích chú thích</button>}
      </> : <>
        {!heading && !multi && text.length >= minText && task("explanation", <Lightbulb size={15} aria-hidden="true" />)}
        {task("translation", <Languages size={15} aria-hidden="true" />, "Dịch → EN")}
        {(multi || text.length >= SUMMARY_FROM) && text.length >= minText && task("summary", <FileText size={15} aria-hidden="true" />)}
      </>}
      {onSection && !multi && <button type="button" onClick={onSection} title="Trắc nghiệm, tự luận, flashcards và tóm tắt cho cả mục"><ListTree size={15} aria-hidden="true" />AI cho cả mục</button>}
      <button type="button" onClick={() => onPlace(ids)}><LayoutDashboard size={15} aria-hidden="true" />Lên Canvas</button>
      {multi && <button type="button" onClick={onClear} aria-label="Bỏ chọn các đoạn"><X size={15} aria-hidden="true" /></button>}
    </div>}

    {popover && <section ref={pop} className="ws-popover" role="region" aria-label={`Kết quả ${LABELS[popover.kind]}`} aria-busy={popover.status === "loading"}
      data-below={popPlace?.below ? "true" : "false"} data-placed={popPlace ? "true" : "false"}
      style={popPlace ? { left: popPlace.left, top: popPlace.top, width: popPlace.width, maxHeight: popPlace.maxHeight } : undefined}>
      <header className="ws-popover-head">
        <div className="min-w-0">
          <p className="ws-eyebrow">{LABELS[popover.kind]} · {popover.blockIds.length > 1 ? `${popover.blockIds.length} đoạn` : "1 đoạn"}</p>
          {/* Only an explanation has its own title (the topic); the others would repeat the label. */}
          {result && popover.kind === "explanation" && <h3 title={result.title}>{result.title}</h3>}
        </div>
        <button type="button" className="ws-popover-close" onClick={() => setPopover(null)} aria-label="Đóng kết quả"><X size={16} aria-hidden="true" /></button>
      </header>
      <div className="ws-popover-body">
        {popover.status === "loading" && <div role="status" className="ws-popover-loading">
          <p><LoaderCircle size={15} className="animate-spin" aria-hidden="true" />Đang tạo… có thể mất vài chục giây.</p>
          <div aria-hidden="true"><span /><span /><span /></div>
        </div>}
        {popover.status === "error" && <div role="alert" className="ws-popover-error">
          <p>{popover.error}</p>
          <button type="button" onClick={() => void run(popover.kind, popover.blockIds)}>Thử lại</button>
        </div>}
        {result && <ol className="ws-popover-points">{result.points.map((point, index) => <li key={index}>
          <p>{point.text}</p>
          <span className="ws-cite-row">{point.citations.map((cite, i) => <button key={i} type="button" className="ws-cite" title={cite.quote}
            onClick={() => flash(cite.block_id)} aria-label={`Xem nguồn trang ${cite.page_number}: ${cite.quote}`}>Tr.{cite.page_number}</button>)}</span>
        </li>)}</ol>}
      </div>
      {result && <footer className="ws-popover-foot">
        <span role="status">{result.cached ? "● Đã lưu · mở lại không tốn phí" : "Đã lưu kết quả"}</span>
        <button type="button" onClick={() => {
          void navigator.clipboard?.writeText(result.points.map((point) => point.text).join("\n\n")).then(() => setCopied(true));
        }}><Copy size={14} aria-hidden="true" />{copied ? "Đã chép" : "Sao chép"}</button>
      </footer>}
    </section>}
  </>;
}
