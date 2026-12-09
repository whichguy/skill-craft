# Environment

## Targets and runtimes
- Observed: new system; repository held one empty commit at start (`git log`).
- Observed: Node.js v26.12.1 on macOS (`node --version`). Binding requirement: no npm dependencies.
- Binding requirement: local only; `shop.js` (PORT, 4330) and `provider.js` (PROVIDER_PORT, 4331); nothing leaves the machine.
- Platform guide: none (plain Node built-ins).
- Ready: `node --test` needs only Node; the browser check needs Chrome at the path under Access and accounts and free ports 4330/4331.

## Commands
Full suite (binding; every test/ file; about 12 s; needs only Node; uses free ports and temporary data files):

```sh
node --test
```

Focused (rules only, under 1 s, TC-1..TC-6):

```sh
node --test test/orders.test.js test/store.test.js
```

Smoke (HTTP and provider process boundary, TC-7..TC-12):

```sh
node --test test/e2e.test.js
```

Browser check (opt-in; needs Google Chrome and ports 4330/4331; about 50 s; TC-13 and SYS-1..SYS-9; not under test/ so the full suite passes without a browser):

```sh
node e2e/browser-check.js
```

Syntax check (no linter configured):

```sh
node --check shop.js && node --check provider.js && node --check lib/orders.js && node --check lib/store.js && node --check lib/page.js && node --check e2e/browser-check.js
```

Documentation check (TC-14: contract comments and run commands present):

```sh
test "$(grep -B1 -E '^function (placeOrder|applyOutcome|cancelOrder)\(' lib/orders.js | grep -c -E '^(//| \*/)')" = 3 && grep -q 'node provider.js' README.md && grep -q 'node shop.js' README.md && echo 'TC-14 PASSED' || { echo 'TC-14 FAILED'; exit 1; }
```

## ID convention
Test names start with the ID as its own word, e.g. `✔ TC-1 placing an order holds stock`.

## Harnesses and suites
TC-1..TC-13 passed on 2026-12-08 (W1/S1). Hand-written checks print `PASSED` or `FAILED` beside their ID. Fixtures: seeded state per test; temporary DATA_FILE removed after; child processes stopped by handle.

| ID | Layer | Covers | Check |
|----|-------|--------|-------|
| TC-1 | unit | R-3 | totals, stock hold, 400/409 refusals leave state unchanged (tea x11) |
| TC-2 | unit | R-5 | approved/declined; duplicate and unknown outcomes change nothing |
| TC-3 | unit | R-5 | awaiting at 9999 ms, expired at 10000 ms; outcome at the deadline is late |
| TC-4 | unit | R-6, R-5 | cancel returns stock once; later outcome ignored; second cancel 409; unknown 404 |
| TC-5 | component | R-9 | save/load round trip; overdue order expired on load; damaged file throws |
| TC-6 | component | R-9 | a failed write throws and the store's current state is unchanged |
| TC-7 | e2e | R-4 | provider: 202 body, no callback before 1.5 s, counts for 413/317/219/826, 400 for non-loopback callback |
| TC-8 | e2e | R-1, R-8 | both processes on chosen ports; /api/state exact keys, seed values; page names no external URL and no innerHTML (NFR-2); a non-loopback local address refuses the connection (skipped if the machine has none) |
| TC-9 | e2e | R-3, R-5 | coffee declined, tea paid, cocoa awaiting at 9 s and expired by 11.5 s; stock |
| TC-10 | e2e | R-3, R-6, NFR-2 | HTTP 400/409/404, 413, 403 for a foreign Origin; cancel then late callback |
| TC-11 | e2e | R-9 | restart on the same DATA_FILE keeps orders and stock; expiry still applies; unwritable data directory -> POST 500, state unchanged; damaged file -> shop exits non-zero and leaves the file |
| TC-12 | e2e | R-3 | provider down: order accepted and still expires |
| TC-13 | browser | R-2, R-6, R-7, NFR-1 | procedure in architecture.md |
| TC-14 | docs | R-10 | the grep command under Commands |
| SYS-1..SYS-9 | system, browser | R-2, R-6, R-7, NFR-1, AD-10 | named sub-cases of `e2e/browser-check.js`; steps in architecture.md |

R-10: `node --test` exit 0.

System plan (integrated candidate, local only, no deployment so nothing runs after release): `node --test` (rules, data file, both real processes), the browser check (real page, real processes; each SYS case has been seen to fail on a broken page), then the syntax and documentation checks. Targets are fresh temporary data files; each run stops the processes it started.

Browser route: headless Google Chrome over the DevTools protocol using Node's global WebSocket (`e2e/browser-check.js`).
Revalidate if Chrome moves. No sign-in.

## Platform facts
- New repository: no house style or reusable code. Proposal: CommonJS, built-ins `node:http`, `node:fs`, `node:test`.

## Release and promotion
- Observed: no remote, CI or deploy. Delivery is the workspace return to the work directory's `main`.
- Release: check the candidate with the commands above, return it to `main` (ShipLoop `workspace plan-return`, `review-return`, `return`), then rerun the full suite and checks on the returned copy. No push, no data migration; a data file the shop did not write stops startup.
- Run it: `node provider.js` and `node shop.js` in two terminals, then http://127.0.0.1:4330/.
- Rollback, `main` checked out and nothing committed since the return: `git reset --keep <commit before the return>`. With later commits (this also undoes what they changed; needs a clean tree): `git restore --source=<commit before the return> --staged --worktree :/ && git commit -m 'Roll back the ShipLoop return'`. To reverse only the returned files: `git diff --binary <commit before the return> <run branch> -- <returned paths> | git apply -R`. Stop both processes first; the `data/` folder is untracked and stays.
- Logs and recovery: both processes log to their own terminal (startup, provider unreachable or refusing, failed saves, failed callbacks); no log file, audit trail, alerting or health check (`GET /api/state` answering is the check). Recover by restarting the process; orders reload from `DATA_FILE`. A rejected data file: fix or move it. The operator is whoever runs the demo.

## Access and accounts
- None required. Google Chrome is installed at `<application path>` for a headless page check.

## Skills
- No repository-local skills.
