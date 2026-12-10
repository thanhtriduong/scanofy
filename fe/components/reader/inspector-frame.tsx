"use client";

import { useEffect, useId, useImperativeHandle, useRef, useState, type CSSProperties, type ReactNode, type Ref } from "react";
import { PanelRight, PanelRightClose, X } from "lucide-react";

export type InspectorHandle = { revealSource: () => void };

/** One persistent subtree; changing viewport never reparents or remounts editors. */
export function InspectorFrame({ children, ref, navigation = true, label = "Mục lục & nguồn", suspended = false }: {
  children: ReactNode; ref: Ref<InspectorHandle>; navigation?: boolean; label?: string; suspended?: boolean;
}) {
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const returnFocus = useRef(false);
  const wide = useRef(false);
  const collapsedRef = useRef(false);
  const [collapsed, setCollapsed] = useState(false);
  const [width, setWidth] = useState(360);
  const [notice, setNotice] = useState("");
  useImperativeHandle(ref, () => ({ revealSource() {
    if (!wide.current) {
      returnFocus.current = false;
      dialog.current?.close();
      requestAnimationFrame(() => {
        const source = document.querySelector<HTMLElement>('[data-block-id][aria-pressed="true"]')
          ?? document.querySelector<HTMLElement>('[data-pdf-scroll], [data-image-surface]');
        if (source) { if (!source.hasAttribute("tabindex")) source.tabIndex = -1; source.focus({ preventScroll: true }); }
      });
    }
  } }), []);
  useEffect(() => {
    const panel = dialog.current;
    const layout = panel?.closest<HTMLElement>(".reader-layout");
    if (!panel || !layout) return;
    const update = () => {
      if (suspended) { returnFocus.current = false; panel.close(); return; }
      const next = window.innerWidth >= 1280 && layout.clientWidth >= 920;
      layout.dataset.inspectorWide = String(next);
      if (next !== wide.current || !panel.open && next && !collapsedRef.current) {
        const active = document.activeElement as HTMLElement | null;
        const focusWasInside = active && panel.contains(active);
        returnFocus.current = false;
        panel.close();
        wide.current = next;
        if (next && !collapsedRef.current) {
          panel.show();
          if (active && active !== document.body) active.focus({ preventScroll: true });
          else (document.activeElement as HTMLElement | null)?.blur();
        } else if (focusWasInside) requestAnimationFrame(() => trigger.current?.focus());
      }
      layout.style.setProperty("--reader-height", `${Math.max(280, window.innerHeight - layout.getBoundingClientRect().top)}px`);
    };
    const observer = new ResizeObserver(update);
    observer.observe(layout);
    const chrome = layout.parentElement;
    if (chrome) observer.observe(chrome);
    window.addEventListener("resize", update);
    layout.parentElement?.addEventListener("toggle", update, true);
    update();
    return () => { observer.disconnect(); window.removeEventListener("resize", update); chrome?.removeEventListener("toggle", update, true); };
  }, [suspended]);
  function section(selector: string) {
    const target = dialog.current?.querySelector<HTMLElement>(selector);
    if (target) { target.scrollIntoView({ block: "start", behavior: "auto" }); setNotice(""); }
    else setNotice("Chọn một mục trong cây để chuẩn bị nội dung và dùng AI.");
  }
  function resize(next: number) {
    const value = Math.max(320, Math.min(400, next));
    setWidth(value);
    dialog.current?.closest<HTMLElement>(".reader-layout")?.style.setProperty("--inspector-width", `${value}px`);
  }
  return <div className="inspector-frame" data-collapsed={collapsed} style={{ "--inspector-width": `${width}px` } as CSSProperties}>
    <button ref={trigger} type="button" className="inspector-trigger scanofy-control" aria-haspopup="dialog" aria-controls={id}
      onClick={() => {
        returnFocus.current = true;
        if (wide.current) { collapsedRef.current = false; setCollapsed(false); dialog.current?.show(); }
        else dialog.current?.showModal();
      }}><PanelRight size={16} aria-hidden="true" /><span>{label}</span></button>
    <div role="separator" tabIndex={0} aria-label="Thay đổi chiều rộng Inspector" aria-orientation="vertical"
      aria-valuemin={320} aria-valuemax={400} aria-valuenow={width} className="inspector-resizer"
      onKeyDown={event => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        resize(event.key === "Home" ? 320 : event.key === "End" ? 400 : width + (event.key === "ArrowLeft" ? 16 : -16));
      }}
      onPointerDown={event => { if (event.button === 0) event.currentTarget.setPointerCapture(event.pointerId); }}
      onPointerMove={event => {
        if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
        const bounds = event.currentTarget.closest(".reader-layout")!.getBoundingClientRect();
        resize(Math.round(bounds.right - event.clientX));
      }}
      onPointerUp={event => { if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); }} />
    <dialog id={id} ref={dialog} className="inspector-dialog" aria-label="Inspector tài liệu"
      onKeyDown={event => {
        if (event.key !== "Tab" || wide.current) return;
        const stops = Array.from(event.currentTarget.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), summary, [tabindex="0"]'))
          .filter(element => element.getClientRects().length > 0);
        const first = stops[0], last = stops[stops.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }}
      onClose={() => { if (returnFocus.current) { trigger.current?.focus(); returnFocus.current = false; } }}>
      <header className="inspector-heading"><h2>Không gian tài liệu</h2>
        <button type="button" className="inspector-collapse" aria-label="Thu gọn Inspector" onClick={() => {
          collapsedRef.current = true; setCollapsed(true); returnFocus.current = false; dialog.current?.close();
          requestAnimationFrame(() => trigger.current?.focus());
        }}><PanelRightClose size={18} aria-hidden="true" /></button>
        <button type="button" className="inspector-close" aria-label="Đóng Inspector" onClick={() => dialog.current?.close()}><X size={18} aria-hidden="true" /></button></header>
      {navigation && <nav aria-label="Vùng trong Inspector" className="inspector-jumps"><button type="button" onClick={() => section('[aria-label="Cây nội dung"]')}>Mục lục</button><button type="button" onClick={() => section('[aria-label^="Nội dung trang"]')}>Nguồn</button><button type="button" onClick={() => section('[aria-label="Nội dung cho AI"]')}>AI</button></nav>}
      <details className="inspector-size"><summary>Kích thước panel</summary><label>Chiều rộng Inspector<input type="range" min="320" max="400" step="1" value={width} onChange={event => resize(Number(event.target.value))} /></label></details>
      {notice && <p role="status" className="p-3 text-xs text-muted-foreground">{notice}</p>}
      <div className="inspector-content">{children}</div>
    </dialog>
  </div>;
}
