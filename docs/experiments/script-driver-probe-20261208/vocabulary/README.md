# Would a static vocabulary check have caught three known packet defects? (2026-12-08)

**Verdict under the pre-registered rule: build it.** The check flags 2 of the 3 cases at the fix's first parent and
none at the fix. All 37 HEAD findings could be classed: 8 contain a likely real gap, 29 are justified or named in
plain prose. It is noisy: without a written list of exclusions, about 4 of every 5 HEAD findings would be false
alarms. A test in the tiers would need that list (four rules, below).

The pre-registration is [PREREGISTRATION.md](PREREGISTRATION.md). Its final text was stamped 15:42 PST, before any
packet was rendered. The script is [vocab.py](vocab.py). The evidence is in [evidence/](evidence/).

## Question and decision

The check: for each producer stage, every member of the key sets and value sets that the stage's gate checks must be
named in that stage's packet. It runs over rendered packets, with no results submitted.

Would it have caught #39 (release-plan: the `suite` values were not listed), #32 (step-plan: `host_dependent` was not
named) and #6 (test-spec: the `mock` shape was not shown)?

The decision is whether to add the check as a test in the repository's tiers. The pre-registered rule: build it if
all three of these hold, otherwise drop it:

- it flags at least 2 of the 3 cases at the parent;
- it flags none of the 3 at the fix;
- its HEAD findings can each be classed as a real gap or a justified exclusion.

## Map (rule M; full tables in PREREGISTRATION.md section 6; machine form in `evidence/map.json`)

**How it was built.** At HEAD (`e9bbdb2c` code, worktree `c5f44392`), `sys.settrace` was run over the complete
gate's two roots, `_evaluate` and `apply`. Each stage was completed once with the test helper's own sample result.
From the trace:

- *Validators* are the first non-generic function on each call path that was called on the result.
- A constant counts for a stage when either holds:
  - a validator, or a validator's non-generic helper, references it;
  - a line that references it ran, on the result, in a generic function.
- Three exclusion rules were applied to every stage alike:
  - X1: cross-stage registries.
  - X2: sets made only of stage names.
  - X3: shell words.

**What it kept.** All 22 traced stages were accepted (validate-existing is not reachable on the fixture). Rule M kept
61 (stage, constant) pairs, covering 229 member checks, and excluded 28. M0, the fixed-depth first build kept as a
sensitivity variant, kept 82 pairs (300 member checks).

| Stage | Kept constants (rule M) |
|---|---|
| test-strategy | assumptions `DISPOSITIONS`, `_FIELDS`, `_PLAN_OPEN`; test_layers `BUILD_LAYERS`, `LAYERS`, `ROW_TEMPLATE`, `STATUSES`, `TARGET_TEMPLATE`, `YES_NO` |
| plan | assumptions three; concerns `CONCERN_IDS`; `WORK_ITEM_SLICES` |
| step-plan | expectations `EXISTING_STATES`, `KEYS`, `NEW_STATES`, `SKILL_KEYS`, `SKILL_STAGES`, `STATES`; test_layers `CONFIRMS`; test_loop `COMMAND_KEYS`, `SUITES` |
| test-spec | assumptions three; expectations `CASE_PLACEHOLDERS`, `MOCK_KEYS`, `TEST_CASE_KEYS` |
| implement | test_loop `PASSING` |
| test, document, reflect-and-revise | assumptions three (+ `KNOWLEDGE_RECORD` at document, `_SKILL_DECISIONS` at reflect-and-revise) |
| system-test-author, release-plan | assumptions three; test_loop `COMMAND_KEYS`, `SUITES` |
| system-test, release-verify | assumptions three; test_loop `PASSING` |
| product-acceptance, handoff | unverified `FIELDS` |
| intake, discovery, research, spec, prepare, release-check, release, operations | none |

## Method

