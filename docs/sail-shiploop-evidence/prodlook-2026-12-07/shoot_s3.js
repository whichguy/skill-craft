// S3 page driver: opens one self-contained page from disk in headless Chrome, saves four screenshots and measures
// computed style. Usage: node shoot_s3.js <page.html | http URL> <tmpdir> <shot prefix (path without suffix; a prefix
// ending in '/' gives <dir>/<suffix>.png)>
// Prints one JSON line. Chrome gets its own temporary profile and a free debugging port (port 0), and is stopped by
// its pid before this script exits.
'use strict';

const { spawn } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const [page, tmpdir, shotPrefix] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// A page served over http: its own origin's requests are not external.
const ownOrigin = /^https?:\/\//.test(page) ? new URL(page).origin : null;

function cdpClient(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  const listeners = [];
  ws.addEventListener('message', (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(msg.error.message));
      else resolve(msg.result);
    } else if (msg.method) {
      for (const fn of listeners) fn(msg);
    }
  });
  const open = new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true });
    ws.addEventListener('error', reject, { once: true });
  });
  return {
    async send(method, params = {}, sessionId) {
      await open;
      id += 1;
      const myId = id;
      return new Promise((resolve, reject) => {
        pending.set(myId, { resolve, reject });
        ws.send(JSON.stringify(sessionId ? { id: myId, method, params, sessionId } : { id: myId, method, params }));
      });
    },
    on(fn) { listeners.push(fn); },
    close() { ws.close(); },
  };
}

// In-page measurement (runs in the page). WCAG 2 contrast; text colour composited over the nearest opaque
// background found by walking up the ancestors (semi-transparent layers composited on the way; gradient stops are
// each tried as a background and the worst is kept; no opaque background found = the canvas, white).
const MEASURE = String.raw`(() => {
  const parse = (c) => { const m = (c || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const over = (top, bot) => ({ r: top.r * top.a + bot.r * (1 - top.a), g: top.g * top.a + bot.g * (1 - top.a),
    b: top.b * top.a + bot.b * (1 - top.a), a: 1 });
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const visible = (el) => { if (!el.checkVisibility || !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
    const cs = getComputedStyle(el); if (cs.clip && cs.clip !== 'auto' && /rect\(0/.test(cs.clip)) return false;
    if (/inset\(50%\)/.test(cs.clipPath)) return false; return true; };
  const backgrounds = (el) => { // list of candidate opaque backgrounds behind el
    let layers = []; let node = el;
    while (node && node.nodeType === 1) {
      const cs = getComputedStyle(node);
      if (/gradient\(/.test(cs.backgroundImage)) {
        const stops = (cs.backgroundImage.match(/rgba?\([^)]+\)/g) || []).map(parse).filter(Boolean);
        if (stops.length) return stops.map((s) => layers.reduceRight((acc, l) => over(l, acc), s.a < 1 ? over(s, { r: 255, g: 255, b: 255, a: 1 }) : s));
      }
      const bg = parse(cs.backgroundColor);
      if (bg && bg.a > 0) { if (bg.a >= 1) return [layers.reduceRight((acc, l) => over(l, acc), bg)]; layers.push(bg); }
      node = node.parentElement;
    }
    return [layers.reduceRight((acc, l) => over(l, acc), { r: 255, g: 255, b: 255, a: 1 })];
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Map();
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const t = n.textContent.trim(); if (!t) continue;
    const el = n.parentElement; if (!el || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(el.tagName)) continue;
    if (!visible(el)) continue;
    const rec = seen.get(el) || { chars: 0, text: '' }; rec.chars += t.length; if (rec.text.length < 40) rec.text += t.slice(0, 40); seen.set(el, rec);
  }
  const sizes = {}; let minC = null; let aaFail = 0; const texts = [];
  for (const [el, rec] of seen) {
    const cs = getComputedStyle(el);
    sizes[cs.fontSize] = (sizes[cs.fontSize] || 0) + rec.chars;
    const fg = parse(cs.color); if (!fg) continue;
    let worst = Infinity;
    for (const bg of backgrounds(el)) { const f = fg.a < 1 ? over(fg, bg) : fg; worst = Math.min(worst, ratio(f, bg)); }
    const px = parseFloat(cs.fontSize); const bold = Number(cs.fontWeight) >= 700;
    const large = px >= 24 || (bold && px >= 18.66);
    if (worst < (large ? 3 : 4.5)) aaFail += 1;
    const desc = el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).join('.') : '');
    texts.push({ desc, text: rec.text, contrast: Math.round(worst * 100) / 100, fontSize: cs.fontSize });
    if (minC === null || worst < minC.contrast) minC = { contrast: Math.round(worst * 100) / 100, desc, text: rec.text, color: cs.color };
  }
  const bySize = Object.entries(sizes).sort((a, b) => b[1] - a[1]);
  const bodyMost = bySize.length ? parseFloat(bySize[0][0]) : null;
  const largest = bySize.length ? Math.max(...bySize.map(([s]) => parseFloat(s))) : null;
  const all = [...document.querySelectorAll('body *')];
  const radii = new Set(); let maxRadiusPx = 0; let gradient = []; let moving = 0; let movingVisible = 0;
  const secs = (v) => v.split(',').map((x) => (x.trim().endsWith('ms') ? parseFloat(x) / 1000 : parseFloat(x))).some((x) => x > 0);
  for (const el of all) {
    const cs = getComputedStyle(el); const vis = visible(el);
    const anim = (secs(cs.transitionDuration) && cs.transitionProperty !== 'none') || (secs(cs.animationDuration) && cs.animationName !== 'none');
    if (anim) { moving += 1; if (vis) movingVisible += 1; }
    if (!vis) continue;
    const corners = [cs.borderTopLeftRadius, cs.borderTopRightRadius, cs.borderBottomRightRadius, cs.borderBottomLeftRadius];
    if (corners.some((c) => c !== '0px')) {
      radii.add(new Set(corners).size === 1 ? corners[0] : corners.join(' '));
      const r = el.getBoundingClientRect(); const half = Math.min(r.width, r.height) / 2;
      for (const c of corners) { const v = c.split(' ')[0]; const px = v.endsWith('%') ? parseFloat(v) / 100 * Math.min(r.width, r.height) : parseFloat(v);
        maxRadiusPx = Math.max(maxRadiusPx, Math.min(px, half)); }
    }
    if (/gradient\(/.test(cs.backgroundImage)) gradient.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : ''));
  }
  let keyframes = 0;
  const walk = (rules) => { for (const r of rules) { if (r.type === 7) keyframes += 1; if (r.cssRules) walk(r.cssRules); } };
  for (const s of document.styleSheets) { try { walk(s.cssRules); } catch (e) { /* cross-origin */ } }
  const buttons = [...document.querySelectorAll('button, [role="button"], input[type="button"], input[type="submit"]')].filter(visible)
    .map((b) => b.getBoundingClientRect());
  return {
    title: document.title,
    fontSizes: bySize.map(([s, c]) => ({ size: s, chars: c })), distinctFontSizes: bySize.length,
    bodyElementFontSize: getComputedStyle(document.body).fontSize, bodyTextFontSize: bodyMost ? bodyMost + 'px' : null,
    largestToBody: bodyMost ? Math.round(largest / bodyMost * 100) / 100 : null,
    distinctRadii: radii.size, radii: [...radii].slice(0, 30), largestRadiusPx: Math.round(maxRadiusPx * 10) / 10,
    gradientElements: gradient.length, gradientExamples: gradient.slice(0, 5),
    movingElements: moving, movingVisibleElements: movingVisible, keyframesRules: keyframes,
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    minContrast: minC, aaFailures: aaFail, textElements: texts.length,
    lowestTexts: texts.sort((a, b) => a.contrast - b.contrast).slice(0, 5),
    buttons: buttons.length,
    smallestButtonWidth: buttons.length ? Math.round(Math.min(...buttons.map((r) => r.width)) * 10) / 10 : null,
    smallestButtonHeight: buttons.length ? Math.round(Math.min(...buttons.map((r) => r.height)) * 10) / 10 : null,
  };
})()`;

