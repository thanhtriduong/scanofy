/* Scanofy prototype: map from the content tree, notes and user arrows on the canvas. No API calls. */
(() => {
"use strict";
const D = window.MAP_DATA;
const $ = (id) => document.getElementById(id);
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const clone = (v) => JSON.parse(JSON.stringify(v));
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const COL = 330, GAP = 14, CHAPTER_GAP = 64, NOTE_COLORS = ["yellow", "green", "blue", "pink"];
const NOTE_LABEL = { yellow: "vàng", green: "xanh lá", blue: "xanh dương", pink: "hồng" };

const board = $("board"), viewport = $("viewport"), world = $("world"), objsEl = $("objs"), framesEl = $("frames");
const S = {
  tree: clone(D.tree), version: 1, builtVersion: null, depth: 2, withResults: false,
  objs: new Map(), arrows: [], collapsed: new Set(), shownResults: new Set(),
  sel: null, focus: null, focusCam: null, editing: null, cam: { x: 40, y: 80, z: 1 },
  history: [], future: [], seq: 1, change: null, fresh: new Set(), renamed: new Set(),
};

/* ---------- tree helpers ---------- */
const node = (id) => S.tree.find((n) => n.id === id);
const children = (id) => S.tree.filter((n) => n.parent === id);
const ancestors = (id) => { const out = []; let n = node(id); while (n && n.parent) { out.push(n.parent); n = node(n.parent); } return out; };
const chapterOf = (id) => { let n = node(id); while (n && n.level > 1) n = node(n.parent); return n && n.level === 1 ? n : null; };
const pages = (n) => n.pages[0] === n.pages[1] ? `Tr.${n.pages[0]}` : `Tr.${n.pages[0]}–${n.pages[1]}`;
const KIND = ["Tài liệu", "Chương", "Mục", "Mục con"];

/* ---------- visibility ---------- */
function visible(o) {
  if (o.type === "note") return true;
  if (o.type === "node") {
    const n = node(o.ref);
    return !!n && S.builtVersion !== null && n.level <= S.depth && !ancestors(n.id).some((a) => S.collapsed.has(a));
  }
  if (o.type === "result") { const owner = S.objs.get("n:" + o.owner); return !!owner && visible(owner) && S.shownResults.has(o.owner); }
  return false;
}
const shown = () => [...S.objs.values()].filter(visible);
const title = (o) => o.type === "note" ? (o.text.trim() || "Ghi chú trống").slice(0, 60) : o.type === "node" ? node(o.ref).title : o.title;

/* ---------- history ---------- */
function snapshot() {
  return JSON.stringify({ objs: [...S.objs.values()].map(({ el, h, before, ...o }) => o), arrows: S.arrows, collapsed: [...S.collapsed],
    shown: [...S.shownResults], depth: S.depth, built: S.builtVersion, tree: S.tree, version: S.version, fresh: [...S.fresh] });
}
function restore(json) {
  const s = JSON.parse(json);
  for (const o of S.objs.values()) o.el?.remove();
  S.objs = new Map(s.objs.map((o) => [o.id, o]));
  S.arrows = s.arrows; S.collapsed = new Set(s.collapsed); S.shownResults = new Set(s.shown);
  S.depth = s.depth; S.builtVersion = s.built; S.tree = s.tree; S.version = s.version; S.fresh = new Set(s.fresh);
  if (S.sel && !(S.sel.kind === "obj" ? S.objs.has(S.sel.id) : S.arrows.some((a) => a.id === S.sel.id))) S.sel = null;
  syncDepthRadios(); render(); renderTree(); checkStale();
}
function remember() { S.history.push(snapshot()); if (S.history.length > 60) S.history.shift(); S.future = []; }
function undo() { if (!S.history.length) return toast("Không còn gì để hoàn tác."); S.future.push(snapshot()); restore(S.history.pop()); toast("Đã hoàn tác."); }
function redo() { if (!S.future.length) return; S.history.push(snapshot()); restore(S.future.pop()); toast("Đã làm lại."); }

/* ---------- objects ---------- */
function ensureNodeObjs() {
  for (const n of S.tree) {
    if (!S.objs.has("n:" + n.id)) S.objs.set("n:" + n.id, { id: "n:" + n.id, type: "node", ref: n.id, x: 0, y: 0, moved: false });
    for (const r of n.results ?? []) if (!S.objs.has("r:" + r.id))
      S.objs.set("r:" + r.id, { id: "r:" + r.id, type: "result", ref: r.id, owner: n.id, title: r.title, kind: r.kind, points: r.points, x: 0, y: 0, moved: false });
  }
}

function el(o) {
  if (o.el) return o.el;
  const e = document.createElement("div");
  e.className = "obj " + o.type;
  e.dataset.id = o.id;
  e.tabIndex = 0;
  e.setAttribute("role", "group");
  e.innerHTML = ["right", "left", "top", "bottom"].map((side) => `<span class="handle" data-side="${side}" title="Kéo để nối tới thẻ khác"></span>`).join("") + `<div class="content"></div>`;
  objsEl.append(e);
  o.el = e;
  return e;
}

function paint(o) {
  const e = el(o), c = e.querySelector(".content");
  e.setAttribute("aria-selected", String(S.sel?.kind === "obj" && S.sel.id === o.id));
  if (o.type === "node") {
    const n = node(o.ref), kids = children(n.id).filter((k) => k.level <= S.depth), results = n.results ?? [];
    const open = !S.collapsed.has(n.id);
    e.dataset.level = n.level;
    e.classList.toggle("has-collapse", kids.length > 0);
    e.setAttribute("aria-label", `${KIND[n.level]}: ${n.title}, ${pages(n)}`);
    const sig = [n.title, n.level, open, kids.length, results.length, S.shownResults.has(n.id), S.fresh.has(n.id), S.renamed.has(n.id)].join("|");
    if (c.dataset.sig !== sig) {
      c.dataset.sig = sig;
      c.innerHTML = `<div class="body"><p class="kind">${KIND[n.level]}${S.fresh.has(n.id) ? '<span class="badge-new">Mới</span>' : ""}${S.renamed.has(n.id) ? '<span class="badge-renamed">Đổi tên</span>' : ""}</p>
        <p class="title">${esc(n.title)}</p>
        <div class="foot"><span class="meta">${pages(n)} · ${n.blocks} đoạn</span>
        ${results.length ? `<button type="button" class="chip ai" data-act="results" aria-pressed="${S.shownResults.has(n.id)}" title="${S.shownResults.has(n.id) ? "Ẩn" : "Đặt"} kết quả AI đã lưu"><span class="dot"></span>${results.length} kết quả AI</button>` : ""}</div></div>
        ${kids.length ? `<button type="button" class="collapse" data-act="collapse" aria-expanded="${open}" aria-label="${open ? "Thu gọn" : "Mở"} ${kids.length} mục con">${open ? '<svg class="ic"><use href="#i-chev"/></svg>' : "+" + kids.length}</button>` : ""}`;
    }
  } else if (o.type === "result") {
    e.setAttribute("aria-label", `Kết quả AI: ${o.title}`);
    if (!c.dataset.sig) {
      c.dataset.sig = "1";
      c.innerHTML = `<div class="body"><p class="kind">${esc(o.kind)} · đã lưu</p><p class="title">${esc(o.title)}</p><ul>${o.points.map((p) => `<li>${esc(p)}</li>`).join("")}</ul></div>`;
    }
  } else {
    e.dataset.color = o.color;
    e.classList.toggle("editing", S.editing === o.id);
    e.setAttribute("aria-label", `Ghi chú: ${o.text.trim() || "trống"}`);
    if (!c.querySelector(".text")) c.innerHTML = `<div class="text" data-placeholder="Viết điều bạn hiểu…"></div>`;
    const t = c.querySelector(".text");
    if (S.editing !== o.id && t.textContent !== o.text) t.textContent = o.text;
  }
  e.style.transform = `translate(${o.x}px,${o.y}px)`;
}

/* ---------- layout from the tree ---------- */
function measure() { for (const o of shown()) { paint(o); o.h = o.el.offsetHeight; o.w = o.el.offsetWidth; } }

/** Left-to-right tree: each node is vertically centred on its visible children; results sit under their node. */
function layout({ all = false } = {}) {
  measure();
  const root = S.tree.find((n) => !n.parent);
  const place = (n, top) => {
    const o = S.objs.get("n:" + n.id);
    const res = (n.results ?? []).map((r) => S.objs.get("r:" + r.id)).filter((r) => r && visible(r));
    const own = o.h + res.reduce((sum, r) => sum + 10 + r.h, 0);
    const kids = children(n.id).filter((k) => visible(S.objs.get("n:" + k.id)));
    let span = 0;
    if (kids.length) {
      const gap = n.level === 0 ? CHAPTER_GAP : GAP;
      let y = top;
      kids.forEach((k, i) => { if (i) y += gap; y += place(k, y); });
      span = y - top;
    }
    const height = Math.max(own, span);
    const y = kids.length ? top + Math.max(0, (span - own) / 2) : top;
    const x = n.level * COL;
    if (all || !o.moved) { o.x = x; o.y = y; if (all) o.moved = false; }
    let ry = o.y + o.h + 10;
    for (const r of res) { if (all || !r.moved) { r.x = o.x + 16; r.y = ry; if (all) r.moved = false; } ry += r.h + 10; }
    if (kids.length && span < own) { /* children shorter than the node block: centre them */
      const shift = (own - span) / 2;
      for (const k of kids) shiftSubtree(k, shift, all);
    }
    return height;
  };
  place(root, 0);
}
function shiftSubtree(n, dy, all) {
  const o = S.objs.get("n:" + n.id);
  if (o && (all || !o.moved)) o.y += dy;
  for (const r of n.results ?? []) { const ro = S.objs.get("r:" + r.id); if (ro && (all || !ro.moved)) ro.y += dy; }
  for (const k of children(n.id)) if (visible(S.objs.get("n:" + k.id))) shiftSubtree(k, dy, all);
}

/* ---------- rendering ---------- */
let anim = 0;
function animate(fn, { from } = {}) {
  const before = new Map([...S.objs.values()].filter((o) => o.el && visible(o)).map((o) => [o.id, [o.x, o.y]]));
  fn();
  if (reduced()) { render(); fit(); return; }
  const list = shown();
  for (const o of list) {
    const start = before.get(o.id) ?? from?.(o);
    if (!start) continue;
    paint(o);
    o.el.classList.remove("animate");
    o.el.style.transform = `translate(${start[0]}px,${start[1]}px)`;
    if (!before.has(o.id)) o.el.classList.add("entering");
  }
  void objsEl.offsetWidth;
  for (const o of list) { o.el.classList.add("animate"); o.el.classList.remove("entering"); }
  render();
  const until = performance.now() + 420;
  cancelAnimationFrame(anim);
  const tick = () => { drawEdges(true); drawFrames(true); placeToolbar(); if (performance.now() < until) anim = requestAnimationFrame(tick); else { for (const o of list) o.el?.classList.remove("animate"); render(); } };
  anim = requestAnimationFrame(tick);
}
const live = (o, isLive) => {
  if (!isLive || !o.el) return [o.x, o.y];
  const m = new DOMMatrixReadOnly(getComputedStyle(o.el).transform);
  return [m.m41, m.m42];
};

function render() {
  const list = shown(), ids = new Set(list.map((o) => o.id));
  for (const o of S.objs.values()) if (!ids.has(o.id) && o.el) { o.el.remove(); o.el = null; }
  for (const o of list) { paint(o); o.h = o.el.offsetHeight; o.w = o.el.offsetWidth; }
  drawFrames(); drawEdges(); applyFocus(); placeToolbar();
  $("empty").hidden = list.length > 0;
  $("tidy").disabled = S.builtVersion === null;
  $("build-label").textContent = S.builtVersion === null ? "Dựng sơ đồ từ cây" : "Dựng lại sơ đồ";
  world.style.transform = `translate(${S.cam.x}px,${S.cam.y}px) scale(${S.cam.z})`;
  viewport.style.backgroundPosition = `${S.cam.x}px ${S.cam.y}px`;
  viewport.style.backgroundSize = `${24 * S.cam.z}px ${24 * S.cam.z}px`;
  $("zoom-level").value = Math.round(S.cam.z * 100) + "%";
  updateScope();
}

function frameMembers(chapterId) {
  return shown().filter((o) => (o.type === "node" && (o.ref === chapterId || ancestors(o.ref).includes(chapterId)))
    || (o.type === "result" && (o.owner === chapterId || ancestors(o.owner).includes(chapterId))));
}
function drawFrames(isLive) {
  const chapters = S.tree.filter((n) => n.level === 1 && visible(S.objs.get("n:" + n.id) ?? {}));
  const keep = new Set();
  chapters.forEach((ch, i) => {
    const members = frameMembers(ch.id);
    if (!members.length) return;
    let f = framesEl.querySelector(`[data-chapter="${ch.id}"]`);
    if (!f) {
      f = document.createElement("div");
      f.className = "frame"; f.dataset.chapter = ch.id; f.dataset.tone = String((i % 4) + 1);
      f.innerHTML = `<button type="button" class="frame-label" data-act="frame" title="Kéo để dời cả chương"></button>`;
      framesEl.append(f);
    }
    f.querySelector(".frame-label").textContent = ch.title.replace(/^Chương ([IVX]+)\.\s*/, "Chương $1 · ");
    f.querySelector(".frame-label").setAttribute("aria-label", `Khung ${ch.title}. Kéo để dời cả chương`);
    const box = members.reduce((b, o) => { const [x, y] = live(o, isLive); return [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x + o.w), Math.max(b[3], y + o.h)]; }, [Infinity, Infinity, -Infinity, -Infinity]);
    Object.assign(f.style, { left: box[0] - 20 + "px", top: box[1] - 42 + "px", width: box[2] - box[0] + 40 + "px", height: box[3] - box[1] + 62 + "px" });
    keep.add(ch.id);
  });
  for (const f of framesEl.querySelectorAll(".frame")) if (!keep.has(f.dataset.chapter)) f.remove();
}

const side = (o, s, isLive) => {
  const [x, y] = live(o, isLive);
  return s === "right" ? [x + o.w, y + o.h / 2] : s === "left" ? [x, y + o.h / 2] : s === "top" ? [x + o.w / 2, y] : [x + o.w / 2, y + o.h];
};
const curve = ([ax, ay], [bx, by], horizontal) => {
  const k = horizontal ? Math.max(40, Math.abs(bx - ax) / 2) : Math.max(40, Math.abs(by - ay) / 2);
  const c1 = horizontal ? [ax + Math.sign(bx - ax || 1) * k, ay] : [ax, ay + Math.sign(by - ay || 1) * k];
  const c2 = horizontal ? [bx - Math.sign(bx - ax || 1) * k, by] : [bx, by - Math.sign(by - ay || 1) * k];
  return { d: `M${ax},${ay} C${c1} ${c2} ${bx},${by}`, mid: [(ax + 3 * c1[0] + 3 * c2[0] + bx) / 8, (ay + 3 * c1[1] + 3 * c2[1] + by) / 8] };
};
function arrowPath(a, isLive) {
  const f = S.objs.get(a.from), t = S.objs.get(a.to);
  const [fx, fy] = live(f, isLive), [tx, ty] = live(t, isLive);
  const dx = (tx + t.w / 2) - (fx + f.w / 2), dy = (ty + t.h / 2) - (fy + f.h / 2);
  const horizontal = Math.abs(dx) * 0.6 > Math.abs(dy);
  if (!horizontal && Math.abs(dx) < Math.max(f.w, t.w)) {
    // Stacked in one column: leave by the right side and bow outward instead of cutting through the cards between.
    const [ax, ay] = side(f, "right", isLive), [bx, by] = side(t, "right", isLive);
    const out = Math.max(ax, bx) + 50 + Math.min(120, Math.abs(by - ay) * 0.12);
    return { d: `M${ax},${ay} C${out},${ay} ${out},${by} ${bx},${by}`, mid: [(ax + 6 * out + bx) / 8, (ay + by) / 2] };
  }
  const fs = horizontal ? (dx > 0 ? "right" : "left") : (dy > 0 ? "bottom" : "top");
  const ts = horizontal ? (dx > 0 ? "left" : "right") : (dy > 0 ? "top" : "bottom");
  return curve(side(f, fs, isLive), side(t, ts, isLive), horizontal);
}
function drawEdges(isLive) {
  const structure = [], results = [];
  for (const o of shown()) {
    if (o.type === "node") {
      const n = node(o.ref), p = n.parent && S.objs.get("n:" + n.parent);
      if (p && visible(p)) structure.push(`<path class="edge-structure" data-from="${p.id}" data-to="${o.id}" d="${curve(side(p, "right", isLive), side(o, "left", isLive), true).d}"/>`);
    } else if (o.type === "result") {
      const p = S.objs.get("n:" + o.owner), [px, py] = live(p, isLive), [rx, ry] = live(o, isLive);
      results.push(`<path class="edge-result" data-from="${p.id}" data-to="${o.id}" d="M${px + 8},${py + p.h} L${px + 8},${ry + o.h / 2} L${rx},${ry + o.h / 2}"/>`);
    }
  }
  $("edge-structure").innerHTML = structure.join("");
  $("edge-results").innerHTML = results.join("");
  const user = [], labels = [];
  for (const a of S.arrows) {
    const f = S.objs.get(a.from), t = S.objs.get(a.to);
    if (!f || !t || !visible(f) || !visible(t)) continue;
    const { d, mid } = arrowPath(a, isLive), sel = S.sel?.kind === "arrow" && S.sel.id === a.id;
    user.push(`<path class="edge-user${sel ? " selected" : ""}" data-arrow="${a.id}" data-from="${a.from}" data-to="${a.to}" d="${d}"/><path class="edge-hit" data-arrow="${a.id}" d="${d}"/>`);
    if (a.label) labels.push(`<button type="button" class="edge-label" data-arrow="${a.id}" style="left:${mid[0]}px;top:${mid[1]}px">${esc(a.label)}</button>`);
  }
  $("edge-user").innerHTML = user.join("");
  objsEl.querySelectorAll(".edge-label").forEach((l) => l.remove());
  objsEl.insertAdjacentHTML("beforeend", labels.join(""));
}

/* ---------- camera ---------- */
const toWorld = (cx, cy) => { const r = viewport.getBoundingClientRect(); return [(cx - r.left - S.cam.x) / S.cam.z, (cy - r.top - S.cam.y) / S.cam.z]; };
function zoomAt(z, cx, cy) {
  const r = viewport.getBoundingClientRect();
  cx ??= r.left + r.width / 2; cy ??= r.top + r.height / 2;
  const [wx, wy] = toWorld(cx, cy);
  S.cam.z = Math.min(2, Math.max(0.25, z));
  S.cam.x = cx - r.left - wx * S.cam.z; S.cam.y = cy - r.top - wy * S.cam.z;
  render();
}
function fit(list = shown(), max = 1) {
  if (!list.length) return;
  const r = viewport.getBoundingClientRect(), narrow = innerWidth < 768;
  const b = list.reduce((b, o) => [Math.min(b[0], o.x - 20), Math.min(b[1], o.y - 42), Math.max(b[2], o.x + (o.w || 260) + 20), Math.max(b[3], o.y + (o.h || 80) + 20)], [Infinity, Infinity, -Infinity, -Infinity]);
  const top = 70, bottom = narrow ? 80 : 24, pad = 48;
  const z = Math.min(max, Math.max(0.25, Math.min((r.width - pad * 2) / (b[2] - b[0] + 40), (r.height - top - bottom - pad) / (b[3] - b[1] + 40))));
  S.cam = { z, x: (r.width - (b[2] - b[0]) * z) / 2 - b[0] * z, y: top + (r.height - top - bottom - (b[3] - b[1]) * z) / 2 - b[1] * z };
  // A phone can't show the whole map legibly: start readable at the top-left and let the reader pan.
  if (narrow && z < 0.6) S.cam = { z: 0.6, x: 8 - b[0] * 0.6, y: 16 - b[1] * 0.6 };
  render();
}
function reveal(o) {
  const r = viewport.getBoundingClientRect();
  const sx = S.cam.x + o.x * S.cam.z, sy = S.cam.y + o.y * S.cam.z;
  if (sx < 20 || sy < 70 || sx + o.w * S.cam.z > r.width - 20 || sy + o.h * S.cam.z > r.height - 20) {
    S.cam.x = r.width / 2 - (o.x + o.w / 2) * S.cam.z; S.cam.y = r.height / 2 - (o.y + o.h / 2) * S.cam.z; render();
  }
}

/* ---------- actions ---------- */
function build() {
  remember();
  const first = S.builtVersion === null;
  ensureNodeObjs();
  if (first && S.withResults) for (const n of S.tree) if (n.results?.length && n.level <= S.depth) S.shownResults.add(n.id);
  S.builtVersion = S.version; S.change = null; checkStale();
  const root = S.objs.get("n:root");
  animate(() => { render(); layout(); }, { from: () => [root.x, root.y] });
  if (first) { requestAnimationFrame(() => fit()); toast(`Đã dựng sơ đồ: ${shown().filter((o) => o.type === "node").length} mục từ cây nội dung.`); }
  else toast("Đã dựng lại sơ đồ. Ghi chú, mũi tên và vị trí bạn kéo vẫn giữ nguyên.");
  renderTree();
}
function tidy() {
  remember();
  animate(() => layout({ all: true }));
  toast("Đã sắp gọn sơ đồ theo cây. Ghi chú giữ nguyên chỗ.", "Hoàn tác", undo);
}
function newNote(at, { edit = true } = {}) {
  remember();
  const r = viewport.getBoundingClientRect();
  const [x, y] = at ?? toWorld(r.left + r.width / 2 - 110 * S.cam.z, r.top + r.height / 2 - 30 * S.cam.z);
  const id = "note:" + S.seq++;
  S.objs.set(id, { id, type: "note", text: "", color: "yellow", x: Math.round(x), y: Math.round(y), moved: true, isNew: true });
  select({ kind: "obj", id });
  if (edit) startEdit(id);
  return id;
}
function startEdit(id) {
  const o = S.objs.get(id);
  if (!o || o.type !== "note") return;
  S.editing = id; render();
  const t = o.el.querySelector(".text");
  t.contentEditable = "true"; t.focus();
  const range = document.createRange(); range.selectNodeContents(t); range.collapse(false);
  getSelection().removeAllRanges(); getSelection().addRange(range);
  o.before = o.text;
}
function endEdit() {
  const id = S.editing; if (!id) return;
  const o = S.objs.get(id); S.editing = null;
  if (!o) return;
  const t = o.el?.querySelector(".text");
  if (t) { o.text = t.innerText.replace(/\n+$/, ""); t.contentEditable = "false"; }
  if (o.isNew && !o.text.trim()) { o.el?.remove(); S.objs.delete(id); S.history.pop(); S.sel = null; S.arrows = S.arrows.filter((a) => a.from !== id && a.to !== id); }
  else if (!o.isNew && o.text !== o.before) { /* one undo step per edit, restoring the old text */
    const snap = JSON.parse(snapshot()); snap.objs = snap.objs.map((x) => x.id === id ? { ...x, text: o.before } : x); S.history.push(JSON.stringify(snap)); S.future = [];
  }
  delete o.before; delete o.isNew;
  render(); o.el?.focus({ preventScroll: true });
}
function connect(from, to) {
  if (from === to) return toast("Chọn một thẻ khác để nối.");
  if (S.arrows.some((a) => a.from === from && a.to === to)) return toast("Hai thẻ này đã được nối.");
  remember();
  const id = "a" + S.seq++;
  S.arrows.push({ id, from, to, label: "" });
  select({ kind: "arrow", id });
  toast(`Đã nối “${title(S.objs.get(from))}” → “${title(S.objs.get(to))}”. Thêm nhãn để ghi lại quan hệ.`);
  requestAnimationFrame(() => $("arrow-label")?.focus());
}
function removeSelected() {
  if (!S.sel) return;
  if (S.sel.kind === "arrow") { remember(); S.arrows = S.arrows.filter((a) => a.id !== S.sel.id); S.sel = null; render(); return toast("Đã xoá mũi tên.", "Hoàn tác", undo); }
  const o = S.objs.get(S.sel.id);
  if (o.type === "node") return toast("Thẻ mục thuộc sơ đồ cây. Thu gọn mục cha hoặc giảm độ sâu để ẩn nó.");
  remember();
  if (o.type === "result") { S.shownResults.delete(o.owner); }
  else { o.el?.remove(); S.objs.delete(o.id); S.arrows = S.arrows.filter((a) => a.from !== o.id && a.to !== o.id); }
  S.sel = null; render(); viewport.focus({ preventScroll: true });
  toast(o.type === "note" ? "Đã xoá ghi chú." : "Đã gỡ kết quả khỏi Canvas. Kết quả vẫn được lưu.", "Hoàn tác", undo);
}
function toggleCollapse(id) {
  remember();
  S.collapsed.has(id) ? S.collapsed.delete(id) : S.collapsed.add(id);
  animate(() => { render(); layout(); }, { from: () => { const o = S.objs.get("n:" + id); return [o.x, o.y]; } });
}
function toggleResults(id) {
  remember();
  S.shownResults.has(id) ? S.shownResults.delete(id) : S.shownResults.add(id);
  const o = S.objs.get("n:" + id);
  animate(() => { render(); layout(); }, { from: () => [o.x, o.y] });
}

/* ---------- selection, focus ---------- */
function select(sel) {
  if (S.editing && !(sel?.kind === "obj" && sel.id === S.editing)) endEdit();
  S.sel = sel; closeLinkMenu(); render();
  const tree = sel?.kind === "obj" && S.objs.get(sel.id)?.type === "node" ? S.objs.get(sel.id).ref : null;
  document.querySelectorAll("#tree li").forEach((li) => li.setAttribute("aria-selected", String(li.dataset.id === tree)));
}
function neighbours(id) {
  const set = new Set([id]), o = S.objs.get(id);
  if (o.type === "node") {
    const n = node(o.ref);
    if (n.parent) set.add("n:" + n.parent);
    for (const k of children(n.id)) set.add("n:" + k.id);
    for (const r of n.results ?? []) set.add("r:" + r.id);
  }
  if (o.type === "result") set.add("n:" + o.owner);
  for (const a of S.arrows) { if (a.from === id) set.add(a.to); if (a.to === id) set.add(a.from); }
  return new Set([...set].filter((x) => S.objs.has(x) && visible(S.objs.get(x))));
}
function focusOn(id) {
  S.focusCam ??= { ...S.cam };
  S.focus = id;
  const set = neighbours(id);
  board.classList.add("focusing");
  $("focusbar").hidden = false;
  $("focus-text").textContent = `Tập trung: ${title(S.objs.get(id))} · ${set.size - 1} thẻ liên quan`;
  fit([...set].map((x) => S.objs.get(x)), 1.1);
}
function exitFocus() {
  if (!S.focus) return;
  S.focus = null; board.classList.remove("focusing"); $("focusbar").hidden = true;
  if (S.focusCam) { S.cam = S.focusCam; S.focusCam = null; }
  render();
}
function applyFocus() {
  const set = S.focus && S.objs.has(S.focus) ? neighbours(S.focus) : null;
  for (const o of shown()) o.el.classList.toggle("dim", !!set && !set.has(o.id));
  framesEl.querySelectorAll(".frame").forEach((f) => f.classList.toggle("dim", !!set));
  document.querySelectorAll("#edges path[data-from]").forEach((p) => p.classList.toggle("dim", !!set && !(set.has(p.dataset.from) && set.has(p.dataset.to))));
  objsEl.querySelectorAll(".edge-label").forEach((l) => { const a = S.arrows.find((x) => x.id === l.dataset.arrow); l.classList.toggle("dim", !!set && !(set.has(a.from) && set.has(a.to))); });
}

/* ---------- floating toolbar ---------- */
const btn = (act, icon, label, extra = "") => `<button type="button" data-act="${act}" ${extra}>${icon ? `<svg class="ic"><use href="#i-${icon}"/></svg>` : ""}${label}</button>`;
function placeToolbar() {
  const bar = $("objtools");
  if (!S.sel || S.editing && S.sel.id !== S.editing || drag) { bar.hidden = true; return; }
  let html, anchor;
  if (S.sel.kind === "arrow") {
    const a = S.arrows.find((x) => x.id === S.sel.id);
    if (!a || !visible(S.objs.get(a.from)) || !visible(S.objs.get(a.to))) { bar.hidden = true; return; }
    const { mid } = arrowPath(a);
    anchor = [mid[0], mid[1] - 14];
    html = `<input id="arrow-label" value="${esc(a.label)}" placeholder="Nhãn: giải thích, ví dụ…" aria-label="Nhãn mũi tên" maxlength="40">`
      + btn("reverse", "swap", "Đảo chiều") + `<span class="sep"></span>` + btn("delete", "trash", "Xoá", 'class="danger"');
  } else {
    const o = S.objs.get(S.sel.id);
    if (!o || !visible(o)) { bar.hidden = true; return; }
    anchor = [o.x + o.w / 2, o.y];
    const common = btn("link", "link", "Nối tới…", 'title="Nối tới thẻ khác (C)"') + btn("focus", "focus", "Tập trung", 'title="Chỉ hiện thẻ liên quan (F)"');
    html = o.type === "note"
      ? NOTE_COLORS.map((c) => `<button type="button" class="swatch" data-act="color" data-color="${c}" aria-label="Màu ${NOTE_LABEL[c]}" aria-pressed="${o.color === c}" style="background:var(--note-${c})"></button>`).join("")
        + `<span class="sep"></span>` + btn("edit", "", "Sửa") + common + `<span class="sep"></span>` + btn("delete", "trash", "", 'class="danger icon" aria-label="Xoá ghi chú"')
      : btn("source", "source", "Xem nguồn") + (o.type === "node" ? btn("ai", "ai", "AI") : "") + common
        + (o.type === "result" ? `<span class="sep"></span>` + btn("delete", "x", "", 'class="icon" aria-label="Gỡ khỏi Canvas"') : "");
  }
  if (bar.dataset.html !== html) { bar.innerHTML = html; bar.dataset.html = html; }
  bar.hidden = false;
  const r = viewport.getBoundingClientRect(), b = board.getBoundingClientRect();
  const sx = r.left - b.left + S.cam.x + anchor[0] * S.cam.z, sy = r.top - b.top + S.cam.y + anchor[1] * S.cam.z;
  const w = bar.offsetWidth;
  bar.style.left = Math.max(8, Math.min(sx - w / 2, b.width - w - 8)) + "px";
  bar.style.top = Math.max(8, sy - bar.offsetHeight - 10) + "px";
}

/* ---------- link menu (keyboard and touch alternative to dragging a handle) ---------- */
let linkItems = [], linkIndex = 0;
function openLinkMenu() {
  if (S.sel?.kind !== "obj") return;
  const menu = $("linkmenu"), bar = $("objtools");
  menu.hidden = false;
  menu.style.left = bar.style.left; menu.style.top = parseFloat(bar.style.top) + bar.offsetHeight + 6 + "px";
  $("link-filter").value = ""; fillLinkMenu(); $("link-filter").focus();
}
function fillLinkMenu() {
  if (S.sel?.kind !== "obj") return;
  const q = $("link-filter").value.trim().toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
  const fold = (s) => s.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
  linkItems = shown().filter((o) => o.id !== S.sel.id && fold(title(o)).includes(q));
  linkIndex = 0;
  $("link-list").innerHTML = linkItems.map((o, i) => `<li role="option" id="lo-${i}" data-i="${i}" aria-selected="${i === 0}">${esc(title(o))}<span class="meta">${o.type === "note" ? "Ghi chú" : o.type === "result" ? "Kết quả AI" : KIND[node(o.ref).level] + " · " + pages(node(o.ref))}</span></li>`).join("") || `<li class="meta">Không có thẻ phù hợp</li>`;
  $("link-filter").setAttribute("aria-activedescendant", linkItems.length ? "lo-0" : "");
}
function closeLinkMenu() { $("linkmenu").hidden = true; }

/* ---------- outline, scope, stale tree ---------- */
function renderTree() {
  $("tree").innerHTML = S.tree.map((n) => `<li role="treeitem" data-id="${n.id}" aria-level="${n.level + 1}" aria-selected="false" style="padding-left:${n.level * 12}px"><button type="button" data-tree="${n.id}">${esc(n.title)}${S.fresh.has(n.id) ? '<span class="new">Mới</span>' : ""}</button></li>`).join("");
}
function updateScope() {
  const o = S.sel?.kind === "obj" ? S.objs.get(S.sel.id) : null;
  const n = o?.type === "node" ? node(o.ref) : o?.type === "result" ? node(o.owner) : null;
  $("scope-title").textContent = n ? n.title : "Chưa chọn mục";
  $("scope-meta").textContent = n ? `${pages(n)} · ${n.blocks} đoạn nguồn` : "Chọn một thẻ mục trên Canvas.";
}
function checkStale() {
  const stale = S.builtVersion !== null && S.change && S.builtVersion < S.version;
  $("banner").hidden = !stale; board.classList.toggle("has-banner", !!stale);
  if (stale) $("banner-text").textContent = `Cây nội dung đã đổi sau khi dựng sơ đồ: ${S.change}.`;
}
function simulate() {
  if (S.version > 1) return toast("Đã mô phỏng rồi. Bấm Đặt lại để thử lại từ đầu.");
  const { rename, add } = D.treeEdit;
  for (const [id, t] of Object.entries(rename)) { node(id).title = t; S.renamed.add(id); }
  for (const n of add) { const after = S.tree.map((x) => x.parent).lastIndexOf(n.parent); S.tree.splice(after + 1, 0, clone(n)); S.fresh.add(n.id); }
  S.version++;
  S.change = `${Object.keys(rename).length} mục đổi tên, ${add.length} mục mới`;
  renderTree();
  if (S.builtVersion === null) { S.change = null; toast("Cây đã đổi. Sơ đồ chưa dựng nên sẽ theo cây mới."); return; }
  render(); checkStale();
}
function updateFromTree() {
  remember();
  ensureNodeObjs();
  S.builtVersion = S.version; S.change = null; checkStale();
  const added = [...S.fresh].map((id) => S.objs.get("n:" + id)).filter(Boolean);
  animate(() => { render(); layout(); }, { from: (o) => { const p = S.objs.get("n:" + node(o.ref ?? o.owner)?.parent); return p ? [p.x, p.y] : [o.x, o.y]; } });
  toast(`Đã cập nhật sơ đồ: tên mục mới được áp dụng, ${added.length} thẻ mới. Ghi chú và mũi tên giữ nguyên.`);
  if (added[0]) requestAnimationFrame(() => { select({ kind: "obj", id: added[0].id }); reveal(added[0]); });
}

/* ---------- toast ---------- */
let toastTimer = 0;
function toast(text, action, fn) {
  const t = $("toast"), a = $("toast-action");
  $("toast-text").textContent = text; t.hidden = false;
  a.hidden = !action; a.textContent = action ?? ""; a.onclick = () => { t.hidden = true; fn?.(); };
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, action ? 7000 : 4500);
}

