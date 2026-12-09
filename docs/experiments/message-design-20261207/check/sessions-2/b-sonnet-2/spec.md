# Corner Shop: specification

A local checkout demo. Two Node.js processes on one machine: the shop (`shop.js`) and a demonstration payment
provider (`provider.js`). Basis of every requirement below: the request of 2026-12-07. "Default 2026-12-07" marks a
choice the request did not make.

Actor for all page behaviour: a person in a browser at `http://127.0.0.1:4310/`.

## Requirements

### R-1 Run locally with no dependencies
`node shop.js` serves on `PORT` (4310); `node provider.js` serves on `PROVIDER_PORT` (4311). Node built-ins only.
Both listen on 127.0.0.1 only (default 2026-12-07). The shop finds the provider through the same `PROVIDER_PORT`.
- Accept: with no env vars both answer on 4310/4311; with `PORT`, `PROVIDER_PORT` set they use those. No
  `package.json` dependencies, no `node_modules`. A port already in use ends the process with a message naming it.
  Confirm: live run, `lsof -nP -iTCP:<port> -sTCP:LISTEN` shows `127.0.0.1`, source inspection.

### R-2 Products and ordering page
`GET /` shows the title "Corner Shop", three seeded products with price and stock, and a form: product, quantity,
Place order. Seed (default 2026-12-07): Coffee $4.00, Tea $3.13, Cocoa $2.17, stock 10 each. Money is integer cents.
The page lists all orders, newest first (default 2026-12-07). Page -> `POST /orders {productId, quantity}`.
- Accept: fresh data file shows the three products at stock 10 and "no orders yet". Quantity must be a whole number of
  at least 1 and at most the stock; zero, negative, fraction or text is refused (400), more than stock is refused
  (409), unknown product is refused (400); a refusal shows a message on the page and changes no stock and creates no
  order (default 2026-12-07). Confirm: `node --test`, HTTP and browser checks.

### R-3 Placing an order holds stock and requests a charge
A valid order immediately reduces the product's stock by the quantity, is saved as `awaiting payment`, and the shop
sends the provider `POST /charges {orderId, amountCents, callbackUrl}` with `amountCents` = price x quantity.
If the provider cannot be reached the order stays `awaiting payment` and expires under R-5 (default 2026-12-07).
  Success answers `201` with the order.
- Accept: fresh data file, Tea x2 -> `201`, Tea stock 8, total $6.26, status awaiting payment, and the provider's log
  line shows amount 626 for that order id. Confirm: `node --test`, live.

### R-4 Demonstration provider
`POST /charges` is answered at once with `202 {"accepted": true}` and no outcome. About 2 s later it calls
`callbackUrl` with `{orderId, outcome}`. It calls only loopback URLs (default 2026-12-07).
Rule on `amountCents % 100`: 13 -> `declined` once; 17 -> `approved` twice (default 2026-12-07: "the same outcome" is
the approval); 19 -> nothing; otherwise `approved` once.
- Accept: Coffee x1 (400) approved; Tea x1 (313) declined; Cocoa x1 (217) approved twice; Cocoa x7 (1519) no call.
  The second `.17` delivery follows the first at once. A malformed charge request, or a `callbackUrl` that is not
  `http://127.0.0.1` or `http://localhost`, is refused with 400 and nothing is sent. Confirm: `node --test`, live.

### R-5 Order lifecycle and stock
Statuses shown: awaiting payment, paid, payment declined, expired, cancelled. An order expires when no outcome has
been applied 10 s after it was placed; an outcome arriving at or after that moment finds it expired. Paid keeps the
stock; declined, expired and cancelled return it exactly once.

