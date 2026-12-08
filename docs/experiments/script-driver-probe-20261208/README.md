# Script-driver probe (2026-12-08)

## Question and the decision it changes

Should a no-model "script driver" stand in for the LLM as a cheap step before real ShipLoop E2E runs? Such a driver
reads each stage packet, writes the result file the packet asks for, and submits it. It differs from the two
existing drivers (`shiploop graph-dry-run` and `test/shiploop-full-runtime.test.py`) in one rule: it builds every
result only from the packet's text, never from the validator or the tests.

- If it would have been refused before the fixes of known packet defects and accepted after them: build it.
- If not: build no scripted driver beyond what the test tiers already run.

**Result: it would not have caught any of the three known defects (3 of 3 missed, measured). Recommendation: do
not build it.**

## Cases

| Case | Defect (E2E evidence) | Fix commit | Pre-fix (first parent) | What the fix changed in the packet |
|---|---|---|---|---|
| 1 (#39) | release-plan packet did not list the `consumer_checks` `suite` values; the model's result was refused (`test/shiploop_e2e/LEARNINGS.md`, section "E2E iteration 1 learnings (hello, antigravity)" at line 10371) | `658b5b237e5c37904f5cdc01b898dc1e3e13ac87` | `7923e66a7c4054197f37fb4abe12c807b5571802` | duty 6 prose names `focused`, `regression` or `check`; the Result template is unchanged (`{"command": "...", "suite": "check"}`) |
| 2 (#32) | `host_dependent` missing from the step-plan packet; drift was checked only at system-test (LEARNINGS.md, section "E2E iteration 2 learnings (checkers, antigravity)" at line 10928) | `ec2288f8f78569854a4764c135267087dd4f7492` | `2cf6cf7b0fe38ea5dcebd2ccc0fff2ca290b20ce` | duty 5 prose gains the `"host_dependent": true` line; the template is unchanged; the validator gains an inner-stage drift check (`_check_inner_drift` in `shiploop_test_loop.py`) |
| 3 (#6) | test-spec Result template left out `mock`; the model's `mock` was refused (LEARNINGS.md, section "E2E iteration 3 learnings (battleship, antigravity)" at line 11422, "Show literal mock object shape") | `d72cb2128e84f1bc3a7d7027758c634cea9362e6` | `438927e365987071c275aa0a998d413f5e8ba1de` | duty 6 prose gains `Shape: {"simulates": ..., "plays": ...}`; the template still has no `mock` key |

All three fix commits change packet text (`skills/shiploop/scripts/shiploop_prompts.py`), so each is a packet case.
The exact packet differences, as the probe received them, are in `evidence/case<n>-diff.txt` (paths and action ids
normalised): each is the fix's prose and nothing else.

## The fill rule

The caller's rule, unchanged; how `probe.py` applies it mechanically (T0-T8) was written in
`PREREGISTRATION.md` before any submission. In short: keys and literal values exactly as the template prints them;
a placeholder (`"..."` or a `<...>` span) gets an id form (`R-<n>` -> `R-1`), a stage named inside the placeholder,
a knowledge file the packet says this stage keeps (absolute path), the first tracked WORKTREE file (repository
file), or `x-<key>`; lists keep the template's element count. Every forced choice is logged with its packet line in
`evidence/<label>.choices.txt`.

## Method (same for all three cases)

The real CLI path. Each pre-fix and post-fix commit was checked out in a detached temporary worktree. A run was
walked to the stage with that commit's own `test/shiploop-test-loop.test.py` `TestLoopTests` helpers (`drive_to`):
real `complete` gates, the real bundled Until Loop runtime, real test commands. The fixture's step plan has a
focused command with id `TC-1`, so the test-spec template prints a `TC-1` row (case 3 is measurable). At the
stage under test the driver fetched the packet with the CLI's `next` (then its full packet file), filled the
template by the rule, wrote it to the inbox path the packet's `Callback` line names, and ran that printed callback
once as a subprocess. Inner stages first had their Until Loop run to a satisfied end with the commit's own
`test/shiploop_loop_support.finish_loop`. Environment for every call: `SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off
SHIPLOOP_KEEPALIVE=off`, private `XDG_STATE_HOME` and `TMPDIR` under the session scratchpad. No model or host was
launched.

## Results (measured)

| Case | Stage | Pre-fix | Post-fix | Verdict | Refusal | Seconds pre / post (walk + submit) |
|---|---|---|---|---|---|---|
| 1 (#39) | release-plan | accepted (exit 0, next packet: the release-plan Improve stage) | accepted (exit 0) | **missed** | none | 8.7 / 13.2 |
| 2 (#32) | step-plan | accepted (exit 0, next: step-plan Improve) | accepted (exit 0) | **missed** | none | 7.7 / 6.8 |
| 3 (#6) | test-spec | accepted (exit 0, next: implement) | accepted (exit 0) | **missed** | none | 8.4 / 11.4 |

In every case the packet-derived result was byte-identical before and after the fix (paths and ids normalised),
because each fix changed prose that the template does not carry. Evidence: `evidence/case<n>-{pre,post}.*`
(`packet`, `result`, `choices`, `cli`, `record`).

Why the driver misses them (inferred from the measurements and the E2E evidence): each E2E failure came from the
model writing something the template does not show: a `suite` other than the template's literal `"check"` (case 1),
a `mock` key the template omits (case 3), a `host_dependent` option the template omits (case 2). A driver that
writes exactly the template never goes there, and the templates' own literal values were valid in all three. The
defect class these cases share, prose that names a field or value the template leaves out, is invisible to a
template-filling driver. Case 2's validator half (the inner `test`-stage drift check) also cannot be exercised:
it fires only for a step-plan row marked `host_dependent`, which neither the template nor the rule ever writes
(inferred; the test stage was not submitted for case 2).

## Noise check at today's code (HEAD `e9bbdb2cab9471764f344c2f9d9bf90784d98fbb`)

Each of the 23 producer stages of one delivery was measured on its own fresh run, walked there by the helpers, so
no earlier packet-derived result reaches a later stage (`probe.py stages`; 196 s in all). Evidence:
`evidence/head-NN-<stage>.*`, summary `evidence/head.stages.txt`.

| Stage | Outcome | Refusal (quoted) | Defect or noise |
|---|---|---|---|
| intake | refused | `question_categories names each of K1, K2, ..., K12 exactly once (found: K1, K10)` | noise: duty 9 lists K1-K12 and says to decide each; the rule kept the template's two rows |
| discovery, research, spec, test-strategy | accepted | | |
| plan | refused | `W1: every concern needs a row (applies yes or no); missing: api, messaging, state, ...` | noise: the packet lists all 16 concern ids ("per item a row for each of ui, api, ..."); the rule kept the template's one row |
| prepare, step-plan, test-spec | accepted | | |
| validate-existing | not measurable | the helper-walked run passes its checks, so the script advances test-spec straight to implement and no packet is printed | |
| implement, test, document | accepted | | |
| reflect-and-revise | refused | `A1 names 'reflect-and-revise'; the allowed due stages are system-test-author, ..., handoff` | noise: rule T4 took the stage named in `<a later outer stage, or reflect-and-revise from test-spec or document>` without its condition; the packet says "the later outer stage it is due at" |
| system-test-author, system-test | accepted | | |
| product-acceptance | refused | `unverified[0].requirement 'x-requirement' is not one requirement ID` | noise: the placeholder `<the R-<n> or NFR-<n> it maps to>` and duty text state the form; rule T3 matched only a placeholder that starts with the id form |
| release-plan, release-check, release, release-verify, operations | accepted | | |
| handoff | refused | `follow_on[0].class 'x-class' is not one of gap, decision, person, capability, extension, debt, note` | noise: the placeholder `<gap|decision|...>` is the enumeration; rule T4 handled only stage names |

17 accepted, 5 refused, 1 not measurable. All five refusals are rule noise: the packet states the rule each
refusal enforces. No live packet defect was found at HEAD (measured on this fixture's run shape only).

Sensitivity (post-hoc, labelled v3, `PROBE_RULE=v3`): two sub-rules brought closer to the brief's wording (an id
form anywhere in a placeholder; a `a|b|c` enumeration takes its first option). Product-acceptance and handoff were
then refused for other rule-forced reasons, both stated in their packets: `lower_layer_check names no test that
ShipLoop's test runs passed ... (passed: TC-1)` (T4 took "test" from "unit or component test") and
`follow_on[0].source 'R-1' resolves to no record of this run`. The three cases re-run under v3 gave identical
results and the same verdicts (all accepted). Evidence: `evidence/head-v3-*`, `evidence/v3-case*`.

Chained walk (one run, every stage's packet-derived result kept when accepted, the helper result used only to
pass a refusal; `evidence/chain.walk.txt`): it stopped at validate-existing. The accepted packet-derived step plan
carried `x-check` expectation checks, which ShipLoop ran there (`E1 works: x-check -> exit 127 ... command not
found`), and no later result can repair a recorded step plan. Before that, test-spec was refused because T4 took
`step-plan` from the placeholder `<a step-plan criterion id>`. A packet-only driver cannot walk a whole delivery:
commands it must invent are run later.

## Harness change during the probe

The first chained walk (`evidence/head-v1-*`, and the first case runs `evidence/v1-case*`) created a stage's
knowledge files only at the stages in `knowledge.CLOSES`, which the pre-registration did not say. Four stages
(discovery, research, spec, test-strategy) and plan were refused for citing a knowledge file the driver had not
written. The driver was fixed to create the files of the packet's "This stage keeps these up to date (create them
if missing)" line, and every case and stage was re-run. The fill rule itself was not changed. The v1 case results
were identical (all accepted).

## Timings (measured)

Each case: 7 to 13 s (helper walk 4 to 11 s, one CLI submission 0.7 to 2.1 s). HEAD per-stage noise check: 196 s for
23 fresh runs (the test stage alone 29 s). Chained walk: 9.5 s. Wall time for the whole probe, from reading the
brief to the last run: about 17 minutes (07:56 to 08:13 PST).

## Not measured

- Case 2's `test`-stage drift check with a `host_dependent` row (the rule never writes one; see above).
- Improve child stages (finished with the helper's `finish_improve`), the Until Loop's own reports, and blocked,
  send-back or add-work outcomes.
- Other run shapes: one fixture repository (`a.py`, `check.sh`), one work item, `planning_review` `stage`,
  delegation `inline`, no workspace isolation.
- Whether a smarter driver (one that writes every optional key the prose names) would catch these. That is a
  different rule; in case 3 the pre-fix prose already named `simulates` and `plays`, so such a driver would most
  likely have been accepted there too (inferred).

## Files

- `PREREGISTRATION.md`: how the rule is applied (T0-T8), written before any submission.
- `probe.py`: the driver (`case`, `stages`, `walk` modes; `PROBE_RULE=v3` for the sensitivity variant).
- `evidence/`: per run `<label>.packet.txt` (what the driver read; dropped for duplicate v1/v3/chain runs, and,
  when committed, for the 17 HEAD stages that were accepted, which `probe.py stages` regenerates at
  `e9bbdb2cab9471764f344c2f9d9bf90784d98fbb`; kept for the three cases, the five refused HEAD stages and the two
  chain stages the walk stopped on),
  `.result.txt` (what it submitted), `.choices.txt` (every forced choice with its packet line), `.cli.txt` (the
  callback, exit code, stderr, start of stdout), `.record.txt`; `case<n>-diff.txt`; `head.stages.txt`,
  `chain.walk.txt`, `head-v1.walk.txt`.
