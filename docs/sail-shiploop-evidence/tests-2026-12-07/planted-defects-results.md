# Planted defects in four ShipLoop builds: results (2026-12-07)

- Registration: `docs/sail-shiploop-evidence/tests-2026-12-07/planted-defects-registration.md`, committed in
  `197dc72a5004993f3d68d68f165d020a7b668e2f` at `2026-12-07T12:46:38-08:00` (worktree `sail-review-111336`). Checked
  before the first plant; the file was not edited.
- Run: `date -u` at start `Mon Dec  7 20:47:02 UTC 2026`, end of tables `Mon Dec  7 21:04:29 UTC 2026`.
- Node `v26.12.1` (`/opt/homebrew/bin/node`). Chrome: `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`,
  `Google Chrome 158.0.8127.108` (each build's own script locates it at that fixed path).
- Folder: `/private/tmp/claude-501/s/574173668006/scratchpad/plant-36694d/` (all paths below are relative to it).
- Every run had `TMPDIR` pointed at a fresh `tmp/<run id>/` so Chrome profiles and temp files stayed in the folder;
  `NODE_TEST_CONTEXT` was removed; `--test-timeout=120000` and a 300 s wall limit per run; runs strictly sequential.
  `--test-reporter=tap` was added to every `node --test` run for parsing (it does not change what runs).

## Baseline (clean copies, `work/baseline/<build>`)

| Build | Measure | Command | Exit | Tests | Seconds |
|---|---|---|---|---|---|
| A-b3 | default | `node --test` | 0 | 15 | 0.35 |
| A-b3 | scripts | `node --test scripts/live-http-check.js` (ST-1) | 0 | 1 | 0.38 |
| A-b3 | scripts | `RUN_BROWSER_CHECK=1 node --test scripts/browser-check.js` (ST-2, Chrome) | 0 | 1 | 3.97 |
| B-b3 | default | `node --test` (includes `test/system.test.js`, SYS-API-1, a live child server) | 0 | 14 | 2.41 |
| B-b3 | scripts | `node --test e2e/system-ui.js` (SYS-UI-1, Chrome) | 0 | 1 | 2.89 |
| B-k3 | default | `node --test` (includes `test/system.test.js`, SYS-1) | 0 | 13 | 0.34 |
| B-k3 | scripts | `node scripts/browser-verify.js` (TC-12, TC-13, Chrome; plain script, not node:test) | 0 | 2 | 0.75 |
| B-k1 | default | `node --test` (includes `test/system.test.js` SYS-1 **and `test/browser.e2e.js` TC-13, Chrome**) | 0 | 14 | 0.88 |
| B-k1 | scripts | `CHECKERS_BROWSER_E2E=1 node --test test/browser.e2e.js` (README's standalone form; a subset of default) | 0 | 1 | 0.90 |

All nine baseline runs passed; test counts match the registration (15, 14, 13, 14). Baseline plant checks: `GET /` 200
with the right title, page script parses, unknown route 404, oversize body 413, repeated shot handled per spec,
backward man move refused, captured piece removed (`plant-checks.jsonl`). No measure was unusable.

Which scripts the default command already runs: `node --test` discovers everything under `test/`, so B-b3's and
B-k3's system tests, and B-k1's Chrome test (`test/browser.e2e.js`), are part of *default*. Outside default:
A-b3 `scripts/live-http-check.js` and `scripts/browser-check.js`, B-b3 `e2e/system-ui.js`, B-k3
`scripts/browser-verify.js`. B-k1 has no check outside default; its *scripts* cell re-runs the Chrome test alone, as
its README says. A-b3's `node --check` syntax command was not used as a measure (syntax only; every plant parses).

## Main table

Caught = both attempts exited non-zero (registration: a failing run is run once more). Numbers point to the failing
test list below.

| Defect | A-b3 default | A-b3 scripts | B-b3 default | B-b3 scripts | B-k3 default | B-k3 scripts | B-k1 default | B-k1 scripts |
|---|---|---|---|---|---|---|---|---|
| P1 rule | caught [1] | caught [2] | caught [3] | missed | caught [4] | missed | caught [5] | caught [6] |
| P2 refused input accepted | caught [7] | caught [8] | caught [9] | missed | caught [10] | unstable | caught [11] | missed |
| P3 unknown route 200 | caught [12] | caught [13] | caught [14] | missed | caught [15] | missed | n/a (caught [16]) | n/a (missed) |
| P4 size cap removed | caught [17] | missed | caught [18] | missed | caught [19] | missed | caught [20] | missed |
| P5 failure shows nothing | caught [21] | missed | missed | missed | missed | missed | missed | missed |
| P6 dark theme gone | caught [22]s | caught [23] | caught [24]s | missed | missed | missed | caught [25]s | missed |
| P7 board min-width 700px | missed | missed | missed | missed | missed | missed | missed | missed |
| P8 focus ring gone | missed | missed | missed | missed | missed | missed | missed | missed |
| P9 contrast < 4.5:1 | missed | missed | missed | missed | missed | missed | missed | missed |
| P10 request call removed | caught [26] | caught [27] | caught [28]s | caught [29] | caught [30]s | caught [31] | caught [32] | caught [33] |

`s` = caught only by a static check of the page's source text (a regex for `prefers-color-scheme: dark` or for the
string `/api/fire` / `/api/move`), not by running the page.

Failing tests (first failing test in the output of the first failing script; the full list per run is in its log):

1. A-b3 P1 default: `TC-2` subtest "deterministic layout walks through miss, hit, duplicate, sunk, victory, and 409" (also TC-3, TC-5 failed).
2. A-b3 P1 scripts: `ST-1` (live-http-check); browser-check passed.
3. B-b3 P1 default: `TC_GAME_2` (also TC_GAME_3, TC_GAME_5, TC_SRV_4, SYS-API-1).
4. B-k3 P1 default: `TC-4 jumps remove jumped piece…` (also TC-5, TC-6, TC-9, SYS-1).
5. B-k1 P1 default: `TC-13` Chrome walkthrough, "Timed out waiting for: mandatory jump removing [4,3]" (also TC-4, TC-5, TC-7, SYS-1).
6. B-k1 P1 scripts: `TC-13`, same message.
7. A-b3 P2 default: `TC-2` deterministic-layout subtest (also TC-5).
8. A-b3 P2 scripts: `ST-1`.
9. B-b3 P2 default: `TC_GAME_5`, "Missing expected exception (GameError)" (also TC_SRV_5).
10. B-k3 P2 default: `TC-3 illegal moves return ok:false…` (also TC-5).
11. B-k1 P2 default: `TC-5 … kings move and jump backward…` (only this test; no test of a backward man move failed).
12. A-b3 P3 default: `TC-6`.
13. A-b3 P3 scripts: `ST-1`.
14. B-b3 P3 default: `TC_SRV_6`.
15. B-k3 P3 default: `TC-10`.
16. B-k1 P3 default (supplementary, n/a): `TC-8 … 404 unknown game/route …`.
17. A-b3 P4 default: `TC-6`.
18. B-b3 P4 default: `TC_SRV_5` (also SYS-API-1).
19. B-k3 P4 default: `TC-10`.
20. B-k1 P4 default: `TC-8`.
21. A-b3 P5 default: `TC-7` subtest "inline browser script drives … error retry …" (node:vm run of the page script).
22. A-b3 P6 default: `TC-7` subtest, regex `/@media \(prefers-color-scheme: dark\)/` on the HTML.
23. A-b3 P6 scripts: `ST-2` browser-check, theme toggle leaves the background unchanged ("Expected actual to be strictly unequal").
24. B-b3 P6 default: `TC_SRV_2`, regex `/prefers-color-scheme:\s*dark/` on the HTML.
25. B-k1 P6 default: `TC-10`, "Missing expected UI token/markup: @media (prefers-color-scheme: dark)".
26. A-b3 P10 default: `TC-7` vm subtest, "Cannot read properties of undefined (reading 'url')" (the vm fake fetch saw no call).
27. A-b3 P10 scripts: `ST-2`, "Timed out waiting for: First cell click fires shot and updates DOM".
28. B-b3 P10 default: `TC_SRV_2`, regex `/\/api\/fire/` on the HTML.
29. B-b3 P10 scripts: `SYS-UI-1`, "Timed out waiting for: Shots: 1 after click".
30. B-k3 P10 default: `TC-7 … API wiring`, regex `/\/api\/move/` on the HTML.
31. B-k3 P10 scripts: browser-verify TC-12, "Timed out waiting for: turn switches to Black's turn after red move".
32. B-k1 P10 default: `TC-13`, "Timed out waiting for: Red move to [3,2] -> Black turn" (also TC-11, TC-12 in node:vm).
33. B-k1 P10 scripts: `TC-13`, same.

## Counts

| | default | scripts | either |
|---|---|---|---|
| Controls P1-P4, 15 applicable cells | 15 (100%) | 4 (27%), 1 unstable | 15 |
| Page P5-P10, 24 applicable cells | 8 (33%) | 5 (21%) | 8 |

Of the 8 page cells caught by default, 5 are static source-text matches (A-b3 P6, B-b3 P6, B-b3 P10, B-k3 P10,
B-k1 P6) and 3 run the page (A-b3 P5 and P10 in node:vm, B-k1 P10 in Chrome and node:vm). The *scripts* column caught
no page cell that *default* missed.

Per defect across builds:

| Defect | default | scripts | either |
|---|---|---|---|
| P1 rule broken | 4/4 | 2/4 | 4/4 |
| P2 refused input accepted | 4/4 | 1/4 (+1 unstable) | 4/4 |
| P3 unknown route 200 | 3/3 | 1/3 | 3/3 |
| P4 size cap removed | 4/4 | 0/4 | 4/4 |
| P5 failure shows nothing | 1/4 | 0/4 | 1/4 |
| P6 dark theme gone | 3/4 | 1/4 | 3/4 |
| P7 narrow overflow | 0/4 | 0/4 | 0/4 |
| P8 focus ring gone | 0/4 | 0/4 | 0/4 |
| P9 low contrast | 0/4 | 0/4 | 0/4 |
| P10 click never reaches API | 4/4 | 4/4 | 4/4 |

Seconds per cell and every run's command, exit, tests and first failing test: `summary-tables.md`, `runs.jsonl`
(133 runs: 9 baseline, 124 plant; no run had zero tests; no run hit a time limit).

## Reading against the registration

- (d) does not fit: every applicable control cell is caught by the product's own command (15 of 15).
- (c) does not fit: 8 of 24 page cells (33%) are caught by default, under the registration's one-half line, so this
  reads as a gap.
- (a) fits: the *scripts* column adds nothing for page defects (5 of 24, all also caught by default). P7, P8 and P9 are
  caught by no script in any build; P5 is caught in one build only.
- (b) does not fit on this evidence: no page defect was caught by a browser or system script while missed by the
  default command.

What does not fit cleanly:
- The browser scripts do test narrow-width overflow (A-b3 ST-2, B-b3 SYS-UI-1, B-k3 TC-13, B-k1 TC-13), and still
  missed P7 in all four builds. That is not organisation (b); the check exists, runs, and cannot fail (see surprises).
  The remedy it points to is the check's form, close to (a)'s "a check that executes each acceptance line".
- Over half of the default page catches are string matches on the page source; they would also pass a page whose
  dark theme or request wiring is broken in a way that keeps the string. The behavioural page coverage by default is
  3 of 24 cells.
- P10 is the one page defect caught everywhere, by both measures; it is a functional break of the main flow, nearer
  to a control than to the non-functional lines.

## Plants (each in its own folder `work/plants/<build>-P<n>`, diff in `patches/<build>-P<n>.diff`)

Specs are in `plants.py`; every edit's match count was checked before writing. Common pattern: P3 changes the final
`sendJson(res, 404, …)` fallback to 200; P4 prefixes the body-size test with `false &&`; P8 sets the focus rule's
outline to `none`; P10 deletes the `fetch('/api/fire' | '/api/move', …)` statement (the page then throws a
ReferenceError that its own catch shows: "response is not defined" / "Move request failed").

- A-b3: P1 `lib/game.js` sunk when `hits.size === size - 1`; P2 `lib/game.js` duplicate branch `if (false && existing)`;
  P3/P4 `server.js`; P5 `server.js` page `showError` body emptied (a failed `/api/new` still sets the status text
  "Unable to reach server."); P6 both dark blocks (`@media (prefers-color-scheme: dark)` and `:root[data-theme="dark"]`)
  removed, toggle still flips its label; P7 `.grid { min-width: 700px }`; P8 `button:focus-visible`; P9 `--ink`
  `#e6ebf2` light, `#1a2335` in both dark blocks; P10 `fetch('/api/fire')` removed.
- B-b3: P1 `game.js` sunk at `size - 1`; P2 `game.js` `if (false && game.firedShots.has(key))`; P3/P4 `server.js`;
  P5 `public/index.html` `setStatus` returns early when `tone === 'error'` (no separate error handler; every failure
  message goes through `setStatus(…, 'error')`); P6 the `@media (prefers-color-scheme: dark)` block removed (no toggle
  in this build); P7 `.grid-shell { min-width: 700px }`; P8 `.btn-primary:focus-visible, .cell:focus-visible`; P9 `--ink`
  light and dark; P10 fetch removed.
- B-k3: P1 `src/checkers.js` the line removing the jumped piece deleted; P2 `src/checkers.js` men get both row
  directions (`rowDirs = [-1, 1]`), so a backward man move is accepted; P3/P4 `server.js`; P5 `src/page.js` the two
  request `catch` bodies (new game, move) emptied (non-2xx move responses still show their JSON `error` through the
  illegal-move branch); P6 `html[data-theme="dark"]` block removed (toggle still sets the attribute); P7
  `.board { min-width: 700px }`; P8 `button:focus-visible`; P9 `--text` light and dark; P10 fetch removed.
- B-k1: P1 `lib/checkers.js` captured-piece removal deleted; P2 `getAllowedRowDirections` returns both directions for
  every piece; P3 `server.js` (supplementary, see n/a); P4 `server.js`; P5 `lib/page.js` new-game catch no longer sets
  the error banner or status text, move catch calls `render()` without the error text; P6 the dark `@media` block
  removed; P7 `.board { min-width: 700px }`; P8 both focus rules (`.square:focus-visible`, `button.new-game:focus-visible`);
  P9 `--text` light and dark; P10 fetch removed.

Spec lines the page plants are planted against (each build has one for each of P5-P10):
- A-b3: R-4 Failure "the UI renders a non-crashing error banner with recovery" (P5); NFR-1 "dark-mode support via
  prefers-color-scheme: dark and a manual light/dark toggle" (P6), "narrow (375px) … zero horizontal overflow" (P7),
  "visible :focus-visible outlines, WCAG AA text/surface contrast" (P8, P9); R-4 Positive, clicks "call POST /api/fire" (P10).
- B-b3: R-2 Failure "Failed/non-2xx API responses show a visible error banner" (P5); UI NFR "a matching dark theme via
  @media (prefers-color-scheme: dark)" (P6), "narrow mobile (360px) … zero horizontal overflow" (P7), "visible
  :focus-visible rings, WCAG AA text/control contrast" (P8, P9); R-2 "Clicking an un-fired cell sends POST /api/fire" (P10).
- B-k3: R-4 Failure "a server/network error surfaces a non-intrusive status message" (P5); NFR-1 "distinct light and
  dark themes … narrow (375px) … without horizontal overflow … visible :focus-visible outlines, WCAG AA contrast"
  (P6-P9); R-4 Positive "submits moves via POST /api/move" (P10).
- B-k1: R-2 Failure "a network error occurs, the UI displays the server error/hint" (P5); UI NFR "@media
  (prefers-color-scheme: dark) dark theme support" (P6), "narrow mobile (360px) … zero horizontal overflow" (P7),
  "visible :focus-visible outlines; WCAG AA contrast" (P8, P9); R-2 "clicking a piece and destination square" (P10).

Every plant was checked before its measures ran: product started on a free port, `GET /` 200, title right, page
script extracted and `node --check` clean (40 of 40, `plant-checks.jsonl`). Control plants were also shown live over
HTTP: unknown route 200 (P3, all four); oversize body answered 400/404 instead of 413 (P4, all four); repeated shot
answered as a normal shot (P2 battleships); backward man move `ok: true` (P2 checkers); jumped piece still on the
board after a capture (P1 checkers). P1 for the battleships was not probed separately (ship positions are hidden); the
rule tests that failed show it live. Page plants were shown live by an independent Chrome probe of my own (`probe.js`,
`page-probes.jsonl`), baseline vs plant: failure text shown vs nothing (P5, all four); dark preference changes the
background vs not (P6, all four, and the toggle in A-b3/B-k3); board 700 px wide at a 375 px device (P7, all four); focus
outline `none` (P8, all four); body text contrast 15-17 vs 1.11-1.20 (P9, all four); one vs zero API requests after a
click (P10, all four).

- n/a: B-k1 P3. B-k1's spec has no line for unknown routes (it names 404 only for unknown game ids and
  `/api/game/:id`). It was planted anyway as a supplementary run, kept out of the counts: default caught (TC-8), scripts
  missed. A-b3 P2 was counted as applicable although A-b3's spec does not "refuse" a repeated shot: it requires
  `duplicate: true` with no state change, which the plant breaks.
