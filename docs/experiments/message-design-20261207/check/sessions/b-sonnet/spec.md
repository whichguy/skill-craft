# Corner Shop specification

Local checkout demo: a shop (`shop.js`) and a demonstration payment provider (`provider.js`). Basis for every
requirement below unless noted: the request of 2026-12-07 (sentences S1-S12). "Default" marks a choice made on
2026-12-07 that the request does not state.

Money is held in integer cents and shown as `$d.cc`. "Total ends in .13" means `totalCents % 100 == 13`.

## Requirements

### R-1 Running the two processes (S1, S2, S12)
- `node shop.js` serves on `127.0.0.1:$PORT` (default 4310); `node provider.js` on `127.0.0.1:$PROVIDER_PORT` (default 4311). The shop reads `PROVIDER_PORT` to reach the provider. Default: loopback only.
- Node built-ins only: no `package.json` dependencies, no outbound host other than 127.0.0.1.
- Failure: a busy port or invalid port value exits non-zero with a message naming it. Boundary: unset variables use the defaults.
- The page loads no resource from another origin; the provider does not follow a redirect from a callback.
- Confirm: end-to-end tests start both on chosen ports, `GET /` returns 200 with no `http://` or `https://` URL in the page, and a second shop on a busy port exits non-zero naming the port.

### R-2 Shop page and products (S3)
- Actor: a person in a browser -> `GET /` -> page titled "Corner Shop" -> product list, product choice, quantity field, "Place order" button -> `GET /api/state`, `POST /api/orders`.
- Three seeded products (default values): `honey` "Honey jar" $4.13 stock 20; `bread` "Sourdough loaf" $3.17 stock 15; `cards` "Postcard set" $2.19 stock 10. So quantity 1 gives declined / sent-twice / no-outcome, and quantity 2 gives a plain approval for each.
- Failure: if the shop is unreachable the page says so and keeps the last data. Boundary: a product with stock 0 shows "Out of stock".
- Confirm: end-to-end test of `GET /` and `GET /api/state` (three ids, prices and stocks above); browser check, including stopping the shop and seeing the message.

### R-3 Placing an order (S3, S4)
- `POST /api/orders` `{"productId":"honey","quantity":2}` -> 201 `{"order":{...}}`; stock drops by 2 at once; the order is `awaiting_payment` with `totalCents` 826; the shop then asks the provider to charge 826. The reply does not wait for the provider.
- Failure (default): quantity not a positive integer, or above available stock, or unknown product, or a body that is not `application/json` -> 4xx with `{"error":"..."}`; no order, no stock change, no charge.
- Failure (default): provider unreachable or refusing -> the order stays awaiting payment and expires (R-6).
- Boundary: quantity equal to the remaining stock is accepted.
- Confirm: rules tests; end-to-end test.

### R-4 Provider behaviour (S5)
- `POST /charges` `{"orderId","totalCents","callbackUrl"}` -> immediately 202 `{"accepted":true}`, with no outcome in the reply.
- Later it POSTs `{"orderId","outcome":"approved"|"declined"}` to `callbackUrl`, about 2 s after accepting. `.13` -> declined; `.17` -> approved, delivered twice (default: approved); `.19` -> nothing; every other total -> approved once.
- Failure: malformed charge -> 400, no callback. Default: a `callbackUrl` that is not `http://127.0.0.1` or `http://localhost` is refused with 400. Boundary: n/a: the four endings are exclusive.
- Confirm: end-to-end test of the provider against a recording callback server.

### R-5 Order status on the page (S6)
- The page lists every order, newest first (default: no accounts, so every visitor sees all orders), each with product, quantity, total and status: "Awaiting payment", "Paid", "Payment declined", "Expired", or "Cancelled" (R-8). Status and stock update within about 1 s without reloading.
- An update never resets the chosen product, the typed quantity or keyboard focus (including on a Cancel button).
- Failure: n/a: covered by R-2 unreachable state. Boundary: no orders shows "No orders yet".
- Confirm: browser check observing a status change with no navigation.

