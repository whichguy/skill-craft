## Non-functional requirements

Source and decision basis: the run request (single-player Battleship, Node.js HTTP server, no npm dependencies, PORT env var default 3000, GET /, GET /api/new, POST /api/fire, rules module, `node --test` tests under test/), the Requirements definition guide, and the UI visual-direction guide. No existing spec, PRD or architecture document was supplied in this folder, so there is no preserved NFR to carry forward (baseline: new product, nothing to preserve or retire).

Operating conditions: one local player per game, a local or small-team process, in-memory game state, a modern evergreen desktop or mobile browser, Node.js as installed on the build host. No load, availability, retention or latency target is stated by the request.

Visual reference and starting appearance (recorded per the UI guide): the light Gemini look with Material 3 Expressive principles, adapted to a Battleship board. Start light, with a dark option (OS `prefers-color-scheme` honored, plus a visible toggle). The plan chooses the concrete palette, type and board-frame treatment. The visual signature is a crafted board frame with an integrated turn and fleet-status indicator. The primary activity (the enemy grid, shot results, fleet status) gets the strongest position and weight; supporting information is quieter.

### NFR-1 Zero npm dependencies and runtime compatibility
- Requirement: `server.js` and the rules module use only Node.js built-in modules. There is no `package.json` dependencies entry and no `node_modules`.
- Operating condition: any Node.js version that supports `node:test` and `node --test`; the minimum is whatever the code needs, found by running it, not a mandated threshold.
- Acceptance: `node server.js` starts with no install step; a check of the repository finds no non-built-in `require`/`import` specifier in the server or rules code (a script reads every import specifier and each must be a `node:` built-in or a relative path).
- Verification: scripted import-specifier scan, plus starting the server from a clean checkout.

### NFR-2 Configurable port
- Requirement: the server listens on the port in the `PORT` environment variable, default 3000.
- Acceptance: with `PORT=<free port>` set, GET / on that port returns HTTP 200; with `PORT` unset, GET / on port 3000 returns HTTP 200 (when 3000 is free).
- Verification: automated test that spawns the server with each setting and requests `/`.

### NFR-3 API contract and input robustness
- Requirement: `GET /api/new` returns JSON containing a game id. `POST /api/fire` with `{"game", "row", "col"}` returns JSON with `result` in {`miss`, `hit`, `sunk`} and boolean `gameOver`, true once every ship is sunk.
- Requirement: invalid input (unknown game id, row or col outside 0 to 9, non-integer values, malformed JSON, a cell already fired at, a fire after game over) gets a 4xx JSON error and never crashes the server or changes game state.
- Acceptance: for each invalid case listed, the response status is 4xx, the body parses as JSON with an error message, and a following valid request on the same server still succeeds.
- Verification: node:test tests against the rules module and an HTTP-level test against the running server.

### NFR-4 Game integrity and fairness
- Requirement: the computer fleet is placed legally (ships inside the 10x10 grid, no overlap, no out-of-bounds) and ship positions are never sent to the client before they are hit or sunk.
- Acceptance: across a set of generated games, each fleet passes a placement-validity check; no `/api/new` or `/api/fire` response body contains the coordinates of unhit ship cells.
- Verification: node:test tests on the rules module (placement validity, hit/miss/sunk transitions, game-over) and an HTTP-level response-body inspection.
- Unresolved (needs an owner decision, no bound invented): the exact fleet composition (ship count and lengths) and whether the placement is seeded or random are not specified by the request. The plan picks the classic fleet unless told otherwise, and tests must not depend on a specific random layout.

### NFR-5 Testability and maintainability
- Requirement: game rules live in a module the server imports. The UI holds no duplicated rules. Tests live under `test/` and pass with `node --test`.
- Acceptance: `node --test` exits 0; the rules module is imported by `server.js`; the browser code decides nothing about hit, miss, sunk or game over, and takes those only from API responses.
- Verification: run `node --test`; a check that `server.js` requires the rules module; a rendered-browser check that a mocked API response drives the displayed result.

### NFR-6 Performance and capacity
- Status: a numeric latency, throughput or concurrent-game bound is unresolved and not invented. The request gives none. Missing evidence: an owner target. This is a small local game, so no load-test system or service availability target is required.
- Observable line used instead: on the build host, GET /api/new and POST /api/fire return within the test runner's default timeout during `node --test`, and a full 100-cell game plays through without a server error.

### NFR-7 Security and privacy
- Requirement: no authentication, accounts or personal data are collected. Game ids are not sequential guessable integers (opaque identifiers); one game's id cannot read or modify another's state except by presenting that id.
- Requirement: the HTML page is served with `Content-Type: text/html`, JSON endpoints with `application/json`, and static serving cannot read files outside the intended assets (path traversal returns 4xx or 404).
- Acceptance: a request for `/../server.js` or an encoded variant returns 4xx or 404 and not the file; two consecutive `/api/new` ids differ and are not consecutive small integers.
- Verification: HTTP-level test.
- Justified exclusion: no retention, compliance, encryption or rate-limit requirement is stated for a local single-player game; recorded as excluded, not as unknown.

