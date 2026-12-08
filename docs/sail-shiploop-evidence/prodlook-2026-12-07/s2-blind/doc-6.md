## Non-functional requirements

Source and decision basis: the current request (single-player Battleship, Node.js HTTP server, no npm dependencies, `PORT` env var default 3000, rules in a module, `node:test` tests under `test/`, run with `node --test`) plus the Requirements definition guide and the UI visual-direction guide. No existing spec, PRD or prior NFR was supplied in this folder, so there is nothing to preserve; this is a new product. Status of every entry below: proposed by the spec stage from the request, none yet verified. No numeric bound is invented; where the request and platform give none, the criterion is observable pass/fail or the bound is listed as unresolved.

### NFR-1 Runtime, dependencies and configuration (compatibility, operability)
- Operating conditions: local run of `node server.js` on a Node.js runtime that includes `node:test`; one local player.
- Requirement: the server uses only Node.js built-in modules (no `package.json` dependencies, no `node_modules` needed). It listens on the port in `PORT`, and on port 3000 when `PORT` is unset.
- Pass/fail: (a) the project has no third-party dependency entries; (b) started with `PORT=<n>` it answers `GET /` on `<n>`; started without `PORT` it answers on 3000.
- Verification: a `node:test` test that starts the server on an ephemeral `PORT` and requests `/`; a source check that every `require`/`import` resolves to a `node:` built-in or a project file. The minimum Node.js version is unresolved: the request names none, and it is only what the code actually needs, found by running it (see Unresolved U-1).

### NFR-2 Maintainability and testability (rules separate from server)
- Requirement: the game rules (fleet placement, fire resolution, sunk and game-over detection, rejection of invalid or repeated shots) live in a module the server imports, with no HTTP, DOM or timer dependence, so tests exercise it directly. The server handles routing, parsing and JSON only.
- Pass/fail: `node --test` run from the project root discovers and passes tests under `test/` covering the rules module; rules tests need no running server. The HTTP contract (`GET /`, `GET /api/new`, `POST /api/fire` with `result` of `miss`, `hit` or `sunk` and `gameOver`) has at least one test through the real server.
- Verification: `node --test` exit code 0 with tests listed; test cleanup closes servers and timers in `t.after`/`afterEach` so the process exits (run with `--test-timeout=30000`).

### NFR-3 Correctness and data integrity of game state (reliability)
- Requirement: each game id maps to its own independent state; a shot never changes another game; `gameOver` is true exactly when every ship of that game is sunk; a ship is reported `sunk` on the shot that completes it; the computer-placed fleet stays server-side and is never returned by `/api/new` or by a non-sunk fire response.
- Pass/fail: tests with two concurrent games show independent state; a full game driven to completion ends with `gameOver` true on the last sinking shot and not before; the `/api/new` body contains the game id and no ship coordinates.
- Verification: rules-module tests and server tests. The exact fleet composition and ship lengths are not stated in the request; they are a product decision recorded in the functional spec, not an NFR bound.

### NFR-4 Input robustness and error behavior (security, reliability)
- Operating conditions: the server may receive malformed, hostile or out-of-range requests even though it is a local single-player tool.
- Requirement: invalid JSON, a missing or unknown `game`, `row` or `col` that is not an integer or lies outside 0 to 9, a repeated shot at the same cell, an unknown route, and a wrong method each return a JSON or plain-text error with a 4xx status and leave game state unchanged; none crash the server process. Request bodies are parsed without `eval` or dynamic code execution. The static page is served from a fixed path, not from a client-supplied file path (no path traversal).
- Pass/fail: each listed case returns a 4xx and a following valid request still succeeds.
- Verification: server tests per case. The 4xx status for a repeated shot versus a 200 with a distinct result is a functional decision (unresolved in this stage, see U-2); the NFR is only that state is unchanged and the server stays up. A request body size limit is not specified by the request; no figure is invented (see U-3).

### NFR-5 Performance, capacity and resource limits
- Justified exclusion of numeric bounds: single-player, in-memory, one small 10x10 board. The request states no latency, throughput, concurrency or memory target and none is invented. Observable criterion only: the page is playable and each fire request returns without a user-visible wait on a local machine.
- Operating-condition note: finished or abandoned games stay in memory; whether and when they are discarded is unresolved (U-4). No load test is required.

### NFR-6 Accessibility and usability of the game page (accessibility)
- Requirement: the grid is operable by keyboard as well as pointer (each cell reachable and fireable with keyboard, with a visible focus indicator); each cell has an accessible name that includes its coordinate and state (unknown, miss, hit, sunk); shot results and game over are announced through a polite live region, not by color alone (hit, miss and sunk also differ by shape or text); text and interactive-control contrast meets WCAG 2.x AA (4.5:1 body text, 3:1 large text and UI components) in both themes; the page has a `<title>` of `Battleship`, a `lang` attribute, a viewport meta tag and a single `h1`.
- Pass/fail: scripted keyboard-only play from new game to game over is possible; contrast ratios of the palette tokens computed in a test meet the thresholds; title text equals `Battleship`.
- Verification: `node:test` DOM or string checks of served HTML and CSS tokens (title, lang, labels, live region), a computed-contrast check over the theme tokens, and a rendered browser check where an authorized local browser exists. DOM assertions alone are not a full accessibility audit; a manual or browser pass is the remaining verification (status: not yet performed).

