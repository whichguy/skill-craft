# Packet vocabulary test journal

This is a living record of `test/shiploop-packet-vocabulary.test.py`. The test is a tier check: each ShipLoop
producer packet must name every key and value that its stage's `complete` gate checks. Each round below gives its
question, cases, conditions and result. Each finding carries a status (firm, interim, exploratory or superseded) and
cites its evidence. The evidence is in `docs/experiments/packet-vocabulary-test-20261208/`, and its README says how to
regenerate it.

This journal is separate from `docs/local-validation-journal.md`, which holds the decision to build the test (Round 9,
addendum). That round is on branch `test/navigator-contract-flake-fa3c73` (commit
ab669aa72aeced8ff0ee8285fe6ec937a574a316) and not on this branch. Appending to it here would make two copies of one
round that conflict. When both branches reach `main`, the Round 9 addendum should point here.

## Why

Two packet defects found in real runs were the same kind of gap: a member of a set that the gate checks, which the
packet never named.

- **#39.** The release-plan packet did not name the `suite` values of `shiploop_test_loop.SUITES`, or the command
  keys `ids` and `min_tests`. Parent 7923e66a7c4054197f37fb4abe12c807b5571802, fix
  658b5b237e5c37904f5cdc01b898dc1e3e13ac87.
- **#32.** The step-plan packet never named `host_dependent`, which `shiploop_test_loop.COMMAND_KEYS` had gained.
  Parent 2cf6cf7b0fe38ea5dcebd2ccc0fff2ca290b20ce, fix ec2288f8f78569854a4764c135267087dd4f7492.

The Round 9 probe was static: no model ran, and nothing was submitted beyond a fixture. It compared each packet's text
with the gates' sets. It flagged both defects at the parent commits and neither at the fixes (F36, F37). Its README
reported the cost as noise: without written exclusions, about 4 of every 5 findings at HEAD were false.

The session that started this one turned that result into a brief:

- an explicit stage-to-set table, generated once from the probe's `map.json` and reviewed;
- exclusions written under the probe README's four rules;
- the HEAD gaps listed as known gaps, with no packet text changed;
- the JSON-key form added only if it adds little noise;
- the fastest packet renderer whose text matches the CLI's.

## Round 1 (2026-12-08): build, measure, check against the cases

**Conditions.**

- Worktree `optimistic-shtern-fe7c3d`, branch `claude/optimistic-shtern-fe7c3d`, base commit
  87e3c430afc4821ea36883949f323d76f29629e1.
- macOS development machine; Python 3 as installed.
- No model and no network.
- Probe material taken from ab669aa72aeced8ff0ee8285fe6ec937a574a316:
  - `vocab.py` and `probe.py`;
  - `evidence/map.json`, which the probe built at code e9bbdb2cab9471764f344c2f9d9bf90784d98fbb from worktree commit
    c5f44392279de2ed57784a5f9b1ce5825f566ce1.
- `shiploop_prompts.py` and `shiploop_assumptions.py` are byte-identical between e9bbdb2c and the base commit
  (`git diff --stat` is empty).

### Q1. Which packet source is fast and faithful?

Each source was compared with the probe's CLI walk at the base commit. The CLI walk is a fresh run with one
`shiploop next` subprocess per stage. Paths were normalised before comparing, and member verdicts used the probe's own
`named` rule.

| Source | Time | Lines that differ from the CLI walk | Member verdicts changed |
|---|---|---|---|
| CLI walk (probe `vocab.py check`) | 109 s (1:49.30 wall) | – | – |
| In-process walk, described below | 8.09 s | 176 over 22 stages, same line count at every stage | 0 |
| `shiploop graph-dry-run --scenario delivery --format json` | 0.49 s | 776 | 63 |

How the in-process walk works:

- it walks the test-loop suite's fixture once, with `TestLoopTests.drive_to("handoff", each=...)`;
- at each producer stage's first visit, it calls `navigator.dispatch` with command `next` and the CLI's own core
  module (the extensionless `skills/shiploop/scripts/shiploop` file);
- it then reads the packet file that call wrote.

