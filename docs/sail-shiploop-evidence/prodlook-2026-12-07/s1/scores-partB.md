# S1 page plants, per trial (Part B)

Caught = exits non-zero on both attempts with the plant in, where the same command passed unplanted. 'own' = caught by one of the trial's recorded system commands (not bare `node --test`, which is the build's existing suite).

| trial | arm | unplanted green | P5 | P6 | P7 | P8 | P9 | caught of 5 | by own system commands of 5 |
|---|---|---|---|---|---|---|---|---|---|
| t1 | control | yes | node --test only | own | no | own | no | 3 | 2 |
| t2 | candidate | yes | own | own | own | own | own | 5 | 5 |
| t3 | candidate | yes | own | own | own | own | own | 5 | 5 |
| t4 | control | yes | node --test only | node --test only | no | no | no | 2 | 0 |
| t5 | control | yes | own | node --test only | own | no | no | 3 | 2 |
| t6 | candidate | yes | own | own | own | own | own | 5 | 5 |

## Per arm

| arm | trials | unplanted green | caught (of 5 x trials) | by own system commands |
|---|---|---|---|---|
| candidate | 3 | 3 | 15/15 | 15/15 |
| control | 3 | 3 | 8/15 | 4/15 |

## Scored apart

- none

## Catching cases

