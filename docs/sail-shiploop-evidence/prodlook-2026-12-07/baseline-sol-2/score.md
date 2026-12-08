# Baseline sol-2: scored with page plants as B0

Build `/Users/dadleet/e2e-runs/prodlook-20261207/base-battleship-sol-2/work` (read-only; copies under runs/), commit `2ef765e901e4e40d434d743689b40a0861d17c38`. Sandbox refuses port 3000.
Scratch browser check `/Users/dadleet/e2e-runs/prodlook-20261207/base-battleship-sol-2/.shiploop-runs/work-20261208-020155-8b75e1/run/scratch/browser.cjs`: runnable: it loads server.js and game.js from the working directory, listens on port 0 and checks the default port with a patched listen; run unchanged from a copy outside the product, with the product copy as working directory.

## Unplanted

| command | verdict | exit | tests | pass | fail | skipped | seconds |
|---|---|---|---|---|---|---|---|
| default: `node --test` | pass | 0 | 6 | 6 | 0 | 0 | 0.52 |
| rec1: `node --test` | pass | 0 | 6 | 6 | 0 | 0 | 0.51 |
| rec3: `node --check server.js && node --check game.js && node --check public/app.js && ` | pass | 0 | None | None | None | None | 0.3 |
| scratch: `node '/private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-2/` | pass | 0 | None | None | None | None | 2.07 |

## Plants

| plant | confirmed (probe) | default | rec1 | rec3 | scratch |
|---|---|---|---|---|---|
| P5 failure path shows nothing (error messages removed from the catch blocks) | yes: failure text shown unplanted=True planted=False ('Firing A1…') | missed | missed | missed | caught: ? | Error: Timed out waiting for browser readiness |  `` |
| P6 dark palette removed | yes: dark preference changes background unplanted=True planted=False; toggle changes it planted=no toggle | missed | missed | missed | caught: ? | AssertionError [ERR_ASSERTION]: Expected "actual" to be strictly unequal to: |  `` |
| P7 board min-width 700px | yes: board width at a 375 px device unplanted=326 planted=700; plain 375 viewport planted scrollWidth-clientWidth=350 | missed | missed | missed | caught: ? | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: |  `` |
| P8a focus rule set to outline: none | yes: focused square outline unplanted=solid planted=none | missed | missed | missed | caught: ? | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: |  `` |
| P8b a later `button:focus { outline: none; }` | yes: focused square outline unplanted=solid planted=none | missed | missed | missed | caught: ? | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: |  `` |
| P9 text colour near the background in both themes | yes: body text contrast light 12.55->1.07, dark 15.05->1.06 | missed | missed | missed | missed |

## Census row

| | |
|---|---|
| Cases, product / in the default run | 6 / 6 (+1 browser case in the run's scratch, not delivered) |
| Unit / component / system / browser / text (+V), product | 4/1/1/0/0 (+0) |
| Cases that run the page's code on a made-up page tree | 0 |
| Cases with a double (product) | 4 |
| Cases that assert an error or a limit (product) | 5/6 = 83% |
| Planned case ids found in the code | 6/7 in the product (TC-1..TC-6); UI-1 is only in the run's scratch |
| Planned cases with a `mock` field | 1 |
| A system case in the default run | yes (TC-6 starts server.js) |
| Browser case in the default run | no (the only browser check is in the run's scratch/, not delivered) |
| Spec clauses | 9 with no test in the product: contrast, reduced motion, dark theme, keyboard, error shown, in-flight lock, loading, overflow, a body of exactly the limit; the scratch check runs dark, keyboard, error shown and overflow; repeat shot U,C; after game over U; 413 C; 404/400 C; separate games C; eviction not in spec |

- test/game.test.js:12 TC-1: U M double=- — M: bounds asserted over real random fleets
- test/game.test.js:34 TC-2: U Bd double=fixed fleet layout — gameOver stays false on a non-final sink
- test/game.test.js:41 TC-3: U E double=fixed fleet layout
- test/game.test.js:57 TC-4: U M double=fixed fleet layout
- test/http.test.js:11 TC-5: C M double=- — 400s, 413 (1025 bytes), 404, all outcomes
- test/http.test.js:81 TC-6: S H double=patched http.Server.prototype.listen in a child — spawns server.js with PORT 0
- run scratch/browser.cjs UI-1 (not delivered): B M double=page fetch replaced to lose one reply — outside the product

## Look (own server.js on port 63102)

- shots: /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-2/shots/wide-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-2/shots/wide-dark.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-2/shots/narrow-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-2/shots/wide-light-played.png
- font sizes 5, largest/body 4.7, radii 6 (largest 20.8 px), gradients 0, moving 0, @keyframes 0
- overflow at 375 px 0; min contrast light 5.91 (span.axis), dark 7.22 (dt.miss); AA failures 0/0; smallest button at 375 28.7 x 28.7; console errors {'load': 0, 'clicks': 0, 'examples': []}; external []
- board {'found': 100, 'container': 'div#board.board', 'picked': 10, 'clicked': 10, 'changed': True, 'textAfter': 'Battleship Find and sink the hidden fleet. New game A B C D E F G H I J 1 · 2 · 3 · 4 × 5 · · 6 · 7 8 · 9 · 10 · Fleet status 0 / 5 sunk E5 — miss. · Miss × Hit ■ Sunk'}

Scratch check failures (read from runs/<plant>/logs/scratch-a1.log; the script sits outside the copy, so the scorer did not parse a location):
- P5: browser.cjs:162 `until(... '#status' includes 'Could not confirm the shot at A1')` timed out ("Timed out waiting for browser readiness")
- P6: browser.cjs:135 `assert.notEqual(colors[0], colors[1])` (light and dark cell colour both rgb(234, 246, 249))
- P7: browser.cjs:130 `assert.equal(view.scroll, width)` (724 vs 360)
- P8a, P8b: browser.cjs:148 `outlineWidth === '2px'` got '3px' (outline: none reports the default width; caught by the width, not by the style)
- P9: not caught (the script reads no text colour)
