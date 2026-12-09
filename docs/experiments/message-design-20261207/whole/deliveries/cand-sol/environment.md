# Environment

## Targets and runtimes

Single local checkout. Node.js v26.12.1 was observed in development. Both processes bind IPv4 loopback. The applicable implementation surfaces are Node HTTP, local filesystem persistence, and browser HTML, CSS and JavaScript.

## Commands

Run `node provider.js` and `node shop.js` in separate terminals. Run `node --test` from the project root.

## Skills

No repository-local skill or prior project instructions were present in the empty baseline.

## Harnesses and suites

`test/orders.test.js` covers domain rules and `test/checkout.test.js` runs the two Node processes using OS-selected loopback ports and a fresh data file. Both run with `node --test`. Run the optional browser check with `node --test scripts/verify-browser.cjs`. It needs Node.js 22 or newer and Chrome. Set `CHROME_BINARY` if Chrome is outside the standard macOS location or is not available as `google-chrome` on PATH. The check starts isolated local processes and a temporary headless Chrome profile. The default suite requires Node alone.

## ID convention

Stable requirements use R-n. Checks refer to these IDs in their evidence.

## Access and accounts

No runtime accounts or external services. The processes use PORT, PROVIDER_PORT and DATA_FILE.

## Platform facts

Built-in modules only. Currency uses integer cents. Observability in place: both processes print their listening address and payment transitions to the launching terminal, keyed by order ID. Read shop readiness at `GET /api/state`. To recover after a shop stop, rerun `node shop.js` with the same `DATA_FILE` and port. Pending orders retain their original deadlines. If the provider stops, restart `node provider.js` on its original port. The shop expires any orders that did not receive an outcome.

## Release and promotion

Return the verified worktree to the original local checkout. The baseline has no Git remote or CI configuration.

Verify a returned checkout with `node --test` and, on a host with Chrome, `node --test scripts/verify-browser.cjs`. Launch the local shop with the two README commands. A release changes source files and leaves the runtime data file outside Git.

For the initial release on `main`, if there are no later commits, `git reset --keep 65338a4804b4708bdf83c60d2d799602c5de8c4f` returns to the empty baseline and refuses to overwrite conflicting local changes. This source rollback does not delete the configured data file.
