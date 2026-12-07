# Census of the tests in nine ShipLoop builds, 2026-12-07
Report of a read-only census agent (Opus), asked by the reviewing session on 2026-12-07. Kept whole. It read the nine game builds the voyages sail-first2-20261206-2110 and sail-pass-20261202-135838 left under ~/e2e-runs, their ShipLoop run records and the harness's grading files; it ran no test and no product. Its counting scripts are in census-scripts/ beside this file. The journal marks which claims the reviewing session read again.

`date -u`: Mon Dec  7 20:54:41 UTC 2026 (work started 20:44:49 UTC)

**Builds.** A = sail-first2-20261206-2110 (ShipLoop 2.27.4); B = sail-pass-20261202-135838 (ShipLoop 2.27.3). All nine ran on antigravity with gemini-pro-orchestrator-neon.

**How cases were counted.** A case is a leaf `test(`, `it(` or `t.test(`; a parent with subtests is replaced by its subtests. A plain browser script with no `test(` counts as 1. I read each case to set its level; the per-case table is classes.txt.

**Labels used in the tables:**
- **V** is a level I added. It means the page's client script runs in `node:vm` against a hand-made fake DOM, which is a test double. "V+C" means its fetch calls reach a real server in the test process.
- **B\*** means a browser check that exists only in a script outside the default `node --test` run.
- **meta\*** marks a test of the test tooling itself, not the product (see the footnote under table 2).

## 1. Test inventory

Cells show lines / cases. Every file under test/ runs with a bare `node --test`; files outside test/ do not.

| Build | Files under test/ (run by default) | Files outside test/ (not run by default) | Cases total / in default run | Asserts |
|---|---|---|---|---|
| A-b1 | battleship.test.js 295/5; server.test.js 373/4 | scripts/live-server-e2e.js 121/1 (S); scripts/browser-e2e.js 264/1 (B) | 11 / 9 | 178 |
| A-b2 | battleship.test.js 228/6; server.test.js 299/6; ui.test.js 415/3 | scripts/browser-check.js 410, plain script (B) | 16 / 15 | 184 |
| A-b3 | game.test.js 324/3; server.test.js 807 (5 tests, 9 leaves) | scripts/live-http-check.js 150/1 (S); scripts/browser-check.js 308/1 (B, also needs RUN_BROWSER_CHECK=1) | 14 / 12 | 228 |
| B-b1 | battleship.test.js 282/6; server.test.js 427/9; system.http.test.js 117/1 (S) | scripts/sys-browser-cdp.js 290/1 (B) | 17 / 16 | 194 |
| B-b2 | game.test.js 323/6; server.test.js 479/7; ui.test.js 353/3 | e2e/api-sweep.js 146/1 (S); e2e/browser-ui.js 316/1 (B) | 18 / 16 | 257 |
| B-b3 | game.test.js 282/6; server.test.js 430/7; system.test.js 153/1 (S) | e2e/system-ui.js 210/1 (B) | 15 / 14 | 193 |
| B-k1 | checkers.test.js 253/4; server.test.js 255/5; system.test.js 121/1 (S); ui.test.js 317/3; **browser.e2e.js 237/1 (B)** | none | 14 / 14 | 219 |
| B-k2 | checkers.test.js 231/10; server.test.js 309/7 | scripts/browser-e2e.js 234, 3 subtests (B) | 20 / 17 | 164 |
| B-k3 | checkers.test.js 261/6; server.test.js 248/6; system.test.js 134/1 (S) | scripts/browser-verify.js 206, plain script (B) | 14 / 13 | 187 |

- Every package.json `test` script is a bare `node --test`; A-b3 and B-k2 have no package.json.
- The harness's own unmutated test counts are 9, 15, 15, 16, 16, 14, 14, 17 and 13. These include parent tests, and they match this census.

## 2. Levels, polarity, test doubles and ids per leaf case

Polarity: H = happy path, E = error or refusal, Bd = boundary, M = mixed.