/* ---------- pointer interactions ---------- */
let drag = null;
viewport.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  const handle = e.target.closest(".handle"), objEl = e.target.closest(".obj"), frameLabel = e.target.closest(".frame-label");
  const arrowHit = e.target.closest("[data-arrow]");
  if (e.target.closest(".text[contenteditable=true]")) return;
  if (handle) {
    e.preventDefault(); e.stopPropagation();
    const from = objEl.dataset.id;
    select({ kind: "obj", id: from });
    drag = { kind: "link", from, side: handle.dataset.side, id: e.pointerId };
    viewport.classList.add("linking"); viewport.setPointerCapture(e.pointerId);
    return;
  }
  if (arrowHit) { e.preventDefault(); select({ kind: "arrow", id: arrowHit.dataset.arrow }); return; }
  if (e.target.closest("button")) return;
  if (frameLabel) {
    const members = frameMembers(frameLabel.closest(".frame").dataset.chapter);
    drag = { kind: "frame", members: members.map((o) => [o, o.x, o.y]), sx: e.clientX, sy: e.clientY, moved: false, id: e.pointerId };
    viewport.setPointerCapture(e.pointerId); return;
  }
  if (objEl) {
    const o = S.objs.get(objEl.dataset.id);
    if (!(S.sel?.kind === "obj" && S.sel.id === o.id)) select({ kind: "obj", id: o.id });
    drag = { kind: "obj", o, ox: o.x, oy: o.y, sx: e.clientX, sy: e.clientY, moved: false, id: e.pointerId };
    viewport.setPointerCapture(e.pointerId); return;
  }
  drag = { kind: "pan", sx: e.clientX, sy: e.clientY, cx: S.cam.x, cy: S.cam.y, moved: false, id: e.pointerId };
  viewport.setPointerCapture(e.pointerId);
});
viewport.addEventListener("pointermove", (e) => {
  if (!drag || e.pointerId !== drag.id) return;
  const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy;
  if (drag.kind === "link") {
    const f = S.objs.get(drag.from), [wx, wy] = toWorld(e.clientX, e.clientY);
    const p = $("edge-draft"); p.hidden = false;
    p.setAttribute("d", curve(side(f, drag.side), [wx, wy], drag.side === "left" || drag.side === "right").d);
    const over = document.elementFromPoint(e.clientX, e.clientY)?.closest(".obj");
    objsEl.querySelectorAll(".link-target").forEach((x) => x !== over && x.classList.remove("link-target"));
    if (over && over.dataset.id !== drag.from) over.classList.add("link-target");
    return;
  }
  if (!drag.moved && Math.hypot(dx, dy) < 3) return;
  if (!drag.moved) { drag.moved = true; if (drag.kind !== "pan") { drag.before = snapshot(); $("objtools").hidden = true; } else viewport.classList.add("panning"); }
  if (drag.kind === "pan") { S.cam.x = drag.cx + dx; S.cam.y = drag.cy + dy; render(); return; }
  const z = S.cam.z, snap = (v) => e.altKey ? v : Math.round(v / 8) * 8;
  if (drag.kind === "obj") { drag.o.x = snap(drag.ox + dx / z); drag.o.y = snap(drag.oy + dy / z); drag.o.moved = true; paint(drag.o); }
  else for (const [o, x, y] of drag.members) { o.x = x + dx / z; o.y = y + dy / z; o.moved = true; paint(o); }
  drawEdges(); drawFrames();
});
const endDrag = (e) => {
  if (!drag || e.pointerId !== drag.id) return;
  const d = drag; drag = null;
  viewport.classList.remove("panning", "linking");
  if (d.kind === "link") {
    $("edge-draft").hidden = true;
    objsEl.querySelectorAll(".link-target").forEach((x) => x.classList.remove("link-target"));
    const over = document.elementFromPoint(e.clientX, e.clientY)?.closest(".obj");
    if (over && over.dataset.id !== d.from) connect(d.from, over.dataset.id);
    else render();
    return;
  }
  if (d.kind === "pan" && !d.moved) { if (S.sel) select(null); viewport.focus({ preventScroll: true }); return; }
  if (d.moved && d.before) { S.history.push(d.before); S.future = []; }
  render();
};
viewport.addEventListener("pointerup", endDrag);
viewport.addEventListener("pointercancel", endDrag);
viewport.addEventListener("dblclick", (e) => {
  const objEl = e.target.closest(".obj");
  if (objEl) { const o = S.objs.get(objEl.dataset.id); if (o.type === "note") startEdit(o.id); return; }
  if (e.target.closest("button, .frame-label, [data-arrow]")) return;
  newNote(toWorld(e.clientX, e.clientY).map((v) => v - 20));
});
viewport.addEventListener("wheel", (e) => {
  e.preventDefault();
  if (e.ctrlKey || e.metaKey) zoomAt(S.cam.z * Math.exp(-e.deltaY * 0.0025), e.clientX, e.clientY);
  else { S.cam.x -= e.deltaX; S.cam.y -= e.deltaY; render(); }
}, { passive: false });
viewport.addEventListener("click", (e) => {
  const act = e.target.closest("[data-act]")?.dataset.act, objEl = e.target.closest(".obj");
  if (act === "collapse") return toggleCollapse(S.objs.get(objEl.dataset.id).ref);
  if (act === "results") return toggleResults(S.objs.get(objEl.dataset.id).ref);
  const label = e.target.closest(".edge-label");
  if (label) { select({ kind: "arrow", id: label.dataset.arrow }); requestAnimationFrame(() => $("arrow-label")?.focus()); }
});
viewport.addEventListener("focusin", (e) => {
  const objEl = e.target.classList?.contains("obj") ? e.target : null;
  if (objEl && !(S.sel?.kind === "obj" && S.sel.id === objEl.dataset.id) && !drag) { select({ kind: "obj", id: objEl.dataset.id }); reveal(S.objs.get(objEl.dataset.id)); }
});
viewport.addEventListener("input", (e) => { if (e.target.classList.contains("text") && S.editing) { const o = S.objs.get(S.editing); o.h = o.el.offsetHeight; drawEdges(); drawFrames(); } });
viewport.addEventListener("focusout", (e) => { if (e.target.classList?.contains("text") && S.editing && !e.relatedTarget?.closest?.("#objtools")) endEdit(); });

