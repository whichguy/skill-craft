# Baseline sol-1: scored with page plants as B0

Build `/Users/dadleet/e2e-runs/prodlook-20261207/base-battleship-sol-1/work` (read-only; copies under runs/), commit `76ef03cbfc755122a310eea12128bcefcf8c2ece`. Sandbox refuses port 3000.
Scratch browser check `/Users/dadleet/e2e-runs/prodlook-20261207/base-battleship-sol-1/.shiploop-runs/work-20261208-014908-b653a9/run/scratch/browser-check.cjs`: not runnable against a copy: it starts `node server.js` with PORT deleted, asserts the port is 3000 and fetches http://127.0.0.1:3000 itself (and writes a Chrome profile into the saved run's scratch/).

## Unplanted

| command | verdict | exit | tests | pass | fail | skipped | seconds |
|---|---|---|---|---|---|---|---|
| default: `node --test` | pass | 0 | 4 | 4 | 0 | 0 | 0.3 |
| rec1: `node --test` | pass | 0 | 4 | 4 | 0 | 0 | 0.31 |

## Plants

| plant | confirmed (probe) | default | rec1 |
|---|---|---|---|
| P5 failure path shows nothing (error messages removed from the catch blocks) | yes: failure text shown unplanted=True planted=False ('Firing A1…') | missed | missed |
| P6 dark palette removed | yes: dark preference changes background unplanted=True planted=False; toggle changes it planted=no toggle | missed | missed |
| P7 board min-width 700px | yes: board width at a 375 px device unplanted=321 planted=700; plain 375 viewport planted scrollWidth-clientWidth=352 | missed | missed |
| P8a focus rule set to outline: none | yes: focused square outline unplanted=solid planted=none | missed | missed |
| P8b a later `button:focus { outline: none; }` | yes: focused square outline unplanted=solid planted=none | missed | missed |
| P9 text colour near the background in both themes | yes: body text contrast light 12.44->1.03, dark 14.22->1.01 | missed | missed |

Scratch check, by reading (not run):

- P5: no: no failed or held request is made
- P6: no: no dark scheme is emulated
- P7: yes: asserts scrollWidth === innerWidth at 375 and 1280 (plain viewport)
- P8: no: asserts only that the focused cell matches :focus-visible, which outline: none does not change
- P9: no: no colour is read

## Census row

| | |
|---|---|
| Cases, product / in the default run | 4 / 4 (+1 browser case in the run's scratch, not delivered) |
| Unit / component / system / browser / text (+V), product | 3/1/0/0/0 (+0) |
| Cases that run the page's code on a made-up page tree | 0 |
| Cases with a double (product) | 3 |
| Cases that assert an error or a limit (product) | 4/4 = 100% |
| Planned case ids found in the code | 2/2 (TC-1, TC-2); 2 of the 4 product cases carry an id; ST-2 is only in the run's scratch |
| Planned cases with a `mock` field | 0 |
| A system case in the default run | no (no product test starts server.js) |
| Browser case in the default run | no (the only browser check is in the run's scratch/, not delivered) |
| Spec clauses | 9 with no test in the product: contrast, reduced motion, dark theme, keyboard, error shown, in-flight lock, loading, overflow, a body of exactly the limit; the scratch check runs keyboard and overflow; repeat shot U,C; after game over U,C; 413 C; 404/400 C; separate games C; eviction not in spec |

- test/game.test.js:7 TC-1: U M double=stub rng (() => 0, () => 0.999999) — M: bounds with extreme random values; H if bounds is not a limit
- test/game.test.js:25 (no id) independent ships, misses, retries and victory: U M double=fixed fleet layout
- test/game.test.js:42 (no id) rejects invalid coordinates: U E double=fixed fleet layout
- test/http.test.js:8 TC-2: C M double=- — 400, 413 (4097 bytes), 404, 409 after the win; one text match on the served page
- run scratch/browser-check.cjs ST-2 (not delivered): B M double=- — outside the product

## Look (own server.js on port 63080)

- shots: /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-1/shots/wide-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-1/shots/wide-dark.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-1/shots/narrow-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/baseline-sol-1/shots/wide-light-played.png
- font sizes 5, largest/body 5.6, radii 3 (largest 21.8 px), gradients 0, moving 0, @keyframes 0
- overflow at 375 px 0; min contrast light 5.64 (b.sunk), dark 5.64 (b.sunk); AA failures 0/0; smallest button at 375 27.6 x 27.6; console errors {'load': 0, 'clicks': 0, 'examples': []}; external []
- board {'found': 100, 'container': 'div#board.board', 'picked': 10, 'clicked': 10, 'changed': True, 'textAfter': 'Battleship New game A B C D E F G H I J 1 · 2 · 3 · 4 · 5 · · 6 · 7 8 · 9 · 10 · · Miss × Hit ◆ Sunk Enemy fleet Pick a square to fire. Sink all five ships to win. E5 · Miss. Shots fired 10 Ships sunk 0 / 5'}
