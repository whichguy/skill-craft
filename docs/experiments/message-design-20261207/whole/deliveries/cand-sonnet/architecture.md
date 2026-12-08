# Architecture

## Decisions

- AD-1 (2026-12-08): `lib/orders.js` holds the order rules as functions over a plain state object with the time passed in; no I/O, no timers. shop.js owns HTTP, the data file and timers. Reason: request S16 and testable expiry.
- AD-2 (2026-12-08): state is one JSON file, written whole to a temporary file and renamed over DATA_FILE, synchronously, before replying. Single process, so changes are serialized.
- AD-3 (2026-12-08): the page is one static HTML file (`public/index.html`) with inline style and script that polls `GET /api/state` every second.
- AD-4 (2026-12-08): observability floor. Both processes write one JSON line per message handled and per failure to stdout/stderr through `lib/log.js`: `{time,event,orderId,from,to,outcome,reason,ms}`. The order id is the correlation id from placement through charge, outcome and settlement. `GET /health` on the shop checks the data file's directory is writable and the provider answers its own `GET /health` (200, else 503). No collector or dependency. Alternative: free-text logs (harder to filter).
- AD-5 (2026-12-08): order ids are random (`crypto.randomBytes`), so a late callback from an earlier data file cannot match a new order. Alternative: counter.
- AD-6 (2026-12-08): changes are applied to a copy of the state, saved, then adopted, so a failed write answers 500 and changes nothing. One 250 ms interval expires due orders; the rules also check the deadline on every outcome and cancel.
- AD-7 (2026-12-08): `GET /` is served with the products, stock and orders already in the HTML (from `public/index.html` placeholders); the script then updates rows by key, so focus, selection and the form survive polling.
- AD-8 (2026-12-08): safeguards for a loopback demo without accounts: bind 127.0.0.1; request bodies over 10 KB refused (413); a POST carrying an `Origin` whose host differs from `Host` is refused (403), which stops other web pages and leaves scripts unaffected (probed 2026-12-08: Node fetch sends no Origin, and sends text/plain by default, so no Content-Type is required); page text set with textContent or escaped; the provider calls only loopback URLs. The callback is unauthenticated: any local process can report an outcome (accepted for a demo; the request has no secrets).

## Stack

Node.js built-ins only; CommonJS `.js` files, no package.json.

## Structure

One environment: this machine, two processes.

- `lib/orders.js`: order rules and state shape (exports `createState, parseState, placeOrder, applyOutcome, cancelOrder, expireDue, EXPIRY_MS`).
- `lib/log.js`: structured log lines.
- `lib/http.js`: JSON replies, bounded body reading, loopback listening and error answers shared by both servers.
- `shop.js`: HTTP, data file, timers, charge calls. `provider.js`: demonstration provider.
- `public/index.html`: page. `test/*.test.js`: tests.
- Data: `DATA_FILE` JSON, owned by shop.js: `{version:1, products:[{id,name,priceCents,stock}], orders:[{id,productId,quantity,totalCents,status,expiresAt}]}`. Money is integer cents. No migration (new). No personal or sensitive data; retained until the file is deleted.

## Conventions

Rules return `{order}` or `{error, message}` and never throw for caller mistakes; time is passed in as epoch milliseconds.

## Interfaces and boundaries

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
|---|---|---|---|---|---|---|
| place order | command | person or script -> shop | request/response | R-3 | 201: order saved and stock held, not paid | repeated: a second order; lost reply: next poll shows the order |
| charge | command | shop -> provider | request/response, sent after the 201 | R-3, R-4 | 202: accepted only, no outcome | not retried; a lost charge ends in expiry |
| outcome | event | provider -> shop | request/response callback | R-5 | 200: received, applied or ignored | repeated or late: ignored; lost: expiry |
| cancel | command | person or script -> shop | request/response | R-7 | 200: cancelled and stock returned | repeated or too late: 409, no change; lost reply: next poll |
| deadline | event | shop clock -> shop | in-process 250 ms interval | R-6 | n/a: in process | already settled: ignored; shop down: applied at start |
| state read | query | page or script -> shop | polling every 1 s | R-8, R-10 | current saved state | lost: the page says unreachable and the next poll recovers |
| health | query | operator -> shop -> provider | request/response | NFR-1 | 200 healthy, 503 names the failing part | repeat freely |

Chain: place order -> charge -> outcome. It is chained because the provider may be unavailable and the outcome outlasts the 201. Correlation id: order id. The person sees "awaiting payment"; end states paid, declined, expired, cancelled; the shop's deadline finishes a chain that stops midway. Quota cost: one local request per open page per second; no cache.

### Design basis

- Baseline: none (new product); delta: everything.
- State is owned by the shop process and its file; clients hold nothing authoritative and read it back by polling.
- Crash after the 201 but before the charge: the order stays awaiting and expires (checked by TC-10, TC-11).
- Deployment fit: two local processes. UI: one plain page, system fonts, CSS variables for light/dark, native form controls, a status badge per order with a text label, no animation (static by choice: the request asks for a small demo), no icons.
- Sources: spec.md, environment.md ## Harnesses and suites.

## Real-boundary checks

All local; target: processes started by the test on this machine. Planned.

- TC-7, TC-8, TC-10, TC-11: real shop.js and provider.js over loopback HTTP.
- TC-12: person at the page in headless Chrome; start: fresh DATA_FILE, both processes running on free ports.
  1. Open `/`: title "Corner Shop"; Coffee 4.13, Tea 3.17, Cocoa 2.19, stock 10 each; "No orders yet".
  2. Choose Coffee, quantity 2, press "Place order": order row "awaiting payment", Coffee stock 8; later "paid".
  3. Coffee x1: later "payment declined". 4. Cocoa x1: later "expired".
  5. Coffee x2, press its "Cancel" button at once: "cancelled", still so 3 s later. Final stock Coffee 8, Tea 10, Cocoa 10; only awaiting rows had a Cancel button; newest first.
  6. Quantity 11: the refusal reason is visible, stock unchanged.
  7. Reload: same four orders.
  8. (TC-13) At widths 360 and 1280, `scrollWidth <= clientWidth`; in light and dark emulation body text contrast >= 4.5; a Tab-focused control has a non-none outline.
  9. Stop shop.js: an unreachable message shows; start it again: message clears.
  The page is never reloaded in steps 2-6.

## Superseded

none
