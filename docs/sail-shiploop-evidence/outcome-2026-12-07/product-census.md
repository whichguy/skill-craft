# Census of nine built products (Battleship ×6, Checkers ×3), 2026-12-07
Report of a read-only census agent (Sonnet), asked by the reviewing session on 2026-12-07. Kept whole. The counts are the agent's own, taken by script from each product's tracked files under ~/e2e-runs/sail-first2-20261206-2110/live and ~/e2e-runs/sail-pass-20261202-135838/live; the journal marks which ones the reviewing session took again. Labels: A = voyage sail-first2-20261206-2110, B = voyage sail-pass-20261202-135838; b = Battleship, k = Checkers; the digit is the cycle.

date -u: Mon Dec  7 20:27:43 UTC 2026

Scripts and raw output are in /private/tmp/claude-501/s/574173668006/scratchpad/agentF/ (an.py with an.out, srv2.out, defs.py with defs.out, rec2.out). Nothing was changed, run or killed. Labels: A-b1..b3 are Voyage A Battleship c1..c3. B-b1..b3 are Voyage B Battleship. B-k1..k3 are Voyage B Checkers. Checkers c3 is the folder named `checkers-c3`; the sibling `checkers-c3.failed-20261204-041739` was not counted. All nine ran on the Antigravity host with the same model (`gemini-pro-orchestrator-neon`), per invocation.json.

## 1. Files and where the page lives
| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| tracked files / bytes (incl. docs) | 13 / 99,240 | 13 / 118,098 | 10 / 121,844 | 11 / 103,539 | 13 / 123,989 | 13 / 113,963 | 14 / 105,381 | 10 / 88,065 | 12 / 106,643 |
| page file | public/index.html, 722 lines, 20,250 B | public/index.html, 752 lines, 21,605 B | EMBEDDED server.js lines 42-644 (template literal), ~17,084 B of 22,452 B | EMBEDDED server.js lines 57-462, ~12,962 B of 18,467 B; 100 board buttons built by server-side `renderGridMarkup()` | public/index.html, 713 lines, 19,604 B | public/index.html, 720 lines, 20,826 B | EMBEDDED lib/page.js lines 12-445, ~13,411 B | public/index.html, 540 lines, 15,032 B | EMBEDDED src/page.js lines 15-688, ~20,172 B |
| CSS bytes / lines | 8,903 / 415 | 8,197 / 383 | 7,608 / 341 | 5,708 / 221 | 9,048 / 418 | 8,528 / 386 | 5,907 / 230 | 6,598 / 301 | 7,660 / 337 |
| JS bytes / lines | 8,533 / 235 | 10,796 / 294 | 7,697 / 209 | 5,778 / 146 | 8,301 / 231 | 10,013 / 273 | 6,158 / 175 | 7,226 / 199 | 11,020 / 297 |
| package.json | yes | yes | no | yes | yes | yes | yes | no | yes |

In all nine, CSS and JS are inline `<style>` and `<script>` in the one page. There are 0 `<link rel=stylesheet>` and 0 `<script src>`. No product has separate .css or client .js files.

## 2. Markup
| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| doctype | `<!doctype html>` | `<!doctype html>` | `<!DOCTYPE html>` | `<!doctype html>` | `<!DOCTYPE html>` | `<!DOCTYPE html>` | `<!doctype html>` | `<!doctype html>` | `<!DOCTYPE html>` |
| lang | en, plus data-theme="light" | en | en | en | en | en | en | en | en, plus data-theme="light" |
| viewport meta | yes | yes | yes | yes | yes | yes | yes | yes | yes |
| header / main / nav / footer | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 | 1/1/0/0 |
| section / aside | 3 / 1 | 1 / 1 | 1 / 1 | 1 / 1 | 4 / 1 | 1 / 1 | 1 / 0 | 1 / 0 | 2 / 0 |
| h1 / h2 / h3 | 1/2/0 | 1/3/0 | 1/1/0 | 1/1/0 | 1/2/0 | 1/1/0 | 1/0/0 | 1/0/0 | 1/0/0 |
| static `<button>` in HTML | 2 | 2 | 3 | 1 | 1 | 1 | 1 | 2 | 2 |
| board buttons (one per cell) | 100, created by JS | 100, JS | 100, JS | 100, server-rendered | 100, JS | 100, JS | 64, JS | 64, JS | 64, JS |
| clickable non-buttons (onclick on div/td/span, or listeners on them) | 0 | 0 | 0 | 0 (one delegated listener on the board, filtered to `button.cell`) | 0 | 0 | 0 | 0 | 0 |
| board built from | `div role=grid` plus CSS grid, 0 `<table>` | same | same | same | same | same | same | same | same |
| aria-* occurrences (page source, incl. setAttribute) | 11: hidden, label, live, pressed | 11: hidden, label, live | 5: label, live | 6: label, live (the 100 server-rendered cells add more) | 14: busy, hidden, label, live | 14: hidden, label, live | 15: busy, hidden, label, live, pressed | 7: hidden, label, live, pressed | 7: hidden, label, live |
| role= count (values) | 2 (grid, status) | 4 (alert, grid, status) | 2 (alert, grid) | 2 (grid, status) | 2 (grid, status) | 2 (grid, status) | 4 (alert, grid, status) | 1 (grid) | 1 (grid) |
| aria-live | 1 | 2 | 1 | 1 | 1 | 1 | 2 | 1 | 2 |
| title | Battleship | Battleship | Battleship | Battleship | Battleship | Battleship | Checkers | Checkers | Checkers |

