# Roundtable architecture

## Stack

Node HTTP, ES modules, HTML and CSS.

## Structure

The server exposes a fixed asset map from public/. The UI imports the state module and drives the conversation and composer.

## Interfaces and boundaries

GET / serves the room and accepts the empty fixture query. POST /api/agent accepts a JSON object with text, preserves exact nonblank input and replies with a JSON text field.

### Messages

| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |
| --- | --- | --- | --- | --- | --- | --- |
| Submit | Command | Maya -> app | Composer | R-3, R-4 | One accepted Maya message | A cleared draft prevents double submit |
| Agent request | HTTP request | app -> API | POST /api/agent | R-4 | Deterministic reply or rejected input | Request identity protects browser state; failure remains retryable |
| Retry | Command | Maya -> app | Retry Scribe | R-4 | A new attempt for the same message | Ignore while pending or resolved |

## Conventions

Use native ECMAScript modules in the browser and for shared state. Use built-in Node modules on the server. Render input as text.

## Real-boundary checks

- R-1 and the API portion of R-4 use loopback HTTP from Node tests, including malformed and whitespace input and exact multiline output.
- R-3, R-4 and R-6 exercise shared conversation state with Node tests. Assert draft clearing by the browser only after an accepted submit and use keyboard actions for newline behavior.
- R-2 through R-5 use Chrome at GET / and /?empty=1. Assert article and region accessibility names, both appearance labels, no document overflow at 320/390/1440, and live request transitions with a forced HTTP 500 followed by successful retry.

## Decisions

### AD-1 Browser-owned state

Keep the draft in the textarea and history plus per-message attempt state in a shared in-memory module. Use request identity to prevent stale results from touching a later attempt.

### AD-2 Deterministic local API

Use one stateless HTTP handler and Node built-ins. The server does not retain or log message content.

### AD-3 Local feedback

The server announces its listening address. Per-message status and failure are visible in the browser and associated with the source message.

## Superseded

None.
