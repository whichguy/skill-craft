# Environment

## Targets and runtimes
- Observed: Node v26.12.1 at /opt/homebrew/bin/node (`node --version`). Built-ins only; no package manager step (binding: request S1).
- Binding: development, test and consumer boundary are all this machine; servers listen on 127.0.0.1; ports 4310 (shop) and 4311 (provider) (S2).
- Platform guide: none beyond plain Node HTTP; GUIDES/platforms/ui.md applies to the one page.
- Observed: Google Chrome is installed at /Applications/Google Chrome.app; usable headless for a page check without npm packages.

## Commands
Run from the repository root. Lint, format, type check: none configured; `node --check <file>` checks syntax.

Focused (rules and store; under 1 s; prints TC-1..TC-8):

```
node --test test/orders.test.js test/store.test.js
```

Smoke is the focused command. Full suite (includes the process tests; about 15-25 s; needs free loopback ports; prints TC-1..TC-19):

```
node --test
```

Browser check (opt-in, needs Google Chrome; override the binary with `CHROME_BIN`; prints TC-30 steps):

```
node checks/browser.js
```

## Skills
- No repository-local skill exists (empty repository).

## Harnesses and suites
- Runner: `node:test` (built in, Node 26). It runs every `.js` file under `test/` (probed), so shared helpers live in `test-support/`, not `test/`.
- Unit `test/orders.test.js` (lib/orders.js, injected clock): TC-1 place R-3; TC-2 refused quantities R-3; TC-3 approved/declined R-6; TC-4 declined twice and approved after expiry R-6,R-8; TC-5 deadline boundary 9999/10000 ms R-6; TC-6 cancel R-8; TC-7 expire-due returns stock once R-6.
- Component `test/store.test.js` (lib/store.js, temp directory): TC-8 missing file seeds, round trip, malformed file throws and stays byte-identical R-7.
- E2E `test/e2e.test.js` (real shop.js and provider.js processes, free ports, temp DATA_FILE, killed by their own child handle): TC-10 page and state, and a connection to the machine's non-loopback IPv4 is refused (fails, not skips, if none exists) R-1,R-2,NFR-3; TC-11 honey x2 paid, stock 18; TC-12 honey x1 declined, stock 20; TC-13 bread x1 paid once, second delivery `applied:false`; TC-14 cards x1 still awaiting at 8 s, expired by 12 s, stock 10, then a posted `approved` changes nothing; TC-15 honey x1 cancelled, then the provider's `declined` (which would move stock) is answered `applied:false`, stock 20 R-8; TC-16 restart keeps paid and awaiting orders, expires an overdue one R-7; TC-17 HTTP refusals 400/404/409/415 R-3,R-6,R-8; TC-18 provider contract: 202 `{"accepted":true}` before any callback, callback 1.5-4 s later, `.17` twice, `.19` none within 4 s, bad charge and non-loopback callbackUrl 400 R-4; TC-19 busy port, malformed data file, read-only data directory, provider down R-1,R-3,R-7. NFR-1 log lines and NFR-3 (415, 413) are asserted inside TC-13, TC-17.
- Page: `checks/browser.js` (headless Chrome over the DevTools protocol with Node's global WebSocket; no packages). It is the component harness for the page script and the consumer check TC-30. Route probed: title read, click, changed text observed (run/scratch/probe-chrome-interact.txt). Own temporary profile and processes, closed by handle.
- Expected-failure control: each test file fails before its module exists.
- Coverage tool: `node --test --experimental-test-coverage` (informational).
- TC-31 (release verification, manual command): with no PORT, PROVIDER_PORT or DATA_FILE set, `node provider.js` and `node shop.js` answer on 4311 and 4310 (R-1 defaults).
- All checks are due at the work item's test stage and again at release verification; owner: this run. Revalidate on a Node major or Chrome change.

## ID convention
- Test titles start `TC-<n> `, e.g. the runner prints `✔ TC-1 placing an order holds stock`.

## Access and accounts
- No accounts, credentials or external services (binding, S12).

## Platform facts
- Observed: the repository started empty (one empty baseline commit); no conventions to preserve.
- Observability in place: none found (checked: repository is empty).

## Release and promotion
- Observed: no CI, remote or deploy step. Delivery is the workspace return into the original local checkout.
