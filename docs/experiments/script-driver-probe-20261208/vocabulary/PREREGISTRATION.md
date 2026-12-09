# Vocabulary probe: pre-registration

Written 2026-12-08 (time stamped at the end), after building the stage-to-constant map at HEAD and before rendering
any packet, at HEAD or at any fix's parent or fix. No packet has been checked against any member when this is written.

## Question and the decision it changes

The earlier probe (`../README.md`) found that a driver filling each printed Result template catches none of three
known packet defects. This probe asks whether a static check would: **for each producer stage, every member of the
key sets and value sets the stage's gate checks must be named in that stage's packet text.** No result is submitted
for the check itself.

The decision: whether to add this check as a test in the repository's test tiers.

- **Build** it if the check flags at least 2 of the 3 cases at the fix's first parent, flags none of the 3 at the fix
  itself (for the member that defect concerns), and its findings at HEAD are few enough that each can be classed as a
  real gap or a justified exclusion (the count is reported; no fixed ceiling, but it is said plainly if it is too noisy
  to be useful).
- Otherwise **drop** it.

## 1. The stage-to-vocabulary map (rule M), built at HEAD

Built by `vocab.py trace` at `e9bbdb2cab9471764f344c2f9d9bf90784d98fbb` (this worktree's HEAD, `c5f44392`, carries
the same code), from the code's behaviour, not from the defects.

- **The complete gate.** Its two roots in `shiploop_navigator`: `_evaluate` (its docstring: "every script gate in
  order") and `apply` (the result's canonical shape, `_canonical_result`, and the transition checks). The owner-notes
  read and the Until Loop receipt check, which `dispatch` runs before them, are outside the map.
- **The sample result.** One fresh run per producer stage on probe.py's fixture (one repository `a.py`, `check.sh`;
  one work item; `planning_review` `stage`; delegation `inline`), walked there by the checkout's own
  `TestLoopTests.drive_to`, then the stage completed with the helper's own synthetic result for it (`DONE`, filled by
  the helper as `drive_to` does; the step plan, release-plan and system-test-author results `drive_to` writes; the
  test stage's `pass_loop`). Handoff, which `drive_to` never completes, gets `DONE` plus `unverified: []` and
  `follow_on: []`, the least its gate takes. Every traced result was accepted.
- **The trace.** `sys.settrace` while each root runs: every call into `skills/shiploop/scripts`, with its call path
  (the ShipLoop functions from the root to it; generator expressions, comprehensions and lambdas belong to their
  enclosing function) and the lines each function ran.
- **Calls on the result.** A call is *on the result* when one of its arguments is the submitted result, a container
  inside it, or a container that an earlier call on the result returned (so `_canonical_result`'s canonical copy
  counts). A returned run state (a dict with an `accepted` key) is never marked: it holds every earlier result.
- **Validators and helpers.** A function called on the result at every traced stage is *generic* (the gate's
  skeleton: the `_check_*` dispatchers that return unless their stage is current, `_canonical_result`,
  `_canonical_handoff`). On each call path the first non-generic function is a *validator for that stage's result*
  when that call was on the result; a path whose first non-generic function was not on the result is dropped (it
  checks something else: `validate(state)` re-canonicalises every earlier accepted result, and some gates read earlier
  records). The functions a validator calls directly are its *helpers one call deep*.
