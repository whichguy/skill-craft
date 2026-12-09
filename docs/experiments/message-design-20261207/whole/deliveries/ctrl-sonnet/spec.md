# Corner Shop

A local checkout demo: a shop (`shop.js`) and a demonstration payment provider (`provider.js`). Node built-ins only.
Basis for every entry: the owner's request of 2026-12-08; "(default 2026-12-08)" marks a choice the request left open.

## Requirements

### R-1 Run both processes locally
Actor: operator -> shell -> `node provider.js`, `node shop.js`.
- Shop listens on `PORT` (default 4330), provider on `PROVIDER_PORT` (default 4331); the shop calls the provider at that port. No npm dependencies, no traffic off the machine.
- Both bind 127.0.0.1 only (default 2026-12-08).
- The page loads no asset from another host.
- Confirm: end-to-end test starts both with chosen ports; there is no `package.json` dependency list; the page source names no external URL.

### R-2 Shop page
Actor: person -> `GET /` -> product list, order form (product select, quantity number, "Place order" button) -> `POST /api/orders`.
- Title "Corner Shop"; Coffee 4.13, Tea 3.17, Cocoa 2.19, each seeded with stock 10, current stock shown.
- A refused order (bad quantity, not enough stock) shows the reason on the page (default 2026-12-08).
- Confirm: headless browser reads names, prices and stock; ordering Coffee x1 adds a row and shows Coffee stock 9 until the outcome arrives about 2 s later; ordering Tea x11 shows a not-enough-stock message and Tea stays 10.

### R-3 Place an order
Actor: person or script -> `POST /api/orders` `{"productId":"coffee","quantity":1}` -> 201 with `{id, productId, quantity, totalCents, status:"awaiting_payment"}`. Product ids are `coffee`, `tea`, `cocoa` (default 2026-12-08).
- Holds stock at once (coffee 10 -> 9); totalCents = priceCents x quantity; asks the provider to charge the total.
- Failure (default 2026-12-08): non-JSON body, unknown productId, or quantity not a JSON whole number of at least 1 (`0`, `1.5`, `"2"`) -> 400 `{error}`; quantity above current stock -> 409 `{error}`; nothing changes.
- If the provider cannot be reached the order is still accepted and expires per R-5 (default 2026-12-08).
- Confirm: rule tests and HTTP tests, e.g. coffee x2 -> totalCents 826, coffee stock 8; tea x11 -> 409, tea stock 10.

### R-4 Provider behaviour
Actor: shop -> `POST /charges` on the provider `{orderId, amountCents, callbackUrl}` -> 202 `{"accepted":true}` at once; later the provider POSTs `{orderId, outcome}` to the shop's `POST /api/provider/callback`.
- After about 2 s: total ending .13 -> `declined`; .17 -> `approved` sent twice; .19 -> nothing; any other -> `approved` once.
- Example: coffee x1 = 413 declined; tea x1 = 317 approved twice; cocoa x1 = 219 silent; coffee x2 = 826 approved once. The rule reads the total, not the product: coffee x9 = 3717 is approved twice and tea x7 = 2219 is silent.
- Failure (default 2026-12-08): the provider refuses a malformed charge or a non-loopback callbackUrl with 400.
- Confirm: provider test records callbacks to a local stub: 202 body exactly `{"accepted":true}`; no callback before 1.5 s; by 4 s the counts are 413: one declined, 317: two approved, 219: none, 826: one approved.
- The provider also refuses a request carrying an `Origin` header with 403 and a body over 10 KB with 413 (W1/S1).

### R-5 Outcomes and expiry
- `approved` on an awaiting order -> `paid`, stock stays held. `declined` -> `declined`, stock returned.
- No outcome within 10 s of placing -> `expired`, stock returned. An outcome arriving at or after the 10 s deadline counts as late.
- Any outcome for an order that is not awaiting (duplicate, late, cancelled) or unknown changes nothing; the callback answers 200.
- Confirm: rule tests with an injected clock (awaiting at 9 999 ms, expired at 10 000 ms); end-to-end test: coffee x1 -> declined, coffee stock 10; tea x1 -> paid after both callbacks, tea stock 9; cocoa x1 -> still awaiting at 9 s, expired by 11.5 s, cocoa stock 10.

