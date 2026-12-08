# What ShipLoop asks about tests, what scripts enforce, and what earlier studies found, 2026-12-07
Report of a read-only survey agent (Opus), asked by the reviewing session on 2026-12-07. Kept whole. It read the canonical checkout's local `main` at 9ef9d7655d6702a0a30bd942fd34b6346044b8d4 (with another session's uncommitted edits in the tree) and the voyage folders under ~/e2e-runs; the journal marks which claims the reviewing session read again.

# ShipLoop test-case instructions: survey for the reviewer

Repo /Users/dadleet/src/skill-craft, local main at 9ef9d7655d6702a0a30bd942fd34b6346044b8d4. This was a read-only survey: nothing in the repo was changed and no tests or models were run. The brief asked for a copy at /private/tmp/claude-501/s/574173668006/scratchpad/agentH2/report.md, but the harness refused that write ("Subagents should return findings as text"), so this message is the only copy.

## Lead

1. **Levels.** The levels are unit, component and e2e (`test_layers`), plus a system-test catalog (SYS-). A script enforces a unit or component row for every piece of authored code (`shiploop_test_layers.check_rows`). `test_layers` has no "integration" or "contract" value.
2. **Doubles.** The test-spec stage asks for a `mock` field {simulates, plays} (item 6). A script checks only its shape; the field is optional and nothing gates on it (3c904e64c). It was found in 0 rows across 63 results. Code-craft rule 14 also says "Inject the clock, randomness and I/O."
3. **Error and boundary cases.** These are prose only.
   - Test-spec item 5: "positive, failure and boundary… `limit - 1`, `limit`, `limit + 1`".
   - Test-stage item 3: "a valid, a boundary and an invalid case".
   - No script counts these cases. SDLC Round 4's recommendation 5 (a script check at test-spec) was never built.
4. **Organisation.** Most of it is advice: `describe('<ID> ...')`, a baseline fixture with override builders, and where each test belongs. Scripts enforce two things: each ID must appear in a test's printed name (ID_WORD_RULE), and the focused, regression and check commands must exist.
5. **Client code.** The ShipLoop mutation gate never mutates client JS written inside template literals (`_mask`). The open learning record LR-20261203-4ec86e covers this.
6. **What scripts enforce:**
   - tests ran, and more than zero;
   - each new test fails on the item's base (RED);
   - the test count does not fall below its floor;
   - the planned case IDs match the focused-command IDs;
   - every criterion is in some command;
   - unit or component rows exist;
   - a primary outcome left unverified has a lower-layer check that ran and passed;
   - the mutation check: 8 sampled mutants, refused if none is killed or if a survivor has no disposition.
7. **Three findings not to contradict:**
   - (a) E7 and E7-F (docs/shiploop-test-stage-prompt-design-2026-10-30.md): more prose, diff context and mutation-operator hints did not raise the kill rate. Arm T, which samples mutants at limits and guards (D6), scored 1.00 against 0.60, but the owner said "Yes, skip D6".
   - (b) The coverage ledger (§10): of 331 requirements, 0 had untested behaviour with no recorded reason. Its conclusion: "No end-of-run re-anchoring step or ledger gate is warranted."
   - (c) S7 (3edc2abee): the nearest-wrong-rule clause gained +13.5 points against a +15 bar, so it was not adopted. SDLC Round 4 adds: "Do not move test writing before the code."

## Q1. Instructions by topic

Paths are relative to skills/shiploop/. "Guide" means the text reaches the model only as a file path listed in STAGE_REFERENCES (scripts/shiploop_prompts.py). Force: (a) script-enforced, (b) a field no script verifies, (c) advice.

