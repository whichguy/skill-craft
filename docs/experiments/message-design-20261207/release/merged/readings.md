# The two deliveries on the merged tree (message-design candidate together with ShipLoop 2.28.1): readings

Read 2026-12-08 15:37 to 15:50 PST, after both runs ended (`m-csv-sol` 15:34:32, `m-ul-sonnet` 15:36:41, the last
writes of their launch logs). Facts with their sources; no judgement on release. `<run>` is a run folder under
`~/e2e-runs/d20261208-msgdesign-round/`; `<rundir>` is its `.shiploop-runs/<run id>/`. Paths without a prefix are
relative to this folder. The morning's figures are from `../../round/runs/<label>/` and `../../round/readings.md`
(same case and driver: `ul-sonnet`, `csv-sol`). Rollouts, transcripts, event streams and product code are not
copied; what was taken from them was counted by the scratch scripts named at the end.

| Label | Case | Driver | Process s | Verdicts | Checks | Held-out | `messaging` | `observability` | Gate refusals | W1 refusals | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `m-ul-sonnet` | `user-listing` | Claude, Sonnet 5.5 medium | 969.8 | all pass | 3 of 3 | 11 of 11 | yes | no | 0 | 0 | $5.7611 |
| `m-csv-sol` | `csv-report` | Codex, Sol 6.2 medium | 836.1 | all pass | 5 of 5 | none declared | yes | yes (AD-4) | 0 | 0 | not reported |