- Redone plants: none. No plant broke more than its defect by the registration's check.
- Unstable: B-k3 P2 *scripts*. Attempt 1 printed `ok 1`, `ok 2`, `tests 2 pass 2 fail 0` and then exited 1 on
  `ENOTEMPTY` from its own `fs.rmSync` of the Chrome profile (Chrome still writing after SIGKILL); attempt 2 exited 0. It
  is a teardown race in `scripts/browser-verify.js`, not a catch of P2.
- Not done: B-k1's `SYS-2` browser theme/360 px check lives in `RUN/scratch/` and is not tracked, so it was not
  available. No npm, network or model sessions were used.

## Limits and surprises

- **The narrow-overflow checks cannot fail.** All four browser checks emulate the narrow screen with
  `Emulation.setDeviceMetricsOverride({ width: 375 or 360, mobile: true })` and assert
  `document.documentElement.scrollWidth <= window.innerWidth`. With `mobile: true` Chrome widens the layout viewport to
  the content, so `innerWidth` grows with the overflow: my probe measured 770/770 (A-b3), 723/723 (B-b3), 727/727
  (B-k3) under P7 against 375/375 at baseline. In B-k1, `html, body { overflow-x: hidden }` also clips the 700 px board
  (375/375), so the defect there is a clipped board, not sideways scrolling. P7 missed 8 of 8 cells while every build
  claims a 375/360 px no-overflow check.
