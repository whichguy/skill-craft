## Non-functional requirements

Source and basis: the current request (single-player Battleship, Node.js HTTP server, no npm dependencies, `node --test` tests under `test/`). No existing spec, PRD or product identity was supplied, so this is a new product and a new web UI. Nothing here is an invented SLA, load figure or budget; where the request gives no bound, the entry is an observable acceptance line, a justified exclusion, or an unresolved item.

### NFR-1 Dependencies and runtime (compatibility, maintainability)
- Operating condition: `node server.js` on a stock Node.js install with no `npm install` step.
- Required response: the server and tests use only Node built-in modules; no `package.json` dependencies are needed to run or test.
- Acceptance: with no `node_modules` present, `node server.js` starts and `node --test` runs and passes. A check reads `package.json` (if present) and the `require`/`import` specifiers of `server.js`, the rules module and `test/`; every specifier is a `node:` built-in or a relative path.
- Verification: scripted dependency scan plus a clean-folder run.
- Minimum Node version: unresolved. The request names none. The check records the Node version used (missing evidence: owner's target version). Node's `node:test` runner is the only platform floor known from the request.

### NFR-2 Port configuration (operability)
- Operating condition: `PORT` environment variable set, unset or invalid.
- Acceptance: with `PORT=<n>` the server listens on `<n>`; with `PORT` unset it listens on 3000. A check starts the server both ways and requests `GET /` on the expected port and reads status 200.
- Behavior for an invalid `PORT` value (non-numeric, out of range): unresolved. The request does not define it; a decision is needed before the plan treats it as tested.
- Verification: black-box server start in a test or script, with the server closed in teardown.

### NFR-3 API contract and input robustness (reliability, security)
- Operating condition: any client request, including malformed ones.
- Acceptance lines, each read from the HTTP response:
  - `GET /api/new` returns status 200, `Content-Type` containing `application/json`, and a body with a game id.
  - `POST /api/fire` with a valid game id and in-range `row`/`col` (0 to 9 on the 10x10 grid) returns JSON whose `result` is exactly one of `miss`, `hit`, `sunk`, and a boolean `gameOver`.
  - `gameOver` is `true` on the response that sinks the last ship and `false` before it.
  - A malformed JSON body, an unknown game id, a non-integer or out-of-range `row`/`col`, or a repeated shot at the same cell returns a 4xx status with a JSON error body and does not change game state or crash the server. A check sends each case, then a valid request, and reads that the server still answers.
  - An unknown path returns 404.
- Request body size limit: unresolved. The request gives none; the plan must choose or record an exclusion. Not invented here.
- Verification: black-box HTTP tests plus rules-module unit tests under `test/`.

### NFR-4 Game integrity (reliability, data integrity)
- Operating condition: a new game created by `GET /api/new`.
- Acceptance: the computer-placed fleet lies fully inside the 10x10 grid, ships do not overlap, and a ship has the same cells for the whole game. A rules-module test places fleets repeatedly and reads every placement against these conditions. Two games started from separate `GET /api/new` calls do not share state: firing in one leaves the other's board unchanged.
- Fleet composition (ship count and lengths): taken from the standard Battleship set unless the plan records a different choice; the request does not fix it. The chosen fleet is recorded in the spec's functional section, not invented here.
- Verification: `node --test` unit tests on the rules module; the server uses that module (a test or source read confirms the server imports it and holds no duplicate rules).

### NFR-5 Testability (maintainability)
- Acceptance: `node --test` run from the project root exits 0 and reports at least one passing test for each of: fleet placement validity, miss, hit, sunk, repeated shot, out-of-range shot, game over. Client logic that is not trivial lives in an importable `.js` file served by the server, so it can be tested directly (UI guide).
- Verification: run `node --test` and read the exit code and per-test report. Test servers and timers are closed in teardown so the process exits.

### NFR-6 Performance, capacity, availability, durability, retention
- Justified exclusion, scoped as a local single-player toy with no stated workload: no latency, throughput, concurrency, uptime or durability target is set, because the request gives none and none is invented. Game state may be held in process memory and lost on restart; this is recorded as accepted behavior, not a defect.
- Unresolved, only if the owner wants one: a bound on the number of concurrent or retained games (unbounded in-memory growth is possible). Missing decision: owner's expected usage. Until decided this does not block the spec, and the plan may add a documented cap only with an owner decision.
- Security and privacy: no accounts, no personal data and no authentication are in scope. The game id must not be guessable from another game's id by simple increment: acceptance is that two ids from consecutive `GET /api/new` calls differ in more than a trailing counter (a check reads both ids). Exact entropy bound: unresolved, not invented.

### NFR-7 Designed, polished interface (usability, accessibility)
Applies to the page served at `GET /` titled "Battleship". This is a new graphical web UI, so the UI visual-direction guide's light expressive starting point fills unspecified visual choices. The request states no visual constraint, product identity or platform convention that takes precedence.

- Named visual reference: the light Google Gemini look and feel using Material 3 Expressive principles (airy composition, tonal rounded surfaces, friendly precise type, a confident primary action, a restrained saturated accent, purposeful short transitions), adapted to a naval Battleship identity. It sets no toolkit, exact palette or layout.
- Starting appearance: light first, with a dark option. The plan chooses the concrete treatment (palette values, type scale, spacing scale, shape radii, the board frame and its signature) and records it in the architecture/design decision. Nothing visual is fixed by this spec beyond the criteria below.
- Focal point and signature: the 10x10 enemy board is the strongest element; player turn/shot state and a compact new-game control are secondary. One memorable visual signature (for example a crafted board frame or an integrated turn indicator) is chosen by the plan.
- Unsupported-by-source rule: each line below is checked on the rendered page in a real browser, not by reading the source.

Acceptance lines (what a check reads from the rendered interface, and the passing value):
1. Consistent visual system: computed styles of the page's text, buttons and cells draw from a small set of tokens. A check reads every distinct `font-size` and `padding`/`margin`/`gap` value and passes if each belongs to the declared scale (a short, fixed list recorded by the plan), and the body font resolves to a named sans-serif stack with a generic fallback.
2. Light and dark themes: with `prefers-color-scheme: light` the page background is light (relative luminance of the body background above that of the body text); with `prefers-color-scheme: dark` it is dark (luminance below the text). A visible theme control, if provided, switches between them. Both themes pass line 5.
3. Designed states, each reachable and visible: loading (shown while `GET /api/new` or `POST /api/fire` is pending, with text or an indicator), empty (before a game starts, a prompt to start rather than a blank grid), error (a failed or rejected request, for example a 4xx or a stopped server, shows a visible readable message and the board stays usable or recoverable), and success/game over (a distinct win state naming the outcome, with a way to play again). A check forces each state (for example by stalling or failing the request) and reads that its message text is in the DOM and visible.
4. Responsive layout: at viewport widths 360 px and 1280 px, `document.documentElement.scrollWidth` is at most `clientWidth` (no horizontal overflow), the full 10x10 grid is visible, and every cell is at least 24 by 24 CSS px. The 360 px and 1280 px widths are check conditions chosen as representative narrow and wide viewports, not product targets from the request.
5. Focus and contrast (WCAG AA): every interactive element (each grid cell, the new-game control and any theme control) is reachable by Tab, shows a visible focus indicator (non-zero outline or equivalent, contrast at least 3:1 against its adjacent colors), and is operable by Enter or Space. Text contrast is at least 4.5:1 (3:1 for large text), and hit, miss and sunk markers differ by more than color alone (shape, glyph or label), so they remain readable without color. A check computes contrast from the rendered colors in both themes.
6. Accessible names and status: each cell has an accessible name giving its row, column and state (unfired, miss, hit, sunk), and the result of each shot is announced in an `aria-live` region whose text matches the API result.
7. Motion: transitions and animations (for example shot markers, state changes) have duration below 500 ms, only run where they explain a change, and are disabled or reduced under `prefers-reduced-motion: reduce`. A check emulates that setting and reads computed `animation-duration` and `transition-duration` as 0 s (or negligible) on every animated element.
8. One icon set: all icons or markers on the page come from one family (one inline SVG set or one glyph set), with no mixed families. A check lists the icon elements and reads that they share one source and style.
9. Not unstyled scaffolding: the page's computed styles differ from browser defaults for body font, button appearance and grid cell appearance; a screenshot at 360 px and 1280 px, light and dark, is retained as evidence for review.

- Verification: a real-browser check at the two widths and both color schemes with reduced-motion emulation, plus committed DOM/unit tests for client logic. If no authorized browser is available, that is recorded as missing test access, not as N/A, and it keeps the UI acceptance unready.
- Not a requirement: a UI toolkit, a CSS framework or a bundler. NFR-1 forbids npm dependencies, so styles and scripts are plain files served by the Node server.

### Open items and conflicts
- No material requirement conflict was found among the request, the stage rules and the guides.
- Unresolved bounds (not invented): minimum Node version (NFR-1), invalid `PORT` behavior (NFR-2), request body size limit (NFR-3), game-count or retention cap and game-id entropy (NFR-6). Each needs an owner decision or evidence; none blocks the functional spec, but each keeps its own check marked unready until decided.
