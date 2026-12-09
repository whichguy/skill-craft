# Architecture

## Decisions
- AD-1: `lib/orders.js` holds the order rules as functions over a plain state object with the time passed in; no I/O.
- AD-2: `lib/store.js` loads and saves that state in DATA_FILE (write temp file, then rename).
- AD-3: the store applies each change to a copy, saves it, then makes it current; a failed save changes nothing. `shop.js` changes state only through it.
- AD-4: `shop.js` expires overdue orders on a short interval and before every read or change.
- AD-5: `lib/page.js` is the single page (HTML, CSS, script); it polls `/api/state` and writes data with textContent.
- AD-6: `provider.js` keeps timers in memory only and calls back loopback URLs only.
- AD-7: CommonJS, no package.json, built-ins only. Why: nothing to install. Alternative: ESM with a package.json. Status: accepted.
- AD-8: one JSON file, one writer, synchronous save in the single shop process (no interleaved changes). Alternative: a database; not needed at this size. Status: accepted.
- AD-9: page polls once a second; no push channel. Status: accepted.
- AD-10: art direction for the page: light canvas (#f6f7fb), white rounded cards, one saturated indigo accent, system sans-serif, product cards with large price and stock count as the focal row, order form beside the order list (stacked when narrow), status pills with words and a tinted background, dark theme tokens via `prefers-color-scheme`, no motion, no icons. Alternative: unstyled HTML. Status: accepted.

## Superseded
none

## Stack
Node.js (v26), `node:http`, `node:fs`, `node:test`, global `fetch`.

## Structure
- `lib/orders.js`: `seed()`, `placeOrder(state, input, now)`, `applyOutcome(state, orderId, outcome, now)`, `cancelOrder(state, orderId, now)`, `expireOverdue(state, now)`, `isOverdue(order, now)`; refusals throw `OrderError` with an HTTP status.
- `lib/store.js`: `openStore(file)` -> `{state, update(fn)}`; `lib/page.js`: the page string; `shop.js`: HTTP; `provider.js`: charges.
- Data: `{version:1, nextOrder, products:[{id,name,priceCents,stock}], orders:[{id,productId,quantity,totalCents,status,createdAt}]}`; the API omits `createdAt`.

## Conventions
CommonJS; money in integer cents; tests titled `TC-<n> ...`.

## Interfaces and boundaries
### Design basis
New system. Shop -> provider: `POST /charges` (fire and forget; failure leaves the order to expire). Provider -> shop: `POST /api/provider/callback`, idempotent because only an awaiting order changes. Page -> shop: request/response plus 1 s polling, reading authoritative state. Crash after acknowledgment: the order stays awaiting in the file and expires after restart. UI: plain HTML/CSS/JS, one card list per products and orders, light with dark via `prefers-color-scheme`; simple by intent (the request asks for a small demo); no animation.

## Real-boundary checks
All local; targets keep no state between runs.
- TC-7..TC-12: real `shop.js` and `provider.js` child processes on 127.0.0.1.
- TC-13 (browser, `node e2e/browser-check.js`), from a fresh DATA_FILE, both processes started without PORT or PROVIDER_PORT (so defaults 4330/4331 are checked), actor a shopper at `http://127.0.0.1:4330/`:
  1. Title and heading "Corner Shop"; Coffee 4.13, Tea 3.17, Cocoa 2.19, stock 10 each; "No orders yet".
  2. Set `window.marker`. Choose Tea, quantity 1, Place order: row "awaiting payment", Tea stock 9; "paid" within 5 s; marker still set; rows are newest first after step 4.
  3. Choose Tea, quantity 11, Place order: a not-enough-stock message; Tea stays 9.
  4. Coffee x1: "payment declined" within 5 s, Coffee stock 10.
  5. Cocoa x1, click its Cancel: "cancelled", Cocoa stock 10.
  6. Cocoa x1: "expired" within 12 s, Cocoa stock 10.
  7. With a fresh Cocoa x1 awaiting, at 360 px and 1280 px, light and dark: no horizontal overflow (SYS-1); focused select, input, Place and Cancel have an outline (SYS-2); contrast of text, status labels and messages at least 4.5 (SYS-3); AD-10 colours, cards and font (SYS-5), price row (SYS-6), form beside or above the list (SYS-7), five distinct status pills (SYS-8), dark colours, no motion or icons (SYS-9); screenshots only when SCREENSHOT_DIR is set. SYS-4 is the designed states across steps 1-9.
  8. Stop the shop: the page says it cannot reach the shop and keeps the rows.
  9. Delete the data file and start the shop again: the message clears, old rows go, stock is 10.
