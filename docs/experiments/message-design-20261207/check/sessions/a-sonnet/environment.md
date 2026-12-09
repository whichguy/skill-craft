# Environment

## Targets and runtimes
- Local only: one Node HTTP server on the developer's machine; no staging or production (binding: request).
- Node v26.12.1 at `/opt/homebrew/bin/node` (observed). No npm dependencies, no `npm install` (binding: request).
- Browser: Google Chrome in `/Applications` (observed); Node has global `WebSocket` and `fetch`, so Chrome DevTools Protocol needs no package.
- Platform guides: `platforms/ui.md` (browser UI). No framework guide applies.

## Commands
Full suite (unit and server HTTP tests; browser cases print as skipped; seconds; no prerequisites; TC-1..TC-7, TC-14):

```sh
node --test
```

Focused / smoke (state rules only, under 1 s; TC-1..TC-4):

```sh
node --test test/state.test.js
```

Browser cases (opt-in; needs Google Chrome; about 30 s; TC-8..TC-13; set `CHROME_PATH` to override the binary):

```sh
BROWSER_TEST=1 node --test test/browser.test.js
```

Run the app (`PORT` overrides 4300):

```sh
node server.js
```

No linter or formatter is configured; syntax check with `node --check <file>`.

## Skills
- No repository-local skill; the starting repository was empty. No fit.

## Harnesses and suites
All checks are planned until a run records them.

| Check | Layer | File | Requirements | Negative cases / fixtures |
|---|---|---|---|---|
| TC-1 seed and empty state | unit | test/state.test.js | R-2, R-7, R-10 | empty has no messages |
| TC-2 send and blank | unit | test/state.test.js | R-4 | blank and whitespace ignored; multiline kept exactly |
| TC-3 mention to reply | unit | test/state.test.js | R-6 | no mention and `@scribe` make no request; late or repeated reply ignored |
| TC-4 failure and retry | unit | test/state.test.js | R-6 | retry outside failed ignored; stale attempt ignored; no duplicate person message |
| TC-5 pages and assets | component | test/server.test.js | R-1, R-11 | 404, 405, `/server.js`, `/..%2fserver.js` |
| TC-6 agent endpoint and log | component | test/server.test.js | R-5, NFR-2 | whitespace, bad JSON, non-string 400; 413; 405; log line has no message text |
| TC-7 default port | component | test/server.test.js | R-1, NFR-2 | `PORT` unset: URL is `http://127.0.0.1:4300`, or the port-taken message names 4300 |
| TC-8 seeded room | e2e | test/browser.test.js | R-2, R-3 | a sent `<img src=x onerror=1>` stays text; reload restores the seed (R-11) |
| TC-9 composer keys | e2e | test/browser.test.js | R-4 | Shift+Enter sends nothing; whitespace ignored; Enter with `isComposing` sends nothing; send scrolls to newest, a reply does not move a scrolled-up reader |
| TC-10 Scribe status, alert, retry | e2e | test/browser.test.js | R-6 | first request forced to 500; alert gives the reason; a second send while pending gets its own status |
| TC-11 empty fixture | e2e | test/browser.test.js | R-7 | send from empty |
| TC-12 appearance | e2e | test/browser.test.js | R-8 | switch there and back; starts light with emulated system dark; reload returns to light |
| TC-13 widths and origin | e2e | test/browser.test.js | R-9, R-11, NFR-1 | long unbroken message; text contrast >= 4.5 in both appearances; all requests on the local origin; focus outline visible on Tab; no animation under reduced motion |
| TC-14 agent request outcomes | unit | test/agent-client.test.js | R-6 | posts exactly `{"text": T}`; non-2xx, network error, body without string `text` and timeout each fail with a reason |

- NFR-1 visual polish also needs a person-style look at screenshots (owner: this agent at product acceptance).
- Runner: `node:test` (binding). Isolation: each server test starts its own server on port 0 and closes it; no files written.
- Browser route: headless Google Chrome driven over CDP from `test/browser.test.js` (no packages), fresh temporary profile per run, removed afterwards; probed with a stand-in page (title read, button click observed, 320 px viewport). Revalidate if Chrome or Node changes. Absent Chrome: cases stay skipped and R-6..R-9 stay unverified in the browser.
- Browser tests wait on page conditions, never fixed sleeps.
- Coverage tool: none (no dependencies).
- Preservation: none, new system.

## ID convention
`TC-<n>` at the start of each test title, e.g. the runner prints `✔ TC-2 sends multiline text exactly (0.4ms)`. List taken IDs:

```sh
grep -rhoE "TC-[0-9]+" test | sort -u
```

## Access and accounts
- No accounts, credentials or external services (binding: request).

## Platform facts
- Observability in place: none found (checked: empty repository); server stdout/stderr is the only log.
- UI design reference: ShipLoop `platforms/ui.md` light Gemini profile plus the request's "light, Gemini-like look and feel".

## Release and promotion
- Delivery is the return of the worktree to the starting directory; no CI, remote, deploy or publication is attached (observed: new repository with no remote).
