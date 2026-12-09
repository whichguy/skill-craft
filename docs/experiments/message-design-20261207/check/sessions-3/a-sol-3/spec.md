# Roundtable specification

## Requirements

### R-1 Local entry point

Basis: December 2026 Roundtable brief, S1–S2 and S17.
- The operator runs `node server.js`. GET / returns Roundtable on PORT, with default 4300. Confirm both launch modes through HTTP.
- Node built-ins and browser APIs support one local room and demo agent. Confirm source and network boundaries.

### R-2 Conversation and fixture

Basis: December 2026 Roundtable brief, S3–S6 and S12.
- Maya opens Launch plan, with a named Conversation region and at least one realistically seeded article for Maya, Theo and Scribe. Article names are Message from {author}. All show author, person or demo agent identity, and time. Confirm via browser DOM and accessibility tree.
- Maya opens /?empty=1 and sees guidance in the empty region with a working composer. Confirm first send and absence of a fixture control.

### R-3 Compose

Basis: December 2026 Roundtable brief, S7 and S15.
- Maya uses Message and Send, or plain Enter, to send and clear nonblank text, keeping all newlines and spaces. Shift+Enter adds a newline and blank drafts add nothing. Confirm state and browser events.
- The open page holds its own history and draft. Defaults dated December 2026 reset this history and draft on reload.

### R-4 Demo agent

Basis: December 2026 Roundtable brief, S8–S11.
- A Maya message containing @Scribe posts the entire text as JSON to /api/agent. The endpoint replies only with a text field and the Demo reply prefix with exact input, or HTTP 400 for whitespace-only input. Confirm via HTTP and browser interception.
- The browser displays a status during the request, a reply on success, or an alert and Retry Scribe after failure. Retry preserves the Maya message, resends the same text and clears the error when it begins. Confirm with browser delay and failure followed by success.

| Message | From -> To | In state | Guard | State after | Otherwise |
| --- | --- | --- | --- | --- | --- |
| Submit mention | New -> Pending | New | Nonblank text includes @Scribe | One Maya message and one job | Plain messages create no job |
| Resolve | Pending -> Replied | Pending | Matching attempt and valid response | Append one Scribe article | Ignore stale completion |
| Reject | Pending -> Failed | Pending | Matching attempt | Show error and retry | Ignore stale failure |
| Retry | Failed -> Pending | Failed | Original message exists | Start new attempt with original text | Ignore duplicate retry |

### R-5 Appearance and layout

Basis: December 2026 Roundtable brief, S3 and S13–S14.
- Maya uses Use dark appearance and Use light appearance to switch between light and dark. Confirm rendered palettes and accessible control names.
- At 320px, 390px and 1440px, messages and compose controls remain readable and operable with no page-level horizontal scrolling. Confirm layout in Chrome with long input.

### R-6 State verification

Basis: December 2026 Roundtable brief, S16.
- The operator runs `node --test` to exercise the same browser state module using cases under test/. Confirm the import and passing execution.

## Non-functional requirements

### NFR-1 Interaction quality

- The Gemini-inspired palette uses tinted light surfaces, a purple accent, consistent spacing and readable typography. Inspect the painted UI in light and dark.
- Observe designed empty, working and error states and keyboard focus in the browser. Normal text uses WCAG AA contrast, and decorative motion is unnecessary.
- Use a consistent outline icon style.

### NFR-2 Local observability

- Startup emits the local listening address. Per-message failure is visible beside its source, with the available recovery action.

## Retired

None.
