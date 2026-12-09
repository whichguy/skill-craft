'use strict';
// Corner Shop: the shop server. State lives in DATA_FILE, written atomically before any reply that depends on it.

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const rules = require('./orders');

const PORT = Number(process.env.PORT || 4310);
const PROVIDER_PORT = Number(process.env.PROVIDER_PORT || 4311);
const DATA_FILE = process.env.DATA_FILE || path.join(__dirname, 'data.json');
const CHARGE_TIMEOUT_MS = 3000;

function log(event, fields = {}) {
  process.stdout.write(`${JSON.stringify({ time: new Date().toISOString(), service: 'shop', event, ...fields })}\n`);
}

function load() {
  try {
    return JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') return rules.seed();
    throw error;
  }
}

function save() {
  const temporary = `${DATA_FILE}.${process.pid}.tmp`;
  const fd = fs.openSync(temporary, 'w');
  try {
    fs.writeSync(fd, JSON.stringify(state));
    fs.fsyncSync(fd);
  } finally {
    fs.closeSync(fd);
  }
  fs.renameSync(temporary, DATA_FILE);
}

const state = load();

function sweep() {
  const expired = rules.expireDue(state, Date.now());
  if (expired.length === 0) return;
  save();
  for (const order of expired) log('order_expired', { orderId: order.id, productId: order.productId, quantity: order.quantity });
}

function requestCharge(order) {
  const body = JSON.stringify({
    orderId: order.id,
    amountCents: order.totalCents,
    callbackUrl: `http://127.0.0.1:${PORT}/api/payments/callback`,
  });
  const request = http.request(
    { host: '127.0.0.1', port: PROVIDER_PORT, path: '/charges', method: 'POST', timeout: CHARGE_TIMEOUT_MS,
      headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) } },
    (response) => {
      response.resume();
      if (response.statusCode >= 200 && response.statusCode < 300) {
        log('charge_requested', { orderId: order.id, amountCents: order.totalCents, providerStatus: response.statusCode });
      } else {
        log('charge_request_failed', { orderId: order.id, error: `provider answered ${response.statusCode}`, note: 'the order expires unless an outcome arrives' });
      }
    },
  );
  request.on('timeout', () => request.destroy(new Error(`no answer within ${CHARGE_TIMEOUT_MS} ms`)));
  request.on('error', (error) => {
    log('charge_request_failed', { orderId: order.id, error: error.message, note: 'the order expires unless an outcome arrives' });
  });
  request.end(body);
}

function send(response, status, payload, type = 'application/json') {
  const text = type === 'application/json' ? JSON.stringify(payload) : payload;
  response.writeHead(status, { 'content-type': type });
  response.end(text);
}

function readJson(request) {
  return new Promise((resolve, reject) => {
    let text = '';
    request.setEncoding('utf8');
    request.on('data', (chunk) => {
      text += chunk;
      if (text.length > 65536) reject(new Error('body too large'));
    });
    request.on('end', () => {
      try {
        resolve(text ? JSON.parse(text) : {});
      } catch {
        reject(new Error('body is not JSON'));
      }
    });
    request.on('error', reject);
  });
}

async function handle(request, response) {
  const url = new URL(request.url, 'http://shop');
  if (request.method === 'GET' && url.pathname === '/') return send(response, 200, PAGE, 'text/html; charset=utf-8');
  if (request.method === 'GET' && url.pathname === '/health') return send(response, 200, { ok: true });
  if (request.method === 'GET' && url.pathname === '/api/state') return send(response, 200, rules.publicState(state));

  if (request.method === 'POST' && url.pathname === '/api/orders') {
    const body = await readJson(request);
    const placed = rules.placeOrder(state, body.productId, Number(body.quantity), Date.now());
    if (placed.error) {
      log('order_refused', { productId: body.productId, quantity: body.quantity, error: placed.error });
      return send(response, placed.code, { error: placed.error });
    }
    save();
    log('order_placed', { orderId: placed.order.id, productId: placed.order.productId, quantity: placed.order.quantity, totalCents: placed.order.totalCents });
    send(response, 201, rules.publicOrder(placed.order));
    return requestCharge(placed.order);
  }

  const cancel = url.pathname.match(/^\/api\/orders\/([^/]+)\/cancel$/);
  if (request.method === 'POST' && cancel) {
    const orderId = decodeURIComponent(cancel[1]);
    const result = rules.cancelOrder(state, orderId);
    if (!result.order) return send(response, 404, { error: result.reason });
    if (!result.changed) {
      log('cancel_refused', { orderId, reason: result.reason });
      return send(response, 409, { error: result.reason, order: rules.publicOrder(result.order) });
    }
    save();
    log('order_cancelled', { orderId });
    return send(response, 200, rules.publicOrder(result.order));
  }

  if (request.method === 'POST' && url.pathname === '/api/payments/callback') {
    const body = await readJson(request);
    const result = rules.applyOutcome(state, body.orderId, body.outcome);
    if (result.changed) save();
    log('payment_outcome', { orderId: body.orderId, outcome: body.outcome, changed: result.changed, reason: result.reason });
    return send(response, result.order ? 200 : 404, { changed: result.changed, reason: result.reason });
  }

  return send(response, 404, { error: 'not found' });
}