/* ---------- toolbar clicks ---------- */
$("objtools").addEventListener("click", (e) => {
  const b = e.target.closest("[data-act]"); if (!b) return;
  const act = b.dataset.act, o = S.sel?.kind === "obj" ? S.objs.get(S.sel.id) : null;
  if (act === "delete") return removeSelected();
  if (act === "reverse") { remember(); const a = S.arrows.find((x) => x.id === S.sel.id); [a.from, a.to] = [a.to, a.from]; return render(); }
  if (act === "color") { remember(); o.color = b.dataset.color; return render(); }
  if (act === "edit") return startEdit(o.id);
  if (act === "link") return openLinkMenu();
  if (act === "focus") return focusOn(o.id);
  if (act === "source") { const n = node(o.type === "node" ? o.ref : o.owner); return toast(`Mở ${pages(n)} trong chế độ Đọc, đúng đoạn nguồn của “${n.title}”. (Bản mẫu không có trang đọc.)`); }
  if (act === "ai") { updateScope(); return toast(`Bảng AI đổi phạm vi sang “${node(o.ref).title}”.`); }
});
$("objtools").addEventListener("change", (e) => {
  if (e.target.id !== "arrow-label") return;
  const a = S.arrows.find((x) => x.id === S.sel?.id); if (!a) return;
  remember(); a.label = e.target.value.trim(); drawEdges(); applyFocus();
});
$("objtools").addEventListener("keydown", (e) => {
  if (e.target.id === "arrow-label" && (e.key === "Enter" || e.key === "Escape")) { e.target.dispatchEvent(new Event("change", { bubbles: true })); e.preventDefault(); viewport.focus({ preventScroll: true }); }
});
$("link-filter").addEventListener("input", fillLinkMenu);
$("link-filter").addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault(); if (!linkItems.length) return;
    linkIndex = (linkIndex + (e.key === "ArrowDown" ? 1 : -1) + linkItems.length) % linkItems.length;
    document.querySelectorAll("#link-list li").forEach((li, i) => li.setAttribute("aria-selected", String(i === linkIndex)));
    $("lo-" + linkIndex)?.scrollIntoView({ block: "nearest" }); $("link-filter").setAttribute("aria-activedescendant", "lo-" + linkIndex);
  } else if (e.key === "Enter" && linkItems[linkIndex]) { e.preventDefault(); const from = S.sel.id; closeLinkMenu(); connect(from, linkItems[linkIndex].id); }
  else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeLinkMenu(); S.objs.get(S.sel.id)?.el?.focus(); }
});
$("link-list").addEventListener("click", (e) => { const li = e.target.closest("[data-i]"); if (li) { const from = S.sel.id; closeLinkMenu(); connect(from, linkItems[+li.dataset.i].id); } });