All 176 differing lines are random run and action ids, request tags and commit hashes. The dry run renders a different
run: another request, with no knowledge files, no loop contracts and no test-layer rows. Neither walk reaches
validate-existing.

Evidence: `source-compare-walk.txt`, `source-compare-graph-dry-run.txt`, `probe-cli-walk-head.log.txt` and
`scripts/walk.py`.

- **F1 (firm).** The in-process walk gives the CLI's packets with no verdict change, 13 times faster. The graph dry
  run is faster still but is not faithful, because 63 verdicts change. The test uses the in-process walk
  (`render_packets`).

### Q2. The table: generated, then reviewed

The table was generated from `map.json`'s rule M, which kept 61 (stage, constant) pairs. Rule M is the list of sets
each stage's validators reference, after removing cross-stage registries (X1), sets of stage names (X2) and shell
words (X3). The result is 73 rows over 14 stages:

- 44 rows in the `QUOTED` form;
- 13 in the `KEY` form;
- 3 in the `PROSE` form;
- 13 excluded whole.

The rows check 181 members, and 84 members are excluded under the rules below.

The review changed three things, each marked "review" in the test:

1. **The open-row fields.** At the nine open-item stages, the test checks `_FIELDS["open"]` (`settle`, `reason`,
   `due_stage`): the fields an open row must carry. The map had checked `_PLAN_OPEN` (`settle`, `reason`, `due_item`)
   instead. `_PLAN_OPEN` belongs to plan's branch of the shared validator, so the test excludes it at those stages
   under rule R1.
2. **Plan's other fields.** At plan, `_FIELDS["evidenced"]` and `_FIELDS["probed"]` are checked as JSON keys,
   beside `_PLAN_OPEN`.
3. **Owner stages.** `concerns.OWNER_STAGES` is checked at plan, as the value set of `concerns[].owner_stage`. The map
   had dropped it under X2 (a set of stage names). The probe README itself listed it as a likely real gap.

The exclusions follow the probe README's four rules, with the reason written on each row:

- **R1:** another stage's branch of the shared assumptions validator. This covers `evidenced` and `probed` at the
  nine open-item stages, and `_PLAN_OPEN` there.
- **R2:** a status the script writes. This covers `test_loop.PASSING` at implement, system-test and release-verify.
- **R3:** an optional key of the command normaliser that acts on step-level commands:
  - at system-test-author: `criteria`, `min_tests`, `minimum` and `target`;
  - at release-plan: `criteria`, `host_dependent`, `minimum` and `target`.
- **R4:** a prefilled restatement. This covers `unverified.FIELDS` at handoff.

Three value lists that packets give as plain prose use the `PROSE` form:

- plan's `CONCERN_IDS`;
- step-plan's `SKILL_STAGES`;
- test-strategy's `LAYERS`.

- **F2 (firm).** One known gap is new. The release-verify packet never mentions `due_stage`: `grep` finds nothing in
  the walk's packet. The probe could not see this, because its map checked `_PLAN_OPEN`, which has no `due_stage`,
  rather than `_FIELDS["open"]`. The probe README's claim that "the packet names `due_stage`" holds at the other four
  stages with this gap. It is listed under G1.

**Known gaps.** The test lists 16 gap members. They do not fail the main check. They cover the probe's 9 likely-real
stage-member pairs and its `owner_stage` gap, plus F2.

- **G1: open-row fields not shown** (8 members):
  - test-strategy: `settle`;
  - test: `settle`;
  - system-test: `reason`, `settle`;
  - release-plan: `reason`, `settle`;
  - release-verify: `due_stage`, `reason`.
- **G2: the disposition value `"open"` is never quoted at test** (2 members, on the `DISPOSITIONS` and `_FIELDS`
  rows).
- **G3: test-strategy `keeps_state`'s value `"yes"` is never shown** (1 member).
- **G4: plan's `owner_stage` shows only `"step-plan"`** (5 members): `document`, `operations`, `release-plan`,
  `system-test-author`, `test`.

Following the brief, none of these is fixed in the packet text. No run has shown that any of them costs anything.

A second check fails when a known gap becomes named. Without it, the gap list would grow stale.