- **Packet.** The full packet file (probe.py's `Driver.packet`) of the main delivery path on probe.py's fixture,
  rendered right after the checkout's own `TestLoopTests.drive_to(stage)`, with no result submitted for that stage.
  All runs used `SHIPLOOP_PROGRESS=off SHIPLOOP_VIEWER=off SHIPLOOP_KEEPALIVE=off`, with state and temporary folders
  in the scratchpad.
- **Named (primary, decides).** The member is a whole token inside a backtick span or a double-quoted span on one
  line.
- **Secondary (reported).** The member appears as `"member":`.
- **Bare (reported).** The member appears anywhere as a whole token.
- **Old commits.** The same map was used. Each constant's value was read from that checkout; all three case constants
  equal HEAD's value at both parent and fix (`same_as_head`). Temporary worktrees were added and removed with
  `git -C`.
- **No models.** No model, host CLI, ShipLoop delivery or Sail was launched.

## Results: the three cases (primary form decides)

| Case | Stage, constant | Parent: unnamed defect members | Flagged? | Fix: unnamed defect members | Flagged? |
|---|---|---|---|---|---|
| 1 #39 (`658b5b23`) | release-plan, `test_loop.SUITES` | `focused`, `regression` | **yes** | none | no |
| 2 #32 (`ec2288f8`) | step-plan, `test_loop.COMMAND_KEYS` | `host_dependent` (not even bare) | **yes** | none | no |
| 3 #6 (`d72cb212`) | test-spec, `expectations.MOCK_KEYS` | none: `simulates` and `plays` were already in backticks | no | none | no |

- **M0.** Cases 1 and 2 are the same. `MOCK_KEYS` is not in M0's map at test-spec, so case 3 is not flagged.
- **Secondary form.**
  - Case 1 flags at the parent *and* at the fix: a value set never appears as `"focused":`.
  - Case 2 flags at the parent and is clean at the fix.
  - **Case 3 flags at the parent (`plays`, `simulates`) and is clean at the fix.**

  A combined rule, primary for value sets and secondary for key sets, would catch all three and flag none at the fix.
  That rule is post hoc, not pre-registered.

Evidence: `evidence/c{1,2,3}-{pre,post}.result.json` and `evidence/c*-<stage>.packet.txt`.

## HEAD findings (rule M, primary): 37 constant findings, 91 member findings

**Likely real gaps.** 8 constant findings contain 9 distinct stage-member pairs, which fall into two patterns, plus
one more found among the X2 exclusions:

1. **An open item's row shape is not shown at five stages.** The packet names `due_stage`, but the result template
   has `"assumptions": []` or no `assumptions` key at all. The gate (`shiploop_assumptions.canonical`) needs exactly
   `settle`, `reason` and `due_stage` on an open row; it refuses otherwise, and its message quotes the shape.

   | Stage | Unnamed |
   |---|---|
   | test-strategy | `settle` |
   | test | `"open"` (the disposition value appears nowhere quoted), `settle` |
   | system-test | `settle`, `reason` |
   | release-plan | `settle`, `reason` |
   | release-verify | `reason` |

2. **test-strategy `targets[].keeps_state`: the value `yes` appears nowhere in the packet.** The template shows only
   `"no"`. The gate is `row["keeps_state"] in YES_NO` ("yes", "no").
3. **Plan `concerns[].owner_stage` (`concerns.OWNER_STAGES`)** (hidden by X2, not counted). Only `"step-plan"` is
   shown. The other five allowed values are never listed: `test`, `document`, `system-test-author`, `release-plan`,
   `operations`. Two of them, `system-test-author` and `operations`, do not appear in the plan packet at all.

**Justified exclusions (26 constant findings):**

- **Assumption fields at the nine open-item stages (16 wholly; at test the same two findings also carry the real gap
  `open`).** `assumptions.DISPOSITIONS` / `_FIELDS` `evidenced`, `probed` at test-strategy, test-spec, test, document, reflect-and-revise, system-test-author, system-test,
  release-plan and release-verify. The shared validator accepts any disposition at any stage. These stages, however,
  record only the open items they leave. Plan names all three. (`_FIELDS` is a dict whose keys repeat
  `DISPOSITIONS`.)
- **`assumptions._PLAN_OPEN` `due_item` at the same nine stages (4 wholly).** It belongs to the plan-only branch
  `(disposition, stage) == ("open", "plan")`. Four of the nine `_PLAN_OPEN` findings (test-spec, document,
  reflect-and-revise, system-test-author) contain only `due_item`. The other five also carry the real gaps above.
- **`test_loop.PASSING` at implement, system-test and release-verify (3).** These are statuses the script assigns to
  the commands it runs (`_disposition(runs, PASSING)` in `test_loop.verify`); the model never writes them.
- **`test_loop.COMMAND_KEYS` at two stages (2).** At system-test-author: `criteria`, `min_tests`, `minimum`, `target`.
  At release-plan: `criteria`, `host_dependent`, `minimum`, `target`. These are optional keys of the command
  normaliser the stages share, and they act on step-level commands:
  - `minimum`: the per-step iteration;
  - `criteria`: step-plan coverage;
  - `target`: the base run;
  - `host_dependent`: system-test's default-suite drift.

  The stage's rows are valid without them. The least certain is `min_tests` at system-test-author, which would set a
  floor if used.
- **`unverified.FIELDS` at handoff (1).** Handoff's template copies product-acceptance's rows verbatim
  (`result["unverified"] = [dict(row) for row in unverified.current_list(state)[2]]`), so the keys arrive with the
  rows. This fixture has none.

**Named in plain prose, which the primary form misses (3).** These are not gaps under the pre-registered definition,
since the packet does tell the model.

| Stage | Constant | Unnamed under primary | Where the prose names it |
|---|---|---|---|
| plan | `CONCERN_IDS` | 13 of 16 | a bare comma list: "ui, api, messaging, ..." |
| step-plan | `SKILL_STAGES` | `document`, `improve` | "implement (default), test, document, improve" |
| test-strategy | `LAYERS` | `e2e` | "(unit, component, e2e)" |

**What a tier test would need.** It would need written exclusions for:

- other stages' branches of the shared assumptions validator;
- script-written statuses;
- optional command keys outside step-plan;
- prefilled restatements.

It would also need either quotes on the three prose lists or bare-name acceptance for value lists. With those, the
HEAD findings shrink to the real gaps.

**Beside it:**

| Variant | Constant findings | Member findings |
|---|---|---|
| M0, primary | 64 | 183 |
| M, secondary | 52 | 163 |

M0's extra findings mostly come from the whole bodies of depth 1-2 functions such as `_canonical_result`
(`KNOWLEDGE_RECORD`, `_SKILL_DECISIONS` at the outer stages) and from `knowledge_home.SECTIONS`. Secondary is meaningless for value sets.

**Exploratory inverse check (HEAD): 0 findings.** For each of the 22 result templates, every top-level key was checked
against the gate's registries: each is accepted by `_RESULT_KEYS` and owned by the printing stage (`HANDOFF_FIELDS`,
`RECORDED_COMMANDS`, `_RECORD_FIELDS`). Nested keys were not checked. The `skills_used` defect from `4bc48df9` cannot be
replayed, because that name never appeared in packet code (`git log -S skills_used -- skills/shiploop/scripts` is
empty). Evidence: `evidence/head.inverse.json`.