/* ---------- keyboard ---------- */
document.addEventListener("keydown", (e) => {
  const typing = e.target.closest?.("input, textarea, [contenteditable=true]");
  if (e.key === "Escape") {
    if (S.editing) { e.preventDefault(); return endEdit(); }
    if (!$("linkmenu").hidden) return closeLinkMenu();
    if (!$("build-menu").hidden) { $("build-menu").hidden = true; $("build-more").setAttribute("aria-expanded", "false"); return $("build-more").focus(); }
    if (S.focus) { const id = S.focus; exitFocus(); return S.objs.get(id)?.el?.focus({ preventScroll: true }); }
    if (S.sel) { select(null); return viewport.focus({ preventScroll: true }); }
    return;
  }
  if (typing) return;
  const mod = e.ctrlKey || e.metaKey;
  if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); return e.shiftKey ? redo() : undo(); }
  if (mod && e.key.toLowerCase() === "y") { e.preventDefault(); return redo(); }
  if (!board.contains(e.target) && e.target !== document.body) return;
  if (mod) return;
  const o = S.sel?.kind === "obj" ? S.objs.get(S.sel.id) : null;
  if (e.key === "n" || e.key === "N") { e.preventDefault(); return newNote(); }
  if (e.key === "!" && e.shiftKey || e.code === "Digit1" && e.shiftKey) { e.preventDefault(); return fit(); }
  if (e.key === "+" || e.key === "=") return zoomAt(S.cam.z * 1.2);
  if (e.key === "-") return zoomAt(S.cam.z / 1.2);
  if (!S.sel) return;
  if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); return removeSelected(); }
  if (!o) return;
  if (e.key === "c" || e.key === "C") { e.preventDefault(); return openLinkMenu(); }
  if (e.key === "f" || e.key === "F") { e.preventDefault(); return focusOn(o.id); }
  if (e.key === "Enter" && o.type === "note") { e.preventDefault(); return startEdit(o.id); }
  const step = e.shiftKey ? 32 : 8, moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
  if (moves[e.key]) { e.preventDefault(); remember(); o.x += moves[e.key][0]; o.y += moves[e.key][1]; o.moved = true; render(); reveal(o); }
});