| Topic | Where | Quote | Force |
|---|---|---|---|
| Levels | test-strategy items 1 and 4 | "its layers (unit, component, e2e, as in `test_layers`)"; "All authored code (including UI/client modules, not e2e alone) has a unit or component row" | a (test_layers.check_rows) |
| Levels | test-spec item 5 | "Never close a user-, API-, or CLI-facing requirement solely with direct internal helper/service unit tests" | c |
| Levels | product-acceptance | "not satisfied solely by backend unit tests"; `unverified` needs `lower_layer_check` | a for the primary outcome (shiploop_primary.py), c otherwise |
| Levels | system-test-author item 2 | "real integration (including cross-item producer-to-consumer seams), consumer, runtime, security, accessibility…" | c |
| Doubles | test-spec item 6 | "names the mock it runs against in `mock`: `simulates`… and `plays`" | b (shape only, optional) |
| Doubles | test item 1 | "Mocks first… The mock's own header states what it stands in for and what it plays" | c |
| Doubles | guide testing-and-documentation.md#layers-and-real-boundaries | "fidelity limit, and the retained real-boundary check"; "not proof of a required real dependency" | c (guide) |
| Doubles | system-test | "Substitute no planned case or local mock for a required system observation" | c |
| Error and boundary | test-spec item 5 | "(valid, boundary/edge, invalid)… (`limit - 1`, `limit`, `limit + 1`)… one rejection case per constraint" | c |
| Error and boundary | step-plan item 3 | "A new or changed public entry point: a criterion that it checks its arguments, executed by its rejection tests" | b (the criterion must exist; its content is not checked) |
| Error and boundary | test item 3 | "a valid, a boundary and an invalid case. Test a new error path or debug output, on and off" | c |
| Error and boundary | guide behavioral-requirements.md | failure families: invalid input, boundary/empty, duplicate/idempotent, timeout/retry, partial failure, concurrency, lifecycle | c (guide) |
| Organisation | test-spec item 2 | a row per case: layer, surface, due phase, setup and fixture, action, teardown, command row, registering suite, smoke membership | b (`test_cases`: the IDs are script-checked, the content is not) |
| Organisation | test-spec item 5; test item 1 | "`describe('<ID> ...')` using an immutable baseline fixture + small override builders"; "Decide where each new test belongs" | c |
| Organisation | step-plan item 5 | focused, regression and check commands; "Every criterion is named in some command's `criteria`" | a (criteria_without_ids, check_test_cases) |
| Organisation | ID_WORD_RULE | "a test titled `TC-4a` does not show `TC-4`" | a (ids-missing in the candidate run) |
| Determinism and hygiene | test-spec item 6 | "Isolate each test: no shared mutable state, each with its failure cleanup" | c |
| Determinism and hygiene | guide repeatable-test-suites.md | "Do not make test order a prerequisite"; "bind only OS-assigned ephemeral ports (port `0`) on loopback"; deterministic seeds | c (guide) |
| Determinism and hygiene | implement, CODE_CRAFT rule 14 | "Inject the clock, randomness and I/O" | c |
| Determinism and hygiene | test item 4 | "Never weaken, delete or skip a test to get green" | partly a (the count floor) |
| UI | test-strategy item 4; test-spec item 2 | "every UI package selects an automated local rendered/DOM component harness"; "in both themes and at both widths" | a for the row's existence (test_layers), c for its content |
| UI | guide references/platforms/ui.md | "Check light and dark themes, visible focus indicators, keyboard navigation, WCAG AA contrast, and `prefers-reduced-motion`" | c (guide) |
| Non-functional | test-strategy item 3 | "Map each applicable non-functional criterion to a check… Missing evidence or access is not N/A" | c |
| Non-functional | guide testing-and-documentation.md | security and fuzzing: "Record `required` or a concrete `not-applicable` reason" | c (guide) |
| Discriminating cases | test-spec item 3 | "Oracle from the requirement's text, never the code… Pair each absence assertion with a presence or count assertion"; RED on the base | a for RED (`_judge_base`), c for the oracle |
| Discriminating cases | step-plan item 3 | "Where a criterion names an exact value, a count or a prefix match proves nothing" | c |
| Discriminating cases | test item 6 (mutation) | "ShipLoop's mutation check samples changed product files" | a (shiploop_mutation.py) |
| Discriminating cases | _REVIEW_FOCUS_ITEMS | "a weaker stand-in would pass: a hardcoded value, a missing assertion, a title-only test" | c (review) |