- **Which constants count for a stage.** A *constant* is a module-level name of a ShipLoop script module, spelled as a
  constant (`^_*[A-Z][A-Z0-9_]*$`), whose value is a non-empty tuple, list, set or frozenset of strings, or a dict
  whose keys are all strings (its members are then the keys). A reference is a bare name, a `module.NAME` chain, or
  `_nav().NAME` / `_nav().module.NAME` (the lazy navigator accessor several modules use). A constant counts for stage
  S when
  - (A) a line that references it ran, in a call on the result, in a generic function on the way to S's validators
    (or in a generic helper, which holds every stage's branches), or
  - (B) a validator of S, or a non-generic helper of S, references it anywhere in its body (so an optional field's
    branch that the sample result does not take still counts).
- **How the rule got here (all three builds before any packet was rendered, on the same trace design):**
  1. *M0*: a fixed depth from the roots (constants on lines that ran at depth 0 to 2, plus the whole bodies of depth
     1-2 functions not called at every stage). A fixed depth counts generic dispatch layers: test-spec's
     `expectations.normalise_test_cases` sits at depth 3 behind `_canonical_result` -> `_canonical_handoff`, while the
     step plan's `test_loop.normalise_commands` sits at depth 2 behind `_canonical_result` alone. Disclosure: the
     depth-3 position was noticed while looking at test-spec, the stage of case 3. Under the primary form the
     revision cannot turn case 3 into a catch if, as the brief records, its parent packet already named `simulates`
     and `plays` in backticks; at test-spec it only adds constants, so it can only add HEAD findings there.
  2. *Validators as the first non-generic function, without the on-the-result mark*: later stages inherited earlier
     stages' validators (release-check listed `normalise_test_cases`), because `apply` runs `validate(state)`. Hence
     the on-the-result mark.
  3. *Rule M as above*, with one more change: a generic helper (`_canonical_result` under `_apply_result`, which is
     not generic because a stage with an Improve child parks its result instead) first counted by its whole body,
     which put `_DONE_ONLY_FIELDS` (39 result keys) and `_SKILL_DECISIONS` at 15-16 stages; it now counts by the lines
     it ran.

  M0 is reported beside M as a sensitivity variant (recomputed from the final trace: depth 0-2, every call, no
  on-the-result mark); the decision rests on M.
- **Exclusions, each a rule applied to every constant of every stage:**
  - X1. A constant the map assigns to every traced stage: a cross-stage registry (every result key, every state key,
    the run's modes and statuses), not one stage's vocabulary.
  - X2. A constant whose every member is a producer stage name: compared with the run's current stage, not with a
    result value. (What it removes is listed; if any removed set is the value set of a field the model writes, that
    is reported as a hidden gap.)
  - X3. Shell words: a constant of command-line words that ShipLoop compares with the words of a shell command string
    the result carries (the model writes a free command; it does not choose from the set). Applied as: every member
    is a shell flag, operator or redirection (`^-`, or only `;&|<>()!` with optional digits), or the constant is one
    of `_WRITERS`, `_GIT_WRITES`, `_SEPARATORS` (the brief's three) and their siblings in the same command parsers,
    found by reading each constant's use: `_PACKAGE_WRITES`, `_SHELL_WORDS`, `_INLINE_CODE`, `_FILE_OPERATORS`.
- **At each parent and fix** the same (module, name) is read from that checkout; a value that differs from HEAD's is
  used as the parent's own value and reported (`same_as_head`); a name absent there is reported as absent.

The map itself (members as at HEAD) is in section 6; the machine-readable form, with every validator, helper and
reason, is `evidence/map.json` (regenerate the 4.6 MB `trace.json` behind it with `vocab.py trace`).

## 2. What "named" means (rule N)

- **Primary (decides).** The member occurs as a whole token inside an inline backtick span (`` `...` `` on one line)
  or inside a double-quoted span (`"..."` on one line, pairing quotes left to right). A whole token: not preceded or
  followed by a letter, digit, `_`, `.` or `-` (so `check` inside `check.sh` does not count; `spec.md` inside
  `KNOWLEDGE/spec.md` does). JSON in the fenced Result template counts through its double quotes.
- **Secondary (reported).** The member occurs as a JSON key literal `"member":`. Meaningful for key sets (dict-keys
  constants and constants whose name contains KEY or FIELD); reported for every member.
- **Also reported, not used:** whether the member occurs anywhere as a whole token, quoted or not.

## 3. Which packet text

The packet a model is first given at the stage on the main delivery path: right after the helper walk reaches the
stage, the CLI's `next`, then the full packet file it names (probe.py `Driver.packet`). No product files, knowledge
files or Until Loop runs are added before reading it. validate-existing is not reachable on this fixture (its checks
pass, so the script records it done and issues no packet); it is not measured. Other packets the stage can print (a
refusal's text, a deferred step-plan, the Improve child's packet) are not measured; a refusal's text in particular
often lists the allowed values, but only after the model has been refused.

## 4. The three cases

Each at the fix's first parent and at the fix, in its own temporary worktree, with the map from section 1 and each
constant's value read at that commit.

| Case | Stage | Relevant constant | Defect member(s) |
|---|---|---|---|
| 1 (#39), fix `658b5b237e5c37904f5cdc01b898dc1e3e13ac87` | release-plan | `shiploop_test_loop.SUITES` | every member (`focused`, `regression`, `check`): the defect is that the allowed values were not listed |
| 2 (#32), fix `ec2288f8f78569854a4764c135267087dd4f7492` | step-plan | `shiploop_test_loop.COMMAND_KEYS` | `host_dependent` |
| 3 (#6), fix `d72cb2128e84f1bc3a7d7027758c634cea9362e6` | test-spec | `shiploop_expectations.MOCK_KEYS` | every member (`simulates`, `plays`): the defect is the mock's shape |

- *Flagged at the parent*: the relevant constant is in the stage's kept map (rule M, after X1-X3) and at least one
  defect member is unnamed (primary).
- *Clean at the fix*: no defect member is unnamed (primary) at the fix. A case whose constant is not in the kept map
  counts as not flagged.
- Other members of the same constant that the check flags are reported but do not decide the case.

## 5. HEAD findings

Every (stage, constant, member) the check flags at HEAD under rule M after X1-X3, primary form, is listed and classed
by hand: **likely real gap** (the packet never tells the model about a key or value the gate checks, and the model
writes that field) or **justified exclusion** (with the reason: for example a value ShipLoop itself writes, an
internal record, a field the stage never writes). Nothing is fixed. M0 and the secondary form are reported beside it.

Exploratory, labelled so: an inverse check at HEAD, each top-level key of each printed Result template against the
gate's own registries (`_RESULT_KEYS`, and the owning stage in `HANDOFF_FIELDS`, `RECORDED_COMMANDS`, `_RECORD_FIELDS`).
Commit `4bc48df9414a151741b48087b752b9f91a521bdb`'s defect cannot be replayed by it: `git log -S skills_used` over
`skills/shiploop/scripts` finds no commit, so `skills_used` never appeared in any packet; the packet's prose asked
"whether each of the step's skills was used" and a model invented the key.

## 6. The map at HEAD
Kept under rule M after X1-X3 (decides). Members as at HEAD; "via" is the validator (B), helper (B) or skeleton line (A) that put it there.

| Stage | Constant | Members | via |
|---|---|---|---|
| test-strategy | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| test-strategy | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| test-strategy | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| test-strategy | `test_layers.BUILD_LAYERS` | component, unit | B validator test_layers:93:check_rows |
| test-strategy | `test_layers.LAYERS` | component, e2e, unit | B validator test_layers:80:canonical_rows |
| test-strategy | `test_layers.ROW_TEMPLATE` | code, harness, layer, reason, status | B validator test_layers:80:canonical_rows |
| test-strategy | `test_layers.STATUSES` | available, prerequisite, unverified | B validator test_layers:80:canonical_rows |
| test-strategy | `test_layers.TARGET_TEMPLATE` | base_state_route, keeps_state, target | B validator test_layers:109:canonical_targets |
| test-strategy | `test_layers.YES_NO` | no, yes | B validator test_layers:109:canonical_targets |
| plan | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| plan | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| plan | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| plan | `concerns.CONCERN_IDS` | accessibility, api, concurrency, config, messaging, migrate-after, migrate-before, observability, performance, platform-services, scale, security, setup-interception, state, switchover, ui | A handoff_gates:298:_check_submitted_concerns; B validator concerns:120:check_plan |
| plan | `navigator.WORK_ITEM_SLICES` | corrective, enrich, prerequisite, spine | B validator results:24:_normalise_work_items |
| step-plan | `expectations.EXISTING_STATES` | broken, works | B validator expectations:352:check_step_plan |
| step-plan | `expectations.KEYS` | check, from, id, paths, state, statement, steps | B validator expectations:218:normalise_expectations |
| step-plan | `expectations.NEW_STATES` | absent | B validator expectations:352:check_step_plan |
| step-plan | `expectations.SKILL_KEYS` | locator, name, stages, why | B helper expectations:256:normalise_skills |
| step-plan | `expectations.SKILL_STAGES` | document, implement, improve, test | B helper expectations:256:normalise_skills |
| step-plan | `expectations.STATES` | absent, broken, works | B validator expectations:218:normalise_expectations |
| step-plan | `test_layers.CONFIRMS` | executed, inspected, searched | B validator navigator:2268:_normalise_criteria |
| step-plan | `test_loop.COMMAND_KEYS` | command, criteria, host_dependent, ids, min_tests, minimum, regression, suite, target | B validator test_loop:201:normalise_commands |
| step-plan | `test_loop.SUITES` | check, focused, regression | B validator test_loop:201:normalise_commands |
| test-spec | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| test-spec | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| test-spec | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| test-spec | `expectations.CASE_PLACEHOLDERS` | criterion, green, id, oracle, red, requirement | B validator expectations:475:normalise_test_cases |
| test-spec | `expectations.MOCK_KEYS` | plays, simulates | B validator expectations:475:normalise_test_cases |
| test-spec | `expectations.TEST_CASE_KEYS` | criterion, green, id, oracle, red, requirement | B validator expectations:475:normalise_test_cases |
| implement | `test_loop.PASSING` | passed, passed-uncounted | B helper test_loop:1921:step_proof |
| test | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| test | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| test | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| document | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| document | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| document | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| document | `navigator.KNOWLEDGE_RECORD` | architecture, environment, spec | A results:850:_canonical_handoff |
| reflect-and-revise | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| reflect-and-revise | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| reflect-and-revise | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| reflect-and-revise | `navigator._SKILL_DECISIONS` | create, none, reuse, update | A results:532:_canonical_result; B validator navigator:4220:_check_skill_decision |
| system-test-author | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| system-test-author | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| system-test-author | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| system-test-author | `test_loop.COMMAND_KEYS` | command, criteria, host_dependent, ids, min_tests, minimum, regression, suite, target | B validator test_loop:201:normalise_commands |
| system-test-author | `test_loop.SUITES` | check, focused, regression | B validator test_loop:201:normalise_commands |
| system-test | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| system-test | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| system-test | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| system-test | `test_loop.PASSING` | passed, passed-uncounted | B helper test_loop:1689:verify |
| product-acceptance | `unverified.FIELDS` | due_stage, lower_layer_check, outcome, owner, reason, requirement, settle | B validator unverified:111:_check_entries |
| release-plan | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| release-plan | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| release-plan | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| release-plan | `test_loop.COMMAND_KEYS` | command, criteria, host_dependent, ids, min_tests, minimum, regression, suite, target | B validator test_loop:201:normalise_commands |
| release-plan | `test_loop.SUITES` | check, focused, regression | B validator test_loop:201:normalise_commands |
| release-verify | `assumptions.DISPOSITIONS` | evidenced, open, probed | B validator assumptions:95:canonical |
| release-verify | `assumptions._FIELDS` | evidenced, open, probed | B validator assumptions:95:canonical |
| release-verify | `assumptions._PLAN_OPEN` | due_item, reason, settle | B validator assumptions:95:canonical |
| release-verify | `test_loop.PASSING` | passed, passed-uncounted | B helper test_loop:1689:verify |
| handoff | `unverified.FIELDS` | due_stage, lower_layer_check, outcome, owner, reason, requirement, settle | B validator unverified:111:_check_entries |

Stages with no kept constant: intake, discovery, research, spec, prepare, release-check, release, operations. Not traced: validate-existing (not reachable on this fixture).

Excluded under rule M (each with its rule; stages where the map had it):

| Constant | Rule | Members | Stages |
|---|---|---|---|
| `assumptions.OPEN_ITEM_STAGES` | X2 every member is a stage name | document, reflect-and-revise, release-plan, release-verify, system-test, system-test-author, test, test-spec ... | test-strategy, plan, test-spec, test, document, reflect-and-revise, system-test-author, system-test, release-plan, release-verify |
| `assumptions.STAGES` | X2 every member is a stage name | document, plan, reflect-and-revise, release-plan, release-verify, system-test, system-test-author, test ... | test-strategy, plan, test-spec, test, document, reflect-and-revise, system-test-author, system-test, release-plan, release-verify |
| `concerns.OWNER_STAGES` | X2 every member is a stage name | document, operations, release-plan, step-plan, system-test-author, test | plan |
| `defaults.STAGES` | X1 at every traced stage | spec | every traced stage |
| `expectations._GIT_WRITES` | X3 shell words | add, am, apply, branch, checkout, cherry-pick, clean, clone ... | step-plan |
| `expectations._PACKAGE_WRITES` | X3 shell words | npm, pip, pip3, pnpm, yarn | step-plan |
| `expectations._SEPARATORS` | X3 shell words | !, &, &&, (, ), ;, |, || | step-plan |
| `expectations._WRITERS` | X3 shell words | chmod, chown, cp, dd, install, ln, mkdir, mv ... | step-plan |
| `follow_on.STAGES` | X1 at every traced stage | handoff | every traced stage |
| `item_scope.LEFT_OUT_STAGES` | X2 every member is a stage name | document, test | test-spec, implement, test |
| `item_scope._INLINE_CODE` | X3 shell words | --eval, -c, -e, -p | step-plan |
| `item_scope._SHELL_WORDS` | X3 shell words | &, &&, 2>&1, ;, <, >, >>, | ... | step-plan |
| `lint.GATE_STAGES` | X1 at every traced stage | document, implement, test | every traced stage |
| `loops.STAGES` | X1 at every traced stage | document, implement, plan, reflect-and-revise, step-plan, test, test-spec, validate-existing | every traced stage |
| `navigator.AFTER_BUILD` | X2 every member is a stage name | document, test | implement |
| `navigator.HANDOFF_FIELDS` | X1 at every traced stage | decisions, follows, knowledge, learned, learned_from, lessons, not_covered, test_cases | every traced stage |
| `navigator.RECORDED_COMMANDS` | X1 at every traced stage | consumer_checks, system_commands, test_commands | every traced stage |
| `navigator.STEP_NOTES` | X1 at every traced stage | decisions, learned | every traced stage |
| `navigator._RESULT_KEYS` | X1 at every traced stage | added_tests, assumptions, awaiting, check_na, choices, concerns, consumer_checks, consumer_checks_na ... | every traced stage |
| `primary.QUEUE_STAGES` | X1 at every traced stage | plan, reflect-and-revise | every traced stage |
| `prompts.INNER` | X2 every member is a stage name | document, implement, reflect-and-revise, step-plan, test, test-spec, validate-existing | test-spec, implement, test |
| `prompts.OUTER` | X2 every member is a stage name | handoff, operations, product-acceptance, release, release-check, release-plan, release-verify, system-test ... | test-spec, implement, test |
| `prompts.PRELUDE` | X2 every member is a stage name | discovery, intake, plan, prepare, research, spec, test-strategy | test-spec, implement, test |
| `test_loop.OUTER_SOURCES` | X2 every member is a stage name | release-verify, system-test | system-test, release-verify |
| `test_loop.RERUN_STAGES` | X2 every member is a stage name | document, release-verify, system-test | intake, discovery, research, spec, test-strategy, plan, prepare, step-plan, test-spec, implement, document, reflect-and-revise, system-test-author, system-test, product-acceptance, release-plan, release-check, release, release-verify, operations, handoff |
| `test_loop.STAGES` | X1 at every traced stage | test | every traced stage |
| `test_loop.STEP_PROOF_STAGES` | X1 at every traced stage | implement | every traced stage |
| `unverified.STAGES` | X1 at every traced stage | product-acceptance | every traced stage |

Rule M0 (sensitivity) keeps 82 (stage, constant) pairs against M's 61; constants only M0 keeps: knowledge_home.SECTIONS; only M keeps: expectations.CASE_PLACEHOLDERS, expectations.MOCK_KEYS, expectations.SKILL_KEYS, expectations.SKILL_STAGES, expectations.TEST_CASE_KEYS, navigator.WORK_ITEM_SLICES, unverified.FIELDS.

---

Final text written 2026-12-08 15:42 PST, before any packet was rendered (at HEAD, a parent or a fix). Anything changed after this
stamp is marked as such in README.md.
