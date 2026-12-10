"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef, useState, useSyncExternalStore } from "react";
import { Library, Menu, Moon, PanelLeftClose, PanelLeftOpen, Sun, X } from "lucide-react";
import "./shell.css";

function subscribeTheme(callback: () => void) {
  window.addEventListener("scanofy-theme", callback);
  return () => window.removeEventListener("scanofy-theme", callback);
}
function themeSnapshot() { return document.documentElement.dataset.theme === "dark"; }

export function AppSidebar() {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const dark = useSyncExternalStore(subscribeTheme, themeSnapshot, () => false);
  function toggleTheme() {
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    window.dispatchEvent(new Event("scanofy-theme"));
  }
  function closeNavigation() { dialog.current?.close(); }
  function navigation() {
    return <>
      <nav aria-label="Điều hướng chính" className="shell-navigation">
        <Link href="/" aria-label="Thư viện" aria-current={pathname === "/" ? "page" : undefined} onClick={closeNavigation}>
          <Library size={16} aria-hidden="true" /><span>Thư viện</span>
        </Link>
      </nav>
      <div className="shell-future"><p>Không gian làm việc</p><span>Tài liệu và nguồn của bạn</span></div>
      <div className="shell-bottom">
        <button type="button" onClick={toggleTheme} aria-label={dark ? "Chuyển sang giao diện sáng" : "Chuyển sang giao diện tối"} aria-pressed={dark}>
          {dark ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}<span>{dark ? "Giao diện sáng" : "Giao diện tối"}</span>
        </button>
        <details className="shell-roadmap"><summary>Sắp có</summary><p>Tri thức · Luyện tập · Cài đặt</p></details>
      </div>
    </>;
  }
  return <>
    <aside className="app-sidebar" data-collapsed={collapsed} aria-label="Điều hướng workspace">
      <div className="shell-brand"><Link href="/" aria-label="Scanofy — Thư viện"><span className="shell-logo">S</span><span className="shell-brand-label">Scanofy<small>Document intelligence</small></span></Link></div>
      <button type="button" className="shell-collapse" aria-expanded={!collapsed} aria-label={collapsed ? "Mở rộng thanh điều hướng" : "Thu gọn thanh điều hướng"} onClick={() => setCollapsed(value => !value)}>
        {collapsed ? <PanelLeftOpen size={16} aria-hidden="true" /> : <PanelLeftClose size={16} aria-hidden="true" />}<span>Thu gọn</span>
      </button>
      {navigation()}

    </aside>
    <div className="shell-mobile-bar"><Link href="/" className="shell-mobile-brand">Scanofy</Link><button type="button" ref={trigger} aria-label="Mở điều hướng workspace" aria-haspopup="dialog" onClick={() => dialog.current?.showModal()}><Menu size={18} aria-hidden="true" /></button></div>
    <dialog ref={dialog} className="shell-dialog" aria-labelledby="shell-dialog-title" onClose={() => trigger.current?.focus()} onClick={event => { if (event.target === event.currentTarget) closeNavigation(); }}>
      <div className="shell-dialog-body"><div className="shell-dialog-heading"><h2 id="shell-dialog-title">Không gian Scanofy</h2><button type="button" autoFocus aria-label="Đóng điều hướng workspace" onClick={closeNavigation}><X size={18} aria-hidden="true" /></button></div>{navigation()}</div>
    </dialog>
  </>;
}