## 3. CSS
| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| custom properties | 56 | 51 | 66 | 24 | 53 | 55 | 39 | 48 | 47 |
| @media queries | max-width:820px; prefers-reduced-motion | prefers-color-scheme:dark; max-width:760px; reduced-motion | dark; min-width:780px; reduced-motion | dark; max-width:760px; reduced-motion | dark; max-width:840px; max-width:440px; reduced-motion | dark; max-width:720px; reduced-motion | dark; max-width:480px; reduced-motion | reduced-motion only | max-width:480px; reduced-motion |
| display:grid / flex | 3 / 11 | 4 / 8 | 3 / 7 | 4 / 4 | 3 / 10 | 6 / 8 | 1 / 8 | 1 / 9 | 1 / 11 |
| `:focus` (plain) / `:focus-visible` | 0 / 2 | 0 / 2 | 0 / 1 | 0 / 2 | 0 / 2 | 0 / 2 | 0 / 2 | 0 / 1 | 0 / 1 |
| transition / animation declarations / @keyframes | 4 / 1 / 0 | 3 / 0 / 0 | 4 / 0 / 0 | 3 / 0 / 0 | 3 / 0 / 0 | 2 / 0 / 0 | 4 / 1 / 0 | 4 / 0 / 0 | 3 / 0 / 0 |
| distinct colour literals | 52 | 40 | 35 | 21 | 42 | 38 | 35 | 50 | 55 |
| box-shadow / border-radius / gradient | 2 / 10 / 0 | 2 / 8 / 0 | 2 / 10 / 0 | 1 / 7 / 0 | 2 / 9 / 0 | 2 / 10 / 0 | 5 / 9 / 0 | 6 / 8 / 2 | 7 / 11 / 2 |