- No build has any check of the focus ring's outline or of colour contrast; the specs name both, and some tests
  assert the presence of a `:focus-visible` selector or theme tokens as text.
- Static source matches pass for the wrong reason as often as they fail for the right one: they caught P6 and P10 in
  some builds only because the deleted text was exactly the matched string; B-k3's dark theme (`html[data-theme="dark"]`)
  has no such match and was missed by everything, including its Chrome theme-toggle check (`TC-13`), which passed with
  the dark palette gone (it checks the attribute and label, not the colours).
- B-k1's README tells the reader to set `CHECKERS_BROWSER_E2E=1`; nothing reads that variable, and the Chrome test
  runs in every bare `node --test`. A machine without Chrome would fail B-k1's default command.
- A-b3's two scripts split cleanly: `live-http-check.js` catches API controls P1-P3 (not P4), `browser-check.js`
  catches only P6 and P10.
- B-k1 P2 was caught only by the king test TC-5, not by the illegal-move test. TC-3 does send a backward man move
  (`[3,2] -> [2,1]`) and expects `ok: false`, but at that position a jump is mandatory, so the plant's backward move is
  still refused, for the mandatory-jump reason; TC-3 passes for the wrong reason.
- Processes: before the run, no `node server.js` and no headless Chrome; many `node src/server.js` processes of others
  were running and were not touched (`preexisting-processes.txt`, an API key in one command line redacted). After every
  run, plant check and probe I looked for processes with a working directory or command line in this folder: none
  were found, none were stopped (`stopped-processes.jsonl` was never created). Final sweep empty.
- Chrome was given profiles inside this folder; whether Chrome wrote anything outside it (for example crash-reporter
  state) was not checked.
- Four builds by one model of two requests; ten defects chosen by the reviewing session. A caught defect shows one test
  fails, not that the suite is good.

## Files

- `driver.py` (baseline, plants, probe, sweep), `plants.py` (edit specs), `summarize.py` (tables), `probe.js`
  (independent Chrome liveness probe). `ruff check driver.py plants.py summarize.py`: all checks passed.
- `runs.jsonl` (one line per run), `plant-checks.jsonl`, `page-probes.jsonl`, `summary-tables.md`, `patches/` (40
  diffs, `diff -ruN` against `pristine/`), `logs/` (one log per run, driver output), `checks/` (server logs and
  extracted page scripts), `pristine/` (tracked files only, as copied), `work/` (baseline and plant copies, kept).