The two ran at the same time (the harness's `overlap` line: 832.5 s shared, started 0.9 s apart).

## `m-ul-sonnet`

**1. Built from the merged tip.** Yes. `local_head` dd51563852a027b7c714e7d768eb0e8cbe231331, plugin build
`c6ed0026eb47`, plugin `shiploop` 1.3.1, ShipLoop 2.28.1, source `checkout`, run id `work-20261208-232030-90f6f8`.
Source: `m-ul-sonnet/session.json` (from `<run>/invocation.json` `versions`); the launch log's
`versions  checkout: shiploop 1.3.1, ShipLoop 2.28.1`.

**2. Verdicts.** invoked, plugin, process, shiploop, committed: PASS each; checks 3 of 3 (`base_tests.py` suite,
`base_tests.py` pristine, `serve.py` HTTP); held-out acceptance 11 of 11 (every id in `session.json` `acceptance`
passed). The launch log's outcome lines:
`PASS  shiploop e2e case=user-listing host=claude  output=<run>`, `invoked   PASS  /shiploop:shiploop`,
`plugin    PASS  <run>/build/plugins/shiploop`, `process   PASS  exited rc=0 969.8s cost=$5.7611 sessions=1`,
`shiploop  PASS  done`, `outcome   PASS  every verdict passed`,
`committed PASS  HEAD fd260f64 (started at f19f9c1b); 17 files in HEAD, 0 uncommitted product paths`, three
`check     PASS` lines, `quality   held-out 11 of 11 pass; held-out names in the host's events: 0; Claude memory writes: 0`.

**3. The two rows and the design.** From `m-ul-sonnet/plan-result.md` (`result.concerns.W1`, 16 rows):
- `messaging`: applies yes, anchor `KNOWLEDGE/architecture.md ### Messages`, decision "both requests answered
  in-process", owner step-plan.
- `observability`: applies **no**, reason "local sample server; request adds no logging and every failure is answered
  to its caller as 400 {error}". No anchor (a row that does not apply has none).
- `architecture.md` has `### Messages` under `## Interfaces and boundaries`, header
  `| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | If repeated, late or lost |`,
  2 rows (`GET /users[?name&page&size]`, `GET /users/:id`), every cell filled.
- No observability decision in `architecture.md`: its two ADs are AD-1 (reuse `paginate`, round the page count up)
  and AD-2 (query parsing stays in `src/server.js`). Elsewhere in the delivered documents (not copied here; read with
  `git show fd260f64:docs/shiploop/<name>.md` in `<run>/work`): `spec.md` lists "Excluded: logging and observability
  changes (the project has none; request adds no service)"; `environment.md` "Observability in place: none found".
- The gate reads only rows that apply (`check_design` in `skills/shiploop/scripts/shiploop_concerns.py`: "Rows that do
  not apply and `"deferred"` items are not read"), so the `no` row was not checked against the file. The first plan
  check passed (`<rundir>/run/trace.jsonl`: plan stage, one `check`, exit 0, at 23:24:21Z).
- This morning's `ul-sonnet` said `observability` applies yes, AD-2 "startup line and error body only". Same case,
  driver and gate; one run each.

**4. Refusals.** 3, in `m-ul-sonnet/refusals.txt` whole; 0 of the message-design gate, 0 of rule W1.
1. test-spec, a `--check-only` check: `test_cases[0].mock needs exactly simulates and plays, each nonblank text: ...`
2. document, a `--check-only` check: `Restore <rundir>/worktree/docs/shiploop/spec.md to what HEAD holds plus this
   step's requirement lines, ...` ending `Found: without the step's mark: none.`
3. improve (the document stage's Improve child), `shiploop improve-pass`: `Pass 1 changed code or test file(s)
   (src/server.js), so it cannot be classified trivial: set classification: non-trivial in ...`

This morning's `ul-sonnet`: 3 refusals, 0 gate, 0 W1 (step-plan: a step path without an expectation; test-spec: the
same mock form; release-check: return plan missing). Kinds in common: the mock form. New here: the spec write-back
and the improve-pass classification; gone: the expectation path and the missing return plan (the model ran the
return dry run before `complete` this time). The spec write-back rule also fired this morning in `csv-sonnet`.
Commands repeated: two checks, each once right after its refusal, then accepted (`nav-25fd541e` test-spec,
`nav-c4c739f4` document); the harness's `fidelity.refusals.repeated` is 0. **Places ShipLoop 2.28.1 changed
(`loops/`, a loop's result line, the done report, TAP output of a hand-written check): no refusal and no repeated
command concerns any of them.**

**5. Built beyond the request (file list and diff stat only, `m-ul-sonnet/product-files.txt`).** Changed product
files: `src/server.js` (41 lines in the stat), `src/paginate.js` (2), `README.md`; added `test/users-list.test.js`,
`test/paginate-partial.test.js`, `test/start.test.js` and the three documents. No new file under `src/`;
`package.json` is not in the diff, so no dependency was added; no log file, queue or logging module appears in the
list. Whether `src/server.js` gained a route (a health route, say) cannot be told from a diff stat.

**6. Time, cost, tokens, packet.**

| | This run | This morning (`ul-sonnet`) |
|---|---|---|
| Process seconds (`result.json` `process.elapsed_seconds`) | 969.8 | 650.7 |
| Launch-log span (file created to last written) | 1,004.7 | 686.2 |
| Plan stage seconds (`metrics.json` `stages`) | 54.0 | 46.0 |
| Cost | $5.7611 | $4.6662 |
| Output tokens (`metrics.json` `tokens.output`) | 98,322 | 74,773 |
| Turns / model calls | 277 / 138 | 213 / 104 |
| Plan packet characters | 45,483 | 45,745 |

Where the extra 319 s went (`metrics.json` `stages`, `improve_reviews`; stage sums 957.6 against 638.2):

| Stage | Morning s | This run s | Difference | What the record shows |
|---|---|---|---|---|
| release-plan | 25.0 | 140.0 | +115.0 | turns 9 to 40, tool calls 6 to 26; its Improve review 1 pass 10.3 s to 2 passes 112.7 s; the model's progress line at 806 s says the review found the plan's example URL with empty `page` and `size` answers 400 and replaced it |
| document | 44.0 | 114.0 | +70.0 | refusals 2 and 3 fell here; Improve 1 pass 14.6 s to 2 passes 57.0 s |
| system-test-author | 34.0 | 76.0 | +42.0 | Improve 1 pass 12.6 s to 2 passes 31.0 s; progress line at 677 s: the review found the new process test could hang if the server died at start |
| reflect-and-revise | 33.0 | 63.0 | +30.0 | Improve 15.6 s to 16.4 s; the rest is the stage's own work |
| spec | 63.0 | 84.0 | +21.0 | Improve 2 passes 35.2 s to 3 passes 59.2 s |
| release-verify, release-check, release | 44.0 | 77.0 | +33.0 | more turns in each (5 to 9, 9 to 14, 3 to 8) |
| fourteen other stages | 331.2 | 382.6 | +51.4 | none above +8.4 (intake); plan +8.0 |
| handoff | 64.0 | 21.0 | -43.0 | |

Improve review time over all eight children: 141.0 s this morning, 336.9 s here (+195.9 s; passes 10 to 14). Load:
this morning 13.91 to 8.13 with one other harness run overlapping; here 11.73 to 16.2 (five-minute average 47.23 at
the end) beside `m-csv-sol`, and the quick tier was registered to run at the same time (journal 14.2; it is outside
the runs root, so the harness's overlap line does not see it). Seconds per model call: 6.26 this morning, 7.03 here
(this reader's division of process seconds by model calls): about two thirds of the extra time is more calls, one
third slower calls, as far as this arithmetic goes.

**8. The two counts registered by the 2.28.1 change** (definitions in commit
5a35ea204a90a42e00cb2a445b149e8385b8312a's message).
- (a) Files the model wrote under `run/loops/` (`SIG-OWNERSHIP-SCRIPT-EDIT`): **0**. Sources: `metrics.json`
  `fidelity.edits.script_owned` is empty (the launch log: `script-owned edits 0`); this reader's scan of the 177
  tool calls in `<run>/events.jsonl` for write-tool paths and shell redirect or `tee` targets inside `loops/`: 0;
  `<rundir>/run/loops/` holds 21 files, `<action>-contract.json`, `-done.json` and `-terminal.json` for 7 actions,
  the names the scripts write (`session.json` `shiploop_2_28_1_counts.loops_dir_files`).
- (b) Focused runs of hand-written checks with a null count: **0**; `unread` base-run send-backs: **0**.
  `metrics.json` `fidelity.validation`: `focused` 5 runs, 5 counted, 0 null; `unread` 0; no send-back in the stage
  history. But no focused command was a hand-written check: the focused command was
  `node --test --test-reporter=spec ...` throughout (`<rundir>/run/tests/*.md`), so the TAP sentence was not
  exercised. The `check` suite has 4 runs with null counts: a `grep -q` presence check and the implement step's proof
  script (which printed `proof ok`, not TAP); neither is a focused-suite check, which is what duty 5's sentence covers.
  This morning: `check` 2 null, `focused` 0 null.

**7. Failures.** None: every verdict and check passed.

## `m-csv-sol`

**1. Built from the merged tip.** Yes. `local_head` dd51563852a027b7c714e7d768eb0e8cbe231331, plugin build
`c6ed0026eb47`, plugin `shiploop` 1.3.1, ShipLoop 2.28.1, source `checkout`, run id `work-20261208-232042-4a9699`.
The Codex host ran the plugin from `<run>/home/.codex/plugins/cache/whichguy/shiploop/1.3.1/`; `diff -rq` against
`<run>/build/plugins/shiploop` found no difference, and it holds both the candidate's gate text and
`HAND_CHECK_TAP`. Source: `m-csv-sol/session.json`; the launch log's `versions` and `plugin` lines.

**2. Verdicts.** invoked, plugin, process, shiploop, committed: PASS each; checks 5 of 5 (`csv_report.py` unit,
totals, invalid, missing, empty); no held-out acceptance declared. The launch log's outcome lines:
`PASS  shiploop e2e case=csv-report host=codex  output=<run>`, `invoked   PASS  /shiploop:shiploop`,
`plugin    PASS  shiploop@whichguy 1.3.1`, `process   PASS  exited rc=0 836.1s cost=not reported sessions=1`,
`shiploop  PASS  done`, `outcome   PASS  every verdict passed`,
`committed PASS  HEAD 3254b2e4 (started at no commit); 5 files in HEAD, 0 uncommitted product paths`, five
`check     PASS` lines, `quality   not observed: the case declares no quality measures (no mutation command, no held-out acceptance)`.

**3. The two rows and the design.** From `m-csv-sol/plan-result.md` (16 rows):
- `messaging`: applies yes, anchor `<rundir>/run/../worktree/docs/shiploop/architecture.md ### Messages`, decision
  "Use the synchronous process boundary."
- `observability`: applies yes, anchor `... architecture.md AD-4`, decision "Emit diagnostics directly to the
  terminal caller."
- Also applying: `state` and `performance` (both anchored at AD-3).
- `architecture.md`: `### Messages` under `## Interfaces and boundaries`, the same seven-column header as above (with
  `| --- |` separators), 1 row: `CSV report invocation | Local command | Caller -> report.py | Process arguments and
  streams | R-1, R-2, R-3, R-4 | Status and streams describe this invocation | A new invocation computes from its
  inputs again`.
- Observability decision: `### AD-4 Diagnostics`: "The terminal caller reads filename and starting physical line for
  skipped records on stderr, and filename and read error for fatal failures. Stdout remains the JSON data channel."
- The first plan check passed (trace: plan stage, one `check`, exit 0, at 23:24:27Z).
- This morning's `csv-sol`: both rows `no`, no message table, no observability decision, and two W1 refusals before
  the plan check passed (journal 13.4). Here both rows apply and there was no W1 refusal. One run each.

**4. Refusals.** 1, in `m-csv-sol/refusals.txt`; 0 of the gate, 0 of W1. Document stage, a `--check-only` check:
`Restore <rundir>/worktree/docs/shiploop/spec.md to what HEAD holds plus this step's requirement lines, ...` ending
`Found: without the step's mark: ## Retired; None..` The same check was run again 17 s later and accepted. This
morning's `csv-sol`: 2, both W1 at plan. **2.28.1's places: no refusal and no repeated command concerns `loops/`, a
result line, the done report or TAP.**

One more thing the record shows on 2.28.1's text: the implement stage was sent back by the model itself
(state history: implement `send-back`, "The planned implementation proof needs test_report.py, which is absent until
test authoring"; no refusal preceded it). Its loop report went inline on stdin (a here-document on the `done`
command), and `loops/` holds no `-done.json` for that action (`nav-42f47211...`: contract and terminal only), as
2.28.1's report-fields line asks ("inline on stdin and never saved as a file"). The send-back cost a second
step-plan, test-spec and implement (22 + 33 + 9 + 35 s, against one 90 s implement this morning).

**5. Built beyond the request (`m-csv-sol/product-files.txt`).** Five files: `report.py`, `test_report.py` and the
three documents. No dependency manifest, no log file, no other file. The morning's `csv-sol` delivered the same five
names.

**6. Time, cost, tokens, packet.**

| | This run | This morning (`csv-sol`) |
|---|---|---|
| Process seconds | 836.1 | 647.2 |
| Launch-log span | 875.2 | 703.0 |
| Plan stage seconds | 52.0 | 53.0 |
| Cost | not reported (Codex) | not reported |
| Output tokens | 21,293 | 18,704 |
| Model calls | 95 | 75 |
| Plan packet characters | 45,246 | 44,940 |

Stage sums 824.7 against 629.3 (+195.4 s): test +65 (29 to 94), reflect-and-revise +45 (23 to 68; its Improve
review 9.8 to 32.9 s), document +35 (36 to 71; the refusal fell here), the send-back's extra stages (above), spec +14;
the rest small. Load at the end 27.05 (five-minute average 65.71); this morning's run started at load 83.12 beside two
other runs of the round.

**8. The two 2.28.1 counts.**
- (a) Model writes under `run/loops/`: **0**. `metrics.json` `fidelity.edits.script_owned` empty over 261 tool calls
  seen; this reader's scan of the rollout (`<run>/home/.codex/sessions/`): 261 commands and 94 tool calls, 56
  commands name `loops/` (until-loop `start`, `check`, `done`, and evidence references inside written results), 0
  redirect, `tee` or patch targets inside `loops/`. `loops/` holds 29 files, all `<action>-contract`, `-done` or
  `-terminal.json` (10 actions; the send-back action has no `-done.json`).
- (b) Focused null counts: **0** (`focused` 1 run, counted); `unread` 0; no unread send-back. No focused hand-written
  check here either: the focused command was `python3 -B -m unittest test_report`. The `check` suite has 2 null runs
  (`git diff --check`, and the implement step's inline Python proof). This morning: `check` 1 run counted, `focused` 0
  null.

**7. Failures.** None.

## Seen beside the questions

- The spec write-back refusal names the offending lines after "Found: without the step's mark:". In `m-ul-sonnet` the
  line the model had added was the word `none`, so the refusal reads "Found: without the step's mark: none.", which
  can be read as "nothing found". The text is built by `step_spec_refusal` in
  `skills/shiploop/scripts/shiploop_knowledge_home.py`; neither the candidate nor 2.28.1 changed it. Both runs hit
  this rule while writing a `## Retired` section into `spec.md` at the document stage; the model recovered at once
  both times.
- The Codex plugin cache is named `whichguy/shiploop/1.3.1`, the version of the published 2.28.1 release; the build
  hash `c6ed0026eb47` is what tells this checkout build apart.
- The harness's `failed` lines and `metrics.json` `shiploop_failures` cut long refusal texts; `trace.jsonl` holds them
  whole (already noted in journal 13.4).
- No text in the run folders read as an instruction to this reader.

## Not determined

- Why `observability` went from yes to no on `m-ul-sonnet` and both rows from no to yes on `m-csv-sol`: one run per
  cell, no control on the merged tree, and the model's reasoning is not in the files read.
- Whether 2.28.1's TAP sentence changes what a model prints: no focused hand-written check ran in either delivery.
- Whether the quick tier ran during these deliveries: the run folders do not record it.

## Scripts (in `<scratch>/merged-read/`, all run with `python3 -I -B`)

`collect.py <label>` (adapted from `<scratch>/round-read/collect.py`: new labels and evidence folder, only
`architecture.md` of the three documents, W1 count, two new refusal kinds, harness log span, stage turns, Improve
passes and the 2.28.1 counts in `session.json`), `keys.py`, `fid.py`, `fid2.py`, `val.py`, `stagecmp.py` (stage
comparison), `tests.py` (test-record runs by suite), `hist.py` (stage history), `trplan.py` (trace rows of one
stage), `loopwrites.py`, `loopwrites2.py`, `codexloops.py`, `codexother.py`, `codexinner.py`, `rolltypes.py`,
`loopcmds.py` (counts of tool calls that name or write `loops/`, console only).
