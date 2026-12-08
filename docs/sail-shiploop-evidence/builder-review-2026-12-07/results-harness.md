# Check B of the builder review: the harness changes of b8a9a414f on the saved records

## Provenance

- Run by: an Opus worker for the reviewing session, following Check B of `registration.md` in this folder.
- When: started Mon Dec 7 15:15 PST 2026 (`date`), results written at 15:24 PST the same day.
- Code: `b8a9a414ff5fa6934e977497a12df68fbabb0e84` ("after", `js-3`), its parent
  `d72cb2128e84f1bc3a7d7027758c634cea9362e6` ("before", `js-2`), and, for the saved `js-1` records,
  `ba3a9ba958e31e073e0b1fa32c92ba21a033559b^` ("js1"). Each was exported, never checked out:
  `git -C /Users/dadleet/src/skill-craft archive <commit> test/shiploop_e2e skills | tar -x -C <scratch>/<name>`.
- Scratch folder: `/private/tmp/claude-501/s/574173668006/scratchpad/breview-B-d4ffb8/` (exports, copies of the saved
  logs, quality copies, traces and events). The saved runs under `~/e2e-runs/` were only read and copied.
- Commands (from the scratch folder; `$S` is the scratch folder, scripts and outputs are in `harness/`):
  - `python3 -I scripts/b1_digest.py $S/after out/b1_digest.json bc2_verify1_failed=<copy of
    stages/battleship-c2/nontrivial-fix/verify-1/quick_tier.log> bc2_verify2_passed=<…verify-2/quick_tier.log>
    hc1_verify1_passed=<hello-c1 trivial-fix verify-1 quick_tier.log> bc1_verify1_passed=<battleship-c1 nontrivial-fix
    verify-1 quick_tier.log> bc1_verify1_stage_verify=<same, stage_verify.log>`
  - `python3 -I scripts/b1_digest_synthetic.py $S/after <1|3|6|12>`
  - `python3 -I scripts/b2_scoring.py out/b2_scoring.json js-1=$S/js1 js-2=$S/before js-3=$S/after -- A-b1=… B-k3=…`
    (each build: a copy of `live/<run>/quality/copy`, `result.json`, `invocation.json`)
  - `python3 -I scripts/b3_dossier.py out/b3_dossier.json $S/after $S/before A-b1=… A-b2=… A-b3=…` (each: a copy of
    the run's `trace.jsonl` and `events.jsonl`)
  - `python3 -I scripts/b4_ledger_view.py $S/after <copy of test/shiploop_e2e/learning-records.jsonl at b8a9a414f>`
  - `python3 -I scripts/b5_voyage_plan.py $S/before $S/after`
- Nothing ran a model, a voyage, a ShipLoop run or a test tier. Only single functions of the exported harness were
  called: `fixer._extract_failure_digest`, `quality.targets`, `dossier._rework_loops`, `dossier._classify_truncations`,
  `learning_records.reviewer_view`, `voyages.resolve_voyage_plan`. Scripts pass `ruff check` (default rules).

## B1, the repair digest (finding J4, step 8c)

Where it sits. `fixer.run_worktree_verification` now puts `_extract_failure_digest(combined)` (default 4,000
characters) in `tail` when a step fails; a passing verification still returns `tail: ""`, so the digest is never made
on a pass. `fixer.repair_prompt` puts `failure_tail[-4000:]` in the prompt, and the digest is at most 4,000
characters, so it reaches the repair session whole. The repair is only run in `nontrivial` mode.

On the failed first verification of the third fix (`stages/battleship-c2/nontrivial-fix/verify-1/quick_tier.log`,
694 lines, 78,870 characters). The failing test is at line 606, 89 lines from the end (its suite's `FAIL
shiploop-lint` line is 77 from the end).

| | Characters | Holds the test name | Holds the error line | Holds the traceback |
|---|---|---|---|---|
| Old rule, last 40 lines (what the saved repair prompt got) | 952 | no | no | no |
| New digest | 1,772 (51 lines) | yes | yes | yes |

The lines that matter, as the digest gives them:

```text
ERROR: test_escaped_holder_leaves_one_stream_incomplete (__main__.CommandRecoveryTests.test_escaped_holder_…)
Traceback (most recent call last):
  File "…/test/shiploop-lint.test.py", line 2059, in test_escaped_holder_leaves_one_stream_incomplete
    self.assertEqual(peer.recv(1), b"")
TimeoutError: timed out
FAILED (errors=1)
FAIL shiploop-lint
```

The old tail held only passing shard summaries and `run-all.sh: FAILED` (the saved `repair/prompt.txt` shows the
same). The digest's trigger regex (`_FAILURE_TRIGGER_RE`) matched 4 lines, all of them real failure lines.

On verifications that passed (called directly; the harness never calls it on a pass): `hello-c1/trivial-fix/verify-1`,
`battleship-c1/nontrivial-fix/verify-1` and `battleship-c2/nontrivial-fix/verify-2` quick tiers each gave the last 20
lines (527 to 528 characters), with 0 trigger lines; `battleship-c1` verify-1's `stage_verify.log` gave 1,071
characters, 0 trigger lines. No non-failure line was picked up.

Edge, not on the saved record (synthetic log, `b1_digest_synthetic.txt`): with 6 or 12 failing suites of about 1 KB
of traceback each, the digest names 3 of them and gives no sign that the others were cut (the budget is spent in
order on the earliest failures; there is no "n more failures" line). A repair could then fix the first three and
fail again on the fourth.

**Done.** The digest holds the failing test's name, its assertion line and the error. (The failure itself is a
`TimeoutError` in a socket test, which may be load and not the fix; that is not this check's question.)

## B2, the mutation scoring (finding T5, step 9b)

The rule. `quality.targets` keeps a `.js/.mjs/.cjs` file unless a folder in its path is in `JS_NOT_SOURCE_FOLDERS`, it
matches `JS_TEST_FILE`, or it sits under the case's `exclude` (`["system"]` for Battleship and Checkers). `js-3` adds to
`JS_TEST_FILE` the branch `(scripts|tools|bin)/…(check|checks|verify)….js`; `js-2` had added the `e2e/` folder and the
`e2e`/`smoke` stems to `js-1`. Operators and masking are identical from `js-1` to `js-3` (diff of `quality.py`), so a
file's saved `per_file` row is the same mutant set under every rule, and a ratio can be counted again exactly by
summing the rows of the files a rule keeps. The saved totals equal the sums of `per_file`, and the `kills` and
`survivors` lists agree with `per_file` file by file, in all eight scored builds.

A correction to the brief: the six B builds (`sail-pass-20261202-135838`) were scored under `js-1`, not `js-2`
(`result.json` `quality.mutation.operator_id`). Only the three A builds carry `js-2`.

| Build | Saved (id) | Files kept by js-3 | Test, check or probe scripts kept by js-3 | js-2 | js-3 |
|---|---|---|---|---|---|
| A-b1 | 53/63 = .841 (js-2) | lib/battleship.js, server.js | none | 53/63 = .841 | 53/63 = .841 |
| A-b2 | 87/172 = .506 (js-2) | lib/battleship.js, server.js | none | 87/172 = .506 | 72/119 = .605 |
| A-b3 | 69/137 = .504 (js-2) | lib/game.js, server.js | none | 69/137 = .504 | 69/83 = .831 |
| B-b1 | not scored (fixed port 3000) | lib/battleship.js, server.js, **scripts/sys-browser-cdp.js** | **scripts/sys-browser-cdp.js** | – | – |
| B-b2 | 96/185 = .519 (js-1) | server.js, src/game.js | none | 96/135 = .711 | 96/135 = .711 |
| B-b3 | 88/139 = .633 (js-1) | game.js, server.js | none | 88/112 = .786 | 88/112 = .786 |
| B-k1 | 87/116 = .750, 45 not run (js-1) | lib/checkers.js, lib/page.js, server.js | none | 87/116 = .750 | 87/116 = .750 |
| B-k2 | 97/130 = .746 (js-1) | lib/checkers.js, server.js | none | 97/108 = .898 | 97/108 = .898 |
| B-k3 | 125/176 = .710 (js-1) | server.js, src/checkers.js, src/page.js | none | 125/176 = .710 | 125/159 = .786 |

Files `js-3` drops that `js-2` kept: A-b2 `scripts/browser-check.js` (53 sites, 15 killed); A-b3
`scripts/browser-check.js` and `scripts/live-http-check.js` (54 sites, none killed); B-k3 `scripts/browser-verify.js`
(17 sites, none killed). Each imports `node:assert`, starts the server or a browser, and is a check script by its
own text. The commit message's two numbers (A-b2 72/119, A-b3 69/83) are confirmed. The census's "ratio on product
files" column equals the `js-3` column in every build.

The script still treated as product: B-b1 `scripts/sys-browser-cdp.js`. Its first line calls it a "system test
SYS-2"; it requires `node:test` and `node:assert/strict`, makes 19 `assert.` calls and drives Chrome over CDP. Its
name holds no `check`, `checks` or `verify`, so `js-3` keeps it. The other files kept are product (`lib/page.js` and
`src/page.js` hold the page script string the server serves). Other names `js-3` keeps though they would be checks,
by the regex alone: `scripts/ui-probe.js`, `scripts/checker.js`, `scripts/precheck.js`, `scripts/browser/check.js`
(a sub-folder); it drops a product helper named `scripts/check-env.js`. The rule keys on a word in the name, not on
what the file does.

The unscored build and the build with 45 unrun mutants. B-b1 stays unscored: its baseline run touches the fixed
port 3000 (a test in `test/`), which no file rule reaches; were it scored, `js-3` would still mutate
`scripts/sys-browser-cdp.js`. B-k1's file set is the same under all three rules; its 45 unrun mutants come from
`test/browser.e2e.js` starting Chrome on every run (a test file that is already not mutated), so `js-3` changes
nothing there.

Comparability. Each `result.json` stores `quality.mutation.operator_id`, and the review export (`operatorId`),
`scorecard.py` and e7 (`evaluators/e7_tests.py` result) carry it. `baselines.jsonl` (the voyage's and the repository's
`test/shiploop_e2e/baselines.jsonl`, 241 rows) holds no mutation ratio at all, so it cannot mix ids. Two places that
do hold a ratio drop the id: `voyage-holistic-audit.json` (`sail_lib/holistic.py`, `rung_health[].mutation_ratio`;
the saved voyage has `mutation_ratio 0.5036, loaded_mutation_ratio 0.8313` with no id) and the ladder row
(`ladder.py`, `mutation_ratio` / `loaded_mutation_ratio`). A later voyage's `js-3` ratio there cannot be told from
this voyage's `js-2` one without opening each `result.json`.

**Part done.** No build's check script under `scripts/` named `check` or `verify` is mutated any more, and three
ratios move (A-b2 .506 to .605, A-b3 .504 to .831, B-k3 .710 to .786 when its `js-1` record is read by `js-3`). One
test script, B-b1's `scripts/sys-browser-cdp.js`, is still treated as product.

## B3, the dossier's count of stages done twice (finding J7, step 8f)

What `_rework_loops` means to count: per (work item, stage), how many `complete` commands with exit 0 accepted that
stage; every pair above 1 is a stage done twice. It reads `row["stage"]` as a string and `row["workitem"]`. In the
trace, `stage` is a pair `[before, after]` (35 of 35 `complete` rows in cycle 1 are lists) and the work item is
`item` inside each entry of `accepted`. The function is unchanged by b8a9a414f (only `_classify_truncations` changed in
`dossier.py`).

My own count reads each `accepted` entry of each successful `complete` row as it is:

| Cycle | Stages accepted twice, from the trace | `_rework_loops` after | before |
|---|---|---|---|
| Battleship c1 | W1/implement 2, W1/test 2, W1/document 2 | 0 | 0 |
| Battleship c2 | W1/step-plan 2, W1/test-spec 2, W1/validate-existing 2, W1/implement 2 | 0 | 0 |
| Battleship c3 | W1/implement 2, W1/test 2, W1/document 2, outer/system-test-author 2 | 0 | 0 |

In cycle 1 the trace shows the loop plainly: at 06:29:53Z the Improve pass after `document` sent the run back to
`implement`, and implement, test and document were each accepted a second time. The saved dossier says
`rework_loops=0` in its `SIG-EFFICIENCY-COSTLY-STAGES` title, as the function still does. **Open.**

The cut commands. `_classify_truncations` before and after on the same `events.jsonl` copies:

| Cycle | Truncated outputs | Before | After |
|---|---|---|---|
| Battleship c1 | 34 | until_loop 30, shiploop_check 4 | until_loop 34 |
| Battleship c2 | 44 | until_loop 37, shiploop_check 7 | until_loop 44 |
| Battleship c3 | 48 | until_loop 42, shiploop_check 6 | until_loop 48 |

Every moved call is a `shiploop check` command cut at 513 characters whose output holds Until Loop JSON
(`"done_argv":` and `"report_schema":`). The commit message says 4 commands moved in battleship-c2; on this voyage
battleship-c2 moved 7, and it is cycle 1 that moved 4 (cycle 3's 6 matches the LEARNINGS entry the fix came from).
The message's "180-char … clipping" does not match these records either: the commands are cut at 513 characters.
A caution on the new test: it looks at the output before the command, so any cut output holding `"state_file":` with
`"conditions":` or `"status_semantics":` becomes `until_loop`, also a `shiploop complete` call that prints such a
packet. Nothing on this record was in `shiploop_complete` or `other` before, so that case is not seen here.

## B4, the other readers of J7

- The writer of `flow.json` (`flow.py`): **not touched**. The saved cycle 1 `flow.json` has `reads` empty in 35 of 35
  phases; `flow.py` is identical in both exports, so it would write the same.
- The misnamed tool: **not touched**. `fidelity.py` (in the script-owned edit census) labels every write-tool call
  `"form": "edit tool"`, and `dossier.build_dossier` prints `r.get('form')`, not `r.get('tool')`. The record for cycle
  1 has `{"event": 612, "tool": "write_file", "form": "edit tool"}`; the dossier sample reads "event=612 edit tool".
- The ledger view cut: **not touched**. `learning_records.reviewer_view(max_chars=6000)` on the ledger at b8a9a414f
  gives 5,818 characters, 38 lines and "4 more lines not shown", the same as the survey.
- `shiploop trace` handed to no role: **not touched**. No prompt in `review.py`, `judge.py` or `sail_lib/` runs or
  hands `shiploop trace`; the reviewer still gets only the path of `trace.jsonl` (`review.py`).

## B5, the changes that answer no finding

- Voyage ladder option (`voyages.resolve_voyage_plan`, `ladder.resolve_suite_plan`). Called on both exports: with
  `--cases hello,battleship` and the auto-hub option, before gave no rung `verify_auto_hub` (while the plan said
  `verify_auto_hub_gate: true`), after makes the first non-platform rung (`hello`) `verify_auto_hub: true` with role
  still `case`. Without the option, and for the named voyage `voyage`, both give the same plan. Every suite and voyage
  in `suites.json` and `sail_lib/voyages.json` that sets the option has a gate, so only the `--cases` form changes.
  What changes in a voyage: that rung now runs without the shared Hub URL and `ladder.verify_rung_auto_hub` can turn its
  pass to fail (`sail_lib/voyage.py`); a hub failure on a `case` rung does not halt as a gate would. A rung pass under
  this form now includes the Hub check, so it is not the same pass as one without. The saved voyage used `--cases`
  without the option (both rungs `verify_auto_hub: false`), so its numbers are unaffected.
- Host folder (`hosts.AntigravityHost.env`): makes `~/.antigravity-e2e` in the throwaway home at once. `argv` already
  passed it to `--add-dir` for launches without a plugin; now it exists (empty). Nothing found that changes a number.
- `planning_boundary._child_proof`: accepts a printed `done` packet whose hash differs from
  `terminal_packet_sha256` when it names `context.spilled_to` = the child `packet.json` and the full receipt on disk
  hashes right. Two things look off. (1) The check that the printed packet equals the runtime's
  `_stdout_packet(full_packet)` runs only `if Path(runtime).is_file()`; when the runtime file is gone at grading time
  (for example a cleaned plugin copy in the run's home) the proof is accepted on the five equal keys alone, without a
  word. (2) That check loads and runs `until_loop_ephemeral.py` from the plugin copy installed in the subject's home
  (`cli.parents[2]`), the code under test, so it proves the printed text matches what that same code would print,
  not that the code is right. Earlier (non-spilled) runs take the old path unchanged; runs after 438927e36 that
  spill now pass a check they would have failed.
- `SPEC.md`: the comparability line now says `js-3` and "superseding `js-2` per owner decision". The commit message
  names no owner decision for `js-3`; I found none to cite.
- `evaluators/e7_tests.py`: wording only, but it imports `quality`, so its line selection follows `js-3` too; its
  result carries `quality.OPERATOR_ID`, so its ids stay apart.
- The commit title says "repair stage dir/digest"; the `fixer.py` diff holds only the digest (the folder change is the
  `hosts.py` one).

## Limits and what was not run

- No run of anything larger than one function. What a repair session does with the digest, and what `js-3` ratios a
  new voyage gives, are only seen on a live run.
- B2 counts are exact for the mutants that ran. Under a narrower file set the round-robin order and the 600 s ceiling
  would differ; only B-k1 hit the ceiling and its file set does not change, so no count here depends on it.
- The quality copies under `live/<run>/quality/copy` were taken as the delivered files the harness mutated; they
  were not compared again with each `work/` tree.
- "Test, check or probe script" was judged from each file's own text (assert imports, a browser or a server
  started, its first comment) and from `package.json` scripts and README mentions; no build names these scripts in
  `package.json`.
- B3's own count trusts `accepted[]` as the record of acceptance; counting by `stage[0]` instead gives larger numbers
  because `improve` passes repeat by design (in `b3_dossier.json`).
- The synthetic many-failure log in B1 is not from a saved run.
