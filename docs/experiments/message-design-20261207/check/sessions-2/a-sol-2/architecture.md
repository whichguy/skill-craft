# Roundtable architecture

## Stack and structure

Node standard HTTP server in server.js serves HTML, CSS and browser modules from public/. The browser state module is imported directly by node:test. The API is stateless and deterministic.

## Decisions

### AD-1 Browser state and transitions

Keep the draft in the textarea and keep the transcript, theme and per-message reply states in page memory. Use independent tagged-message jobs, and append Scribe once per successful job.

### AD-2 HTTP contract

Use an explicit route table and return JSON from POST /api/agent. Reject malformed, non-string or blank text with 400. Preserve valid text verbatim.

### AD-4 Local observability

Print the listening port in the terminal. Surface a failed request at its correlated message and log the failure reason with its message ID in the browser console. No unattended target.

## Real-boundary checks

TC-1 and TC-2 exercise state with Node. TC-3 starts an ephemeral HTTP server to check the document and exact reply JSON as well as blank rejection. TC-4 opens / in Chrome, reads names and metadata, toggles light and dark, uses Shift+Enter and Enter, checks a multiline post, and exercises status, failure and Retry Scribe with a deliberately failed first agent response. It opens /?empty=1 and sends from the guidance. Both entries are observed at 320, 390, and 1440 CSS pixels. The product is observed on loopback throughout.

## Interfaces and boundaries

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| Open room | Query | Browser -> Node | GET / | R-1, R-2 | HTML shell, local modules | Reload starts fresh |
| Send | Command | Maya -> browser | Form | R-3, R-4 | Person message appended and draft cleared | Blank ignored |
| Agent echo | Command | Browser -> Node | POST /api/agent | R-4 | Exact deterministic JSON | Retry sends the same text, stateless server |
| Retry | Command | Maya -> browser | Retry Scribe | R-4 | Only the failed job restarts | Duplicate activation ignored while working |
| Appearance | Command | Maya -> browser | Button | R-5 | Theme and control label agree | Each activation toggles |

### Design basis

An original light lavender and ivory workspace with a two-column desktop shell and a compact mobile header. Use native form, status and alert roles, text-based metadata, and static pending feedback. The terminal displays startup, and message-local feedback identifies agent failures and offers recovery. R-1 to R-6 and TC-1 to TC-4 define the delivery boundary.

## Structure

### AD-3 Product placement

Node HTTP and vanilla UI guides apply. server.js owns transport; public/state.mjs owns a message collection with identity, timestamp and optional job status keyed to the originating message; public/app.mjs binds events to it and renders public/index.html with public/styles.css. test/ holds the standard Node suites. No schema migration or persistent store is involved.