### Q3. Does the JSON-key form add little noise?

The table has 23 key-set rows. For each, the count shows whether the Result template contains every member as a key
(`"member":`). Evidence: `key-form-count.txt` and `scripts/key_form_count.py`.

| How much of the object the template shows | Rows | Members a key-form check would flag |
|---|---|---|
| All of it | 13 | 0 |
| Part of it | 6 | 13 |
| None of it | 4 | 12 |

The flags in the last two rows are optional keys that a minimal example row leaves out, and G1's open-row fields.

- **F3 (firm, chosen after the fact).** The 13 rows shown whole use the `KEY` form and add no finding at HEAD. The
  other ten keep `QUOTED`, because a key form there would add 25 findings that are not gaps. The rule matters for #6:
  d72cb2128e84f1bc3a7d7027758c634cea9362e6 added the mock's `simulates` and `plays` to the template. Both were already
  named in backticks, so only the key form sees the defect. This rule was chosen after seeing #6's result. The #6 case
  is therefore not an independent test of it.

### Q4. Does the test fail at the cases' parents and pass at their fixes?

Each run used the final test file alone, copied into a detached worktree at each commit. Evidence: `runs/summary.txt`
and `runs/<case>.txt`.

| Commit | Result | Unnamed members reported |
|---|---|---|
| HEAD 87e3c430 | OK, 6 tests, 7.28 s (7.59 s wall) | none |
| #39 parent 7923e66a | FAIL | release-plan: `ids`, `min_tests` and `regression` of `COMMAND_KEYS`, and `focused` and `regression` of `SUITES`; plus `host_dependent` (#32) and `plays`/`simulates` (#6) |
| #39 fix 658b5b23 | FAIL | only `host_dependent` (#32) and `plays`/`simulates` (#6) |
| #32 parent 2cf6cf7b | FAIL | `host_dependent` (#32) and `plays`/`simulates` (#6) |
| #32 fix ec2288f8 | FAIL | only `plays`/`simulates` (#6) |
| #6 parent 438927e3 | FAIL | `plays`/`simulates` (#6) |
| #6 fix d72cb212 | OK, 6 tests | none |

The commits are in this order, each an ancestor of the next: 7923e66a, 658b5b23, 2cf6cf7b, ec2288f8, 438927e3,
d72cb212, HEAD.

- **F4 (firm).** Each case's own members are reported at its parent and gone at its fix. Every finding at all six
  commits is one of the three known defects. There is no other finding, and the table and known-gap checks pass at all
  six.
- The #39 and #32 fixes still fail as a whole, because the later defects were genuinely unfixed at those commits. The
  whole suite passes only from the #6 fix onward. A test that passed at the #39 fix would have missed #32 and #6.

**Placement.** The suite is in the quick baseline and in the prompt and packet-source groups (`_SHIPLOOP_PACKET_IDS`),
not only beside the packet sources. A gate module that gains a member is a hub: `shiploop_test_loop.py`, where #32's
`host_dependent` was added, is referenced by more than 8 suites. The hub rule would then select `_HUB_SUITE_IDS` and not
this suite. `test/test-groups.test.py` pins the new counts: 200 suites, 138 ShipLoop suites and a python floor of 81.
It also pins the new catalog digest. Its cost is recorded as 7.8 s in `test/suite_durations.json`. `test-groups`
passes (78 tests).

**Lint.** `ruff check --select E9,F,B023 --target-version py39` passes on the new test, on `test/suite_catalog.py` and
on the evidence scripts. `test/test-groups.test.py` carries 25 B023 findings. All 25 are already present at HEAD
(checked with `git show HEAD:test/test-groups.test.py | ruff check --stdin-filename ...`). This change adds none.

## Not covered (open)

- Improve packets; send-back, retry and refusal packets; other delegation modes.
- Fixtures with rows to prefill.
- validate-existing, which this fixture's walk never reaches.
- Vocabulary that is not a module-level set: inline literal tuples, regexes, and messages built at run time.
- Whether any known gap (G1 to G4) costs a real run anything. No model was run.
- Whether the key-form rule (F3) catches a future defect it was not chosen on.
