# Environment

## Targets and runtimes
- Binding requirement (request): Node.js server `server.js`, no npm dependencies; `PORT` (default 4300); local only.
- Observed: Node v26.12.1 (`node --version`), global `fetch` and `WebSocket`; Google Chrome 158.0.8127.108 at `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`.
- Platform guides: none for the server (built-in `node:http`, not Express); `ui` for the browser page.

## Commands
Run the app, then open http://localhost:4300/:

```
node server.js
```

Smoke (state rules, <1 s; prints TC-1..TC-7):

```
node --test test/state.test.js
```

Default suite (every `test/` file, a few seconds, no browser; prints TC-1..TC-11):

```
node --test
```

Browser check (opt-in, needs Chrome, under 1 min; prints BC-1..BC-8; `CHROME_PATH` overrides the binary):

```
node e2e/browser-check.mjs
```

Full = default suite plus browser check. Lint/format/type check: none configured; syntax check `node --check <file>`.

## Skills
- None in the repository (it started empty).

## Harnesses and suites
All planned, not yet run.

| Requirement | Cases | Layer |
|---|---|---|
| R-1 | TC-8, TC-11 | component |
| R-2 | TC-1; BC-1 | unit, e2e |
| R-3 | TC-2, TC-3; BC-2 | unit, e2e |
| R-4 | TC-9, TC-10 | component |
| R-5 | TC-4..TC-7; BC-3, BC-4 | unit, e2e |
| R-6 | TC-1; BC-5 | unit, e2e |
| R-7 | BC-6 | e2e |
| R-8 | BC-7 | e2e |
| R-9 | `node --test` runs TC-1..TC-7 against the module the page imports | unit |
| NFR-1 | BC-6 (contrast), BC-7, BC-8; screenshots inspected | e2e |
| NFR-2 | TC-11; BC-4 (alert text) | component, e2e |

`node:test` cases (each asserts the stated values):
- TC-1 seed: room `Launch plan`, user Maya; at least one message each from Maya and Theo (kind person) and Scribe (kind agent), each with a time; empty start has no messages.
- TC-2 sending `a\n  b ` appends a Maya message with exactly that text and a new id.
- TC-3 `""`, `"   "`, `" \n\t"` change nothing.
- TC-4 `@Scribe x` gets reply status pending; `@scribe x` and `hello` get none.
- TC-5 reply ok adds one Scribe message and clears the status; that reply's `@Scribe` creates no status; a second or late ok or failure changes nothing.
- TC-6 failure gives failed with the reason; retry gives pending with the same text and no new message; retry while pending changes nothing.
- TC-7 two pending messages resolve independently.
- TC-8 `GET /` and `/?empty=1` are 200 HTML with `<title>Roundtable</title>`; `/app.js`, `/state.js`, `/styles.css` are 200 with matching types; `/nope` and `/..%2fserver.js` are 404.
- TC-9 `POST {"text":"@Scribe hi\nthere"}` returns 200 and a body deep-equal to `{"text":"Demo reply: @Scribe hi\nthere"}`.
- TC-10 blank, invalid JSON, `{}`, `{"text":5}` give 400; `GET /api/agent` 405; a body over 1 MiB 413; each `{"error": <string>}`.
- TC-11 port resolves to 4300 when `PORT` is unset; a spawned server with a free `PORT` prints its URL and logs a rejected request with method, path, status and reason but not the text; `PORT=abc` and a port in use exit non-zero with the reason.

- `node:test`: unit and component tests under `test/`; server tests listen on port 0, no fixtures kept.
- Browser harness: `e2e/browser-check.mjs` driving headless Chrome over the DevTools protocol with Node built-ins (`e2e/cdp.mjs`), new temporary profile and port-0 server per run, removed after. Outside `test/` and not named like a test, so `node --test` skips it. Route probed on a stand-in 2026-12-07: roles and names, Shift+Enter, 320px, failing a request with `Fetch.fulfillRequest` then letting it through. Revalidate if Chrome or Node changes.
- Not covered: other browsers, a real screen reader, real mobile keyboards.

## ID convention
- `node:test` titles start with the ID, e.g. `✔ TC-2 send keeps multiline text`. The browser check prints `PASS BC-2 composing`.

## Access and accounts
- None: no accounts, credentials or external services.

## Platform facts
- Greenfield: the repository started with one empty commit (`732f36b`); no prior code or house style.
- Observability in place: none found (checked: empty repository).

## Release and promotion
- No remote, CI or deploy. Delivery is the ShipLoop workspace return into the source checkout.
