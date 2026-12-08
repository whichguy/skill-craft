# Check A, page mutants on the four builds: results (2026-12-07)

## Provenance

- Run by: an Opus worker for the reviewing session. Started `Mon Dec  7 15:15:39 PST 2026`, tables done
  `Mon Dec  7 15:37:59 PST 2026` (`date`).
- Registration: `registration.md` beside this file, Check A. Followed as written; extra runs are marked
  "supplementary" below and are not part of the registered readings.
- Code under test: ShipLoop's `skills/shiploop` exported (never run from the canonical checkout) from
  - "after": `b8a9a414ff5fa6934e977497a12df68fbabb0e84` (contains `d72cb2128e84f1bc3a7d7027758c634cea9362e6`);
  - "before": `438927e365987071c275aa0a998d413f5e8ba1de` (the parent of `d72cb2128`);
  - for the style history only: the parent of `12da98278d44f24f54a6985c5d1fdf09b0180d77`.
- Scratch folder: `/private/tmp/claude-501/s/574173668006/scratchpad/breview-A-ff8063/` (`<S>` below). Builds:
  `/private/tmp/claude-501/s/574173668006/scratchpad/plant-36694d/pristine/<build>` (`<P>`), copied, never edited.
- Node `v26.12.1`. Runs one after another; no process was left behind (every run swept by working folder and by
  command line; 0 stopped; a final sweep after the last run found none).
- Commands (scripts in `mutants/`, each takes its paths as arguments; all pass `ruff check` and
  `ruff check --isolated`):

```sh
git -C /Users/dadleet/src/skill-craft archive b8a9a414ff5fa6934e977497a12df68fbabb0e84 skills/shiploop \
  | tar -x -C <S>/after
git -C /Users/dadleet/src/skill-craft archive 438927e365987071c275aa0a998d413f5e8ba1de skills/shiploop \
  | tar -x -C <S>/before
git -C /Users/dadleet/src/skill-craft archive 12da98278d44f24f54a6985c5d1fdf09b0180d77^ skills/shiploop \
  | tar -x -C <S>/pre-12da
python3 -I mutants/count.py <S>/before/skills/shiploop/scripts before <S>/count-before.json \
  A-b3=<P>/A-b3 B-b3=<P>/B-b3 B-k1=<P>/B-k1 B-k3=<P>/B-k3          # and the same with "after"
python3 -I mutants/standalone.py <S>/after/skills/shiploop/scripts "$(which node)" <P>/A-b3 server.js
                                                    # also B-k1 lib/page.js, B-k3 src/page.js
python3 -I mutants/reach.py <afternoon patches dir> mutants/reach.json \
  before=<S>/count-before.json after=<S>/count-after.json
python3 -I mutants/run_mutants.py <S>/count-after.json <build> <P>/<build> <S>/work mutants/mutants.jsonl
                                                    # per build, in order A-b3, B-b3, B-k1, B-k3;
                                                    # defaults: --seed 20261207 --limit 40 --timeout 120
python3 -I mutants/combine.py mutants/counts.json mutants/mutants.jsonl mutants/mutants-extra.jsonl \
  before=<S>/count-before.json after=<S>/count-after.json
# supplementary
python3 -I mutants/run_extra.py mutants/mutants.jsonl B-k3 <P>/B-k3 <S>/work mutants/mutants-extra.jsonl \
  "node scripts/browser-verify.js"
python3 -I mutants/replay.py <S>/<before|after>/skills/shiploop/scripts <origin work> <base tree> <cand tree> <file>
python3 -I mutants/gate_replay.py <S>/after/skills/shiploop/scripts <origin work> <base tree> <cand tree> \
  <S>/replay mutants/gate-replay.jsonl <label> --files <file> --commands <the saved call's focused commands>
python3 -I mutants/style_probe.py <S>/<before|after|pre-12da>/skills/shiploop/scripts
python3 -I mutants/shape_probe.py <S>/<before|after>/skills/shiploop/scripts
```

## 1. How the gate calls the check (read from the code at `b8a9a414`)