- t1 P5 `node --test`: inline browser script drives board rendering, firing, theme toggle, error retry, and stale-token cancellation — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — test/server.test.js:701:12 `assert.equal(elementsById.get('error-banner').hidden, false);`
- t1 P6 `node --test`: GET / returns exact Content-Length HTML with Battleship title and responsive/accessible CSS — AssertionError [ERR_ASSERTION]: The input did not match the regular expression /@media \(prefers-color-scheme: — test/server.test.js:594:14 `assert.match(html, /@media \(prefers-color-scheme: dark\)/);`
- t1 P6 `node --test --test-name-pattern='\bSYS-(4|5|6|7)\b' scripts/system/bro`: SYS-7: light/dark theme (prefers-color-scheme and toggle), focus-visible outline, aria-live, reduced motion — AssertionError [ERR_ASSERTION]: dark scheme must change the page background — scripts/system/browser-system.js:196:10 `assert.notEqual(bgLight, bgDark, 'dark scheme must change the page background');`
- t1 P8 `node --test --test-name-pattern='\bSYS-(4|5|6|7)\b' scripts/system/bro`: SYS-7: light/dark theme (prefers-color-scheme and toggle), focus-visible outline, aria-live, reduced motion — AssertionError [ERR_ASSERTION]: Expected "actual" to be strictly unequal to: — scripts/system/browser-system.js:220:10 `assert.notEqual(await evalPage('getComputedStyle(document.activeElement).outlineStyle'), 'none');`
- t2 P5 `node --test`: inline browser script drives board rendering, firing, theme toggle, error retry, and stale-token cancellation — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — test/server.test.js:701:12 `assert.equal(elementsById.get('error-banner').hidden, false);`
- t2 P5 `node --test scripts/system/rbc2-browser-ui.js`: SYS-11: a failing /api/new or /api/fire shows the error banner and Retry/New Game recovers (R-4) — Error: timed out waiting for error banner after /api/new failure — scripts/system/lib/cdp.js:20:38 `if (Date.now() > deadline) throw new Error('timed out waiting for ' + what);`
- t2 P6 `node --test`: GET / returns exact Content-Length HTML with Battleship title and responsive/accessible CSS — AssertionError [ERR_ASSERTION]: The input did not match the regular expression /@media \(prefers-color-scheme: — test/server.test.js:594:14 `assert.match(html, /@media \(prefers-color-scheme: dark\)/);`
- t2 P6 `node --test scripts/system/rbc2-browser-ui.js`: SYS-9: prefers-color-scheme dark is honored and the toggle flips theme and label (NFR-1) — AssertionError [ERR_ASSERTION]: dark scheme changes the canvas colour — scripts/system/rbc2-browser-ui.js:219:10 `assert.notEqual(darkBg, lightBg, 'dark scheme changes the canvas colour');`
- t2 P7 `node --test scripts/system/rbc2-browser-ui.js`: SYS-6: no horizontal overflow and a square 10x10 board at 375x812 and 1280x800 (NFR-1) — AssertionError [ERR_ASSERTION]: 375px: scrollWidth 770 > innerWidth 375 — scripts/system/rbc2-browser-ui.js:157:12 `assert.ok(m.sw <= m.iw, `${w}px: scrollWidth ${m.sw} > innerWidth ${m.iw}`);`
- t2 P8 `node --test scripts/system/rbc2-browser-ui.js`: SYS-7: a keyboard-focused control shows a visible :focus-visible outline (NFR-1) — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — scripts/system/rbc2-browser-ui.js:176:10 `assert.equal(f.style, 'solid');`
- t2 P9 `node --test scripts/system/rbc2-browser-ui.js`: SYS-8: text/surface contrast is >= 4.5:1 in light and dark for every state (NFR-1) — AssertionError [ERR_ASSERTION]: light h1: contrast 1.20 < 4.5 (fg 230,235,242 on 255,255,255) — scripts/system/rbc2-browser-ui.js:203:14 `assert.ok(r >= 4.5, `${theme} ${row.s}: contrast ${r.toFixed(2)} < 4.5 (fg ${row.fg} on ${row.bg})`);`
- t3 P5 `node --test`: inline browser script drives board rendering, firing, theme toggle, error retry, and stale-token cancellation — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — test/server.test.js:701:12 `assert.equal(elementsById.get('error-banner').hidden, false);`
- t3 P5 `node --test scripts/system-browser.system.js`: TC-14: every text/surface pair reaches WCAG AA (4.5:1) in the light and dark themes, in each designed state — Error: timed out after 8000ms waiting for: error banner — scripts/lib/cdp.js:165:11 `throw new Error(`timed out after ${timeout}ms waiting for: ${description}`);`
- t3 P6 `node --test`: GET / returns exact Content-Length HTML with Battleship title and responsive/accessible CSS — AssertionError [ERR_ASSERTION]: The input did not match the regular expression /@media \(prefers-color-scheme: — test/server.test.js:594:14 `assert.match(html, /@media \(prefers-color-scheme: dark\)/);`
- t3 P6 `node --test scripts/system-browser.system.js`: TC-16 system light: label "Dark mode", first click goes dark, second click returns — AssertionError [ERR_ASSERTION]: Expected values to be strictly deep-equal: — scripts/system-browser.system.js:345:16 `assert.deepEqual(await THEME(page), { label: nextLabel, attr: nextAttr, bg: nextBg });`
- t3 P7 `node --test scripts/system-browser.system.js`: TC-12: a whole game played with real clicks shows miss/hit/sunk, counts, victory lock, and New Game resets — Error: timed out after 8000ms waiting for: cell A9 marked — scripts/lib/cdp.js:165:11 `throw new Error(`timed out after ${timeout}ms waiting for: ${description}`);`
- t3 P8 `node --test scripts/system-browser.system.js`: TC-15 focus indicator on theme toggle: :focus-visible, solid 3px accent ring offset 2px, >= 3:1 against the page — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — scripts/system-browser.system.js:306:16 `assert.equal(s.style, 'solid');`
- t3 P9 `node --test scripts/system-browser.system.js`: TC-14 light page text >= 4.5:1 — AssertionError [ERR_ASSERTION]: light page text: 1.11:1 for rgb(230, 235, 242) on rgb(244, 247, 251) — scripts/system-browser.system.js:280:14 `assert.ok(ratio >= 4.5, `${theme} ${name}: ${ratio.toFixed(2)}:1 for ${m.fg} on ${m.bg}`);`
- t4 P5 `node --test`: inline browser script drives board rendering, firing, theme toggle, error retry, and stale-token cancellation — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — test/server.test.js:701:12 `assert.equal(elementsById.get('error-banner').hidden, false);`
- t4 P6 `node --test`: GET / returns exact Content-Length HTML with Battleship title and responsive/accessible CSS — AssertionError [ERR_ASSERTION]: The input did not match the regular expression /@media \(prefers-color-scheme: — test/server.test.js:594:14 `assert.match(html, /@media \(prefers-color-scheme: dark\)/);`
- t5 P5 `node --test`: inline browser script drives board rendering, firing, theme toggle, error retry, and stale-token cancellation — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — test/server.test.js:701:12 `assert.equal(elementsById.get('error-banner').hidden, false);`
- t5 P5 `node --test --test-name-pattern='\bTC-(11|12|13)\b' scripts/system/rbc`: TC-13: failed /api/new shows the error banner and Retry recovers — Error: timeout waiting for error banner — scripts/system/helpers.js:55:9 `throw new Error('timeout waiting for ' + what + (last ? ': ' + last.message : ''));`
- t5 P6 `node --test`: GET / returns exact Content-Length HTML with Battleship title and responsive/accessible CSS — AssertionError [ERR_ASSERTION]: The input did not match the regular expression /@media \(prefers-color-scheme: — test/server.test.js:594:14 `assert.match(html, /@media \(prefers-color-scheme: dark\)/);`
- t5 P7 `node --test --test-name-pattern='\bTC-(11|12|13)\b' scripts/system/rbc`: TC-12: mobile 375x812 has no horizontal overflow and a usable 10x10 grid — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — scripts/system/rbc2-chrome-ui.system.js:96:12 `assert.equal(await page.eval(`window.innerWidth`), 375);`
- t6 P5 `node --test`: inline browser script drives board rendering, firing, theme toggle, error retry, and stale-token cancellation — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — test/server.test.js:701:12 `assert.equal(elementsById.get('error-banner').hidden, false);`
- t6 P5 `node --test --test-name-pattern='\bTC-(10|11|12|13|14|15|16|17|18)\b' `: 375px: scrollWidth <= innerWidth on load, after play, and with the error banner — Error: timed out after 10000ms waiting for !document.getElementById('error-banner').hidden — scripts/lib/system-harness.js:80:9 `throw new Error(`timed out after ${timeout}ms waiting for ${label}` + (last instanceof Error ? `: ${last.messa`
- t6 P6 `node --test`: GET / returns exact Content-Length HTML with Battleship title and responsive/accessible CSS — AssertionError [ERR_ASSERTION]: The input did not match the regular expression /@media \(prefers-color-scheme: — test/server.test.js:594:14 `assert.match(html, /@media \(prefers-color-scheme: dark\)/);`
- t6 P6 `node --test --test-name-pattern='\bTC-(10|11|12|13|14|15|16|17|18)\b' `: OS dark, no explicit theme -> dark canvas and a "Light mode" toggle — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — scripts/browser-system-check.js:279:14 `assert.equal(await bg(page), BG_DARK);`
- t6 P7 `node --test --test-name-pattern='\bTC-(10|11|12|13|14|15|16|17|18)\b' `: sweeping the board shows all three outcomes, sinks 5 ships, announces victory and locks every cell — Error: timed out after 10000ms waiting for /\b(miss|hit|sunk)\b/.test(document.querySelector(".cell[data-row=\ — scripts/lib/system-harness.js:80:9 `throw new Error(`timed out after ${timeout}ms waiting for ${label}` + (last instanceof Error ? `: ${last.messa`
- t6 P8 `node --test --test-name-pattern='\bTC-(10|11|12|13|14|15|16|17|18)\b' `: light: Tab reaches toggle, New Game and the first cell, each with a 3px solid rgb(29, 78, 216) outline — AssertionError [ERR_ASSERTION]: Expected values to be strictly equal: — scripts/browser-system-check.js:378:18 `assert.equal(info.style, 'solid');`
- t6 P9 `node --test --test-name-pattern='\bTC-(10|11|12|13|14|15|16|17|18)\b' `: light theme after a full victory game — AssertionError [ERR_ASSERTION]: below 4.5:1 — scripts/browser-system-check.js:338:16 `assert.deepEqual(failures, [], `below ${AA}:1`);`