## Not measured

- validate-existing: it is not reachable on this fixture.
- Improve packets, send-back and retry packets, other delegation modes, and fixtures with rows to prefill.
- One fixture and one sample result per stage. A branch the sample does not take counts only through a validator's or
  helper's whole body (rule B), not deeper.
- Vocabulary that is not a module-level constant:
  - inline literal tuples;
  - regexes;
  - dict values, such as `_FIELDS["open"]` = `settle`, `reason`, `due_stage` (the `settle` and `reason` findings came
    through `_PLAN_OPEN`);
  - messages built at runtime.
- X2 removed the stage-graph lists (`prompts.PRELUDE`/`INNER`/`OUTER`, reached through the `graph` helper). Whether an
  open item's `due_stage` is checked against them, which would make the full list of allowed due stages a hidden value
  set, was not traced.
- Whether a model would actually stumble on the gaps found: no model was run.

## Reproduce

Run from any scratch folder, with `SHIPLOOP_PROGRESS=off` (plus `SHIPLOOP_VIEWER=off SHIPLOOP_KEEPALIVE=off`, and
`XDG_STATE_HOME` / `TMPDIR` pointed at scratch):

```sh
V=docs/experiments/script-driver-probe-20261208/vocabulary
python3 -B $V/vocab.py trace <checkout> <out>                         # trace.json (4.6 MB, not kept) + map.json
python3 -B $V/vocab.py check <checkout> $V/evidence/map.json head <out>   # every stage: packets + head.result.json
python3 -B $V/vocab.py check <worktree at a parent or fix> $V/evidence/map.json c1-pre <out> release-plan
python3 -B $V/vocab.py inverse <checkout> <packets dir> head <out>
```

The dropped packets regenerate with the `check` line. They are the HEAD packets of the nine stages with no finding:
intake, discovery, research, spec, prepare, product-acceptance, release-check, release and operations. Packet text
embeds scratch paths, so a regenerated packet differs from the kept one in its paths only.

**Changes after the pre-registration stamp.**

- The result and map JSON were compacted. For constants excluded under both maps, the members and the unnamed lists
  were reduced to counts (the members are in `map.json`). No values changed.
- Those nine packets were dropped.
- The classing above was done by hand after the results, as section 5 of the pre-registration set out.

## Wall clock (PST, 2026-12-08)

| Time | Step |
|---|---|
| 15:15 | Start |
| to 15:40 | Three map builds at HEAD, all before any packet (final trace 15:38-15:40) |
| 15:42 | Pre-registration stamped |
| 15:42:59-15:43:08 | Six case checks, run in parallel (9 s) |
| 15:43-15:45:28 | HEAD check over 22 stages (131 s) |
| 15:48 | Inverse check (under 1 s) |
| 15:51 | Worktrees removed |
| 15:52 | This README |
