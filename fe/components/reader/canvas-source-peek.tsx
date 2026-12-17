"use client";

import { useEffect, useRef, useState } from "react";
import { BookOpen, ChevronLeft, ChevronRight, X } from "lucide-react";
import type { DocumentPreviewBlock } from "@/types/documents";
import { FigureCrop } from "./canvas-figure";

/** What a "Xem nguồn" asks to show: the source blocks, the page to start on and, for a citation, the quoted words. */
export type SourcePeek = { id: number; title: string; page: number; ids: string[]; quote?: string; openInReader: () => void };

const hasBox = (b: DocumentPreviewBlock) => b.coordinate_system === "normalized_0_1" && b.bbox?.length === 4 && b.bbox.every(Number.isFinite);

function marked(text: string, quote?: string) {
  const at = quote ? text.indexOf(quote) : -1;
  if (!quote || at < 0) return text;
  return <>{text.slice(0, at)}<mark>{quote}</mark>{text.slice(at + quote.length)}</>;
}

/** The source of a canvas card, in a panel that slides over the right of the board: the page with the source
 * outlined and its text below. The board stays where it was; "Mở trong Đọc" switches to the reader as before. */
export function CanvasSourcePeek({ peek, blocks, pageCount, fileUrl, isPdf, onClose }: {
  peek: SourcePeek; blocks: DocumentPreviewBlock[]; pageCount: number; fileUrl: string; isPdf: boolean; onClose: () => void;
}) {
  const [page, setPage] = useState(peek.page);
  const panel = useRef<HTMLElement>(null);
  useEffect(() => { panel.current?.focus(); }, [peek]);
  // Escape closes the panel wherever focus went, e.g. after a page button became disabled.
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; }, [onClose]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && !document.querySelector(".canvas-read-dialog[open]")) close.current(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  const wanted = new Set(peek.ids);
  const here = blocks.filter(b => wanted.has(b.id) && b.page_number === page);
  const sourcePages = Array.from(new Set(blocks.filter(b => wanted.has(b.id)).map(b => b.page_number))).sort((a, b) => a - b);
  const go = (n: number) => setPage(Math.min(pageCount, Math.max(1, n)));
  return <aside ref={panel} tabIndex={-1} className="canvas-peek" aria-label="Xem nguồn">
    <header className="canvas-peek-head">
      <div><p className="canvas-peek-kicker">Nguồn · Trang {page}/{pageCount}</p><h2 title={peek.title}>{peek.title}</h2></div>
      <button type="button" aria-label="Đóng xem nguồn" onClick={onClose}><X size={17} /></button>
    </header>
    <div className="canvas-peek-tools">
      <button type="button" aria-label="Trang trước" disabled={page <= 1} onClick={() => go(page - 1)}><ChevronLeft size={16} /></button>
      <button type="button" aria-label="Trang sau" disabled={page >= pageCount} onClick={() => go(page + 1)}><ChevronRight size={16} /></button>
      {sourcePages.length > 1 && <span className="canvas-peek-pages">Nguồn ở trang {sourcePages.map(n => <button type="button" key={n} aria-pressed={n === page} onClick={() => go(n)}>{n}</button>)}</span>}
      <button type="button" className="canvas-peek-reader" onClick={peek.openInReader}><BookOpen size={15} />Mở trong Đọc</button>
    </div>
    <div className="canvas-peek-body">
      <div className="canvas-peek-page">
        <FigureCrop key={page} fileUrl={fileUrl} isPdf={isPdf} page={page} bbox={[0, 0, 1, 1]} label={`Trang ${page}`} width={440} />
        {here.filter(hasBox).map(b => <span key={b.id} className="canvas-peek-box" data-peek-block={b.id}
          style={{ left: `${b.bbox![0] * 100}%`, top: `${b.bbox![1] * 100}%`, width: `${(b.bbox![2] - b.bbox![0]) * 100}%`, height: `${(b.bbox![3] - b.bbox![1]) * 100}%` }} />)}
      </div>
      {here.length > 0 ? <ol className="canvas-peek-text">{here.map(b => <li key={b.id}>{marked(b.corrected_text ?? b.text ?? "(Hình, không có chữ)", peek.quote)}</li>)}</ol>
        : <p className="canvas-peek-empty">Trang này không có đoạn nguồn của thẻ.</p>}
    </div>
  </aside>;
}