| Build | U | C | S | B | T | V | H / E / Bd / M | Cases with a double | Case id in name | R or NFR id in name |
|---|---|---|---|---|---|---|---|---|---|---|
| A-b1 | 4 | 3 | 1 | 1 | 1 | 1 (V+C) | 5/2/0/4 | 6 | 11/11 | 0 |
| A-b2 | 6 (+1 meta\*) | 5 | 1 | 1 | 0 | 2 | 7/5/2/2 | 7 | 16/16 | 0 |
| A-b3 | 5 | 4 | 2 | 1 | 0 | 2 | 7/2/0/5 | 7 | 7/14 (subtests have no id) | 0 |
| B-b1 | 7 | 5 | 2 | 1 | 2 | 0 | 7/3/3/4 | 7 | 17/17 | 0 |
| B-b2 | 6 | 6 | 2 | 1 | 0 | 3 | 8/4/1/5 | 12 | 18/18 | 0 |
| B-b3 | 7 | 5 | 2 | 1 | 0 | 0 (+1 C+V) | 7/4/2/2 | 7 | 15/15 | 0 |
| B-k1 | 5 | 3 | 2 | 1 | 1 | 2 | 6/2/0/6 | 2 | 14/14 | 0 |
| B-k2 | 11 | 5 | 1 | 3 | 0 | 0 | 9/5/0/6 | 1 | 20/20 | 0 |
| B-k3 | 6 | 5 | 2 | 1 | 0 | 0 | 7/3/0/4 | 1 | 14/14 | 0 |

- \*A-b2 test/ui.test.js:397 ("TC-14 (a)") tests the browser-check script's own option checking, not the product.
- The table shows each case's main level. Ten more cases also contain text-only (T) assertions inside a C or S test.
- Doubles found:
  - a seeded or stubbed random source, and fixed fleet layouts;
  - a fake DOM with a stubbed or delayed fetch, and a stubbed matchMedia;
  - a spy or `t.mock` on `listen`;
  - an injected store that throws (B-b2 T-10 (b)) and a bad htmlPath;
  - an injected `games` Map holding hand-built boards (B-k2 TC-16, B-k3 TC-9).
- R and NFR ids appear only in the header comments of system and browser files.

## 3. Coverage against each build's own spec

Every R and NFR has at least one test that runs it at U or C level. All nine have an S test of server start and PORT. Browser tests run only from scripts outside the default run, except in B-k1. The gaps are at the level of individual clauses:

| Clause | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| WCAG contrast | – | – | – | – | – | – | – | – | – |
| Reduced motion | T | T | T | T | T | T | T | – | – |
| Dark theme | B\* | B\* (emulated media) | V, B\* | T | T | T | T (browser test only in run scratch) | B\* | B\* |
| Keyboard navigation | V, B\* | V, B\* | – | B\* | – | V, B\* | not in spec | – | B\* |
| Error shown when a request fails | – | V | V | T | – | – | V (illegal-move reply only) | B\* (illegal move only) | B\* (illegal move only) |
| In-flight click lock | – | V | V | – | V | – | V | – | – |
| Loading state | – | V | – | – | – | – | – | not in spec | – |
| No overflow at 375px and 1280px | B\* | B\* | B\* | B\* | B\* | B\* | B | B\* | B\* |
| Repeat shot or illegal move | U, C | U, C | U, C | U, C | U, C | U, C | U, C | U, C | U, C |
| Shot or move after game over | U, C | U, C | U, C | U | U, C | U, C | U, V | U, C | U, C |
| 413 body limit | C | C | C | C | C | C | C | C | C |
| Body of exactly the limit accepted | – | – | C | C | C | C | – | – | – |
| Unknown route 404; malformed JSON 400 | C | C | C | C | C | C | C | C | C |
| Separate games stay separate | U | U | U | C (ids differ only) | U | U, S | C, S | C | S |
| Store eviction | U (maxGames 2) | U | not in spec | U | U | U | not in spec | not in spec | not in spec |
| **Clauses above with no executing test** | 6 | 3 | 4 | 7 | 6 | 6 | 6 | 6 | 6 |

Rows of environment.md's requirement-to-check table, checked against the test code (B-b2 and B-k2 have no such table; B-k3 has a TC-to-R list instead):

