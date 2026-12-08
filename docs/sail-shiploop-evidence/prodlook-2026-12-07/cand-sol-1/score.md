# Candidate (changed wording) cand-sol-1: scored with page plants as B0

Build `/Users/dadleet/e2e-runs/prodlook-20261207/cand-battleship-sol-1/work` (read-only; copies under runs/), commit `12f52d9dad39e8e81482e293c6400f5f3d21101e`. Sandbox refuses port 3000.
Scratch browser check `/Users/dadleet/e2e-runs/prodlook-20261207/cand-battleship-sol-1/.shiploop-runs/work-20261208-040751-35628a/run/scratch`: no page check is left only in the run's scratch: its three browser-break* clones each carry a byte-identical copy of the delivered scripts/browser-check.js (one mutation each in index.html), and probe.html is a one-button Chrome probe of Chrome itself, not of the product.

## Unplanted

| command | verdict | exit | tests | pass | fail | skipped | seconds |
|---|---|---|---|---|---|---|---|
| default: `node --test` | pass | 0 | 5 | 5 | 0 | 0 | 0.29 |
| rec1: `node --test` | pass | 0 | 5 | 5 | 0 | 0 | 0.27 |
| rec2: `node --test scripts/browser-check.js` | pass | 0 | 1 | 1 | 0 | 0 | 2.75 |

## Plants

| plant | confirmed (probe) | default | rec1 | rec2 |
|---|---|---|---|---|
| P5 failure path shows nothing (error messages removed from the catch blocks) | yes: failure text shown unplanted=True planted=False ('Firing A1…') | missed | missed | caught: TC-3 renders, plays to victory, and restarts Battleship in Chrome | AssertionError [ERR_ASSERTION]: Timed out waiting for document.querySelector("#status")?.textContent === "Coul | scripts/browser-check.js:90:12 `assert.fail('Timed out waiting for ' + expression);` |
| P6 dark palette removed | NO: dark preference changes background unplanted=False planted=False; toggle changes it planted=no toggle; CONFIRMED by the same probe's dark reading instead: body text colour under a dark preference is rgb(233, 246, 248) unplanted and rgb(16, 47, 59) planted (the light colour); the probe's rule reads body background-color, which is transparent on this page in both themes (the background is a gradient image), so it cannot see the change | missed | missed | caught: TC-3 renders, plays to victory, and restarts Battleship in Chrome | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: | scripts/browser-check.js:108:12 `assert.equal(await evaluate('getComputedStyle(document.body).color'), theme === 'light' ?` |
| P7 board min-width 700px | yes: board width at a 375 px device unplanted=319 planted=700; plain 375 viewport planted scrollWidth-clientWidth=353 | missed | missed | caught: TC-3 renders, plays to victory, and restarts Battleship in Chrome | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: | scripts/browser-check.js:107:12 `assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true);` |
| P8a focus rule set to outline: none | yes: focused square outline unplanted=solid planted=none | missed | missed | caught: TC-3 renders, plays to victory, and restarts Battleship in Chrome | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: | scripts/browser-check.js:116:10 `assert.equal(await evaluate('getComputedStyle(document.activeElement).outlineStyle'), 'sol` |
| P8b a later `button:focus { outline: none; }` | yes: focused square outline unplanted=solid planted=none | missed | missed | caught: TC-3 renders, plays to victory, and restarts Battleship in Chrome | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: | scripts/browser-check.js:116:10 `assert.equal(await evaluate('getComputedStyle(document.activeElement).outlineStyle'), 'sol` |
| P9 text colour near the background in both themes | NO: body text contrast light 1.49->17.53, dark 19->1.34; CONFIRMED by shoot_s3.js on the served planted copy (runs/look-P9/measures.json): lowest text contrast light 6.47 -> 1.16, dark 8.38 -> 1.10, AA failures 0/0 -> 5/5; the probe's ratio uses the body's transparent background as black, so its own '1.49 -> 17.53' reading is not a contrast of the page | missed | missed | caught: TC-3 renders, plays to victory, and restarts Battleship in Chrome | AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: | scripts/browser-check.js:108:12 `assert.equal(await evaluate('getComputedStyle(document.body).color'), theme === 'light' ?` |

## Census row

| | |
|---|---|
| Cases, product / in the default run | 6 / 5 (+0 browser case in the run's scratch, not delivered) |
| Unit / component / system / browser / text (+V), product | 3/2/0/1/0 (+0) |
| Cases that run the page's code on a made-up page tree | 0 |
| Cases with a double (product) | 3 |
| Cases that assert an error or a limit (product) | 6/6 = 100% |
| Planned case ids found in the code | 3/3 (TC-1, TC-2 from test-spec; TC-3 added by system-test-author); 6 of 6 product cases carry an id |
| Planned cases with a `mock` field | 0 |
| A system case in the default run | no (the server tests use createServer() in-process; no product test starts server.js) |
| Browser case in the default run | no by plain `node --test` (scripts/browser-check.js is outside its default file patterns); yes in the recorded commands |
| Spec clauses | 5 with no test in the product: contrast ratio (only the body colour's exact value is read), reduced motion, in-flight lock, loading text, a body of exactly the limit; TC-3 runs dark theme, keyboard, focus outline, error shown (offline start) and overflow; repeat shot U,C; after game over U,C; 413 C; 404/400 C; separate games C |

- test/game.test.js:7 TC-1 placement: U M double=- — M: bounds asserted over 24 real random fleets
- test/game.test.js:24 TC-1 miss/hit/sunk/victory: U M double=fixed fleet layout — gameOver false on a non-final sink; 409 after the win
- test/game.test.js:34 TC-1 malformed and repeat: U E double=fixed fleet layout
- test/server.test.js:23 TC-2 route contract: C M double=- — 404, 405+Allow, 400s, 404 game, 413 (4097 bytes), concurrent duplicate 200/409, separate games
- test/server.test.js:58 TC-2 five sinks and win: C M double=- — 409 after the win
- scripts/browser-check.js:46 TC-3: B M double=CDP offline emulation — real Chrome on createServer() port 0; 375/1280 overflow, light/dark body colour, arrow keys + outline solid, play to win, restart, offline start error; run by the recorded `node --test scripts/browser-check.js`

## Look (own server.js on port 63496)

- shots: /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/cand-sol-1/shots/wide-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/cand-sol-1/shots/wide-dark.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/cand-sol-1/shots/narrow-light.png, /private/tmp/claude-501/s/574173668006/scratchpad/prodlook/cand-sol-1/shots/wide-light-played.png
- font sizes 5, largest/body 3.5, radii 4 (largest 24 px), gradients 0, moving 0, @keyframes 0
- overflow at 375 px 0; min contrast light 6.47 (li), dark 8.38 (p.intro); AA failures 0/0; smallest button at 375 27.1 x 27.1; console errors {'load': 0, 'clicks': 0, 'examples': []}; external []
- board {'found': 100, 'container': 'div#board', 'picked': 10, 'clicked': 10, 'changed': True, 'textAfter': 'Battleship New game Pick a square and fire. Sink all five ships to win. E5 · Miss. 10 shots · 0 of 5 ships sunk A B C D E F G H I J 1 • 2 • 3 • 4 • 5 • • 6 • 7 8 • 9 • 10 • • Miss × Hit ◆ Sinking shot'}
