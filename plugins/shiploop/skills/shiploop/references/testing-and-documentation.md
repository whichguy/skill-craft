# Testing and documentation contract

Read only the section named by the current packet. These are stack-neutral host
requirements within existing stages, not new CLI fields or semantic guarantees.
Reuse repository conventions and available tools; do not install a framework or
create a service just to satisfy a test-category label.

Before product execution, use the current packet's planning checks. The
`test-strategy`, `plan`, `step-plan` and `test-spec` producers plan the checks,
and in a `planning_review: stage` run each is followed by its Improve review. Under `none` no
Improve review follows them: ShipLoop's checks at `complete` are the gate, and the `test` stage's
base run (no new test ID may pass on the item's base) comes after `implement`. Planning checks do not certify future
product test results. Product acceptance remains blocked until its real
implementation checks run. Research evidence does not prove that a live
environment stayed unchanged; see
[Research evidence and freshness](research-loop.md#evidence-and-freshness).

For affected interactions, follow the shared
[review and evidence guidance](behavioral-requirements.md#review-evidence-and-reuse).
Separate event receipt, durable acceptance, processing/state effects and the
required consumer outcome. Plan independent expected recovery outcomes for
applicable crash/retry and stale-session boundaries. For UI work, test actual
rendered behavior, accessibility and meaningful async cues, including reduced
motion and interruption where applicable; a screenshot cannot establish timing
or reconciliation. Planning reviews proposed checks; later execution records
actual results and unresolved gaps. These checks use the existing stage and
Improve handoff, not a new campaign.

When correctness depends on ordering or interruption, control the operation's
release or retain a trace showing the required intermediate states in order.
Preserve intermediate observable conditions (for example, "while X is in
progress, Y holds or waits until Z") directly in specs and tests instead of
collapsing them to final-state ordering.
An arbitrary delay followed by an eventual-state assertion does not prove that
the intended interleaving occurred. Bound waits and release any held work during
teardown, including when an assertion fails.

## Local and outer-test boundary

An item's checks prove only that item's candidate. The run's global system-test
catalog, its authoring and pre-deployment execution, final release checks and
post-deployment observation belong to `system-test-author`, `system-test`,
`product-acceptance`, `release-check` and `release-verify`. Plan global cases
before delivery sequencing; author and improve their fixtures in their owned
work; execute them against the assembled or deployed target only when their
prerequisites and authorization exist. A local mock or simulator cannot
substitute for a required real boundary, and an unobserved future deployment is
not test evidence.

Likewise, a prerequisite repo-local skill is an earlier work item with its own
validation before a consumer relies on it. A reusable procedure discovered
during product work is decided at `reflect-and-revise` (its skill decision). That
decision never authorizes global installation or lets a late skill edit bypass final product
or outer test evidence.

## Stage readiness and completion

Apply only the current stage's row below. **Definition of Ready**
means its required inputs, authority and prerequisites are available. **Definition
of Done** means its scoped output and due evidence exist. These are host duties
inside the existing graph, not new result fields or mechanical semantic gates.
Use existing requirement sections, case records and result/evidence locators;
do not copy this table into every work item or create a second acceptance ledger.

| Existing stages | Ready inputs | Done for this activity |
| --- | --- | --- |
| intake, discovery, research | Request, applicable sources and scoped investigation | Consumer intent, baseline observations, constraints and material unknowns retained; an investigated failure is not product readiness |
| spec | Reconciled sources and decision basis | Independently verifiable clauses and required surfaces defined; unresolved criteria remain prerequisites |
| test-strategy, plan | Defined criteria and initial baseline | Cases/verification methods allocated by surface, target, owner and due phase; prerequisites ordered before consumers |
| prepare, step-plan | Authorized preparation or selected item with supplier evidence | Actual prerequisites and bounded item Ready/Done criteria revalidated; relevant clause/case locators retained |
| test-spec | Assigned clauses and accepted strategy | Inputs, independent expected observations, required surfaces, fixtures and execution phases specified |
| validate-existing | Step plan's expectations and the unchanged checkout | Each works, absent or broken expectation observed by its check; a known small fix to a broken works expectation committed separately; missing coverage/setup failure is not a passing product check |
| implement | Ready item, independent expectations and edit authority | Scoped candidate supplied one reviewed step at a time; accepted criteria are preserved |
| test, system-test-author | Independent cases, the current candidate and permitted test scope | Executable checks bound to clauses; at `test` each new test fails on the item's base (unless `red_na` names it) and every recorded command passes on the candidate at its floor; removed or narrowed cases are declared with an independent basis (`retired_tests`); required coverage cannot disappear |
| document | Current artifacts and relevant documentation criteria | Documentation recorded from observed behaviour, or the stage recorded not applicable on proof; it does not substitute for product verification; due clauses reconciled to current observations; invalidated checks rerun and later-phase cases explicitly retained |
| system-test | Candidate at the assigned boundary and cases due there | Due clauses reconciled to current observations; invalidated checks rerun and later-phase cases explicitly retained |
| reflect-and-revise | Verified, committed item and next-consumer requirements | Remaining obligations retained with owner, phase and locators; the skill decision recorded; the item commit is not deployment |
| product-acceptance | Original outcome and whole-product evidence | All due criteria may establish pre-release readiness; distinguish corrective or blocked work from release-only behaviors that remain pending and are not yet observed |
| release-plan, release-check | Current candidate, authority and pending delivery cases | Release route and readiness established with post-release checks and recovery; no implied external operation |
| release | Current authorized operation and target | Actual effect and candidate/target identity recorded separately from behavior |
| release-verify | Actual release and applicable consumer prerequisites | Required post-release consumer observations recorded or left incomplete |
| operations, handoff | Current results and applicable operational/return duties | Due evidence reconciled, remaining limits retained, applicable consumer entry identified, current workspace return taken from its verified receipt |

Completion is phase-specific. A post-release case that is **not yet due** stays
pending through pre-release acceptance; that alone does not block reaching the
release that supplies its prerequisite. A required case already due but failed,
blocked or not run prevents declaring that boundary complete. Retain corrective
work through the existing blocked and add-work routes. Do not postpone an
already-due check simply to advance. A required case that only a person can run,
where the discovery and test-strategy records show this host has no route to it,
is not such a check: it is an open item owned by that person and due at handoff
(or the stage whose external effect it gates), reported unverified, and it does
not prevent declaring the boundary complete. For an enabled delivery contract,
preserve its fixed obligation phases and correction rules; this guidance does not
move them.

## How ShipLoop runs the recorded commands

The card's [test loop](test-loop.md#test-loop) says what ShipLoop runs at `test`
and each step's `document`. This section holds the detailed rules: how a run is read, the
floors and their known limits, stages recorded as not applicable, the outer
reruns and runs that reached no verdict.

### Reading a run

A command passes only when it exits 0 **and ran tests**. ShipLoop reads the
runner's summary (Jest, Vitest, pytest, unittest, Mocha, cargo, go, dotnet, `node --test` with the spec or tap
reporter, not dot or junit), or, when no summary matches, a plain TAP stream: one `1..N` plan, before the test points
or after them, and exactly N top-level points numbered 1..N in order, where a point marked `# SKIP` or `# TODO` did
not run (a stream with numberless or out-of-order points, an indented point or plan, or a `Bail out!` is not read). It
refuses a run of zero tests (`no-tests`), fewer than `min_tests`
(`too-few-tests`), or one whose output does not show each listed ID on a line
that is not a skip line, a skip being the runner's own marker and never a word in a test title (`ids-missing`). An ID counts only as its own
word in a test's printed name: `TC-4a` does not show `TC-4`. When a missing ID is printed at the start of a longer token that continues it with a
new kind of character (`TC-4a`, `TC-4_a`; not `TC-40`, which is another ID, nor a longer token that is itself a listed ID and so shows that ID), the refusal says so and quotes the line (`ids_inside` in the record);
an ID that no line holds that way keeps the select-and-print remedy. A focused command whose count ShipLoop
cannot read passes only with `ids` that all appear; a regression command without
`ids` or `min_tests` may pass uncounted.

### What each step runs

On the inline route each step's `test` stage runs only what the step owes, in
three tiers (owner, 2026-10-28: "we don't do exhaustive regressions on every
iteration"):

- **The new code in detail:** the step's own test-spec cases, through the
  focused commands that list them, unit and mock tests first. A case is due at
  the last step whose `criteria` list its criterion (the plan's last step when
  none does), and only the cases due at this step must fail on its base (RED).
- **The earlier steps' cases:** a focused command runs from the first step one of
  its IDs is due at, narrowed to the IDs due by then, so every earlier case must
  still pass.
- **A minimum regression:** the regression command marked `"minimum": true`, a
  fast suite that shows nothing basic broke, at every step.

The full regression (every unmarked regression command), and a check whose
criteria a later step serves, run at the item's last step only. A plan of two or
more steps marks a minimum command or gives `minimum_na`, and a step before the
last that owes nothing runs no command. The test packet names the full
regression it leaves to the last step and asks where each new test belongs: a
new suite (a recorded command must run it), the minimum suite or the full
suites. MCP servers and skills may supplement executable tests for extra
observation beside the unit and mock tests, but any repeatable check belongs in
a committed, executable test script executed by a recorded test command rather
than left as a prompt-driven tool call. The step's `document` and its review rerun what its test
stage ran; the ask-agent route's one test stage runs every recorded command.

### Floors and their known limits

Floors add up across an inline item's steps. A step's test stage may not run fewer tests than an earlier step's accepted
run of the same command plus the IDs newly due at this step that the command lists, so a step cannot replace an earlier
step's unnamed tests (sub-cases, entry-point cases, a review's tests) with its own and keep the count. A new ID in
`red_na` passes on the step's base, so its test may already be in the earlier count, and it is not added. A command
whose IDs a step narrows is held to its `min_tests` only from the step at which all of them are due.

A test the step's `document` stage or its review adds after the test stage is registered in the result's
`added_tests: [{"id": "<the start of its printed title, for example TC-3 (a)>", "command": "<a recorded focused or
regression command>"}]` (the review lists it in its final result). From then on every run of that command must show it:
the review's import, the document rerun, and each later step's test stage, document and review. A registered test is
never a new ID, so it is never held to RED. A test no recorded command runs needs a send-back, so the step plan records
its command.

`min_tests` is the step plan's first guess, so ShipLoop also holds each command to what it has already accepted. After the
`test` stage, each step's `document` rerun may not run fewer tests than the most any run of the same command that ShipLoop accepted for the item ran
since the item's latest step plan (`too-few-tests`, with the earlier number as `accepted_ran` in the record). A test that must go
because the plan changed is a plan change: report `send-back` with the reason, and the redone step plan starts the count again.
Every inner stage's `send-back` needs its stopped Until Loop receipt; `test` also accepts `send-back` when its latest attempt could
not run.

At `release-verify`, where the consumer checks run in a clean copy of the returned result, ShipLoop also runs each
regression command of the last work item whose step plan records one that runs on the checkout, where no check already is
that command (the same text), after the checks (the packet and a refusal mark each as added by ShipLoop). The model writes
the consumer checks, and a check written to run less than the suite (a subset of the test files, the suite behind a setting
that makes tests skip themselves) must not stand in for it. The added command must pass there, judged as the step plan
recorded it (its exit code, and the test IDs or minimum the step plan gave it).

A command that fails there has two exits, by what is wrong. `send-back` reruns `release-plan` when the release plan is
wrong: a step that must run first (an install or a build that brings an ignored or unmanaged file) is not recorded, or a
check removes what a later command needs. `add-work` queues a corrective work item when the delivery must change: a test
carries what it needs instead of reading the repository's history, or an excluded path is kept by the return plan. It is the
last item's commands, not every item's: an earlier item's command can name what a later item moved, and the corrective item
is the last one, so its step plan records what is added next (the replacement, where the command itself must change).

Limits of this rule. No test count is compared: a suite that passes in the clean copy while some of its tests skip
themselves there (for want of the repository's history, say) is accepted. A count was built three ways and dropped by the
owner on 2026-11-21: read from the run's earlier records it refused a sound delivery whose tree had changed since; no
version caught a fault the exit code missed. Nothing is added for a regression command that tests a hosted runtime (one that
reaches such a runtime through a wrapper no platform card lists is added like any other), for a run whose `release-plan`
recorded no consumer check, or where the checks run in the work area or in place. A later item that records a narrower
regression command leaves an earlier item's suite out. A check that is the regression command keeps the row `release-plan`
recorded for it, so the step plan's test IDs and minimum are not carried over to it.

Known limits: the outer `system-test` and the end-of-work review
rerun commands another stage recorded and have no `send-back` to lower a floor, so they are not held to one; a run whose count
ShipLoop cannot read (a focused command whose `ids` all show, in a reporter it does not recognise) passes with no floor to hold it
to; a command whose test count varies by design (generated cases, a last-failed or changed-only selection, a host-dependent skip)
needs a fixed count to be held to a floor; and the base run sees only tracked files and the dependency directories it links in
(those the platform cards list under Dependency directories), and a command that names the checkout by an absolute path runs
there, not on the base.
A focused `test_commands` row (at `step-plan`) or `system_commands` row (at `system-test-author`) marked
`"host_dependent": true` (its cases need a host tool: a browser, a device, an account, a service) is checked for
default-suite drift because the project's default suite must pass without that host tool. At `test` and inner reruns
(`document`, step review, end-of-work review), ShipLoop inspects the already-executed local regression commands and
refuses in place when any marked `id` is shown, run or failed, in their output (no extra command runs, and a drifted
run does not raise the test-count floor). At `system-test`, ShipLoop also runs the accepted local regression commands
and refuses when any marked `id` appears in their output. A regression command that tests a hosted runtime (a platform
card lists it under Remote tests, or its `target` keeps state between runs) is neither run nor read for this: that
runtime is the project's own default, so the mark on its cases stays and is not drift.

### Stages not applicable to an item

When the accepted step plan records no
test command (`test_commands_na`) and every declared path is documentation,
configuration or navigation metadata in the package catalog
(`references/path-classes.json`; a path no rule matches counts as code), ShipLoop
records `test` as not applicable to that item instead of issuing it: it keeps a
history row and a result file. `implement`'s `done` is then refused if the item's
real diff touches code or any path outside `paths`, so the step plan is revised
and the stage runs. `document` is recorded as not applicable when the item's
real diff since its base touches no code or test path (or no file). Anything
short of that proof issues the stage.

### Reruns after the test stage

`document` is followed by `step-plan` when a non-final step reports `done` with `replan_remaining`,
or otherwise advances to the next step (`implement`) or `reflect-and-revise`.
`document` reruns what its own edits could affect (nothing after no edit, the check commands of its step after
a documentation-only edit, or every command the step's `test` stage ran after a
code or test edit, including tests registered by `added_tests` at `test` or `document`) and refuses unless each passes;
a refused rerun opens `send-back`. The outer `system-test` and
`release-verify` rerun their own recorded commands unconditionally, from
`system-test-author` and `release-plan`, without direct product-code edits (product
defects route to `add-work`; wrong or uncountable recorded commands route to `send-back`).
There is no test loop at those stages; the packet lists the commands. At
`release-verify` of an isolated run the commands run in a clean copy of the result
the workspace return delivered (made fresh from the return receipt into
`consumer-check` under the workspace root, never in your checkout); with no
completed return yet they run in the work area, and the test record (`observed`)
and the handoff say so.

### Runs that reached no verdict

A command that times out or cannot start reached no verdict about the product.
It still refuses the stage, because nothing is accepted on unrun tests, but the
attempt is recorded `could-not-run` and does not count as a refused run. A
timeout is not a diagnosis: it can mean a deadlock, a broken test, a suite too
slow for the per-command timeout, or an external dependency. The routes out
are explicit: a hang in this item's own code, test or fixture is yours to fix
here and is not a blocker; if the recorded command is itself wrong or too slow
to finish within its per-command timeout, report the stage's remedy instead of retrying it, and
ShipLoop accepts it on its own record of the attempt without a new loop packet;
report `blocked` only for what the user, an access grant or an outside
dependency must supply.

### Recover output after an interruption

On POSIX, default command runners try to save interrupted output when a command
inherits stdin or receives an explicit empty input. An empty-file formatter call
can qualify. Commands sent non-empty input on stdin keep the existing input,
timeout output, and abort cleanup behavior; they produce no recovery artifact.
An absent artifact can therefore be intentional.

Look in the original run's `command-recovery/<attempt>/` for separate raw
`stdout` and `stderr` files (mode 0600 in a fresh mode 0700 directory). A final
`metadata.json` identifies the action and operation and records byte counts and
EOF for each stream. If an attempt directory has no metadata, publication did
not finish. Even a complete publication contains only the captured prefixes;
a child may have written bytes ShipLoop never read.

ShipLoop stops reading and writing the pipes on abort. A keyboard interrupt
during pipe capture retains Python's first-interrupt teardown grace: the child
can exit during a wait of up to 0.25 seconds, within any existing command
deadline. ShipLoop tries to stop the private process group only when the
original child still establishes ownership.
Escaped processes, already exited or reaped leaders, and nonstandard child
reapers are outside that cleanup guarantee. ShipLoop resolves the original run
directory before running the command; publication follows no symlinks in that
resolved path or below it. Publication is synchronous and best effort. It
requires a writable destination, and storage delays have no guaranteed bound.
The original exception still propagates and the pending action and check records
keep their usual behavior. The files may contain secrets: ShipLoop does not
print, import into prompts, upload, or automatically delete them. File modes do
not hide them from other processes running as the same user.

### Release entry and release-check

A done `release-plan` records `consumer_entry`: how a person reaches the result
and the repository files that create that entry. ShipLoop refuses the release plan
without one or when those files do not exist, so a component with no navigation
entry is caught before release rather than at `release-verify`. `release-check`
runs the dry-run deploy and each post-release confirm command once. Record actual
target state, requested and observed candidate identities and remaining delta in
`summary`, with output in `evidence_refs`: absent, requested candidate present,
or different revision are legitimate observations. Failed, unreadable or
inconclusive observation is indeterminate, never absence. Qualify what each check
claims with independent positive and negative controls through an existing
authorized isolated route; an identity check must reject a different revision.
Presence or behavior checks may pass on several revisions and establish no identity
themselves. A single current-target observation does not prove discrimination;
unavailable controls leave discrimination unverified and waive no required check.
Never mutate or delete the target to manufacture absence or infer a grant or setup workaround.
At release, execute each still-required authorized operation once, citing current
evidence for satisfied effects; an already-present artifact leaves remaining access,
visibility, publication and promotion obligations due.

## Test cases

Use the selected [maintained product requirements](project-knowledge.md#maintained-product-requirements),
not only the current change's spec. Follow the
[reference handoff map](project-knowledge.md#reference-handoffs-and-destinations)
to retain the requirement section, test path/selector and actual result location
as distinct locators; planned cases and source inspection are not passing evidence.

### Executable test scripts, not prompts

Every repeatable test belongs in a committed, deterministic, executable test
script or test file run by the repository's test runner or a repo-native script
command—without an LLM or interactive MCP session in the loop.

- Put deterministic setup, fixtures, actions, and assertions in test code or
  scripts, never in prompt instructions telling an agent to manually check
  behaviour, nor in ad-hoc interactive tool sessions, nor in fragile inline
  shell pipelines.
- Interactive host tools (such as Chrome DevTools MCP or other MCP servers and
  skills) are valuable for discovery, interactive debugging, and initial
  probing, or when a genuinely non-deterministic observation cannot be
  scripted. They supplement executable test scripts and never substitute for
  repeatable regression tests.
- When an interactive probe reveals a repeatable check, capture it in a
  committed executable test script in the repository's suite.

Define expected behavior before implementation when possible. In the spec, name
observable acceptance lines. Before source code, the step-plan and test-spec
results contain a compact criteria matrix: each stable case ID maps its
requirement or `T-` ID to preconditions/input, expected output/state/side
effect, planned test path/selector, check command, and environment/fixture. This is the durable pre-code plan, not a new result schema
or a second test catalog. In the sequence, plan tests/documentation as
deliverables, not an afterthought.
Use [repeatable test suites](repeatable-test-suites.md) to make those existing
cases executable and reusable: select/revalidate the harness, give each case a
setup/oracle/teardown decision, isolate fixtures, and link focused, smoke and
full commands. It adds no protocol or framework requirement.
For behavioral requirements, also link `R-/F-/T-` IDs from the
[product behavior model](behavioral-requirements.md#behavior-model). Cases must
state the expected source/destination or unchanged state, outputs and side
effects, including applicable invalid-event and recovery sequences.

Keep one compact case record per distinct behavior, or a parameterized record
for equivalent boundaries:

| Field | Record |
| --- | --- |
| Case and requirement | Stable case ID (for example, `TC-07`), mapped requirement or `T-` ID, and criterion. |
| Preconditions and input | Initial state, fixtures, role, relevant configuration, and stimulus/action. |
| Expected outcome | Observable result, state change or absence of side effects; explicit error behavior and justified tolerance/time bound where relevant. Never just “works.” |
| Scope, surface, and environment | Unit/integration/end-to-end scope, mock/fake strategy, and separately selected browser/service/API view; target environment alias, real versus simulated dependencies, readiness requirements. |
| Due phase and owner | The existing activity that must obtain this observation, its owner and prerequisites. Separate pre-release checks from post-release consumer verification. |
| Executable reference | Planned or actual test path/symbol/selector and check command, or a reproducible manual procedure when automation is genuinely unavailable. |
| Observation | Separately record actual outcome, passed/failed/blocked/not-run status, checked revision/build, and evidence reference. Expected is not actual. |

Keep each affected, independently verifiable requirement clause linked to this
record or another existing verification record. Preserve its **required** surface
and due phase separately from the surface actually checked. A supporting unit
pass cannot close a required deployed interaction. At test refinement and
acceptance, reconcile the original selected inventory with current records;
explain every removal, narrowing or reassignment with its independent requirement
or correction basis. Retain unresolved coverage instead of silently dropping it.
Use a compact table or equivalent existing notes, not mandatory extra files.

**Procedure validity.** A case or real-boundary check written as an ordered
procedure (calls, commands, interactions, inspections) can name repeatable
actions and still be impossible. Before relying on one, walk it from its stated
start and make these facts explicit where the procedure is already recorded (the
case's fields, or the architecture, assumption or delivery record that owns it),
not in a new record:

| Fact | Content |
| --- | --- |
| Start | Actor or consumer, candidate and target, initial state or fixture, required capability and authority. |
| Actions | The ordered calls, commands, interactions or inspections, and the relevant state after each. |
| Oracle | Expected values, error, invariant or comparison, with a basis independent of the candidate's own output. |
| Observation | The boundary that shows the result, and how evidence is obtained there. |
| Ownership | Executed now, or by a named later stage with its prerequisites; reset or cleanup where needed. |
| Evidence | After execution only: the actual observation, candidate and target, retained output and limits. |

Two questions stay apart: can this procedure validly test the requirement
(answered by an independent reference, a bounded simulation, an existing local
check or a justified trace of the state after each action), and was the behavior
observed on this candidate (answered only by running it). A stand-in probe
proves a capability, not the procedure. An unreachable start is an open
prerequisite with its owner. An action the preceding state forbids, or an
expected result the chosen observer cannot show, is a defect of the procedure:
revise it where it originated. A correct product refusing an impossible action
is evidence against the procedure, never a reason to weaken the product; keep
the intended refusal as its own failure case. Faults to look for: an update
after a delete expected to succeed; internal state asserted through an interface
that cannot show it; a guarded command (`test ! -e <file> || <run the tests>`)
that exits 0 having run nothing. Cite a procedure another record holds by its
locator, so every later stage runs that one; a change to its setup, candidate
or consumer makes an earlier observation stale.

Cover relevant success, invalid input, boundary/empty cases, permission failures,
dependency failure, and regressions. Assess timing, retry/idempotency, concurrency,
accessibility, and other risks when the behavior makes them relevant; do not
generate irrelevant cases to fill a checklist. A bug fix should have a regression
case that distinguishes broken from intended behavior where feasible.

**Mocks before system tests.** A case whose code calls a dependency (the
network, the clock, randomness, storage, a child process, a browser API)
names the mock it runs against in its `mock` field: `simulates`, what the
mock stands in for, and `plays`, the slow, failing or out-of-order behaviour
it plays (for example a `fetch` that holds a reply until the test releases
it). The test stage builds each named mock before that case's test, and the
mock's own header states what it stands in for and what it plays, because a
mock proves the code only against the behaviour it simulates. The real
boundary stays a system or real-boundary check
([layers and real boundaries](#layers-and-real-boundaries)).

Example, not a universal requirement:

| Case | Given / when | Expected | Layer / runner | Observed |
| --- | --- | --- | --- | --- |
| TC-07 / reject invalid change | Known state; submit an invalid value | Defined validation error; original state unchanged | API if exposed, otherwise local contract; link to actual test | Not run until evidence exists |

Use executable tests with clear assertions as the detail source when sufficient;
add concise Markdown case/index entries where intent or expected outcomes are
not apparent. Do not duplicate entire test implementations or maintain a giant
second test catalog. A case description or file-existence check is not execution.
Manual evidence must remain labeled manual; it does not replace mandatory
lint/test checks or certify a required automated case as passed.

After code, inspect the actual diff, changed dependencies, and code learnings;
then author or refine the executable tests from that evidence and the pre-code
matrix. A TDD or reused test may be retained only with an explicit adequacy
rationale and evidence that it covers the criterion; do not manufacture a
no-op edit. New observations can refine stimuli or assertions, but do not
silently rewrite accepted behavior.

Run current required checks at `test` and `document`; preserve failures and explain test changes. Include documentation/example checks where applicable. A
test correction records its reason, the before/after oracle, an independent
requirement/contract source, and coverage retained or added. Do not change
expected outcomes or remove assertions merely to match a bug. A requirement
conflict needs explicit disposition, not an oracle rewrite. Do not rerun a
flaky failure until lucky green and call its cause resolved.

## Surface selection

### Lightweight and browser checks

Apply this tool-choice policy during discovery, test planning, INNER verification,
system tests and post-release verification; perform only the current stage's
authorized duties. It adds no stage, required product, or result schema.

Prefer the smallest, lowest-overhead **available tool that establishes the
expected outcome**. Use `curl` or an existing HTTP/API client for suitable status,
headers, response-body/contract and service checks. Set bounded timeouts and safe
request limits; inspect the intended target, response and relevant redirects,
not only an exit code or HTTP 200. A login page can itself return 200. Avoid
unnecessary frameworks, persistent integrations and redundant probes.

For every destination-test plan, explicitly consider whether a browser is needed.
Use an available authorized browser surface (Chrome DevTools, browser automation,
or equivalent) when the requirement concerns browser-rendered UI, page JavaScript, navigation,
drag/drop, accessibility, or session/SSO/MFA/other browser-specific authentication
that a raw request does not establish. Do not require a failed curl attempt first
when the needed observation is clearly browser-only. An API-only check does not
need a browser merely because a web interface also exists. These tools can be
complementary: cheap protocol checks plus the smallest necessary real UI journey.

Make that choice during planning, before implementation. In the existing case
record, name the available runner or manual procedure, why its observation is
sufficient, and any setup/session/fixture prerequisites. Carry the selection
into the step plan and validation; tool availability alone is not coverage.
Automatically discover exposed testing tools and existing repository facilities
as described in [harness selection](repeatable-test-suites.md#select-or-revalidate-the-harness).
For repeatable automated browser checks, prefer committed, executable browser
test scripts (such as a repo-native headless/CDP script, Playwright, or an
adequate existing regression runner) runnable directly by command. For
interactive browser inspection and probing—or as a fallback when no direct
script runner is suitable—prefer available, suitable Chrome DevTools, and retain
an adequate existing regression runner. Diagnose a failed route and probe
supported alternatives before declaring browser capability unavailable. Keep
runtime readiness separate from session readiness and access to the actual feature.
When the UI exists, attempt its intended entry in the selected browser context
first. If it opens with the required identity and role, continue testing without
credential work. A login page, redirect or expired session triggers discovery of
the smallest sufficient supported authentication route: an already authorized
platform CLI's browser-login handoff, an existing SSO session, or an authorized
credential provider such as 1Password. Inspect the selected interface and its
target/account binding before using it. Reuse current task authority, request
only an indispensable human action such as MFA, consent or unlocking the selected
login, then return to the original entry and rerun the affected UI checks.

Limit credential use to the target, test identity and required fields. Prefer
supported autofill or private credential handoff over reading secrets into the
conversation; never retain passwords, tokens or one-time login URLs in command
output, traces or evidence. Do not create accounts, broaden permissions or read
unrelated vault items merely to make a test run. Successful authentication does
not establish feature authorization: an authenticated access denial remains a
specific permission prerequisite, not a reason to cycle through more credentials.
Record the non-secret entry, chosen auth method, required user step if any and
the post-auth UI observation in the existing access/test notes. The
[1Password browser guide](https://support.1password.com/getting-started-browser/)
and [runtime secret-reference guide](https://developer.1password.com/docs/cli/secrets-scripts)
describe supported options; their presence here does not establish local availability.

Before declaring browser testing unavailable or marking a UI or live-integration
check unverified, proactively probe standard OS browser application install
paths (not only shell `PATH`) paired with lightweight headless CDP/browser scripts
or runner integrations, and check host-exposed browser tools; static HTML, template,
or source-text scans supplement regression suites and never substitute for rendered
UI execution. Before declaring an external credential or prerequisite absent,
proactively rummage safe non-secret metadata (existing platform credential
bindings, active role/permission grants, relevant environment variable names
without reading or printing values, and authenticated CLIs) and wire existing
bindings or provision scoped dev/test credentials privately inside runtime when
authorized. When a primary requested live check still lacks a credential or human
action after rummaging and authorized setup, pause or guide the requester with
exact navigation: what is needed and which requirement/test it unblocks, where to go
to obtain or create it (exact console/settings path or CLI command and required
scopes), how to supply it safely, and what to reply to resume verification.

The tool names below are examples, not a requirement to try or install every
candidate. Use the host-supported browser connection and control route; a tool
name does not authorize a different transport or access to a personal profile.
For native desktop/mobile UI, select the corresponding supported UI test surface
rather than inventing a browser requirement.

| Observation needed | Candidate method | Evidence boundary |
| --- | --- | --- |
| HTTP status, headers, response contract or service behavior | `curl` or the repository's HTTP/API client | Does not establish rendered UI or page JavaScript behavior. |
| Interactive browser inspection, probing, layout, console errors or browser network activity | Chrome DevTools or equivalent browser inspection (or fallback when no direct script runner is suitable) | Record the action and observed result; inspection supplements executable tests and is not a substitute for an automated regression test. |
| Repeatable user interactions and visible state transitions | Committed, executable browser test scripts (repo-native headless/CDP script, Playwright, or an adequate existing regression runner) | Run directly by command without an interactive session in the loop; assert the expected user-visible outcome after the action, not merely that a click completed. |

For browser-based UI acceptance, plan the actual browser sequence: starting state,
user action, expected visible result and applicable viewport, keyboard/focus or accessibility
conditions. For example, a form-validation case submits an invalid value and
checks the displayed error and preserved input; a successful page request alone
does not establish that behavior. Prefer stable role/label locators and bounded
condition-based assertions over brittle DOM paths or fixed sleeps. Retain a
screenshot or trace when it supports the criterion; a screenshot alone cannot
prove interaction or timing. Use the existing fixture/cleanup and suite-placement
guidance in [repeatable test suites](repeatable-test-suites.md).

Record the relevant browser/version, headed or headless mode, viewport and other
conditions that affect the criterion. Select supported-browser coverage from
requirements and risk; one observed configuration does not prove others. Verify
session readiness in the chosen runner: an interactive signed-in tab does not
establish access in an isolated automation context or CI. Record mocked,
intercepted or offline dependencies; a rendered result from those fixtures does
not close a required live integration check.
When visual comparison is selected, use a reviewed baseline and controlled
rendering conditions; do not mask or disable the behavior under test to obtain
a match. Keep keyboard/accessibility checks tied to their own criteria rather
than infer them from a screenshot or successful role-based locator.

If curl reaches a redirect/login or gives an ambiguous access failure, preserve
what was observed and inspect the relevant authorized browser route before
concluding the destination is inaccessible. Confirm the intended account/role,
tenant, target and actual app behavior; a successful service/deployment identity
or logged-in browser is not proof the intended consumer can use the feature.
When user sign-in or approval is genuinely needed, follow
[early access readiness](research-loop.md#early-access-readiness), ask promptly
and recheck after the response. Do not bypass access controls, disable TLS
verification, export browser cookies/tokens to force curl to work, or put secrets
in commands, notes, Git, screenshots or network traces. Use supported credential
handling; redact/minimize diagnostic artifacts and never commit browser auth state.

Record the selected tool/surface, target and non-secret user role, expected versus
observed behavior, evidence location and limits in the existing test plan/results.
For a browser consumer, distinguish the account/tenant/instance from the usable
entry route after authentication and redirects. Retain a non-secret URL/path or
supported navigation locator, visible feature identity, and the rendered action
and outcome for each required behavior. A service home or login page alone is
not the feature entry. An embedded feature can be valid: require particular app
chrome, navigation or branding only when the accepted criteria require it.
Redact session tokens while retaining non-secret routing state needed to identify
the feature; origin and pathname alone may not identify an SPA route. Confirm
the supplied entry reaches the intended feature through the supported user route.
Relate a browser observation to the intended target and current candidate/version
where observable; disclose any missing identity link rather than claiming that
an interaction with an older or different deployment verifies the new artifact.
Retain reusable access/test procedures in project knowledge, not credentials.
If the required browser capability or authorized session is unavailable, keep
that check blocked/unverified; do not replace it with source inspection, a mock
or a curl success. Preserve a successful deployment receipt separately, and do
not redeploy merely because a browser check needs login. Browser tests that
write data still need suitable authorization, fixtures and cleanup.

The boundary is supported by the [curl FAQ](https://curl.se/docs/faq.html)
(curl does not execute page JavaScript), [DevTools network inspection](https://developer.chrome.com/docs/devtools/network/reference/)
and [Playwright's authentication guidance](https://playwright.dev/docs/auth)
(browser auth state is sensitive). [Playwright's testing practices](https://playwright.dev/docs/best-practices)
support user-visible assertions, stable locators and isolated tests. These are
examples, not required dependencies.

### Security, fuzzing, and ongoing maintenance

Test strategy must explicitly assess security testing, fuzzing, and dependency
maintenance. These are risk-based choices, not mandatory technology-specific
tools. Record `required` or a concrete `not-applicable` reason for security and
fuzz testing; unavailable required work is `blocked`. Selected tests map stable
`T-` IDs to actual item test cases at planning time. Expected outcomes,
fixtures, real versus simulated boundaries and executable evidence remain part
of the ordinary test plan; a policy declaration is not a passed test.

Consider authorization boundaries, data exposure, unsafe input, dependency and
supply-chain risks. Fuzzing is useful for parsers, serializers, protocol/state
machines and untrusted-input boundaries when it can have a meaningful oracle.
Record resource/time limits, reproducible seeds or minimized failing inputs,
isolation and no-unintended-side-effect expectations. Do not perform intrusive
security tests on a live service without authorization.

For ongoing dependency updates, evaluate the advisory source, responsible owner,
cadence, mechanism, validation before release and rollback. A six-hour cadence
is an example to justify, not ShipLoop's default. Maintenance can be an
explicitly scoped work item in this delivery, or a future operational policy
recorded without creating a scheduler or updater. Prefer
reviewed, testable, reversible updates over assuming the application can safely
replace its own dependencies. Any persistent automation or production change
still needs task-specific authorization. `not-applicable` and `blocked` require
clear reasons; do not conceal an unresolved requirement as future work.

Record each decision with concrete findings and, for `required` security or
fuzz work, the case IDs that cover it; a `blocked` decision keeps its planned
cases open. A maintenance decision names its owner, advisory source, cadence,
mechanism, validation and rollback.

### Layers and real boundaries

Before code, record test scope and replacement strategy separately from the
browser/service/API views. Do not infer one decision from another:

| Decision | Select when | Record |
| --- | --- | --- |
| Unit | A local rule, transformation, boundary, or isolated contract needs direct diagnosis. | Planned case/test path and the outputs, errors, invariants, or state effects asserted. |
| Integration | Collaboration across real local components, persistence, messages, or an exposed contract carries risk. | Boundary, dependency setup, fixture isolation, and observable cross-component effect. |
| End-to-end | A critical user or operational journey needs proof through its actual entrypoint. | Entry path, selected environment, user-visible result, and required readiness/cleanup. |
| Mock/fake | An isolated dependency must be replaced for diagnosis, cost, determinism, or unavailable infrastructure. | Replaced dependency, reason, fidelity limit, and the retained real-boundary check or its blocked cause. |

At discovery/spec, and whenever changed behavior warrants it, assess each
browser/service/API surface:

| Surface | Select when | Expected evidence |
| --- | --- | --- |
| Local/component | Logic, transformations, boundaries, or isolated contracts can be checked directly. | Assert outputs, errors, invariants, and relevant state effects. |
| Browser | Rendered behavior, navigation, interactions, accessible use, or a critical user journey matters. | Exercise the actual relevant UI and assert user-visible outcomes; a page-load screenshot alone is insufficient. |
| Service | A running process, job, message consumer, persistence boundary, or component collaboration carries the risk. | Exercise behavior through the boundary and inspect completion/state/dependency effects; a healthy process alone proves only readiness. |
| API | A callable external contract is exposed or changed, regardless of transport. | Check request/response or message contracts, validation, authorization, errors, compatibility, and side effects as applicable. |

Browser/service/API are overlapping views, not a mandatory three-level ladder.
Select the smallest set that proves the relevant behavior; a single case can
cover multiple views without duplicate tests. Prefer focused tests for fast
diagnosis, plus necessary integrated journeys. A library without those surfaces
can record them as not applicable with a reason; do not invent a browser or API.

For every unit/integration/end-to-end scope, mock/fake strategy, and
browser/service/API view, record **selected**, **not applicable with reason**, or
**required but blocked with cause**. Lack of tools, access, an endpoint, or a ready
environment does not make a relevant check inapplicable. A mock or fake can
support an isolated assertion; it is not proof of a required real dependency or
entrypoint boundary. Retain that real-boundary check or mark it blocked. Reassess
the selection after discoveries, and propagate additional work through
pending-only replanning.

When the original request names a runtime, entry point, or material dependency,
retain it as a user requirement distinct from verified contracts, observed
practices, and assumptions. A local fixture or preview can exercise its local
route, and its route evidence stays separate from target compatibility, but it
cannot supply a capability absent from the requested target. Delivery outside the
authorized scope does not by itself make that compatibility non-applicable.
Establish compatibility with target-compatible source or local evidence where
possible; otherwise retain the gap as unresolved or blocked.

Environment is separate from test layer. Record the intended local/test/staging/
deployment role, artifact/version identity, readiness probe, required non-secret
configuration/role, isolated data, and cleanup. A mock, local server, or staging
result is evidence for that environment only, not proof of the real deployment.
Do not record credentials, personal data, or sensitive endpoints in public docs.

Preparation and deployment must precede checks that require them. Add explicit
dependencies/producers, or authorized outer-before preparation, rather than a
circular “test before deploy before test” plan. Use only authorized environments;
do not run destructive tests, load tests, send notifications, or mutate production
data without appropriate authority and controlled fixtures/cleanup.

## Documentation

Maintain documentation with the changed behavior, before that iteration's final
checks and commit. Respect the existing language/tooling conventions.
Keep the [maintained requirements home and incoming links](project-knowledge.md#reference-handoffs-and-destinations)
consistent with accepted changes; comments and README link to that home rather
than replacing it with a description of the latest implementation.

Review documentation for new or changed files/modules, classes, public
functions/interfaces and non-obvious internal boundaries. Provide the small,
colocated contract a caller or maintainer needs: purpose; inputs/preconditions; outputs;
errors; side effects; and only relevant invariants, timing, ownership, or
retry/idempotency constraints. Link to the applicable test cases. Use docstrings,
comments, interface documentation, or a small module reference as appropriate.
At file/module level explain responsibility and entry points; at class level
explain ownership, lifetime and invariants; at function level explain the caller's
contract. Include only what applies, following the repository's conventions.
Do not narrate every line, repeat obvious types/signatures, or mandate boilerplate
for trivial helpers. One authoritative explanation plus links is preferable to
copies in source, README, run receipts, and chat. Add an index only when navigation
needs it. Precision takes priority over advisory word, character or token limits;
never omit a necessary contract, error condition or material caveat to meet them.

Add or preserve key **tombstone comments** where a tempting removed approach could
reintroduce a defect: briefly name what must not return, why it failed, and the
replacement or relevant regression/decision reference. Put the warning at the
surviving decision point; do not retain dead code or add a tombstone for every
deletion. Revalidate existing warnings when behavior changes; remove or update
them only when their reason no longer applies.

Review the **product README** on every implementation/Improve iteration. Update
affected sections or explicitly record “unchanged” with why. Check, as relevant:

- purpose and scope; prerequisites and non-secret setup/configuration;
- how to run/use the product, with a minimal example and expected result;
- how to run lint/tests, locate case expectations, and interpret success/failure;
- links to detailed function/API contracts instead of pasted reference manuals;
- links to relevant sequence/state diagrams and transition expectations; keep
  those consistent with the concise contracts, case documentation, and code;
- environment/deployment verification and safe operational/recovery limitations.

Exercise changed example commands in an authorized, appropriate environment.
Check paths/links and available documentation lint; record anything not executed
as unverified, not passed. A required unverified example blocks its acceptance.
No need to rewrite unrelated sections or create every listed section for every
product. Missing/stale docs that materially mislead use, testing, or safety are
material findings, even if the fix is a short sentence.

Product README, function docs, and enduring test-case docs belong in the product
worktree and Git. They are **not** ShipLoop state. Do not put run cursors, receipt
dumps, raw logs, or generic harness journals in them. `AGENTS.md` remains optional.
Before step execution, store proposed docs/cases in the spec/plan results; discovery
and research do not create product files. Plan documentation outputs and checks explicitly.

## Iteration documentation and reuse

`document` records the documentation disposition for the current item; it is
issued only when the item's diff touches a code or test path. `reflect-and-revise`
records the reusable-skill decision (`none`, `reuse`, `update` or `create`) with
its reason and repeat evidence, and runs a created or updated skill once on the
run's real procedure. A decision is required; needless edits or skill creation
are not. Each step's helper `skills` are chosen at `step-plan`, each with the
stages that use it, and each of those stages reports whether it was used. Update or explicitly assess relevant README and
interface documentation before the step's commit stage.

Read the actual code/test diff, accepted step plan and relevant repo docs.
Prefer colocated concise contracts/comments for non-obvious behavior;
incrementally update affected README sections, existing design and environment
notes, and `docs/shiploop/architecture.md` (the stack, structure and `AD-<n>`
decisions this step changed), or give a concrete unchanged reason. Always assess
the repo README (record absence and decide whether this step needs one). Use AGENTS.md for
short stable project navigation/conventions when useful, not run state, secrets,
raw observations or copied manuals. Link detailed durable knowledge once from
the existing appropriate index instead of duplicating it.

### Reusable product skills

Two stages own skill decisions. `step-plan` lists each step's helper `skills`
(`[{"name", "why", "locator", "stages"}]`, an existing locator, or an empty list).
`stages` names the stages of the step's iteration that use the skill
(`implement`, `test`, `document`, `improve`; `implement` when absent), and each of
those prints it: implement's Step block, the "Skills for this stage" line of the
test and document packets, and the step review's "Skills for this review" line
(design T §8.2c, F9). Each stage reports whether it used each skill it lists.
`reflect-and-revise` records the reusable-skill decision in its result's `skill`
(`none`, `reuse`, `update` or `create`, with its reason and repeat evidence; see
the [reflect-and-revise contract](reflect-and-revise.md)). For `update` and `create`
ShipLoop checks only that the named `SKILL.md` exists with `name` and
`description` frontmatter and that repeat evidence is listed, then commits the
skill. It does not validate index links, meaningful execution or compatibility;
those remain host review and verification obligations.

During `discovery`, read the existing repo skill index or relevant README/AGENTS
links and inspect plausible skills before proposing new implementation. A missing
index is not a blocker and does not itself justify creating a skill. During each
`step-plan`, reopen the current index and relevant contracts: an earlier item may
have created or evolved a skill since the plan was written. Record fit or no fit
and revalidate any earlier selection against this item's requirements. Discovery
inspects skill packages without editing them and records findings under the
existing project-knowledge notes/index policy. Create or evolve skill packages
at `reflect-and-revise`, the stage that records the skill decision.

Ask whether a reusable repo-local skill would materially help later steps or
maintenance. Check existing skills first. Record a decision and rationale even
when the answer is no. Create or update one only for a demonstrated reusable
procedure or boundary (one that ran in two or more steps or items of this run,
or that a pending item or `R-<n>` says will recur), not a narrow transcript of this step or a speculative
framework. Reuse existing repo layout, or `skills/<name>/SKILL.md` when none is
established. Keep it inside the product worktree; no global installation, new
connector or privilege change follows from this decision.

Choose the smallest useful disposition after reading the candidate's actual
contract and examples:

- **Reuse unchanged** when existing inputs/defaults cover the task; different
  data or parameter values alone do not require another skill.
- **Update locally** when a small compatible extension captures a demonstrated
  lesson. Preserve supported inputs, defaults and older examples; add only the
  conditional rule or helper the new evidence warrants.
- **Create separately** when no suitable skill exists or combining contracts
  would obscure selection or break an existing consumer. Keep the older skill
  when its use remains supported and distinguish their triggers in the index.
- **No skill work** when a normal code/test/doc change captures the learning
  adequately. Assessment does not require skill creation or edits.

Treat installed/shared skills as reusable inputs, not edit targets for a product
run. If specialization is needed, place it in the product's local skill layout,
and record the adaptation rationale. When copying or deriving external skill
content, retain its source/revision and applicable license. Avoid a dependency
on a machine-specific installed path. Do not modify or install global skills.

A useful local skill documents:

- a discriminating name/description and when to use it (and meaningful exclusions);
- why it helps, the task/output it supports and the known limitations;
- variable inputs with types/required/default rules and safe example invocation;
- how to perform/verify the procedure, expected outcomes, failure/recovery and
  permission boundaries without embedding credentials or machine-specific IDs;
- relative references to relevant code, tests and design/environment material,
  with revalidation triggers for volatile assumptions.

Default stable repository conventions, not changing identities, credentials or
authorization. Explicit task inputs override defaults only within the skill's
supported contract. Re-read current source contracts/configuration when the
default depends on them. Keep task-specific values and observations in the task
evidence; save the reusable decision rule and its rationale in the skill.

When behavior depends on maintained product requirements, link the applicable
sections using [the reference handoff policy](project-knowledge.md#reference-handoffs-and-destinations).
Do not copy those clauses into a second skill-owned spec or point a reusable
product skill at disposable run/worktree paths. Portable skills accept the
repository/source locators they need as inputs instead of guessing another package.

Expose the skill through an existing repo skill index, README or a short relevant
AGENTS.md reference, stating when future planners should read it. Name the intended
future consumer and required inputs; do not assume every host automatically
discovers every local skill folder. Validate frontmatter and referenced paths,
exercise changed helpers/examples when applicable, and record unrun limitations
honestly. A file-existence check is not proof the procedure works: run a
created or updated skill once on this run's real procedure and keep its output
in the run notes. Broader missing outputs use existing add-work and pause routes.

For changed skills, validate both the motivating example and an older supported
use, plus meaningful default/override and failure cases. For a cold-context trial,
give a fresh reader only the repository index, linked skill/resources and a new
task; preserve whether it actually found and applied the procedure. Record the
selected entrypoint, effective inputs, disposition, checks and remaining limits
in ordinary evidence. A missing fresh-reader trial remains untested, not proof
of cross-context reuse. Do not copy the conversation into the skill to make a
trial pass.

Keep a compact selection note in the existing plan/evidence home: disposition
and rationale; repo index and selected entrypoint; effective non-secret inputs
and their default/override sources; applicable product contract; validation
locators and limits; and what changes require revalidation. Link the relevant
sources in ordinary `evidence_refs`, with explicit repository/run bases. No fit
needs a reason and the inspected sources, not an invented entrypoint or check.
When creating the work queue, put only the relevant selection/index locator and
revalidation condition in the item's `context`. Later changes update the linked
plan/evidence note, not the script-owned queue. Before Improve's first review,
carry relevant locators into its host-authored contract/review notes; a parent
packet alone does not populate the child contract.

At `reflect-and-revise`, maintain the existing repo index/README link and link that
entrypoint from `SHIPLOOP.md` so another item or run can discover the current
local skills. Retain stable procedures/default sources outside disposable run
storage. Keep task-specific values and raw checks in evidence; a prior selection
or passing check is a revalidation input, not authority for the next task.

## Implementation constitution

Use these stack-neutral defaults in the current step, not a new governance loop.
Respect user requirements, approved contracts, applicable repository instructions
and established language/style tooling. A conflict needs clarification, not a
silent override. Never relax safety or acceptance to claim simplicity.

Use the [coding decision guide](coding-guidance.md#select-guidance) when planning,
implementing or verifying an item. It links conditional practices and platform
contracts; read only applicable sections and retain their decision/check locators
in the existing plan and review notes. The rules below and the
[documentation contract](#documentation) remain authoritative for their subjects.

1. **Smallest sufficient change.** Solve the current requirement. Reuse local
   conventions; avoid unrelated cleanup, speculative features, new dependencies,
   configuration knobs or fallback paths without a present need. A no-change
   result is valid; do not manufacture edits to satisfy an iteration.
   Apply the selected [project implementation conventions](navigator.md#project-implementation-conventions)
   for this work item, revalidate changed assumptions and justify departures.
   Existing code is evidence, not a mandate to copy stale or unsafe practice.
2. **Useful abstraction.** Prefer direct, readable code and cohesive functions.
   Extract a helper/interface when it clarifies current behavior, removes actual
   duplication, or isolates a real boundary. Explain the present benefit of new
   indirection; do not build a framework for hypothetical reuse or force unrelated
   code through one abstraction.
3. **Explicit boundaries.** Every new or changed public entry point (exported
   API, CLI handler, request or event handler, callback) checks its arguments
   before effects: presence, type and shape, range or allowed set, and
   consistency between arguments. Reject with the repository's error type,
   naming the argument and the constraint. Code called only from validated
   callers may trust them; skip only those redundant checks, and retain
   revalidation when state or trust can change. Do not swallow failure or
   invent success defaults. Validation is not authorization. Test invalid
   inputs and expected unchanged state.
   At CLI, file, subprocess or service boundaries, distinguish missing/malformed
   input, execution failure and a successful transport carrying an error result.
   Check the documented response contract before using its payload. Keep required
   evidence failures explicit; optional diagnostics may be unavailable without
   replacing a valid result. A fallback must be supported by the contract.
4. **Compact, useful documentation.** New files open with their purpose;
   public entry points carry a contract docstring (purpose, argument
   constraints, return, errors, side effects). Inside bodies, comment on intent,
   invariants, surprising constraints and tradeoffs, not obvious syntax.
   Private helpers need a comment only when non-obvious. Delete comments that
   restate names or code. Document changed public/non-obvious contracts as
   specified in [Documentation](#documentation). The packets carry these rules
   as the *Code craft* rubric, which each step's Improve review (after its document stage) applies.
5. **Evidence before polish.** Plan tests first; inspect code before refining
   actual tests; run required lint/tests after edits. Update affected README/docs.
   Prefer existing tools and focused cases over checklist-driven test layers.
   Preserve the independent expected outcome and required real-boundary evidence.
   Confirm a reused result applies to the candidate, command, configuration and
   target it actually checked; revalidate affected evidence after changes. Missing, stale
   or skipped required evidence is incomplete, never a pass. Evaluate acceptance
   using its authoritative criterion; supporting diagnostic or health scores
   cannot substitute for a different required outcome. For a changed decision rule, exercise a valid case
   and a discriminating failure, including conflicting signals when relevant.
6. **One convergence owner.** A bound Improve child uses the selected Improve
   card and its bound Until Loop for review, plan, apply, check and
   two-trivial assessment within the parent-supplied scope and commit policy.
   Those two passes are self-passes by one executor, not independent reviews.
   ShipLoop owns the parent action, the graph and the child's import. Do not
   wrap the child's work in another converging loop or count its passes in the
   parent. A material change reopens affected evidence.

In the plan note, record consequential design choices; record changes or
justified exceptions in the result summary and its evidence notes. Personal
style preferences alone are trivial; behavior/security/contract changes are
material. This is host judgment, not a new field, score or proof of quality.

## Iteration

Cross-item system tests have separate prerequisite-owned activities; they never
replace this item's required tests. Use the
[system-test contract](system-tests.md#reassessment-change-and-closure) at
`reflect-and-revise` and for pre/post-deployment test sequencing.

Use [Test cases](#test-cases), [Surface selection](#surface-selection), or
[Documentation](#documentation) only when the current stage needs their record
shape or selection rules; do not load unrelated sections or past items.

The packet owns the order. This table locates duties and records; it is not a
second scheduler.

| Current stage | Duty and existing record |
| --- | --- |
| `step-plan`, `test-spec` | Put the pre-code case-to-requirement matrix in the plan and test notes. Use the implementation constitution; only the accepted plan authorizes its scoped code edits. |
| `validate-existing` | Observe the item's starting state through the expectation checks; change no product file except a known small fix to a broken works expectation. |
| `implement` | Write the planned code one step at a time; inspect the actual diff and learnings. Write no tests here. |
| `test` | Author executable tests from the independent cases; ShipLoop's base run requires each new test to fail without the item's change, then every recorded command must pass. Refine cases from the code actually written only with an independent basis. Required failed, blocked or unrun checks remain unfinished. |
| `document` | Required docs/README, with safe paths, reasons and intended readers; record what the step showed in the knowledge home. On done, lint the lines it changed and rerun what those edits could affect. Make documentation edits before the step's commit ([Step commits](navigator.md#step-commits)), not after it. |
| step's Improve review (after `document`) | Run required lint/tests and relevant examples/links; trace each changed entry point with a valid, a boundary and an invalid input; review the whole diff; diagnose failures. A source edit after documentation needs its affected checks rerun. A test-oracle change needs independent justification. ShipLoop commits the step on accept ([Step commits](navigator.md#step-commits)); that commit is not deployment. |
| `reflect-and-revise` | Use the [reflect-and-revise contract](reflect-and-revise.md) for scoped observations, the future queue and the skill decision. The last reflect-and-revise's Improve review covers every executed step together. |

Keep case IDs, independent sources, environment, observed outcomes and evidence
references compact in the result summary and its linked notes. Results are
imported into authoritative Markdown; no sidecar schema or assumed chat memory
is needed. Keep essential facts inline and detail linked for a fresh context.
Update product artifacts before verification; run-only observations go in the
packet's inbox, not into the product tree after checks (which would stale the
evidence).

## Deployment and handoff

Use the [stage completion map](#stage-readiness-and-completion).
`product-acceptance` precedes `release`: it reconciles due product checks and
explicit pending post-release cases. `release-verify` obtains the latter's actual
observations; `handoff` reconciles the final evidence.

At `product-acceptance`, reassess the selected browser/service/API views against
the whole product, not only the final item. Match the checks to every
acceptance line. Review expected-versus-observed outcomes, test adequacy,
function/API contracts, README accuracy, and environment identity. Required
blocked/not-run checks remain unfinished. Product changes discovered here use
corrective work items through `add-work`, including documentation-only fixes, not
direct edits around the inner loop.

If whole-product acceptance depends on a real deployment, plan authorized
deployment/readiness and dependent verification as earlier work items or as the
pending post-release cases that `release-verify` owns. Do not certify that
acceptance locally while waiting for a later release. Record the release's
actual effect separately from its consumer observations, and inspect prior
delivery before retries. Failed/unknown delivery checks keep the release
unfinished; pause for direction when correction requires work or authority
unavailable at that stage. Never implicitly authorize rollback or redeployment.

Handoff links the checked case documentation, function/interface reference, and
product README. Summarize passed/failed/blocked/not-run outcomes, actual tested
environment/version, manual versus automated evidence, and limitations without
copying logs. Show generic ShipLoop proposals separately. Passing declared
commands does not prove that cases or documentation are semantically complete;
the host must perform this review and report uncertainty honestly.

## Test layers

Test-strategy records, before any code, which harness tests each part of the code at each layer and where the tests
run (`scripts/shiploop_test_layers.py`). "Surface" keeps its meaning above: where a requirement is observed.

- `test_layers`: `[{"code", "layer": "unit" | "component" | "e2e", "harness", "status": "available" |
  "prerequisite" | "unverified", "reason"}]`, where `code` names a module, component or page the run writes. All code
  has a unit or component row, and neither layer is `unverified`: a missing harness there is `prerequisite` work.
  Only an e2e layer with no runner stays unverified. `test_layers_na` (the reason) replaces the list only when the run
  writes no code; a step plan whose paths hold code then lists the item's own rows in `test_layers`.
- `targets`: `[{"target", "keeps_state": "yes" | "no", "base_state_route"}]`. A target that keeps state between runs
  says how a test still fails on an item's base there (a clean target, a destructive or ordered deploy, or an
  inventory check).
- Prepare's `harness_runs`: `[{"code", "layer", "command", "evidence"}]`, one per prerequisite row, the command that
  ran one test with the harness and its saved output.
- Each step-plan criterion's `confirm`: `executed` (a recorded command runs the behaviour; a command that only
  searches text does not), `searched` (text the item writes) or `inspected` (with `code` and `layer` naming an
  unverified row).

The prepare, step-plan, test-spec and test packets print both lists as required text, grouped by layer, harness and
status. Lists of any length are accepted; past 1,200 characters of printed lines a packet prints the lines that fit and
names `RUN/fields/<action>-test-layers.md`, which holds them all, so the step-plan head still fits the host's cut.

## Design basis

These principles inform the contract without selecting a technology stack:
observable browser behavior and isolation ([browser-testing guidance](https://playwright.dev/docs/best-practices));
focused tests plus necessary integrated coverage, rather than a blanket end-to-end
mandate ([Google Testing Blog](https://testing.googleblog.com/2015/04/just-say-no-to-more-end-to-end-tests.html));
concise, structured technical reference with links to usage guidance
([Diataxis reference guidance](https://diataxis.fr/reference/)).
