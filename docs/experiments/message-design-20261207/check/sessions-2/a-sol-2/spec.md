# Roundtable

## Scope

First delivery requested 2026-12-07. A single local room and agent, without accounts, sharing, canvases, or external services. The empty Git baseline has no behavior to preserve.

## Requirements

### R-1 Local entry point

Basis: request S1–S2 and S17. Operator → terminal → `node server.js` → GET /. A clean checkout runs with Node alone and serves Roundtable on port 4300 unless PORT overrides it. Verify with a live configurable-port HTTP check and local Chrome.

### R-2 Room and message identity

Basis: S4–S6 and S12. Maya → GET / or /?empty=1 → Conversation region → browser transcript. The Launch plan room seeds a coherent discussion with Maya and Theo identified as people and Scribe identified as a demo agent. Every article is named Message from its actual author and displays time and identity. The query-only fixture starts with guidance and working composition. Verify both URLs in Chrome.

### R-3 Composition

Basis: S7 and S15. Maya → Message and Send → form submit. Enter sends, Shift+Enter inserts a newline, blank input creates no message, and an accepted send preserves complete text and clears the submitted draft. Default of 2026-12-07: reloading resets the page state. Verify keyboard usage, exact text and draft transitions in Chrome and state tests.

### R-4 Agent request and recovery

Basis: S8–S11. Maya → Message containing @Scribe → POST /api/agent with exact text. Local POST returns the exact JSON text echo with the Demo reply prefix. A whitespace-only request receives 400. Chrome observes status during a deferred reply, an alert and Retry Scribe after failure, and exactly one Scribe answer after retry. A default of 2026-12-07 gives each outstanding tagged message its own working and retry state. An answer never clears an unrelated draft.

| Message | From -> To | In state | Guard | State after | Otherwise |
| --- | --- | --- | --- | --- | --- |
| Send | Maya -> room | Draft | Nonblank | Message and working job for an exact-case @Scribe substring | Blank does nothing |
| Reply | API -> client | Working | Current attempt and string text | Store one reply | Ignore late or duplicate results |
| Failure | API -> client | Working | Current request failed | Show retry for the source message | Ignore late or duplicate failures |
| Retry | Maya -> API | Failed | Source job exists | Working with the same complete text | Ignore repeated retry while working |

### R-5 Appearance and responsive usability

Basis: S3, S13 and S14. Maya → visible Use dark appearance button → switch to dark and relabel Use light appearance → switch to light. Start with an original light, Gemini-inspired interface. Chrome verifies readable transcript and usable composing at 320, 390 and 1440 CSS pixels without page-level overflow.

### R-6 State checks

Basis: S16. Operator → terminal → `node --test` runs tests in test/ covering the state rules used by the actual browser app. Verify the module import and passing suite.

## Non-functional requirements

### NFR-1 Visual design and accessible feedback

Use consistent type, spacing, contrast, focus indicators and icons across both themes. The room, empty, working and failed experiences have distinct visual treatments. Responsive checks and accessible names run at the browser surface. Motion is unnecessary.

### NFR-2 Local operation

Startup identifies the listening port. Failure feedback is attached to its initiating message and offers recovery. API and browser checks use the local process and store no application data on the server.

## Retired

None.
