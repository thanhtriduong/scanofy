"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { FileText, Trash2 } from "lucide-react";
import { StatusBadge } from "@/components/ui/status-badge";
import { getDocumentFileUrl } from "@/lib/api";
import { formatBytes, formatDocumentDate } from "@/lib/document-ui";
import type { DocumentRecord } from "@/types/documents";

const IMAGE_TYPES = new Set(["png", "jpg", "jpeg", "webp"]);
const BUSY = new Set(["uploaded", "queued", "processing", "normalizing"]);

/* First-page previews: rendered once per file version, two at a time, kept for the session. */
const previews = new Map<string, Promise<string | null>>();
let running = 0;
const waiting: (() => void)[] = [];
let pdfjsReady: Promise<{ pdfjs: typeof import("pdfjs-dist"); worker: import("pdfjs-dist").PDFWorker }> | null = null;

async function slot<T>(work: () => Promise<T>) {
  if (running >= 2) await new Promise<void>((resolve) => waiting.push(resolve));
  running += 1;
  try { return await work(); } finally { running -= 1; waiting.shift()?.(); }
}

function loadPdfjs() {
  // Its own worker: the reader sets and later terminates the global one.
  pdfjsReady ??= import("pdfjs-dist").then((pdfjs) => ({ pdfjs, worker: pdfjs.PDFWorker.create({
    port: new Worker(new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url), { type: "module" }) }) }));
  return pdfjsReady;
}

function pdfPreview(doc: DocumentRecord) {
  const key = `${doc.id}:${doc.updated_at}`;
  if (!previews.has(key)) previews.set(key, slot(async () => {
    try {
      const { pdfjs, worker } = await loadPdfjs();
      const task = pdfjs.getDocument({ url: new URL(getDocumentFileUrl(doc.id), window.location.origin).href, worker });
      const pdf = await task.promise;
      try {
        const page = await pdf.getPage(1);
        const base = page.getViewport({ scale: 1 });
        const viewport = page.getViewport({ scale: (240 * Math.min(window.devicePixelRatio || 1, 2)) / base.width });
        const canvas = document.createElement("canvas");
        canvas.width = Math.ceil(viewport.width); canvas.height = Math.ceil(viewport.height);
        await page.render({ canvas, viewport }).promise;
        return canvas.toDataURL("image/jpeg", 0.82);
      } finally { void pdf.cleanup(); void task.destroy(); }
    } catch (reason) { console.warn("Library preview failed", doc.filename, reason); return null; }
  }));
  return previews.get(key)!;
}

function Preview({ doc }: { doc: DocumentRecord }) {
  const box = useRef<HTMLDivElement>(null);
  const isImage = IMAGE_TYPES.has(doc.file_type.toLowerCase());
  const isPdf = doc.file_type.toLowerCase() === "pdf";
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!isPdf || !box.current) return;
    let alive = true;
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      observer.disconnect();
      void pdfPreview(doc).then((url) => { if (alive) { setSrc(url); setFailed(!url); } });
    }, { rootMargin: "200px" });
    observer.observe(box.current);
    return () => { alive = false; observer.disconnect(); };
  }, [doc, isPdf]);

  const image = isImage ? getDocumentFileUrl(doc.id) : src;
  return (
    <div ref={box} className="library-card-preview" aria-hidden="true">
      {image && !failed
        // eslint-disable-next-line @next/next/no-img-element -- data URL or authenticated proxy file, nothing to optimise
        ? <img src={image} alt="" loading="lazy" decoding="async" onError={() => setFailed(true)} />
        : <span className="library-card-placeholder" data-loading={isPdf && !src && !failed ? "true" : undefined}>
            <FileText className="h-6 w-6" /><span>{doc.file_type.toUpperCase()}</span>
          </span>}
    </div>
  );
}

export function DocumentCard({ doc, deleting, disabled, onDelete }: {
  doc: DocumentRecord; deleting: boolean; disabled: boolean; onDelete: (doc: DocumentRecord) => void;
}) {
  const pages = doc.profile?.page_count;
  const name = doc.filename.replace(/\.[a-z0-9]{2,5}$/i, "");
  const meta = [doc.file_type.toUpperCase(), pages ? `${pages} trang` : null, doc.profile?.size_bytes ? formatBytes(doc.profile.size_bytes) : null].filter(Boolean).join(" · ");
  return (
    <li className="library-card">
      <Preview doc={doc} />
      <div className="flex flex-1 flex-col gap-1 p-4">
        <h2 className="text-sm font-medium leading-5">
          <Link href={`/documents/${doc.id}`} title={doc.filename} className="library-card-link line-clamp-2 break-words">{name}</Link>
        </h2>
        <p className="text-xs text-muted-foreground">{meta}</p>
        <div className="mt-auto flex items-center justify-between gap-2 pt-3">
          <StatusBadge status={doc.status} />
          <time dateTime={doc.updated_at} className="truncate text-xs text-muted-foreground">{formatDocumentDate(doc.updated_at)}</time>
        </div>
      </div>
      <button type="button" aria-label={`Xóa ${doc.filename}`} title="Xóa tài liệu" disabled={disabled || BUSY.has(doc.status)} onClick={() => onDelete(doc)}
        className="library-card-delete scanofy-control grid h-8 w-8 place-items-center border bg-background text-muted-foreground hover:bg-danger-soft hover:text-danger disabled:cursor-not-allowed disabled:opacity-40">
        <Trash2 className={`h-4 w-4 ${deleting ? "animate-pulse" : ""}`} aria-hidden="true" />
      </button>
    </li>
  );
}
