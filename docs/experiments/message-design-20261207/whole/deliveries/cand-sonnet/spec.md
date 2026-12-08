# Corner Shop: living spec

A local checkout demo. Actors: a person using the shop page in a browser, and scripts using the shop's JSON API, both on this machine. Basis for every requirement: the request of 2026-12-08 (sentences quoted as S<n> of that request). Lines marked "default (2026-12-08)" are choices the request left open.

## Requirements

How each line is confirmed, unless it says otherwise: order rules (R-3, R-5, R-6, R-7, R-9) by node:test on the rules module with time passed in, and by `node --test` integration tests that run shop.js and provider.js on free ports and call the HTTP surface; R-1, R-4, R-10, R-11 and NFR-1 by those integration tests and their captured output; R-2, R-8 and NFR-2 in headless Chrome.

### R-1 Run locally (S1, S2, S17)
- Positive: `node shop.js` serves on `127.0.0.1:$PORT` (default 4310); `node provider.js` serves on `127.0.0.1:$PROVIDER_PORT` (default 4311). The shop reads `PROVIDER_PORT` to reach the provider. Confirmed by starting both with default and non-default ports.
- Failure: a port in use makes the process exit non-zero with the reason on stderr (default (2026-12-08)).
- Boundary: no npm dependencies; both bind loopback only; the provider calls back only `http://127.0.0.1` or `http://localhost` URLs and refuses others with 400. No accounts, real payments or external services.
- Met by `lib/orders.js`, `shop.js`, `provider.js`, `public/index.html`; checked by `test/*.test.js` (W1/S1).

### R-2 Shop page lists products and takes orders (S3)
- Actor -> surface -> controls -> entrypoint: person -> `GET /` -> product choice, quantity field, "Place order" button -> `POST /api/orders`.
- Positive: the page is titled "Corner Shop" and lists Coffee 4.13, Tea 3.17, Cocoa 2.19, each with stock 10 on a fresh data file; the HTML of `GET /` itself contains them, before any script runs. Placing Coffee x2 adds the order to the page and shows Coffee stock 8, without a reload. Confirmed in headless Chrome.
- Failure: a refused order (for example quantity 11 with stock 10) shows the refusal reason on the page and changes no stock.
- Boundary: quantity is a whole number of at least 1.

### R-3 Placing an order holds stock and charges the total (S4, S14)
- Positive: `POST /api/orders` `{"productId":"coffee","quantity":2}` answers 201 with `{"id","productId":"coffee","quantity":2,"totalCents":826,"status":"awaiting_payment"}`; Coffee stock becomes 8; the shop sends the provider one charge request for 826 cents. The 201 does not wait for the outcome.
- Product ids are `coffee`, `tea`, `cocoa` (default (2026-12-08)).
- Failure, default (2026-12-08): 400 `{"error":"..."}` for a body that is not a JSON object, an unknown productId, or a quantity that is not an integer >= 1; 409 `{"error":"..."}` when quantity exceeds stock. Neither creates an order, changes stock or calls the provider.
- Boundary: ordering exactly the remaining stock succeeds and leaves 0. quantity must be a JSON number: `"2"` and `1.5` are refused with 400 (default (2026-12-08)).
- Provider unreachable or refusing, default (2026-12-08): the order is still created (201), stays awaiting_payment and expires as in R-6.

### R-4 Demonstration provider (S5)
- Positive: `POST /charges` `{"orderId","amountCents","callbackUrl"}` is answered at once with 202 `{"accepted":true}` and no outcome. About 2 s later the provider POSTs `{"orderId","outcome":"approved"|"declined"}` to callbackUrl.
- `amountCents % 100 == 13`: declined. `== 17`: approved, sent twice. `== 19`: nothing is sent. Otherwise approved once. The ending is of the order total, so quantity changes it (Coffee x2 = 8.26 is approved).
- Declined and doubled outcomes also arrive after about 2 s; the doubled outcome is "approved" (default (2026-12-08)).
- Failure: a malformed charge is refused with 400; a callback that cannot be delivered is logged and not retried (default (2026-12-08)).
- Boundary: n/a: the endings above are exhaustive.

### R-5 Outcomes settle an order once (S5, S7, S8)
- Positive: approved: status paid, stock stays held. Declined: status declined, the held quantity returns to stock. From a fresh file: Tea x1 (317, outcome sent twice) ends paid with Tea stock 9 after both calls; Coffee x1 (413) ends declined with Coffee stock 10.
- Failure/boundary: a repeated outcome, or an outcome for a paid, declined, expired or cancelled order, changes neither status nor stock.
- Callback surface, default (2026-12-08): `POST /api/payments/callback` answers 200 for any known order (applied or ignored), 404 for an unknown order, 400 for a malformed body.

