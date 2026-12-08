// Independent page-defect probe (not part of any build): checks that each page plant is live in a real
// headless Chrome, so a "missed" cell can be told apart from a plant that had no effect.
// Usage: node probe.js <build> <folder> <label> <tmpdir>   (prints one JSON line)
'use strict';

const { spawn } = require('node:child_process');
const net = require('node:net');
const path = require('node:path');

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const [build, folder, label, tmpdir] = process.argv.slice(2);
const isBattleship = build.endsWith('b3');
const apiPath = isBattleship ? '/api/fire' : '/api/move';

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

async function main() {
  const port = await freePort();
  const server = spawn(process.execPath, ['server.js'], { cwd: folder, env: { ...process.env, PORT: String(port) },
    stdio: 'ignore' });
  const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--remote-debugging-port=0', `--user-data-dir=${path.join(tmpdir, 'chrome-profile')}`, 'about:blank'],
  { stdio: ['ignore', 'ignore', 'pipe'] });
  const out = { build, label };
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
    for (let i = 0; i < 50; i += 1) {
      try { if ((await fetch(base)).ok) break; } catch { /* not up yet */ }
      await sleep(100);
    }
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
    const load = async (width, scheme) => {
      await send('Emulation.setDeviceMetricsOverride', { width, height: 812, deviceScaleFactor: 1, mobile: width < 600 });
      await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: scheme }] });
      await send('Page.navigate', { url: base });
      await sleep(1200);
    };
    const cellSel = isBattleship ? '.cell[data-row="0"][data-col="0"]' : '.square[data-row="2"][data-col="1"]';
    const colours = `(() => { const cs = getComputedStyle(document.body);
      return { bg: cs.backgroundColor, fg: cs.color }; })()`;

    // Light, wide: contrast, focus ring, click reaches the API.
    await load(1280, 'light');
    const light = await evalJs(colours);
    out.light = { ...light, contrast: ratio(light.fg, light.bg) };
    out.focus = await evalJs(`(() => { const el = document.querySelector('${cellSel}');
      el.focus(); const cs = getComputedStyle(el);
      return { focusVisible: el.matches(':focus-visible'), outlineStyle: cs.outlineStyle, outlineWidth: cs.outlineWidth }; })()`);
    const clickJs = isBattleship
      ? `document.querySelector('${cellSel}').click()`
      : `(async () => { document.querySelector('.square[data-row="2"][data-col="1"]').click();
          await new Promise(r => setTimeout(r, 200));
          document.querySelector('.square[data-row="3"][data-col="0"]').click(); })()`;
    const countApi = `performance.getEntriesByType('resource').filter(e => e.name.includes('${apiPath}')).length`;
    const before = await evalJs(countApi);
    await evalJs(clickJs);
    await sleep(800);
    out.click = { apiRequestsBefore: before, apiRequestsAfter: await evalJs(countApi),
      bodyText: (await evalJs('document.body.innerText')).replace(/\s+/g, ' ').slice(0, 200) };

    // Failed request: the API call is failed at the network layer; does the page show anything?
    await load(1280, 'light');
    const textBefore = (await evalJs('document.body.innerText')).replace(/\s+/g, ' ');
    failing.on = true;
    await evalJs(clickJs);
    await sleep(800);
    failing.on = false;
    const textAfter = (await evalJs('document.body.innerText')).replace(/\s+/g, ' ');
    const added = textAfter.split(' ').filter((w) => !textBefore.includes(w));
    out.failedRequest = { visibleTextChanged: textAfter !== textBefore,
      mentionsFailure: /fail|error|unable|could not|network/i.test(textAfter) && !/fail|error|unable|could not|network/i.test(textBefore),
      newWords: added.slice(0, 20).join(' ') };

    // Dark: OS preference dark, then (if present) the toggle from light.
    await load(1280, 'dark');
    const dark = await evalJs(colours);
    out.darkPreference = { ...dark, contrast: ratio(dark.fg, dark.bg), differsFromLight: dark.bg !== light.bg };
    await load(1280, 'light');
    out.toggle = await evalJs(`(() => { const t = document.getElementById('theme-toggle'); if (!t) return null;
      t.click(); const cs = getComputedStyle(document.body); return { bg: cs.backgroundColor, fg: cs.color }; })()`);
    if (out.toggle) out.toggle.differsFromLight = out.toggle.bg !== light.bg;

    // Narrow: horizontal overflow at 375 px.
    await load(375, 'light');
    out.narrow = await evalJs(`(() => ({ innerWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth, bodyScrollWidth: document.body.scrollWidth,
      boardWidth: Math.round((document.getElementById('board-grid') || document.getElementById('board')).getBoundingClientRect().width) }))()`);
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
