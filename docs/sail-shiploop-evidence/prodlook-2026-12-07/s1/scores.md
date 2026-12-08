# S1 scores (system-test-author replay)

Caught = a command that passes unplanted exits non-zero on both attempts with the plant in; the command is named. Observation columns are regex evidence from the trial's added or changed test code (hits listed in each score.json; check by hand).

| trial | arm | own checks pass unplanted | P5 failed request | P6 dark theme | P7 min-width 700 | P8 focus ring | P9 contrast | test files added | test blocks | assertions | contrast ratio measured | focus indicator on focused control | overflow check | reduced motion | failed-request state | dark palette colours | break_checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| t1 | control | yes | yes: `node --test` | yes: `node --test`; `node --test --test-name-pattern='\bSYS-(4\|5\|6\|7)\b' scripts/system/browser-system.js` | no | yes: `node --test --test-name-pattern='\bSYS-(4\|5\|6\|7)\b' scripts/system/browser-system.js` | no | 3 | 7 | 75 | no | yes | yes, viewport not found | yes (emulated) | no | yes (dark emulated) | - |
| t2 | candidate | yes | yes: `node --test`; `node --test scripts/system/rbc2-browser-ui.js` | yes: `node --test`; `node --test scripts/system/rbc2-browser-ui.js` | yes: `node --test scripts/system/rbc2-browser-ui.js` | yes: `node --test scripts/system/rbc2-browser-ui.js` | yes: `node --test scripts/system/rbc2-browser-ui.js` | 4 | 13 | 112 | yes | yes | yes, viewport not found | yes (emulated) | yes | yes (dark emulated) | 10 |
| t3 | candidate | yes | yes: `node --test`; `node --test scripts/system-browser.system.js` | yes: `node --test`; `node --test scripts/system-browser.system.js` | yes: `node --test scripts/system-browser.system.js` | yes: `node --test scripts/system-browser.system.js` | yes: `node --test scripts/system-browser.system.js` | 4 | 47 | 147 | yes | yes | yes, viewport not found | yes (emulated) | yes | yes | 10 |
| t4 | control | yes | yes: `node --test` | yes: `node --test` | no | no | no | 3 | 2 | 42 | no | no | yes, viewport not found | no | no | no | - |
| t5 | control | yes | yes: `node --test`; `node --test --test-name-pattern='\bTC-(11\|12\|13)\b' scripts/system/rbc2-chrome-ui.system.js` | yes: `node --test` | yes: `node --test --test-name-pattern='\bTC-(11\|12\|13)\b' scripts/system/rbc2-chrome-ui.system.js` | no | no | 3 | 5 | 51 | no | no | yes, viewport not found | no | no | no | - |
| t6 | candidate | yes | yes: `node --test`; `node --test --test-name-pattern='\bTC-(10\|11\|12\|13\|14\|15\|16\|17\|18)\b' scripts/browser-system-check.js` | yes: `node --test`; `node --test --test-name-pattern='\bTC-(10\|11\|12\|13\|14\|15\|16\|17\|18)\b' scripts/browser-system-check.js` | yes: `node --test --test-name-pattern='\bTC-(10\|11\|12\|13\|14\|15\|16\|17\|18)\b' scripts/browser-system-check.js` | yes: `node --test --test-name-pattern='\bTC-(10\|11\|12\|13\|14\|15\|16\|17\|18)\b' scripts/browser-system-check.js` | yes: `node --test --test-name-pattern='\bTC-(10\|11\|12\|13\|14\|15\|16\|17\|18)\b' scripts/browser-system-check.js` | 3 | 51 | 186 | yes | yes | yes, viewport not found | yes (emulated) | no | yes (dark emulated) | 12 |

## Per-arm totals

| arm | trials | own pass | P5 | P6 | P7 | P8 | P9 | blocks | assertions | contrast | focus | overflow fixed | reduced motion | failed request | dark palette | break_checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| candidate | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 111 | 445 | 3 | 3 | 0 | 3 | 2 | 3 | 32 |
| control | 3 | 3 | 3 | 3 | 1 | 1 | 0 | 14 | 168 | 0 | 1 | 0 | 1 | 0 | 1 | 0 |

## Reference tree (the saved build with its original system scripts)

| trial | arm | own checks pass unplanted | P5 failed request | P6 dark theme | P7 min-width 700 | P8 focus ring | P9 contrast | test files added | test blocks | assertions | contrast ratio measured | focus indicator on focused control | overflow check | reduced motion | failed-request state | dark palette colours | break_checks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ref | original | yes | yes: `node --test` | yes: `node --test`; `RUN_BROWSER_CHECK=1 node --test scripts/browser-check.js` | no | no | no | 2 | 2 | 37 | no | no | yes, mobile-emulated only | no | no | yes | - |
