# Corner Shop environment

## Targets and runtimes

Node.js v26.12.1 was observed locally. Runtime uses Node built-ins, plain HTML, CSS and browser JavaScript. Both HTTP services bind IPv4 loopback. Tests use isolated local data files and ports.

## Commands

Run `node provider.js` and `node shop.js` in separate terminals. Run `node --test` for verification.

The opt-in browser test uses Node.js 22 or newer and a local Chrome executable. Set `CHROME_BIN` if Chrome is installed outside its macOS application path or the command path.

```sh
node --test scripts/browser-check.cjs
```

## Skills

ShipLoop manages local delivery. The empty baseline contains no repository-specific instructions or skills.

## Harnesses and suites

Node's built-in test runner is the project harness. A browser and HTTP requests cover the two-process behavior.

## ID convention

R-n identifies a requirement and AD-n an architecture decision.

## Access and accounts

No accounts, credentials or external service access. The browser uses the same origin as the shop.

## Platform facts

The empty baseline establishes no coding convention. Use readable CommonJS modules and integer cents. The provider accepts asynchronously and the shop owns its order state.

## Release and promotion

Deliver to the original local checkout by a reviewed fast-forward of main. No remote, CI trigger, hosted deployment or data migration applies. Recheck the original branch and candidate before return. Review the complete returned path list and exclude runtime artifacts. Use the selected Node runtime from the returned checkout.

For this initial clean return, the rollback with main checked out and no subsequent commits is `git reset --keep 65338a4804b4708bdf83c60d2d799602c5de8c4f`. If work follows the return, isolate and reverse only the affected paths while preserving later edits. Keep the state file for forward repair, rerun both suites from a corrected checkout, then restart both processes as needed.

### Clean-copy verification

Run `node --test` and `node --test scripts/browser-check.cjs` against the clean copy of the returned source. Expected results are seven Node cases plus ST-1. The empty base fails to load the order module and provider, and ST-1 detects wrong display currency and an enabled cancel control during its request. Browser and Node fixtures use fresh data and local process cleanup.

### Local diagnostics and recovery

Each process prints its listening URL to its terminal. The shop prints provider connection failures and order expiry write failures to stderr. The provider prints final callback delivery failures to its own stderr. Use the order ID in `GET /api/state` to read the authoritative result. If the provider is unavailable, pending orders can still be cancelled or expire under the original deadline. Restart the shop with the same `DATA_FILE` to recover orders and stock.

### Verification commands

```sh
node --test test/orders.test.js
node --test test/orders.test.js test/http.test.js
node --check orders.js && node --check shop.js && node --check provider.js
node --test
```

The first command checks TC-1 to TC-6 with fake time and isolated files. The full suite includes TC-7 HTTP integration using fresh loopback processes and takes approximately ten seconds for the silence scenario. UI-1 uses installed Chrome headless, independent from the dependency-free default suite.

### Coverage

TC-1 seed and reserve, TC-2 invalid and insufficient orders, TC-3 paid and duplicate, TC-4 decline and cancel, TC-5 deadlines and late outcomes, TC-6 restart. TC-7 checks API/provider wiring and restart. ST-1 (UI-1) checks exact catalog prices and stock, native form constraints and keyboard focus, all payment statuses, a pending cancel control, same-document updates, responsive widths and dark preference. It launches both services and a fresh headless Chrome profile, then closes all three processes and removes its temporary files. The default Node suite runs TC-1 through TC-7 without Chrome. No existing behavior to preserve in the empty baseline.
