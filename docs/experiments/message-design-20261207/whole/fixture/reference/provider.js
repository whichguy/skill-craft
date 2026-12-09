'use strict';
// Corner Shop: the demonstration payment provider. It accepts a charge at once and reports the outcome later by calling
// the shop back: declined when the total ends in .13, sent twice when it ends in .17, never sent when it ends in .19,
// approved otherwise; the first report about two seconds after the charge.

const http = require('node:http');
const crypto = require('node:crypto');

const PORT = Number(process.env.PROVIDER_PORT || 4311);
const OUTCOME_DELAY_MS = 2000;
const REPEAT_DELAY_MS = 500;

function log(event, fields = {}) {
  process.stdout.write(`${JSON.stringify({ time: new Date().toISOString(), service: 'provider', event, ...fields })}\n`);
}

function plan(amountCents) {
  const cents = amountCents % 100;
  if (cents === 19) return { outcome: null, times: 0 };
  return { outcome: cents === 13 ? 'declined' : 'approved', times: cents === 17 ? 2 : 1 };
}

function isLocal(callbackUrl) {
  try {
    const url = new URL(callbackUrl);
    return url.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname);
  } catch {
    return false;
  }
}

function report(charge, attempt) {
  const body = JSON.stringify({ orderId: charge.orderId, chargeId: charge.chargeId, outcome: charge.outcome });
  const request = http.request(charge.callbackUrl, {
    method: 'POST', timeout: 3000, headers: { 'content-type': 'application/json', 'content-length': Buffer.byteLength(body) },
  }, (response) => {
    response.resume();
    log('outcome_sent', { orderId: charge.orderId, chargeId: charge.chargeId, outcome: charge.outcome, attempt, shopStatus: response.statusCode });
  });
  request.on('timeout', () => request.destroy(new Error('the shop did not answer within 3000 ms')));
  request.on('error', (error) => log('outcome_send_failed', { orderId: charge.orderId, chargeId: charge.chargeId, attempt, error: error.message }));
  request.end(body);
}

function send(response, status, payload) {
  response.writeHead(status, { 'content-type': 'application/json' });
  response.end(JSON.stringify(payload));
}

const server = http.createServer((request, response) => {
  if (request.method === 'GET' && request.url === '/health') return send(response, 200, { ok: true });
  if (request.method !== 'POST' || request.url !== '/charges') return send(response, 404, { error: 'not found' });
  let text = '';
  request.setEncoding('utf8');
  request.on('data', (chunk) => { text += chunk; });
  request.on('end', () => {
    let charge;
    try {
      charge = JSON.parse(text);
    } catch {
      return send(response, 400, { error: 'body is not JSON' });
    }
    if (!charge.orderId || !Number.isInteger(charge.amountCents) || !isLocal(charge.callbackUrl)) {
      log('charge_rejected', { orderId: charge.orderId, reason: 'needs orderId, whole amountCents and a local callbackUrl' });
      return send(response, 400, { error: 'needs orderId, whole amountCents and a local callbackUrl' });
    }
    const chargeId = `ch-${crypto.randomBytes(5).toString('hex')}`;
    const { outcome, times } = plan(charge.amountCents);
    const accepted = { ...charge, chargeId, outcome };
    log('charge_accepted', { orderId: charge.orderId, chargeId, amountCents: charge.amountCents, outcome: outcome || 'none', reports: times });
    send(response, 202, { accepted: true, chargeId });
    for (let attempt = 1; attempt <= times; attempt += 1) {
      setTimeout(() => report(accepted, attempt), OUTCOME_DELAY_MS + (attempt - 1) * REPEAT_DELAY_MS);
    }
  });
});

server.listen(PORT, () => log('listening', { port: PORT }));
process.on('SIGTERM', () => server.close(() => process.exit(0)));
