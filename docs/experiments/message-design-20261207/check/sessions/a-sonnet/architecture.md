# Architecture

## Stack
Node (core `http` only) and native browser ES modules, HTML and CSS. `package.json` only declares `"type": "module"`; no dependencies.

## Structure
- `server.js`: HTTP server; exports `createServer()`, listens when run directly.
- `public/index.html`, `public/styles.css`: page and design tokens (light and dark).
- `public/state.js`: pure state rules; imported by `app.js` and the tests.
- `public/agent-client.js`: calls `/api/agent` with a timeout (default 10 s) and injectable `fetch`; imported by `app.js` and the tests.
- `public/app.js`: DOM controller; renders state.
- `test/`: `state.test.js`, `agent-client.test.js`, `server.test.js`, `browser.test.js`.

## Conventions
- Message text enters the DOM only through `textContent`.
- State functions are pure: `(state, ...args) -> state` plus any request to make.

## Interfaces and boundaries
- Browser -> server: `GET /`, `GET /app.js`, `/state.js`, `/agent-client.js`, `/styles.css`; `POST /api/agent` (spec R-5). Served files are a fixed allow-list.
- Server logs to stdout/stderr (NFR-2).

### Messages
| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
|---|---|---|---|---|---|---|
| load page and modules | request | browser -> server | HTTP GET | R-1 | file bytes | reload |
| ask Scribe | request | browser -> server | HTTP POST /api/agent | R-5, R-6 | 200 text is the reply | repeat is harmless (no server state); late (>10 s) or stale attempt ignored; lost shows alert and retry |

### Design basis
- Baseline: none (new product). Design guidance: ShipLoop `platforms/ui.md` light expressive profile (plugin build in use).
- State: browser memory only; no reconnect or recovery beyond retry.
- Layout: header (Roundtable, room `Launch plan`, "You are Maya", appearance button); centered conversation column that scrolls internally; composer docked below it; a quiet "At the table" panel with the three participants at 900 px and wider.
- Skin: luminous off-white canvas, tonal rounded surfaces, blue-to-violet accent used on Send, Scribe's avatar and the working indicator; system sans fonts; inline SVG icons; color tokens as CSS custom properties, overridden by `data-theme="dark"`.
- Signature: Scribe has a gradient avatar and a `Demo agent` badge; the current user's messages sit on a tinted surface.
- Interaction and motion: auto-growing composer, keyboard hint line, short message-entry fade, pulsing working dots; all motion off under `prefers-reduced-motion`. No extra controls beyond the requested ones.
- Setup-error interception: not applicable (nothing configurable or external).

## Real-boundary checks
Local only, owner: this agent. Rendered behaviour is proven only by `BROWSER_TEST=1 node --test test/browser.test.js` against the real `server.js` in headless Chrome (TC-8..TC-13).

Consumer procedure (TC-10), actor Maya, start: server running, fresh tab at `/`:
1. Intercept the first `POST /api/agent` and answer 500.
2. Type `@Scribe hi` in textbox `Message`, press Enter. Expect one new article `Message from Maya`, textbox empty.
3. Expect an `alert` and button `Retry Scribe`; no new Scribe article.
4. Press `Retry Scribe`, holding the request: expect role `status`. Release it.
5. Expect one Scribe article `Demo reply: @Scribe hi`, still one Maya article `@Scribe hi`, no alert, no status.

## Decisions
- AD-1: shared pure module `public/state.js` served to the browser and imported by tests (one source of the rules).
- AD-2: fixed allow-list of served files instead of a directory server (no traversal surface).
- AD-3: browser checks drive Chrome over CDP from `node:test`, opt-in, because npm dependencies are excluded.
- AD-4: failures and retries are tracked per mention with an attempt number, so late answers are ignored.
- AD-5: ES modules everywhere (`package.json` `"type": "module"`), so browser and Node load the same files; alternative CommonJS rejected (browser cannot import it). Accepted.
- AD-6: conversation state lives only in browser memory; no storage API or server store (spec R-11). Accepted.
- AD-7: observability floor: one stdout line per API request (method, path, status, reason, duration; no text); page errors shown in the alert and logged to the console. Accepted.
- AD-8: UI follows `platforms/ui.md` with plain DOM and CSS, no framework (no dependencies). Accepted.

## Superseded
None.
