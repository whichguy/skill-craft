## Non-functional requirements

Source and basis: the run request (single-player Battleship, Node.js HTTP server, no npm dependencies, `PORT` env var defaulting to 3000, `GET /`, `GET /api/new`, `POST /api/fire`, rules module, `node:test` tests under `test/`). No existing spec, PRD or maintained requirements were present in this folder, so every entry below is new (`add`). Status of all entries: proposed from the request; none is verified yet. No numeric latency, load, capacity or retention bound was stated in the request, so none is invented; where a number would normally appear, the entry gives an observable pass/fail line or is marked unresolved.

Operating conditions: a local, single-player, single-process game on a developer or team machine; one or a few concurrent browser tabs; in-memory game state; no authentication; no persistence beyond the process lifetime unless the request is later extended.

### NFR-1 Runtime and dependencies (compatibility, maintainability)
- Affected: `server.js`, rules module, tests.
- Requirement: the server and tests run with Node.js alone. No `npm install` step, no `node_modules`, no `dependencies` or `devDependencies` entries needed to start the server or run tests. Only Node built-in modules are imported.
- Acceptance: on a clean checkout with no `node_modules`, `node server.js` starts and `node --test` runs and passes.
- Verification: a test or script that scans `require`/`import` specifiers in `server.js`, the rules module and `test/` and fails on any non-built-in, non-relative specifier; plus the clean-checkout run above.
- Minimum Node version: unresolved. The request names none, and the version is only what the code needs, found by running it. Record the version used in the verification run; do not state a threshold in advance.

### NFR-2 Configuration and startup (operability)
- Requirement: the listening port is read from `PORT`; when unset it is 3000. An invalid `PORT` value or a port already in use makes the process exit non-zero with a one-line message naming the port, not hang or crash with an unhandled stack trace.
- Acceptance: with `PORT=<free port>` the page is reachable on that port; with `PORT` unset it is reachable on 3000; with the port occupied the process exits non-zero with the message.
- Verification: a test that starts the server on an ephemeral free port and requests `GET /`; a check of the unset default; a check of the occupied-port exit. Tests must close the server in teardown so no handle pins the event loop.
- Unresolved: the exact set of "invalid `PORT`" values (non-numeric, out of range) the server must reject versus fall back to the default. Missing decision: owner/spec choice; the default behaviour proposed is to reject and exit.

### NFR-3 API contract and input robustness (reliability, security)
- Affected: `GET /api/new`, `POST /api/fire`.
- Requirement: responses are JSON with a JSON content type. A malformed JSON body, a missing or unknown game id, a non-integer or out-of-range row or column (outside 0 to 9 on the 10x10 grid), or a repeat shot at an already-fired cell returns a 4xx JSON error body with an `error` field and does not change game state, throw, or stop the server. Firing after `gameOver` is true is rejected the same way. A request body larger than the server's read limit is rejected rather than buffered without bound.
- Acceptance: each listed bad input yields a 4xx status with a JSON `error` field, the next valid request on the same server still succeeds, and the game state is identical before and after the rejected call.
- Verification: `node:test` HTTP-level tests per bad input plus a follow-up valid request; rules-module unit tests for out-of-range and repeat shots.
- Unresolved: the body-size limit value and the exact 4xx status per case (400 versus 404 versus 409). No bound is invented; the plan must choose and record them, or the owner must.

### NFR-4 Game-rule correctness and state integrity (reliability, testability)
- Requirement: the rules live in a module the server imports, with no HTTP or DOM code in it, so they can be tested directly. The computer-placed fleet is valid on every new game: ships lie fully inside the 10x10 grid, in a straight line, and do not overlap. `result` is exactly `miss`, `hit` or `sunk`; `sunk` is returned on the shot that completes a ship; `gameOver` becomes true only on the shot that sinks the last ship and never earlier. Concurrent games do not share state.
- Acceptance: repeated new games (fleet-validity property) never produce an invalid layout; a scripted full game ends with `gameOver` true on exactly the final sinking shot; two game ids fired interleaved do not affect each other.
- Verification: `node:test` tests under `test/` run by `node --test`, covering placement validity over many generated games, each result value, sunk and game-over boundaries, and game isolation. The number of generated games is a plan choice, not a requirement stated here.
- Fleet composition (ship count and sizes): not given in the request. It is a functional decision for the main spec, flagged here because the placement and game-over checks depend on it.

### NFR-5 Privacy and secrecy of the fleet (security)
- Requirement: responses never disclose unfired ship positions. `GET /api/new` returns the game id and no layout; `POST /api/fire` returns only the result for the fired cell, `gameOver`, and information about ships already sunk if the interface needs it.
- Acceptance: no response body for any request on a game contains the coordinates of any ship cell that has not been fired at.
- Verification: HTTP-level test that inspects the full body of the new-game and fire responses for unfired ship cells.
- Excluded: authentication, authorization, TLS and retention. Reason: a local single-player game with in-memory state and no user data. Revisit only if the deliverable is exposed beyond localhost, which the request does not state.
- Game ids: unpredictability of ids is not required by the request for a single-player local game; unresolved whether ids should be unguessable. Missing decision: owner.

