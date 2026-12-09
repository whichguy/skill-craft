# Environment

## Targets and runtimes

- Local only: development, test and delivery are this machine; no deploy target (binding: request S2, S17).
- Node v26.12.1 (observed: `node --version`), built-in `http`, `fetch`, `node:test`; no npm dependencies, no `package.json` needed (binding: request S1).
- Platform guide: none (plain Node).
- Ports 4310 (shop) and 4311 (provider) had no listener at discovery (observed: `lsof`). Tests use other ports.

- Readiness (2026-12-08): `node --test` prints named results and a summary on this machine; Chrome headless driven over DevTools. Nothing to install. `.gitignore` must list `data.json` (default DATA_FILE) when the shop is built.

## Commands

- Run from the repository root. No linter, formatter or type checker is configured. Node timing tests wait for real 2 s and 10 s delays.

Focused and smoke (rules only, under 1 s):

```sh
node --test test/orders.test.js
```

Full (rules, provider, servers; about 40 s; TC-12, TC-13 and ST-1 not included):

```sh
node --test
```

Browser (needs Chrome; about 30 s; TC-12, TC-13):

```sh
CORNER_SHOP_BROWSER=1 node --test test/page.test.js
```

Every case except the opt-in ones, with names:

```sh
node --test --test-reporter=spec
```

The cases of W1 without the browser:

```sh
node --test --test-reporter=spec test/orders.test.js test/provider.test.js test/server.test.js
```

Page cases with names (TC-12, TC-13):

```sh
CORNER_SHOP_BROWSER=1 node --test --test-reporter=spec test/page.test.js
```

System case ST-1, default ports 4310 and 4311 must be free:

```sh
CORNER_SHOP_DEFAULT_PORTS=1 node --test --test-reporter=spec test/system.test.js
```

Contract comments present and no package.json:

```sh
grep -q 'Contract:' lib/orders.js && grep -q 'Contract:' shop.js && grep -q 'Contract:' provider.js && test ! -e package.json
```

Roll back a return, with `main` checked out and nothing committed since (`BEFORE` is `main` before the return):

```sh
git reset --keep BEFORE
```

Roll back with later commits on top, keeping them (`RETURNED` is the last returned commit):

```sh
git revert --no-edit BEFORE..RETURNED
```

## Platform facts

- Greenfield: the repository held only an empty baseline commit; no conventions or reusable code (observed: `git ls-files`).
- Observability: JSON lines on each process's stdout/stderr, read in the terminals running `node shop.js` and `node provider.js`, not kept elsewhere; find one order by its id (`orderId`). Health: `curl http://127.0.0.1:4310/health` (503 names the failing part). Recovery: restart the process; the shop reloads DATA_FILE. A data file it cannot read stops the start and is left untouched: restore or move that file.
- Browser: Google Chrome at `<application path>` (observed); no Playwright or agent-browser. Headless Chrome over its DevTools protocol with Node's built-in `WebSocket` can check the page (proposal).

## Release and promotion

- Delivery is the ShipLoop workspace return into the source checkout; no remote, CI or deploy (observed: no remotes, empty repository).
- Steps: run the full, browser and ST-1 commands; return the work into `main` of the source checkout (local, authorized by the build request); rerun them on a clean copy of the returned files. No push, deploy, migration or configuration change.
- Stop if a command fails or the checkout has changes of its own.
- Rollback: see ## Commands. `data.json` is untracked and stays until deleted.
- A person starts it with `node provider.js` and `node shop.js`, then opens http://127.0.0.1:4310.

## Access and accounts

- None needed (binding: request S17).

## Skills

- No repository skill: no README or AGENTS.md exists.

## Harnesses and suites

Checks TC-1..TC-13 passed on 2026-12-08 (W1). Runner: `node:test` (built in). No coverage tool. Baseline: no tests existed.