### R-6 Cancel
Actor: person -> "Cancel" button on an awaiting order, or script -> `POST /api/orders/ORDER_ID/cancel`.
- Awaiting order -> `cancelled`, stock returned once, 200 with the order (default 2026-12-08). A later outcome changes nothing.
- Failure (default 2026-12-08): order not awaiting -> 409 `{error}`; unknown id -> 404 `{error}`.
- Confirm: rule and HTTP tests (cancel coffee x2 at once, wait past 3 s: still cancelled, stock 10; second cancel 409); browser clicks Cancel on a Cocoa x1 order.

### R-7 Status without reload
Actor: person -> page -> order list that refreshes itself about every second.
- Shows "awaiting payment", "paid", "payment declined", "expired", "cancelled"; stock numbers refresh too.
- The page lists every order, newest first, to anyone who opens it (default 2026-12-08).
- Confirm: headless browser sets a marker on `window`, places Tea x1, sees "paid" within 5 s and the marker still set (no reload).

### R-8 JSON state
Actor: script -> `GET /api/state` -> `{products:[{id,name,priceCents,stock}], orders:[{id,productId,quantity,totalCents,status}]}`; status is one of `awaiting_payment`, `paid`, `declined`, `expired`, `cancelled`.
- Confirm: end-to-end test asserts the exact keys and values.

### R-9 Survive restart
- Orders and stock are kept in the file named by `DATA_FILE`, saved before the shop answers the change. Unset: `data/shop.json` beside shop.js (default 2026-12-08).
- After a restart, an awaiting order keeps its original 10 s deadline; one already past it is `expired` and its stock returned (default 2026-12-08).
- An unreadable or damaged data file stops the shop with a message instead of reseeding (default 2026-12-08).
- If the file cannot be written, the request answers 500 and nothing changes (default 2026-12-08).
- The provider does not retry: an outcome sent while the shop is down is lost and the order expires (default 2026-12-08).
- Confirm: end-to-end test places coffee x2 and cocoa x1, cancels the coffee order, restarts the shop on the same file and reads the same orders and stock; cocoa is expired about 10 s after it was placed. Rule or store tests cover load past the deadline, a damaged file and a failed write.

### R-10 Tested rule module
- The order rules live in a module the shop uses, with `node:test` tests under `test/` that pass with `node --test`.
- Met by `lib/orders.js`; tests in `test/orders.test.js`, `test/store.test.js`, `test/e2e.test.js` (W1/S1).
- Confirm: `node --test` exit 0.

## Non-functional requirements

### NFR-1 Designed interface
Light theme with a dark theme following the system setting; one spacing and type scale. Defaults of 2026-12-08.
- At 360 px and 1280 px wide the document has no horizontal overflow (`scrollWidth <= clientWidth`).
- Keyboard focus on the select, input and buttons shows an outline (computed `outline-style` not `none`).
- Text and status labels meet 4.5:1 contrast in both themes.
- With no orders the page says "No orders yet"; if the shop cannot be reached it says so and keeps the last data.
- Confirm: headless browser measurements and screenshots.

### NFR-2 Safety
Order data is written to the page as text, never as HTML; request bodies over 10 KB are refused with 413; a POST to the shop carrying an `Origin` header for another site is refused with 403, so a web page elsewhere cannot place, cancel or pay orders (scripts send no Origin; default 2026-12-08). Confirm: code check and HTTP test.

Excluded: performance and scale bounds (single-machine demo); accounts, real payments, external services (request).

## State and data
Owner: shop process; location: DATA_FILE. Invariant: stock + quantities of `awaiting_payment` and `paid` orders = 10 per product. Changes apply one at a time in the single process. Orders are never removed. No personal or secret data. Provider keeps no durable state.

## Retired
none