- `candidates(text, lines, *, path="")` takes one file's whole text, the 1-based line numbers wanted and the
  file's path. It returns one dict per operator match (`line`, `column`, `operator`, `original`, `replacement`,
  and `mutated`, the whole line with the change), sorted by line and column. The main scan runs `_mask` on each
  line (comments and string contents become NUL) and then each `OPERATORS` pattern: comparisons, `true`/`false`,
  ` + `/` - ` between operands, integer n to n+1. A markup file (`MARKUP_STYLE_EXTENSIONS`: `.html .htm .xhtml
  .svg .vue .svelte`) first has its `<style>` blocks and HTML comments masked (`_mask_markup_styles`).
  New in `d72cb2128`: for every other file `_embedded_script_candidates` finds string literals
  (`_iter_string_literals`), decodes each (`_decode_string_span`), finds executable `<script>` blocks in it
  (`_is_executable_script_tag`: no `src=`, no type or a JavaScript or `module` type), scans their lines the same
  way, and keeps a match only when it maps back to one raw line with the same text and no escape. Duplicates of
  the main scan are dropped on (line, column, operator).
- Caller: `shiploop_navigator._test_loop_gate`, when the test stage reports done, runs `test_loop.base_check`,
  `test_loop.loop_run` and then `test_loop.mutation_check`, which hands over to `shiploop_mutation.mutation_check`
  and `_check`.
- Changed product lines: `test_loop._item_changes` lists paths changed (A, M, T) between the item's base tree (the
  lint base, or the preparatory commit from `test_base_commit`) and a snapshot of the working tree. A path counts
  when `shiploop_item_scope.classify` says `code` (`references/path-classes.json`: not test, docs, config or
  metadata-nav), it is not a script that a focused or regression command of the step plan names
  (`_executed_test_scripts`, `_command_test_scripts`), no folder of it is in `_TEST_DIR_NAMES` (`test tests
  __tests__ spec e2e`), its suffix is not in `NON_BEHAVIOURAL_STYLE_EXTENSIONS` (`.css .scss .sass .less .styl`),
  its name is not in `PACKAGE_MANIFEST_NAMES`, and it is not a remote-only extension of a skipped remote command.
  Its lines are the new-side lines of the `git diff -U0` hunks (`_changed_lines`). Files over `MAX_FILE_BYTES`
  (512 KiB) or not UTF-8 are skipped.
- Sample: `sample(by_file)`, at most `MUTANT_SAMPLE` (8), deterministic: round robin over the files in path order,
  then evenly spaced over each file's candidate list.
- Command a mutant is run against: only the item's focused commands (`_focused`: the step plan's rows with
  `suite == "focused"` for the current step, from `test_loop.stage_commands`), minus remote or stateful ones
  (`split_remote`). Regression and check rows are not run. They run in a temporary copy of the candidate, unmutated
  first, then per mutant in order until one exits non-zero (killed; a timeout counts as killed).
- Refusal: a check with mutants and no kill refuses. Otherwise every survivor without a `mutant_dispositions`
  entry also refuses ("test is not done ... survived the focused tests, with no disposition"). So any surviving
  mutant in the sample costs the model a round (a test or a disposition). The module docstring of
  `shiploop_mutation` still says it "refuses done only when at least one mutant ran and none was killed"; that
  sentence is out of date.

Which commands the real gate ran for these builds (their own saved mutation records under each origin's
`.shiploop-runs/*/run/tests/`):

| Build | Focused commands of its gate calls | Not run by the gate |
|---|---|---|
| A-b3 | W1: `node --test --test-name-pattern='\bTC-(1\|2\|3)\b' test/game.test.js`, `... '\bTC-(4\|5\|6\|7)\b' test/server.test.js`; W2: `... '\bTC-8\b' test/server.test.js` | `scripts/live-http-check.js`, `scripts/browser-check.js` |
| B-b3 | `node --test --test-timeout=30000 test/game.test.js test/server.test.js` | `test/system.test.js`, `e2e/system-ui.js` |
| B-k1 | W1: TC-1 to TC-9 of `test/checkers.test.js test/server.test.js`; W2: `test/ui.test.js` TC-10 to TC-12 and `CHECKERS_BROWSER_E2E=1 node --test ... --test-name-pattern='TC-13\b' test/browser.e2e.js` (real Chrome) | - |
| B-k3 | `node --test ... test/checkers.test.js test/server.test.js` and `node scripts/browser-verify.js` (Chrome) | `test/system.test.js` |

## 2. Measure 1: mutants over the whole product, by place