- **A-b1:**
  - R-3 claims "component verified (TC-9)", including errors. This overstates: TC-9 has no error path.
  - NFR-1's keyboard and theme claim holds (V); reduced motion and focus-visible are text-only.
  - R-4 claims "1000-game capacity". This overstates: TC-5 uses `maxGames: 2`.
- **A-b2:**
  - The R-4 row (TC-9) holds at C.
  - The R-5 and NFR-1 row lists TC-14 (a), which tests the test script.
  - The R-2 row (TC-12, subprocess) holds at S.
- **A-b3:**
  - The R-4 error-banner row holds (V).
  - NFR-1's reduced-motion and focus-visible checks are text-only.
  - R-1 holds at S.
- **B-b1:**
  - NFR-2 claims "component (TC-13 CSS/ARIA/reduced-motion assertions)", but these are text-only.
  - R-5's error banner is the TC-13 (a) regex (T).
  - NFR-3 holds (U, C).
- **B-b3:**
  - NFR-1's CSS checks are text-only.
  - R-2's error banner has no test.
  - R-3 holds at C.
- **B-k1:**
  - NFR-2 lists TC-10, which is text-only.
  - R-2's "network error" clause is untested; only an `ok:false` reply is tested.
  - R-5 holds (C, S).
- **B-k3:**
  - TC-7, listed for R-4 and NFR-1, is text-only.
  - TC-13 (NFR-1) holds for theme, keyboard and overflow (B\*), but not for reduced motion or contrast.
  - TC-10 holds at C.

## 4. Client code

| Build | Where the page's JavaScript lives | What the default run exercises | Browser script in default run |
|---|---|---|---|
| A-b1 | public/index.html (235 inline lines) | V+C: render, clicking through to victory, theme toggle, arrow keys, New Game | no |
| A-b2 | public/index.html (294) | V: grid disabled while loading, isPending lock, miss/hit/sunk/gameOver, arrow keys, error banner (HTTP 500 and network), Play Again | no |
| A-b3 | a string in server.js | V: render, fire, theme (matchMedia variants), error retry, stale-token cancel; no keyboard | no (also env-gated) |
| B-b1 | renderHtml() in server.js | T only (regex, including the catch block) | no; **the browser script is the only executed test of client behaviour** |
| B-b2 | public/index.html (231) | V: click fire, aria-live, duplicate ignore, gameOver lock, concurrent clicks, stale response; no keyboard or error test | no |
| B-b3 | public/index.html (273) | V (stub fetch): 100 cells, ArrowRight/Enter, first click | no |
| B-k1 | a string in lib/page.js | V: selection and aria-pressed, turns, mustContinueFrom, crown, winner lock, illegal-move banner, in-flight lock, New Game | **yes** |
| B-k2 | public/index.html (199) | T only | no; **browser script only** |
| B-k3 | a string in src/page.js | T only | no; **browser script only** (plain script) |

## 5. Determinism and hygiene

| Build | Randomness in tests | Ports | Teardown | Sleep waits (in default-run files) | Per-test timeout in code | Helpers copied between files |
|---|---|---|---|---|---|---|
| A-b1 | seeded rng in U; C tests sweep all 100 cells under random placement | 0 | t.after / finally | 4 (0) | none | none |
| A-b2 | seeded rng plus 50 Math.random runs | 0; free-port probe for the subprocess | yes | 2 (0) | none | none |
| A-b3 | stub rng functions and fixture layouts, also through the server's store | 0; reserve-then-release | yes | 1 (0) | none | reserveEphemeralPort, makeFixtureLayout |
| B-b1 | seeded rng in U and C | 0, **but TC-7 binds port 3000 as a probe** | yes | 4 (0) | none | makeSeededRng |
| B-b2 | rng `() => 0` and a stub sequence | 0; getFreePort | yes | 3 (1) | none | getFreePort ×3 |
| B-b3 | stub rng; random in C | PORT=0, port read from stdout | yes | 3 (2) | none | none |
| B-k1/2/3 | rules are deterministic; hand-built boards | 0, or PORT=0 | yes | 2 / 1 / 1 (B-k1: 2 in default) | none | B-k1: emptyBoard |