const server = http.createServer((request, response) => {
  handle(request, response).catch((error) => {
    log('request_failed', { method: request.method, path: request.url, error: error.message });
    if (!response.headersSent) send(response, 400, { error: error.message });
  });
});

sweep(); // reconcile: orders whose deadline passed while the shop was down expire before anything is served
setInterval(sweep, 250);
server.listen(PORT, () => log('listening', { port: PORT, providerPort: PROVIDER_PORT, dataFile: DATA_FILE }));
process.on('SIGTERM', () => server.close(() => process.exit(0)));

const PAGE = `<!doctype html>
<html><head><meta charset="utf-8"><title>Corner Shop</title>
<style>body{font-family:system-ui,sans-serif;max-width:40rem;margin:2rem auto}td,th{padding:.2rem .6rem;text-align:left}</style>
</head><body>
<h1>Corner Shop</h1>
<table><thead><tr><th>Product</th><th>Price</th><th>In stock</th></tr></thead><tbody id="products"></tbody></table>
<form id="order"><label>Product <select id="product"></select></label>
<label>Quantity <input id="quantity" type="number" min="1" value="1"></label> <button>Place order</button></form>
<p id="message" role="status"></p>
<h2>Orders</h2><ul id="orders"></ul>
<script>
const LABELS = {awaiting_payment:'awaiting payment', paid:'paid', declined:'payment declined', expired:'expired', cancelled:'cancelled'};
const money = (cents) => (cents / 100).toFixed(2);
async function refresh() {
  const state = await (await fetch('/api/state')).json();
  const names = Object.fromEntries(state.products.map((p) => [p.id, p.name]));
  document.getElementById('products').innerHTML = state.products.map((p) =>
    '<tr><td>' + p.name + '</td><td>' + money(p.priceCents) + '</td><td>' + p.stock + '</td></tr>').join('');
  const select = document.getElementById('product');
  if (!select.options.length) select.innerHTML = state.products.map((p) => '<option value="' + p.id + '">' + p.name + '</option>').join('');
  document.getElementById('orders').innerHTML = state.orders.slice().reverse().map((o) =>
    '<li>' + o.quantity + ' x ' + names[o.productId] + ', ' + money(o.totalCents) + ': <strong>' + LABELS[o.status] + '</strong>' +
    (o.status === 'awaiting_payment' ? ' <button data-cancel="' + o.id + '">Cancel</button>' : '') + '</li>').join('');
}
document.getElementById('order').addEventListener('submit', async (event) => {
  event.preventDefault();
  const response = await fetch('/api/orders', {method:'POST', headers:{'content-type':'application/json'},
    body: JSON.stringify({productId: document.getElementById('product').value, quantity: Number(document.getElementById('quantity').value)})});
  const body = await response.json();
  document.getElementById('message').textContent = response.ok ? 'Order placed.' : body.error;
  refresh();
});
document.getElementById('orders').addEventListener('click', async (event) => {
  const id = event.target.dataset.cancel;
  if (!id) return;
  await fetch('/api/orders/' + encodeURIComponent(id) + '/cancel', {method:'POST'});
  refresh();
});
refresh();
setInterval(refresh, 1000);
</script>
</body></html>`;