**Topics with no instruction found:**
- Checking that a double still matches the real dependency (a contract test or verified fake). I searched skills/shiploop with `grep -rniE 'contract test|verified fake|double'`; the only hits are house-style naming and the guide's "fidelity limit".
- How to test performance or load. Test-strategy item 3 only maps each requirement to a check.
- Timeouts and sleeps in unit tests. Only the UI and browser text covers them.
- Property tests. They appear only in platforms/python.md, and the gates proposal deferred them (#13).
- An "integration" value in `test_layers`.

## Q2. Script checks

| Check | Commit | Key learning |
|---|---|---|
| Tests ran, with count and IDs (shiploop_test_counts.py: no-tests, too-few-tests, ids-missing) | bb6d42a3c (09-26) | Battleship's `npm test -- -t <filter>` "exited 0 after matching no test name… counted it green". A plain TAP stream is read since 92b55c803 (11-15). |
| Base run must be RED (`_judge_base`: red, counted, passes-on-base, unread, not-run) | bb6d42a3c; d73880438 (10-10) | "baseline's result was read by no gate" |
| Count floor = max(base count, highest prior run) − retired tests; floors add up across steps | b55909179 (10-29) | — |
| Mutation check: 8 sampled mutants; operators are comparison, boolean, ±, and n→n+1 (no rel-bound, no logic-flip) | 2403ee29d (10-10) | Paired Checkers runs with tests written after the build: 0.86 against 0.66. Owner: "not just run empty tests". |
| Every surviving mutant needs a disposition | 3f8a0a7b1 (10-25) | Run 5b kept 2 of 8 survivors; run 3's `src >= 0` survived. |
| Mutation scope: skip test scripts, CSS and manifests; scan markup `<script>` bodies | 7f7dcbfc7 (11-25), 12da98278 (12-02), a11571fcc (11-25) | Run-01 mutated test classes and .css files. |
| test_layers rows, a base route for stateful targets, `confirm` executed | 52789f8f0 (10-24) | "the model left through an exit each text allowed" |
| check_test_cases: case IDs equal focused IDs both ways | e82afbbef (10-11); coverage notice 77b848c8 | The coverage notice warns but does not refuse. |
| criteria_without_ids | b8d320335 (11-01) | 50 of 178 step plans came back; a replay refused 24 of 175. |
| Primary outcome needs a lower-layer check; later moved into the plan as `check_queue` | f9d1f4cf7 (10-24), fdec0f6ed (10-29) | Chess run 4 accepted the main outcome "on source words". The interim rule TS1 refused 5 of 8 runs at end of run and was retired. |
| Skip stages for items with nothing to test | 5573a0246 (09-26) | The Battleship run walked 8 stages for such items. |
| host_dependent drift | 7ca88df48; ec2288f8f (12-02) | checkers-c2 cost a 214 s, 20-turn send-back. |

## Q3. Earlier studies

- **Test-stage design study (2026-10-30).**
  - 40 of 57 surviving mutants were rel-bound or logic-flip changes on limits and guards the code introduced.
  - Arms P, C, M and D: none adopted (tickets arm A: 0.454, sd 0.27).
  - E7-F: arm C gave 1.42 tests per ID against 1.04 (p 0.03), with no kill gain.
  - Arm T (targeted limit and guard sampling) scored 1.00 against 0.60 (p 0.0001); the owner chose to skip it.
  - §6e rejects anti-tampering prose, a test-smell checklist, and gating property tests.
- **Coverage ledger** (docs/experiments/coverage-ledger-20261031/). Of 331 requirements: 231 covered by a case, 29 by a criterion, 9 by a system command, 2 unverified, 60 by nothing. None of the 60 lacked a recorded reason.
  - A gate keyed on case IDs would have wrongly flagged 25% of rows.
  - Left open: `passed_cases` reads only the case route, and "R-1 through R-4" is read as R-1 and R-4 only.
- **Template review (227f6ce0d).** 74 of 448 stated conditions (16.5%) had no test pinning them; nothing was adopted.
  - The mock sentence reached 63 results and "no row uses it".
  - Side test S3 (narrow the mock item) was never run.
  - The packets are near their size bounds: step-plan at 19,888 of 20,000, test at 18,820.
- **S7 (3edc2abee).** Kill rate 43.2% against 56.8% (p 0.0039), short of the +15 bar.
  - Gains: boundary +17, error +17.6. Core-outcome survivors did not move. Grok fell 8.3 points.
  - Replication was left open. The evidence sits outside the repo, in ~/e2e-runs-s7/.
- **SDLC Round 4** (docs/shiploop-sdlc-structure-journal.md).
  - F18: a step's own tests fail in 5% of steps.
  - F19: about 4 steps in 10 are refused once because a seeded fault survives, mostly "a number in the code that no test pins".
  - F23: no stage after implement changed a hidden verdict across 84 runs.
  - Tests-first is rejected. Recommendation 5 (a boundary-case script check at test-spec) remains open and unbuilt.
- **Gates proposal (2026-10-30).** #4, acceptance tests before the build, was dropped. #13, property-based cases, was deferred.
- **docs/type1-fast-models-sdlc-journal-2026-10-24.md: not found.** `git log --all` on that path returned nothing.

**Test-related prompt commits since 10-15.** A subject grep finds 62. These grew the test instructions without an outcome measurement:
- 268aa91eb (11-24): the product diff and architecture.md added to the test packet, a two-beat test flow, `describe` grouping. It reports only hermetic test counts.
- 1f646d0ac (11-28): the "solely with" unit-test rule, N >= 2 coverage, the UI component harness.
- 269fea624 (11-29): the immutable baseline fixture.
- f7f7bf202 (11-28): setup-error negative cases.
- dd667f9c7 (11-24): automatic sub-cases.
- e69c9144e (11-23): its uptake "remains unmeasured".
- 7e98329a7 (12-02): "remains to be measured".

These commits did report a measurement:
- c76796852 reverted A2b (0 of 12 against 1 of 12).
- e47c8d329 counted 30 send-backs.
- 090c8c881: implement-stage reviews found something in 11 of 40.

## Q4. How the E2E grades tests

- **quality.py** (operator js-2 since ba3a9ba95, 12-04).
  - It applies six JS operators to every site, with no sampling. A hung run counts as killed.
  - ratio = killed / (killed + survived), plus `loaded_ratio`.
  - Inline HTML `<script>` is not mutated; it is reported as `uncovered`.
  - Check scripts such as scripts/browser-check.js are counted as product source (LR-20261203-7e4d11, still open).
  - js-1 and js-2 scores cannot be compared.
- **Acceptance.** Checkers has checkers_accept: 6 checks calibrated against reference_checkers.py. Battleship has no acceptance block, only 4 run checks.
- **review.py Quality lens.** It is model-judged: "were checks discriminating, negative cases meaningful and actual target behaviour verified?"
- **SPEC.md.** S-9: "A check that ran nothing is not a pass". Delivered quality is "recorded, never judged"; SPEC notes 8 of 17 hand-made mutants survived.
- **Learning records about tests.**
  - Still open: 7e4d11 (check scripts counted as source) and 4ec86e (client JS in template literals never mutated: lib/page.js 448 lines, src/page.js 692 lines).
  - Admitted: e9ad5a (fixed-port probe), 7ddde4, dd0270, 5afc4f, fffe3d, 33e6fa.

## Q5. Runs since 11-15

The repo's baselines.jsonl has no runs after 11-04, so all of these come from the sail voyages. Every one ran Antigravity gemini-pro with effort null, on ShipLoop 2.27.3 or 2.27.4. All passed 4 of 4 run checks.

| Date | Case | Mutation ratio (operator) | Killed / survived | Ratio without check scripts, and notes |
|---|---|---|---|---|
| 12-02 | battleship c1 | none (its tests bind fixed port 3000, so not run) | — | — |
| 12-02 | battleship c2 | 0.5189 (js-1) | 96 / 89 | about 0.711 |
| 12-02 | battleship c3 | 0.6331 (js-1) | 88 / 51 | about 0.786 |
| 12-06 | battleship c1 | 0.8413 (js-2) | 53 / 10 | 0.841; 235 inline script lines unmutated |
| 12-07 | battleship c2 | 0.5058 (js-2) | 87 / 85 | about 0.605 |
| 12-07 | battleship c3 | 0.5036 (js-2) | 69 / 68 | loaded_ratio 0.8313 |
| 12-02 | checkers c1 | 0.75 (js-1) | 87 / 29 | 608 s ceiling hit; acceptance 6/6 |
| 12-02 | checkers c2 | 0.7462 (js-1) | 97 / 33 | about 0.898; acceptance 6/6 |
| 12-02 | checkers c3 | 0.7102 (js-1) | 125 / 51 | about 0.786; acceptance 6/6 (the 12-03 row is a regrade, not a new run) |

- **Battleship, 5 runs:** median 0.5189, range 0.5036–0.8413. Without check scripts: median about 0.786, range 0.605–0.841.
- **Checkers, 3 runs:** median 0.7462, range 0.7102–0.75. Without check scripts: range 0.75–0.898. Acceptance was 6/6 in all three.

## Surprises

1. The test duty grew from 680 to 1,128 words after E7 with no outcome measurement. 268aa91eb added the diff context and grouping that E7's arm C had already shown do not raise kills.
2. /Users/dadleet/src/skill-craft/skills/shiploop/references/repeatable-test-suites.md is stale. It says the check refuses "only when mutants ran and none was killed", but the code also refuses survivors with no disposition.
3. Both measures miss the same UI code: the ShipLoop gate never mutates client JS in template literals, and the E2E scorer never mutates inline HTML scripts.
4. The E2E ratios count the builder's own check scripts as source, at 0 kills each. That lowers battleship scores by up to about 0.19.
5. Every Q5 run used one Antigravity model at effort null, so these numbers say nothing about Claude or Codex as builders.
6. A parallel study answering this same owner question exists only on branch sail-review-111336, not on main.
   - Commit 197dc72a5 (12-07) registers 10 planted defects × 4 builds; it has no result yet. In its baseline, 3 of the 4 builds keep their browser or system script outside the default test command.
   - It builds on c7d8eb289, also not on main: its specs promise contrast, themes and an error state that no check observes.
