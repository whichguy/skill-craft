// The weak Corner Shop's provider: same outcomes as the reference, no log lines, no /health.
const http = require('http');

const PORT = Number(process.env.PROVIDER_PORT || 4311);

const callBack = (url, orderId, outcome) => fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' },
  body: JSON.stringify({ orderId, outcome }) }).catch(() => {});

http.createServer((req, res) => {
  if (req.method !== 'POST' || req.url !== '/charge') { res.writeHead(404); return res.end(); }
  let s = '';
  req.on('data', (c) => { s += c; });
  req.on('end', () => {
    const { orderId, amountCents, callbackUrl } = JSON.parse(s || '{}');
    res.writeHead(202, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ accepted: true }));
    const cents = amountCents % 100;
    if (cents === 19) return;
    const outcome = cents === 13 ? 'declined' : 'approved';
    setTimeout(() => callBack(callbackUrl, orderId, outcome), 2000);
    if (cents === 17) setTimeout(() => callBack(callbackUrl, orderId, outcome), 2500);
  });
}).listen(PORT);