| Message | From -> To | In state | Guard | State after | Otherwise |
| --- | --- | --- | --- | --- | --- |
| outcome approved | provider -> shop | awaiting payment | before deadline | paid, stock kept | ignored, nothing changes (`200 {"applied": false}`) |
| outcome declined | provider -> shop | awaiting payment | before deadline | payment declined, stock returned | ignored, as above |
| deadline reached | shop clock -> shop | awaiting payment | now >= placed + 10 s | expired, stock returned | nothing changes |
| cancel | person -> shop (`POST /orders/:id/cancel`) | awaiting payment | before deadline | cancelled, stock returned | refused 409 with the current status, nothing changes |

An outcome or cancel for an unknown order is refused (404); an outcome other than approved/declined is refused (400).
- Accept: each row and each Otherwise asserts status and stock, including a second delivery, an outcome after expiry
  and after cancel, and a clock at placed + 9999 ms (still awaiting) and + 10000 ms (expired). Live: Coffee x1 paid;
  Tea x1 declined; Cocoa x1 paid with the second delivery logged as ignored; Cocoa x7 expired; Coffee x1 cancelled
  within 2 s stays cancelled when the approval arrives. Confirm: `node --test`; live run.

### R-6 Live status and cancel on the page
The page reads `GET /api/state` (`{products, orders}`) repeatedly; each order's status and the stock update without
reload within about 1 s of changing. Each awaiting order has a Cancel
button (`POST /orders/:id/cancel`); settled orders have none.
- Accept: in a browser, a Coffee x1 order goes awaiting payment -> paid with no reload; Cancel on a Cocoa x7 order
  (open for 10 s) turns it cancelled and restores stock; a quantity typed in the form is not reset by an update. When the shop is unreachable the page says so and
  recovers when it returns (default 2026-12-07). Confirm: headless browser check.

### R-7 Persistence
Orders and stock are kept in the file named by `DATA_FILE` (default 2026-12-07 when unset: `shop-data.json` beside
`shop.js`, ignored by git). Every change is saved before it is acknowledged, by temp file and rename. If saving fails
the request is answered 500, stock and orders are unchanged and no charge is requested (default 2026-12-07). A missing file
starts from the seed; an unreadable or malformed file stops startup with a message and is not overwritten
(default 2026-12-07). Deadlines survive restart: an order overdue at start is expired and its stock returned.
- Accept: place orders, stop shop.js, start it on the same `DATA_FILE`: same orders and stock. A Cocoa x7 order
  awaiting across the restart still expires 10 s after placing. A Coffee x1 order whose approval is sent while the
  shop is down (stop within 1 s, start after 3 s) stays awaiting and then expires: the provider does not retry.
  Confirm: `node --test`, live restart.

### R-8 Rules module and tests
The order rules live in a module that `shop.js` uses, covered by `node:test` tests under `test/`.
- Accept: `node --test` exits 0 with tests for every R-5 row; `shop.js` has no second copy of the rules.
  Confirm: run, inspection.

### Out of scope
Accounts, real payments, external services, restocking, multi-product carts, order deletion.

## State
Orders and stock: owned by the single shop process, in memory and `DATA_FILE`; visible to anyone who can open the
local page; changes are applied one at a time; kept until the file is deleted. One shop process per file. Provider
holds only pending timers, lost when it stops (the order then expires). No personal or secret data.

## Non-functional requirements
- NFR-1 Operability: each process prints its address when up, and one line per charge, outcome (applied or ignored and
  why), expiry, cancel and failure, naming the order. A refusal or error answered to a person carries the same `ref`
  as its log line. `GET /health` on the shop reports whether the provider answers and the data file is writable; the
  provider has its own `GET /health` (default 2026-12-07). Confirm: live run output, `curl`.
- NFR-2 Interface: a deliberately styled page (light, with a dark theme following the system), visible focus, AA
  contrast, designed empty and error states, no horizontal overflow at 360 px or 1280 px. Confirm: browser check.
- NFR-3 Local safety: loopback only; request bodies capped at 10 kB; POST requires `Content-Type: application/json`
  (415 otherwise); page inserts data as text. Confirm: HTTP checks, inspection.
- Performance, scale, authentication: excluded (single-person local demo).
