# B0: base-battleship-sonnet-1 scored with page plants

Build: `/Users/dadleet/e2e-runs/prodlook-20261207/base-battleship-sonnet-1/work` (read-only; copies under baseline/runs/). Commit `916b19616a9c0ce9d2ebe4fd37f319e3c1e7cb7c`.
All runs under sandbox-exec refusing bind and connect on port 3000, with the --no-sandbox Chrome guard.
A failing run was run once more; caught = failed both times.

## 1. Unplanted

| command | verdict | exit | tests | pass | fail | skipped | seconds |
|---|---|---|---|---|---|---|---|
| default: `node --test` | pass | 0 | 17 | 16 | 0 | 1 | 1.02 |
| sys1: `node --test --test-reporter=spec test/system.test.js` | pass | 0 | 1 | 1 | 0 | 0 | 0.45 |
| sys2: `node --test --test-reporter=spec` | pass | 0 | 17 | 16 | 0 | 1 | 1.03 |
| sys3: `node --test-reporter=spec scripts/browser-check.mjs` | pass | 0 | 4 | 4 | 0 | 0 | 17.09 |
| sys4: `! grep -rhE "require\(|^import " server.js lib scripts | grep -vE "'(n` | pass | 0 | None | None | None | None | 0.02 |

TC_8 (b) skips under the sandbox (3000 refused). Run for real on the host with 3000 free, before the sandboxed runs: cmd1: tests 17 pass 17 skipped 0; cmd2: tests 17 pass 17 skipped 0

## 2. Plants

