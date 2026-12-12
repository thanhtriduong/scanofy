"use client";

import { forwardRef, useEffect, useImperativeHandle, useRef, type ReactNode } from "react";
import { PanelLeftClose, PanelRightClose, X } from "lucide-react";

export type PanelHandle = {
  /** Show the panel: docked column on wide screens, modal drawer otherwise. */
  open: () => void;
  toggle: () => void;
  /** Close only when the panel is a drawer covering the document. */
  closeDrawer: () => void;
};
type Props = {
  side: "left" | "right";
  label: string;
  title: ReactNode;
  /** Minimum viewport width at which the panel docks beside the document. */
  dockFrom: number;
  children: ReactNode;
  onOpenChange?: (open: boolean) => void;
};

/**
 * One persistent subtree per side. Changing viewport width moves the same dialog between a docked
 * column and a drawer, so drafts, scroll and AI results never remount.
 */
export const WorkspacePanel = forwardRef<PanelHandle, Props>(function WorkspacePanel({ side, label, title, dockFrom, children, onOpenChange }, ref) {
  const wrapper = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const docked = useRef(false);
  const collapsed = useRef(false);
  const returnTo = useRef<HTMLElement | null>(null);
  const notify = useRef(onOpenChange);
  useEffect(() => { notify.current = onOpenChange; }, [onOpenChange]);

  function publish() {
    const panel = dialog.current, box = wrapper.current;
    if (!panel || !box) return;
    box.dataset.docked = String(docked.current);
    box.dataset.open = String(panel.open);
    notify.current?.(panel.open);
  }
  function show() {
    const panel = dialog.current;
    if (!panel) return;
    if (docked.current) { collapsed.current = false; if (!panel.open) panel.show(); }
    else if (!panel.open) { returnTo.current = document.activeElement as HTMLElement | null; panel.showModal(); }
    publish();
  }
  function hide() {
    const panel = dialog.current;
    if (!panel?.open) return;
    if (docked.current) collapsed.current = true;
    panel.close();
  }
  useImperativeHandle(ref, () => ({
    open: show,
    toggle() { if (dialog.current?.open) hide(); else show(); },
    closeDrawer() { if (!docked.current && dialog.current?.open) { returnTo.current = null; dialog.current.close(); } },
  }));

  useEffect(() => {
    const panel = dialog.current;
    if (!panel) return;
    const sync = () => {
      const wide = window.innerWidth >= dockFrom;
      if (wide === docked.current && (!wide || panel.open !== collapsed.current)) { publish(); return; }
      const active = document.activeElement as HTMLElement | null;
      const focusInside = !!active && panel.contains(active);
      returnTo.current = null;
      panel.close();
      docked.current = wide;
      if (wide && !collapsed.current) {
        panel.show();
        if (focusInside) active.focus({ preventScroll: true });
      }
      publish();
    };
    const frame = requestAnimationFrame(sync);
    window.addEventListener("resize", sync);
    return () => { cancelAnimationFrame(frame); window.removeEventListener("resize", sync); };
  }, [dockFrom]);

  const CloseIcon = side === "left" ? PanelLeftClose : PanelRightClose;
  return <div ref={wrapper} className={`ws-panel ws-panel-${side}`} data-docked="false" data-open="false">
    <dialog ref={dialog} className="ws-panel-dialog" aria-label={label}
      onKeyDown={event => {
        if (event.key !== "Tab" || docked.current) return;
        // Whatever the browser picks next, a drawer keeps focus inside itself.
        const panel = event.currentTarget;
        requestAnimationFrame(() => { if (panel.open && !docked.current && !panel.contains(document.activeElement)) panel.querySelector<HTMLElement>(".ws-panel-heading button")?.focus(); });
        const stops = Array.from(event.currentTarget.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), summary, [tabindex="0"]'))
          .filter(element => element.getClientRects().length > 0);
        const first = stops[0], last = stops[stops.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }}
      onClose={() => {
        publish();
        const target = returnTo.current;
        returnTo.current = null;
        if (target?.isConnected) target.focus();
      }}>
      <header className="ws-panel-heading">
        <h2>{title}</h2>
        <button type="button" className="ws-icon-button" aria-label={`Đóng ${label}`} onClick={hide}>
          <CloseIcon className="ws-when-docked" size={17} aria-hidden="true" /><X className="ws-when-drawer" size={18} aria-hidden="true" />
        </button>
      </header>
      <div className="ws-panel-body">{children}</div>
    </dialog>
  </div>;
});
