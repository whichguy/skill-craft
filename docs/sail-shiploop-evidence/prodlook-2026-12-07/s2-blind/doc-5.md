## Non-functional requirements

Source and basis: the run request (Node.js HTTP server, no npm dependencies, PORT env var default 3000, page titled "Battleship", `node --test` tests under `test/`) and the UI visual-direction guide (light expressive starting point). No existing spec, architecture or policy document was supplied in this folder, so the baseline is the request alone (status: first run, no prior accepted requirements). Nothing below is invented as a bound: numbers are either stated in the request, a published standard (WCAG AA), or a check viewport marked as chosen by the plan.

### NFR-1 Runtime and dependencies (compatibility)
- Operating condition: `node server.js` on a stock Node.js install, no `npm install` step.
- Required response: server starts using only Node built-ins; `package.json`, if present, lists no `dependencies`.
- Acceptance: with `PORT=<free port>` set, `GET /` returns 200 on that port; with PORT unset it listens on 3000. Verification: a test or script starts the server as a child process and reads the HTTP status and the listening port; a source/manifest check reads that no non-`node:` module is required.
- Supported Node version: unresolved (missing decision: owner's minimum Node version). Do not state a threshold until the code is run to find what it needs.

### NFR-2 Testability and maintainability
- Game rules live in a module the server imports; the server holds no duplicate rule logic.
- Acceptance: `node --test` run from the project root exits 0 and reports at least one passing test file under `test/`; the tests import the rules module directly, without starting the server. Verification: run the command and read the exit code and TAP/summary output.

### NFR-3 API contract and input robustness (reliability)
- Acceptance lines, each checked against a running server:
  - `GET /api/new` returns 200 with `application/json` containing a game id.
  - `POST /api/fire` with a valid body returns JSON whose `result` is exactly one of `miss`, `hit`, `sunk`, and `gameOver` is `true` only after the last ship is sunk.
  - A fire with an unknown game id, out-of-range row/col (outside 0-9), a non-integer, malformed JSON, or an already-fired cell returns a 4xx status with a JSON error body and the server process stays up (a following `GET /` still returns 200).
- Verification: HTTP-level tests plus rules-module unit tests.

### NFR-4 Performance, capacity and game-state lifetime
- Unresolved targets: response-time bound, concurrent game count, memory ceiling and game expiry. The request states none and this is a single-player local game, so no bound is set (missing decision: owner). Interim observable line only: each API call completes without a client-visible timeout during a full 100-cell game. A bound is not invented to fill the template.

### NFR-5 Security and privacy
- The ship layout is not sent to the client before the game ends; `/api/new` and `/api/fire` responses never contain unhit ship coordinates. Acceptance: a test reads the JSON of `/api/new` and of every non-final `/api/fire` response and asserts no field lists unrevealed ship cells. Verification: HTTP test.
- Page renders untrusted text via text nodes, never `innerHTML` of server strings. Verification: review of the client module by a check that reads the rendered DOM after an error response.
- Accounts, persistence and personal data: justified exclusion, none exist.

### NFR-6 Designed, polished user interface
Applies to `GET /`, a new graphical web UI. Visual reference: light Google Gemini look using Material 3 Expressive principles, as the guide's light expressive starting point (no explicit constraint or existing identity overrides it). Starting appearance: light first, with a dark option (persisted choice, and follows `prefers-color-scheme` when no choice is saved). The plan chooses the concrete palette, type and signature treatment and records them in the AD. Page `<title>` is "Battleship". Each line below is read from the rendered page in a real browser check; reading the source confirms none.

- NFR-6.1 Consistent visual system. Read: computed styles of the board, controls, headings. Pass: spacing values come from one scale and font sizes from one type scale (a check lists the distinct computed `padding`/`margin`/`gap` and `font-size` values and finds each drawn from the plan's declared scale); one font-family stack; both a light and a dark theme render and differ in computed page background and text colour.
- NFR-6.2 Focal point and signature. Read: screenshot and bounding boxes. Pass: the 10x10 board is the largest element and visually centred within the working composition; turn/fleet status and compact controls are visually quieter; one named signature element (for example a crafted board frame or an integrated shots/ships-remaining indicator) is present; cell states (water, hit, miss, sunk, hover, disabled, focused) are visibly distinct from one another.
- NFR-6.3 Designed states. Read: the DOM and screenshot in each state. Pass: distinct, designed renderings, not blank or raw text, for: initial/loading (before `/api/new` resolves), empty (new game, no shots yet, with a prompt to fire), error (`/api/new` or `/api/fire` fails or returns 4xx, with a visible message and a retry path), already-fired cell, and game over (win message with a new-game control). Setup states (Day-0 walkthrough, admin/user settings split) are not applicable: no setup, credentials or settings exist (justified exclusion).
- NFR-6.4 Responsive layout. Read: `document.documentElement.scrollWidth` against `clientWidth` and the board's bounding box. Pass: at a narrow check viewport and a wide check viewport (widths chosen by the plan, for example a phone width and a desktop width) `scrollWidth <= clientWidth` (no horizontal overflow), the whole board is visible, and each cell's tap target and the primary action remain reachable.
- NFR-6.5 Keyboard and focus. Read: `document.activeElement` and computed outline while pressing Tab/arrow keys/Enter. Pass: every cell and control is reachable and operable by keyboard; the focused element shows a visible indicator (non-zero outline or equivalent ring, at least 3:1 against its neighbours per WCAG 2.2 non-text contrast); focus is not lost after a shot or on new game.
- NFR-6.6 Contrast (WCAG AA). Read: computed foreground and background colours of text and state indicators in both themes. Pass: text at least 4.5:1 (large text at least 3:1); hit/miss/sunk markers are distinguishable by a shape or text cue as well as colour.
- NFR-6.7 Motion. Read: computed `transition`/`animation` properties, with `prefers-reduced-motion: reduce` emulated. Pass: motion appears only on shot outcome, state change or theme change; under reduced motion the computed animation and transition durations of those elements are 0 (or an instant equivalent) and the outcome is still shown.
- NFR-6.8 Accessible names and announcements. Read: accessibility tree. Pass: each cell has an accessible name giving its coordinates and state; shot results and game over are exposed in a live region; the board has a labelled group or grid role.
- NFR-6.9 One icon set. Read: icon elements in the DOM. Pass: all icons come from a single set (one inline-SVG style, or none), with no mixed emoji and icon fonts; icons carry accessible names or are hidden from the tree as decorative.
- Verification surface: a real browser pass (an authorized browser or local-server route) supported by committed DOM-level tests under `test/` for the state, theme and reduced-motion rules. Client logic is placed in an importable `.js` module loaded by the page, so tests can exercise it directly. A local run is not deployment evidence; deployment is out of scope (justified exclusion).

### Open items and status
- Open: NFR-1 supported Node version and NFR-4 performance and capacity targets (missing owner decision). They do not block the game rules, API or UI work; they leave those NFRs unready until decided or explicitly excluded.
- No requirement conflict was found among the request, the guides and the NFRs above.
- All entries are proposed from the request and guides; none is yet accepted by the owner and none is yet verified. Actual status and evidence are recorded separately at test and acceptance stages.
