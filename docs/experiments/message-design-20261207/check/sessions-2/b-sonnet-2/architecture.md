# Architecture

## Stack
Node.js 26 built-ins (`node:http`, `node:fs`, `node:crypto`, `fetch`, `node:test`). CommonJS, no `package.json`.

## Structure

| File | Owns | Imports |
| --- | --- | --- |
| `shop.js` | shop HTTP routes, expiry timer, charge call | lib/* |
| `provider.js` | provider HTTP, outcome rule, delayed callbacks | lib/http, lib/log |
| `lib/orders.js` | seed products and every order and stock rule (pure) | nothing |
| `lib/store.js` | state file load, validate, atomic save | lib/orders |
| `lib/page.js` | HTML, CSS and browser script of `GET /` | lib/orders (labels) |
| `lib/http.js` | JSON body reading and limits, replies, loopback listen | node:http |
| `lib/log.js` | the one place that writes log records | nothing |

Data (`DATA_FILE`, JSON, `version: 1`): `products[{id,name,priceCents,stock}]`,
`orders[{id,productId,quantity,totalCents,status,createdAt,expiresAt}]`; status is `awaiting_payment`, `paid`,
`declined`, `expired` or `cancelled`. Order ids are random hex. No migration: new product.

## Conventions
Money in integer cents; time as epoch milliseconds passed into rules.

## Interfaces and boundaries

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| place order | command | page -> shop | `POST /orders` request/response | R-2, R-3 | 201: stock held and order saved, not paid | repeat makes a second order (button disabled while pending); lost reply: order appears on the next poll |
| charge request | command | shop -> provider | `POST /charges`, sent after the 201 | R-3, R-4 | 202: accepted only, no outcome | not retried; the order expires |
| outcome approved / declined | event | provider -> shop | `POST /payment-callback` | R-4, R-5 | 200 `{applied}`: recorded or ignored | repeated, late or after cancel: `applied: false`, no change; lost: expires; not retried |
| cancel | command | page -> shop | `POST /orders/:id/cancel` | R-5, R-6 | 200: cancelled, stock returned | repeat or late: 409 with current status |
| read state | query | page -> shop | `GET /api/state`, polled every 1 s | R-6 | current products and orders | next poll repairs it |
| deadline reached | event | shop clock -> shop | in-process timer every 250 ms, also applied before any change | R-5, R-7 | none | overdue orders are expired at startup |
| health | query | operator -> shop, shop -> provider | `GET /health` | NFR-1 | provider answers, data file writable | no effect on state |

Place order -> charge -> outcome is a chain (the provider may be unavailable and answers later). Correlation ID: the
order id, in the charge, the callback, every log line and on the page. While it runs the person sees "awaiting
payment"; end states paid, declined, expired, cancelled; the shop's expiry timer finishes a chain that stops midway,
including a crash after the 201 and before the charge was sent.

### Design basis
New product, no baseline. State: one writer, one JSON file, polling; nothing cached. Local processes only, so no
quotas, auth or push. No setup-dependent external boundary (the provider is part of the product). UI: one
standalone page, deliberately simple: product cards with stock, one order form, an order list with status chips and
Cancel; light theme with dark via `prefers-color-scheme`; system font; the only motion is a short highlight on a
changed status, off under `prefers-reduced-motion`.

## Decisions

- AD-1: `lib/orders.js` holds every order and stock rule as pure functions over a plain state object with the time
  passed in; no I/O. `shop.js` owns HTTP, timers and the provider call (R-8).
- AD-2: `lib/store.js` loads and saves the state file (temp file and rename). A change is applied to a copy, saved,
  then made current, so a failed save changes nothing (R-7). The save is synchronous (`writeFileSync`, `renameSync`).
- AD-3: one shop process; each change is applied synchronously in one event-loop turn, including its save, so callback, cancel
  and expiry cannot interleave. An awaited save would break this.
- AD-4: the page is server-rendered HTML for products plus a small inline script that polls `GET /api/state`.
- AD-5: observability floor through `lib/log.js`: one JSON line per message and failure (`at`, `msg`, `ref` = order id
  or request ref, state before and after, outcome, reason, ms) to stdout; `GET /health` on both processes. No logging
  library: the request forbids dependencies.

## Real-boundary checks

All local, on loopback; nothing remote.

- TC-10..TC-12: real `node shop.js` and `node provider.js` processes over HTTP.
- Browser (`checks/browser-check.js`): actor a person; entry `GET /` of a freshly started shop and provider with an
  empty `DATA_FILE`, headless Chrome.
  1. BC-1: title "Corner Shop"; Coffee, Tea, Cocoa each show stock 10; "No orders yet".
  2. BC-2: select Coffee, quantity 1, Place order: row "awaiting payment" with Cancel; within 4 s "paid", no Cancel,
     stock 9, and a marker set on `window` before ordering still exists (no reload).
  3. BC-3: select Cocoa, quantity 7, Place order, type 3 in quantity, press Cancel: "cancelled", Cocoa stock 10, quantity
     field still 3.
  4. BC-4: set quantity 99, Place order: the shop's error message is shown (the form does not block
     submission itself), no new row. Then stop the shop: unreachable notice;
     restart it: notice clears.
  5. BC-5: at widths 360 and 1280 no horizontal overflow, in light and dark colour schemes; computed contrast of body,
     muted, button and status text against their backgrounds is at least 4.5:1; the focused button has a visible
     outline; screenshots saved for visual review.
