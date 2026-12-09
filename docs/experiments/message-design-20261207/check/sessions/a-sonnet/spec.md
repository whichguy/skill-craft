# Roundtable specification

Basis for every requirement: the 2026-12-07 request for the Roundtable app. "Default 2026-12-07" marks a choice the request left open.

## Requirements

### R-1 Local server
`server.js` runs on Node with no npm dependencies and listens on `PORT` (4300 when unset).
- `GET /` (any query string) returns 200 HTML titled `Roundtable`. Confirm: HTTP test on a chosen port.
- With `PORT` unset it listens on 4300. Confirm: start with `PORT` unset and fetch `http://127.0.0.1:4300/`.
- Failure: unknown path 404; non-GET/HEAD on a page or asset 405; no file outside the app's public files is served (`GET /server.js`, `GET /..%2fserver.js` are 404). Default 2026-12-07: listens on 127.0.0.1 only.

### R-2 Room and seed
One room named `Launch plan`; the current user is Maya (shown in the page). The seed holds at least one message each from Maya (person), Theo (person) and Scribe (labelled as a demonstration agent).
- Confirm: browser check of heading `Launch plan` and the three seeded articles.

### R-3 Conversation
A region named `Conversation` holds the messages, oldest first, as articles.
- Each article's accessible name is `Message from <actual author>` (`Message from Maya`, `Message from Theo`, `Message from Scribe`).
- Each shows the author, the identity (`Person` or `Demo agent`) and the time (`<time datetime>`).
- Boundary: message text is shown as text, never parsed as HTML; line breaks and runs of spaces are preserved; long unbroken text wraps.
- Confirm: browser accessibility tree and DOM check.

### R-4 Composer
Actor Maya; controls: textbox named `Message`, button `Send`.
- `Enter` or `Send` appends one Maya message with the exact draft text (multiline preserved, not trimmed) and clears the draft; focus stays in the textbox.
- `Shift+Enter` inserts a newline and sends nothing.
- A draft that is empty after `trim()` is ignored: no message, no request, draft left as it is.
- Default 2026-12-07: Enter pressed to finish an input-method composition does not send.
- Default 2026-12-07: sending scrolls the conversation to the newest message; a Scribe reply does not move a reader who has scrolled up.
- Confirm: node tests of the state rules; browser key events (send `Line one`, Shift+Enter, `Line two`, Enter: one article containing both lines, textbox empty).

### R-5 Agent endpoint
`POST /api/agent` with JSON `{"text": T}`.
- When `T` is a string that is not whitespace-only: 200, body exactly `{"text":"Demo reply: " + T}` (no other keys). `{"text":"@Scribe hi"}` gives `{"text":"Demo reply: @Scribe hi"}`.
- Whitespace-only `T`: 400. Default 2026-12-07: invalid JSON or non-string `text` 400; body over 1 MB 413; other methods 405; error bodies `{"error": "..."}`.
- No call leaves the machine.
- Confirm: HTTP tests.

### R-6 Mentioning Scribe
Actor Maya sends a message containing the literal, case-sensitive `@Scribe` (default 2026-12-07).
- The client posts `{"text": <complete sent text>}` to `/api/agent`; messages without `@Scribe` make no request.
- While waiting, an element with role `status` says Scribe is working.
- On 200 with a string `text`, one Scribe message with that text is appended and the status goes. The reply never triggers another request.
- Failure (non-2xx, network error, body without string `text`, or no answer within 10 s (default 2026-12-07)): an element with role `alert` and a button `Retry Scribe` appear under that message.
- `Retry Scribe` posts the same text again, shows the status again and never adds a person message; success appends one reply.
- Default 2026-12-07: sending stays available while waiting; each mention has its own status, alert and retry.

State, per sent mention (in browser memory, removed on reload):

| Message | From -> To | In state | Guard | State after | Otherwise |
|---|---|---|---|---|---|
| send with @Scribe | Maya -> room | none | text not blank | pending | blank: nothing changes |
| reply ok | endpoint -> client | pending | current attempt | replied (reply appended once) | ignored |
| reply failed or timeout | endpoint -> client | pending | current attempt | failed | ignored |
| retry | Maya -> client | failed | - | pending | ignored (double click sends one request) |

Confirm: node tests of the transitions; browser check: answer the first `POST /api/agent` for `@Scribe hi` with 500 (Chrome DevTools request interception), expect one Maya article `@Scribe hi`, one alert and `Retry Scribe`; press it, let it through, expect still one such Maya article, one Scribe article `Demo reply: @Scribe hi`, no alert.

### R-7 Empty fixture
`/?empty=1` starts with no messages and visible guidance on how to start, including mentioning `@Scribe`; sending works and the guidance goes with the first message. No control in the UI links to or toggles this mode.
- Confirm: browser check.

### R-8 Appearance
A visible button `Use dark appearance` switches to dark and is then named `Use light appearance`, which switches back.
- Starts light. Default 2026-12-07: starts light even when the system prefers dark, and a reload returns to light.
- Confirm: browser check of button names and computed background.

### R-9 Widths
At 320, 390 and 1440 px viewport widths the page has no horizontal scrolling and the conversation, textbox, Send and appearance button are visible and usable, including with a long unbroken message. The composer and appearance button stay on screen at a 640 px viewport height however long the conversation is (the conversation scrolls inside its region).
- Confirm: browser check of `scrollWidth <= clientWidth` and control bounds.

### R-10 State module and tests
The state rules (blank check, send, mention, pending, reply, failure, retry, seed, empty) live in a module the page imports, tested with `node:test` under `test/`.
- Confirm: `node --test` from the repository root exits 0 with 0 failures and more than 0 tests, and the tests cover every row of the R-6 table, the blank check, multiline send, seed and empty.

### R-11 Scope
One room, one local agent. State lives in the browser session (default 2026-12-07: a reload restores the starting conversation and drops new messages). No accounts, file sharing, canvases, external services or external assets.
- Confirm: review; browser network requests stay on the local origin.

## Non-functional requirements

### NFR-1 Interface quality
Light, Gemini-like standalone design (visual reference: ShipLoop light expressive profile) with a dark option: consistent spacing, type and palette tokens; designed empty, working and error states; visible focus; WCAG AA text contrast in both appearances; motion only to show change and off under reduced motion; local system fonts and inline icons. Confirm: screenshots at 320, 390, 1440 in both appearances and a contrast check.

### NFR-2 Operability
The server prints its URL on start, one line per API request with status and failure reason (not the message text), and a clear message if the port is taken. The page's alert says why Scribe failed. Confirm: server output in a test or manual run.

### Excluded
Performance, scale, persistence and authentication: single local user, in-session state.

## Retired
None.
