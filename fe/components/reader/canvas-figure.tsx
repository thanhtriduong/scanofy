"use client";

import { useEffect, useRef, useState } from "react";
import type { PDFDocumentProxy } from "pdfjs-dist";

/** One PDF per file URL, shared by every figure card: a lesson board may hold many figures from one document. */
const pdfs = new Map<string, Promise<PDFDocumentProxy>>();
let worker: Worker | null = null;
function loadPdf(fileUrl: string) {
  let task = pdfs.get(fileUrl);
  if (!task) {
    task = (async () => {
      const pdfjs = await import("pdfjs-dist");
      worker ??= new Worker(new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url), { type: "module" });
      pdfjs.GlobalWorkerOptions.workerPort = worker;
      return pdfjs.getDocument({ url: new URL(fileUrl, window.location.origin).href }).promise;
    })();
    task.catch(() => pdfs.delete(fileUrl));
    pdfs.set(fileUrl, task);
  }
  return task;
}

const images = new Map<string, Promise<HTMLImageElement>>();
function loadImage(fileUrl: string) {
  let task = images.get(fileUrl);
  if (!task) {
    task = new Promise((resolve, reject) => { const img = new Image(); img.onload = () => resolve(img); img.onerror = reject; img.src = fileUrl; });
    task.catch(() => images.delete(fileUrl));
    images.set(fileUrl, task);
  }
  return task;
}

/** Draws the region `bbox` (normalized 0–1 to the displayed page) of the source page, at about `width` CSS pixels. */
export function FigureCrop({ fileUrl, isPdf, page, bbox, label, width = 300 }: {
  fileUrl: string; isPdf: boolean; page: number; bbox: number[]; label: string; width?: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const key = bbox.join(",");

  useEffect(() => {
    let disposed = false;
    let cancel: (() => void) | undefined;
    const [x0, y0, x1, y1] = key.split(",").map(Number);
    const fw = Math.max(x1 - x0, .01), fh = Math.max(y1 - y0, .01);
    const out = width * Math.min(window.devicePixelRatio || 1, 2);
    async function draw() {
      try {
        const target = ref.current;
        if (!target) return;
        let source: CanvasImageSource, sw: number, sh: number;
        if (isPdf) {
          const pdf = await loadPdf(fileUrl), p = await pdf.getPage(page);
          const base = p.getViewport({ scale: 1 });
          const viewport = p.getViewport({ scale: Math.min(out / (base.width * fw), 4) });
          const full = document.createElement("canvas");
          full.width = Math.ceil(viewport.width); full.height = Math.ceil(viewport.height);
          const ctx = full.getContext("2d");
          if (!ctx || disposed) return;
          const task = p.render({ canvas: full, canvasContext: ctx, viewport });
          cancel = () => task.cancel();
          await task.promise;
          source = full; sw = full.width; sh = full.height;
        } else {
          const img = await loadImage(fileUrl);
          source = img; sw = img.naturalWidth; sh = img.naturalHeight;
        }
        if (disposed) return;
        const cw = Math.max(1, Math.round(fw * sw)), ch = Math.max(1, Math.round(fh * sh));
        const scale = Math.min(1, out / cw);
        target.width = Math.round(cw * scale); target.height = Math.round(ch * scale);
        target.getContext("2d")?.drawImage(source, x0 * sw, y0 * sh, cw, ch, 0, 0, target.width, target.height);
        setState("ready");
      } catch (reason) {
        if (!disposed && !(reason instanceof Error && reason.name === "RenderingCancelledException")) setState("error");
      }
    }
    void draw();
    return () => { disposed = true; cancel?.(); };
  }, [fileUrl, isPdf, page, key, width]);

  return <figure className="canvas-figure" data-state={state}>
    <canvas ref={ref} role="img" aria-label={label} hidden={state === "error"} />
    {state === "loading" && <span className="canvas-figure-note">Đang cắt hình từ trang {page}…</span>}
    {state === "error" && <span className="canvas-figure-note">Không vẽ được hình từ file gốc.</span>}
  </figure>;
}
