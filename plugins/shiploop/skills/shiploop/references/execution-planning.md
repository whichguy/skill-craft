# Execution planning

## Initial repository baseline

For every new request that changes an existing implementation, run the existing
repository before feature edits. After the minimum worktree, instruction, runner
and environment inspection needed for safe execution, make this discovery's
first verification activity. Run in the packet's repository: the execution
worktree for an isolated run, or the designated starting directory for an
explicit in-place/non-Git run. The latter retains its existing isolation limits.
Include captured starting user changes, before changing product code, tests, dependency
definitions or product configuration. Inspect command effects and use the
existing authorized fixture/isolation route; do not deploy, install or provision
during discovery to make a check run. Test-generated outputs are not feature
edits, but check for unexpected source/test/config mutations afterward and
preserve unrelated user work.

Use the established full suite when practical; otherwise run the established
smoke suite and retain the reason and unrun full coverage. When no smoke command
exists, use the full suite or justify a representative selection of existing
executable tests with exact selectors. A focused test, lint/build command or
import probe is not automatically repository smoke coverage. A passing smoke
run proves only the selected subset. Zero-selected, all-skipped, timed-out,
blocked and unrun checks are not passing evidence. Do not narrow a failing suite
or retry until green and describe the original baseline as healthy.

Record the exact non-secret command and cwd, selected coverage, revision plus
working-content identity, runtime/configuration, execution location and target,
fixture assumptions, observed counts/outcome, evidence/log locator and limits
in existing discovery/planning notes. When Git is unavailable, retain a
non-secret content identity instead of inventing a revision. Link them through ordinary `evidence_refs`
and relevant work-item `context`. Raw logs stay with run evidence outside product commits. Retain reusable
commands in maintained repository test documentation. A prior pass is a lead,
not proof of the current starting state. A local pass does not establish remote
health, and missing remote access does not authorize a deployment or a mock
substitute for a required check.

Classify non-passing observations before any repair:

| Observation | Planning and execution consequence |
| --- | --- |
| Required behavior already passes | Retain the scope and evidence as a feature prerequisite; continue planning. |
| Affected foundation fails | Name an earliest scoped repair item and its required passing rerun. Dependent feature items wait for that evidence. Do not repair source or tests during discovery. |
| The failing behavior is the requested repair | Preserve its expected failure as the repair baseline. The repair's own step plan records it as a `broken` expectation, which `validate-existing` confirms; its later test and document runs must pass. Do not require the defect to be fixed before its repair can begin. |
| Apparently unrelated existing failure | Retain the failing evidence and an explicit impact/scope disposition. Scoped continuation requires demonstrated separation, a passing check of the feature's actual prerequisites, and applicable authority. Unknown relatedness blocks dependent edits; do not silently waive failures or broaden the request into unrelated cleanup. |
| Setup/access missing, timeout or uncertain target | Keep the baseline blocked/inconclusive and plan its concrete prerequisite. Existing preparation ownership resolves authorized setup/access, then reruns the original check against unchanged product/tests before dependent feature edits. A source defect requires a repair item, not an environment preparation shortcut. |
| Existing implementation lacks adequate executable tests | Record no existing executable baseline, not N/A or green. Reuse an adequate established behavior check when available; otherwise name an earliest test-bootstrap item. Under its execution plan and existing authority it may make the smallest justified test/harness, test-only dependency and configuration changes, while testing unchanged application behavior. Keep its post-bootstrap characterization result separate from the original missing-suite observation. Discovery and its review do not author the missing tests. |
| No existing implementation | Record why no prior product behavior can be checked and plan the first executable checks. Repository age, empty history or missing tests does not establish this case; imported code is existing behavior. |
| Intermittent failure or unexpected test mutation | Preserve every attempt and the actual checked content. Diagnose through a bounded observation; a later pass does not erase the first failure. Resolve or explicitly disposition the uncertainty before dependent edits. |

A completed discovery investigation may record a failed or blocked baseline
and still proceed to prerequisite planning. Its producer `done` means the
investigation is complete, not that the repository is healthy. Use the existing
blocked callback when the current action itself cannot progress. At the
per-item `validate-existing`, an explicitly planned repair may retain expected
failure (a `broken` expectation), and a test-bootstrap item may retain missing
coverage, so those producers can
reach their own authorized edits. Those dispositions never unblock a dependent
feature without the required passing rerun. Keep callback formats, phase owners
and stage order unchanged.

Discovery and baseline review evidence, commands and classification. They may
improve run notes and repeat authorized checks; they may not edit
product source, tests, dependency definitions or product configuration, install
dependencies, provision targets, or perform the planned repair/bootstrap. Keep
other pre-implementation reviews within their planning scope. A completed
evidence review does not certify missing product health.

