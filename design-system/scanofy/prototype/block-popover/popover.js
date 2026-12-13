/* Block AI popover prototype. Canned results only; nothing leaves the page. */
(() => {
  const D = window.BlockPopoverData;
  const $ = s => document.querySelector(s);
  const byId = Object.fromEntries(D.blocks.map(b => [b.id, b]));
  const order = D.blocks.map(b => b.id);
  const TASKS = {
    explanation: { label: 'Giải thích', icon: 'explanation' },
    translation: { label: 'Dịch', icon: 'translation' },
    summary: { label: 'Tóm tắt', icon: 'summary' },
  };
  const state = { selected: [], active: null, cache: new Set(), pins: [], timer: 0 };
  const center = $('#center'), toolbar = $('#toolbar'), pop = $('#popover');
  const phone = () => matchMedia('(max-width:767px)').matches;

  /* ---------- Document ---------- */
  $('#doc-title').textContent = D.title;
  const paragraphNo = id => { const b = byId[id]; return D.blocks.filter(x => x.page === b.page).indexOf(b) + 1; };
  function renderDoc() {
    const pages = [...new Set(D.blocks.map(b => b.page))];
    $('#doc').innerHTML = pages.map(p => `<p class="page-label">Trang ${p}</p><article class="paper" data-page="${p}" aria-label="Trang ${p}">${
      D.blocks.filter(b => b.page === p).map(b => `<div class="blk" data-id="${b.id}" data-type="${b.type}" tabindex="0" role="button" aria-pressed="false"
        aria-label="${b.type === 'figure' ? 'Hình, không có chữ' : esc(b.text.slice(0, 80))}">${
        b.type === 'figure' ? `<svg class="ic" style="width:28px;height:28px"><use href="#i-image"/></svg><span>Hình · OCR chỉ lấy được vùng ảnh</span>` : esc(b.text)}</div>`).join('')}</article>`).join('');
    $('#tree').innerHTML = Object.values(D.nodes).map(n => `<li data-node="${n.id}">${esc(n.title)} <span class="meta">${n.pages}</span></li>`).join('');
  }
  function esc(s) { return s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]); }
  const el = id => document.querySelector(`.blk[data-id="${id}"]`);

  /* ---------- Selection ---------- */
  function select(id, additive) {
    let next = additive ? (state.selected.includes(id) ? state.selected.filter(x => x !== id) : [...state.selected, id]) : [id];
    next = order.filter(x => next.includes(x));
    if (additive && next.some(x => byId[x].type === 'figure')) next = next.filter(x => byId[x].type !== 'figure'); // figures have no text to combine
    state.selected = next;
    closePopover(false);
    paint();
  }
  function clearSelection() { state.selected = []; closePopover(false); paint(); }
  function paint() {
    document.querySelectorAll('.blk').forEach(b => {
      const on = state.selected.includes(b.dataset.id);
      b.classList.toggle('selected', on); b.setAttribute('aria-pressed', on);
    });
    const node = state.selected.length ? byId[state.selected[0]].node : 'n1';
    $('#dock-scope').textContent = D.nodes[node].title;
    document.querySelectorAll('#tree li').forEach(li => li.setAttribute('aria-current', li.dataset.node === node));
    renderToolbar();
  }

  /* ---------- Toolbar ---------- */
  function renderToolbar() {
    const ids = state.selected;
    if (!ids.length) { toolbar.hidden = true; return; }
    const first = byId[ids[0]], pages = [...new Set(ids.map(id => byId[id].page))];
    $('#bt-label').textContent = ids.length > 1 ? `${ids.length} đoạn · Tr.${pages.join('–')}` : `Tr.${first.page} · ${typeName(first.type)}`;
    const btn = (task, extra = '') => `<button type="button" data-task="${task}"><svg class="ic"><use href="#i-${TASKS[task].icon}"/></svg>${TASKS[task].label}${extra}</button>`;
    const canvas = `<span class="sep"></span><button type="button" data-act="canvas"><svg class="ic"><use href="#i-canvas"/></svg>Lên Canvas</button>`;
    let html;
    if (ids.length > 1) html = btn('summary') + canvas;
    else if (first.type === 'figure') html = `<span class="bt-note"><svg class="ic"><use href="#i-info"/></svg>AI chưa xem được hình.</span>`
      + (first.caption ? `<button type="button" data-act="caption"><svg class="ic"><use href="#i-explanation"/></svg>Giải thích chú thích</button>` : '') + canvas;
    else if (first.type === 'heading') html = btn('translation', ' <span class="lang">→ EN</span>')
      + `<span class="sep"></span><button type="button" data-act="section"><svg class="ic"><use href="#i-scope"/></svg>AI cho cả mục</button>`;
    else html = btn('explanation') + btn('translation', ' <span class="lang">→ EN</span>') + (D.results.summary[first.id] ? btn('summary') : '') + canvas;
    $('#bt-actions').innerHTML = html;
    toolbar.hidden = false;
    placeToolbar();
  }
  const typeName = t => ({ heading: 'Tiêu đề', paragraph: 'Đoạn văn', equation: 'Công thức', figure: 'Hình', caption: 'Chú thích hình' })[t];
  function offsetIn(node) { // position of a block inside the scrolling centre
    const r = node.getBoundingClientRect(), c = center.getBoundingClientRect();
    return { top: r.top - c.top + center.scrollTop, left: r.left - c.left + center.scrollLeft, bottom: r.bottom - c.top + center.scrollTop, right: r.right - c.left + center.scrollLeft };
  }
  function placeToolbar() {
    if (phone() || toolbar.hidden || !state.selected.length) return; // on phones CSS docks it to the bottom edge
    const a = offsetIn(el(state.selected[0])), z = offsetIn(el(state.selected.at(-1)));
    const h = toolbar.offsetHeight || 40;
    const above = a.top - h - 8;
    toolbar.style.top = (above > center.scrollTop + 4 ? above : z.bottom + 8) + 'px';
    toolbar.style.left = Math.max(8, a.left) + 'px';
  }
  toolbar.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.task) return run(b.dataset.task);
    if (b.dataset.act === 'canvas') return toast('Đã đặt lên Canvas cạnh nguồn (bản mẫu).');
    if (b.dataset.act === 'section') return toast(`Bảng AI đổi phạm vi sang “${D.nodes[byId[state.selected[0]].node].title}”.`);
    if (b.dataset.act === 'caption') { const cap = byId[state.selected[0]].caption; select(cap); el(cap).focus(); run('explanation'); }
  });
  toolbar.addEventListener('keydown', e => { // roving arrows inside the toolbar
    if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
    const items = [...toolbar.querySelectorAll('button')], i = items.indexOf(document.activeElement);
    items[(i + (e.key === 'ArrowRight' ? 1 : -1) + items.length) % items.length].focus(); e.preventDefault();
  });

  /* ---------- Popover ---------- */
  function run(task) {
    const ids = [...state.selected], key = task + ':' + ids.join(',');
    state.active = { task, ids, key };
    $('#bp-icon').innerHTML = `<use href="#i-${TASKS[task].icon}"/>`;
    $('#bp-title').textContent = TASKS[task].label + (task === 'translation' ? ' · Tiếng Việt → Tiếng Anh' : '');
    const pages = [...new Set(ids.map(id => byId[id].page))];
    $('#bp-scope').textContent = ids.length > 1 ? `${ids.length} đoạn đã chọn · Tr.${pages.join('–')}` : `Chỉ đoạn này · Tr.${byId[ids[0]].page} ¶${paragraphNo(ids[0])}`;
    pop.hidden = false;
    clearTimeout(state.timer);
    if (state.cache.has(key)) return showResult(true);
    $('#bp-foot').hidden = true;
    $('#bp-body').innerHTML = `<div class="skel" aria-hidden="true"><i></i><i></i><i></i></div><p class="meta" role="status">Đang tạo ${TASKS[task].label.toLowerCase()}… thường mất 5–10 giây. Bạn vẫn đọc tiếp được.</p>`;
    placePopover();
    $('#bp-close').focus();
    state.timer = setTimeout(() => { state.cache.add(key); showResult(false); }, 900);
  }
  function showResult(saved) {
    const { task, ids } = state.active;
    const points = D.results[task][ids.length > 1 ? 'multi' : ids[0]] || [];
    const chip = id => `<button type="button" class="cite" data-cite="${id}" aria-label="Mở nguồn trang ${byId[id].page} đoạn ${paragraphNo(id)}">Tr.${byId[id].page} ¶${paragraphNo(id)}</button>`;
    $('#bp-body').innerHTML = !points.length ? `<p class="meta">Đoạn này không đủ nội dung để ${TASKS[task].label.toLowerCase()}.</p>`
      : task === 'translation' ? points.map(p => `<p class="trans">${esc(p.text)} ${p.cite.map(chip).join('')}</p>`).join('')
      : `<ol>${points.map(p => `<li>${esc(p.text)} ${p.cite.map(chip).join('')}</li>`).join('')}</ol>`;
    $('#bp-saved').innerHTML = saved ? '<span class="badge">● Đã lưu</span> · mở lại không tốn phí, không gọi AI lần nữa'
      : 'Vừa tạo · đã kiểm tra trích dẫn khớp nguồn và lưu lại';
    $('#bp-foot').hidden = false;
    $('#bp-pin').disabled = state.pins.some(p => p.key === state.active.key);
    placePopover();
    if (saved) $('#bp-close').focus();
  }
  function placePopover() {
    // Fixed to the viewport: beside the page (over the dock edge) so it never covers document text.
    if (pop.hidden || phone() || !state.active) return;
    const first = el(state.active.ids[0]), last = el(state.active.ids.at(-1));
    const paper = first.closest('.paper').getBoundingClientRect(), a = first.getBoundingClientRect(), z = last.getBoundingClientRect();
    const view = center.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight, gap = 16;
    const right = innerWidth - paper.right - gap * 2;
    const notch = pop.querySelector('.bp-notch');
    if (right >= w) {
      pop.classList.remove('below');
      pop.style.maxHeight = '';
      const top = Math.min(innerHeight - h - 12, Math.max(view.top + 12, a.top - 8));
      pop.style.left = paper.right + gap + 'px'; pop.style.top = top + 'px';
      const y = a.top - top + 10;
      notch.hidden = y < 10 || y > h - 20; // the source scrolled away: drop the pointer, keep the result
      notch.style.top = y + 'px';
    } else { // narrow window: just under the source, never over it
      pop.classList.add('below');
      const short = z.bottom + 12 + h - (innerHeight - 12);
      // Not enough room under the source: scroll the page up rather than cover the source.
      if (short > 0 && a.top - short > view.top + 8) { center.scrollTop += short; return; }
      pop.style.left = Math.max(8, Math.min(a.left, innerWidth - w - 8)) + 'px';
      pop.style.top = z.bottom + 12 + 'px';
      pop.style.maxHeight = Math.max(220, innerHeight - z.bottom - 24) + 'px'; // body scrolls inside
      notch.hidden = false; notch.style.top = '';
    }
  }
  const toolbarBelow = () => !toolbar.hidden && parseFloat(toolbar.style.top) > offsetIn(el(state.selected[0])).top;
  function closePopover(returnFocus = true) {
    clearTimeout(state.timer);
    const had = !pop.hidden; pop.hidden = true; state.active = null;
    if (had && returnFocus) (toolbar.querySelector('button') || document.body).focus();
  }
  $('#bp-close').addEventListener('click', () => closePopover());
  $('#bp-body').addEventListener('click', e => {
    const c = e.target.closest('[data-cite]'); if (!c) return;
    const b = el(c.dataset.cite); b.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    b.classList.remove('cited'); void b.offsetWidth; b.classList.add('cited');
  });
  $('#bp-pin').addEventListener('click', () => {
    const { task, ids, key } = state.active;
    state.pins.unshift({ key, task, ids, text: $('#bp-body').innerText.replace(/Tr\.\d+ ¶\d+/g, '').trim() });
    $('#pin-count').textContent = state.pins.length;
    $('#pins').innerHTML = state.pins.map(p => `<li><strong>${TASKS[p.task].label} · Tr.${byId[p.ids[0]].page} ¶${paragraphNo(p.ids[0])}${p.ids.length > 1 ? ` +${p.ids.length - 1}` : ''}</strong>${esc(p.text.slice(0, 160))}${p.text.length > 160 ? '…' : ''}</li>`).join('');
    $('#bp-pin').disabled = true;
    toast('Đã ghim vào bảng AI.');
  });
  $('#bp-canvas').addEventListener('click', () => toast('Đã đặt kết quả lên Canvas cạnh nguồn (bản mẫu).'));
  $('#bp-copy').addEventListener('click', () => { navigator.clipboard?.writeText($('#bp-body').innerText).catch(() => {}); toast('Đã sao chép.'); });

  /* ---------- Input ---------- */
  $('#doc').addEventListener('click', e => {
    const b = e.target.closest('.blk');
    if (b) select(b.dataset.id, e.shiftKey); else clearSelection();
  });
  $('#doc').addEventListener('keydown', e => {
    const b = e.target.closest('.blk');
    if (b && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); select(b.dataset.id, e.shiftKey); toolbar.querySelector('button')?.focus(); }
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    if (!pop.hidden) return closePopover();
    if (state.selected.length) { const last = state.selected.at(-1); clearSelection(); el(last).focus(); }
  });
  addEventListener('resize', () => { placeToolbar(); placePopover(); });
  center.addEventListener('scroll', () => requestAnimationFrame(placePopover), { passive: true });
  $('#theme').addEventListener('click', () => {
    const dark = document.documentElement.dataset.theme !== 'dark';
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    $('#theme use').setAttribute('href', dark ? '#i-sun' : '#i-moon');
  });
  let toastTimer = 0;
  function toast(text) { const t = $('#toast'); t.textContent = text; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 2200); }

  renderDoc(); paint();
  window.__blockPopover = { state, select, run };
})();
