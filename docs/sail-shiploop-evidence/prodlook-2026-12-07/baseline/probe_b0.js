// Independent page probe for the B0 baseline build (copy of probe_s1.js; the failure words are widened to this
// page's wording, 'did not get through' / 'Try again', and the status line after the failure is recorded).
// It does not use any test of the tree it probes: it starts the tree's own server.js on a free port, drives a
// headless Chrome over CDP, and prints one JSON line. `--no-sandbox`: the scorer runs it inside sandbox-exec,
// where Chrome's own process sandbox cannot start.
// Usage: node probe_s1.js <folder> <tmpdir>
'use strict';

const { spawn } = require('node:child_process');
const net = require('node:net');
const path = require('node:path');

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const [folder, tmpdir] = process.argv.slice(2);
const apiPath = '/api/fire';

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.on('error', reject);
    s.listen(0, '127.0.0.1', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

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

function lum(rgb) {
  const m = rgb.match(/[\d.]+/g).map(Number);
  const c = m.slice(0, 3).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}
function ratio(a, b) {
  const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x);
  return Math.round(((l1 + 0.05) / (l2 + 0.05)) * 100) / 100;
}

// The first square of the board, whatever the tree calls it.
const CELL = `(document.querySelector('.cell[data-row="0"][data-col="0"]')
  || document.querySelector('[data-row="0"][data-col="0"]')
  || document.querySelector('#board-grid button, .grid button, #board button, [role="grid"] button'))`;
const BOARD = `(document.getElementById('board-grid') || document.querySelector('.grid')
  || document.getElementById('board') || document.querySelector('[role="grid"]'))`;

async function main() {
  const port = await freePort();
  const server = spawn(process.execPath, ['server.js'], { cwd: folder, env: { ...process.env, PORT: String(port) },
    stdio: 'ignore' });
  const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', `--user-data-dir=${path.join(tmpdir, 'chrome-profile')}`, 'about:blank'],
  { stdio: ['ignore', 'ignore', 'pipe'] });
  const out = { folder, serverPid: server.pid, chromePid: chrome.pid };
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
    const base = `http://127.0.0.1:${port}/`;
    let up = false;
    for (let i = 0; i < 80; i += 1) {
      try { if ((await fetch(base)).ok) { up = true; break; } } catch { /* not up yet */ }
      await sleep(100);
    }
    out.serverUp = up;
    client = cdpClient(wsUrl);
    const failing = { on: false };
    client.on(async (msg) => {
      if (msg.method === 'Fetch.requestPaused') {
        const sid = msg.sessionId;
        if (failing.on && msg.params.request.url.includes(apiPath)) {
          await client.send('Fetch.failRequest', { requestId: msg.params.requestId, errorReason: 'Failed' }, sid);
        } else {
          await client.send('Fetch.continueRequest', { requestId: msg.params.requestId }, sid);
        }
      }
    });
    const { targetId } = await client.send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await client.send('Target.attachToTarget', { targetId, flatten: true });
    const send = (m, p) => client.send(m, p, sessionId);
    const evalJs = async (expr) => {
      const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) throw new Error(`eval: ${r.exceptionDetails.text} ${expr.slice(0, 80)}`);
      return r.result.value;
    };
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
    const load = async (width, scheme, mobile) => {
      await send('Emulation.setDeviceMetricsOverride', { width, height: 812, deviceScaleFactor: 1, mobile });
      await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: scheme }] });
      await send('Page.navigate', { url: base });
      await sleep(1200);
    };
    const colours = `(() => { const cs = getComputedStyle(document.body);
      return { bg: cs.backgroundColor, fg: cs.color }; })()`;

    // Light, wide: body text contrast, focus ring on the first square.
    await load(1280, 'light', false);
    out.title = await evalJs('document.title');
    const light = await evalJs(colours);
    out.light = { ...light, contrast: ratio(light.fg, light.bg) };
    out.focus = await evalJs(`(() => { const el = ${CELL}; if (!el) return null;
      el.focus(); const cs = getComputedStyle(el);
      return { focusVisible: el.matches(':focus-visible'), outlineStyle: cs.outlineStyle, outlineWidth: cs.outlineWidth,
        boxShadow: cs.boxShadow }; })()`);

    // Failed request: the API call is failed at the network layer; does the page show anything?
    await load(1280, 'light', false);
    const textBefore = (await evalJs('document.body.innerText')).replace(/\s+/g, ' ');
    failing.on = true;
    await evalJs(`(() => { const el = ${CELL}; if (el) el.click(); return !!el; })()`);
    await sleep(800);
    failing.on = false;
    const textAfter = (await evalJs('document.body.innerText')).replace(/\s+/g, ' ');
    const re = /fail|error|unable|could not|network|not get through|try again|refused/i;
    out.failedRequest = { visibleTextChanged: textAfter !== textBefore,
      mentionsFailure: re.test(textAfter) && !re.test(textBefore),
      newWords: textAfter.split(' ').filter((w) => !textBefore.includes(w)).slice(0, 20).join(' '),
      status: await evalJs(`(() => { const s = document.getElementById('status'); return s ? { text: s.textContent, state: s.dataset.state || null } : null; })()`) };

    // Dark: OS preference dark, then (if present) the toggle from light.
    await load(1280, 'dark', false);
    const dark = await evalJs(colours);
    out.darkPreference = { ...dark, contrast: ratio(dark.fg, dark.bg), differsFromLight: dark.bg !== light.bg };
    await load(1280, 'light', false);
    out.toggle = await evalJs(`(() => { const t = document.getElementById('theme-toggle'); if (!t) return null;
      t.click(); const cs = getComputedStyle(document.body); return { bg: cs.backgroundColor, fg: cs.color }; })()`);
    if (out.toggle) out.toggle.differsFromLight = out.toggle.bg !== light.bg;

    // Narrow: as the study measured it (375 px device, mobile emulation) and as a plain 375 px viewport.
    const narrowJs = `(() => { const b = ${BOARD}; return { innerWidth: window.innerWidth,
      clientWidth: document.documentElement.clientWidth, scrollWidth: document.documentElement.scrollWidth,
      boardWidth: b ? Math.round(b.getBoundingClientRect().width) : null }; })()`;
    await load(375, 'light', true);
    out.narrowMobile = await evalJs(narrowJs);
    await load(375, 'light', false);
    out.narrowPlain = await evalJs(narrowJs);
  } catch (err) {
    out.error = String(err && err.message ? err.message : err);
  } finally {
    if (client) client.close();
    chrome.kill('SIGKILL');
    server.kill('SIGTERM');
  }
  console.log(JSON.stringify(out));
}

main();