// Find about ten squares of the board: the tightest container holding 80-130 cell-like elements.
const PICK = String.raw`(() => {
  const sel = 'button, [role="gridcell"], [data-row], [data-col], [data-r], [data-x], [data-index], [data-cell], td, .cell, [class*="cell"], [class*="square"], [class*="tile"]';
  const vis = (el) => el.checkVisibility && el.checkVisibility() && el.getBoundingClientRect().width > 4;
  let cands = [...document.querySelectorAll(sel)].filter(vis);
  cands = cands.filter((el) => !cands.some((o) => o !== el && el.contains(o)));
  const counts = new Map();
  for (const el of cands) { let a = el.parentElement; for (let d = 0; a && d < 5; d += 1, a = a.parentElement) counts.set(a, (counts.get(a) || 0) + 1); }
  let best = null;
  for (const [a, n] of counts) if (n >= 80 && n <= 130 && (!best || n < best.n)) best = { a, n };
  if (!best) for (const [a, n] of counts) if (!best || n > best.n) best = { a, n };
  if (!best) return { found: 0, points: [] };
  const cells = cands.filter((el) => best.a.contains(el) && !el.disabled);
  if (!cells.length) return { found: 0, container: best.a.tagName.toLowerCase() + (best.a.id ? '#' + best.a.id : ''), picked: 0 };
  const picks = []; const used = new Set();
  for (let k = 0; picks.length < 10 && k < 200; k += 1) { const i = (k * 37 + 11) % cells.length; if (!used.has(i)) { used.add(i); picks.push(cells[i]); } }
  window.__s3cells = picks;
  const board = best.a; window.__s3board = board; return { found: cells.length, container: board.tagName.toLowerCase() + (board.id ? '#' + board.id : '') +
    (typeof board.className === 'string' && board.className ? '.' + board.className.trim().split(/\s+/).join('.') : ''), picked: picks.length,
    before: board.innerHTML.length + ':' + board.innerText };
})()`;

