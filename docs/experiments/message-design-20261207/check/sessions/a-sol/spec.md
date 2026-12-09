# Roundtable specification

Basis: Roundtable request, 2026-12-07. The empty baseline carries no prior product behavior.

## Requirements

### R-1 Local entry point

The operator runs `node server.js` with no npm dependencies. GET / serves Roundtable on PORT, default 4300. One room, one local agent and page-local state. Accounts, file sharing, canvases and external services are outside scope. Verify the HTTP boundary and start command.

### R-2 Room and conversation

Maya opens GET / and reads the Launch plan region named Conversation. Its seeded message articles show author, identity and time and are named Message from Maya, Message from Theo or Message from Scribe as appropriate. Scribe is a demonstration agent. GET /?empty=1 starts with zero articles and composing guidance and no visible fixture control. Verify in Chrome using the accessibility tree and visible content.

### R-3 Compose as Maya

Maya uses Message and Send in the local client. Enter submits, Shift+Enter adds a newline, blank or whitespace-only text changes no messages, and a successful send preserves the entire string and clears the draft. The article names Maya. Verify in Chrome and the state suite.

### R-4 Scribe supports status and recovery

Sending text containing @Scribe dispatches POST /api/agent with the exact text. The endpoint returns just the text property with the exact Demo reply: prefix followed by that text. Blank text returns 400. Each successful response yields one Scribe article. Pending work is exposed as status. Failure displays an alert and Retry Scribe for the failed request. Retry uses the existing sent text and never appends a duplicate Maya article. Browser testing pauses/fails a request and then exercises a real successful retry. HTTP tests check the exact shape, Unicode, multiline and blank input.

| Message | From -> To | In state | Guard | State after | Otherwise |
| --- | --- | --- | --- | --- | --- |
| Mention send | Maya -> client | New | Nonblank text contains @Scribe | Maya message and pending job | Ordinary send only appends a Maya message |
| Reply | Server -> client | Pending | Matching job and successful text response | One Scribe article, job removed | Late or duplicate transition ignored |
| Failure | Server -> client | Pending | Matching job and failed response | Failed job, original text retained | Late or duplicate transition ignored |
| Retry | Maya -> client | Failed | Matching job | Pending with the same text | Duplicate retry ignored |

### R-5 Appearance and layout

Maya toggles Use dark appearance and Use light appearance in the local client. Initial light appearance is Gemini-inspired, with soft blue surfaces and a distinct Roundtable identity. Verify both themes and usable reading and composing without horizontal page overflow at widths 320, 390 and 1440.

### R-6 State coverage

The operator runs node --test. Suites under test/ cover the module consumed by the actual app, including initial state, blank and multiline submissions and agent state transitions.

## Non-functional requirements

### NFR-1 Accessible, responsive interaction

Consistent visual styling, visible focus, readable contrast, no essential animation, and deliberate empty, working and error states. Verify both appearance choices and keyboard interaction at named widths.

### NFR-2 Local observability

The server prints its listening address. Agent errors appear next to their conversation request state with retry available; HTTP status exposes invalid input.
