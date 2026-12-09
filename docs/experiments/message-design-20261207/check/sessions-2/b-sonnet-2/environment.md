# Environment

Observed 2026-12-07 on the empty baseline `e70098e`.

## Targets and runtimes

- Delivery target: local files only; two local processes (`shop.js`, `provider.js`) on loopback. No deployment (binding: request).
- Node v26.12.1 (`node --version`, observed). No npm dependencies (binding: request); no `package.json` needed.
- Platform guide: none.

## Commands

Full suite (all `test/*.test.js`; about 20 s because it runs real expiry; prints TC-1..TC-12; needs free loopback ports):

```sh
node --test
```

Focused and smoke (rules and store only; no sockets; under 1 s; TC-1..TC-7):

```sh
node --test test/orders.test.js test/store.test.js
```

Browser check (opt-in, outside `test/`; needs Google Chrome; about 15 s; prints BC-1..BC-5):

```sh
node checks/browser-check.js
```

Lint, format, type check: none configured (observed).

## Harnesses and suites

All checks below are planned, none passed yet.

- `node:test` (built in, Node 26.12.1; probed in RUN/scratch/probe.txt): unit, component and e2e. Fixtures: a fresh
  temporary directory per test for `DATA_FILE`; free ports from the OS; processes are spawned and killed by the test.
  Rules tests pass the clock as a number, so expiry boundaries need no waiting.
- Headless Chrome over its DevTools protocol using Node's `WebSocket` (no dependency): rendered page checks.
  Probed on a stand-in 2026-12-07: read title, clicked a button, saw the text change (RUN/scratch/cdp-probe.txt).
  Own `--user-data-dir` in a temporary directory.
- Coverage tool: none; coverage is the case list below.

| ID | Layer | Requirements | Case |
| --- | --- | --- | --- |
| TC-1 | unit | R-2, R-3 | place holds stock, total = price x quantity |
| TC-2 | unit | R-2 | 0, -1, 1.5, "2", 11, unknown product refused; state unchanged |
| TC-3 | unit | R-5 | approved -> paid; second delivery ignored |
| TC-4 | unit | R-5 | declined returns stock once |
| TC-5 | unit | R-5 | awaiting at +9999 ms, expired at +10000 ms; late outcome and cancel change nothing; expiry leaves a paid order alone |
| TC-6 | unit | R-5 | cancel returns stock once; later outcome ignored; cancel settled / unknown refused; outcome for an unknown order or with another value refused |
| TC-7 | unit | R-7 | save/load round trip; missing file seeds; malformed file throws and is untouched |
| TC-8 | component | R-4 | a local receiver sees: 400 one approval, 313 one decline, 217 two approvals, 1519 nothing in 3 s; 202 `{"accepted":true}` before any call; non-loopback or malformed charge 400 with no call |
| TC-9 | component | R-2, R-3, R-7, NFR-3 | GET / lists products; POST 201/400/409/415/413; callback 200 applied false, 404, 400; cancel 409; provider unreachable -> 201, still awaiting, a log line naming the order, `/health` reports the provider down; save failure (data directory made read-only) -> 500, state and file unchanged, no charge |
| TC-10 | e2e | R-3, R-4, R-5, NFR-1 | both processes: paid, declined, duplicate ignored, cancelled-then-approved, expired; log lines |
| TC-11 | e2e | R-7 | restart keeps orders and stock; Cocoa x7 expires after restart; approval sent while down is lost |
| TC-12 | e2e | R-1 | both processes: busy port exits non-zero with a message naming it; `lsof -nP -iTCP:<port> -sTCP:LISTEN` shows 127.0.0.1 |
| BC-1..5 | e2e | R-6, NFR-2 | see architecture.md Real-boundary checks |

Expected-failure control: each TC must fail before its module exists (module not found / connection refused).

## Platform facts

- Empty repository: no code, conventions, instructions or skills to reuse (`ls -A` shows only `.git`).
- Observability in place: none found (checked: repository is empty).
- Code style (proposal): CommonJS, Node built-ins only.
- Reading it: each process writes one JSON line per message and failure to stdout; health with
  `curl http://127.0.0.1:4310/health` and `curl http://127.0.0.1:4311/health`.

## Access and accounts

- None needed. No credentials, accounts or external services (binding: request).
- Browser for page checks: `/Applications/Google Chrome.app` (headless, driven over its DevTools protocol; observed present).

## Release and promotion

- Release is the ShipLoop workspace return to the source directory. No CI, remote or publication (observed: no remote, empty history).

## Skills

- No repository-local skill; no fit.

## ID convention

Test titles start with the ID and a colon, e.g. the runner prints `✔ TC-5: expiry at the deadline`. The browser
check prints `PASS BC-1: ...`.
