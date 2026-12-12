/* Scanofy workspace v3 prototype. Synthetic data, simulated AI, no network calls. */
(() => {
  'use strict';
  const D = window.ScanofyV3Data;
  const KEY = 'scanofy.workspace-v3';
  const MIME = 'application/x-scanofy-ref';
  const CARD_W = 300;
  const $ = s => document.querySelector(s);
  const $$ = s => [...document.querySelectorAll(s)];
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = (name, cls = 'ic') => `<svg class="${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
  const fold = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
  const isDrawer = name => matchMedia(name === 'explorer' ? '(max-width:1279px)' : '(max-width:899px)').matches;

  const TASKS = [
    { kind: 'summary', label: 'Tóm tắt' },
    { kind: 'translation', label: 'Dịch' },
    { kind: 'multiple_choice', label: 'Trắc nghiệm' },
    { kind: 'essay', label: 'Tự luận' },
    { kind: 'explanation', label: 'Giải thích' },
    { kind: 'flashcards', label: 'Flashcards' },
  ];
  const TASK = Object.fromEntries(TASKS.map(t => [t.kind, t]));
  const TYPE_LABEL = { paragraph: 'Đoạn văn', heading: 'Tiêu đề', equation: 'Công thức', table: 'Bảng' };
  const LANG = { en: 'Tiếng Anh', vi: 'Tiếng Việt' };

  const defaults = () => ({
    v: 1, theme: 'light', mode: 'read', scope: { type: 'node', id: 'n-b8-1' },
    results: [], placements: [], camera: { x: 48, y: 40, z: 1 }, filter: 'scope',
    explorer: true, dock: true, zoom: 1, regions: false, collapsed: [], openResult: null,
    language: 'en', count: 3,
  });

  /* ---------- persistence ---------- */
  function validRef(ref) {
    if (!ref || typeof ref !== 'object') return false;
    if (ref.kind === 'node') return Object.hasOwn(D.nodeIndex, ref.id);
    if (ref.kind === 'block') return Object.hasOwn(D.blockIndex, ref.id);
    if (ref.kind === 'result') return true;
    return false;
  }
  function load() {
    const base = defaults();
    try {
      const raw = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (!raw || raw.v !== 1 || raw.snapshot !== D.document.snapshot) return base;
      const s = { ...base };
      if (['light', 'dark'].includes(raw.theme)) s.theme = raw.theme;
      if (['read', 'canvas'].includes(raw.mode)) s.mode = raw.mode;
      if (raw.scope && validRef({ kind: raw.scope.type, id: raw.scope.id }) && raw.scope.type !== 'result') s.scope = { type: raw.scope.type, id: raw.scope.id };
      if (Array.isArray(raw.results)) s.results = raw.results.filter(r => r && TASK[r.kind] && typeof r.id === 'string' && Array.isArray(r.sources)
        && r.sources.length && r.sources.every(id => Object.hasOwn(D.blockIndex, id)) && r.content && typeof r.content === 'object'
        && validRef({ kind: r.scope?.type, id: r.scope?.id })).slice(0, 200);
      const ids = new Set(s.results.map(r => r.id));
      if (Array.isArray(raw.placements)) s.placements = raw.placements.filter(p => p && typeof p.id === 'string' && validRef(p.ref)
        && (p.ref.kind !== 'result' || ids.has(p.ref.id)) && Number.isFinite(p.x) && Number.isFinite(p.y)).slice(0, 100);
      const c = raw.camera;
      if (c && [c.x, c.y, c.z].every(Number.isFinite) && c.z >= 0.4 && c.z <= 2) s.camera = { x: c.x, y: c.y, z: c.z };
      if (['scope', 'all'].includes(raw.filter)) s.filter = raw.filter;
      ['explorer', 'dock', 'regions'].forEach(k => { if (typeof raw[k] === 'boolean') s[k] = raw[k]; });
      if (Number.isFinite(raw.zoom) && raw.zoom >= 0.8 && raw.zoom <= 1.4) s.zoom = raw.zoom;
      if (Array.isArray(raw.collapsed)) s.collapsed = raw.collapsed.filter(id => Object.hasOwn(D.nodeIndex, id));
      if (typeof raw.openResult === 'string' && ids.has(raw.openResult)) s.openResult = raw.openResult;
      if (LANG[raw.language]) s.language = raw.language;
      if (Number.isInteger(raw.count) && raw.count >= 1 && raw.count <= 8) s.count = raw.count;
      return s;
    } catch { return base; }
  }
  let saveTimer = 0;
  function save() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      try { localStorage.setItem(KEY, JSON.stringify({ ...state, snapshot: D.document.snapshot })); } catch { /* quota or private mode: keep working in memory */ }
    }, 150);
  }

  let state = load();
  let busy = null;
  let selectedCard = null;

  /* ---------- scope ---------- */
  function scopeInfo(scope = state.scope) {
    if (scope.type === 'block') {
      const b = D.blockIndex[scope.id];
      const leaf = D.leafOf(b.id);
      const words = b.text.length > 64 ? b.text.slice(0, 62).trimEnd() + '…' : b.text;
      return { key: 'block:' + b.id, type: 'block', kind: TYPE_LABEL[b.type] || 'Đoạn', title: words, blocks: [b.id], pages: [b.page, b.page], leaf, node: leaf };
    }
    const n = D.nodeIndex[scope.id];
    const blocks = D.contentBlocks(n.id);
    return { key: 'node:' + n.id, type: 'node', kind: n.level <= 2 ? (n.level === 1 ? 'Chương' : 'Bài') : 'Mục', title: n.title, blocks, pages: D.pagesOf(D.descendantBlocks(n.id)), leaf: n, node: n };
  }
  const pageText = ([a, b]) => a === b ? `Tr.${a}` : `Tr.${a}–${b}`;
  const scopeKeyOf = r => r.scope.type + ':' + r.scope.id;

  function setScope(scope, { reveal = true, flash = true, quiet = false } = {}) {
    state.scope = scope;
    state.openResult = state.results.find(r => r.id === state.openResult && scopeKeyOf(r) === scopeInfo(scope).key)?.id || null;
    renderAll();
    if (flash) { const el = $('#scope'); el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
    if (reveal && state.mode === 'read') revealScope();
    if (!quiet) announce(`Phạm vi: ${scopeInfo().title}`);
    save();
  }
  function revealScope() {
    const first = scopeInfo().blocks[0];
    const node = state.scope.type === 'node' ? D.nodeIndex[state.scope.id] : null;
    const target = document.querySelector(`[data-block="${node ? node.heading : first}"]`);
    target?.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
  }

  /* ---------- simulated generation (grounded in source text only) ---------- */
  const sentences = id => D.blockIndex[id].text.split(/(?<=\.)\s+/).map(s => s.trim()).filter(Boolean);
  function generate(kind, info, opts) {
    const pool = info.blocks.flatMap(id => sentences(id).map(text => ({ text, source: id })));
    const notes = [];
    if (kind === 'summary') return { points: info.blocks.map(id => ({ text: sentences(id)[0], source: id })), notes };
    if (kind === 'translation') {
      if (opts.language === 'vi') notes.push('Nguồn đã là tiếng Việt nên giữ nguyên văn bản.');
      return { language: opts.language, pairs: info.blocks.map(id => ({ text: opts.language === 'en' ? D.blockIndex[id].en : D.blockIndex[id].text, source: id })), notes };
    }
    const n = Math.min(opts.count, pool.length);
    if (n < opts.count) notes.push(`Phạm vi này chỉ đủ nội dung cho ${n} ${kind === 'flashcards' ? 'thẻ' : 'câu'}; không bịa thêm.`);
    if (kind === 'multiple_choice') return {
      items: pool.slice(0, n).map((p, i) => {
        const correct = i % 4;
        const opts4 = [0, 1, 2].map(k => D.distractors[(i + k) % D.distractors.length]);
        opts4.splice(correct, 0, p.text);
        return { prompt: i === 0 ? `Theo nguồn, phát biểu nào đúng về “${info.title}”?` : `Câu ${i + 1}. Chọn ý được nêu trong trang ${D.blockIndex[p.source].page}.`, options: opts4, correct, source: p.source };
      }), notes,
    };
    if (kind === 'essay') return {
      items: pool.slice(0, n).map((p, i) => ({ prompt: i === 0 ? `Trình bày “${info.title}” dựa trên nội dung nguồn.` : `Giải thích ý sau bằng lời của em: “${p.text.split(' ').slice(0, 8).join(' ')}…”`, rubric: [p.text], source: p.source })), notes,
    };
    if (kind === 'flashcards') return {
      items: pool.slice(0, n).map(p => {
        const m = /^(.{3,60}?) là (.+)$/.exec(p.text);
        return { front: m ? `${m[1]} là gì?` : `Hoàn thành ý: “${p.text.split(' ').slice(0, 6).join(' ')}…”`, back: p.text, source: p.source };
      }), notes,
    };
    // explanation
    return {
      paragraphs: info.blocks.map(id => {
        const b = D.blockIndex[id];
        if (b.type === 'equation') return { text: 'Phương trình tổng quát cho biết: 6 phân tử CO₂ và 6 phân tử H₂O tạo thành 1 phân tử glucose (C₆H₁₂O₆) và 6 phân tử O₂. Điều kiện ghi trong ngoặc là ánh sáng và diệp lục.', source: id };
        if (b.type === 'table') return { text: 'Bảng so sánh ba yếu tố: ' + b.rows.slice(1).map(r => `${r[0].toLowerCase()} — ${r[1].toLowerCase()}`).join('; ') + '.', source: id };
        const s = sentences(id);
        return { text: s.length > 1 ? `Ý chính: ${s[0]} Nguồn nêu thêm: ${s[1].charAt(0).toLowerCase()}${s[1].slice(1)}` : `Ý chính: ${s[0]}`, source: id };
      }), notes,
    };
  }
  const optsFor = kind => kind === 'translation' ? { language: state.language } : ['multiple_choice', 'essay', 'flashcards'].includes(kind) ? { count: state.count } : {};
  const optsText = (kind, o) => kind === 'translation' ? `→ ${LANG[o.language]}` : o.count ? `${o.count} ${kind === 'flashcards' ? 'thẻ' : 'câu'}` : '';
  const sameOpts = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const existingFor = (kind, info = scopeInfo(), opts = optsFor(kind)) => state.results.filter(r => r.kind === kind && scopeKeyOf(r) === info.key && sameOpts(r.options, opts)).sort((a, b) => b.createdAt - a.createdAt)[0];

  function runTask(kind, { force = false } = {}) {
    if (busy) { toast('Đang tạo một kết quả khác. Chờ xong hoặc hủy trước.'); return; }
    const info = scopeInfo();
    const opts = optsFor(kind);
    const existing = existingFor(kind, info, opts);
    if (existing && !force) {
      openResult(existing.id);
      toast(`Đã có ${TASK[kind].label.toLowerCase()} cho phạm vi này, mở lại bản đã lưu.`, 'Tạo bản mới', () => runTask(kind, { force: true }));
      return;
    }
    busy = { kind, key: info.key };
    busy.timer = setTimeout(() => {
      const version = state.results.filter(r => r.kind === kind && scopeKeyOf(r) === info.key && sameOpts(r.options, opts)).length + 1;
      const result = { id: 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), kind, scope: { ...state.scope },
        scopeTitle: info.title, options: opts, sources: [...info.blocks], createdAt: Date.now(), version, content: generate(kind, info, opts) };
      busy = null;
      state.results.push(result);
      state.openResult = result.id;
      renderAll();
      $(`.result[data-result="${result.id}"]`)?.classList.add('fresh');
      $(`.res-row[data-result="${result.id}"]`)?.classList.add('fresh');
      toast(`Đã tạo ${TASK[kind].label.toLowerCase()} · lưu dưới “${info.leaf.title}”.`, 'Lên Canvas', () => placeRef({ kind: 'result', id: result.id }));
      save();
    }, 900);
    renderTasks();
    announce(`Đang tạo ${TASK[kind].label}`);
  }
  function cancelTask() {
    if (!busy) return;
    clearTimeout(busy.timer);
    const label = TASK[busy.kind].label;
    busy = null;
    renderTasks();
    toast(`Đã hủy ${label.toLowerCase()}. Không có kết quả nào được lưu.`);
  }
  function openResult(id) {
    const r = state.results.find(x => x.id === id);
    if (!r) return;
    state.scope = { ...r.scope };
    state.openResult = id;
    renderAll();
    if (isDrawer('dock')) openDrawer('dock');
    requestAnimationFrame(() => $(`.result[data-result="${id}"]`)?.scrollIntoView({ block: 'nearest' }));
    save();
  }

  /* ---------- rendering: explorer ---------- */
  function renderTree() {
    const q = fold($('#tree-filter').value.trim());
    const info = scopeInfo();
    const matches = id => !q || fold(D.nodeIndex[id].title).includes(q) || D.children(id).some(c => matches(c.id));
    const resultsAt = id => state.results.filter(r => (r.scope.type === 'node' ? r.scope.id : D.leafOf(r.scope.id)?.id) === id).sort((a, b) => a.createdAt - b.createdAt);
    const html = [];
    (function walk(parent, depth) {
      for (const n of D.children(parent)) {
        if (!matches(n.id)) continue;
        const kids = D.children(n.id).length > 0;
        const collapsed = !q && state.collapsed.includes(n.id);
        const selected = info.type === 'node' ? info.node.id === n.id : info.leaf?.id === n.id;
        html.push(`<li><div class="row${selected ? ' selected' : ''}" style="--depth:${depth}" draggable="true" data-drag-kind="node" data-drag-id="${n.id}">
          ${kids ? `<button type="button" class="twisty" data-twisty="${n.id}" aria-expanded="${!collapsed}" aria-label="${collapsed ? 'Mở' : 'Thu gọn'} ${esc(n.title)}">${icon('chevron')}</button>` : '<span class="twisty-spacer"></span>'}
          <button type="button" class="node-btn" data-node="${n.id}" ${selected ? 'aria-current="true"' : ''}><span>${esc(n.title)}</span><span class="pages">${pageText(D.pagesOf(D.descendantBlocks(n.id))).replace('Tr.', '')}</span></button>
          ${icon('grip', 'ic grip')}</div></li>`);
        for (const r of resultsAt(n.id)) {
          html.push(`<li><button type="button" class="res-row" style="--depth:${depth}" data-result="${r.id}" draggable="true" data-drag-kind="result" data-drag-id="${r.id}">${icon(r.kind)}<span>${TASK[r.kind].label}${r.scope.type === 'block' ? ' · đoạn' : ''}${r.version > 1 ? ` · bản ${r.version}` : ''}</span></button></li>`);
        }
        if (kids && !collapsed) walk(n.id, depth + 1);
      }
    })(null, 0);
    $('#tree').innerHTML = html.join('') || '<li class="tree-empty">Không có mục nào khớp.</li>';
  }

  /* ---------- rendering: document ---------- */
  function renderPages() {
    const out = [];
    for (let p = 1; p <= D.document.pages; p++) {
      const blocks = D.blocks.filter(b => b.page === p);
      out.push(`<div class="page-wrap" data-page="${p}"><p class="page-label">Trang ${p}</p><article class="paper" aria-label="Trang ${p}">
        <div class="running"><span>Sinh học 10</span><span>Chương 3</span></div>
        ${blocks.map(b => {
          const cls = b.id === 'b1' ? ' h1' : (b.id === 'b2' || b.id === 'b15') ? ' h2' : '';
          const body = b.type === 'table' ? `<table><thead><tr>${b.rows[0].map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${b.rows.slice(1).map(r => `<tr>${r.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>` : esc(b.text);
          return `<div class="blk${cls}" data-block="${b.id}" data-type="${b.type}" tabindex="0" aria-label="${TYPE_LABEL[b.type]}, trang ${p}. Enter để chọn làm phạm vi.">${body}<span class="blk-grip" draggable="true" data-drag-kind="block" data-drag-id="${b.id}" title="Kéo sang AI hoặc Canvas">${icon('grip')}</span></div>`;
        }).join('')}
        <span class="page-num">${p}</span></article></div>`);
    }
    $('#pages').innerHTML = out.join('');
    observePages();
  }
  function paintScopeInPages() {
    const ids = new Set(scopeInfo().blocks);
    if (state.scope.type === 'node') ids.add(D.nodeIndex[state.scope.id].heading);
    $$('.blk').forEach(el => el.classList.toggle('in-scope', ids.has(el.dataset.block)));
    $('#pages').classList.toggle('regions', state.regions);
    $('#pages').style.setProperty('--zoom', state.zoom);
    $('#zoom-value').textContent = Math.round(state.zoom * 100) + '%';
    $('#toggle-regions').setAttribute('aria-pressed', String(state.regions));
  }
  let pageObserver;
  function observePages() {
    pageObserver?.disconnect();
    const visible = new Map();
    pageObserver = new IntersectionObserver(entries => {
      entries.forEach(e => visible.set(+e.target.dataset.page, e.intersectionRatio));
      const best = [...visible.entries()].sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
      if (best && best[1] > 0) $('#page-indicator').textContent = `Trang ${best[0]} / ${D.document.pages}`;
    }, { root: $('#scroller'), threshold: [0, .25, .5, .75, 1] });
    $$('.page-wrap').forEach(el => pageObserver.observe(el));
  }
  function openSource(blockId) {
    if (!Object.hasOwn(D.blockIndex, blockId)) return;
    closeDrawers();
    if (state.mode !== 'read') setMode('read');
    requestAnimationFrame(() => {
      const el = document.querySelector(`[data-block="${blockId}"]`);
      if (!el) return;
      $$('.source-focus').forEach(x => x.classList.remove('source-focus'));
      el.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
      el.classList.add('source-focus');
      el.focus({ preventScroll: true });
      clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove('source-focus'), 2400);
    });
  }

  /* ---------- rendering: dock ---------- */
  function renderScope() {
    const info = scopeInfo();
    $('#scope-kind').textContent = info.kind;
    $('#scope-title').textContent = info.title;
    $('#scope-meta').textContent = info.type === 'block'
      ? `${pageText(info.pages)} · thuộc “${info.leaf.title}”`
      : `${pageText(info.pages)} · ${info.blocks.length} đoạn nguồn`;
    const actions = $('.scope-actions');
    actions.querySelector('[data-widen]')?.remove();
    if (info.type === 'block' && info.leaf) actions.insertAdjacentHTML('beforeend', `<button type="button" class="ghost sm" data-widen="${info.leaf.id}">${icon('tree')}Dùng cả mục</button>`);
  }
  function renderTasks() {
    const info = scopeInfo();
    $('#task-grid').innerHTML = TASKS.map(t => {
      const o = optsFor(t.kind);
      const has = !!existingFor(t.kind, info, o);
      const isBusy = busy && busy.kind === t.kind;
      const meta = isBusy ? 'Đang tạo…' : has ? 'Đã có kết quả' : (optsText(t.kind, o) || 'Có trích nguồn');
      return `<button type="button" class="task${has ? ' has-result' : ''}${isBusy ? ' busy' : ''}" data-task="${t.kind}" ${busy && !isBusy ? 'disabled' : ''} ${isBusy ? 'aria-busy="true"' : ''}>${icon(t.kind)}<span>${t.label}</span><span class="task-meta">${meta}</span></button>`;
    }).join('');
    $('#progress').hidden = !busy;
    if (busy) $('#progress-text').textContent = `Đang tạo ${TASK[busy.kind].label.toLowerCase()}…`;
  }
  function relTime(t) {
    const m = Math.floor((Date.now() - t) / 60000);
    return m < 1 ? 'vừa xong' : m < 60 ? `${m} phút trước` : `${Math.floor(m / 60)} giờ trước`;
  }
  const cite = id => `<button type="button" class="cite" data-cite="${id}" aria-label="Mở nguồn trang ${D.blockIndex[id].page}">${icon('source')}Tr.${D.blockIndex[id].page}</button>`;
  function resultBody(r, compact = false) {
    const c = r.content;
    const notes = (c.notes || []).map(n => `<p class="ai-note">${esc(n)}</p>`).join('');
    const limit = compact ? 3 : Infinity;
    if (r.kind === 'summary') return `<ul>${c.points.slice(0, limit).map(p => `<li>${esc(p.text)} ${cite(p.source)}</li>`).join('')}</ul>${notes}`;
    if (r.kind === 'translation') return c.pairs.slice(0, limit).map(p => `<p>${esc(p.text)} ${cite(p.source)}</p>`).join('') + notes;
    if (r.kind === 'explanation') return c.paragraphs.slice(0, limit).map(p => `<p>${esc(p.text)} ${cite(p.source)}</p>`).join('') + notes;
    if (r.kind === 'multiple_choice') {
      if (compact) return c.items.slice(0, 2).map(q => `<p class="q">${esc(q.prompt)}</p><p>${q.options.map((o, i) => `${'ABCD'[i]}. ${esc(o)}`).join('<br>')}</p>`).join('');
      return c.items.map((q, qi) => `<fieldset class="quiz" data-quiz="${qi}"><legend>${esc(q.prompt)}</legend>${q.options.map((o, i) => `<label><input type="radio" name="${r.id}-${qi}" value="${i}">${'ABCD'[i]}. ${esc(o)}</label>`).join('')}<div class="verdict-slot" data-correct="${q.correct}" data-source="${q.source}"></div></fieldset>`).join('') + notes;
    }
    if (r.kind === 'essay') return c.items.slice(0, limit).map(q => `<p class="q">${esc(q.prompt)}</p><p class="label">Tiêu chí gợi ý</p><ul>${q.rubric.map(x => `<li>${esc(x)} ${cite(q.source)}</li>`).join('')}</ul>`).join('') + notes;
    if (r.kind === 'flashcards') {
      if (compact) return c.items.slice(0, 2).map(f => `<p class="q">${esc(f.front)}</p><p>${esc(f.back)}</p>`).join('');
      return c.items.map((f, i) => `<button type="button" class="flash-card" data-flip="${i}" aria-pressed="false"><span class="side">Mặt trước · bấm để lật</span><span class="face">${esc(f.front)}</span></button>`).join('') + notes;
    }
    return '';
  }
  function resultPreview(r) {
    const c = r.content;
    const first = c.points?.[0]?.text || c.pairs?.[0]?.text || c.paragraphs?.[0]?.text || c.items?.[0]?.prompt || c.items?.[0]?.front || '';
    return esc(first);
  }
  function renderResults() {
    const info = scopeInfo();
    const list = state.results.filter(r => state.filter === 'all' || scopeKeyOf(r) === info.key).sort((a, b) => b.createdAt - a.createdAt);
    $('#results-title').textContent = `Kết quả · ${list.length}`;
    $$('[data-filter]').forEach(b => b.setAttribute('aria-checked', String(b.dataset.filter === state.filter)));
    if (!list.length) {
      $('#result-list').innerHTML = `<li class="results-empty">${state.filter === 'all' ? 'Tài liệu chưa có kết quả AI nào.' : 'Chưa có kết quả cho phạm vi này. Chọn một tác vụ ở trên để tạo.'}</li>`;
    } else {
      $('#result-list').innerHTML = list.map(r => {
        const open = r.id === state.openResult;
        const sub = [optsText(r.kind, r.options), state.filter === 'all' ? r.scopeTitle : null, r.version > 1 ? `bản ${r.version}` : null, relTime(r.createdAt)].filter(Boolean).join(' · ');
        return `<li class="result${open ? ' open' : ''}" data-result="${r.id}">
          <div class="result-head" draggable="true" data-drag-kind="result" data-drag-id="${r.id}">${icon('grip', 'ic grip')}
            <button type="button" class="result-toggle" data-toggle-result="${r.id}" aria-expanded="${open}">${icon(r.kind)}<span class="r-text"><span class="r-kind">${TASK[r.kind].label}</span><span class="r-sub">${esc(sub)}</span></span></button>
          </div>
          ${open ? `<div class="result-body">${resultBody(r)}<p class="ai-note">Nội dung do AI tạo từ nguồn trích dẫn. Đối chiếu với tài liệu gốc trước khi dùng.</p></div>
            <div class="result-actions">
              <button type="button" class="ghost" data-cite="${r.sources[0]}">${icon('source')}Mở nguồn</button>
              <button type="button" class="ghost" data-place-result="${r.id}">${icon('pin')}Lên Canvas</button>
              <button type="button" class="ghost" data-export="${r.id}">${icon('download')}Xuất</button>
              <button type="button" class="ghost" data-regenerate="${r.kind}">${icon('refresh')}Tạo bản mới</button>
            </div>` : `<p class="result-preview">${resultPreview(r)}</p>`}
        </li>`;
      }).join('');
    }
    const count = state.results.filter(r => scopeKeyOf(r) === info.key).length;
    $('#mobile-badge').hidden = !count;
    $('#mobile-badge').textContent = count;
  }

  /* ---------- rendering: canvas ---------- */
  function refBlocks(ref) {
    if (ref.kind === 'node') return D.contentBlocks(ref.id);
    if (ref.kind === 'block') return [ref.id];
    return state.results.find(r => r.id === ref.id)?.sources || [];
  }
  function cardHtml(p) {
    const { ref } = p;
    let kind, title, body, ic;
    if (ref.kind === 'node') {
      const n = D.nodeIndex[ref.id]; ic = 'tree'; kind = 'Mục'; title = n.title;
      body = D.contentBlocks(n.id).slice(0, 3).map(id => `<p>${esc(D.blockIndex[id].text.slice(0, 120))}${D.blockIndex[id].text.length > 120 ? '…' : ''} ${cite(id)}</p>`).join('');
    } else if (ref.kind === 'block') {
      const b = D.blockIndex[ref.id]; ic = 'file'; kind = TYPE_LABEL[b.type]; title = D.leafOf(b.id)?.title || 'Đoạn';
      body = `<p>${esc(b.text)} ${cite(b.id)}</p>`;
    } else {
      const r = state.results.find(x => x.id === ref.id); ic = r.kind; kind = `${TASK[r.kind].label} · AI`; title = r.scopeTitle;
      body = resultBody(r, true);
    }
    return `<div class="card${selectedCard === p.id ? ' selected' : ''}" data-card="${p.id}" data-ref-kind="${ref.kind}" style="left:${p.x}px;top:${p.y}px" tabindex="0" aria-label="${esc(kind)}: ${esc(title)}">
      <div class="card-head" data-card-handle="${p.id}">${icon(ic)}<span class="card-kind">${esc(kind)}</span><span class="card-title">${esc(title)}</span>
        <button type="button" data-remove-card="${p.id}" aria-label="Gỡ khỏi Canvas">${icon('x')}</button></div>
      <div class="card-body">${body}</div></div>`;
  }
  function renderCanvas() {
    const world = $('#world');
    world.querySelectorAll('.card').forEach(el => el.remove());
    world.insertAdjacentHTML('beforeend', state.placements.map(cardHtml).join(''));
    $('#board-empty').hidden = state.placements.length > 0;
    applyCamera();
    requestAnimationFrame(drawEdges);
  }
  function applyCamera() {
    const { x, y, z } = state.camera;
    $('#world').style.transform = `translate(${x}px,${y}px) scale(${z})`;
    $('#cv-zoom-value').textContent = Math.round(z * 100) + '%';
  }
  function drawEdges() {
    const paths = [];
    const cards = state.placements.map(p => ({ p, el: document.querySelector(`[data-card="${p.id}"]`), blocks: new Set(refBlocks(p.ref)) })).filter(c => c.el);
    for (const r of cards.filter(c => c.p.ref.kind === 'result')) {
      for (const s of cards.filter(c => c.p.ref.kind !== 'result')) {
        if (![...r.blocks].some(b => s.blocks.has(b))) continue;
        const rh = r.el.offsetHeight, sh = s.el.offsetHeight;
        if (s.p.x < r.p.x + CARD_W && r.p.x < s.p.x + CARD_W) {
          // Same column: connect facing edges vertically.
          const [top, th, bottom] = s.p.y <= r.p.y ? [s.p, sh, r.p] : [r.p, rh, s.p];
          const x1 = top.x + CARD_W / 2, y1 = top.y + th, x2 = bottom.x + CARD_W / 2, y2 = bottom.y;
          const dy = Math.max(24, (y2 - y1) / 2);
          paths.push(`<path d="M${x1},${y1} C${x1},${y1 + dy} ${x2},${y2 - dy} ${x2},${y2}"/>`);
          continue;
        }
        const right = s.p.x + CARD_W < r.p.x;
        const x1 = right ? s.p.x + CARD_W : s.p.x, y1 = s.p.y + Math.min(sh / 2, 60);
        const x2 = right ? r.p.x : r.p.x + CARD_W, y2 = r.p.y + Math.min(rh / 2, 60);
        const dx = Math.max(40, Math.abs(x2 - x1) / 2) * (right ? 1 : -1);
        paths.push(`<path d="M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}"/>`);
      }
    }
    $('#edges').innerHTML = paths.join('');
  }
  function freeSpot() {
    const rect = $('#board').getBoundingClientRect();
    const { x, y, z } = state.camera;
    const w = rect.width || 800, h = rect.height || 600;
    const boxes = state.placements.map(p => ({ x: p.x, y: p.y, h: document.querySelector(`[data-card="${p.id}"]`)?.offsetHeight || 220 }));
    // Stack in columns around the viewport centre: each column's next slot sits below its lowest card.
    const ox = (w / 2 - x) / z - CARD_W / 2, oy = (h / 6 - y) / z;
    const slots = [0, 1, -1, 2, -2].map(col => {
      const cx = ox + col * (CARD_W + 32);
      const below = boxes.filter(b => b.x < cx + CARD_W + 24 && cx < b.x + CARD_W + 24);
      const cy = Math.max(oy, ...below.map(b => b.y + b.h + 32));
      const visible = cx * z + x >= 0 && (cx + CARD_W) * z + x <= w && (cy + 120) * z + y <= h;
      return { x: cx, y: cy, score: (visible ? 0 : 10000) + (cy - oy) + Math.abs(col) * 40 };
    });
    const best = slots.sort((a, b) => a.score - b.score)[0];
    return { x: best.x, y: best.y };
  }
  function placeRef(ref, at) {
    if (!validRef(ref)) return;
    const existing = state.placements.find(p => p.ref.kind === ref.kind && p.ref.id === ref.id);
    if (existing) {
      selectedCard = existing.id;
      if (state.mode === 'canvas') { centerOn(existing); renderCanvas(); }
      toast('Đã có trên Canvas.', state.mode === 'read' ? 'Mở Canvas' : null, () => { setMode('canvas'); centerOn(existing); renderCanvas(); });
      return;
    }
    const spot = at || freeSpot();
    const p = { id: 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5), ref: { kind: ref.kind, id: ref.id }, x: Math.round(spot.x), y: Math.round(spot.y) };
    state.placements.push(p);
    selectedCard = p.id;
    renderCanvas();
    save();
    if (state.mode === 'read') toast('Đã đặt lên Canvas.', 'Mở Canvas', () => { setMode('canvas'); centerOn(p); applyCamera(); });
    else {
      announce('Đã đặt lên Canvas');
      const el = document.querySelector(`[data-card="${p.id}"]`)?.getBoundingClientRect();
      const b = $('#board').getBoundingClientRect();
      if (el && (el.left < b.left || el.right > b.right || el.top < b.top || el.top + 80 > b.bottom)) centerOn(p);
    }
  }
  function centerOn(p) {
    const rect = $('#board').getBoundingClientRect();
    const z = state.camera.z;
    state.camera.x = rect.width / 2 - (p.x + CARD_W / 2) * z;
    state.camera.y = rect.height / 3 - p.y * z;
    applyCamera(); save();
  }
  function zoomBy(f, cx, cy) {
    const rect = $('#board').getBoundingClientRect();
    const c = state.camera;
    const z = Math.min(2, Math.max(0.4, c.z * f));
    const px = cx ?? rect.width / 2, py = cy ?? rect.height / 2;
    c.x = px - (px - c.x) * (z / c.z); c.y = py - (py - c.y) * (z / c.z); c.z = z;
    applyCamera(); save();
  }
  function fitCanvas() {
    if (!state.placements.length) return;
    const rect = $('#board').getBoundingClientRect();
    const boxes = state.placements.map(p => ({ x: p.x, y: p.y, w: CARD_W, h: document.querySelector(`[data-card="${p.id}"]`)?.offsetHeight || 200 }));
    const minX = Math.min(...boxes.map(b => b.x)), minY = Math.min(...boxes.map(b => b.y));
    const maxX = Math.max(...boxes.map(b => b.x + b.w)), maxY = Math.max(...boxes.map(b => b.y + b.h));
    const z = Math.min(1.2, Math.max(0.4, Math.min((rect.width - 80) / (maxX - minX), (rect.height - 80) / (maxY - minY))));
    state.camera = { z, x: (rect.width - (maxX - minX) * z) / 2 - minX * z, y: (rect.height - (maxY - minY) * z) / 2 - minY * z };
    applyCamera(); save();
  }

  /* ---------- mode, theme, panels ---------- */
  function setMode(mode) {
    state.mode = mode;
    $('#read-view').hidden = mode !== 'read';
    $('#canvas-view').hidden = mode !== 'canvas';
    $$('[data-mode]').forEach(b => b.setAttribute('aria-checked', String(b.dataset.mode === mode)));
    hideSelToolbar();
    if (mode === 'canvas') renderCanvas();
    save();
  }
  function applyTheme() {
    document.documentElement.dataset.theme = state.theme;
    $('#toggle-theme use').setAttribute('href', state.theme === 'dark' ? '#i-sun' : '#i-moon');
    $('#toggle-theme').setAttribute('aria-label', state.theme === 'dark' ? 'Giao diện sáng' : 'Giao diện tối');
  }
  function applyPanels() {
    $('#layout').classList.toggle('no-explorer', !state.explorer);
    $('#layout').classList.toggle('no-dock', !state.dock);
    $('#toggle-explorer').setAttribute('aria-pressed', String(state.explorer));
    $('#toggle-explorer').setAttribute('aria-label', state.explorer ? 'Ẩn mục lục' : 'Hiện mục lục');
    $('#toggle-dock').setAttribute('aria-pressed', String(state.dock));
    $('#toggle-dock').setAttribute('aria-label', state.dock ? 'Ẩn bảng AI' : 'Hiện bảng AI');
  }

  /* ---------- drawers (tablet/mobile) ---------- */
  let drawerReturn = null;
  function openDrawer(name) {
    if (!isDrawer(name)) return;
    closeDrawers(false);
    const el = $('#' + name);
    drawerReturn = document.activeElement;
    el.classList.add('open');
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    $('#scrim').hidden = false;
    ['.top', '#center', '.mobile-bar', name === 'explorer' ? '#dock' : '#explorer'].forEach(s => $(s).inert = true);
    $$(`[data-open="${name}"]`).forEach(b => b.setAttribute('aria-expanded', 'true'));
    requestAnimationFrame(() => el.querySelector('.drawer-close')?.focus());
  }
  function closeDrawers(restore = true) {
    const open = $$('.panel.open');
    if (!open.length) return false;
    open.forEach(el => { el.classList.remove('open'); el.removeAttribute('role'); el.removeAttribute('aria-modal'); });
    $('#scrim').hidden = true;
    ['.top', '#center', '.mobile-bar', '#dock', '#explorer'].forEach(s => $(s).inert = false);
    $$('[data-open]').forEach(b => b.setAttribute('aria-expanded', 'false'));
    if (restore && drawerReturn?.isConnected) drawerReturn.focus();
    drawerReturn = null;
    return true;
  }

  /* ---------- toast & announcements ---------- */
  let toastTimer = 0;
  function toast(text, actionLabel, action) {
    $('#toast-text').textContent = text;
    const btn = $('#toast-action');
    btn.hidden = !actionLabel;
    btn.textContent = actionLabel || '';
    btn.onclick = () => { hideToast(); action?.(); };
    $('#toast').hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hideToast, actionLabel ? 6000 : 3500);
  }
  function hideToast() { $('#toast').hidden = true; }
  function announce(text) {
    let live = $('#sr-live');
    if (!live) { live = document.createElement('div'); live.id = 'sr-live'; live.className = 'sr-only'; live.setAttribute('aria-live', 'polite'); document.body.append(live); }
    live.textContent = ''; setTimeout(() => { live.textContent = text; }, 30);
  }

  /* ---------- selection toolbar ---------- */
  let selBlock = null, selTimer = 0;
  function hideSelToolbar() { $('#sel-toolbar').hidden = true; selBlock = null; }
  document.addEventListener('selectionchange', () => {
    clearTimeout(selTimer);
    selTimer = setTimeout(() => {
      const sel = getSelection();
      if (!sel || sel.isCollapsed || !sel.rangeCount || state.mode !== 'read') { hideSelToolbar(); return; }
      const range = sel.getRangeAt(0);
      const host = (range.commonAncestorContainer.nodeType === 1 ? range.commonAncestorContainer : range.commonAncestorContainer.parentElement)?.closest('.blk');
      if (!host || !$('#pages').contains(host) || sel.toString().trim().length < 2) { hideSelToolbar(); return; }
      selBlock = host.dataset.block;
      const r = range.getBoundingClientRect();
      const bar = $('#sel-toolbar');
      bar.hidden = false;
      const w = bar.offsetWidth, h = bar.offsetHeight;
      bar.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2)) + 'px';
      bar.style.top = (r.top - h - 8 < 60 ? r.bottom + 8 : r.top - h - 8) + 'px';
    }, 120);
  });
  $('#sel-toolbar').addEventListener('mousedown', e => e.preventDefault());
  $('#sel-toolbar').addEventListener('click', e => {
    const btn = e.target.closest('[data-sel]');
    if (!btn || !selBlock) return;
    const id = selBlock;
    getSelection()?.removeAllRanges();
    hideSelToolbar();
    if (btn.dataset.sel === 'canvas') { placeRef({ kind: 'block', id }); return; }
    setScope({ type: 'block', id }, { reveal: false, quiet: true });
    if (isDrawer('dock')) openDrawer('dock'); else if (!state.dock) { state.dock = true; applyPanels(); }
    runTask(btn.dataset.sel);
  });
  $('#scroller').addEventListener('scroll', hideSelToolbar, { passive: true });

  /* ---------- drag and drop ---------- */
  function refLabel(kind, id) {
    if (kind === 'node') return D.nodeIndex[id]?.title;
    if (kind === 'block') return (D.blockIndex[id]?.text || '').slice(0, 48) + '…';
    const r = state.results.find(x => x.id === id);
    return r ? `${TASK[r.kind].label} · ${r.scopeTitle}` : '';
  }
  document.addEventListener('dragstart', e => {
    const src = e.target.closest?.('[data-drag-kind]');
    if (!src) return;
    const { dragKind: kind, dragId: id } = src.dataset;
    e.dataTransfer.setData(MIME, JSON.stringify({ kind, id }));
    e.dataTransfer.setData('text/plain', refLabel(kind, id));
    e.dataTransfer.effectAllowed = 'copy';
    const ghost = $('#drag-ghost');
    ghost.textContent = refLabel(kind, id);
    e.dataTransfer.setDragImage(ghost, 14, 14);
    document.body.classList.add('dragging-ref');
    src.closest('.row')?.classList.add('dragging');
    hideSelToolbar();
  });
  document.addEventListener('dragend', () => {
    document.body.classList.remove('dragging-ref');
    $$('.dragging').forEach(el => el.classList.remove('dragging'));
    $$('.drop-over').forEach(el => el.classList.remove('drop-over'));
  });
  const readRef = e => { try { const r = JSON.parse(e.dataTransfer.getData(MIME)); return validRef(r) ? r : null; } catch { return null; } };
  function dropTarget(el, onDrop) {
    let depth = 0;
    el.addEventListener('dragenter', e => { if (e.dataTransfer.types.includes(MIME)) { depth++; el.classList.add('drop-over'); } });
    el.addEventListener('dragleave', () => { depth = Math.max(0, depth - 1); if (!depth) el.classList.remove('drop-over'); });
    el.addEventListener('dragover', e => { if (e.dataTransfer.types.includes(MIME)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; } });
    el.addEventListener('drop', e => {
      depth = 0; el.classList.remove('drop-over');
      const ref = readRef(e);
      if (!ref) return;
      e.preventDefault();
      onDrop(ref, e);
    });
  }
  dropTarget($('#dock'), ref => {
    if (ref.kind === 'result') { openResult(ref.id); return; }
    setScope({ type: ref.kind, id: ref.id }, { reveal: false });
    toast(`Phạm vi: ${scopeInfo().title}. Chọn một tác vụ để tạo.`);
  });
  dropTarget($('#board'), (ref, e) => {
    const rect = $('#board').getBoundingClientRect();
    const { x, y, z } = state.camera;
    placeRef(ref, { x: (e.clientX - rect.left - x) / z - 24, y: (e.clientY - rect.top - y) / z - 16 });
  });

  /* ---------- canvas pointer interactions ---------- */
  let gesture = null;
  $('#board').addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    const handle = e.target.closest('[data-card-handle]');
    const cardEl = e.target.closest('.card');
    if (cardEl) bringToFront(cardEl.dataset.card);
    if (e.target.closest('button,input,label,a')) return;
    if (handle) {
      const p = state.placements.find(x => x.id === handle.dataset.cardHandle);
      gesture = { kind: 'move', p, sx: e.clientX, sy: e.clientY, ox: p.x, oy: p.y, moved: false };
      handle.setPointerCapture(e.pointerId);
      return;
    }
    if (e.target.closest('.card')) return;
    gesture = { kind: 'pan', sx: e.clientX, sy: e.clientY, ox: state.camera.x, oy: state.camera.y, moved: false };
    $('#board').setPointerCapture(e.pointerId);
    $('#board').classList.add('panning');
  });
  $('#board').addEventListener('pointermove', e => {
    if (!gesture) return;
    const dx = e.clientX - gesture.sx, dy = e.clientY - gesture.sy;
    if (Math.abs(dx) + Math.abs(dy) > 3) gesture.moved = true;
    if (gesture.kind === 'move') {
      gesture.p.x = Math.round(gesture.ox + dx / state.camera.z);
      gesture.p.y = Math.round(gesture.oy + dy / state.camera.z);
      const el = document.querySelector(`[data-card="${gesture.p.id}"]`);
      el.style.left = gesture.p.x + 'px'; el.style.top = gesture.p.y + 'px';
      drawEdges();
    } else {
      state.camera.x = gesture.ox + dx; state.camera.y = gesture.oy + dy;
      applyCamera();
    }
  });
  function endGesture() {
    if (!gesture) return;
    const g = gesture; gesture = null;
    $('#board').classList.remove('panning');
    if (g.kind === 'move') {
      if (!g.moved) activateCard(g.p);
      else { selectedCard = g.p.id; $$('.card.selected').forEach(c => c.classList.remove('selected')); document.querySelector(`[data-card="${g.p.id}"]`)?.classList.add('selected'); }
    } else if (!g.moved) { selectedCard = null; $$('.card.selected').forEach(c => c.classList.remove('selected')); }
    save();
  }
  $('#board').addEventListener('pointerup', endGesture);
  $('#board').addEventListener('pointercancel', endGesture);
  $('#board').addEventListener('wheel', e => {
    e.preventDefault();
    const rect = $('#board').getBoundingClientRect();
    if (e.ctrlKey || e.metaKey) zoomBy(e.deltaY < 0 ? 1.1 : 1 / 1.1, e.clientX - rect.left, e.clientY - rect.top);
    else { state.camera.x -= e.deltaX; state.camera.y -= e.deltaY; applyCamera(); save(); }
  }, { passive: false });
  // Placement order is stacking order: the card touched last sits on top and stays there after reload.
  function bringToFront(id) {
    const i = state.placements.findIndex(p => p.id === id);
    if (i < 0 || i === state.placements.length - 1) return;
    state.placements.push(...state.placements.splice(i, 1));
    const el = document.querySelector(`[data-card="${id}"]`);
    if (el) $('#world').append(el);
    save();
  }
  function activateCard(p) {
    selectedCard = p.id;
    if (p.ref.kind === 'result') openResult(p.ref.id);
    else setScope({ type: p.ref.kind, id: p.ref.id }, { reveal: false });
    renderCanvas();
  }
  $('#board').addEventListener('keydown', e => {
    const card = e.target.closest?.('.card');
    if (!card) return;
    const p = state.placements.find(x => x.id === card.dataset.card);
    const step = e.shiftKey ? 40 : 10;
    const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] };
    if (moves[e.key]) {
      e.preventDefault();
      p.x += moves[e.key][0]; p.y += moves[e.key][1];
      card.style.left = p.x + 'px'; card.style.top = p.y + 'px';
      drawEdges(); save();
    } else if (e.key === 'Enter' && e.target === card) { activateCard(p); document.querySelector(`[data-card="${p.id}"]`)?.focus(); }
    else if ((e.key === 'Delete' || e.key === 'Backspace') && e.target === card) { removeCard(p.id); $('#board').focus(); }
  });
  function removeCard(id) {
    const i = state.placements.findIndex(p => p.id === id);
    if (i < 0) return;
    const [removed] = state.placements.splice(i, 1);
    renderCanvas(); save();
    toast('Đã gỡ khỏi Canvas. Kết quả và nguồn vẫn còn.', 'Hoàn tác', () => { state.placements.splice(i, 0, removed); renderCanvas(); save(); });
  }

  /* ---------- clicks ---------- */
  document.addEventListener('click', e => {
    const t = e.target.closest('button,[data-node],.blk,.flash-card');
    if (!t) return;
    const d = t.dataset;
    if (d.cite) { e.stopPropagation(); openSource(d.cite); return; }
    if (d.twisty) {
      state.collapsed = state.collapsed.includes(d.twisty) ? state.collapsed.filter(x => x !== d.twisty) : [...state.collapsed, d.twisty];
      renderTree(); save(); $(`[data-twisty="${d.twisty}"]`)?.focus(); return;
    }
    if (d.node) { setScope({ type: 'node', id: d.node }); if (isDrawer('explorer')) closeDrawers(); $(`[data-node="${d.node}"]`)?.focus({ preventScroll: true }); return; }
    if (t.classList.contains('res-row')) { openResult(d.result); if (isDrawer('explorer')) closeDrawers(false); return; }
    if (t.classList.contains('blk')) {
      if (!getSelection().isCollapsed) return;
      const node = D.nodes.find(n => n.heading === d.block);
      setScope(node ? { type: 'node', id: node.id } : { type: 'block', id: d.block }, { reveal: false });
      return;
    }
    if (d.task) { runTask(d.task); return; }
    if (d.toggleResult) { state.openResult = state.openResult === d.toggleResult ? null : d.toggleResult; renderResults(); save(); $(`[data-toggle-result="${d.toggleResult}"]`)?.focus(); return; }
    if (d.placeResult) { placeRef({ kind: 'result', id: d.placeResult }); return; }
    if (d.regenerate) { runTask(d.regenerate, { force: true }); return; }
    if (d.export) { exportResult(d.export); return; }
    if (d.widen) { setScope({ type: 'node', id: d.widen }); return; }
    if (d.removeCard) { e.stopPropagation(); removeCard(d.removeCard); return; }
    if (d.filter) { state.filter = d.filter; renderResults(); save(); return; }
    if (d.mode) { setMode(d.mode); return; }
    if (d.open) { openDrawer(d.open); return; }
    if (d.close) { closeDrawers(); return; }
    if (d.flip) {
      const r = state.results.find(x => x.id === t.closest('.result').dataset.result);
      const f = r.content.items[+d.flip];
      const back = t.getAttribute('aria-pressed') !== 'true';
      t.setAttribute('aria-pressed', String(back));
      t.innerHTML = `<span class="side">${back ? 'Mặt sau' : 'Mặt trước · bấm để lật'}</span><span class="face">${esc(back ? f.back : f.front)}</span>${back ? ' ' + cite(f.source) : ''}`;
    }
  });
  document.addEventListener('change', e => {
    const radio = e.target.closest('.quiz input[type=radio]');
    if (radio) {
      const slot = radio.closest('.quiz').querySelector('.verdict-slot');
      const ok = +radio.value === +slot.dataset.correct;
      slot.innerHTML = `<div class="verdict ${ok ? 'ok' : 'no'}">${ok ? 'Đúng.' : `Chưa đúng. Đáp án: ${'ABCD'[+slot.dataset.correct]}.`} ${cite(slot.dataset.source)}</div>`;
    }
  });
  document.addEventListener('keydown', e => {
    const blk = e.target.closest?.('.blk');
    if (blk && (e.key === 'Enter' || e.key === ' ') && e.target === blk) { e.preventDefault(); blk.click(); }
  });
  $('#tree-filter').addEventListener('input', renderTree);
  $('#opt-language').addEventListener('change', e => { state.language = e.target.value; renderTasks(); save(); });
  $('#opt-count').addEventListener('change', e => { state.count = +e.target.value; renderTasks(); save(); });
  $('#cancel-task').addEventListener('click', cancelTask);
  $('#scope-source').addEventListener('click', () => openSource(scopeInfo().blocks[0]));
  $('#scope-canvas').addEventListener('click', () => placeRef({ kind: state.scope.type, id: state.scope.id }));
  $('#place-scope').addEventListener('click', () => placeRef({ kind: state.scope.type, id: state.scope.id }));
  $('#empty-place').addEventListener('click', () => placeRef({ kind: state.scope.type, id: state.scope.id }));
  $('#zoom-in').addEventListener('click', () => { state.zoom = Math.min(1.4, +(state.zoom + .1).toFixed(1)); paintScopeInPages(); save(); });
  $('#zoom-out').addEventListener('click', () => { state.zoom = Math.max(0.8, +(state.zoom - .1).toFixed(1)); paintScopeInPages(); save(); });
  $('#toggle-regions').addEventListener('click', () => { state.regions = !state.regions; paintScopeInPages(); save(); });
  $('#cv-zoom-in').addEventListener('click', () => zoomBy(1.15));
  $('#cv-zoom-out').addEventListener('click', () => zoomBy(1 / 1.15));
  $('#cv-fit').addEventListener('click', fitCanvas);
  $('#toggle-theme').addEventListener('click', () => { state.theme = state.theme === 'dark' ? 'light' : 'dark'; applyTheme(); save(); });
  $('#toggle-explorer').addEventListener('click', () => { if (isDrawer('explorer')) openDrawer('explorer'); else { state.explorer = !state.explorer; applyPanels(); save(); } });
  $('#toggle-dock').addEventListener('click', () => { state.dock = !state.dock; applyPanels(); save(); });
  $('#scrim').addEventListener('click', () => closeDrawers());
  $('.back').addEventListener('click', e => { e.preventDefault(); toast('Bản mẫu chỉ có một tài liệu; Thư viện nằm ở ứng dụng thật.'); });

  function exportResult(id) {
    const r = state.results.find(x => x.id === id);
    if (!r) return;
    const payload = { prototype: true, note: 'Bản mẫu Scanofy, nội dung mô phỏng, không phải đầu ra AI thật.', document: D.document.title, snapshot: D.document.snapshot,
      kind: r.kind, scope: r.scope, scope_title: r.scopeTitle, options: r.options, sources: r.sources.map(b => ({ block_id: b, page: D.blockIndex[b].page })), content: r.content };
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: `scanofy-prototype-${r.kind}.json` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /* ---------- command palette ---------- */
  let paletteItems = [], paletteIndex = 0, paletteReturn = null;
  function commands() {
    const info = scopeInfo();
    return [
      ...TASKS.map(t => ({ label: `${t.label}: ${info.title}`, hint: 'AI', icon: t.kind, run: () => runTask(t.kind) })),
      { label: state.mode === 'read' ? 'Chuyển sang Canvas' : 'Chuyển sang Đọc', hint: 'Chế độ', icon: state.mode === 'read' ? 'canvas' : 'book', run: () => setMode(state.mode === 'read' ? 'canvas' : 'read') },
      { label: 'Đặt phạm vi lên Canvas', hint: 'Canvas', icon: 'pin', run: () => placeRef({ kind: state.scope.type, id: state.scope.id }) },
      { label: 'Mở nguồn của phạm vi', hint: 'Nguồn', icon: 'source', run: () => openSource(info.blocks[0]) },
      { label: state.regions ? 'Ẩn vùng nội dung' : 'Hiện vùng nội dung', hint: 'Tài liệu', icon: 'eye', run: () => { state.regions = !state.regions; paintScopeInPages(); save(); } },
      { label: state.theme === 'dark' ? 'Giao diện sáng' : 'Giao diện tối', hint: 'Giao diện', icon: state.theme === 'dark' ? 'sun' : 'moon', run: () => $('#toggle-theme').click() },
      ...D.nodes.map(n => ({ label: `Đi tới ${n.title}`, hint: 'Mục', icon: 'tree', run: () => setScope({ type: 'node', id: n.id }) })),
    ];
  }
  function renderPalette() {
    const q = fold($('#palette-query').value.trim());
    paletteItems = commands().filter(c => !q || fold(c.label).includes(q));
    paletteIndex = Math.min(paletteIndex, Math.max(0, paletteItems.length - 1));
    $('#palette-list').innerHTML = paletteItems.length
      ? paletteItems.map((c, i) => `<li role="option" id="pal-${i}" data-pal="${i}" aria-selected="${i === paletteIndex}">${icon(c.icon)}<span>${esc(c.label)}</span><span class="hint">${c.hint}</span></li>`).join('')
      : '<li class="none" role="option" aria-disabled="true">Không có thao tác phù hợp.</li>';
    $('#palette-query').setAttribute('aria-activedescendant', paletteItems.length ? `pal-${paletteIndex}` : '');
    $(`#pal-${paletteIndex}`)?.scrollIntoView({ block: 'nearest' });
  }
  function openPalette() {
    if ($('#palette').open) return;
    paletteReturn = document.activeElement;
    paletteIndex = 0; $('#palette-query').value = '';
    renderPalette();
    $('#palette').showModal();
    $('#palette-query').focus();
  }
  function runPalette(i) {
    const c = paletteItems[i];
    if (!c) return;
    $('#palette').close();
    c.run();
  }
  $('#open-palette').addEventListener('click', openPalette);
  $('#palette-query').addEventListener('input', () => { paletteIndex = 0; renderPalette(); });
  $('#palette-query').addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); paletteIndex = (paletteIndex + 1) % Math.max(1, paletteItems.length); renderPalette(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); paletteIndex = (paletteIndex - 1 + paletteItems.length) % Math.max(1, paletteItems.length); renderPalette(); }
    else if (e.key === 'Enter') { e.preventDefault(); runPalette(paletteIndex); }
  });
  $('#palette-list').addEventListener('click', e => { const li = e.target.closest('[data-pal]'); if (li) runPalette(+li.dataset.pal); });
  $('#palette').addEventListener('click', e => { if (e.target === $('#palette')) $('#palette').close(); });
  $('#palette').addEventListener('close', () => { if (paletteReturn?.isConnected && !document.activeElement?.closest?.('.panel.open')) paletteReturn.focus(); });

  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); return; }
    if (e.key === 'Escape') {
      if ($('#palette').open) return;
      if (!$('#sel-toolbar').hidden) { hideSelToolbar(); return; }
      if (closeDrawers()) return;
      if (busy) { cancelTask(); return; }
      hideToast();
    }
  });
  matchMedia('(max-width:1279px)').addEventListener('change', () => closeDrawers(false));
  matchMedia('(max-width:899px)').addEventListener('change', () => closeDrawers(false));
  addEventListener('resize', () => { if (state.mode === 'canvas') drawEdges(); });

  /* ---------- boot ---------- */
  function renderAll() {
    renderTree(); renderScope(); renderTasks(); renderResults(); paintScopeInPages();
    if (state.mode === 'canvas') renderCanvas();
  }
  $('#doc-title').textContent = D.document.title;
  $('#ocr-pill-text').textContent = `${D.document.engine.split(' ')[0]} · ${D.document.pages} trang`;
  $('#ocr-info-list').innerHTML = [['Engine', D.document.engine], ['Định tuyến', D.document.route], ['Kiểm tra chất lượng', D.document.gate], ['Số trang', D.document.pages], ['Phiên bản nguồn', D.document.snapshot]]
    .map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join('');
  $('#opt-language').value = state.language;
  $('#opt-count').value = String(state.count);
  applyTheme(); applyPanels(); renderPages(); renderAll(); setMode(state.mode);
  window.__scanofyV3 = { get state() { return state; } };
})();
