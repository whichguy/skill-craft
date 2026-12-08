# Corner Shop architecture

## Decisions
- AD-1 `lib/orders.js` holds the order rules as pure functions `(state, input, now) -> {state, ...}`; no I/O, no timers. Why: one testable owner of stock changes (R-9).
- AD-2 `lib/store.js` loads and atomically saves the whole state as JSON; the shop saves the new state before adopting it, so a failed write changes nothing (R-7).
- AD-3 `shop.js` is the only state owner; expiry = a periodic sweep plus a sweep before every read or command, using the persisted `createdAt` (R-6, R-7).
- AD-4 The page (`public/index.html`, inline CSS and script) polls `GET /api/state` every 500 ms and renders with `textContent` (R-5, NFR-3).
- AD-5 `provider.js` is stateless apart from pending timers; the shop passes `callbackUrl` in each charge (R-4).
- AD-6 CommonJS, Node built-ins only (R-1).
- AD-7 Observability: `lib/log.js` writes one JSON line per message or failure to stdout (`event`, `orderId` as correlation ID, `from`, `to`, `outcome`, `reason`); `GET /health` on both processes. Alternative: free-text logs (not greppable by order). Status: accepted.

## Stack
Node 26, CommonJS, built-ins only; one static HTML page.

## Structure
- `shop.js` HTTP, expiry timer, charge calls; `provider.js` HTTP and delayed callbacks.
- `lib/orders.js` rules (exports `seed, place, applyOutcome, cancel, expireDue, TIMEOUT_MS`); `lib/store.js` (`load, save`); `lib/log.js`; `lib/http.js` (JSON body reading and replies, shared by both servers).
- `public/index.html` page. `test/` tests, `test-support/` process helpers, `checks/browser.js`.
- Data (`DATA_FILE`, owner shop.js, one writer): `{version:1, products:[{id,name,priceCents,stock}], orders:[{id,productId,quantity,totalCents,status,createdAt}]}`; `createdAt` epoch ms; `status` in awaiting_payment|paid|declined|expired|cancelled. New schema, no migration; no retention limit.

## Conventions
Integer cents; rules never mutate their input; errors as `{"error": text}`.

## Interfaces and boundaries

### Messages
| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
|---|---|---|---|---|---|---|
| read state | query | page -> shop | poll GET /api/state 500 ms | R-2, R-5 | current products and orders | next poll repairs |
| place order | command | page -> shop | POST /api/orders | R-3 | 201: saved and stock held | repeat makes a second order (button disabled while in flight) |
| cancel | command | page -> shop | POST /api/orders/:id/cancel | R-8 | 200: cancelled and saved | repeat 409 |
| charge | command | shop -> provider | POST /charges, 3 s timeout | R-3, R-4 | 202: accepted only | lost or refused: order expires |
| payment outcome | event | provider -> shop | POST /api/payment-outcome | R-6 | 200 `applied` true/false | repeat or late: applied false; lost: expires |
| health | query | operator -> either | GET /health | NFR-1 | process up; provider reachable | n/a |

Chain place -> charge -> outcome: the provider's work outlasts the reply. Correlation ID: order id. The person sees "Awaiting payment"; end states paid, declined, expired, cancelled; the shop's expiry finishes a stopped chain. A crash after saving the order but before charging also ends in expiry.

### Design basis
New system. State owner shop.js; page holds none beyond form inputs. Deployment: two local processes. Page: plain semantic HTML with the light starting point of GUIDES/platforms/ui.md and a dark scheme; deliberately simple (the request asks for a small demo); list updated in place by order id; no animation. Recovery checks: TC-16, TC-19.

## Real-boundary checks
All run locally; the target is this machine. No remote target.
- Process boundary: `test/e2e.test.js` starts both processes and uses HTTP only.
- TC-30 (`node checks/browser.js`), actor: a person in a browser; entry `GET /`; start: fresh DATA_FILE, both processes up.
  1. Title is "Corner Shop"; three products show stock 20, 15, 10; "No orders yet" is shown.
  2. Choose Honey jar, quantity 2, press "Place order": an order $8.26 "Awaiting payment", honey stock 18; within 4 s "Paid", stock 18, with the same document (a marker set on `window` survives).
  3. Honey quantity 1: "Payment declined" within 4 s, stock back to 18.
  4. Postcard set quantity 1, press "Cancel": "Cancelled", stock 10; the button is gone.
  5. Sourdough loaf quantity 99: the shop's error message is shown on the page (the form does not rely on the browser's own validation), stock 15, no new order.
     Orders are listed newest first (Cancelled, Declined, Paid).
  6. At 360 px and 1280 px wide, no horizontal overflow; screenshots saved in light and dark; text/background contrast of each status is at least 4.5:1; the focused button has a visible outline.
  6b. Postcard set quantity 1 (total $2.19, never resolves): focus its Cancel button and type quantity 3; after 1.5 s the focus, product choice and typed value are unchanged; press Cancel (stock back to 10).
  6c. Postcard set quantity 10 (total $21.90, approved): the product shows "Out of stock".
  7. Stop the shop: the page says it cannot reach the shop and keeps the listed orders.