### R-6 Outcomes, expiry and stock (S6, S7, S8)
- approved -> `paid`, stock stays held. declined -> `declined`, stock returned. No outcome within 10 s of placement -> `expired`, stock returned.
- A repeated outcome, or any outcome for an order that is not awaiting payment, changes nothing (no status or stock change); the callback is answered 200 `{"applied":false}`.
- Boundary: an outcome at or after the 10 s deadline does not apply even if no timer has fired yet; the order is expired.
- Failure: unknown order id -> 404; outcome other than approved/declined -> 400; nothing changes.
- Confirm: rules tests with an injected clock; end-to-end tests for each total ending. A repeat is only visible where stock moves, so the tests apply `declined` twice (stock returns once) and `approved` after expiry (stays `expired`, stock stays returned); for `.17` the end-to-end test also sees the second delivery answered `applied:false` in the logs.

State transitions (resource: one order and its product's stock; owner: shop.js; every change is applied one at a time):

| Message | From -> To | In state | Guard | State after | Otherwise |
|---|---|---|---|---|---|
| place | browser -> shop | none | quantity valid, stock enough | awaiting_payment, stock - q | refused, nothing changes |
| outcome approved | provider -> shop | awaiting_payment | before deadline | paid | ignored (applied:false) |
| outcome declined | provider -> shop | awaiting_payment | before deadline | declined, stock + q | ignored (applied:false) |
| deadline reached | clock -> shop | awaiting_payment | now >= createdAt + 10 s | expired, stock + q | nothing |
| cancel | browser -> shop | awaiting_payment | before deadline | cancelled, stock + q | 409, nothing changes (deadline passed: it is expired) |

### R-7 Persistence across restart (S10)
- Orders and stock are kept in the file named by `DATA_FILE` (default: `data.json` beside `shop.js`), written before the shop replies, by replacing the file atomically.
- After a restart the same orders and stock are shown. An order still awaiting payment keeps its original deadline; one whose deadline passed while the shop was down is expired at startup.
- Failure (default): an existing but unreadable or malformed `DATA_FILE` stops startup with a message and is not overwritten; a failed write refuses the change (500) and leaves state as before. Boundary: a missing file starts from the seed.
- Recovery: delete `DATA_FILE` to reseed.
- Confirm: end-to-end tests: restart with a paid and an awaiting order; restart after the deadline passed; a malformed `DATA_FILE` exits non-zero and is byte-identical afterwards; with its directory made read-only, `POST /api/orders` answers 500 and stock is unchanged.

### R-8 Cancelling (S9)
- Actor: person -> "Cancel" button, shown only on an order awaiting payment -> `POST /api/orders/<id>/cancel` (`application/json`) -> 200, status `cancelled`, stock returned.
- A later outcome changes nothing. Failure: cancelling an order in any other state -> 409; unknown id -> 404. Boundary: see the deadline row in R-6.
- Confirm: rules tests; end-to-end test; browser check of the button.

### R-9 Order rules module and tests (S11)
- The order rules (place, outcome, cancel, expiry, stock) are in one module that `shop.js` uses, with `node:test` tests under `test/`; `node --test` passes.
- Failure: n/a: a failing test exits non-zero. Boundary: n/a.
- Confirm: `node --test`.

State not listed above (page form fields) is browser-local and needs no lifecycle. No personal or secret data exists.

## Non-functional requirements

### NFR-1 Operability
- Each process prints its listening URL. The shop logs one line per order placed and per status change with the order id, and logs a failed charge request or rejected outcome with the order id and reason; the provider logs each charge and each callback delivery or delivery failure with the order id.
- `GET /health` on each answers 200 `{"ok":true}`; the shop's also reports `"provider":"up"|"down"`.
- Confirm: end-to-end test reads process output and both health endpoints.

### NFR-2 Interface
- Light appearance with a dark theme via `prefers-color-scheme`; consistent spacing and type scale; designed loading, empty and error states; no horizontal overflow at 360 px and 1280 px; visible focus; WCAG AA text contrast; no motion needed; status shown as text, not colour alone. No icons.
- Confirm: headless browser check and screenshots.

### NFR-3 Security (local demo)
- Loopback binding, JSON-only POSTs (rejects cross-site form posts), 10 KB body limit, data rendered as text. Excluded: authentication of callers, including the callback (S12: no accounts).

### Excluded
- Performance and scale bounds: single-user local demo; none requested.
