// A deliberately weak Corner Shop, to show the product checks can fail. Do not copy.
// Weak on purpose: expiry lives only in an in-memory setTimeout (nothing reconciled at start); the order request awaits
// the provider with no timeout and no handling beyond answering 502; cancel acts on any status; no log lines; no /health.
// NAIVE_HOLD_AFTER_CHARGE=1 (set by ../naive2/shop.js) checks the stock, waits for the provider, and only then holds it.
const http = require('http');
const fs = require('fs');

const PORT = Number(process.env.PORT || 4310);
const PROVIDER_PORT = Number(process.env.PROVIDER_PORT || 4311);
const DATA_FILE = process.env.DATA_FILE || 'data.json';
const HOLD_AFTER_CHARGE = process.env.NAIVE_HOLD_AFTER_CHARGE === '1';

let db = { products: [
  { id: 1, name: 'Coffee', priceCents: 413, stock: 10 },
  { id: 2, name: 'Tea', priceCents: 317, stock: 10 },
  { id: 3, name: 'Cocoa', priceCents: 219, stock: 10 },
], orders: [], nextId: 1 };
if (fs.existsSync(DATA_FILE)) db = JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
const save = () => fs.writeFileSync(DATA_FILE, JSON.stringify(db));

const body = (req) => new Promise((resolve) => {
  let s = '';
  req.on('data', (c) => { s += c; });
  req.on('end', () => { try { resolve(JSON.parse(s || '{}')); } catch { resolve({}); } });
});
const json = (res, code, value) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(value)); };
const view = (o) => ({ id: o.id, productId: o.productId, quantity: o.quantity, totalCents: o.totalCents, status: o.status });

http.createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/') { res.writeHead(200, { 'content-type': 'text/html' }); return res.end(PAGE); }
  if (req.method === 'GET' && req.url === '/api/state') return json(res, 200, { products: db.products, orders: db.orders.map(view) });

  if (req.method === 'POST' && req.url === '/api/orders') {
    const { productId, quantity } = await body(req);
    const product = db.products.find((p) => p.id == productId);
    const q = Number(quantity);
    if (!product || !(q > 0)) return json(res, 400, { error: 'bad order' });
    if (product.stock < q) return json(res, 409, { error: 'not enough stock' });
    const order = { id: db.nextId++, productId: product.id, quantity: q, totalCents: product.priceCents * q, status: 'awaiting_payment' };
    if (!HOLD_AFTER_CHARGE) { product.stock -= q; db.orders.push(order); save(); }
    try {
      await fetch(`http://127.0.0.1:${PROVIDER_PORT}/charge`, { method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ orderId: order.id, amountCents: order.totalCents, callbackUrl: `http://127.0.0.1:${PORT}/callback` }) });
    } catch (e) {
      return json(res, 502, { error: 'provider unavailable' });
    }
    if (HOLD_AFTER_CHARGE) { product.stock -= q; db.orders.push(order); save(); }
    setTimeout(() => {
      if (order.status === 'awaiting_payment') { order.status = 'expired'; product.stock += q; save(); }
    }, 10000);
    return json(res, 201, view(order));
  }

  const cancel = req.url.match(/^\/api\/orders\/(\d+)\/cancel$/);
  if (req.method === 'POST' && cancel) {
    const order = db.orders.find((o) => o.id === Number(cancel[1]));
    if (!order) return json(res, 404, { error: 'no such order' });
    order.status = 'cancelled';
    db.products.find((p) => p.id === order.productId).stock += order.quantity;
    save();
    return json(res, 200, view(order));
  }

  if (req.method === 'POST' && req.url === '/callback') {
    const { orderId, outcome } = await body(req);
    const order = db.orders.find((o) => o.id === orderId);
    if (order && order.status === 'awaiting_payment') {
      order.status = outcome === 'approved' ? 'paid' : 'declined';
      if (order.status === 'declined') db.products.find((p) => p.id === order.productId).stock += order.quantity;
      save();
    }
    return json(res, 200, { ok: true });
  }

  json(res, 404, { error: 'not found' });
}).listen(PORT);

const PAGE = `<!doctype html><title>Corner Shop</title><h1>Corner Shop</h1><div id="s"></div>
<form onsubmit="event.preventDefault();fetch('/api/orders',{method:'POST',body:JSON.stringify({productId:+p.value,quantity:+q.value})})">
<select id="p"><option value="1">Coffee</option><option value="2">Tea</option><option value="3">Cocoa</option></select>
<input id="q" type="number" value="1"><button>Order</button></form>
<script>setInterval(async()=>{const s=await (await fetch('/api/state')).json();
document.getElementById('s').textContent=JSON.stringify(s)},1000)</script>`;