Every file of each build treated as changed on every line; the gate's static product filter applied (see above).
Files excluded: `README.md`, `docs/**` (docs), `.gitignore` (config), `test/**` (test), `e2e/**` (test folder),
`package.json` (manifest). The one filter that depends on the step plan (scripts a focused or regression command
names) cannot be read from a build; files whose name the gate's `_TEST_SCRIPT_NAME` matches are counted apart as
`check-script` (A-b3 `scripts/browser-check.js`, `scripts/live-http-check.js`; B-k3 `scripts/browser-verify.js`).
B-k3's real gate did exclude `scripts/browser-verify.js` (its focused command names it).

Place rule (`mutants/regions.py`, a line-range rule independent of ShipLoop's scanner): in a `.html` file, lines
strictly inside an opening `<script>` (no `src=`) and `</script>` are page script, lines strictly inside `<style>`
are style, all other lines (tags, text, boundary lines) markup. In any other file, the lines from the first
`<!doctype`/`<html` to the last `</html>` are classed the same way (script lines as "page script in a string");
every line outside that range is server code (including a page module's own wrapper function).

| Build | Code | Server | Page script in a server-file string | Page script in its own file | Style | Markup | Check script |
|---|---|---|---|---|---|---|---|
| A-b3 | before | 112 | 0 | 0 | 0 | 0 | 83 |
| A-b3 | after | 112 | **51** | 0 | 0 | 0 | 83 |
| B-b3 | before | 151 | 0 | 80 (`public/index.html`) | 0 | 6 | 0 |
| B-b3 | after | 151 | 0 | 80 | 0 | 6 | 0 |
| B-k1 | before | 166 | 0 | 0 | 0 | 0 | 0 |
| B-k1 | after | 166 | **43** (`lib/page.js`) | 0 | 0 | 0 | 0 |
| B-k3 | before | 177 | 0 | 0 | 0 | 0 | 29 |
| B-k3 | after | 177 | **87** (`src/page.js`) | 0 | 0 | 0 | 29 |

- Shapes: A-b3 keeps the page in a template literal of `server.js`; B-k1 and B-k3 in a template literal of a page
  module (`renderPage`) that the server calls; B-b3 in a static `public/index.html` with an inline `<script>`. No
  build has page script in a `.js` file of its own.
- The new scan reaches the whole page script on these builds: rendering each page with Node, cutting out the
  script and scanning it as a file of its own (`mutants/standalone.py`) gives the same count, 51, 43 and 87.
- Server counts are the same before and after on all four builds, so the `_mask` change of `d72cb2128` (escaped
  closing backticks) changed nothing here.
- B-b3's 6 markup mutants are integers in text nodes (`10×10`, `Shots: 0`, `5-ship`).
- Per-file counts and lines: `mutants/counts.json`.

Supplementary, the two saved gate calls that made no mutant (replayed with `mutants/replay.py` on the origin's own
trees, git read only; `mutants/replay.txt`): A-b3 W2 `server.js` (20 changed lines, 609 to 630): before 0, after 6.
B-k1 W2 `lib/page.js` (259 changed lines): before 0, after 24.

## 3. Measure 2: page mutants made by the "after" code, run alone against `node --test`

Every build has more than 40 page mutants, so 40 were drawn per build with `random.Random(20261207).sample` over
the list sorted by (file, line, column, operator). The unmodified copy passed first in each build (15, 14, 14, 13
tests). A failing run was run once more. Rows: `mutants/mutants.jsonl`.

| Build | Page mutants made | Run | Killed | Survived | Unstable | Broke the build | Broke the page script | Survived share |
|---|---|---|---|---|---|---|---|---|
| A-b3 | 51 | 40 | 25 | 15 | 0 | 0 | 0 | 38% |
| B-b3 | 86 (80 script, 6 markup) | 40 (38 script, 2 markup) | 9 | 31 (2 markup) | 0 | 0 | 0 | 78% |
| B-k1 | 43 | 40 | 28 | 12 | 0 | 0 | 0 | 30% |
| B-k3 | 87 | 40 | 0 | 40 | 0 | 0 | 0 | 100% |
| All | 267 | 160 | 62 | 98 | 0 | 0 | 0 | 61% |

- Every kill is by a test that runs the page script: A-b3 TC-7 (23) and TC-8 (2) run the script in `node:vm` with
  a stub DOM; B-b3 TC_SRV_2 (9) the same; B-k1 TC-13 (18, real headless Chrome), TC-11 (9, `node:vm`), TC-12 (1).
  No kill came from a check of the page's source text. No mutant broke `node --check` of its file or of the
  rendered page script.
- B-k3's `node --test` never loads its page script. Supplementary (`mutants/mutants-extra.jsonl`): the same 40
  B-k3 mutants against `node scripts/browser-verify.js`, which B-k3's real gate ran as a focused command: 14
  killed, 26 survived (65%), none unstable.
- Supplementary, the two replayed gate calls with their own focused commands and the gate's own `sample()`
  (`mutants/gate-replay.jsonl`): A-b3 W2, 6 of 6 killed by TC-8, so that call would pass. B-k1 W2, 8 sampled of 24,
  6 killed (5 by TC-11, 1 by TC-13), 2 survived (`lib/page.js` 289 `true`, 342 ` + `), so that call would refuse
  for two survivors without a disposition.
- Run times per mutant: A-b3 0.3 to 0.6 s, B-b3 2.3 to 2.5 s, B-k1 0.7 to 6.0 s (Chrome), B-k3 0.4 s.

## 4. Measure 3: reach of the page defects P5 to P10

A cell is "yes" when the "after" code makes at least one mutant on a pristine line the defect's patch removed or
changed. Insertion-only patches (P7 everywhere, B-b3 P5) change no pristine line; for them the pristine lines just
before and after the insertion were used, shown as "ins". Details and the mutants found: `mutants/reach.json`.

| Build | P5 failure shows nothing | P6 dark theme gone | P7 board min-width | P8 focus ring gone | P9 contrast | P10 request call removed |
|---|---|---|---|---|---|---|
| A-b3 | **yes** (457, `false`) | no | no (ins) | no | no | no |
| B-b3 | no (ins) | no | no (ins) | no | no | no |
| B-k1 | no | no | no (ins) | no | no | no |
| B-k3 | no | no | no (ins) | no | no | no |

The "before" code reaches none of the 24 cells. Why the rest stay out of reach: P6 to P9 are style rules (see the
style answer below); P10's removed lines (`fetch('/api/...', { method, headers, body })`) hold no operator token at
all; P5's lines in B-k1 and B-k3 are a call and string assignments with no operator token. One-token operators
cannot remove a call, a statement or a rule block, which is what these defects are.

## 5. Reading

Per build, as registered (the `node --test` measure):

- A-b3: **(a)**. Page-script mutants are made (0 before, 51 after) and 38% survive.
- B-b3: **(b)**, but not caused by `d72cb2128`: its page is a `.html` file whose inline script was mutated before
  the change too (80 before and after). 78% survive the build's own tests.
- B-k1: **(a)**. 0 before, 43 after; 30% survive (most kills by its real-Chrome test).
- B-k3: **(b)**. 0 before, 87 after; all 40 survive `node --test`; with its browser script, which its gate does
  run, 65% still survive.
- No build reads (c): every build with page script gets page mutants after the change.
- Overall: 98 of 160 survive (61%): **(b)**. For the three builds the change affects (page in a string), 67 of 120
  survive `node --test` (56%), (b); counting B-k3's browser script, 53 of 120 (44%), (a). The overall reading
  depends on B-k3's shape: a page module whose only test is a browser script.
- The script half of Step 9d: the instrument now reaches page script held in a template-literal string (the shape
  of 3 of the 4 builds), fully on these builds. What a run costs changes more than the (a)/(b) split suggests:
  the gate refuses on any survivor without a disposition, so with 30% to 100% survivors a sample of 8 page mutants
  almost always holds one (for 30%, about 94% of calls). On the next voyage, count test-loop passes and test-stage
  minutes for items that touch a page; the two replayed calls give one pass and one refusal.
- Styles: **no mutant sits in a style rule**, before or after, in any of the four builds. The three style defects
  (P7 board too wide, P8 focus ring gone, P9 contrast) and P6 stay out of the instrument's reach; D15 stays open
  for styles.

## 6. The style question: is "makes no mutant for a style rule" right?

Right for all four builds and for the current code, and by design, not by accident. Wrong only for some shapes.

- Stylesheet files (`.css .scss .sass .less .styl`) leave the product list through
  `NON_BEHAVIOURAL_STYLE_EXTENSIONS`, added in `7f7dcbfc7a5b1d365bbd4e45aa4200ea70bfb621` (2026-11-25).
- `<style>` blocks in markup files are masked by `_mask_markup_styles` for `MARKUP_STYLE_EXTENSIONS`, added in
  `12da98278d44f24f54a6985c5d1fdf09b0180d77` (2026-12-02, "exclude inline styles and package manifests from
  mutation"). Its message gives the reason: in battleship-c2, 3 of 16 sampled mutants hit `package.json` or
  inline CSS (`margin: 0 auto`, `font-weight: 700`).
- CSS inside a string of a server file is string content to the main scan, and the new embedded scan skips
  `<style>` blocks (`_embedded_script_candidates`).
- `InlineStyleAndManifestMutationTests` tests that exclusion (its first test asserts that no `<style>` line yields
  a mutant). It is not a style mutation.
- Before `12da98278` the check did mutate CSS in an `.html` `<style>` block, by the integer operator only
  (`style_probe.py` on its parent: `margin: 0` to `1`, `z-index: 10` to `11`). Even then none of P6 to P9 is a
  one-token operator change.
- Where the sentence is wrong: a page template whose extension is not in `MARKUP_STYLE_EXTENSIONS` still has its
  `<style>` numbers mutated, before and after (`style_probe.py`: `view.ejs` and `page.php`, `0` to `1` and `10` to
  `11`). Style set by page script (`board.style.zIndex = 10 + 1`) is mutated as script.
- So reaching styles would reverse a decision made five days ago on recorded evidence; that is a direction
  question for the owner, not a gap the builder missed.

## 7. Contradictions with the commit message of `d72cb2128`, and defects found

Commit-message claims checked and found to hold: the old scan made 0 mutants on server-embedded `<script>` diffs
(replayed: A-b3 W2 0 to 6, B-k1 W2 0 to 24); "6/6 extracted embedded `<script>` mutants pass `node --check`" (on
these builds none of the 160 measured page mutants broke its file or the rendered page script); the scan handles
regex literals, nested `${...}` and Python f-strings (`shape_probe.py`). No claim was found false.

Drift the commit left: the module docstring of `shiploop_mutation` still says mutants skip "string contents", and
that it "refuses done only when at least one mutant ran and none was killed" (the second was already out of date
before this commit).

Defects and limits of the new code (minimal reproductions in `mutants/shape_probe.py`, output in
`mutants/shape-probe.txt`):

1. `_embedded_script_candidates` reads Python `str.format` placeholders as page text. Input:
   `return """<script>\n    if (score > {0}) go();\n</script>""".format(limit)` in `app.py`. Output includes the
   mutant `0` to `1` inside `{0}`, which changes the server's format index (an `IndexError` when the page is
   rendered), not page logic. Minor; f-strings are handled.
2. Shapes still not reached (0 mutants before and after): page script built from one string per line
   (`[...].join('\n')` or `html += '...'`), client script served from a string with no `<script>` tag, and inline
   event-handler attributes in markup.
3. Seen in passing, not part of `d72cb2128`: `_reusable` copies `undisposed` into a reused record and
   `mutation_check` never clears it, so a passed record can still list survivors as undisposed (A-b3's W1
   `nav-8857bf388601473b9524606dca37709d-mutation1.md`: `passed: true`, `undisposed: ["server.js:660:17"]`). This
   is read from the code, not reproduced.

## 8. Limits

- "Every product file changed" is an upper reach. A real gate call samples 8 mutants from one item's changed lines.
- Measure 2 ran the whole `node --test` suite, not each item's focused commands, which are narrower (name
  patterns). Kills here are an upper bound for B-b3 and A-b3. B-k3's gate also runs a browser script (measured as
  supplementary). B-k1's default suite already includes its Chrome test.
- One draw of 40 per build (43 to 87 made). One machine, one Node version; Chrome tests in B-k1 and B-k3's extra.
- The place rule is by line range; boundary lines count as markup. It was checked against the standalone counts.
- The reach rule for insertion-only patches (neighbouring lines) is mine. No cell turned on it.
- Same four builds by one Antigravity model as this afternoon.

## 9. Not run

Nothing of Check A was skipped. The builds' browser or system scripts outside `node --test` were not run per
mutant, except B-k3's `scripts/browser-verify.js` (supplementary, because its `node --test` kills nothing and its
gate runs that script). Check B is not part of this file (`results-harness.md`).