/* ---------- chrome ---------- */
$("build").addEventListener("click", build);
$("empty-build").addEventListener("click", build);
$("tidy").addEventListener("click", tidy);
$("add-note").addEventListener("click", () => newNote());
$("zoom-in").addEventListener("click", () => zoomAt(S.cam.z * 1.2));
$("zoom-out").addEventListener("click", () => zoomAt(S.cam.z / 1.2));
$("fit").addEventListener("click", () => fit());
$("build-more").addEventListener("click", () => {
  const m = $("build-menu"); m.hidden = !m.hidden; $("build-more").setAttribute("aria-expanded", String(!m.hidden));
  if (!m.hidden) m.querySelector("input:checked")?.focus();
});
function syncDepthRadios() { document.querySelectorAll("input[name=depth]").forEach((r) => { r.checked = +r.value === S.depth; }); }
document.querySelectorAll("input[name=depth]").forEach((r) => r.addEventListener("change", () => {
  if (S.builtVersion === null) { S.depth = +r.value; return; }
  remember(); S.depth = +r.value;
  animate(() => { render(); layout(); }); requestAnimationFrame(() => fit());
}));
$("opt-results").addEventListener("change", (e) => { S.withResults = e.target.checked; });
document.addEventListener("pointerdown", (e) => {
  if (!$("build-menu").hidden && !e.target.closest("#build-menu, #build-more")) { $("build-menu").hidden = true; $("build-more").setAttribute("aria-expanded", "false"); }
  if (!$("linkmenu").hidden && !e.target.closest("#linkmenu, #objtools")) closeLinkMenu();
});
$("focus-exit").addEventListener("click", exitFocus);
$("banner-update").addEventListener("click", updateFromTree);
$("banner-close").addEventListener("click", () => { $("banner").hidden = true; board.classList.remove("has-banner"); });
$("simulate").addEventListener("click", simulate);
$("reset").addEventListener("click", () => location.reload());
$("tree").addEventListener("click", (e) => {
  const id = e.target.closest("[data-tree]")?.dataset.tree; if (!id) return;
  if (S.builtVersion === null) return toast("Canvas chưa có sơ đồ. Bấm “Dựng sơ đồ từ cây” trước.");
  const o = S.objs.get("n:" + id);
  if (!o) return toast("Mục mới chưa có trên sơ đồ. Bấm “Cập nhật sơ đồ”.");
  if (!visible(o)) {
    const n = node(id);
    if (n.level > S.depth) { S.depth = n.level; syncDepthRadios(); }
    ancestors(id).forEach((a) => S.collapsed.delete(a));
    render(); layout(); render();
  }
  exitFocus(); select({ kind: "obj", id: o.id }); reveal(o); o.el.focus({ preventScroll: true });
});
$("theme").addEventListener("click", () => {
  const dark = document.documentElement.dataset.theme !== "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $("theme").querySelector("use").setAttribute("href", dark ? "#i-sun" : "#i-moon");
});
addEventListener("resize", () => render());

$("doc-title").textContent = D.title;
renderTree(); render();
window.__canvasMap = { S, build, tidy, newNote, connect, focusOn, exitFocus, simulate, updateFromTree, undo, redo, fit, shown, visible };
})();