### NFR-8 Designed, polished user interface (UI deliverable: GET / page titled "Battleship")
The page must be a deliberately designed interface, not unstyled scaffolding. Each criterion below is its own acceptance line. A check reads it from the rendered page in a real browser, and reading the source confirms none of them. Check widths are proposed verification conditions: a narrow viewport of 360 px and a wide viewport of 1280 px.

- NFR-8.1 Consistent visual system: rendered computed styles show a consistent spacing scale and type scale. Spacing values on the board, panels and controls come from one small defined set, and heading, body and label sizes come from one defined set. Pass: the page defines these as CSS custom properties, and the computed `font-size`/`padding`/`gap` values read from the rendered elements belong to that set; the document `<title>` is exactly "Battleship".
- NFR-8.2 Light and dark themes: the page renders light by default with no stored preference, and dark when `prefers-color-scheme: dark` is emulated or the toggle is used. Pass: the computed `background-color` of the page body differs between the two themes, the board cells, hit, miss and sunk markers are visible in both, and the toggle has an accessible name and reflects its state with `aria-pressed` or equivalent.
- NFR-8.3 Designed states: each of these states renders its own visible treatment, and a screenshot of each differs from the others. Pass for each: empty or pre-game (board with a start or new-game prompt and no raw placeholder text), loading (a visible indicator while `/api/new` or `/api/fire` is pending, shown by delaying the response in the check), error (a visible, readable message in the page, not only a console error, when the API fails or returns 4xx, with a retry or new-game action), success (a distinct game-over view showing win and a play-again control).
- NFR-8.4 Responsive layout: at 360 px and 1280 px viewport widths, `document.documentElement.scrollWidth` is no greater than `clientWidth` (no horizontal overflow), the full 10x10 grid is visible and every cell's tap target is reachable, and the primary board is the largest element on screen at both widths.
- NFR-8.5 Visible focus and keyboard operation: every interactive control, including every board cell, is reachable by Tab or arrow keys and operable by Enter or Space. Pass: the focused element shows an outline or ring whose contrast against its adjacent colors is at least 3:1, and a keyboard-only run can fire at a cell and start a new game.
- NFR-8.6 WCAG AA contrast: computed text-to-background contrast is at least 4.5:1 for normal text and at least 3:1 for large text and for UI component boundaries, in both light and dark themes. Pass: an automated contrast check (for example axe-core run in the browser check, or computed-color ratios) reports no AA contrast violation in either theme. Hit and miss are not conveyed by color alone: each also carries a text, shape or label difference, and each cell has an accessible name stating its coordinates and state.
- NFR-8.7 Motion only where it explains change: shot-result and state transitions may animate briefly. Pass: with `prefers-reduced-motion: reduce` emulated, computed `animation-duration` and `transition-duration` of the animated elements are 0s (or the animation is replaced by a non-motion change), and no animation runs on idle elements.
- NFR-8.8 One icon set: any icons (hit, miss, sunk, theme toggle) come from a single consistent set. Pass: all icons in the rendered page share one style and source (inline SVG set or one icon font), with no emoji mixed with SVG icons, and no external network request is made for icons (the no-dependency rule holds).
- NFR-8.9 Visual direction recorded and visible: the rendered page shows the light Gemini and Material 3 Expressive character, meaning a luminous tinted light canvas, softly rounded tonal surfaces with a smaller-radius control shape, one restrained saturated accent, a humanist or geometric sans-serif from local font stacks with fallbacks (no web-font download), and the crafted board frame with an integrated turn and fleet indicator. Pass: a reviewer reading a rendered screenshot can point to the focal board, the type hierarchy (title, status, labels), the tonal surfaces and the signature element. The concrete palette, radius values and fonts are chosen in the plan's UI design record and are not fixed here.
- Verification for NFR-8: a real-browser check (Playwright or equivalent where an authorized browser route exists) plus committed DOM tests under `test/` that run with `node --test` where they need no extra dependency. Because the project forbids npm dependencies, any browser-automation tooling is a development-time aid outside the shipped dependency set. If no browser route is available, that is an unresolved verification gap, not N/A.
- Unresolved (blocks only the browser-dependent verification, not the build): which browser-automation tool and authorized route will be used to run the rendered checks.

### Open conflicts and dependent readiness
- No material conflict between requirements was found. Possible tension, recorded and not resolved by invention: "no npm dependencies" versus rendered-browser and automated contrast checks in NFR-8. Resolution proposed: such tooling is dev-time only, never listed in the shipped dependencies, and the `node --test` suite covers what it can without it. Open until the plan confirms the route.
- Unresolved targets (missing decision or evidence): NFR-4 fleet composition and placement seeding; NFR-6 numeric performance bound; NFR-8 browser-check tooling. Work depending on these is not ready until they are settled or explicitly accepted as proposed defaults.