### NFR-6 Performance and resource use (performance, capacity)
- Requirement: no latency, throughput or concurrent-game target was requested, so no numeric bound is set.
- Observable line instead: a fire request is answered without noticeable delay in the browser, and the server does no work proportional to anything but the 100-cell grid per call. Abandoned games must not grow memory without bound.
- Unresolved: a cap or expiry policy for in-memory games (how many games, how long they live). Missing evidence/decision: owner or plan; a numeric value is not invented here. Until it is chosen, this NFR is not ready for dependent planning of game storage.
- Verification (once decided): a test that creates games past the chosen cap or age and checks the oldest are evicted and an evicted id returns the NFR-3 unknown-game error.

### NFR-7 Interface quality: a designed, polished page (usability, accessibility)
- Affected: the page served by `GET /`, titled "Battleship".
- Basis: the standing rule that a deliverable with a user interface gets a deliberately designed interface rather than unstyled scaffolding; the UI visual-direction guide ("Light expressive starting point") fills unspecified visual choices. The request states no visual constraint, existing product identity or platform convention, so the guide's starting point applies.
- Named visual reference and starting appearance (recorded here as required): the light Gemini-style look using Material 3 Expressive principles, adapted to a Battleship board. The page starts in a light theme with a dark option. Concrete treatment (exact palette values, font stack, spacing and type scale numbers, icon set choice) is chosen by the plan and recorded in the architecture decision; the criteria below are what is checked.
- Focal point and signature: the 10x10 board is the strongest element; player and turn/shot state, shots remaining or fleet status, and compact controls (new game) are secondary. One memorable visual signature, for example a crafted board frame or an integrated fleet-status indicator, with selected, disabled, hover, keyboard focus and completion states resolved in the same system.
- Observable criteria:
  1. Consistent visual system: a defined spacing scale and type scale reused across the page, a palette expressed as design tokens (CSS custom properties) with both a light and a dark theme; miss, hit and sunk are distinguishable by more than colour alone (shape, icon or text).
  2. Designed states: loading (while a new game or a shot is pending), empty (before the first shot or no game started), error (failed request, rejected shot, server unreachable, with a retry or new-game path) and success/completion (game over with outcome and a new-game action) each have a distinct, designed presentation, not a blank area or a raw alert.
  3. Responsive: no horizontal overflow at a narrow width and at a wide width; the board stays fully visible and cells remain tappable. The exact narrow and wide widths to test are a plan choice; the requirement is the absence of horizontal scroll at both.
  4. Accessibility: visible keyboard focus on every interactive cell and control; the board is operable by keyboard alone (move between cells, fire with Enter or Space); text and meaningful graphics meet WCAG 2.x AA contrast in both themes (4.5:1 for normal text, 3:1 for large text and non-text indicators); each cell exposes an accessible name with its coordinate and state (unknown, miss, hit, sunk); result and game-over changes are announced to assistive technology; native controls (buttons) are used before custom interaction code.
  5. Motion: used only where it explains a change (a shot landing, a ship sinking, a state transition), short, and disabled or reduced under `prefers-reduced-motion: reduce`.
  6. One icon set used throughout; no mixed icon styles or emoji-as-icons mixed with an icon set.
  7. Page `<title>` is exactly "Battleship".
- The accepted level is WCAG AA because the standing interface rule names it; no other level is stated or invented.
- Verification: rendered checks in a real browser where an authorized local browser exists, covering both themes, narrow and wide widths (overflow check), focus visibility, keyboard-only play of a full game, contrast measured on rendered output, and reduced-motion behaviour. Committed `node --test` tests assert what can be checked without a browser (served HTML title, theme tokens present in the stylesheet, `prefers-reduced-motion` rule present, cell accessible-name logic in a client module). Per the UI guide, non-trivial client logic (state, API client, DOM controller) belongs in importable `.js` modules loaded by the page, served by the same server, so unit tests can exercise it directly. A passing DOM or ARIA assertion alone is not an accessibility audit; if no browser is available, the rendered-check part is recorded as unverified, not N/A.
- Excluded: Day-0 unconfigured setup walkthrough, admin/operator settings versus user preferences, and host-shell embedding. Reason: the game needs no credentials, permissions, licenses or external integrations, and is a standalone page outside any host platform shell.

### NFR-8 Testability and test hygiene (maintainability)
- Requirement: tests use only `node:test` and `node:assert`, live under `test/`, run with `node --test` from the project root, and leave no open handle: every server started in a test is closed in teardown, and the run ends on its own.
- Acceptance: `node --test` exits 0 on a clean checkout and terminates without being killed.
- Verification: run `node --test` and record the exit code and that the process ended; use an explicit test timeout so a leaked handle fails fast rather than stalling.

### Conflicts and open items (carried to `summary`)
- No material requirement conflict was found in the request.
- Open, keeping dependent work unready: NFR-6 game-store cap/expiry policy (affects the game store design); NFR-3 body-size limit and status codes; NFR-2 invalid-`PORT` policy; fleet composition (functional, flagged under NFR-4). Each is an unresolved bound with the missing decision named, not a guessed number.
- Open, not blocking: minimum Node version (NFR-1), game-id unguessability (NFR-5).
