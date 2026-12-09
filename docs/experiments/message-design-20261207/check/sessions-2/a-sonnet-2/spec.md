# Roundtable specification

Basis for every requirement: the owner's request of 2026-12-07. "(default 2026-12-07)" marks a choice the request left open. New product: no earlier behaviour to preserve. Confirm: `node --test` (state, server) and a headless-browser check (page).

## Requirements

### R-1 Local server
Person running it -> `node server.js` -> browser `GET /`.
- No npm dependencies. Listens on `PORT`, default 4300, on 127.0.0.1 only (default 2026-12-07). `GET /` and `GET /?empty=1` return the HTML page titled "Roundtable" with its scripts and styles from the same server. Confirm: server test.
- Failure (default 2026-12-07): unknown path 404; port in use or invalid `PORT` prints the reason and exits non-zero.

### R-2 Room and conversation
Maya -> page -> region `Conversation`.
- One room, heading "Launch plan"; seeded messages from Maya (person), Theo (person) and Scribe (labelled as a demonstration agent); current user Maya.
- Each message is an article named `Message from <author>`, showing author, Person or Agent label and time.
- Message text is shown as plain text with its line breaks; markup in it is not interpreted. Confirm: browser check.

### R-3 Composing
Maya -> textbox `Message`, button `Send` -> local state.
- Enter or Send appends an article from Maya with the exact text (newlines kept, not trimmed) and clears the draft. Shift+Enter inserts a newline and sends nothing.
- Boundary: whitespace-only text adds nothing and calls nothing; the draft stays as typed (default 2026-12-07). Enter that confirms IME composition does not send (default 2026-12-07).
- Blank means JavaScript `text.trim() === ""`, in the page and the server alike.
- Example: type `Line one`, Shift+Enter, `Line two`, Enter: one new article from Maya reading those two lines; the textbox is empty.
- Confirm: state test, browser check.

### R-4 Agent endpoint
Page or any local client -> `POST /api/agent`.
- Body `{"text": T}` with non-blank string T returns 200 and exactly `{"text": "Demo reply: " + T}`. No external call.
- Whitespace-only T returns 400. (default 2026-12-07) Invalid JSON or a missing or non-string `text` also 400; other methods 405; body over 1 MiB 413; error bodies are `{"error": <reason>}`.
- Examples: `{"text":"@Scribe hi\nthere"}` gives `{"text":"Demo reply: @Scribe hi\nthere"}`; `{"text":" \n\t"}` gives 400; `GET /api/agent` gives 405.
- Confirm: server test.

### R-5 Scribe reply, working and failure
Maya -> sends text containing `@Scribe` -> `POST /api/agent` -> reply article.
- The request body is `{"text": <complete sent text>}`; text without `@Scribe` (matched case-sensitively, default 2026-12-07) makes no request.
- While waiting, a role `status` says Scribe is working. On success it goes away and an article `Message from Scribe` shows the reply.
- On a failed response (non-2xx, network error, unreadable body, or no answer in 15 s (default 2026-12-07)) a role `alert` and a button `Retry Scribe` replace the status. Retry repeats the call with the same text and adds no Maya message.
- Several messages each keep their own status, alert and retry (default 2026-12-07). A reply arriving never changes the draft.
- Only a message Maya sends calls the agent. Scribe's replies (which repeat `@Scribe`) and seeded messages never do.
- With nothing waiting the page has no `status`; with nothing failed, no `alert`.
- Example: with `/api/agent` made to answer 500, send `@Scribe plan?`: one Maya article, an alert, `Retry Scribe`, no new Scribe article. Restore the endpoint and press `Retry Scribe`: one new Scribe article `Demo reply: @Scribe plan?`, the alert is gone, still one Maya article with that text, and exactly one more request.

| Message | From -> To | In state | Guard | State after | Otherwise |
|---|---|---|---|---|---|
| send | Maya -> room | none | non-blank, has `@Scribe` | pending | no reply state |
| reply ok | endpoint -> room | pending | same message | replied, one Scribe article | ignored |
| reply failed | endpoint -> room | pending | same message | failed | ignored |
| retry | Maya -> endpoint | failed | none | pending | ignored (double click sends once) |

Confirm: state test, browser check.

### R-6 Empty fixture
- `/?empty=1` (that value only) shows no messages and guidance on how to start (mentions `@Scribe`); sending works and the guidance goes away. No control in the page leads to it. Confirm: browser check.

### R-7 Appearance
- Starts light (default 2026-12-07: whatever the system setting). A visible button `Use dark appearance` switches to dark and is then named `Use light appearance`, which switches back. Observed: the page background goes from light to dark and back. Messages and draft are unaffected. Confirm: browser check.

### R-8 Widths
- At 320, 390 and 1440 CSS px, reading and composing work with no page-level horizontal scrolling, including after sending a 200-character word with no spaces: document `scrollWidth` does not exceed the viewport width, and the textbox, `Send` and the appearance button lie within it. Confirm: browser check.

### R-9 State module and tests
- The state rules of R-2, R-3, R-5, R-6 live in one module the page imports, covered by `node:test` tests under `test/`, run by `node --test`. Confirm: run it.

State: held in the page's memory only; one viewer; a reload restores the seed and light appearance (default 2026-12-07). No personal or secret data is stored or logged.

Out of scope: accounts, file sharing, canvases, other rooms or agents, external services, deployment.

## Non-functional requirements

### NFR-1 Interface quality
Light, Gemini-like (airy surfaces, blue-violet gradient accent, rounded composer; original styling, no external assets or fonts) with a matching dark theme; consistent spacing and type; designed empty, working and failure states; visible keyboard focus; WCAG AA text contrast in both themes; motion only for the working indicator and off under reduced motion. Confirm: browser check, contrast computation, screenshots.

### NFR-2 Operability
The server prints its URL when up, and one line for each rejected or failed `/api/agent` request with method, path, status and reason, never the message text (default 2026-12-07). The page's alert sits with the message that failed and gives the reason. Confirm: server test, browser check.

Excluded: load, availability and retention targets (single local viewer, in-memory state).
