# Architecture

## Components
- `server.js` (entry) and `lib/app.js`: `node:http`; serves a fixed list of files from `public/` and `POST /api/agent`.
- `public/state.js`: pure state rules (no DOM, no fetch), imported by the page and the tests.
- `public/app.js`: renders state, handles input, calls the endpoint.
- `public/index.html`, `public/styles.css`.

## Decisions
- AD-1: native ES modules, `package.json` only to set `"type": "module"`; no build step, no dependencies (request: no npm dependencies).
- AD-2: state rules are pure functions returning new state; one reply status per sent message id (R-5, R-9).
- AD-3: static files are an explicit path map, so no path can escape `public/`.
- AD-4: message text reaches the DOM only through `textContent` (R-2).
- AD-5: conversation updates append or replace only reply status and new articles, never re-create the composer, so drafts and focus survive arrivals.
- AD-6: observability: the server writes its URL at start and one line per rejected `/api/agent` request (`POST /api/agent 400 <reason>`) to its own output, never the text; the page shows each failure with its message and logs it to the console. No correlation ID, health check or collector: one local request/response. Alternative: structured logging module, unneeded. Status: accepted.

## Real-boundary checks
All local; target: this machine, headless Chrome against the real `server.js`. Planned, not run.

`node e2e/browser-check.mjs`, each case on a freshly loaded page, actor Maya:
- BC-1 `/`: heading `Launch plan`; region `Conversation`; articles named `Message from Maya`, `Message from Theo`, `Message from Scribe`, each with author, Person/Agent and a time; textbox `Message`; button `Send`; no `status` or `alert`.
- BC-2: type `Line one`, Shift+Enter, `Line two`, Enter: one new Maya article with `Line one\nLine two`, textbox empty. Type three spaces, Enter, then click `Send`: article count unchanged, draft kept. Type `<b>x</b>`, click `Send`: shown literally, no `b` element. A `keydown` Enter with `isComposing: true` on a non-blank draft sends nothing. No `/api/agent` request.
- BC-3: hold the request, send `@Scribe hi`: request body `{"text":"@Scribe hi"}`, a `status`; type `draft`; release: article `Message from Scribe` containing `Demo reply: @Scribe hi`, no `status`, draft still `draft`, one request in total.
- BC-4: answer 500, send `@Scribe plan?`: alert naming 500, button `Retry Scribe`, one Maya article with that text. Let requests through, click `Retry Scribe`: one Scribe article `Demo reply: @Scribe plan?`, no alert, still one Maya article, two requests in total. Double-activating `Retry Scribe` sends one request. Repeat the failure with a dropped connection: alert appears. Hold a request unanswered: the alert appears after 15 s (14 to 20 s).
- BC-5 `/?empty=1`: no articles, guidance mentioning `@Scribe`; send `@Scribe start`: Maya and Scribe articles, guidance gone; `/` has no link to `?empty`.
- BC-6: with the system emulating `prefers-color-scheme: dark` the page still loads light; click `Use dark appearance`: background luminance drops, button named `Use light appearance`, draft and article count unchanged; click again: back. Text contrast at least 4.5:1 in both.
- BC-7: at 320, 390, 1440: after sending 200 `a` characters, `documentElement.scrollWidth <= innerWidth`; textbox, `Send`, appearance button inside the viewport; screenshots saved when `SHOTS_DIR` is set.
- BC-8: keyboard focus on textbox, `Send` and the appearance button shows an outline; under emulated `prefers-reduced-motion` the working indicator has no animation; across the run no page exception and no request to a host other than the server.

## Stack
Node 26 built-ins (`node:http`, `node:test`); browser ES modules, HTML, CSS. No dependencies, no build.

## Structure
- `lib/app.js`: exports `createApp({log})` (an `http.Server`, not listening) and `resolvePort(env)`; `server.js` imports them and always listens (no run-directly detection, which depends on the Node version or the path typed).
- `public/state.js`: exports `createState({empty, now})`, `send(state, text, now)`, `needsScribe`, `isBlank`, `replySucceeded(state, id, text, now)`, `replyFailed(state, id, reason)`, `retry(state, id)`. Shared by page and tests; served at `/state.js`.
- `public/app.js`, `public/index.html`, `public/styles.css`: page only.
- `test/state.test.js`, `test/server.test.js`; `e2e/cdp.mjs`, `e2e/browser-check.mjs`; `package.json` (`type: module`, no dependencies); `README.md`.
- Data: in-page memory only. Message `{id, author, kind: person|agent, text, at}`; reply `{status: pending|failed, error}` keyed by the sent message id.

## Interfaces and boundaries

### Messages
| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
|---|---|---|---|---|---|---|
| agent request `{text}` | request | page -> server `POST /api/agent` | HTTP request/response, 15 s abort | R-4, R-5 | 200 `{text}`: the reply to append; 4xx/5xx `{error}`: failed | no side effect on the server, so safe to repeat; lost or late: failed, Retry; a result for a message not pending is ignored |

### Design basis
- Baseline: none. State owner: the page; the server is stateless.
- UI: native elements, one column, sticky header, scrolling `Conversation`, composer pinned below; skin in CSS custom properties with a dark set on `data-theme="dark"`. Fallback design source: GUIDES/platforms/ui.md light expressive starting point.
- Interactions (simple ambition, request asks for a small app): auto-growing composer, scroll follows new messages only when already near the end or on own send, animated working dots (static under reduced motion). No suggestion chips or extra buttons.