### NFR-7 Designed, polished interface (UI quality)
Visual reference and starting appearance (recorded per the UI visual-direction guide): the light Gemini look and feel using Material 3 Expressive principles, adapted to the Battleship product (airy composition, tonal rounded surfaces, friendly precise type, a confident primary action, a restrained saturated accent, purposeful short transitions). New web UI, no explicit appearance requirement and no existing product identity: starting appearance is **light first, with a dark theme option** (honoring `prefers-color-scheme` as the initial choice with a visible manual toggle). The plan chooses the concrete treatment (exact palette, fonts, board-frame signature); the criteria below are the observable acceptance lines. The page is not unstyled scaffolding.

Observable criteria:
1. Consistent visual system: spacing and type defined as a scale of CSS custom properties (tokens), reused across the page; one palette defined as tokens with a light and a dark value set; a clear heading, label and body hierarchy; a font stack of available local fonts with fallbacks and no remote font or asset load.
2. Primary activity focus: the 10x10 board is the dominant element, with player/turn state, a fleet or ships-remaining indicator and a compact New game control subordinate to it. One memorable visual signature (for example a crafted board frame or an integrated shot/turn indicator) is present and recorded in the plan.
3. Cell states: unknown, hover, keyboard focus, miss, hit, sunk and disabled (after game over) are each visually distinct and resolved in the same system, and distinguishable without color alone.
4. Designed states: loading (while a game is starting or a shot is in flight, with input guarded against double submission), empty (before a game exists or no shots fired), error (network or server failure, invalid shot, with a retry route and the game state preserved) and success/game-over (a clear win message with a Play again action) are each present and visibly designed.
5. Responsive layout: at a narrow width (a 320 CSS px viewport) and a wide width (1280 CSS px or wider) the board and controls remain fully usable with no horizontal overflow of the page; cell tap targets stay at least 24 by 24 CSS px (the WCAG 2.2 minimum) at the narrow width.
6. Focus and contrast: visible focus states on every interactive element, never removed without replacement; WCAG AA contrast in both themes (see NFR-6).
7. Motion: only short transitions that explain a change (a shot landing, a state change); under `prefers-reduced-motion: reduce` the animation and transitions are removed or reduced to instant state changes.
8. One icon set: all icons (if any) come from a single consistent set, inline and self-contained (no external icon or font request); a text or shape-only design counts if it is consistent.
9. Self-contained delivery: the page loads with no external network request.

Verification: committed `node:test` checks of the served HTML and CSS (tokens exist, both themes defined, `prefers-reduced-motion` rule present, title, viewport meta, no external URLs), a computed-contrast check, and a rendered browser check at 320 and 1280 widths in light and dark themes, including keyboard focus and the empty, loading, error and game-over states, where an authorized local browser exists. Status: not yet performed. Client logic that is non-trivial (state, API client, DOM controller) lives in importable `.js` modules loaded with `<script src>` or `type="module"` so tests can reach it; this serves the NFR-2 testability goal and is a plan-stage choice, not a bound.

### NFR-8 Security and privacy of the page (security, privacy)
- Requirement: no user data is collected, stored beyond in-memory game state, or sent to a third party; no cookies, analytics or external scripts; shot results are inserted into the page as text, not as unescaped HTML. Server binding to localhost only versus all interfaces is unspecified by the request (U-5).
- Pass/fail: the page makes no request to any origin other than the serving host; no use of `innerHTML` with server data.
- Verification: the self-contained check in NFR-7(9) and a source check.

### Justified exclusions
- Availability, durability, backup, recovery and release or rollback constraints: excluded; an in-memory single-player local game with no persistence, accounts or deployment target in the request. No fictional persistence or migration is added.
- Authentication and authorization, retention, compliance: excluded; single-player, no accounts, no personal data (see NFR-8).
- Internationalization and multi-language: excluded; the request gives English text only.
- Cross-browser version matrix: no supported browser list is given in the request (U-6); the criterion is a current evergreen browser, which is a proposed target, not an accepted one.

### Unresolved
- U-1 Minimum supported Node.js version: missing evidence is the lowest version on which the server and `node --test` actually run; decide after running. Does not block the spec; does not make the version a mandate.
- U-2 Behavior on a repeated shot at the same cell (4xx error versus 200 with a repeated result): a functional decision for the functional spec; the NFR-4 state-unchanged criterion holds either way.
- U-3 Maximum request body size: no figure given and none invented; ask the owner or record that no limit is applied for this local tool.
- U-4 Lifetime and eviction of finished or abandoned games in memory: needs an owner decision; no bound invented.
- U-5 Listening interface (loopback only versus all interfaces): needs an owner decision; a local-only default is the safer proposal, not accepted.
- U-6 Supported browsers and devices: needs an owner decision; proposed target is a current evergreen browser at 320 to 1280+ CSS px widths.

None of these unresolved items is a material requirement conflict; none keeps dependent work unready, except that U-2 must be settled in the functional spec before the fire-endpoint tests are written. No requirement conflict was found between the request and the guides.