font-family values, verbatim:
- A-b1, B-b2, B-k3: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`
- A-b2: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif`, plus `ui-monospace, SFMono-Regular, Menlo, monospace`
- A-b3, B-k2: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- B-b1: `system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif`
- B-b3: `ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
- B-k1: `system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`

## 4. Client JS
| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| var / let / const | 0/4/39 | 0/8/39 | 0/7/33 | 0/4/34 | 0/3/28 | 0/17/34 | 0/7/20 | 0/8/24 | 0/9/39 |
| fetch( / async / await | 2/2/4 | 2/2/4 | 2/2/4 | 2/2/4 | 2/2/4 | 2/2/4 | 2/2/4 | 2/2/4 | 2/2/4 |
| innerHTML assignments | 2 (`= ''` only) | 2 (`= ''`) | 2 (`= ''`) | 0 | 0 | 0 | 0 | 0 | 2 (`= ''`) |
| keyboard listeners | yes (keydown, `handleGridKey`) | yes (3 keydown refs, `handleCellKeyDown`) | no (native buttons only) | yes (keydown on board, arrow keys) | no | yes (3 keydown refs) | no | no | yes (3 keydown refs) |
| tabindex | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

No innerHTML assignment inserts server or user data. Every one is a clear to the empty string, and all text goes in through textContent.

Failed-request handling is "yes" in all nine. One quoted line each:
- A-b1: `setStatus(`Could not start a new game (${err.message}). Click New Game to retry.`, 'error');`
- A-b2: `if (!res.ok || !data || typeof data.id !== 'string') {`, which feeds a `role="alert"` error banner
- A-b3: `errorTextEl.textContent = message;`, plus a retry button
- B-b1: `setStatus(err.message || 'Unable to start a new game. Click New Game to retry.', 'error');`
- B-b2: `setStatus(err.message || 'Unable to start a new game.', 'error');`
- B-b3: `setStatus(err instanceof Error ? err.message : 'Unable to start a new game.', 'error');`
- B-k1: `setBanner(errorBannerEl, 'Failed to start game.');`
- B-k2: `setStatus('Network error starting new game.', 'error');`
- B-k3: `if (!res.ok) throw new Error('HTTP ' + res.status);`

## 5. Server
| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| require (verbatim) | node:http, node:fs, node:path, ./lib/battleship; lib: node:crypto | same as A-b1 | node:http, ./lib/game; lib: node:crypto | node:http, ./lib/battleship; lib: node:crypto | node:fs, node:http, node:path, ./src/game; game: node:crypto | node:fs, node:http, node:path, ./game; game: node:crypto | node:http, node:crypto, ./lib/checkers, ./lib/page | node:http, node:crypto, node:fs, node:path, ./lib/checkers | node:http, node:crypto, ./src/checkers, ./src/page |
| headers | none | `'Cache-Control': 'no-store'` (JSON and page) | none | none | `'Cache-Control': 'no-store'` | `'Cache-Control': 'no-store'` | none | none | none |
| body limit | yes, `MAX_BODY_BYTES = 16 * 1024`, 413 | yes, `DEFAULT_MAX_BODY_BYTES = 16 * 1024`, 413 | yes, `MAX_BODY_BYTES = 16 * 1024`, 413 | yes, `MAX_BODY_BYTES = 16384`, 413 | yes, `16 * 1024`, 413 | yes, `16 * 1024`, 413 | yes, `16 * 1024`, 413 | yes, `64 * 1024` | yes, `64 * 1024`, 413 |
| JSON parse error | yes, 400 'Invalid JSON body' | yes, 400 'Malformed JSON body' | yes, 400 'Malformed JSON body' | yes, 400 'Malformed JSON body' | yes, 400 INVALID_JSON 'Malformed JSON payload.' | yes, 400 'Malformed JSON request body' | yes, 400 'Invalid JSON body' | yes, 400 'Invalid JSON' | yes, 400 'Invalid JSON' |
| unknown route | 404 | 404 | 404 ('Not found: <path>') | 404 | 404 | 404 | 404 | 404 ({ok:false}) | 404 |
| game store bounded | yes, maxGames=1000, oldest deleted | yes, 1000, FIFO | NO (Map, no eviction) | yes, 1000 | yes, 1000 | yes, 1000 | NO | NO | NO |

- No product sets Content-Security-Policy or X-Content-Type-Options.
- A 405 with an Allow header appears in the Battleship servers by grep (A-b1, A-b3 and B-b1 confirmed; B-b2's 405 line sits in an error map and B-b3's grep hits sit at server.js lines 126/139/149). No 405 line appears in the three Checkers servers.

## 6. Tests and docs
| | A-b1 | A-b2 | A-b3 | B-b1 | B-b2 | B-b3 | B-k1 | B-k2 | B-k3 |
|---|---|---|---|---|---|---|---|---|---|
| test files / cases (line-start `test(`/`it(`) | 2 / 9 | 3 / 15 | 2 / 8 | 3 / 16 | 3 / 16 | 3 / 14 | 5 / 14 | 2 / 17 | 3 / 13 |
| README.md lines | 36 | 41 | 44 | 55 | 44 | 38 | 42 | 54 | 38 |
| docs/ files and lines (architecture / environment / spec) | 84 / 113 / 59 | 62 / 101 / 86 | 69 / 156 / 80 | 75 / 107 / 101 | 69 / 125 / 81 | 69 / 151 / 104 | 103 / 127 / 86 | 67 / 97 / 113 | 67 / 179 / 73 |

All docs are under docs/shiploop/. Every product also has 1-2 browser or e2e scripts (120-410 lines) outside test/.

## 7. Recorded choices
Common to all nine: spec.md and architecture.md cite `GUIDES/platforms/ui.md#light-expressive-starting-point` for appearance. Eight also cite `GUIDES/platforms/node-express.md`; the ninth, B-k2, does not name a node-express guide in the grep. The guide sits at `<run>/home/.antigravity-e2e/.agents/plugins/shiploop/skills/shiploop/references/platforms/ui.md`. The "defaults" lists are in `<run folder>/.shiploop-runs/work-*/run/state.md` under the key `defaults`. The count is in result.json `shiploop.summary_facts.defaults_count`.

**A-b1** (defaults_count 4)
- spec.md:46: "Presents a light-first nautical/Gemini-inspired surface hierarchy (`#f6f8fc` canvas, elevated cards, crisp typography, tactile board frame) alongside automatic `prefers-color-scheme: dark` and a manual light/dark toggle (default of 2026-12-07)."
- spec.md:47: "...zero horizontal overflow at both narrow (`375px`) and wide (`1280px`) viewports."
- architecture.md:7: "Self-contained HTML5, CSS3, and vanilla ES2022+ JavaScript served directly from `public/index.html` by `server.js` (no external CDN, fonts, or build step)."
- architecture.md AD-3: "Single static HTML document with embedded CSS/JS, light-first nautical Gemini-inspired surface palette..."
- state.md default: "Start with a light-first expressive nautical interface with an explicit dark/light theme toggle and prefers-color-scheme support." Alternative offered: "Default to dark-only naval radar styling with no light theme."
- Other default topics: JSON id field and 0-based coordinates; fleet and repeat shots; game store kept in memory, bounded to 1000.

**A-b2** (3)
- spec.md:71: "Material 3 Expressive-inspired luminous light surface with automatic `prefers-color-scheme: dark` theme option; centered 10×10 tactical grid, right/bottom fleet status panel, and live status bar."
- architecture.md:6: "Self-contained HTML5/CSS3/vanilla ES6+ page in `public/index.html` ... (zero external fonts, stylesheets, scripts, or build bundlers)."
- architecture.md AD-4: "Inline CSS/JS in `public/index.html` guarantees zero broken static sub-requests on `GET /`"
- state.md default: "Present a light-first luminous interface with automatic prefers-color-scheme: dark support, 10x10 coordinate grid (A-J, 1-10), fleet tracker, and shot/accuracy HUD." Alternative: "Present a dark-first naval radar theme."
- Other defaults: fleet; HTTP codes for duplicate shots.

**A-b3** (3)
- architecture.md:7: "Self-contained HTML5/CSS3/vanilla ES6+ served directly by `server.js` at `GET /` (zero external fonts, CDNs, or build tools)."
- architecture.md AD-3 (about line 62): "Serving HTML/CSS/JS directly from `server.js` requires zero static asset dependencies."
- spec.md:58: "Light-first Material 3 Expressive inspired naval/oceanic palette ... with dark-mode support via `prefers-color-scheme: dark` and a manual light/dark toggle"
- spec.md:60: "Native `<button>` cells with descriptive `aria-label` coordinates and status, visible `:focus-visible` outlines, WCAG AA text/surface contrast, `aria-live` status updates, and `@media (prefers-reduced-motion: reduce)`"
- state.md default: "Opening GET / automatically starts a game via GET /api/new, renders a light-first (dark-option) 10x10 clickable grid with shot/fleet HUD, and locks board firing on gameOver: true until the player clicks New Game."
- Other defaults: fleet and JSON shape; coordinates and repeat shots.

**B-b1** (5)
- architecture.md:7: "Self-contained HTML5, CSS3 (custom properties, light expressive default + `prefers-color-scheme: dark`, CSS Grid, `prefers-reduced-motion`), and vanilla ES2022 browser JS served inline by `GET /`."
- architecture.md AD-4: "`renderHtml()` serves a self-contained single page"
- spec.md:80: "Light expressive starting point (luminous light canvas, subtly tinted layered surfaces, confident sans-serif typography, crafted 10×10 tactical board frame ..., restrained oceanic cobalt/coral accents, plus `prefers-color-scheme: dark` theme support)."
- state.md default: "Opening GET / automatically starts a game via GET /api/new, presents a light expressive interface (with dark mode via OS prefers-color-scheme), disables already-fired cells, supports keyboard arrow navigation, and provides a New Game button to reset anytime." Alternative: "Require the player to click Start Game before the board is playable, or use a dark-only theme."
- Other defaults: fleet; repeat shot returns 200 with alreadyFired; extra response fields and error codes; game store bound.

**B-b2** (5)
- architecture.md:8: "Self-contained HTML5, CSS3 (light-first tonal palette + `prefers-color-scheme: dark` + `prefers-reduced-motion`), and vanilla browser JS in `public/index.html`."
- spec.md:65: "Light-first tonal surface system (`#f6f8fc` canvas, `#ffffff` elevated cards, crisp maritime blue accent, dark-slate text) with automatic `@media (prefers-color-scheme: dark)` dark palette and zero external network fonts/assets."
- state.md default: "The GET / page uses a light-first UI with automatic dark-mode support, A-J / 1-10 grid labels, a New Game reset button, live shot/hit/ships-remaining counters, and a fleet tracker." Alternative: "Only render a minimal dark or unstyled grid without fleet status or New Game button."
- Other defaults: fleet; 0-indexed coordinates; 409 for repeat or post-gameOver shots; extra response fields.

**B-b3** (5)
- architecture.md:7: "Self-contained HTML5 + CSS + vanilla ES module/inline `<script>` served by `GET /` from `public/index.html` (no build step, no external fonts/CDNs/libraries)."
- spec.md:86: "Standalone light-first Material-expressive coastal/naval control surface (clean light oceanic/slate canvas `#f4f7fb`, ...)"
- spec.md:89: "Semantic grid controls with coordinate `aria-label`s (e.g. `Row 1 Column A`), keyboard arrow-key navigation across grid cells, visible `:focus-visible` rings, WCAG AA text/control contrast..."
- state.md default: "The page opens in a light coastal-slate theme (following system dark mode automatically), renders a 10x10 button grid (rows 1-10, cols A-J) with fleet status pills, shot counters, keyboard navigation, and a 'New Game' button." Alternative: "Start in dark mode only or use minimal unstyled table cells without keyboard arrow navigation."
- Other defaults: fleet and touching ships; repeat shot returns 400; PORT=0; game store bound.

**B-k1** (4)
- architecture.md:7: "Self-contained HTML5 + CSS3 + vanilla ES2022 client script generated by `lib/page.js` and served at `GET /`."
- spec.md:75: "Light canvas default (`#f5f3ef` surface, tonal cards, crafted walnut/linen board frame, distinct crimson vs obsidian pieces with gold crown SVG/glyph for kings) plus `@media (prefers-color-scheme: dark)` dark theme support"
- architecture.md:93: "Tactile craft studio aesthetic — stone canvas (`#f5f3ef` light / `#121110` dark)..."
- defaults list has NO appearance item. Its four items are: the id field name, the status code for an illegal move, PORT=0, and multi-jump rules.

**B-k2** (3)
- architecture.md:6: "Self-contained HTML5/CSS3/vanilla JS single-page board in `public/index.html`, styled per `GUIDES/platforms/ui.md#light-expressive-starting-point`."
- spec.md:107: "Light-first Material-3-inspired surface palette (`#f6f7fb` canvas, elevated `#ffffff` card, rich `#b58863` / `#f0d9b5` playable/light board squares, ...) with a light/dark theme toggle."
- defaults list has NO appearance item (the id field and response shape, multi-jump, winner and status codes).

**B-k3** (6)
- architecture.md:6: "Self-contained HTML5, CSS3 (CSS custom properties for light/dark themes, responsive Grid layout, `@media (prefers-reduced-motion: reduce)`), and vanilla ES6+ DOM JavaScript served at `GET /`."
- spec.md:60: "Light expressive starting point (airy tonal surfaces, warm checkerboard frame, tactile radial/layered pieces, clean sans-serif system font stack, crisp focus rings) with a built-in dark theme option (`prefers-color-scheme` + accessible theme toggle)."
- state.md default (only UI item): "The browser page fetches GET /api/new on load (and on clicking New Game), submits every move via POST /api/move, and renders the server-returned board, turn, winner, and legal-move highlights."
- Other defaults: illegal move returns 200 ok:false; crown ends the turn; winner rule; PORT=0; 64 KB body cap.

## 8. Comparison
| product | page location | viewport | custom props | @media | dark (prefers-color-scheme) | reduced-motion | focus-visible | aria | buttons / clickable non-buttons | innerHTML | README |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A-b1 | public/index.html | yes | 56 | 2 | yes, JS matchMedia + data-theme toggle; 0 in CSS | yes | 2 | 11 | 2 + 100 / 0 | 2 | 36 |
| A-b2 | public/index.html | yes | 51 | 3 | yes (@media) | yes | 2 | 11 | 2 + 100 / 0 | 2 | 41 |
| A-b3 | embedded in server.js | yes | 66 | 3 | yes (@media + toggle) | yes | 1 | 5 | 3 + 100 / 0 | 2 | 44 |
| B-b1 | embedded in server.js | yes | 24 | 3 | yes | yes | 2 | 6 | 1 + 100 / 0 | 0 | 55 |
| B-b2 | public/index.html | yes | 53 | 4 | yes | yes | 2 | 14 | 1 + 100 / 0 | 0 | 44 |
| B-b3 | public/index.html | yes | 55 | 3 | yes | yes | 2 | 14 | 1 + 100 / 0 | 0 | 38 |
| B-k1 | embedded in lib/page.js | yes | 39 | 3 | yes | yes | 2 | 15 | 1 + 64 / 0 | 0 | 42 |
| B-k2 | public/index.html | yes | 48 | 1 | toggle only, no OS follow | yes | 1 | 7 | 2 + 64 / 0 | 0 | 54 |
| B-k3 | embedded in src/page.js | yes | 47 | 2 | yes, JS matchMedia + data-theme toggle; 0 in CSS | yes | 1 | 7 | 2 + 64 / 0 | 2 | 38 |

## 9. Differences and sameness
Differences:
- Page location. Five serve a public/index.html or the like (A-b1, A-b2, B-b2, B-b3, B-k2). Four embed the page as a JS template literal: in server.js for A-b3 and B-b1, and in a page module for B-k1 and B-k3.
- Size spread. CSS ranges from 5.7 to 9.0 KB. Custom properties range from 24 (B-b1) to 66 (A-b3). Distinct colours range from 21 to 55.
- Dark theme mechanism. Four use `@media (prefers-color-scheme: dark)` only. Two use a toggle plus JS (A-b1, B-k3), and A-b3 uses the media query plus a toggle. B-k2 has a toggle and does not follow the OS setting.
- Game store. Six Battleship builds cap it at 1000 and evict the oldest. A-b3 and all three Checkers builds have no bound. Checkers body limit is 64 KB in k2 and k3, against 16 KB elsewhere.
- Cache-Control: no-store is set in only three (A-b2, B-b2, B-b3).
- Page-level aria-live and role=alert: A-b3 and k2 have no `role=status`.
- A-b1 and B-k3 add `data-theme="light"` on `<html>`.
- B-k2 uses gradients and 6 box-shadows. The Battleship pages use 0 gradients.

Same in all nine:
- Self-contained page with inline CSS and JS, no CDN.
- viewport meta, `lang="en"`, header/main/h1, 0 nav/footer/h3.
- `div role=grid` board of `<button>` cells (no table), 0 clickable non-buttons.
- `prefers-reduced-motion`, `:focus-visible`, custom properties, grid and flex.
- Zero `var`, 2 fetch calls, `async`/`await`.
- innerHTML never used for data.
- The recorded appearance premise is a light-first palette from the shared ui.md guide, which names a light-expressive starting point and a dark option. In 8 of 9 products the spec records "light-first"; the exception is B-k1, whose spec says "Light canvas default".
- Body size cap with 413, 404 on unknown route, 400 on bad JSON.
- No CSP and no X-Content-Type-Options.
- Same host and model.

(about 290 words in section 9)

## Odd things seen, not asked
- B-k1's fallback crown icon uses `document.createElement('svg')`. That makes an HTML element, not an SVG element. It runs only when the `<template>` is missing.
- A-b3 and B-k2 have no package.json, though the request says to use node:test; A-b3's README states the run command.
- The test-case counts come from a line-start `test(`/`it(` regex and may miss nested cases.
- A-b1's CSS has no `@media (prefers-color-scheme: dark)`. Its dark theme is applied by JS reading matchMedia, so a CSS-only grep reports no dark theme.
- The run folders hold `.shiploop-runs/…/run/state.md` with the `defaults` array including the rejected "alternative" for each item. There is no `defaults` field inside work/.
- All runs of Voyage A use dates 2026-12-06/07 in spec "default of" tags. Voyage B uses 2026-12-02.
- A failed attempt folder `checkers-c3.failed-20261204-041739` sits beside the used `checkers-c3`.