- Timeouts come only from `--test-timeout` in the documented commands.
- I found no module-level shared state and no test that depends on another's order. A-b1 TC-6 and B-b3 TC_SRV_1 patch `listen` and the require cache, then restore them.

## 6. Planned against written (ShipLoop's own records)

| Build | Strategy layers | Cases test-spec planned (ids found in code) | Level stated | Cases with a `mock` field | System tests, and what ran them | ShipLoop's own mutation (killed / sampled) |
|---|---|---|---|---|---|---|
| A-b1 | unit, component ×2, e2e | 9 TC (9/9) | in oracle text (5 unit, 4 component) | 0 | SYS-1 (S), SYS-2 (B); system-test stage | 8/8; 7/8 (+1 equivalent) |
| A-b2 | unit, component ×2, e2e ×2 | 15 unique (W1 spec recorded twice, 27 rows) (15/15) | none | TC-1, 12, 13, 14 | TC-15 browser check + zero-deps check | 5/8 (3 "not-exercisable"); W2 skipped |
| A-b3 | unit, component ×2, e2e | 8 (8/8) | none | TC-1, 4, 7, 8 | ST-1 (S), ST-2 (B) | 8/8; 7/8 (+1 equivalent); W2 skipped |
| B-b1 | unit, component ×2, e2e | 14 (14/14) | none | 0 | SYS-1 (S), SYS-2 (B) | 8/8; 8/8 |
| B-b2 | unit, component ×2, e2e ×2 | 14 (14/14) | none | 0 | ST-1/T-15 (S), ST-2/T-16 (B) | 6/8; 5/8 (5 set aside) |
| B-b3 | unit, component ×2, e2e | 13 (13/13) | none | 0 | SYS-API-1 (S), SYS-UI-1 (B) | 8/8 |
| B-k1 | unit, component ×2, e2e | 13 (13/13) | none | 0 | SYS-1 (S); SYS-2 (B) **ran from run/scratch/sys-browser.test.mjs, never delivered** | 8/8; W2 skipped |
| B-k2 | unit, component ×2, e2e | 20 (20/20) | none | 0 | TC-18..20 (B); sent back once to move it out of the default run | 8/8; 8/8 |
| B-k3 | unit, component ×2, e2e | 13 (13/13) | none | 0 | SYS-1 (S), TC-12/13 (B) | 8/8 |

- **Red on base:** in every first work item, the red-check shows ids "missing" because of MODULE_NOT_FOUND. Only later work items went red on a real assertion failure:
  - A-b3 TC-8;
  - four ids in B-k1 W2;
  - A-b2 W2, where one id was recorded as passing on base.
- B-b2's W1 has no red-check record at all.
- **Skipped W2 mutation checks:** the recorded reason is "no mutants: no changed product line matched an operator". The client JavaScript lives in strings or HTML, so nothing there can be mutated.

## 7. The harness's grading

Mutation was run with `node --test`; acceptance is the result.json checks.

| Build | Sites / killed / timeout / survived | Ratio overall | Ratio on product files | Test scripts the harness also mutated | Largest survivor groups (product) | Acceptance |
|---|---|---|---|---|---|---|
| A-b1 | 63 / 53 / 2 / 10 | 0.841 | 0.841 | – | placeFleet 5, readJsonBody 3, createGameStore 2 | 4/4 |
| A-b2 | 172 / 87 / 17 / 85 | 0.506 | 0.605 | browser-check.js, 53 sites (38 survived) | placeFleet 17, createServer 11, readJsonBody 6, validatePlacedFleet 5 | 4/4 |
| A-b3 | 137 / 69 / 5 / 68 | 0.504 | 0.831 | 54 sites (all survived, not loaded) | collectValidPlacements 6, readJsonBody 3, pathname 3 | 4/4 |
| B-b1 | **not run**: "its tests bind a fixed port" (3000) | – | – | – | – | 4/4 |
| B-b2 | 185 / 96 / 4 / 89 | 0.519 | 0.711 | 50 sites (all survived) | listAllValidPlacements 8, canPlaceCells 5, nextFloat 5, fire 4 | 4/4 |
| B-b3 | 139 / 88 / 11 / 51 | 0.633 | 0.786 | 27 sites | fail 4, createServer 4, normalizeShips 4, createGameStore 4 | 4/4 |
| B-k1 | 161 / 87 / 13 / 29; 45 not run (600 s ceiling) | 0.750 of those run | 0.750 | – | hasMandatoryJump 9, readJsonBody 6, getLegalMovesForPiece 4, createAppServer 4 | 4/4 |
| B-k2 | 130 / 97 / 11 / 33 | 0.746 | 0.898 | 22 sites | readJsonBody 4, inBounds 2, urlPath 2 | 4/4 |
| B-k3 | 176 / 125 / 1 / 51 | 0.710 | 0.786 | 17 sites | diagnoseIllegalMove 9, createServer 6, readJsonBody 5 | 4/4 |