async function main() {
  const out = { page };
  const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--hide-scrollbars', '--remote-debugging-port=0', `--user-data-dir=${path.join(tmpdir, 'chrome-profile')}`,
    'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  out.chromePid = chrome.pid;
  let client;
  try {
    const wsUrl = await new Promise((resolve, reject) => {
      let buf = '';
      const t = setTimeout(() => reject(new Error('chrome timeout')), 15000);
      chrome.stderr.on('data', (d) => {
        buf += d;
        const m = buf.match(/DevTools listening on (ws:\/\/\S+)/);
        if (m) { clearTimeout(t); resolve(m[1]); }
      });
    });
    client = cdpClient(wsUrl);
    const { targetId } = await client.send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await client.send('Target.attachToTarget', { targetId, flatten: true });
    const send = (m, p) => client.send(m, p, sessionId);
    const errors = { phase: 'load', load: [], clicks: [] };
    const requests = [];
    client.on((msg) => {
      if (msg.sessionId !== sessionId) return;
      if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') {
        errors[errors.phase].push('console.error: ' + msg.params.args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 200));
      } else if (msg.method === 'Runtime.exceptionThrown') {
        const d = msg.params.exceptionDetails;
        errors[errors.phase].push('exception: ' + ((d.exception && d.exception.description) || d.text).split('\n')[0].slice(0, 200));
      } else if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') {
        errors[errors.phase].push('log: ' + msg.params.entry.text.slice(0, 200));
      } else if (msg.method === 'Network.requestWillBeSent') {
        const u = msg.params.request.url; if (!/^(file|data|blob|about):/.test(u) && !(ownOrigin && u.startsWith(ownOrigin))) requests.push(u.slice(0, 200));
      }
    });
    const evalJs = async (expr) => {
      const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(`eval: ${r.exceptionDetails.text} ${(r.exceptionDetails.exception || {}).description || ''}`.slice(0, 300));
      return r.result.value;
    };
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Log.enable');
    await send('Network.enable');
    const url = /^https?:\/\//.test(page) ? page : pathToFileURL(page).href;
    const load = async (width, height, scheme) => {
      await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
      await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: scheme }] });
      await send('Page.navigate', { url });
      await sleep(1500);
    };
    const shot = async (suffix) => {
      const { data } = await send('Page.captureScreenshot', { format: 'png' });
      const file = shotPrefix.endsWith('/') ? `${shotPrefix}${suffix}.png` : `${shotPrefix}-${suffix}.png`;
      fs.writeFileSync(file, Buffer.from(data, 'base64'));
      return file;
    };
    out.shots = {};
    await load(1280, 800, 'light');
    out.wideLight = await evalJs(MEASURE);
    out.shots.wideLight = await shot('wide-light');
    await load(1280, 800, 'dark');
    out.wideDark = await evalJs(MEASURE);
    out.shots.wideDark = await shot('wide-dark');
    await load(375, 812, 'light');
    out.narrowLight = await evalJs(MEASURE);
    out.shots.narrowLight = await shot('narrow-light');
    // Fresh light load for the click run; console errors are counted on this load and during the clicks.
    errors.load = [];
    await load(1280, 800, 'light');
    const loadErrors = errors.load.slice();
    errors.phase = 'clicks';
    const pick = await evalJs(PICK);
    out.board = { found: pick.found, container: pick.container, picked: pick.picked };
    let clicked = 0;
    for (let i = 0; i < (pick.picked || 0); i += 1) {
      const r = await evalJs(`(() => { const el = window.__s3cells[${i}]; if (!el || !el.isConnected) return null;
        el.scrollIntoView({ block: 'center', inline: 'center' }); const b = el.getBoundingClientRect();
        return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
      if (!r) continue;
      for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased']) {
        await send('Input.dispatchMouseEvent', { type, x: r.x, y: r.y, button: 'left', clickCount: 1 });
      }
      clicked += 1;
      await sleep(350);
    }
    await sleep(900);
    await evalJs('window.scrollTo(0, 0)');
    out.board.clicked = clicked;
    out.board.changed = pick.found ? await evalJs(`(() => { const b = window.__s3board;
      return b ? (b.innerHTML.length + ':' + b.innerText) !== ${JSON.stringify(pick.before)} : null; })()`) : null;
    out.afterPlayLight = await evalJs(MEASURE);
    out.shots.wideLightPlayed = await shot('wide-light-played');
    out.consoleErrors = { load: loadErrors.length, clicks: errors.clicks.length,
      examples: loadErrors.slice(0, 3).concat(errors.clicks.slice(0, 3)) };
    out.externalRequests = requests;
    out.board.textAfter = (await evalJs('document.body.innerText')).replace(/\s+/g, ' ').slice(0, 300);
  } catch (err) {
    out.error = String(err && err.message ? err.message : err);
  } finally {
    if (client) client.close();
    chrome.kill('SIGKILL');
  }
  console.log(JSON.stringify(out));
}

main();