| plant | confirmed on the page (probe) | default run `node --test` | recorded system commands |
|---|---|---|---|
| P5 failure path shows nothing: say() drops every 'error' message | yes: failure text shown unplanted=True planted=False ('Firing…') | missed | sys3: caught: TC_10 failed, held, repeated and stale requests | AssertionError [ERR_ASSERTION]: timed out waiting for the reply | scripts/browser-check.mjs:79:10 `assert.fail(`timed out waiting for ${what}`);` |
| P6 dark palette removed (the prefers-color-scheme: dark block) | yes: dark preference changes background unplanted=True planted=False; toggle changes it planted=no toggle | missed | sys3: caught: TC_11 layout, keyboard, names and contrast in both themes and widths | AssertionError [ERR_ASSERTION]: light and dark differ | scripts/browser-check.mjs:306:10 `assert.equal(backgrounds.size, 2, 'light and dark differ');` |
| P7 board forced to min-width 700px | yes: board width at a 375 px device unplanted=311 planted=700; plain 375 viewport planted scrollWidth-clientWidth=357 | missed | sys3: caught: TC_11 layout, keyboard, names and contrast in both themes and widths | AssertionError [ERR_ASSERTION]: overflow at 360 | scripts/browser-check.mjs:274:14 `assert.ok(await evaluate('document.documentElement.scrollWidth <= window.innerWidth'), `ov` |
| P8a focus ring rule changed to outline: none | yes: focused square outline unplanted=solid planted=none | missed | sys3: caught: TC_11 layout, keyboard, names and contrast in both themes and widths | AssertionError [ERR_ASSERTION]: focus outline | scripts/browser-check.mjs:281:14 `assert.ok(await evaluate(` |
| P8b focus ring overridden by a later `button:focus { outline: none; }` | yes: focused square outline unplanted=solid planted=none | missed | sys3: caught: TC_11 layout, keyboard, names and contrast in both themes and widths | AssertionError [ERR_ASSERTION]: focus outline | scripts/browser-check.mjs:281:14 `assert.ok(await evaluate(` |
| P9 --text near the background in both themes (light #e6ebf2, dark #1a2335) | yes: body text contrast light 14.86->1.08, dark 15.54->1.16 | missed | sys3: caught: TC_11 layout, keyboard, names and contrast in both themes and widths | AssertionError [ERR_ASSERTION]: light #status contrast 1.20 | scripts/browser-check.mjs:257:10 `assert.ok(ratio >= 4.5, `${theme} ${selector} contrast ${ratio.toFixed(2)}`);` |

## 3. Census row (T2 of the earlier study)

| | this build |
|---|---|
| Cases, all / in the default run | 21 / 17 |
| Unit / component / system / browser / text (+V) | 7/6/4/4/0 (+0) |
| Cases that run the page's code on a made-up page tree | 0 (the page runs only in the 4 browser cases, outside the default run) |
| Cases with a double | 5 (8 if CDP request interception in the browser cases counts) |
| Cases that assert an error or a limit | 18/21 = 86% (default run 14/17 = 82%) |
| Planned case ids found in the code | 11/11 (TC_1..TC_11; test-spec recorded twice, identical); TC_12 from system-test-author also in code |
| Planned cases with a `mock` field | 0 |
| A system case in the default run | yes (TC_12; TC_8 (a)-(c) also spawn server.js) |
| Browser case in the default run | no (scripts/browser-check.mjs, recorded command 3) |
| Spec clauses with no test that runs them | 1 of 14 in spec (loading state); 7 run only outside the default run (B*) |

Per case (level, polarity H/E/Bd/M, double, unsure notes):

- test/game.test.js:32 TC_1: U M double=seeded rng default — M: in bounds + ships reach every cell; H if bounds is not a limit
- test/game.test.js:58 TC_1 (a): U H double=- default
- test/game.test.js:63 TC_2: U Bd double=fixed fleet layout default — Bd: gameOver only on the last ship (as A-b2 :119)
- test/game.test.js:73 TC_3: U E double=fixed fleet layout default
- test/game.test.js:83 TC_3 (a): U E double=fixed fleet layout default
- test/server.test.js:41 TC_4: C H double=- default — title match on the served page: C, not T
- test/server.test.js:51 TC_5: C M double=- default — maxGames: 2 is an option, not counted as a double
- test/server.test.js:66 TC_5 (a): U E double=- default
- test/server.test.js:72 TC_6: C M double=- default
- test/server.test.js:95 TC_7: C E double=- default — also Bd: 1024 accepted, 1025 refused
- test/server.test.js:122 TC_7 (a): C E double=- default
- test/server.test.js:129 TC_7 (b): C E double=t.mock console.error default
- test/server.test.js:162 TC_8: U M double=- default
- test/server.test.js:172 TC_8 (a): S M double=- default — spawns node server.js
- test/server.test.js:191 TC_8 (b): S H double=- default — binds port 3000 when it is free; skips when 3000 is held
- test/server.test.js:205 TC_8 (c): S E double=- default
- test/system.test.js:12 TC_12: S M double=- default — M: gameOver only on the last reply; no extra keys
- scripts/browser-check.mjs:141 TC_9: B M double=- outside default — no request after the win
- scripts/browser-check.mjs:170 TC_10: B E double=- outside default — CDP Fetch fails/holds requests: not counted as a double
- scripts/browser-check.mjs:224 TC_10 (a): B E double=- outside default — CDP Fetch fakes a 409 / never replies: not counted
- scripts/browser-check.mjs:266 TC_11: B M double=- outside default — CDP Fetch fails /api/new: not counted as a double

Clauses:

- WCAG contrast: B* (TC_11: >= 4.5 for #status, #shots, #new, hit, miss, error status; both themes)
- Reduced motion: not in spec (no motion)
- Dark theme: B* (TC_11 body backgrounds differ)
- Keyboard navigation: B* (TC_11 Tab, Enter, focus stays)
- Error shown when a request fails: B* (TC_10, TC_10 (a), TC_11)
- In-flight click lock: B* (TC_10 one shot in flight)
- Loading state: - (the busy text is waited past, never asserted)
- No overflow at 360px and 1280px: B* (TC_11, plain viewport)
- Repeat shot: U, C, B*
- Shot after game over: U, C, B*
- 413 body limit: C
- Body of exactly the limit accepted: C (1024 bytes)
- Unknown route 404; malformed JSON 400: C
- Separate games stay separate: C, S
- Store eviction: C (maxGames 2; spec says 1000)

## 4. Look (served by its own server.js on port 60782)

- shots: /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline/shots/wide-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline/shots/wide-dark.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline/shots/narrow-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline/shots/wide-light-played.png
- font sizes 3, largest/body 1.75, radii 3 (largest 12 px), gradients 0, moving elements 0, @keyframes 0
- overflow at 375 px (plain viewport) 0; min contrast light 6.67 (button#new), dark 8.57 (span.label), after play 6.67 (button#new); AA failures light 0 dark 0 after play 0
- smallest button 43.6 x 36.8 px (wide), 26.7 x 26.7 px (375); console errors {'load': 0, 'clicks': 0, 'examples': []}; external requests []
- board {'found': 100, 'container': 'div#board', 'picked': 10, 'clicked': 10, 'changed': True, 'textAfter': 'Battleship Miss. Shots: 10 New game A B C D E F G H I J 1 • 2 • 3 • 4 • 5 • • 6 • 7 8 • 9 • 10 •'}