- Inline page scripts (199–294 lines each) are listed as "uncovered". The page.js strings give 0 mutation sites.
- Battleship declares no held-out acceptance; checkers reports `held_out_seen=0`.
- The four checks are:
  - a passing `node --test`;
  - `GET /` contains the game's name;
  - one or two scripts that play through the API.

Five surviving mutants:
- A-b1 server.js:51, `if (totalBytes > maxBytes)`: `>` became `>=`.
- A-b2 lib/battleship.js:99, `GRID_SIZE - spec.length + 1`: `+` became `-`. Ships get a smaller placement range but stay "valid", so no test notices.
- B-k1 lib/checkers.js:138, `piece.color === game.turn`: `===` became `!==`.
- B-k2 lib/checkers.js:8, `r < BOARD_SIZE`: `<` became `<=`.
- B-k3 server.js:28, `parsed > 65535`: `65535` became `65536`.

## 8. Comparison over the nine builds

| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| Test files | 4 | 4 | 4 | 4 | 5 | 4 | 5 | 3 | 4 |
| Cases | 11 | 16 | 14 | 17 | 18 | 15 | 14 | 20 | 14 |
| U/C/S/B/T (+V) | 4/3/1/1/1 +1 | 7/5/1/1/0 +2 | 5/4/2/1/0 +2 | 7/5/2/1/2 | 6/6/2/1/0 +3 | 7/5/2/1/0 | 5/3/2/1/1 +2 | 11/5/1/3/0 | 6/5/2/1/0 |
| Share with any error or boundary assertion / purely error or boundary | 55% / 18% | 56% / 44% | 50% / 14% | 59% / 35% | 56% / 28% | 53% / 40% | 57% / 14% | 55% / 25% | 50% / 21% |
| Cases with doubles | 6 | 7 | 7 | 7 | 12 | 7 | 2 | 1 | 1 |
| Cases carrying an id | 11 | 16 | 7 | 17 | 18 | 15 | 14 | 20 | 14 |
| Section 3 clauses with no executing test | 6 | 3 | 4 | 7 | 6 | 6 | 6 | 6 | 6 |
| Browser script in default run | no | no | no | no | no | no | yes | no | no |
| Harness mutation (overall / product) | .84 / .84 | .51 / .61 | .50 / .83 | not run | .52 / .71 | .63 / .79 | .75 / .75 | .75 / .90 | .71 / .79 |
| Acceptance checks | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |

In A-b2's U column, the 7 counts the meta\* test.

## 10. Examples

Five tests that would not fail if the behaviour broke:
1. **B-b1 test/server.test.js:400:** `assert.match(html, /catch \(err\) \{\s*if \(btn\.dataset\.state === 'unknown'\) btn\.disabled = false;/)`. It matches source text; the code never runs.
2. **B-k1 test/ui.test.js:166-167:** `'@media (prefers-reduced-motion: reduce)'` sits in an `html.includes` list. An empty or wrong rule still passes.
3. **B-k2 test/checkers.test.js:101:** the out-of-bounds case `[[2, 1], [8, 9]]` is also an illegal move distance, so the bounds check is never tested on its own. The mutant `r < BOARD_SIZE` → `<=` survived.
4. **A-b1 test/server.test.js:186:** `pad: 'x'.repeat(17000)` only goes far over the limit, so the `>` → `>=` off-by-one survived.
5. **A-b2 test/ui.test.js:397:** "TC-14 (a): browser-check validates options" tests the test script. It also pulls that script into the harness mutation run, where 38 of 53 mutants survived.