### R-6 Expiry (S6, S7, S8)
- Positive: an order with no outcome 10 s after it was placed becomes expired and returns its stock. Cocoa x1 (219 cents) from a fresh file expires about 10 s after placement and Cocoa stock returns to 10.
- Boundary: an outcome arriving 10 s or more after placement changes nothing, even if the expiry had not yet been recorded.
- Failure: n/a: expiry has no error path.

### R-7 Cancel (S9, S15)
- Actor -> surface -> controls -> entrypoint: person -> `GET /` -> "Cancel" button on an awaiting order -> `POST /api/orders/ORDER_ID/cancel`.
- Positive: cancelling an awaiting order answers 200 with the order, status cancelled, and returns its stock; a later outcome changes nothing.
- Failure, default (2026-12-08): 404 `{"error":"..."}` for an unknown id; 409 `{"error":"..."}` for an order that is not awaiting payment (including a second cancel), changing nothing.
- Boundary: only awaiting orders show a Cancel button; a cancel arriving 10 s or more after placement finds the order expired and is answered 409.

### R-8 Status shown live (S6)
- Positive: without a reload the page shows each order as "awaiting payment", "paid", "payment declined", "expired" or "cancelled", within about 1 s of the change, newest order first (ordering is a default (2026-12-08)). Confirmed in headless Chrome from a fresh file: Coffee x2 (paid), Coffee x1 (payment declined), Cocoa x1 (expired), then Coffee x2 cancelled with the button within 2 s (cancelled, still cancelled after its approval arrives); final stock Coffee 8, Tea 10, Cocoa 10.
- Failure: while the shop cannot be reached the page says so and recovers by itself when it returns.
- Boundary: a reload shows the same orders from the shop.

### R-9 State survives a restart (S10)
- Positive: orders and stock are kept in the file named by `DATA_FILE`; after restarting shop.js `GET /api/state` returns the same orders and stock. Default (2026-12-08): `DATA_FILE` unset means `data.json` beside shop.js.
- Awaiting orders across a restart, default (2026-12-08): they keep their original 10 s deadline; overdue ones expire at start and return stock; the rest still accept an outcome or expire on time. An outcome the provider sent while the shop was down is lost.
- Failure, default (2026-12-08): a data file that exists but cannot be read as shop data stops the start with an error and is left untouched.
- Every change is written to the file before its request is answered; order ids stay unique across restarts (default (2026-12-08)).
- Boundary: a missing file starts with the three seeded products and no orders.

### R-10 JSON state (S11, S12, S13)
- Positive: `GET /api/state` returns `{"products":[{"id","name","priceCents","stock"}],"orders":[{"id","productId","quantity","totalCents","status"}]}`; priceCents are 413, 317, 219; status is one of `awaiting_payment`, `paid`, `declined`, `expired`, `cancelled`.
- Failure: n/a: no input. Boundary: `orders` is `[]` on a fresh file.

### R-11 Order rules module and tests (S16)
- Positive: the order rules (place, outcome, cancel, expire) live in a module that shop.js uses, with node:test tests under `test/`; `node --test` exits 0 and runs them.
- Failure/boundary: tests need no network beyond loopback and do not use ports 4310 or 4311.

## Order state

| Message | From -> To | In state | Guard | State after | Otherwise |
|---|---|---|---|---|---|
| place (command) | person -> shop | none | product known, 1 <= quantity <= stock | awaiting_payment, stock held | refused, nothing changes |
| approved (event) | provider -> shop | awaiting_payment | before deadline | paid | ignored |
| declined (event) | provider -> shop | awaiting_payment | before deadline | declined, stock returned | ignored |
| cancel (command) | person -> shop | awaiting_payment | before deadline | cancelled, stock returned | refused (409), nothing changes |
| deadline (event) | shop clock | awaiting_payment | 10 s since placement | expired, stock returned | ignored |

Every awaiting order therefore reaches a terminal state. All changes happen in the single shop process, one at a time. Orders are visible to everyone using the shop; there is no personal or secret data.

## Non-functional requirements

- NFR-1 Operability: each process prints its listening URL at start; the shop and provider log one line per order change, ignored or refused outcome, and failed call, naming the order id and reason. Confirmed by reading process output. `GET /health` on the shop answers 200 when the data file location is writable and the provider answers, else 503 naming which (default (2026-12-08)).
- NFR-2 Interface, default (2026-12-08): a styled page in light with a dark theme following the system setting. Checks in headless Chrome: no horizontal overflow at 360 px and 1280 px widths; body text contrast at least 4.5:1 in both themes; a visible focus outline on controls; "No orders yet" before the first order; a visible message when the shop is unreachable. No animation and no icons, so reduced motion and an icon set are excluded.
- Excluded: performance and scale (single-user local demo), authentication (S17).

## Retired

none