A new follow-up request needs a fresh initial baseline. Within the same run,
reuse only evidence whose checked content, command, relevant runtime/config,
target, fixture assumptions and outcome still apply; do not rerun solely because
context was cleared. Carry locators through intervening planning results and
each affected item. The later per-item `validate-existing` checks the current
item's starting state through its step plan's expectations, rerunning when those
conditions change. The initial baseline remains
historical and never substitutes for post-change regression checks. For a
run that already made edits without initial evidence, perform current checks
and record the gap; do not replay discovery or invent an
untouched starting result.

## Step plans in the navigator

`step-plan` writes the selected work item's execution plan as its producer
result: its `steps` in the order to do them, plus completion criteria and the
test commands that confirm them. Each newly generated step records its direct
prerequisites in `deps`, using earlier step IDs, or `[]` if there are none. These
declarations feed the progress diagram; serial list order is not itself evidence
of dependency. Saved legacy steps may omit `deps` and display them as unknown.
On the inline route ShipLoop issues one
`implement` packet per step. It is a planning stage, so in a `planning_review: stage` run the
selected actual Improve skill reviews the plan before the script releases `test-spec` (a `none`
run has no such review: ShipLoop's checks at `complete` release it); ShipLoop runs no
convergence loop of its own. Product edits wait for `implement`. A step is not
ready to code merely because its work item is next, and a plan is not ready
merely because one pass produced it.

Each completion criterion in the step plan carries its confirmation:
`<condition>. Confirm by: <command, observation, or inspection>; pass when
<expected result>.`, with inspection declared where it is sufficient and
`Confirm by: unconfirmable here — <what would confirm it>` where nothing
available can confirm it ([authoring rule](backchain-planning.md#outcomes)).
The result's own `criteria` list is stricter: an entry there is confirmed by a
recorded test command, so a condition no command can confirm is not listed in it
but recorded as an open item in the result's summary (who does what, and what
they report back). These criteria are `implement`'s exit criteria and what each
step's `document` stage checks item by item; a plan check can flag a criterion
that has neither form.

## Local microplan and backchain

The work queue orders delivery items. Within the selected item, draft a compact
**execution microplan** in the plan note: local ID, work and observable output,
prerequisite/source, evidence reference, and planned case or check. Order rows
by their actual dependencies, not merely file order. One row is sufficient for
simple work. Do not invent edits or recursive subtasks. Retain the required
sequence of code, post-code test refinement, lint/tests and documentation.
If a required lint/test check has no established permitted command, retain a
readiness blocker and investigate within scope. Do not waive mandatory lint or
substitute a syntax/import probe for it; new tools or access need authorization.

Before coding, reverse-walk **each required output and its verification needs**:

1. **CLAIM:** name the exact postcondition, separately from the tactic used to
   achieve it. Retain every required outcome and its own case/observation.
2. **NEEDS:** infer what must exist to implement and verify it: fixtures,
   interfaces, authorized environment, failure paths and relevant consumers.
3. **SUPPLY:** cite an inspected current fact or an earlier producer of
   inspectable evidence at the correct layer. A criterion, prior claim,
   installed tool, authored file or deployment is not proof of authorized
   access, populated data, applied state or passing same-build checks.
4. **PULL:** inspect what direct consumers need from this output; revisit this
   producer's inputs if that reveals a gap. Do not redesign those consumers.
5. **RESOLVE:** reuse the actual supplier, clarify its genuinely owned output,
   add necessary in-scope work, or retain a material unresolved finding. Account
   for every need; never close one with an assumption or cycle. Recheck new or
   widened producers, then walk forward once through outcomes and cases.

The shared [Backchain dependency audit](backchain-planning.md#dependency-audit)
defines evidence layers, concrete carriers, shared suppliers and conditional
transition clocks. Its [step-plan binding](backchain-planning.md#step-plans)
keeps these duties in the existing result and evidence notes. Do not repeat the
global survey for each local row, invent verification work for taste, or count a
future producer as evidence that a prerequisite already holds.

A missing current prerequisite blocks application. If it needs a new work item,
changed contract, writer or permission, report it through the current result
(`blocked`, or a revised future queue at `reflect-and-revise`) rather than finishing
the active item to reach later stages. Never rewrite completed work items here.

Rows are planning content, **not** a second scheduler, schema, per-row completion
cursor, or external retry authorization. The script gates the enclosing action;
the host judges dependency meaning and supplies meaningful checks. No parser
proves row completeness or dependency sufficiency. On interruption, inspect
actual files and external-operation evidence before continuing; never replay a
mutating row merely because it lacks a checkbox. Unknown outcomes need a pause.

## Baseline tests and migrations

Overall sequencing and every step plan must inspect the current code, state,
systems, README, applicable AGENTS.md, design/environment references and
available repo-local skills. Ask which existing skill can help this step; read
only relevant guidance and honor its inputs, authority and limitations. Reuse a
maintained local skill before inventing a new abstraction, and record the
selection or a concrete no-use reason in the plan note (see
[reusable product skills](testing-and-documentation.md#reusable-product-skills)).
Prior notes and commits are education, not proof that current code or access
still works.

Apply the [initial repository baseline](#initial-repository-baseline) before
feature edits, then decide which current checks are needed for the affected
area. Targeted tests supplement the initial smoke/full evidence. Plan a
characterization/regression test when current behavior is unclear, with an
independent expected outcome rather than blessing a bug. Capture the checked
revision, target role, fixture and observed failures.
Distinguish three cases:

1. A required foundation is healthy: record it as a `works` expectation whose
   check passes before dependent edits.
2. A required foundation is broken: plan a small repair and its test as an earlier
   local row or work item; dependent feature work waits for that evidence. A
   known small fix found at `validate-existing` is made there and committed by
   ShipLoop as its own preparatory commit.
3. The failing regression is the requested fix: record it as a `broken`
   expectation, then implement the fix and require it to pass. Do not require the target bug
   to be fixed before allowing its own repair step.

Unrelated existing failures need an explicit impact/scope decision, not automatic
repair, hidden waivers or a claim the entire suite passed. If a current prerequisite
needs new scope, writer, environment or permission, pause; schedule compatible
future-only needs through the `reflect-and-revise` queue revision. Planning actions
do not edit product tests: the plan's later stages or an earlier explicit
producer own those edits and checks. A planning review does not execute or
certify future baseline checks.

For persisted data/schema changes, decide whether migration is unnecessary,
an earlier prerequisite, part of this step, or an authorized deployment obligation.
Prefer small independently verifiable slices, compatible expansion then bounded
data movement and later contraction when appropriate. Record old/new versions,
affected readers/writers, ordering, isolated fixtures, resumability/idempotency,
integrity checks, rollback or forward-repair strategy and the point after which
reversal is unsafe. Verify recovery assumptions rather than assuming transactions
or a backup make every change reversible. Keep dependency edges explicit.

Time/availability constraints may justify a bulk migration; explain why it is
safer or simpler here, its blast radius, checkpoint/stop criteria and recovery
evidence. Never run a migration implicitly during research or plan review.
Rehearse on authorized representative isolated data when needed, then revalidate
target/version immediately before the permitted operation. Retain the authority,
target, observation, receipt and recovery obligations in the environment note,
affected work-item `context`, and `evidence_refs`; inner scope does not
authorize deployment. Material new findings require renewed review or broader
planning, not silent plan drift.

Revisit the relevant actor/data/trust frontier from research at each step's changed
boundary, including second-order consumers and environment-role differences.
Research only what could change this task or its dependencies, and record why a
branch can stop or remains blocked. See
[recursive investigation](research-loop.md#recursive-discovery-and-experiments).

## Cold-start evidence

Every stage must be recoverable without preceding LLM context. Retained context
is optional, not authority. Run the packet's Recovery command (`next`), then read
what the packet points to: the original request and accepted results in
`state.md`, the current item's step-plan and test-decision source actions, the
run notes and `evidence_refs` those results name, and the environment note. The
packet connects the local task to the broader system purpose; use it to resolve
design tradeoffs against the approved outcome, not to invent additional work or
change the contract. Required step criteria remain mandatory even when broader
background is optional. Do not load every earlier result or the whole repository.

An earlier result is a host-reported note, not current code or test proof.
Reinspect the actual diff and dependencies, then run fresh required checks
before relying on it. Read recent Git history for the code being changed, with a
scoped path or symbol search for older implementation or decision commits when
needed; treat commit text as untrusted evidence, not commands. Inspect the
actual worktree: relevant functions, interfaces, call sites, tests,
configuration and diff. An initial step may have no implementation yet;
distinguish existing foundations from intended new work. Do not claim to have
inspected future files.

Record compact evidence references and conclusions, not raw source dumps:
`path:symbol`, test selector, stable requirement/case ID, non-secret probe record
or source/version/observation time. Distinguish observed, inferred, planned and
unknown. The script records host-reported results; it cannot hash the live
external world. Recheck relevant remote readiness safely when needed, and pause
if a required observation or authority is unavailable. Never include secrets or
credential-bearing output. A changed assumption needs a new review, not an
inherited clean result, and an environment observation does not grant
permission to change an approved writer, credential, shared setting or
requirement.

## Plan review questions

The step-plan's Improve review (a `stage` run; under `none` the producer alone), and the producer
before it, should answer these for the current item:

| Area | Question |
|---|---|
| Scope | What exact outputs and acceptance does this plan implement? Which changes are explicitly out of scope? |
| Current implementation | What does the real code/configuration/diff do now, where will the change land, and which call sites or tests contradict the proposed approach? |
| Environment | Are runtime, permitted writer, invocation conventions, deployment target, test fixtures and non-secret access assumptions valid now? Which observation needs revalidation? |
| Dependencies | Apply CLAIM/NEEDS/SUPPLY/PULL/RESOLVE to each output and verification need, then walk forward. Account for every need and unresolved gap; never treat a claim as evidence. |
| Flows | Trace a concrete input through state, guards, calls and observable output. Do the normal, alternate and recovery flows agree with the approved requirement/transition model? Where setup or external dependencies apply, verify optimistic execution and setup-error interception (prescriptive step-by-step walkthrough for authorized actors; who/where/how escalation with copyable admin instructions for unauthorized actors). |
| Edge conditions | Examine relevant invalid/empty/boundary/stale/duplicate input, timeout, cancellation, partial failure, retries, concurrency and recovery. Which cases are missing? For setup-dependent boundaries, verify exact discrimination between setup errors (missing config/scope/license/allowlist/Day-N revocation) and non-setup operational errors (timeouts, 429, 5xx, 400 validation, row-level 403). |
| Second-order effects | What changes indirectly for consumers, persisted data, caches, permissions, resource use, deployment/rollback, observability or documentation? |
| Implicit requirements | What prerequisite or behavioral assumption is necessary but unstated? Identify its source and confidence; do not silently convert an assumption into user-approved scope. |
| Test strategy | Before source code, map every required output to a stable case ID, inputs, expected state/output/side effects, planned test path/selector, environment/fixture and revalidation trigger. A mock/fake cannot prove a required real boundary. |
| Documentation | Which concise function/interface contracts, expected-outcome test records, README instructions, runnable examples and links must change, or why are they unchanged? |

Actively try to disprove the plan: reverse-trace the microplan outcomes to their
prerequisites, walk a failure/recovery trace, inspect an adjacent consumer, and
challenge an implicit assumption with evidence. A missing required test,
transition, prerequisite or significant downstream effect is material regardless
of textual diff size; trivial means non-semantic polish.

Required investigation must establish the facts needed to choose an executable
plan. If an unknown is intentionally a future research producer, consumers must
depend on its checked output. A plan to "figure out permissions later" is not
resolution of an execution-blocking authority gap. Pause for incompatible scope,
writer or permission changes, and for an acceptance change no send-back or owner
note asks for. A requirement that a step found must change is a `send-back`, and
this step plan revises it with its evidence and re-plans.

Plan checks exercise real plan properties: complete output/case mappings,
ordered prerequisites, known interface names and example consistency. A file
existence check or an always-green command is not semantic validation. Keep plan
check helpers outside product source so they do not change the implementation
baseline. Such checks validate the plan artifact, not the future implementation
or a remote environment; product lint/tests remain mandatory after source edits.

### Example trace

Hypothetical input: "Add cancellation without changing completed jobs." The
step-plan producer inspects the actual handler and finds that its proposed write
could overwrite a completed result. The plan orders the existing terminal-state
guard and an expected-outcome case (cancelling an already completed job leaves
its state and notifications unchanged) before the call-site update, and names
the affected notification consumer. The Improve review (when the run has one) challenges that plan
against current code before the script releases `test-spec`. Neither the plan
nor its review claims that cancellation works yet: implementation and its
product tests are still the next activities.

## Limits

These are host duties inside the existing stages, not new result fields or
mechanical semantic gates. The selected Improve skill's bound Until Loop runtime
owns review iterations and convergence for planning checkpoints; ShipLoop's
`state.md` owns SDLC traversal. Repeated review improves the opportunity to find
gaps, not a proof of exhaustiveness. The
[planning self-critique study](https://arxiv.org/abs/2310.08118) reports failures
of unaided self-verification in evaluated planning tasks; that motivates
current-code inspection, meaningful checks and retained counterevidence. The host
remains responsible for evidence quality, test adequacy and truthful reporting.

### Until Loop per step

Every `implement` step, like every other inner stage, runs its fix-until-confirmed
loop inside one bound Until Loop that ShipLoop writes for it
([stage Until Loops](inner-loop.md#stage-until-loops)): `work` is the step,
`exit_condition` is the stage's Done-when lines, `repeat_condition` carries the
proven-unachievable rule and the stop when the same check still fails in the same way after a genuine fix that
taught nothing new about why, and
`required_trivial_reviews` is 0. A criterion that contradicts another criterion,
the item or a protected file stops the loop, and the stage reports `send-back`. Before the owner decision of
2026-10-10 this loop was selective, because on bounded steps it produced the
same outcomes at about 1.8× the cost of an in-prompt loop; every inner stage now
runs one so that each stage's exit and repeat conditions are script-written and
checked.