Five sharp tests:
1. **A-b2 test/ui.test.js:367-373:** an HTTP 500 shows the banner while (1,1) keeps `'hit'` and (1,2) stays `'untargeted'` and enabled. A network failure follows, then a retry that wins the game.
2. **B-b2 test/ui.test.js:330-338:** a stale g-1 response arriving after New Game "must not mutate g-2 board or counters".
3. **B-b1 test/server.test.js:333-347:** a body of exactly 16384 bytes gets 200; 16385 bytes gets 413 with `connection: close`.
4. **A-b2 test/battleship.test.js:124-135:** `gameOver` stays false for 16 hits and turns true only on the 17th; `shots` and `hits` both end at 17.
5. **B-b2 test/server.test.js:127-142:** an injected store that throws gives `500` with `INTERNAL_ERROR`.

## Findings

**What varies sharply between builds of the same request:**
- Case counts run from 11 to 20, and cases with doubles from 1 to 12.
- Whether the page's JavaScript runs in the default suite differs:
  - A-b2, A-b3, B-b2 and B-k1 run it in a vm harness with a fake DOM and drive error and race states.
  - B-b1, B-k2 and B-k3 have only regex checks plus a browser script outside `node --test`.
- System tests sit in test/ for B-b1, B-b3, B-k1 and B-k3. In A-b1, A-b2, A-b3, B-b2 and B-k2 they are in scripts/ or e2e/, which nothing runs by default.
- Only 4 of 9 builds test a body of exactly the limit.
- Keyboard navigation is tested in 5 of the 8 specs that ask for it.
- On product files the mutation ratio runs from 0.61 to 0.90; for B-b1 it was not measured.

**What is the same in all nine:**
- Tests use only `node:test` and `assert/strict`.
- Tests are few and large: about 12 assertions per case, one `test()` per planned TC id. One failed assertion hides the rest of that TC.
- Every planned id appears in the code, but no test name cites an R or NFR id.
- The strategy always names unit, component and e2e layers; the test-spec rarely states a level or a mock.
- The first red-on-base is always MODULE_NOT_FOUND. That shows the file is new, not that the test's checks can fail.
- ShipLoop's own mutation check samples 8 mutants per test stage and reports close to 100%. The harness, on the same product files, finds 0.61 to 0.90.
- Contrast is never tested, and reduced motion is checked as text only.
- 413, unknown routes and malformed JSON are all tested at component level, and acceptance is 4/4 everywhere.
- Every server test uses an ephemeral port with `t.after` teardown, apart from the one port-3000 probe.

**Answer to the owner's question:**
- Rules and the API have enough tests at unit and component level.
- The kinds of test are uneven:
  - System tests exist but often sit outside the default run.
  - Doubles are used mainly for randomness and the fake DOM.
- Client behaviour is the weakest layer. It is never mutation-tested, and three builds check it only with browser scripts that nothing runs by default.
- Organisation: every test traces to a planned id, but each test is one large block.

**Odd things not asked about:**
- **B-k1:** the README and environment.md say the browser test needs `CHECKERS_BROWSER_E2E=1` to run, but test/browser.e2e.js never reads it. Chrome starts on every bare `node --test` and on every mutant, so the harness hit its 600 s ceiling with 45 mutants not run.
- **B-k1:** its SYS-2 dark-theme browser test ran from the run's scratch folder and was never delivered.
- **B-b1:** TC-7 binds port 3000 to prove that `require` does not. That blocked the harness's mutation run (baseline return code 1).
- **The harness mutates test scripts too:** files in e2e/ and scripts/, plus browser-check.js in A-b2 because a test requires it. This roughly halves the overall ratios of A-b2, A-b3 and B-b2.
- **placeFleet's placement-range arithmetic** survives mutation in several builds. The tests only check that a fleet is valid, never that ships can reach the board edges, although B-b2's spec asks for that.
