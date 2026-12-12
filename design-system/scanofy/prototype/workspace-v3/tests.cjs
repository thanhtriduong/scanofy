// Prototype checks for workspace v3. Requires: python -m http.server 8768 --directory design-system/scanofy
const path = require('node:path'), fs = require('node:fs/promises'), assert = require('node:assert/strict');
const { chromium, expect } = require(path.resolve('fe/node_modules/@playwright/test'));
const url = 'http://127.0.0.1:8768/prototype/workspace-v3/';
const out = path.resolve('design-system/scanofy/prototype/workspace-v3/evidence');

(async () => {
  await fs.mkdir(out, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const page = await context.newPage();
  const errors = [], network = [], results = [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => network.push({ method: r.method(), url: r.url() }));

  async function fresh(width = 1440, height = 900) {
    await page.setViewportSize({ width, height });
    await page.goto(url);
    await page.evaluate(() => localStorage.clear());
    await page.reload();
    await expect(page.locator('#scope-title')).toHaveText('1. Khái niệm quang hợp');
  }
  const resultCount = () => page.evaluate(() => window.__scanofyV3.state.results.length);
  async function drop(selector, ref, at) {
    await page.evaluate(({ selector, ref, at }) => {
      const t = new DataTransfer();
      t.setData('application/x-scanofy-ref', JSON.stringify(ref));
      const el = document.querySelector(selector), b = el.getBoundingClientRect();
      el.dispatchEvent(new DragEvent('drop', { dataTransfer: t, bubbles: true, cancelable: true, clientX: b.left + (at?.[0] ?? 80), clientY: b.top + (at?.[1] ?? 80) }));
    }, { selector, ref, at });
  }
  async function test(name, fn) {
    try { await fn(); results.push({ name, pass: true }); console.log('PASS ' + name); }
    catch (e) { results.push({ name, pass: false, error: e.message }); await page.screenshot({ path: path.join(out, `failure-${results.length}.png`) }); console.log('FAIL ' + name + ': ' + e.message.slice(0, 220)); }
  }

  await test('Three regions visible together: tree, document, AI dock', async () => {
    await fresh();
    await expect(page.locator('#explorer')).toBeVisible();
    await expect(page.locator('#read-view')).toBeVisible();
    await expect(page.locator('#dock')).toBeVisible();
    await expect(page.locator('#task-grid [data-task]')).toHaveCount(6);
    await expect(page.locator('#tree [data-node]')).toHaveCount(9);
    await expect(page.locator('.blk.in-scope')).toHaveCount(3);
    await page.screenshot({ path: path.join(out, 'read-light.png') });
  });

  await test('Selecting a tree node changes scope and source highlight without calling AI', async () => {
    await page.locator('[data-node="n-b8-3"]').click();
    await expect(page.locator('#scope-title')).toHaveText('3. Các yếu tố ảnh hưởng');
    await expect(page.locator('#scope-meta')).toContainText('Tr.3');
    await expect(page.locator('[data-block="b14"]')).toHaveClass(/in-scope/);
    await expect(page.locator('[data-block="b4"]')).not.toHaveClass(/in-scope/);
    assert.equal(await resultCount(), 0);
  });

  await test('One click on a task creates a cited result in the dock and under the node', async () => {
    await page.locator('[data-task="summary"]').click();
    await expect(page.locator('#progress')).toBeVisible();
    await expect(page.locator('.result.open')).toHaveCount(1);
    // Node "3. Các yếu tố ảnh hưởng" has two source blocks (paragraph + table): one citation each.
    await expect(page.locator('.result.open .cite')).toHaveCount(2);
    await expect(page.locator('.res-row')).toHaveCount(1);
    await expect(page.locator('[data-task="summary"]')).toHaveClass(/has-result/);
  });

  await test('Same request reopens the saved result; "Tạo bản mới" makes version 2', async () => {
    await page.locator('[data-task="summary"]').click();
    await expect(page.locator('#toast')).toContainText('mở lại bản đã lưu');
    assert.equal(await resultCount(), 1);
    await page.locator('#toast-action').click();
    await expect.poll(resultCount).toBe(2);
    await expect(page.locator('.res-row').last()).toContainText('bản 2');
  });

  await test('Cancel while generating saves nothing', async () => {
    await page.locator('[data-task="essay"]').click();
    await page.locator('#cancel-task').click();
    await page.waitForTimeout(1100);
    assert.equal(await resultCount(), 2);
    await expect(page.locator('#progress')).toBeHidden();
  });

  await test('Quiz options follow the count option and answers reveal a cited verdict', async () => {
    await page.locator('[data-node="n-b8-1"]').click();
    await page.locator('#opt-count').selectOption('2');
    await page.locator('[data-task="multiple_choice"]').click();
    await expect(page.locator('.result.open .quiz')).toHaveCount(2);
    await page.locator('.result.open .quiz').first().locator('input').first().check();
    await expect(page.locator('.result.open .verdict').first()).toContainText(/Đúng|Chưa đúng/);
    await expect(page.locator('.result.open .verdict .cite').first()).toBeVisible();
  });

  await test('Citation opens the exact source block and keeps the result open', async () => {
    await page.locator('.result.open .cite').first().click();
    await expect(page.locator('[data-block="b4"]')).toHaveClass(/source-focus/);
    await expect(page.locator('.result.open')).toHaveCount(1);
  });

  await test('Dragging a tree node onto the dock sets scope only', async () => {
    const before = await resultCount();
    await drop('#dock', { kind: 'node', id: 'n-b8-22' });
    await expect(page.locator('#scope-title')).toHaveText('2.2. Pha tối');
    assert.equal(await resultCount(), before);
  });

  await test('Real mouse drag (dragstart → drop) from tree row to dock and to canvas', async () => {
    await page.locator('.row:has([data-node="n-b9-1"])').dragTo(page.locator('#scope'));
    await expect(page.locator('#scope-title')).toHaveText('1. Khái niệm hô hấp tế bào');
    await page.locator('[data-mode="canvas"]').click();
    await page.locator('.row:has([data-node="n-b8-22"])').dragTo(page.locator('#board'), { targetPosition: { x: 200, y: 200 } });
    await expect(page.locator('.card[data-ref-kind="node"]')).toHaveCount(1);
    await expect(page.locator('.card-title')).toHaveText('2.2. Pha tối');
    await page.evaluate(() => { window.__scanofyV3.state.placements.length = 0; });
    await page.locator('[data-mode="read"]').click();
  });

  await test('Dragging a document block onto the dock scopes to that paragraph, with a widen option', async () => {
    await drop('#dock', { kind: 'block', id: 'b13' });
    await expect(page.locator('#scope-kind')).toHaveText('Đoạn văn');
    await expect(page.locator('#scope-meta')).toContainText('3. Các yếu tố ảnh hưởng');
    await page.locator('[data-widen]').click();
    await expect(page.locator('#scope-title')).toHaveText('3. Các yếu tố ảnh hưởng');
  });

  await test('Selecting text shows the floating toolbar; Giải thích runs on that paragraph', async () => {
    await page.evaluate(() => {
      const el = document.querySelector('[data-block="b11"]');
      el.scrollIntoView({ block: 'center' });
      const r = document.createRange(); r.setStart(el.firstChild, 0); r.setEnd(el.firstChild, 30);
      getSelection().removeAllRanges(); getSelection().addRange(r);
    });
    await expect(page.locator('#sel-toolbar')).toBeVisible();
    await page.locator('[data-sel="explanation"]').click();
    await expect(page.locator('#scope-kind')).toHaveText('Đoạn văn');
    await expect(page.locator('.result.open')).toContainText('Giải thích');
    await expect(page.locator('.result.open .cite')).toHaveCount(1);
  });

  await test('Canvas: generate there, drop result, provenance edge links it to its source', async () => {
    await page.locator('[data-mode="canvas"]').click();
    await expect(page.locator('#board-empty')).toBeVisible();
    await page.locator('[data-node="n-b8-21"]').click();
    await expect(page.locator('#dock [data-task]')).toHaveCount(6);
    await page.locator('[data-task="flashcards"]').click();
    await expect(page.locator('.result.open .flash-card')).toHaveCount(2);
    await page.locator('#place-scope').click();
    const id = await page.evaluate(() => window.__scanofyV3.state.openResult);
    await drop('#board', { kind: 'result', id }, [520, 120]);
    await expect(page.locator('.card')).toHaveCount(2);
    await expect(page.locator('#edges path')).toHaveCount(1);
    await page.screenshot({ path: path.join(out, 'canvas-light.png') });
  });

  await test('Canvas cards move by pointer, persist after reload, and cite back to the document', async () => {
    const head = page.locator('.card[data-ref-kind="node"] .card-head');
    const box = await head.boundingBox();
    await page.mouse.move(box.x + 60, box.y + 10);
    await page.mouse.down();
    await page.mouse.move(box.x + 160, box.y + 90, { steps: 6 });
    await page.mouse.up();
    const moved = await page.evaluate(() => window.__scanofyV3.state.placements.find(p => p.ref.kind === 'node'));
    await page.waitForTimeout(250);
    await page.reload();
    await expect(page.locator('#canvas-view')).toBeVisible();
    const after = await page.evaluate(() => window.__scanofyV3.state.placements.find(p => p.ref.kind === 'node'));
    assert.deepEqual([after.x, after.y], [moved.x, moved.y]);
    await page.locator('.card[data-ref-kind="node"] .cite').first().click();
    await expect(page.locator('#read-view')).toBeVisible();
    await expect(page.locator('.blk.source-focus')).toHaveCount(1);
  });

  await test('Removing a card can be undone', async () => {
    await page.locator('[data-mode="canvas"]').click();
    await page.locator('#cv-fit').click();
    // The card touched last is on top, so its close button is never covered.
    await page.locator('.card[data-ref-kind="node"] .card-head').click({ position: { x: 40, y: 12 } });
    await expect(page.locator('#world .card').last()).toHaveAttribute('data-ref-kind', 'node');
    await page.locator('.card[data-ref-kind="node"] [data-remove-card]').click();
    await expect(page.locator('.card')).toHaveCount(1);
    await page.locator('#toast-action').click();
    await expect(page.locator('.card')).toHaveCount(2);
  });

  await test('Command palette: Ctrl K, filter, Enter runs, Escape restores focus', async () => {
    await page.locator('#open-palette').focus();
    await page.keyboard.press('Control+k');
    await expect(page.locator('#palette')).toBeVisible();
    await page.locator('#palette-query').fill('chuyen sang doc');
    await expect(page.locator('#palette-list [role=option]')).toHaveCount(1);
    await page.keyboard.press('Enter');
    await expect(page.locator('#read-view')).toBeVisible();
    await page.locator('#open-palette').focus();
    await page.keyboard.press('Control+k');
    await page.keyboard.press('Escape');
    await expect(page.locator('#palette')).toBeHidden();
    await expect(page.locator('#open-palette')).toBeFocused();
  });

  await test('Export downloads a file labelled as prototype', async () => {
    await page.locator('[data-filter="all"]').click();
    const first = page.locator('[data-toggle-result]').first();
    if ((await first.getAttribute('aria-expanded')) !== 'true') await first.click();
    const [download] = await Promise.all([page.waitForEvent('download'), page.locator('.result.open [data-export]').click()]);
    assert(download.suggestedFilename().startsWith('scanofy-prototype-'));
  });

  await test('Tablet 1024: tree is a drawer, dock stays; Escape restores focus', async () => {
    await page.setViewportSize({ width: 1024, height: 768 });
    await expect(page.locator('#dock')).toBeVisible();
    await expect(page.locator('#explorer')).toBeHidden();
    await page.locator('#toggle-explorer').click();
    await expect(page.locator('#explorer')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.locator('#explorer')).toBeHidden();
    await expect(page.locator('#toggle-explorer')).toBeFocused();
  });

  await test('Mobile 390: AI drawer runs a task; tree drawer closes on pick', async () => {
    await fresh(390, 844);
    await expect(page.locator('#dock')).toBeHidden();
    await page.locator('[data-open="dock"]').click();
    await expect(page.locator('#dock')).toBeVisible();
    await page.locator('[data-task="summary"]').click();
    await expect(page.locator('.result.open')).toHaveCount(1);
    await page.screenshot({ path: path.join(out, 'mobile-ai.png') });
    await page.keyboard.press('Escape');
    await expect(page.locator('#dock')).toBeHidden();
    await expect(page.locator('[data-open="dock"]')).toBeFocused();
    await expect(page.locator('#mobile-badge')).toHaveText('1');
    await page.locator('[data-open="explorer"]').click();
    await page.locator('[data-node="n-b9-1"]').click();
    await expect(page.locator('#explorer')).toBeHidden();
    await expect(page.locator('#scope-title')).toHaveText('1. Khái niệm hô hấp tế bào');
  });

  await test('Light/dark at 320/390/768/1024/1440 and short height do not overflow', async () => {
    await fresh();
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 568 });
      for (const theme of ['light', 'dark']) {
        await page.locator('html').evaluate((el, t) => { el.dataset.theme = t; }, theme);
        for (const mode of ['read', 'canvas']) {
          await page.evaluate(m => document.querySelector(`[data-mode="${m}"]`).click(), mode);
          assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `overflow ${width} ${theme} ${mode}`);
          assert(await page.locator('#center').evaluate(el => el.clientHeight > 200), `center too short ${width} ${theme} ${mode}`);
        }
      }
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.evaluate(() => document.querySelector('[data-mode="read"]').click());
    await page.locator('[data-task="explanation"]').click();
    await expect(page.locator('.result.open')).toHaveCount(1);
    await page.screenshot({ path: path.join(out, 'read-dark.png') });
  });

  await test('Corrupt storage falls back safely; no JS errors; only same-origin GETs', async () => {
    await page.evaluate(() => localStorage.setItem('scanofy.workspace-v3', '{broken'));
    await page.reload();
    await expect(page.locator('#scope-title')).toHaveText('1. Khái niệm quang hợp');
    assert.equal(errors.length, 0, errors.join('\n'));
    assert(network.every(r => r.method === 'GET' && new URL(r.url).host === '127.0.0.1:8768'), 'unexpected request');
    assert(!network.some(r => /\/api\/|\/responses|\/ocr/.test(r.url)));
  });

  await fs.writeFile(path.join(out, 'results.json'), JSON.stringify({ results, passed: results.filter(r => r.pass).length, total: results.length, jsErrors: errors,
    network: network.filter((r, i, a) => a.findIndex(x => x.url === r.url) === i) }, null, 2));
  console.log(`${results.filter(r => r.pass).length}/${results.length} passed`);
  await browser.close();
  if (results.some(r => !r.pass)) process.exitCode = 1;
})();