| ID | Requirement | Layer | File | Case |
|---|---|---|---|---|
| TC-1 | R-3 | unit | test/orders.test.js | Coffee x2: total 826, awaiting_payment, stock 8; exact remaining stock leaves 0 |
| TC-2 | R-3 | unit | test/orders.test.js | unknown product, quantity 0, -1, 1.5, "2" refused as invalid; 11 of 10 refused as short stock; state unchanged |
| TC-3 | R-5 | unit | test/orders.test.js | approved keeps stock; declined returns it; second and opposite outcomes change nothing |
| TC-4 | R-6 | unit | test/orders.test.js | not expired at placement+9999 ms; expired at +10000 ms with stock back; outcome at +10000 ms before expiry ran changes nothing |
| TC-5 | R-7 | unit | test/orders.test.js | cancel returns stock once; second cancel, cancel of paid, unknown id refused; later outcome ignored; cancel at +10000 ms refused, order expired |
| TC-6 | R-9 | unit | test/orders.test.js | saved state loads back equal and a new order gets a new id; non-shop data is rejected |
| TC-7 | R-3 R-5 R-10 | e2e | test/server.test.js | seeded state (413/317/219, 10 each, orders []); POST 201 body; 400/409; Coffee x2 paid, Coffee x1 declined, Tea x1 paid with Tea 9 after both calls; callback 200/404/400; final Coffee 8 |
| TC-8 | R-6 R-7 | e2e | test/server.test.js | Cocoa x1 still awaiting at 8 s, expired by 12 s, Cocoa 10; Coffee x2 cancel 200, stays cancelled after 3 s, the provider's approval logged as ignored; cancel again 409, unknown 404 |
| TC-9 | R-4 | component | test/provider.test.js | 202 {"accepted":true} before any callback; stand-in shop receives: 413 declined once, 317 approved twice, 219 nothing in 3 s, 826 approved once, each no earlier than 1.8 s; non-loopback callbackUrl and malformed charge 400 |
| TC-10 | R-9 | e2e | test/server.test.js | restart keeps paid order and stock; awaiting order restarted within 10 s stays awaiting then expires; restarted after deadline is expired at once; corrupt DATA_FILE exits non-zero, file unchanged; an awaiting order carried over a restart accepts a posted approved outcome; SIGKILL right after a 201 still leaves the order in the file |
| TC-11 | R-1 NFR-1 R-3 | e2e | test/server.test.js | busy port exits non-zero naming it; listening line and per-order log lines with order id; provider down: 201 and a logged charge failure; a stand-in provider receives exactly one `POST /charges` with the order's id, amountCents 826 and a loopback callbackUrl, and none for a refused order; `GET /` HTML contains the three products with stock; `/health` 503 with the provider down and 200 with it up; a cross-origin POST is 403 and a 20 KB body 413 |
| TC-12 | R-2 R-7 R-8 NFR-2 | e2e (browser) | test/page.test.js | see architecture.md ## Real-boundary checks |
| TC-13 | NFR-2 | e2e (browser) | test/page.test.js | step 8 of the same walk: widths, contrast, focus outline, empty message |
| ST-1 | R-1 | system | test/system.test.js | both processes on default ports 4310 and 4311: health 200, page titled, Coffee x2 paid (opt-in) |

- Facility `test/helpers.js` (`sandbox(t)`: temporary DATA_FILE, free ports, start/stop of the real processes, `standIn` recording mock of the other side); owner: this repository; revalidate when a start-up log line or environment variable changes.
- R-11 is proven by the full command exiting 0 and listing TC-1..TC-11.
- Fixtures and isolation: each test uses its own temporary DATA_FILE and free ports (never 4310/4311) and stops its own child processes.
- Browser route: headless Chrome at `<application path>` driven over DevTools with Node's built-in WebSocket; probed 2026-12-08 (title read, click, changed text observed). Opt-in with `CORNER_SHOP_BROWSER=1`; otherwise TC-12 and TC-13 are not registered. `CHROME_BIN` overrides the path. Revalidate if Chrome or Node changes.
- Default ports (R-1): ST-1 in `test/system.test.js`, opt-in.

## ID convention

Test names start `TC-<n> `, optionally `TC-<n> (a)`. Printed as: `✔ TC-1 placing an order holds stock`.
