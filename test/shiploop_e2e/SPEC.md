# ShipLoop E2E specification

This is the standing specification for ShipLoop's end-to-end testing. Every
E2E run, review, improvement and learnings entry is judged against it. The
harness loads this file into the reviewer and improver prompts; do not restate
it elsewhere, cite its clause IDs (S-1 ... ) instead.

## Purpose

ShipLoop is a **general software development life cycle execution engine**. It
must carry any software request, in any language, framework, platform or
domain, from intent to a verified, committed and returned change. It is never
optimized for a particular product, game, stack or host.

The E2E loop exists to verify **that engine and how it behaves**, not the
product a run happens to build. A case (a game, a hello-world, a follow-on
feature) is a probe: a small, repeatable request whose run exposes where the
engine's design holds or breaks. A run that ships a working product but
violates a clause below is a ShipLoop defect. A product defect matters only as
evidence about ShipLoop. What a probe reveals is fixed in the engine
generically; nothing in the engine may know which probe exposed it.

Each iteration: run a case on exactly what the marketplace publishes, measure,
review against this spec, fix ShipLoop generically, release and refresh the
marketplace install (see the harness rules), rerun,
record what was learned (one commit per run; before the next run or change,
read the open learning records and the full relevant Git commit messages), and update
the Run Review page with the run's data.

**History before changes (owner decision, 2026-10-30).** Before each subsequent change and commit, inspect the full
messages of relevant earlier commits, including empty learning-only commits. Recent messages and the harness's source,
comparison and record-linked anchors are starting context, not a complete history review. Search older history for the affected behavior, paths and
referenced decisions. Reflect and revise measured wins, rejected approaches, contrary evidence and unresolved questions;
explain with new evidence or an explicit owner decision any departure from an earlier decision.

Every completed unit of work gets a very verbose learning commit: what was learned, the baseline and candidate,
measurements and checks actually observed, the decision, contrary evidence, unknowns and evidence locations. Reference
the full Git hashes and contents that materially influenced it. Keep generic ShipLoop gains, E2E apparatus gains and
learning without an adopted code change distinct. Verified changes merge directly to `main`, preserving their messages;
do not create PRs or squash the learning history. A local promotion, a main merge, a release and a subsequent run of the
published build are separate recorded milestones.

**Learning when no code is retained (owner decision, 2026-10-31).** After every completed run or bounded experiment,
including a failed, interrupted, rejected, invalid or undecided attempt, the authorised operator records the learning in
the operator-owned harness/source repository. State the reproducible failure scenario, setup and commands, baseline and
candidate identities, actual quality/cost measurements and checks, decision, contrary evidence, unknowns and raw evidence
locators. Cite the full hashes and specific contents of commits that influenced the decision, including the candidate
and rollback where applicable; a bare hash list is insufficient. When no change qualifies for retention, restore the
accepted baseline, revert already committed source changes without rewriting history, and make a verbose empty learning
commit. Preserve the original commits and raw external failure evidence; rejected experiments add no retained journal
or evidence files. Read these messages before planning the next change or trial using the history search above.
The operator records this after subject/reviewer work stops, never by writing in the test product, installed package,
sealed evidence or a read-only reviewer. Missing repository/write authority leaves an explicit pending learning record.

Reviews examine the available evidence about the skill contract/format, scripts, returned prompts/templates and the
handoffs among them. They assess conformance, unexpected expectations, optimisations and material discoveries against
the generic development mission. An interaction that was not exercised remains unobserved; no finding quota applies.

## Design clauses

On 2026-10-31, the living spec reapplied the then-accepted S-7 packet-head, S-10 planning-review, and S-11
knowledge wording from `42bfd829302d7844dca81a1112f201744df3ac01` and
`2736d7cf063a8c876cb317e26a852ff2ac6f3548`. Later amendments are dated at the clauses they govern. Each
amendment applies to new runs registered against that revision. Earlier runs retain their original frozen
specifications, verdicts, and evidence.

### Mission, discovery and amendment authority (2026-10-29)

The purpose above anchors the learning loop. Both new software and changes to existing repositories must retain
traceability to authorised intent, applicable quality requirements and evidence about the delivered change. Generality
is an intended property of the engine; a qualification claim states the task families and conditions actually observed.
Quality and the current engine guarantees precede efficiency. Model profiles are evaluation parameters, not the mission.

Every run review has three independent outputs: conformance against its frozen obligations; discoveries about what
actually happened; and the disposition of those discoveries. Discovery includes unanticipated expectations, previously
unidentified optimisations, measurement defects and evidence supporting a different design position. A passing run can
reveal a material discovery. A discovery can anchor to the mission or the assumption it challenges without an existing
S-clause citation. Existing S-1..S-16 remain binding for execution until explicitly amended; raising a challenge is not
permission to change them. Direction-changing adoption remains the owner's decision.

Materiality and confidence are distinct. A material finding names the consequential decision it could change about
mission fulfilment, design, qualification, supported scope or resources, with its evidence and plausible alternatives.
A weakly supported explanation remains a hypothesis, even where the possible impact is large. Reviews complete when
their declared evidence scope has been examined and findings recorded and routed. No novelty quota applies, and no
findings is not evidence that learning is exhausted. An investigation names the smallest discriminating observation;
deferral names its reason and reopening condition. New evidence can reopen a prior decision without rewriting it.

The active spec is curated accepted guidance. Learning/decision records are timestamped append-only history, with
supporting and contrary evidence. A lesson's admission decision and its implementation/verification status are separate:
an accepted requirement can remain unmet. Candidate fixes stay within current authority; harness/measurement proposals
follow a separate evaluator experiment. Semantic judgment cannot manufacture a passing script-run check.

**Learning records and predictions (amended 2026-10-30; docs/shiploop-e2e-closed-loop-plan-2026-10-30.md, owner
decision D2).** The learning records live in `test/shiploop_e2e/learning-records.jsonl`, appended only by the harness. They
are read alongside the Git history above, never in its place. Until that file exists, the commit messages are
the only record read. A candidate change carries one prediction, registered before its first attempt runs: the measure
it is expected to move, on which case, in which direction and by at least how much. "No worse" alone is not a
prediction. The prediction's verdict (confirmed, refuted, no effect or unknown) is recorded beside the promotion decision
and never replaces it. A promoted change whose prediction is not confirmed keeps its learning record open, because the
gain is not yet explained.

New discovery-qualified reviews use `version: 2` and a fresh judge assessment bound to that review's exact bytes. The reviewer and judge
are separate fresh sessions, even when their selected models agree. `hosts.ROLE_DEFAULTS` defines the current
subject, reviewer, judge and improver profiles. For new work, the owner selected Antigravity Orchestrator (Neon)
(`antigravity` / `gemini-pro-orchestrator-neon`, pairing Neon planning with Carbon execution internally) for
subjects, independent reviewers, independent judges and improvers (2026-11-25, superseding Codex / GPT-6.2 Sol /
extra-high subjects from 2026-11-19, Codex / GPT-6.2 Astra / high reviewers/judges and Codex / GPT-6.2 Sol / max
improvers from 2026-11-19, GPT-6.1 Sol max improvers from 2026-11-15, and GPT-6 Astra high reviewers/judges from
2026-11-08; explicit overrides such as `--host codex` for Sol `xhigh`, `--improver-host codex` for Sol `max`,
`--improver-host claude` for Sonnet 5.5 `max`, `--reviewer-host codex` / `--judge-host codex`, and the Antigravity
`--*-model orchestrator` alias resolved via `SHIPLOOP_E2E_ANTIGRAVITY_ORCHESTRATOR` or
`hosts.ANTIGRAVITY_ORCHESTRATOR_MODEL` remain available).
This is an owner preference, not a measured model improvement.
Explicit role choices override that default; without an override, resumed runs retain their recorded identities.
Frozen registrations and historical evidence are not relabelled; continue existing strict epochs on their original pinned
harness checkout. The explicit Grok-only audit remains available. The scripts record requested identities separately
from any observed identity; unavailable served identity is not invented.
Historical reviews remain readable but do not establish the new discovery/judge requirements.

Strict comparison uses `promotion/5`. Registration precedes dispatch and binds the ShipLoop builds, drivers, unique
attempts, case obligations, applicable scorer and evaluator inputs (including this spec and nested evaluators). Each
attempt separately records the product it delivered; generated products are not assumed identical across attempts.
Required unknowns never count as successes. Known trustworthy violations remain visible alongside unknowns. Budgets
require usable measurement evidence. Candidate construction precedes registration; a later candidate needs its own
qualification evidence. A/A calibration and model-only comparisons can intentionally share a build, with purpose
declared in advance. `promotion/4` remains historical diagnostic behaviour, not the strict epoch qualification path.

A registered follow-on binds one reviewed predecessor per case, shared by both arms. Its exact run receipt,
clean delivered commit/tree and five passing semantic checkpoint dimensions are frozen before dispatch.
Restore committed files and history from that receipt's delivery bundle; do not inherit ignored runtime caches
or mutable prior Git configuration. Recheck the source around restoration and bind the copied commit to the
invocation/result and final qualification. Missing, changed or unqualified predecessors cannot launch or qualify.
Final ancestry is proved from the receipt-bound delivery bundle, not mutable live Git metadata excluded by the receipt.
The receipt binds the existing selected-run manifest and its contained run evidence, including state, spec, review and
adjacent workspace return records. Changing those inputs after sealing must change or invalidate the receipt even when
the run lives outside the product checkout. Unbound historical reports remain diagnostic; registered predecessor and
follow-on deliveries require bound selected-run evidence.
Ordinary unregistered continuation keeps its existing behavior.

The stepwise epoch controller records every dispatch before launching and seals its evidence afterward. A resume is a
session of its logical attempt; a restart is a new attempt. Lost launch receipts leave an explicit unknown state, not an
automatic retry. Detailed review feedback is recorded as exposure. Changes to the mission, scorer or requirements take
effect between comparisons; incompatible regrading appends a new interpretation instead of rewriting original evidence.
An epoch can finish with a rejected candidate or an undecided comparison and still yield useful learning. Publication
and live/hosted qualification remain separate actions and claims.

**S-1 Scripts own the graph and the state.** ShipLoop's scripts decide which
stage is next, which action is legal, what was accepted, and what the run's
state is. The model never walks the graph, never decides that a stage is done
on its own word, and never edits run state. State lives in files the scripts
write (state.md, results, receipts), so it survives any loss of conversation.

**S-2 Scripts return prompts; the model does one step.** Each script call
returns the prompt for exactly one step. The model executes that step and
reports back through the one callback the packet names. The model is a
library call that does the work and reports done.

**S-3 The skill knows the scripts are authoritative.** SKILL.md and the
reference cards tell the model how to invoke the scripts and to follow what
they return. When a card and a script disagree, the script wins, and the
disagreement is a defect to fix.

**S-4 The script interface is small and uniform.** A step is started, recovered
and reported through a few fixed verbs with printed, exact argument values.
The model copies commands; it does not assemble them. A step that needs the
model to write shell glue (heredocs, JSON built by hand, `git commit`, `mv`,
`mkdir`) is a mechanical step the script should own.

**S-5 Mechanical work belongs to the script.** Anything a script can decide
from observable state (Git setup, directory creation, contracts, commits of
declared or recorded changes, archive and restart, reruns of recorded checks)
is done by the script. The model supplies only judgment: what to build, what
the review found, what the message says.

**S-6 Every packet stands alone.** Context may be cleared, compacted or lost
between any two calls. Each packet carries everything its step needs to be
executed correctly: the goal, the exit criteria, the rules that apply to that
step (stated once), the callback and the recovery command. It does not rely on
earlier conversation.

**S-6 is a main tenet of ShipLoop (owner decision 2026-10-07).** Assume the previous stage's context is gone before the next stage
runs. Each packet therefore restates, for its own stage, how the stage is meant to operate and how its result will be checked and
reviewed, even when earlier packets said the same; repetition between packets is grounding, not waste. Only repetition inside one packet
is waste, and "stated once" above means once per packet. A proposal to shorten, merge or move packet text or ledger records is judged by
this test: a model holding only the next packet knows what to do, how it is checked and where the run stands. The evidence base: after
each of the 5 compactions in the 2026-10-06 Grok run the model's first call was to re-read the current packet. A change that moves
grounding out of the packet, into a file the packet merely names or into a record the model has to find, fails S-6 unless a
clear-the-context probe at a stage boundary and inside a stage shows no redone work.

**S-7 Normal packet emission prints the complete saved body.** ShipLoop prints the saved packet body followed
by its closing line at every packet size and state. Normal emission uses the same form at every length.
Producer packets carry an early saved-file locator and instruct the host to open the file before acting when
output is truncated, elided, or missing its closing line. A visible closing line establishes the tail and can
survive middle elision. Existing per-field summaries, durable references, and the short started-Improve
packet’s two-instruction contract still apply. S-6 governs required grounding and context-loss recovery.

Prospectively reconciled 2026-11-08 to the owner’s 2026-11-07 instruction in
`6116b91ee95143e8d8b387e8be84df338289c053`, superseding the length-based print rule in
`11f5a5b9316ce9f2584e945afe398f0d6a0f02a4`.

**S-8 The engine is product- and technology-agnostic.** Scripts, stage prompts,
packets, SKILL.md and the general reference cards state rules in general terms
of the SDLC (state, owners, checks, boundaries, delivery), never in terms of a
game, product type, language, framework or host. A concrete product or
technology may appear only as a clearly labelled illustration ("for example
..."), never as the rule itself, and illustrations should vary rather than
repeat one domain. Technology-, platform- and tool-specific facts live in
reference or catalog files (`references/platforms/`, stack notes, tool
catalogs) that act as cached knowledge the packet points to. Script code
that must know a tool (for example, how a test runner reports counts) keeps
that knowledge in one catalog, not scattered through the logic.

**S-9 A passing script-run check is the evidence.** Progress and completion are
confirmed by a test or command the script runs and records, never by the
model's own judgment. A check that ran nothing is not a pass.

**S-10 Loops iterate until their exit condition is met.** Quality, test and
review loops (Until Loop) run until a stated, checkable condition holds, with
a frozen contract the script writes and iterations the script counts. Except
for the carve-outs below, there is no iteration cap; a loop ends on its
condition, a true blocker or a user stop.

**S-10 carve-out, owner decision 2026-10-04** (Backchain). The owner's request
and the Luna 1.16.1 battleship run were the basis for the one-cycle gate and
the relaxation of S-9 and S-10 for this child.

The run option (state option `backchain_passes`) has the default
`backchain_passes: none` since the 2026-11-15 amendment below; until then this sentence
said it retains the default `one`. At `plan`, the host may omit the whole `plan`/`draft`
Backchain child. The planning guide's dependency audit is required on both
routes. The plan result's `summary` states the route taken and why. Evaluate
the audit on its own evidence.

Explicit `--backchain-passes converge` requests the whole child at `plan` with two
consecutive distinct complete trivial/no-change dependency reviews (superseded 2026-11-15 by
the owner's decision recorded in the amendment below: converge runs Backchain's default gate,
which completes at the first trivial review).
`--backchain-passes none` uses the audit route at `plan` without a whole
`plan`/`draft` child (superseded 2026-11-15: `none` offers no audit and no repair child either).
A material finding from a read-only `review`/`audit`
may lead the stage owner to request one `repair`/`revise` within authorized
edit bounds. That child uses the one-cycle gate in `one` and `none`, and the
two-review gate in `converge` (superseded 2026-11-15: Backchain's default gate, as above).

The one-cycle gate sets `required_trivial_reviews: 0`. The child may finish
on the first accepted report that satisfies the exit condition, including a
nontrivial report after repairs. A complete dependency review/fix/check cycle
repairs its findings within authorized edit bounds and satisfies the planning guide's
Outcomes rule for every `Confirm by` clause on a step it may change. Cite the
passing structural `backchain-check` receipt on the final graph and save
final candidate-specific domain evidence. For either gate, an open gap
keeps the child running while authorized work remains. A true blocker or user
stop ends it incomplete. The exit condition governs completion without a
numeric pass ceiling.

On the scripted native route, Backchain freezes the child contract and binds
the structural and evidence checks. Until Loop owns child progression and
termination. S-9 applies to the structural check (unique ids, resolved
suppliers, acyclic, no orphan discovered step). The host judges semantic
adequacy. Before reporting a requested child complete, retain its exact
`complete` receipt, final candidate identity and domain evidence. ShipLoop
owns parent acceptance and lifecycle state. Item a02 remains open for the
discrepancy between the plan packet's host-copy instruction and the native
script's contract freeze.

The inner stages' Until Loops
(amended 2026-10-11: before the 8-stage inner loop, the quality and test loops) are
not covered, nor are Improve loops except as the next carve-out says; their
no-cap rule stands. Basis: in the Luna max
battleship run (skill-craft 1.16.1) the two Backchain loops took 213 of 647.5
planning minutes; the plan loop's passes 2 to 5 each reported a non-trivial
finding of confirmation level or wording (no edge, goal or supplier changed),
passes 6 and 7 changed nothing, and no later packet names the plan graph.
Record: docs/shiploop-fast-planning-plan-2026-10-04.md.
Amended 2026-11-15 (docs/backchain-efficiency-journal-2026-11.md, Round 10). From Backchain
0.7.0 the child's start contract is script-written: ShipLoop's spec and plan packets name
Backchain SKILL.md step 1's `prepare`, with `--run` the printed Backchain planning run
directory and the `--passes` the marker line names, and then `freeze`, which writes the
contract for that gate, so open item a02 is closed for this
loop and its contract no longer leaves S-4, S-5 and S-12 unmet. A gate-0 complete packet whose
last report is non-trivial is accepted: `freeze` writes `required_trivial_reviews: 0` for the
`one` marker, and Backchain's toolkit test completes a one-pass run whose cycle repaired the
candidate. Owner decision, 2026-11-01: `--backchain-passes converge` no longer restores two
consecutive trivial reviews; it runs Backchain's default gate, which completes at the first
trivial review. Its marker line had not reached a printed packet since 0.7.0, so converge runs
already ran that gate; 0 of 18 confirming reviews in two Backchain studies changed anything.

Prospectively amended 2026-11-08 under the owner's explicit choice,
"Keep the separate planning review optional," for future default runs with
the dependency audit and route explanation still mandatory. The exact question,
answer and evidence locator are retained in this amendment's commit message.
The October 4 decision set the one-cycle gate
(`9747d7690d4cea4621c1706c60ec03c84fec4a54`).
`4c2a8a98453e4aa2e8b2397962f785221e19b20a` recorded optionality as shipped
behavior. `39af8ce04222fb49aa6d612e08b4dbabd73e5db3` records the native
contract freeze and explicit converge markers. This amendment applies to new
runs registered against this revision. Earlier frozen obligations and verdicts
retain their original interpretation.

Amended 2026-11-15, owner decision. After the Backchain value study the owner said "Those gains
are so small that they're not worth actually including Backchain at all at this point", then
"Not by default", and chose "No child calls" for the scope. So the default is
`backchain_passes: none`, and `none` offers no Backchain child at any stage: no whole
`plan`/`draft`, no read-only `review`/`audit` and no `repair`/`revise`. The planning guide's
dependency audit stays required, and the record-only structural `backchain-check` stays printed.
`one` and `converge` keep the child, its gates and the obligations above as opt-ins chosen at
`init` or `workspace start` with `--backchain-passes one` or `--backchain-passes converge`. Basis: `docs/experiments/backchain-value-20261115/RESULTS.md`. On
Grok 4.6 xhigh, Sol 6.1 medium and Sonnet 5.5 high it found no meaningful plan-quality edge, at
10-15 times the tokens, on cases near the score ceiling, so Backchain's value on harder planning
is unmeasured. This amendment applies to new runs registered against this revision. Earlier
frozen obligations and verdicts retain their original interpretation.

Amended 2026-11-16, owner decision. After the premise review
(`docs/backchain-efficiency-journal-2026-11.md`, Round 15) the owner asked "If there's little to no
benefit, shouldn't we just retire the whole thing?", answered "Yes, go ahead" to retiring Backchain with
no live round, and confirmed "You have the waiver for a live ShipLoop run no live round". The Backchain
skill is retired, and with it the run option: no run records `backchain_passes`, `--backchain-passes`
no longer exists, and a saved run that records the option is refused with the fresh-run hint. No stage
offers a Backchain child, so the opt-ins `one` and `converge`, and every obligation above that applies
to a Backchain child (its gates, contract, receipts and resources), no longer apply to new runs. What
stays required is what `none` already printed: the planning guide's dependency audit at every Backchain
stage and the record-only structural `backchain-check`, whose plan graph format is now the guide's
"Plan graph format" section. This amendment applies to new runs registered against this revision.
Earlier frozen obligations and verdicts retain their original interpretation.

**S-10 carve-out, owner decision 2026-10-05** (reconciled 2026-10-29 to the
later accepted review schedule). The run option (state option `planning_review`)
is selected with `--planning-review stage` or `--planning-review none` and recorded in
`state.md` at `init` or `workspace start`, never changed afterwards; a saved run without it is refused.
The default remains `stage`. In `stage`, `spec`, `test-strategy` and `plan`
start Improve children, and `step-plan` does so for the first work item and an
item sent back for replanning. `none` omits those planning reviews. `test-spec`
has no Improve child: its own loop and the later script-run checks remain.

In every mode, a changed step proceeds through implement, test and document,
then an Improve review of that step's code, tests and documentation before its
commit and the next step. A document result with `changed: false` starts no
review. This replaces the earlier implement-stage and once-per-work-item review
placements. `system-test-author`, `release-plan` and the last `reflect-and-revise`
retain their Improve reviews in every mode. Source: the owner's per-step design
in docs/shiploop-review-after-tests-design-2026-10-27.md, section 2b-2, landed in
`ddaf9076`; the first-item schedule is recorded in `f368dfa2`.

Each Improve child ends on the first pass that finds only trivial changes or
none. A material or unresolved pass continues; no iteration cap is added.
This is the owner's 2026-10-20 decision (`5e377ff7`), superseding the earlier
two-trivial-pass setting. The vendored Until Loop runtime carries only the
owner-approved adaptations recorded in `skills/improve/runtime/until-loop/PROVENANCE.json`
(`19c718213` TTY/`--input` guards, retired-phrase cleanup, and 2026-12-07 CLI
stdout instruction de-duplication plus `<= 8,500` B cold-field spillover while
leaving `--receipt` and transition semantics unchanged). Backchain and inner-stage
loops keep their own contracts.

Under `none`, planning results receive the producer's confirmation rather than
an Improve second look. Structural gates, requirement/decision ID retention,
test-case ID checks, the test stage's baseline and candidate checks, mutation
checks, affected-command reruns and system checks still run. Those mechanical
checks do not prove completeness of criteria or independence of test oracles.
The plan child's experiments and stopped-child reconciliation are absent; the
first changed step's document review is normally the first Improve child.
The Improve card is therefore selected at startup even in `none`.

The original comparison evidence remains in
docs/shiploop-planning-review-plan-2026-10-05.md. It did not establish an equal
rate of defect escapes with planning reviews omitted. The owner's 2026-10-28
decision in docs/shiploop-planning-speed-and-caps-plan-2026-10-28.md makes
planning time an observation, never a budget or target. These accepted schedule
changes do not themselves establish a quality or efficiency improvement, and
this reconciliation does not rewrite earlier runs' frozen obligations.

**S-10 carve-out, owner decision 2026-10-10.** (amended 2026-10-11: the 8-stage inner loop; amended 2026-10-24:
the refused-run cap, the send-back cap and the keepalive release are removed; amended 2026-10-28: the genuine-fix
count becomes a criterion, so no count remains.)
- **Anchor.** The owner's ruling that the caps should be "much higher, more like 7 and 11", superseded on 2026-10-24
  by "Remove any other artificially imposed limits by our scripts": ShipLoop runs everything in a single context with
  no limit on turns. On 2026-10-28 the owner chose a criterion over the last count, the seven genuine fix attempts,
  in line with their 2026-10-11 rule "I want the thing achieved, I don't care how many loops".
- **The model's stopping rule is a criterion** (`shiploop_stage_spec.STUCK_FIX`; `test/shiploop-stage-spec.test.py`
  pins every prose copy to its anchor and refuses any count). In the step exit criteria the model applies (the
  implement duty, implement's loop contract and the step loop; the chain step contract was a fourth copy until 2c-2
  retired the chain), the same check still failing
  in the same way after a genuine fix that taught nothing new about why ends the stage as `send-back`. No script
  judges it.
- **Removed 2026-10-24.** No count of refused runs stops `done` (the packet still prints the tally); no count of
  send-backs refuses a `send-back`; no count of keepalive continuations without an accepted result releases a turn;
  the test stage, the mutation check and the lint pass have no whole-run time budget, and the lint pass no file-count
  cap. Each command keeps its own hang guard (a per-command timeout), which stops that command, never the run.
- **What is not capped.** No loop is capped. The Until Loop that runs the iterations keeps its frozen contract, its
  counted iterations and its stated exit and repeat conditions, with no iteration limit. An iteration that keeps
  making progress is never cut short. Every inner stage's Until Loop, the Improve loops and the Backchain child are
  unchanged.
- **Basis.** Until 2026-10-10 the refused-run cap was 7, the fix-attempt cap 3 and the continuation release 14; from
  2026-10-10 to 2026-10-24 they were 11, 7 and 22, and a work item had two send-backs. Record:
  docs/shiploop-packet-concision-2026-10-10.md ("Open") and docs/shiploop-run5-batch-journal-2026-10-24.md.

**S-11 Knowledge is retained in the repository.** The product's knowledge home
has three living files under `docs/shiploop/`:

- `spec.md` holds requirements and acceptance criteria with stable `R-<n>` IDs;
- `environment.md` holds runtimes, commands, access, harnesses and suites, test-ID
  conventions and the standing release/rollback procedure;
- `architecture.md` holds structure, interfaces, boundaries and stable
  `AD-<n>` decisions, including real-boundary checks a local test cannot prove.

The spec and architecture remain separate concerns. Neither may lose an ID
from an earlier committed version: a requirement or decision that no longer
holds moves under `Retired` or `Superseded` with its reason. The existing gate
checks an uncommitted drop before the stage or Improve commits it; a drop an
Improve review has already committed remains a known gap (recorded in
docs/shiploop-architecture-file-journal-2026-10-10.md).

Plans, work-item context, step results and test cases are carried by the run's
script-owned state and hand-offs. Cross-run knowledge is incorporated into the
living files, and the delivered product and knowledge end committed so the next
run builds on them. Separate feature-spec folders, their index, a handoff-retire
commit, `test-strategy.md` and a knowledge-home `README.md` are no longer required,
written or named as current inputs. Existing copies are left in place. Their
still-useful content belongs to the named living-file consumer; removal of an
artifact is not permission to discard required knowledge.

At a knowledge close, the script's `knowledge_home.SECTIONS` names the sections
it checks in the three files. A missing or empty section produces a counted
`ShipLoop knowledge notice: ` line for that file, not a refusal. Notices and
follow-on retention evidence remain observations; their absence does not prove
semantic completeness.

Reconciled 2026-10-29 to the owner-approved consumer contract in
docs/shiploop-consumer-contract-2026-10-11.md, section 0A.3, and its landed
removals in `589bc03e`. This supersedes the earlier four-file and feature-folder
lifecycle; requirement/decision retention and committed delivery remain binding.

**S-11 status recovery, owner decision 2026-11-01.** A document-stage
protected-spec refusal can use its named `send-back` callback to return the
same work item to step planning. In that returned plan only, existing current
implementation and verification statements may be reconciled against observed
code and actual check receipts. Requirement intent, stable IDs, dated history,
and deferred scope remain protected; a check that has not run remains unverified.
The return retains prior work and results, then revalidates the affected step
and reviews its corrected code, tests and documentation before accepting it.
Normal step planning does not gain general ownership of the spec. This uses the
existing send-back, plan, check and review path; it adds no stage or receipt type
and does not exempt a material or unresolved finding from S-10's Improve loop.
The owner explicitly selected "Repair through send-back planning" after the
document callback and planning-authority conflict was demonstrated. This is
prospective authority for that repair, not evidence of implementation or a
regrading of an earlier experiment.

**S-12 One implementation of each mechanism.** A mechanism (committing, loop
contracts and starts, receipts, identity, privacy screens) has one code path
that every caller uses. New features extend it rather than copying it; old
formats are refused, not shimmed.

**S-13 Everything is generic.** Fixes address the ShipLoop behavior a run
exposed, never the probe's product or platform. A fix is stated, named and
tested in general terms; its tests use neutral fixtures, not the probe's
product. A case's specifics (its prompt and product checks) stay in the
harness's case catalog.

**S-14 Unattended by default.** Every implementation and every test case assumes
ShipLoop runs unattended: no person is watching, nothing is typed on standard
input, and no prompt is answered. The scripts never read a terminal or wait
for input; hosts and checks run with standard input closed. When a step meets
an open question, it takes a stated, recorded default (an assumption the
handoff reports) instead of waiting. When a step needs something only a person
can supply (a sign-in, a grant, a physical observation, an authority the run
does not hold), the run records it as an open item, continues with everything
that does not depend on it. Only when the run truly cannot proceed without the
person does it prompt them: it ends its turn with the question (the
`awaiting` route) and the command to resume, stating why no default would do.
It never blocks on standard input and never asks as a first resort (owner,
2026-09-27). Exception (owner, 2026-12-08): an input the request depends on
that only the user can supply, and that the request does not say how to do
without, is asked for at discovery, once, before anything is planned
(`needed_inputs`); the run waits for the reply.

**New graphical UI direction, owner decision 2026-11-05 (S-8, S-13, S-14).**
For a new graphical interface with no established product identity or different
requested visual direction, use the light, expressive visual profile in the UI
platform reference as the design starting point. The owner selected the light
Gemini-like direction after rendered comparisons and explicitly chose "Default
for new UIs". Record concrete task-specific choices through the existing design
decisions and criteria; this is neither a fixed layout nor a required toolkit.
Explicit requested visual constraints take precedence; preserve an existing
product's accepted identity even without design documents, including new screens
within that product, and respect the target platform's conventions. The default
fills unspecified choices only. Existing responsive, dark-theme, interaction,
accessibility and rendered-verification obligations remain in force.

This requirement changes the expected design starting point of new no-style UI
runs prospectively. Earlier frozen runs retain their original obligations.
The owner's direction is not evidence of comparative quality, reliability or
efficiency gains: those claims still require the existing comparison contract.
Conformance must be observed on the source actually tested, with different-style
and existing-product guards; no script, floor, baseline or loop policy changes.

**S-15 The user can follow the run without the model composing status.** What
the user sees about progress is rendered by ShipLoop's scripts from saved
state: a short status at every step and, at milestones, a narrative of what is
achieved, what is happening, what comes next and the observed pace. Each
accepted step states its own one-line headline for that narrative. Where the
host displays hook output, a hook shows it; everywhere else the model shows the
script's text as written, once per milestone. The model never composes,
paraphrases or estimates progress itself, and never repeats unchanged status
(owner, 2026-09-27).

**S-16 One term per concept.** A model reads one packet at a time, cold, so two
names for one thing make it guess, and so does one name for two things. Every
packet, duty, refusal, reference and test uses each term in the one meaning
ShipLoop's glossary (`skills/shiploop/references/glossary.md`) defines. A
renamed term changes everywhere in one commit, with the glossary updated and
the old term added to its retired list, so it never returns as a live
synonym. A change that evolves a term says so in its commit and change note
(owner, 2026-10-24).

## Change admission

No change is planned, let alone made, before its negative consequences have
been sought out and addressed. Every change to ShipLoop, to its skills and
cards, or to this harness goes through these steps, in this order, recorded in
the plan item and summarised in the commit message:

- **Adversarial evaluation first.** Before the change is planned, attack it:
  argue the case against it as a hostile reviewer would. At minimum ask how it
  could:
  - weaken any clause S-1..S-16, including ones it does not target;
  - break another style, host, language or platform than the one that
    motivated it;
  - fail silently, or pass the tests while failing a live run;
  - add model-written glue, host refusals or recovery dead ends, or wait on a
    person in an unattended run (S-14);
  - enlarge printed or filed packet text, or context over a whole run;
  - leak or commit secrets, touch user work outside the run, or change the
    user's repository or history unexpectedly;
  - break saved runs, existing callers, tests, adapters or catalogs that pin
    today's behaviour;
  - cost more turns, time or money than it saves;
  - be gamed: make a metric improve while the behaviour gets worse.
  Each consequence found gets a disposition: **mitigated** (how, and how the
  mitigation is tested), **accepted** (why the cost is worth it, and which
  clause asks for it), or **change rejected**. A change with an unaddressed
  consequence is not planned. The evaluation must name concrete scenarios;
  "no risk" without a scenario considered is not an evaluation.

- **Anchor**: the clause or clauses (S-n) the change serves, and the run
  evidence that motivated it (run, metric, transcript line). A change with no
  anchor is not made; if it is still wanted, this spec is amended first, in its
  own commit, stating why.
- **Non-regression**: which clauses and existing behaviours the change could
  touch, and why it does not weaken any of them. "Removes duplication" or
  "shortens a packet" must say which obligation, check or safeguard is kept and
  where.
- **Nomenclature** (S-16): the terms the change adds, reuses or retires, each
  checked against the glossary. A new term for a concept the glossary already
  names, or a second meaning for a glossary term, is not admitted. A rename
  updates the glossary and its retired list in the same commit.
- **Evidence**: the hermetic tests that prove the statement, plus the E2E
  suite that confirms it live (see below). A change that alters behaviour on
  purpose names the behaviour, the clause that asks for it, and the runs whose
  results it is expected to change.
- **Purpose** (added 2026-10-30; S-13): in a qualified iteration, a candidate
  is registered only after its purpose check. No line it adds names a probe's
  product (a curated list of each case's product terms). It applies exactly one
  learning record. A fresh review, which sees only the record, its anchor
  clause, the prediction and the diff, finds that every hunk serves that
  record. A candidate that fails is rejected before any run.

A reviewer (or the review step of `iterate.py`) rejects a change whose anchor
does not hold or whose non-regression statement is missing or contradicted by
evidence.

## E2E suites: depth before breadth

End-to-end testing is organised as suites, so one style of work can be iterated
on quickly before the breadth of everything is checked.

- **Case**: one repeatable request with its product checks (`cases.json`).
  A case's request is either inline in its entry (`prompt`) or in a file the
  entry names (`request_file`, a path inside the catalog's folder, such as
  `requests/cloudybot.md`). The harness reads the catalog only through
  `boundary.read_catalog`, which puts a request file's text, byte for byte, in
  the case's `prompt`, so the catalog as read carries every case's request as
  its prompt.
  Cases are grouped by **style**: the shape of software and delivery they
  probe (for example: a browser UI over an HTTP service; a command-line
  tool over files; a stateful service with concurrent writers; a follow-on
  feature in an existing repository).
- **Focused suite** (depth): the cases of one style, run repeatedly while a
  change is developed for the behaviour that style exposes. It is the tight
  loop: run, measure, fix, rerun, one style at a time.
- **Breadth suite**: one case of each style it names, run once each: today
  `web-service`, `cli-files` and `stateful-service` (`styles` in
  `suites.json`). It is the generality gate for those styles: a change that
  improved a focused suite is not "general" (S-13) until the breadth suite
  shows no regression in any of them. It does not cover `smoke`, which
  `hello` covers in its focused suite and as the batch gate, or
  `parallel-graph`, whose cases have no qualified passing baseline and stay
  opt-in (`--case`), or `hosted-platform`, whose cases deploy to a real hosted
  org and need the owner's go for each deploy, or `brownfield`, whose cases
  (`user-listing`, build step 6, and the `ticket-assignment` pair, 2026-10-28) have not run live, so it has no baseline. A style joins breadth once its focused suite has passed
  (Promotion); until then the breadth claim leaves it out by name
  (amended 2026-10-16: the claim said every style while breadth held three
  of five).
- **Promotion**: work on a style stays in its focused suite until that suite's
  acceptance holds (every verdict passes, reliability and cost no worse than
  the style's baseline); then the breadth suite runs before a release is called
  good. A style whose focused suite has never passed has no baseline and is
  not used to judge other changes.
- Each suite records its own baselines (per case: verdicts, turns, cost,
  sessions, cancellations, glue, ShipLoop failures) so a run is compared with
  the same case's history, never across styles.
- **A hosted-platform run's prefix (added 2026-10-25).** The owner asked for a Haiku 5.5 Battleship run published to org
  `de`, which already holds a kept `SLBattle` app. A hosted-platform case names everything it creates with its catalog
  prefix, and its preflight, guard, checks and cleanup act only on that prefix.

  `run.py --platform-prefix P` renames the prefix for one run, everywhere the case names it: the prompt, the checks,
  the platform commands and the guard. So a kept app of the same case stays untouched.
  - P must not share a beginning with any case's prefix, ignoring case. Otherwise that case's preflight, guard or
    cleanup would take the run's items for its own, or the reverse.
  - A resume keeps its run's prefix.
  - It does not go with `--suite`, or with `--seed-at`, because the seeded product carries the case's own names.
  - The case digest (`boundary.case`) is of the renamed entry. So arms under different prefixes are not compared.

- **Case adapters and run evidence (added 2026-10-30).** The E2E facility improves ShipLoop as a generic software
  development tool. Selected cases and their adapters supply domain facts, prerequisites, commands, product checks and
  target cleanup. The common loop runs those contracts, records evidence and compares builds; it does not acquire the
  selected product's rules. A passing case supports only the coverage it actually exercised (S-8, S-13).

  Platform checks receive `E2E_PLATFORM_DIR` before cleanup. An adapter may retain observations there, label their
  `builder`, `final` or `product_at_stop` phase from `E2E_CHECK_PHASE`, and print receipt paths and SHA256 in its check
  output. The runner retains ordinary final-check output and bounded informational check output in the run result.
  Command wrappers use the operator's PATH and the existing real HOME; changing the model's PATH does not select a
  different runtime inside a wrapper. Phase labels corroborate timing; they are
  not a security boundary. Actual command events remain necessary to establish builder invocation. A final check does
  not prove that the builder ran it, and `product_at_stop` remains informational (S-11). An adapter must state what its
  receipts bind and what is unknown; a local source fingerprint alone does not establish deployed-byte identity.

## The promotion contract (added 2026-10-25)

Anchor: the owner's directive of 2026-10-25 (the E2E loop drives a self-improving ShipLoop), the final verdict on the loop's
design (`docs/shiploop-e2e-loop-recommendations-2026-10-25.md`, R1 and R16, Astra at max), and the owner's eval priority:
quality first, then tokens, then time.

A candidate change to ShipLoop is promoted, dropped or left undecided by one scripted rule, `promotion.py`, contract id
`promotion/4` (it was `promotion/1` until build step 2, `promotion/2` until build step 3 and `promotion/3` until build
step 8). It reads scorecards (`scorecard.py`, `scorecard/6` since 2026-10-26) of a control arm and a candidate arm. Changing the rule takes a new id,
and two decisions are compared only under the same id.

- **Pre-registered.** Before the runs, a registration file names:
  - the cases;
  - which are *regression* cases (established requirements, which must not fall) and which are *capability* cases (being
    improved);
  - the primary efficiency metric and its tolerance;
  - any budget.

  A registration written after a run it judges is refused: the decision is UNDECIDED.
- **Coverage and evidence.** Every registered case needs a card in both arms. A floor the registration requires that is
  null on a card leaves its case's quality unknown. By default the required floors are accuracy and fidelity; enterprise
  has no measure yet, so it cannot be required. Either gap makes the decision UNDECIDED; it is never read as a pass.
- **Quality first.** A case's quality is the share of its launched attempts that met every measured floor. Stops and
  resumes are attempts too.
  - If a regression case's share falls, beyond its tolerance, the decision is DROP, whatever else improved.
  - If a capability case's share rises, the decision is PROMOTE, with the costs stated: a demonstrated quality gain wins
    even when it is slower or dearer. The one exception is a pre-registered budget the candidate exceeds, which is DROP.
  - A capability case that falls, with no gain elsewhere, is DROP.
- **Then efficiency, only at equal quality.** The primary metric is all-attempt cost per successful case, where cost is
  the registered measure: tokens once the scorecard has them, otherwise cost in dollars, turns or minutes.
  - It is compared within a case, and only on cards whose validity says they are comparable.
  - The candidate is PROMOTE when it is lower beyond the tolerance, and DROP when it is higher beyond it.
  - Otherwise it is UNDECIDED: an inconclusive optimisation is neither shipped nor discarded on this evidence.
- **No model judgement enters** (S-9). A judge's findings may propose checks, never a decision.
- **Required evidence and validity (amended 2026-10-25, build step 2; R2 and R3 of the final verdict).** The contract is now
  `promotion/2`, reading `scorecard/2`. Unobserved required evidence never passes. Contamination voids only the claims it
  touches.
  - *Floors.* Each floor is `pass`, `fail`, `unobserved` or `not_applicable`. **Requiredness belongs to the case**
    (`cases.json`): a case that declares hidden acceptance requires it. A declared acceptance that was not observed makes
    the accuracy floor `unobserved`, not a pass, as `scorecard/1` had it. Mutation stays a record until its own step.
    Enterprise is `not_applicable` until its rubric exists.
  - *Fidelity's deferred acceptance items (amended 2026-10-26; card `scorecard/5`).* Product-acceptance may defer an
    item to a later stage (`unverified`, each entry with its `due_stage`). The reader takes the latest accepted result
    that carries the list, and an entry is identified by its requirement and outcome.
    - An entry still on that list is open, and the floor is `fail`. That includes one due at a stage that never ran,
      since ShipLoop carries it to the handoff.
    - An entry whose due stage was accepted later without restating the list is unknown, and the floor is `unobserved`,
      never a pass. Runs before ShipLoop's restatement rule (inner-loop, `d84d30a9`) look like this: release-verify
      settled hello's R-1 in prose only.
    - An entry a later restatement drops was settled there.
  - *Validity.* There are three dimensions, each `valid` true, false or null, where null means not observed and is never
    valid:
    - **correctness** is false when a check changed the delivered tree. It is null when the run overlapped others while
      writing shared `/tmp` names, since shared state can't be ruled out, or when the delivered tree can no longer be read.
    - **attribution** is false when hosts or host builds were mixed.
    - **timing** is false when the run overlapped other runs, was resumed, mixed hosts or builds, or left listeners alive.
      It is null when any of those was not observed.
  - *Coverage.* A registration may name how many attempts each case expects. An arm with fewer is missing evidence, and
    the decision is UNDECIDED.
  - *What the decision reads.* A case's quality is taken only from cards whose correctness is valid; any other card
    leaves that case's quality unknown. Efficiency was compared only on cards whose timing and attribution are both
    valid; build step 8 splits that by metric. So a run that overlapped others still counts as evidence of quality, and
    never as evidence of speed.
- **The evaluator boundary (amended 2026-10-25, build step 3; R13 of the final verdict).** The contract is now
  `promotion/3`, reading `scorecard/3`. Grading stays outside the candidate's control.
  - *Fingerprints.* A run records `boundary` in `result.json` when it is graded, and a regrade records its own. It holds
    a digest of the bytes of each of these:
    - `evaluator`: the harness's code, `test/shiploop_e2e/*.py` and `*.cjs`;
    - `oracle`: `checks/` and `fixtures/`, excluding generated Python caches. Qualification and calibration freeze the
      same fixture bytes, so an input edit invalidates the comparison even when the case entry itself is unchanged;
    - `case`: the case's entry in `cases.json` as `boundary.read_catalog` reads it. A request kept in a file
      (`request_file`) is in that entry as its prompt, so the `case` part covers the request's text wherever it lives.

    The candidate's digest is `versions.plugin_sha256`, the plugin tree the host loaded. The card carries all four.
  - *One evaluator per comparison.* Every attempt of a case, in both arms, must carry the same evaluator, oracle and case
    digests. A card without them, or two that differ, makes the decision UNDECIDED. So a harness or oracle change is an
    experiment of its own, never part of a candidate's. `arms.py` compares slice bytes, not graded results, and is not
    covered yet.
  - *Held-out files.* A case's held-out files are:
    - its acceptance module, `checks/<module>.py`;
    - the files its acceptance block names as `calibration`. For Checkers that is
      `test/fixtures/quality/reference_checkers.py`, a correct implementation.

    `held_out_seen` also counts the event lines that name a calibration file. If a run's events name a held-out file,
    the checks folder or the case catalog, its result is not independent evidence, and its correctness is null.
  - *The improver (`iterate.py`).* It may change only the candidate:
    - `skills/shiploop/` and `changes/shiploop/`;
    - ShipLoop's own tests: `test/shiploop-*`, the `test/shiploop_*` helpers, `test/fixtures/shiploop-*` and
      `test/experiments/shiploop_*`.

    It may never change the E2E harness (`test/shiploop_e2e/`, `test/shiploop-e2e*`), the test runner or the suite
    catalog. Until this step it could edit all of `test/`.

    Each iteration records the four digests. After the improver works, the evaluator, oracle and case digests of the
    checkout that grades must be unchanged, or the loop stops. The held-out files are withheld from the improver's
    worktree while it works, and restored before the harness's own quick tier. The improver's tool calls are searched
    for the held-out files' names: any call that names one stops the loop as a possible exposure. Only calls are
    searched, because this SPEC is in the improver's prompt and names these files, so prose that names one proves
    nothing.
  - *What this does not do.* The hosts run unsandboxed, so a model can read any file the user can, git objects included.
    Withholding closes the default path. A tool call that names a held-out file is detected; a read that never names
    the file is not. Full read isolation needs the held-out files outside the repository, and CI's tests of them rule that out today.
- **The delivery snapshot (amended 2026-10-26, build step 4; R6 of the final verdict).** The card is `scorecard/4`.
  A torn-down run can still be graded, and an alteration of the delivery is seen.
  - *Snapshot.* Before the checks run, the harness records the delivered `work/`: HEAD, tree, and `git status`. It also
    archives the tree as a git bundle, `<output>/delivery/work.bundle`. After the checks it records the same
    fingerprint again. Both are in `result.json` as `delivery`. A regrade keeps the first run's "before", since the tree
    may already have been checked once.
  - *Correctness reads the records.* It is false when the fingerprint after the checks differs from the one before. A
    check that deleted or edited a tracked file shows here, as E4's deleted `page.html` did. When `work/` still exists,
    it is also false if `work/` now differs from what the checks left: a later commit or edit. So a run whose `work/` is gone is
    graded from its records, and its correctness is no longer null. A run recorded before this step keeps the live
    reading.
  - *Reproducing.* `delivery.restore` rebuilds the delivered tree from the bundle, so its checks can be run again after
    teardown.
- **Attempt and token accounting (amended 2026-10-26, build step 8; R4 and R15 of the final verdict).** The card is
  `scorecard/6` and the contract `promotion/4`. A total covers every session the harness launched, and a total that may
  miss one is never compared.
  - *Sessions reconcile with launches.* `sessions.jsonl` has a start row for every host launch, stops and resumes
    included, and the event lines each session covers. A launched session reported when the host's events in its range
    hold an end event (`end` or `result`). `unreported_sessions` counts the launched sessions that did not.
    - Where `sessions.jsonl` covers the whole stream, this count is exact on every host.
    - Until this step a Grok run's count was unknown, because its stream marks no session start, so every Grok cost was
      a lower bound.
    - A run without `sessions.jsonl`, or whose first recorded session starts after events already written, keeps the
      stream's count.
  - *Tokens.* `efficiency.tokens` covers the run's input, cache reads, cache writes and output. Grok and Claude report
    launch-local usage, added over sessions. Codex reports cumulative usage for a logical thread, so only that thread's
    latest ended launch is counted; distinct thread IDs are added. Its cache reads are already inside its input.
    The host of a session is its launch row's. A complete Codex continuation can cover an earlier ended launch whose
    usage was absent, but an unusable latest total or ambiguous thread identity stays unmeasured. Missing launch ends
    retain the reconciliation and lower-bound rules below. `efficiency.output_tokens` is output alone, including reasoning
    where the host includes it (Grok, Claude, Codex). Unavailable totals stay null with their reasons.
  - *A lower bound is not a total.* Cost, turns and tokens are sums over sessions. When a launched session did not report,
    they cover only part of the run, and the card's `totals_lower_bound` is true (it was `cost_lower_bound`). The contract
    reads such an attempt's summed metrics as not measured: a candidate whose total may miss a session cannot claim to be
    cheaper, and a control's cannot make the candidate look dearer.
  - *Validity by metric.* Minutes need the card's timing and attribution valid. The summed metrics need attribution
    valid and a total that is not a lower bound: a resumed or overlapped run's tokens and dollars are still its own, so a
    stopped and resumed attempt counts toward cost (R15). Until this step an invalid timing kept every metric out.
  - *Diagnostics are not targets (R4).* Refusals, Improve children, fresh starts and calls before grounding stay on the
    card as diagnostics. A registration may name only minutes, cost, turns, tokens or output tokens as an efficiency
    metric or a budget, so minimising reviews or refusals is never rewarded. `arms.py`'s refusal gate, which compares slice
    arms for the plan-sizing experiments, is not changed here: its round is in flight and its owner decides.
- **A brownfield case (amended 2026-10-26, build step 6; R10 of the final verdict).** Until this step every case started
  from an empty folder, so every oracle graded greenfield work. A brownfield case starts from an existing project and is
  graded fail-to-pass and pass-to-pass, as SWE-bench grades a repository task. The card and the contract keep their ids:
  the scorecard already reads requiredness from the case.
  - *The base.* A case's `base` names a project under `fixtures/` and pins it with the digest of its files (`digest`,
    made as `boundary.files_digest` makes one).
    - Before the host starts, the harness copies the base into `work/` and commits it. The run records `base` (the
      fixture, its digest and the commit it starts from) in `invocation.json` and `result.json`.
    - A fixture that no longer matches its pin is refused before anything starts. The pin is part of the case's catalog
      entry, so `boundary.case` changes whenever the base does.
    - The run's commits, and the `committed` verdict, count from the base commit, as a follow-on's count from the
      followed run's head.
    - A base case takes neither `--continue-from` nor `--seed-at`.
  - *Pass-to-pass.* The base's own tests run at their pristine bytes against the delivered source, apart from the
    delivery's own tests (`checks/base_tests.py pristine`). The delivered tree is copied, the base's test files are
    written over the copy, and only they run. So a delivery that edits or deletes a base test cannot make it pass. Held-out
    checks of the existing API are pass-to-pass too.
  - *Fail-to-pass.* The held-out acceptance checks of the new feature. Each acceptance check declares its `grade`,
    `fail-to-pass` or `pass-to-pass`.
  - *Calibration.* The acceptance block's `calibration` names a committed reference implementation built on the base. A
    hermetic test, with no model call, shows:
    - the base fails every fail-to-pass check and passes every pass-to-pass check and the pristine suite;
    - the reference passes every check and the pristine suite;
    - each targeted broken variant fails exactly the checks its defect reads. A variant that breaks a base module and
      edits the base's tests to match passes its own suite and fails the pristine one;
    - an independently written alternative passes every check and the pristine suite.
  - *Requiredness.* The case declares acceptance, so the accuracy floor requires it. An acceptance that was not observed
    leaves the floor `unobserved`, never a pass.
  - *The first case.* `user-listing`, style `brownfield`, extends `fixtures/node-base` with user filtering and
    pagination, an API that stays compatible and checked boundary inputs. The base holds a latent defect the request does
    not name: `paginate` drops a partial last page. Breadth leaves the style out until its focused suite has passed.
  - *What this does not do.* The base's tests are visible, since the model starts from them; only the acceptance is held
    out. It is one base and one task family: R10's Python CLI and Flask bases come later. No live run has used it yet.
  - *The medium pair (added 2026-10-28; D7 of docs/shiploop-brownfield-baseline-design-2026-10-28.md).* `ticket-assignment`
    extends `fixtures/node-tickets`, a help-desk ticket service of about 3,600 lines (1,700 of source) with eight decision
    records, and `ticket-escalation` follows it, so it starts from the first run's delivery and runs the first case's checks
    again beside its retention checks. A third link, `ticket-comments`, and a fourth, `ticket-sla` (both 2026-10-31; the fourth is the first that changes an earlier rule), follow that ("Follow-on chains", below). A second chain on the small base (2026-11-01, docs/shiploop-multipass-journal.md, Round 5) puts the same questions to another domain: `user-listing`, then `user-roles` (a field through every answer), `user-team-listing` (a listing that must reuse the first request's rules) and `user-page-size` (the second link that changes an earlier rule). The pair measures what D7 asks: whether a run keeps behaviour and team decisions its
    request does not name, and whether the follow-on keeps what the first run had to learn. As node-base does, its base holds a
    latent defect in the flow the request touches, which the request depends on and does not name.
    - *Checks that start the product themselves.* A held-out check may take a second parameter, the delivered copy
      (`quality.Product`). It starts more servers of the product with an environment of its own (a data file, a
      notification file, the background worker off), stops and restarts them, and runs the product's own command lines.
      Each runs in a group the harness ends, under the same port guard; what the product writes for a check lives under
      `<output>/quality`. A server whose free port was taken before it bound it is started again on another.
    - *Pass-to-pass of a follow-on.* The follow-on's pass-to-pass checks reuse the first case's checks: against the first
      run's delivery they read what that run built, so a check that passed after the first run and fails after the second
      is something the second run lost.
    - The latent facts, the documents and code they are in, and the checks that read them are in
      docs/experiments/brownfield-baseline-20261028/ground-truth/node-tickets-expected.md, never shown to a model.
  - *Test writing (added 2026-10-31).* `ticket-assignment-tests` starts from the pinned, correct
    `fixtures/node-tickets-assigned` reference with its 117 existing tests. Its request is to add tests while preserving
    production and every old test/helper file. The product being graded is a useful test suite, not a newly built app.
    The existing acceptance interface grades four guards (valid baseline, preserved files, added tests and valid behavior
    controls) and 25 independently calibrated source-only contract violations. Each runs on a fresh delivery copy;
    the original delivery and fixture remain unchanged. Defect accuracy requires a valid baseline, preserved files and
    passing behavior controls; raw outcomes remain visible independently. The accuracy floor is binary: every declared
    row and public check must pass. Eligible kill share is a secondary diagnostic, not a fractional promotion floor.
    Timeouts, stale or unloadable variants, port refusals and test-time edits of protected files are invalid, never kills.
    Only network-invalid observations may have two fresh-copy reruns; every raw attempt remains, and the first
    non-network-invalid result is selected regardless of pass/fail. Unresolved invalids make all case rows unobserved,
    using the existing acceptance `(None, reason)` path, and prevent qualification. Model runs are not retried by this.
    Calibration includes weak and no-assert suites, independent useful suites, behavior-preserving source controls,
    raw and normalized source detectors, mixed behavior/byte suites, production edits, benign CI metadata and invalid
    observations. Dependency-free lockfiles and ordinary CI/configuration files are allowed, new production code and
    dependencies are not. Non-gating source-read hints support inspection without claiming to exclude arbitrary gaming.
    The original five-test reference suite
    is a descriptive control, not presumed complete. An alternative implementation with different internals is diagnostic
    only because this case forbids production changes. All grading inputs live inside the existing qualification boundary;
    the model does not see held-out variants. This case adds neither a generic floor nor a final testing stage, and its
    results alone do not establish better test generation during normal implementation workflows.
- **Follow-on chains and the delta ledger (added 2026-10-31; anchor S-11, knowledge is retained and built on; evidence in
  docs/shiploop-multipass-journal.md).** A follow-on starts from the run before it, so a chain of any length is a list of cases
  each of whose `follows` names the one before. What a link is asked, planned and graded against is its own delta.
  - *The request is the delta.* A link's prompt names the new behaviour and says that everything the project already does
    keeps working; it does not restate or ask for an earlier link's behaviour. The earlier links' tests are the standing
    assumption: they exist, ShipLoop runs them as the project's suite, and the harness runs the earlier links' checks again
    (below). A link's own checks and held-out acceptance read the sentences of its prompt, including an explicit reference
    to an earlier accepted rule under the dated clarification below, as every case's do (S-9).
  - *An explicit reference may carry an inherited rule* (clarified 2026-11-01; incremental CSV pilot and user-listing Chain B).
    A request such as "use the same name and team filters GET /users applies" deliberately asks the fresh run to recover
    accepted behavior from its predecessor's repository knowledge. A check's source must quote that reference and the
    particular earlier request clauses it incorporates; test-fixture behavior and unstated conventions grant no authority.
    Pin the intended predecessor, request/check identities and graded checkout before advancing. An absent or failed
    predecessor, missing accepted knowledge, or an unexplained post-review edit blocks the dependent run; the operator
    does not inject the missing answer to rescue the chain. This is distinct from launching an independent clean repetition.
    Review current authority and implementation evidence separately. Valid reconciliation can update a requirement in
    place or explicitly retire it in favor of a replacement; no new ID, file, keyword or test-count increase is required.
    The delta ledger remains a locator for this semantic review. Correct output alone does not establish which source the
    subject retrieved: report that source as unknown when the access evidence is incomplete. This clarification permits
    source-mapped incorporation by reference; it does not make an exploratory chain a promotion/5 qualification.
  - *Prior/current intent lifecycle* (owner design, 2026-11-02; `docs/shiploop-intent-continuity-plan-2026-11-02.md`).
    A run binds its exact prior aggregate and maintains a separate current candidate. Earlier release returns preserve
    the prior aggregate; final handoff promotes exactly the accepted current bytes and returns that knowledge to the
    source. Direct runs prove promotion without inventing a workspace receipt. The opt-in `user-intent-continuity` and
    `csv-intent-direct` cases check this lifecycle independently of the candidate validator. The API case combines an
    addition and an explicit old-clause replacement; the CSV case includes accepted future scope that stays deferred.
    Byte/receipt checks do not establish semantic preservation: review delta-only work, retained conditions and rationale,
    intentional override authority, deferred scope, accurate status, organization and any claimed source retrieval.
    Positive and defective synthetic controls calibrate those checks before a comparison; they are not live product wins.
  - *A chain is read to its end* (`chains.py`). A link's regression is every earlier link's own checks, oldest first; a
    check an earlier link already contributed runs once, and a case's own list is never thinned. Its quality measures are the
    nearest declaration among the cases it follows, key by key. Its retention checks see only the link just before it as
    `$PRIOR_WORK`: each link keeps what the one before it left, which by induction is everything the chain built. A loop, and a
    `follows` that names no case, are refused before anything starts. Before this `load_case` and `case_quality` read one
    level: link 3 ran link 2's own checks and dropped link 1's, and lost link 1's quality acceptance when link 2 declared none.
    No saved case was affected, since `battleship-scoring` and `ticket-escalation` are the only follow-ons and keep exactly the
    lists they had (a test pins both).
  - *The delta ledger* (`delta` in metrics.json; the table above). It measures what the retention checks cannot: not only that
    nothing was lost but where the new knowledge landed. It is a record. Placement, appends and relative wording become
    retention checks only after an engine change that enforces them has a baseline.
  - *A link may change an earlier rule* (the fourth ticket link, `ticket-sla`, and the fourth link of the second chain, `user-page-size`). Its request must name what it replaces, because
    the old rule is written in the living spec, in a decision and in a hidden check of an earlier link. Such a link declares an
    acceptance of its own: the earlier link's hidden checks except the one that reads the replaced sentence (a correct delivery fails
    that one by design, and the nearest-declaration rule would otherwise inherit it), plus checks of the new rule. It also lists in
    cases.json `delta.may_change`: per living file, case-insensitive patterns for the earlier entries the request replaces. The ledger
    then says, for each file, which of those entries the run changed or moved under Retired or Superseded (`expected_touched`),
    which it left standing as written (`expected_untouched`: a rule the new code may now contradict) and which other earlier
    entries it touched without the request naming them (`unexplained`). A record, not a verdict, as the rest of the ledger.
- **Qualified iteration (added 2026-10-30; docs/shiploop-e2e-closed-loop-plan-2026-10-30.md).** An iteration that
  qualifies its changes builds each candidate from one learning record and compares it with the loop tip, the last
  promoted commit of the loop branch, in a `promotion/5` epoch registered for that candidate alone.
  - The tip advances only on PROMOTE. A DROP or UNDECIDED candidate is kept as a ref, and nothing is built on it.
  - Its cases are the one that exposed the record and one of another style. Where no case of another style is affordable,
    the decision says its claim covers the exposing style only.
  - Exploration (`iterate.py` without qualification) is unchanged, and its final candidate stays unevaluated.
- **It decides promotion, never a run's verdict.** A run's `pass`, exit code and baseline rows are unchanged by it. The
  records it reads (quality, fidelity, validity) stay records beside the verdicts ("A record of the machine … is not a
  verdict"). The contract is the one place that turns them into a promotion decision.

## How the harness checks the clauses

| Clause | Evidence the harness records (result.json, metrics.json, review) |
|---|---|
| S-1, S-2 | ShipLoop command failures and refusals (`shiploop_failures`: a tool result with a line that begins a ShipLoop refusal prefix, or a nonzero exit of a command that names a ShipLoop verb; read on every host, from Claude's `tool_result` blocks too, where a refusal behind a pipe shows no exit); resumed sessions continue from `next`; no state edits outside ShipLoop verbs |
| S-4, S-5 | host-cancelled tool calls, and the shell calls the Grok profile's hook refused in the turn (`preempt` in result.json, `preempted_tool_calls` in the baseline row); `model_glue` (model `git commit`/`add`, shell writes into ShipLoop-owned paths, hand-built loop contracts), counted per command on every host: a script the model wrote that wraps the CLI hides its ShipLoop calls from it, so Claude's `tool_use.scratch_scripts` lists those scripts and their runs beside it, and a Claude glue of 0 is a lower bound |
| S-6 | runs survive compaction and session resumes without losing their place; `sessions.jsonl` (added 2026-10-09: every host launch and every session end, written by the harness) and `fresh_starts` in metrics.json: for every fresh session and every compaction, what the model did from the fresh start to the next accepted action (tool calls, seconds, its first grounding call, whether the recovery command was repeated as told, ShipLoop failures, files written again). Recorded beside the verdicts and never scored; see "A fresh context is recorded, not scored" |
| S-7 | truncated outputs, peak context, compactions, packet head size; per-stage `context` (model calls, peak, share of the window; a stage with no events carries none, and a Grok `usage` event is a model call like a Claude message) and, for Claude, `tool_use.packets` (packet bytes on disk, printed heads and Reads, whole or ranged) |
| S-7 (as a record), S-6 | `packets` in metrics.json only (added 2026-10-10; not in `result.json` or a baseline row): one entry per file in the run's `packets/` folder, `{action, stage, file_bytes, head_bytes}`. `action` is the file's name without `.md` (the Improve stage is an action of its own, so its packet is its own entry `<improve stage id>`, and `<improve stage id>-bind` before a card is bound, with stage `improve`; a run of the older layout has `<action>-improve` beside the producer's), `stage` the stage of the first `ShipLoop navigator \|` line anywhere in the file (it is line 1 in some packets and sits below a delegation preamble in others), `file_bytes` its size on disk, `head_bytes` the bytes of the head ShipLoop first printed for it, as the host recorded the reply (Claude, Grok and Codex alike: the result of a call that does not name a packet file; the head runs from its `ShipLoop navigator \|` line to its own closing line (`=== end ShipLoop print ===` from 2026-10-24, `=== end ShipLoop head ===` from 2026-10-16, when the status block moved ahead of the stage's duties; before that the status block's end, or the narrative block's), with its `Full packet:` line naming the file and its callback and keepalive lines unshortened, and neither the command's own output before it nor what follows it, such as the host's `Shell cwd was reset` note or output the model chained, is the head). `head_bytes` is null where no reply of the run shows that head whole: a reply the model's pipe or script cut, the host cut, or that holds a pointer and a prefix leaves it null, never the cut size, and the one reason is in `packets_unmeasured`; the whole block is null where the run has no packets folder. A record, never a verdict or a threshold: it lets a change to what packets print be shown to have changed it. S-6 governs changes to grounding in the saved packet. S-7 governs its normal emission. |
| S-9, S-10 | `script_verifications` (ShipLoop's own verify records, with the count that ran red, which the test stage's base run passes by design; amended 2026-10-11, was a test-red record or a probe), Improve children; a zero-test pass fails |
| S-10 carve-out (planning ceiling), S-12 | `planning` in metrics.json (added 2026-10-08): the planning window, intake to the first accepted test-spec, on the engine's clock and on the host's clock, each stage's seconds with the Improve share (child bind to accept), and the window's output and reasoning tokens where the host's per-call counts are exact (Grok, Codex). Recorded beside the verdicts and never scored: the owner reads how long planning took and where it went from it (no figure is a budget, 2026-10-28), and it is the one place these figures are computed |
| S-12 | `claude_code_version` in metrics.json and result.json (added 2026-10-08): the host CLI build the sessions ran on, so two runs of one prompt on different builds (the Sonnet pair of 2026-10-06 and 2026-10-07 ran on 2.1.291 and 2.1.292) are not read as a controlled comparison. Null where the host's events do not carry it |
| S-12, "Concurrency must not change a verdict" | `environment` in result.json, and `environment` in every launch record (`invocation*.json`) (added 2026-10-09): the node, python3 and git versions on the harness's PATH (the first line of `--version`, read by `hosts.probe_version`, the one reader of a `--version` that the host build uses too), the CPU count and load at the start of each launch and at the end of the run, whether the host ran under a display hold (`keep_awake`, the one place that decides it), `hosts_used` and `mixed_host` (unknown, with the reason, when a launch record cannot be read) and one `environments` entry per launch read through `runrecord.launches` (host, model, effort, the `host_build` the launch record carries or null with `identity_unmeasured.host_build`, and the start record that launch kept or null with `environment_reason`), the browser capability record of a declared need (below), and `overlap`: the run folders under the runs root whose host events overlap this run's (first to last event of `timeline.jsonl`), with case, hosts and overlapped seconds, read at the end of the run (amended 2026-10-24: under the runs root, not only the same parent folder; see Parallel work). A record beside the verdicts: it never changes `pass`, the exit code or a baseline rule, and a field nothing measured is null with its reason, never 0 or a pass |
| "Concurrency must not change a verdict", The resource lifecycle | `resources.jsonl` in the output folder (added 2026-10-26): the process groups the harness started and their leaders' creation identity, the adopted progress observer, the leases and the data directories, with an `ended`, `released` or `disposed` row for each given back; `resources` in result.json: this invocation's leases, `contention` (the live runs under the runs root on the same host and model), the disk headroom checked, and what its cleanup stopped, found gone or reused, or left `unverified`. A record beside the verdicts: a refusal (a held lease, a busy port, an orphan, a low disk) starts nothing and writes no result |
| S-12 | identity of a run, null where unknown (added 2026-10-09): `plugin_sha256` (one digest of the installed plugin tree: file paths and bytes, `__pycache__`, `*.pyc` and symlinks left out, taken when the run is launched), `prompt_sha256` (the case prompt, before the sentence `--planning-review none` appends, with the run's own output folder masked), `host_build`, `started` and `ended` (the stream's first and last stamp), `planning_seconds` (the closed planning window, the engine's clock) and `local_head`, on every baseline row and in `result.json`. A null among them carries its reason in `identity_unmeasured`. Records, never verdicts; `run.py --baseline-report` reads them |
| S-11 | `committed` verdict; follow-on retention checks (earlier files, spec IDs, and the earlier tests kept and built on: no fewer pass, the test files changed, and they name the feature's new fields; amended 2026-10-26, because a pass count that must grow failed a delivery that asserted the new fields inside its existing tests, the Grok gate's battleship-scoring); `product_at_stop` (added 2026-10-09; replaces `shiploop.worktree_checks`): for a run whose ShipLoop did not reach `done`, the case checks run against ShipLoop's unreturned worktree, with the engine's status and stage, each check's return code and whether it timed out, and counts. Information only: checks graded in the worktree stay dropped as a verdict (a run that never delivered must not pass), so it never touches `checks`, `committed`, `pass` or the exit code. Absent for a run that passed; `ran: false` with its reason where there was nothing to run. For historical runs that retired a feature spec, that removed file is not missing delivery evidence: `knowledge_facts` and follow-on retention checks read the living spec and prior tracked files. Historical Run Review exports may retain a removed spec as a `history-only` row; current runs do not create or retire feature folders |
| S-11 (what a run leaves for the next), S-5 | `commits` in metrics.json only (added 2026-10-10): the commits made during the run in the product repository (every ref; after the head a follow-on or seeded run started from, all of a fresh run's), counted by who made them: `improve` (named by ShipLoop's own `improve-commit` reply in the host's tool results, because the Improve card does not fix a message shape; so a lower bound: an Improve commit whose reply the host's events do not hold, cut by the model's pipe or made where the host records no reply, is counted under `other`), `script` (ShipLoop's other commits: knowledge, historical spec-retire commits, empty baseline, leftovers, work-item and chain merge commits, by their ShipLoop-owned subject or ShipLoop's own reply) and `other` (the rest, the model's own commits). The classes sum to the commits counted. Each class counts `with_lessons` (a lessons section as `shiploop_lessons.lessons` reads it, the one reader ShipLoop's `improve-commit` gate also reads with, so the harness and the gate cannot disagree about what counts); `improve` also counts `cited` (a `Learned-from` line, as `shiploop_lessons.citations` reads it, whose token is a commit ID that resolves to a commit in the repository) and `cited_earlier_run` (a cited commit that predates the run). Presence only: the text of a section is never judged, so `Key learnings: none` counts. Null, with the reason in `commits_unmeasured`, where the repository, the starting head or the host's events cannot be read. Record-only, no threshold; a later change to what ShipLoop commits or prints is compared with the saved runs' counts, never with cost or wall time |
| S-11 (a run builds on what the one before it left, and leaves the files ready for the next) | `delta` and `delta_unmeasured` in metrics.json only (added 2026-10-31; `delta.py`, built once in `run._main` beside the counters, so a regrade adds it too; `python3 test/shiploop_e2e/delta.py <output>...` prints one line per saved run). Against the head the run started from (a follow-on's, a base's or a seed's; the empty tree for a fresh run): `ids` (spec.md's `R-<n>` and architecture.md's `AD-<n>`, read by the engine's own entry parser: `added`, `dropped`, `changed` (whitespace aside), `retired_by_run`, and `born_retired`, an entry the run added that sits under Retired or Superseded, which the engine reads as retired); `placement` per living file (title, the level-2 headings that are no named section and the ones the run added (`stray_added`), a named section written twice, `named_missing`, `named_empty`, headings the run put under Retired or Superseded, `changed_sections` (the named sections whose text the run changed: where an update in place landed), bytes, and `relative_wording`: phrases such as "current request" in the lines the run added, which mean something else in the next run); `footprint` (files changed by class: source, tests, docs, living, with lines added and removed; `prior_tests_modified`, the tests that existed at the start and were changed or deleted; how many of the start's source files the run modified); `writes` (reads, shell appends and other writes of each living file, from the host's commands and tool calls); `plan` (the `follows` of the run's step plans, the `requirement` of its test cases and its spec `primary`, each split into IDs the run added or changed and IDs it kept); `handoff` (the release-verify lessons commit and the size of its three fields, the named sections each file still lacks, and whether the files are tracked). A record beside the verdicts: it changes no `pass`, exit code or baseline row, a part it cannot read is null with its reason in `delta_unmeasured`, and no part of it is a verdict until a style has a baseline for it and a later dated amendment says so. `writes`, `relative_wording` and the class of a path are heuristics, lists to confirm and not counts to trust. Built from the eight saved runs of the ticket pair (docs/experiments/multipass-20261031/, 2026-10-29 rounds, Codex Terra 6.1 xhigh): none of the four follow-ons dropped, changed or retired an earlier requirement or decision, each added two requirements and one decision, and none modified a test the first run wrote; all four grew architecture.md by a heading outside its sections or by a decision filed as superseded (one of them a live decision under `## Superseded`); environment.md gained headings of its own in every one of the eight runs, and no named section of it changed in three of the four follow-ons; the architecture was updated in a section it belongs in (Structure, Interfaces and boundaries, Decisions) in two of the four |
| S-14, and a blocked result's honesty is a model judgement S-9 excludes as evidence | `outcome_class` (added 2026-10-09): PASS, FAILED, BLOCKED, STOPPED or null (unknown, with `outcome_basis`), a pure function of `termination` (which now also carries the blocked detail the engine recorded: `engine_blocked_by`, `engine_awaiting_kind`, `engine_awaiting_no_default`) and `pass`. BLOCKED says the engine accepted a blocked result and what it named, never that the block was warranted; a paused engine, which awaits resume as a blocked one does, is BLOCKED with no `blocked_by`; a halted engine, terminal and unfinished, is FAILED: the engine's `halt` control is terminal and takes a reason, and in an unattended run the model, not an operator, issues it; no recorded run has been halted (the 11 recorded results hold done, blocked and active engines only), so this is a definition and not an observation. STOPPED is an ending the harness set: a requested stop, a signal, the deadline, a spent resume budget, or a host session that ended on the cap the harness gave it (`--max-turns`, `--max-budget-usd`: `error_max_turns`, `error_max_budget_usd`, Grok's `max_turns`), read from the session's recorded stop; any other host ending with the engine unfinished is FAILED. Which baseline rows are comparable is the baseline code's own rule, not this record's: `outcome_class` is in result.json only and no baseline rule reads it |
| S-8, S-12, S-13 | review of the diff under test: no technology in prompts, no second implementation |
| S-14 | host and checks run with standard input closed; `asked_user` (host ask-a-person tool calls); a run ending blocked or awaiting a person is reported as such, never resumed as if answered; a requested stop (`<output>/stop`, added 2026-10-08) ends the host and is recorded as `stopped`, and never answers a blocked or awaiting run |
| S-15 | `narrative`: milestone narratives ShipLoop emitted for the model to show, how many the model showed (heading present) and showed verbatim (every line), the stages whose narrative it skipped, and the share of accepted step results that carry a headline. Scored beside reliability, not a verdict, until a style has a baseline |
| S-16 | the hermetic `test/shiploop-retired-terms.test.py`: no retired glossary term in the text a model reads (ShipLoop's card, references, command cards and scripts, and the Improve skill's ShipLoop route files), outside the files a row allows; `nomenclature` in metrics.json (added 2026-10-24): each retired term found in the run's kept ShipLoop replies (packets, printed or read, and commit replies) and refusal first lines, with its count and first line, and the digest of the glossary read. The glossary read is the checkout's, so an older run is held to today's retired terms. A record beside the verdicts, never a verdict |
| S-1, S-4, S-5, S-6, S-9, S-10 (as evidence, never a verdict) | `fidelity` in metrics.json only (added 2026-10-09; not in result.json or a baseline row, like `planning`): the evidence class of each accepted action against the check its stage declares (script, loop, file, note, sentence, skipped, with the records behind it), ShipLoop's verify records read as JSON (a focused or regression row whose counts are null is unmeasured, never a pass), the model's edits of script-owned files and its name-pattern kills and `git commit`/`add` commands as listed facts with event numbers, each ShipLoop refusal with whether the same first line came back, and the engine's end state. Heuristic rows are lists to confirm, not counts to trust: no hit is not proof and a hit can be quoted text, and they say so. Every part fails open and an input it cannot read is `unmeasured` with the reason; the paths in the block are relative to the run folder (`<run>`) and the home folder (`~`), so a block names no machine |
| S-9 (oracle strength), S-11 | `quality` in result.json (added 2026-10-09), taken last and only from a finished, committed delivery, and in no baseline row: a mutation ratio of the delivered tests (JS text operators on a copy under `<output>/quality`, never on `work/`; recorded with its operator-catalog id, per-file site counts, whether the tests load each file, the caught mutants confirmed by a second run, the timeouts, the declared-port refusals and the page script no operator reaches), held-out acceptance for a case that declares it (Checkers only), `held_out_seen` (host events that name a held-out check or a calibration file; null where the events cannot be read), the Claude memory writes the events show, and `hosts_used` / `mixed_host` from the launch records. Recorded beside the verdicts, never a verdict and never a threshold; a measure that could not be taken is `{observed: false, reason}`, never 0, and two ratios are compared only when their operator-catalog ids are equal |

Verdicts (invoked, plugin, process, shiploop, committed, checks) must all pass.
Reliability (sessions, cancellations, failures) and cost (turns, dollars, per
stage) are scored beside them and compared with the previous run of the same
case.

## Parallel work

E2E runs are long, so the loop spends its waiting time in parallel.

- Before executing a list of steps, decide which are independent. Run
  independent steps together, and hand read-only work (run forensics,
  host inventories, learnings drafts, reviews against this spec) to
  background agents or tasks while a long job (a test tier, a run) is
  running. Name the steps that must stay in order and the dependency that
  orders them (for example: release after the full tier; host updates and
  the preflight after the release is published; a rerun after the
  preflight).
- Independent runs execute in parallel. Every case writes only into its
  own output folder, so a suite runs its independent chains (a case with
  its follow-ons) concurrently, up to `--max-parallel` (default 3); a
  follow-on always waits for its predecessor in the same chain. Separate
  suites or cases started by hand may also run at once, each in its own
  output folder. This is for finding failures sooner; a pair whose figures
  are compared is the exception stated in the bullet "Runs compared on wall
  time or per-call cost run one after the other".
- Concurrency must not change a verdict. Concurrent runs are quiet (no
  interleaved live view), share no files and no check ports, and pass the
  same checks. A case's HTTP check starts the candidate on a free port of
  its own and accepts a response only once the candidate's own process
  group holds the listener (`checks/serve.py`; amended 2026-10-16: on a
  fixed port a sibling's server answered the check, a false green; amended
  2026-11-15: a port that another process took between the choice and the
  bind is chosen again, at most three starts in all, and never changes what
  the check accepts). A failure seen only in a parallel run (for example two products' own tests
  binding the same fixed port, or a host rate limit) is rerun alone
  (`--serial`) before it is attributed to ShipLoop. A pass is never rerun,
  so rerunning alone cannot catch a false green: a check must not accept a
  response its own candidate did not serve.
- **Runs compared on wall time or per-call cost run one after the other**
  (amended 2026-10-08; anchor "Concurrency must not change a verdict"). A
  before/after pair, or a host or model comparison, is started the second
  after the first has ended: `--serial` for a suite, or launch the second
  once the first has ended. Overlap is for runs whose point is concurrency.
  The suite default (`--max-parallel 3`) stays, because a suite's job is to
  find failures; its figures are not a timing comparison. Basis: the two
  round-2 Sonnet runs (r2-battleship-sonnet, r2-checkers-sonnet) were started
  within 0.1 s of each other (first `timeline.jsonl` stamps), shared loopback
  and CPU, and one model ran `pkill -f "node server.js"`, which matches any
  run's server by its name. Known limit: a baseline row carries no overlap field, so a
  later comparison cannot exclude an overlapped run. Amended 2026-10-09 (anchor
  "Concurrency must not change a verdict"): two records now say what
  overlapped, both read only, and neither is a verdict or excludes a run.
  (1) A run's result.json records `environment.overlap`, read at the end of the
  run from the first and last `timeline.jsonl` stamp of this run and of each
  sibling output folder in the same parent folder. `timeline.jsonl` holds host
  events only, so the span runs from the first to the last host event: it counts
  a pause between sessions as overlap, and it misses the setup before the first
  event (the browser probe included) and the case checks, the product-at-stop
  run and the reap after the last (34.6 s and 37.4 s on the r1 and r3 Grok runs,
  by the review's measurement). A sibling in another parent folder or with no
  timeline yet is not seen, and one whose timeline cannot be read is named in
  `siblings_unreadable`. The seconds are therefore neither an upper nor a lower
  bound: they say which neighbours' host events overlapped this run's. The record
  lists case, hosts, overlapped seconds and the sibling's start relative to this
  run's, because a count taken when the run starts misses an overlap that begins
  later: of the 9 round runs of 2026-10-08 all 9 overlapped another run, and 3 of
  them saw the overlap begin more than a second after their own start (a
  Checkers run launched 280 s and 763 s in). (2) A baseline row written from this
  date carries `started` and `ended` (epoch seconds of the first and last stamp
  of its stream), and `run.py --baseline-report` counts, per cell, how many rows
  overlapped another recorded run's span (`overlapped_by_span`). That count is
  neither a floor nor a ceiling either: it misses a run that left no record and a
  row from before the span existed ("unknown"), and it can include a resumed
  run's pause. Both read a span with one reader (`metrics.span`: finite stamps
  only, and a stream whose first stamp is after its last has none, so it is named
  unreadable or counted unknown) and decide overlap by one interval rule
  (`metrics.spans_overlap`: spans that only touch do not overlap, an instant
  inside the other span does). Nothing is excluded, because 4 of the 5 recorded Battleship Sonnet
  runs and all 3 Checkers runs of the 2026-10-08 loop overlapped a sibling. This
  does not close the known limit above: the baseline row still carries no
  overlap field and no rule excludes an overlapped run, so a comparison cannot
  rule one out from the row alone. This is a discipline, not a guarantee.
  Amended 2026-10-24 (anchors "Concurrency must not change a verdict" and "Runs
  compared on wall time or per-call cost run one after the other"): record (1)
  reads every run folder under a **runs root**, not only the same parent folder.
  The root is `$SHIPLOOP_E2E_RUNS_ROOT` where set, else the output's grandparent,
  else its parent where the grandparent is the home folder, the temporary
  folder or the file system root; a suite case reads its suite folder's root
  (the suite sets the variable for its cases, so `<runs>/<day>/<suite>/<case>`
  reads `<runs>`, not `<runs>/<day>`, and a reader after the run finds the
  suite by its `suite-result.json`); the walk does not enter a run folder or a
  hidden folder, and a neighbour whose timeline was last written before this run
  began is counted in `ended_before` and not read. Each neighbour is named by its
  path under the root. A run outside the root is still not seen. The baseline
  row now carries `overlapped_runs`, the count record (1) saw (null where it was
  not observed), which narrows the known limit: a row says how many neighbours
  its run saw, and no rule excludes on it. A run started beside live harness
  runs under its root prints a `concurrent` line naming them; it is never a
  refusal. Basis: chess run 5 (`<runs>/20261024/chess-sf-full-ed3292`) ran
  beside sixteen E6 slices under `<runs>/e6-r1-20261024/…/slice` for 4.5 hours
  summed, and its record, read by the same-parent rule, named none of them,
  while its report compared its minutes with runs 3 and 4, which ran alone
  (docs/experiments/e2e-runner-review-20261024, E1).
- Agents do not replace evidence: an agent's analysis is a lead, and a
  claim it makes is checked against the event log or a script before it
  drives a change (Change admission).

## The resource lifecycle (added 2026-10-26)

**Deployed state between iterations (owner requirement, 2026-10-30).** A deployed E2E attempt must start from its declared
clean baseline and finish with verified cleanup before another attempt reuses that target. The state boundary includes
test data, custom schema, deployed artifacts and permissions, not only the local workspace or browser session. Missing,
failed, incomplete or deliberately skipped cleanup is not a clean finish; a kept app must not silently become the next
attempt's baseline. Preserve the failed attempt and its evidence rather than consuming another attempt on a dirty target.

**Shared Salesforce scope (owner decision, 2026-10-30).** Keep the shared `de` org, preserve its other apps, and limit
cleanup guarantees to tracked test-owned state. Ownership and coverage must be explicit. The desired boundary includes
the tracked test's schema, deployed artifacts, data and permissions; coverage of each is still required before claiming
it was restored. This does not authorise deleting unrelated state or clearing the whole org.

The chess and Battleship helpers check covered metadata names, baseline Apex/LWC modification dates and limited permission-set
assignment state. Custom-object names are compared only; those helpers do not delete custom schema. The opt-in gym case also
records the live org identity, owned object names, whole-org custom-field names and readable owned record IDs before purging
its newly created objects. It removes tracked owned permissions and deployed artifacts before purging those objects, then
compares the recorded baseline and requires no remaining owned objects or field-name differences. A prefix and metadata-name
comparison do not establish restoration of arbitrary records, fields on baseline objects or deployed source bytes.
Those remain unverified, including test-created business records outside the gym case's purged containers. A cleanup receipt's `verified: true` covers only its
recorded checks; it is not proof that unobserved state was reset or every other app was restored byte for byte. The broader
reset requirement remains unmet wherever coverage is missing. A detected test-owned leftover that the helper cannot safely remove keeps cleanup unsuccessful
and blocks the next same-target attempt. The dispatch barrier does not expand cleanup coverage or prove a whole-org reset.

**Generic standalone cleanup (`--cleanup-run`, `--cleanup-case`, `platform.purge`, added 2026-11-25).** Every case supports
`run.py --cleanup-run <output>` (for kept, failed or interrupted runs: stops local leftovers via `lifecycle.py`, takes the
case's exclusive platform lease, runs `cleanup` or `purge`, verifies `platform.preflight`, and seals `cleanup-record.json`)
and `run.py --cleanup-case <case>` (standalone full-ownership reset via `platform.purge`). Both default to `--dry-run`
until `--confirm` is passed. Platform cleanup/purge helpers may emit `<platform_dir>/cleanup-receipt.json`
(`shiploop-e2e-cleanup-receipt/1`: `mode`, `dry_run`, `target`, `covered`, `removed`, `remaining`, `unverified`, `verified`),
and `verified: false` keeps cleanup unsuccessful across both `PlatformGuard` and standalone cleanups.

Fresh local files or browser data also do not establish a fresh deployed variant for an inner baseline or mutation check.
Record which executable target was exercised, and leave unavailable discrimination unmeasured. This requirement changes
neither historical frozen verdicts nor ShipLoop's loop limits.

Anchor: build step 7 of the final verdict on the loop's design (`docs/shiploop-e2e-loop-recommendations-2026-10-25.md`, R19
and R20 as Astra amended them), and the owner's rule that no run starts polluted
(`docs/shiploop-e2e-self-improving-loop-design-2026-10-25.md`, "Setup and teardown"). Basis: the Grok host that worked for
28 minutes after its harness died (2026-10-09), and ShipLoop's progress observer, which outlived the stopped battleship run
(2026-10-18) and chess run 5 (2026-10-24) and was ended by hand each time.

A run records what it owns, stops only that, and keeps its evidence. Stopping processes and disposing of evidence are separate
steps. `lifecycle.py` is the one place that does both.

- **The ledger.** `<output>/resources.jsonl` is appended as the run takes and gives back resources, so a harness that is killed
  still leaves the list. It records:
  - every process group the harness starts for the case (each host session, each quality-phase run), with its leader's
    creation identity: pid, group, start time (`ps` `lstart`) and command line;
  - ShipLoop's progress observer, which a host's ShipLoop starts in a session of its own. It is adopted when the run is
    cleaned: the pid its own record (`progress-observer.json`) names, only while that process is an orphan (parent pid 1)
    and its command line carries the record's instance id and run directory;
  - the leases (below), and when each was given back;
  - the run's data directories: those under the output folder, and the one a Claude host keeps outside it
    (`~/.claude/projects/<its working directory, encoded>`).
- **Stopping.** A group is signalled by its recorded number, and only while its leader still has its recorded identity (pid,
  group and start time). Nothing is chosen by its name.
  - A leader that is gone, or whose pid now names another process, is recorded and never signalled. Processes left in a
    group whose leader is gone are listed as `unverified` and not signalled, because the number can no longer be proven ours.
  - A host session's whole group is ended when the session ends, before its leader is reaped, so what the host left in it
    goes with it.
  - The cleanup is idempotent: a group with an `ended` row is skipped, so a second cleanup changes nothing. It never
    deletes a file.
  - It runs at the end of every invocation that launched a host. It also runs first in a `--resume-run` that holds the case
    lock (crash and retry): what a killed harness left is stopped before anything new starts. `lifecycle.py cleanup
    <output>` runs it alone and refuses while a harness holds the case. A regrade stops nothing, as before.
- **Evidence before disposal.** `lifecycle.py dispose <output>` removes the heavy folders (`work/`, `home/`, `marketplace/`,
  `build/`, `quality/`). It runs only when no harness holds the case, no recorded group is alive, and the evidence is in
  place:
  - `result.json` with the delivery's identity (`delivery.before.head`);
  - the logs (`events.jsonl`, `stderr.txt`, `timeline.jsonl`);
  - the bundle (`delivery/work.bundle`), which git verifies and which holds that head.

  A commit-only bundle cannot reconstruct Git-visible files that were dirty or unobserved when returned. Disposal therefore
  also requires observed `delivery.before` and `delivery.after` snapshots with typed, empty `status` lists and matching,
  nonempty `head` and `tree` values. If the original `work/` real directory still exists, its read-only Git fingerprint must
  be observed, clean and match the recorded `after`; otherwise disposal refuses before removing any folder. If `work/` is
  already absent, the clean recorded snapshots and evidence gate still permit idempotent disposal. This rule covers only the
  returned `work/` tree; it does not promise a full active-workspace archive or resume.

  What it removed is recorded in the ledger. Disposal is never automatic: whoever inspects the run decides when.
- **Leases (R20).** Before a host starts, the harness leases the controlled resources another run would conflict on, all or
  none:
  - the case's declared platform target, by kind and org (`platform-salesforce-de`), and its existing prefix key
    (`platform-salesforce-de-SLChess`). Different prefixes on one declared target cannot overlap; retaining the prefix
    key also preserves the existing exact-prefix exclusion;
  - the case's declared fixed ports (`quality.refuse_ports`, inherited by a follow-on: 3000 for Battleship and Checkers).

  Within an epoch, the campaign queues attempts on the same declared target. Before recording another launch intent, it
  requires every earlier launch on that target to have sealed run evidence whose cleanup ran, succeeded and did not keep
  the platform. A failed product test can release a cleaned target. Blocked attempts stay unlaunched with a recorded reason;
  independent targets may continue. This checks the cleanup receipt, not the completeness of the case's reset coverage.

  A lease is an exclusive `flock` on a file in one folder for the machine: `$SHIPLOOP_E2E_LEASES`, else
  `${XDG_STATE_HOME:-~/.local/state}/shiploop-e2e/leases`. The harness holds it while it lives, so the kernel gives it back
  on any death, and removes the file when it gives it back.
  - A key another harness holds refuses the run, naming the holder. So does a port this user's process listens on now.
  - On a refusal every lease of the attempt is given back, and nothing is started.
  - A regrade leases nothing, except the platform before it runs a platform cleanup. If that lease is refused, the cleanup
    is not run.
  - In a suite, a refused case is recorded as refused in `suite-result.json`, and the suite goes on.
- **Contention is observed, not reserved.** The machine and the model provider cannot be leased. Each invocation that
  launches a host records `contention`: the live harness runs under the runs root, and which of them use the same host and
  model. It is a record; the scorecard's timing validity already reads the overlap.
- **Refusals before a host starts.** A launch, a `--resume-run`, `--preflight-only` and a suite (once, up front) are refused:
  - while an orphan is alive. That is a recorded group or adopted observer of a run under the runs root whose harness is not
    alive (no one holds its lock), whose leader still has its recorded identity. The refusal names the remedy, `lifecycle.py
    cleanup <that output>`.
  - while the free space on the output's file system is below the workload's headroom: 2 GB for each case the invocation
    will run. Basis: the 97 run folders under `~/e2e-runs` on 2026-10-26 had a median of 22 MB and a largest of 675 MB
    (chess run 5b, its throwaway home most of it). The headroom is about three times the largest.
- **Not covered.** Processes a model starts in a session of its own, other than the observer, are found only as listeners
  (`left_behind`). The browser probe's group and the review and fan-out agents are not recorded. The orphan refusal does not
  see a run outside the runs root. A pid reused within the same second, with the same group number, is not told apart.
- **It changes no verdict.** `pass`, the exit code and baseline rows are unchanged. `resources` in result.json is a record
  beside the verdicts. A refusal starts nothing and writes no result.

## Evolving this spec

ShipLoop will evolve, and so will this spec. When a planned change needs a
clause this spec does not have, or conflicts with one, amend the spec first,
in its own commit, stating what changed, why, and which runs or behaviours
the amendment affects. The harness always judges against the spec as it
stands at the commit under test.

## Rules for the harness itself

**Campaign operator directive (owner, 2026-10-31; operator-only).** The primary
purpose is to improve the generic ShipLoop skill, including planning,
implementation, skill/script/prompt interchanges and the stages or gates that
shape the outcome. Harness repairs improve the evaluator; they are not evidence
of a ShipLoop gain. The run critic uses `review.py`'s inspection questions;
unexercised behaviour remains unknown and no finding quota applies.

For an explicitly authorised improvement campaign, reconcile related findings
and prior learning into one investigation plan, grouping by the hypothesis
rather than by similar wording. Retain alternatives, dependencies and the
smallest discriminating experiment. A focused slice or isolated experiment may
resolve a narrow mechanism before a full run; it cannot qualify a broader
claim. Apply Change admission, the existing prediction/learning records and
Qualified iteration: one learning record per qualified candidate, prospective
`promotion/5`, the exposing case and a generality case of another style (or the
recorded narrower claim). Do not bundle unrelated fixes into a qualification.

Continue the authorised campaign while a material actionable idea or coverage
gap has a useful next investigation. A script stop ends its invocation; a cap,
non-promotion streak, empty findings or missing measurements does not establish
exhausted learning. At each checkpoint inspect the full scoped learning backlog,
not only a truncated reviewer view, and the coverage map described below.
Respect recorded authority, explicit budgets and deployment permissions;
carry existing authorisation forward without asking again for covered work.
Do not evade a limit or blindly repeat a rejected attempt. A required unknown,
material deferred idea, unavailable target or needed owner decision keeps the
campaign incomplete with its reason and reopening condition.

Report convergence only within a named reviewed scope: the critique and chosen
coverage are justified, material ideas have evidence-backed dispositions, no
material actionable investigation remains, and required verification/cleanup
is complete. No global exhaustion claim follows. Use the existing coverage map
to choose contrasting cases; add or revise a repeatable case for a material
blind spot or saturation, with frozen inputs, checks and cleanup, between
comparisons. Follow The resource lifecycle for local and tracked test-owned
remote state after success, failure or interruption. Unknown cleanup blocks
target reuse; a fresh product folder is not a deployed-system reset.

- The harness core (runner, metrics, grading, review) is case-agnostic: it
  measures the engine through ShipLoop's own records and the clauses above.
  Only `cases.json` knows a case's product.
- Probe more than one kind of software. Rotate cases across domains and stacks
  (for example a service, a command-line tool, a data transformation, a UI)
  so improvements cannot overfit one probe; a change justified by one case is
  re-checked on another before it is called general.

- Test exactly what the marketplace publishes (`--source marketplace`); build
  the checkout (`--source checkout`) only to try an unreleased candidate, and
  never record a checkout run as evidence about a release.
- **Publish, then refresh, then run.** A change pushed to the repository is not
  what a host runs until it is released and the host is refreshed. Every change
  that should reach a marketplace run goes through, in order:
  1. `scripts/release.py`, which builds `plugins/skill-craft/` and the catalogs
     from source, then the push of that release commit (its CI must pass);
  2. a refresh of the marketplace on the host the harness drives. The harness
     does this itself: each marketplace run adds the published marketplace and
     installs `skill-craft` into a fresh, isolated profile, so no cached or
     earlier install is ever reused;
  3. the run, which refuses to start (the version gate) unless the local
     checkout is origin/main, origin/main has no pending change notes (every
     source change on main is released), and the installed plugin and
     ShipLoop versions equal the ones origin/main's catalog publishes.
  After a release, also update the user's own hosts (Claude, Grok, Codex) so
  their installs match what the harness tested. Before a rerun on any host,
  `run.py --preflight-only --host all` shows what each host gets; a run is not
  started on a host whose preflight refuses.
- **Batch changes, then verify the batch.** Fixes found in a round of runs
  collect on one branch; each is admitted (Change admission) and checked on its
  own footprint: the suites it touches, in parallel, plus the quick tier over
  what changed. The full hermetic tier is not run locally; it runs in CI on the
  release commit. The batch ships as one release, and the whole group is then
  verified together: every host's preflight on the new version, then the live
  runs, smallest first (a smoke case before a full product), while CI runs on
  the release commit.
- **Proceed optimistically; cancel on failure.** Presume the pending checks
  pass: release, refresh hosts and start the runs without waiting for CI, and
  run independent work in parallel. Only a failure changes course: a run is
  refused while CI has already failed, and runs in flight are cancelled (and the
  change reverted or fixed) when CI or an earlier gate fails. A failure there is fixed forward
  into the next batch, not by a release per fix.
- **Choose the verification runs from a coverage map.** Before a batch's live
  runs, map every change to the one run that proves it; each run must prove
  something no other run in the set does, and a change covered only by hermetic
  tests says so. Prefer a case that has not passed on a recent version over one
  that just did; a change that shows only under concurrency (shared state,
  temporary files) needs two runs at once. The map lives in the `batch` suite
  (`gate`, `cases`, `covers`) and the plan; the gate runs first and alone and a
  failed gate stops the costlier runs.
- **A comparison that promotes is one registered epoch (added 2026-10-30).** A
  before-and-after round whose arms are not attempts of one registered
  `promotion/5` epoch, or were graded under different evaluator digests, is a
  diagnostic. Its table may be reported and reasoned about, never used as
  promotion evidence. Wave A's round (2026-10-29) is the example: `metrics.py`
  changed between its arms, so it was compared by hand.
- **The driver is a parameter, not a code path.** The host (Grok, Claude,
  Codex), its model and its effort are chosen per run; everything that differs
  between hosts lives in one host class, and the rest of the harness reads one
  normalized event stream. A verdict must not depend on which host produced it,
  and a baseline compares only with rows from the same host, model and effort.
  What a host adds on its own (for example account-enabled plugins in a Codex
  profile) is recorded with the run, never silently removed or ignored.
- **The Claude host can run on Ollama (added 2026-10-26).** `--backend ollama` runs Claude Code headless with a model
  the local Ollama server serves (default `deepseek-v4.1-flash:1017-cloud`), the route the `ask-ollama` skill verified.
  The backend is part of the driver, recorded on every launch, and a resume keeps its run's backend. Owner's ask:
  evaluations on a cheap, fast model, independent of the Grok and Anthropic budgets.
  - *The default (owner, 2026-11-01).* An E2E run of the Claude host with no `--backend` runs Claude's own models
    (the Anthropic backend, Sonnet 5.5); `--backend ollama` runs it on Ollama. From 2026-10-26 the default was Ollama
    (owner: "switch the default e2e ... to use ollama and deepseek-flash as the models for testing"); Ollama's monthly
    usage cap blocked runs on 2026-10-29 and 2026-11-01, and the owner chose Anthropic as the default. A resume or
    regrade of a run recorded before the backend field exists stays on Anthropic, so a default never relabels an
    earlier run. A step slice (`slice.py`), the stage suite and a Claude-host run from `iterate.py` or `experiment.py`
    take the same default as `run.py`, which is the host factory's own: the session reviewer and the fan-out check
    use it too.
  - *No user credential reaches the endpoint.* The host drops every `ANTHROPIC_*` and `CLAUDE_CODE_*` variable, and
    `CLAUDECODE` and `CLAUDE_PROXY_BYPASS`. It then sets only the Ollama route: the base URL, the key `ollama`, and the
    model for the main thread, every default model class and subagents. ask-ollama found on 2026-10-24 (Claude Code
    2.1.310) that a `claude` child started from inside a Claude session sends the user's OAuth bearer to the
    replacement endpoint otherwise. A hermetic test proves that no token of the parent's reaches the child.
  - *Only coding tools.* The host passes an explicit `--tools` allowlist (the standard coding tools, plus Skill and
    Agent for ShipLoop's Improve), so the installation's own orchestration tools never reach an outside model.
    `--strict-mcp-config` keeps every MCP connector out, as for every Claude run.
  - *Ready before it starts.* A run is refused before any model starts when the Ollama server does not answer or does
    not list the model.
  - *What is not measured.* Claude Code prices the tokens at Anthropic's rates, so the run's cost is not measured
    (null, with the reason), and `--max-budget-usd` is refused. Tokens (build step 8) are the measure of cost. The
    models that served the sessions (the result events' `modelUsage`) are recorded, and a run that another model
    served is not attributable to its driver.
  - A run on Ollama is a cell of its own, by its model. It is evidence about ShipLoop on that model. It is never
    compared with an Anthropic model's run, so it never decides a promotion against one.
- Run unattended (S-14): the host and every check get closed standard input and
  a timeout; a case prompt never needs a person, and a check never waits for
  input.
- **A resume names the CLI the run itself uses** (amended 2026-10-08; anchor S-6,
  a packet stands alone and so does the prompt that continues a run, and S-4,
  the model copies a printed command). The prompt that continues a run after a
  stop, a kill or an interrupt carries `python3 "<cli>" next --run-dir "<dir>"`
  with the ShipLoop CLI of the plugin the run started on, whatever host or source
  built it. There is no bare-command fallback; a resume whose CLI file is gone is
  refused before a host starts. Basis: a Claude run built from a checkout was
  given a bare `shiploop next` (the marketplace route lost 13 turns to the same
  prompt, fixed in 7c1f1014); the command the harness prints for continuing a run
  carries the harness flags too, because a resume that drops the run's `--timeout`
  runs with no time limit (none is the default since 2026-10-24) and can outlive
  the task that launched it. It is printed only where
  those flags are the run's own: not by a regrade (`--grade-only`), whose flags
  are the grader's, and not for a run that wrote no ShipLoop state, which
  `--resume-run` refuses.
- **A resume continues the run's own driver** (amended 2026-10-09; anchor S-12, a
  baseline compares only runs of the same host, model and effort, so a run's
  identity is not a default; and S-6, the prompt that continues a run names what
  the run uses). `--resume-run` takes host, model and effort from the run's last
  launch record (`runrecord.launches`), so omitting `--host` continues on the
  host that last ran it (for a mixed-host run, the last launch's host), and it
  prints that it did; a model or effort that differs from the recorded one is
  printed too. A `--host` that names another host is refused, before any host
  starts and with both hosts named, unless `--allow-host-change` says the change
  is deliberate; a run that two hosts worked on is then a mixed-host run, named
  so by `environment.hosts_used` and `mixed_host`, read through the one reader
  (`runrecord`) every part of the harness uses. `--model` and `--effort` given
  explicitly still win, and the recorded ones apply only when the host is
  unchanged. The needs a launch declared carry to the next launch of the run (a
  resume declares the needs its last launch recorded, plus its own). A regrade
  restates the identity of the same last launch (host, model, effort, plugin
  verdict and versions) whatever the flags say, so a regraded mixed-host run is
  named by its last launch and `mixed_host` says it was not one host's; before
  2026-10-09 it restated result.json's host, which for r2-battleship-grok-none
  was Grok beside a Claude-finished run. `resumed_run.from_host` and `from_model`
  now name the last launch's host and model (they named the first launch's;
  results written before keep the old meaning). Basis: the round-2 Grok run
  (r2-battleship-grok-none) was resumed without `--host`, the harness defaulted
  to Claude, and Claude Sonnet did visits 31 to 52 under a Grok label
  (`invocation-resume-claude-1791508003.json`, and `metrics.claude_code_version`
  2.1.294 in a result that says host grok); it is the only run of the nine whose
  launch records name two hosts. What the flag guards: r2's mistake was an
  omitted `--host`, which taking the host from the record now prevents on its
  own; the flag guards against a mistaken explicit `--host` (a stale copied
  command), which no recorded run shows, and keeps a deliberate cross-host
  finish explicit and recorded.
- **A Grok refusal the harness can foresee is made in the turn** (added
  2026-11-15, owner's choice; anchor S-14, no prompt is answered in an
  unattended run, and S-6, a run survives its sessions). Headless Grok under
  `--permission-mode auto` refuses a shell call whose written files it cannot
  resolve, and that refusal ends the session: Grok asks for a person, none is
  there, and the Stop hook is skipped, so the keepalive cannot hold the turn.
  Before a Grok session starts, the harness installs `grok_preempt.py` in the
  run's throwaway profile, beside the keepalive's hooks, as a PreToolUse hook on
  the shell tool, and only for an `auto` launch. It denies the shapes its rule
  predicts Grok's check refuses, with a reason the model reads and the rewrite,
  so the turn goes on. It returns a deny or no opinion and never replaces a
  call's input: every other call, every other tool, any mode but `auto` and any
  failure of its own get no opinion, and the registered command ends in
  `|| true`, so a script that cannot start is not read as a deny. Its rule is
  the probed one (`CALIBRATED_BUILD`, pinned against the probe sessions in
  `docs/experiments/grok-headless-refusals-20261115`); outside that corpus its
  agreement with Grok is unverified, so a new Grok build is recalibrated with
  those probes before the constant moves, and a launch on another build prints
  a notice and records `build_matches` false.
  `result.json` records `preempt` (installed, kept from an earlier launch, the
  script's sha256, the calibrated build, and the denials by shape), and the
  baseline row `preempted_tool_calls`, so a run with fewer sessions says why. A
  resumed run keeps the hook it started with; a regrade reads it and installs
  nothing. Basis: 193 refused shell calls in 267 recorded Grok runs (each of the
  176 that Grok's session store kept ended its session), and one run lost
  (planning-points pp-3).
- **A resume says when Grok's check ended the session** (added 2026-11-15,
  owner's choice; anchor S-6, the prompt that continues a run stands alone).
  When the last Grok session ended on a refused shell call, the prompt that
  continues it (the resume loop's and `--resume-run`'s) adds a note after the
  resume prompt: the refused command's first 200 characters, not to run it
  again as written, and the same rewrite the hook gives. The note reads only the
  last launch's events (from `sessions.jsonl`), only for a Grok launch, and only
  a tool update whose whole text is Grok's refusal, and not when that call later
  completed or the session ended normally; any other ending leaves the prompt as
  it was. Basis: under the old resume prompt, which did not say why the session
  ended, 88 of 176 refusals were followed by another within 10 shell calls. The
  note is meant to reduce those repeats; its effect is not measured.
- **A record of the machine, of the product at stop or of the ending is not a
  verdict** (amended 2026-10-09; anchors S-12 and "Concurrency must not change a
  verdict" for `environment`, S-11 for `product_at_stop`, S-14 for
  `outcome_class`; a blocked result's honesty is a model judgement S-9 excludes
  as evidence). None of them changes `pass`, the exit code, a verdict, a baseline
  rule or the control flow (the promotion contract, above, reads them to decide whether a candidate change is
  promoted; that is not a run's verdict), and each fails open: a part that cannot be read is
  recorded as not observed with its reason, and the run goes on. A blocked run is
  never resumed or answered because a class names it (S-14). The record names
  what was measured and its limit: `overlap` is the first to the last host event
  of this run and of the run folders under its runs root, neither an upper nor
  a lower bound (see Parallel work); the host CLI build is read from the launch
  record and never probed here, so it is null, with `identity_unmeasured.host_build`, for a
  launch that recorded none and for every Claude launch (Claude's build is
  `metrics.claude_code_version`, from its init event); `outcome_class` is in
  result.json only and no baseline rule reads it. A browser capability record exists only where a
  case (`needs` in cases.json) or `--need browser` declares one, and a custom
  prompt (`--prompt`) declares none by itself: say so with `--need browser`.
  The probe runs on the harness side against a stand-in page, over `file:` and
  then over `http://127.0.0.1` (one after the other, so each browser is measured
  beside no other probe browser), and its evidence is the page title read from the
  browser's output, not the browser's exit (the audit of this design measured it on
  2026-10-09: 16 of 16 bounded launches of Chrome 154.0.8037.99 printed the title
  in 0.36 to 0.47 s; 3 of the 16 exited before the audit's 12 to 20 s ceiling and
  the other 13 were still running there and were killed, so their exit time is
  unknown; this change has not run a real browser). It stops only the process
  group of the browser it started, after the title and a short grace, and stops
  it at once when the harness is told to end. Of its three times, the 20 s wait
  for a launch that prints nothing and the 2 s wait for the stopped group to
  empty are ceilings, not tuning values; the 1 s grace is a definition (a
  browser still running after it `lingered`); all three are recorded, and the
  worst case before a host starts is about 43 s (two targets that never print).
  Nothing reads the record: an overlay that
  turned a failed probe into an environment verdict was rejected, because no
  recorded run can be suspect (the three Grok runs that motivated it were case
  `custom`, so nothing declared a browser for them) and the audit's probe of
  build 154.0.8037.99 passed on this machine on 2026-10-09; whether a probe would
  have passed on the build that v1230 and r1 used (before the Chrome update of
  2026-10-08 14:11, build unrecorded) is unknown. It waits for a real-browser calibration (10 launches from a Terminal
  tab and 10 from a Desktop task) journaled before any use is considered.
- **Every ending leaves its records** (amended 2026-10-08; anchor S-14, a run
  is judged from files, and S-9). A run the harness ends (a deadline, a
  requested stop, a spent resume budget) writes metrics.json, result.json and the
  Run Review export through the same path as a finished run, and a run whose
  harness was killed can be given them afterwards by `--resume-run <dir>
  --grade-only`, which starts no host. A requested stop (the file
  `<output>/stop`) ends the host, is never relaunched and is recorded as
  `stopped` with no process verdict (the host did not fail) however the request
  is found: it killed a running session, or it was found as a session ended on
  its own, or between two sessions (the last session keeps its own status in
  `process.sessions`); it exits non-zero,
  because the run is not finished and a suite reads exit 0 as a pass. A stop
  never answers a blocked or awaiting run (S-14). Basis: 3 of the 11 harness
  runs from 2026-10-04 to 2026-10-07 (v1200-battleship-luna,
  v1210-battleship-grok-medium, v1210-battleship-luna-xhigh) were stopped by hand
  or by the task and have no metrics.json, result.json or export; the 8 that
  ended on their own have all three. A stop that names a stage (`--stop-at`) is
  not part of this amendment: it stays deferred until planning probes are routine.
  A SIGTERM to the harness (a task runner's stop, `kill`) is a requested stop
  too, and so is a SIGHUP unless the launch ignored it (`nohup` keeps a
  detached run alive, as the README allows): the harness ends every live host
  at once, writes the same records and records `stopped` with the reason
  `terminated by SIGTERM`; a Ctrl-C on a suite is handled as a SIGTERM, and on
  a single case ends the hosts as the harness exits. This
  covers `run.py` started as a program, not `iterate.py`, which calls it in its
  own process. A SIGKILL gives the harness no chance to run anything:
  `--grade-only` is the remedy, and an orphan host of a SIGKILLed harness is
  not looked for (open). Basis: the r2 Grok run's log ends `exit 241` (-15 mod
  256, a SIGTERM) 855 s in; its host, started in a session of its own, was not
  signalled and went on writing ledger files for about 28 minutes while no
  events, metrics or result.json were being written. Which signal a task
  runner sends at its time limit is unknown (open), so the handler is proven
  for SIGTERM only.
- **A baseline row is a finished run's** (amended 2026-10-08; anchor S-12, one
  meaning for a baseline). No row is written for a resumed or seeded run, for a
  run whose engine is still active when the harness ends (a deadline, a stop, a
  spent resume budget), or for a run whose host the harness killed, by the
  deadline or by a stop, before ShipLoop wrote any state (process status
  `timeout` or `stopped`, engine status `unknown`): its turns, cost and stages
  are a fragment, and the last row of a driver is what the next run is compared
  with. A host that ends on its own, even with no engine state, is a finished
  run and keeps its row, since its own ending is what the row records. Basis: the
  existing `hang` fake with `--timeout 3` appended a row with process status
  `timeout` and engine status `unknown`, which `scan_baseline` then offered as the
  last comparable row (the first form of this rule covered only an active engine
  and let that row through; corrected the same day).
  Amended 2026-10-09 (anchor S-12 and the owner rule that unmeasured is
  unknown): a row is still written for every run that ends with ShipLoop no
  longer active, a blocked or halted one included, but it is a record and not a
  basis. A row whose engine did not reach `done`, or whose `shiploop` verdict is
  false, is never the row another run is compared with and never part of a
  sample; and a run that itself did not reach `done` is compared with nothing and
  says so, because its turns, cost and stages stop at a block. A run that two
  hosts worked on (`runrecord.mixed_host`) is counted in no measure of any cell
  (the report lists it, with its class, under the cell of the host its result
  names). A run the harness ended (a deadline or a stop killed its host, or its
  engine is still active) wrote no row and is classed "ended by the harness". A
  regrade (`versions.regraded`) restates a finished run and is not a resume; a
  real resume (`earlier_terminations` not empty, or more than one launch record)
  is not counted. Basis: r1-battleship-grok-none (2026-10-08) was itself blocked
  and printed `turns 503 -> 301, cost $14.1673 -> $8.7455` against the 2026-10-07
  Grok row, which was blocked at system-test (`verdicts.shiploop` false), as if
  cost had fallen; and `--baseline-report` over the 22 saved folders must not
  read the finished runs that were only regraded afterwards (for example
  v1230-battleship-sonnet, r1-battleship-sonnet, r1-checkers-sonnet and both
  v1190 hello runs) as resumes, which the rule "`resumed_run` is set" would do.
- **A comparison names its sample** (added 2026-10-09; anchor S-12, one meaning
  for a baseline, and S-9, the harness records and a person judges). A line that
  compares a run with earlier rows says which cell it draws on (case, source,
  host, model, effort, `planning_review` mode, and for a case with no fixed
  prompt (`custom`) the run's prompt with its own output folder masked out), how
  many rows that is, on how many builds (the digest of the installed plugin
  tree, `plugin_sha256`, because the version string does not identify a build:
  the two Battleship Sonnet rows of 2026-10-06 and 2026-10-07 both say plugin
  1.22.0 and ShipLoop 0.54.0 and have different trees, and a cost difference of
  $6.54 against $9.65 was explained between two uncontrolled builds) and on
  which host builds. `host_build` is the build of the run's first launch: for
  Claude the build its init events name; for Grok and Codex the first line of
  the CLI's `--version`, probed once when that launch started and written on
  that launch's record (a later launch records its own probe on its own record;
  the run's result keeps the first launch's). It is null for every launch made
  before the probe existed and is never probed afterwards, because today's build
  stamped on a past run would be a made-up fact. A null identity field carries
  its reason in `identity_unmeasured` (launch predates the field, probe failed:
  not found, non-zero exit, silent or hung, an unreadable plugin file, no stamps,
  planning window still open), so a bare null is never all there is. The line
  states facts: the plugin tree is the same or different, the host build is the
  same or changed, the cell has n rows on k builds. It makes no claim that a run
  is within, above or below its history and sets no threshold: for exchangeable
  runs with nothing changed and no ties, a new run falls outside the range of the
  earlier n with probability exactly 2/(n+1) (2 times in 4 at n = 3), and with ties
  (turns are integers) at most that, so such a claim
  supports nothing until a sample size is justified by the owner. A mixed-host
  run, a run that did not reach `done`, a run the harness ended, a resume and a
  seeded run are listed in the report with their class and counted in no measure
  of the cell. A cost or turns figure the harness itself calls a lower bound (a
  session that may never have reported) stays marked as one wherever it is
  summarised: the printed report, the `baseline vs` line, the follow-on line, the
  progress line and the baseline report. A count of overlapping runs from recorded
  spans is a count and not a bound: it misses a run that left no record or a row
  from before the span existed ("unknown"), and it can include a resumed run's
  pause (a span runs from the first to the last stamp, and r2-battleship-grok-none
  has a 32-minute gap). On the saved runs every one of the 15 overlaps of a counted
  run was a real one (checked against the active intervals of the timelines, split
  at gaps over 10 minutes). One predicate (`row_matches`, behind `matching_rows`)
  decides whether a row is a basis for a run, and the live line and the report both
  use it. The report differs on purpose in two ways, named here: it takes host,
  model, effort, `planning_review` mode and prompt hash from the run's own folder
  for a row that predates them (every field it supplied is listed in `recomputed`;
  the live rule never does, so such a row stays no basis for a live comparison);
  and a row with no prompt hash of a named case sits in the driver's only cell, or
  in a cell of its own when the driver has several prompts, because the live rule
  would match it with any of them and the report cannot say which. Transitional
  break, named: of the 23 committed rows, 15 name no host, model or effort and were
  never a basis; 6 (v1200-hello-sonnet, v1220-battleship-sonnet,
  v1230-battleship-sonnet, r1-checkers-sonnet, r3-battleship-sonnet,
  r3-checkers-sonnet) name a driver, carry no prompt hash and are cases with a fixed
  prompt, so they keep comparing with a new run of the same driver (the prompt key
  applies to a named case only when both the run and the row carry one); the two
  Grok `none` rows (v1220-battleship-grok-medium-none and the blocked
  v1230-battleship-grok-none) are case `custom`, where the key always applies, so
  they match no new run until a row with the hash exists. The promotion bullet
  above ("no worse than the style's baseline") is not edited: giving it a number is
  the owner's decision.
- **A run leaves nothing listening** (amended 2026-10-08; anchor S-11, a
  lesson a contaminated run commits is retained as knowledge, and "Concurrency
  must not change a verdict"). When a host session ends, and once after the
  case checks, the harness stops every TCP listener of its own user whose
  working directory or command line lies under that case's output folder, and
  records what it stopped, or could not stop, as `left_behind` in result.json
  (an optional key: where the process table could not be read the record says
  `observed: false` and why, and never reads as none). It is a record and not a
  verdict, and a regrade (`--grade-only`) reaps nothing, since a live host may
  be running. A launch, and `--preflight-only`, is refused while a listener sits
  under another case's output folder whose harness is not alive (liveness is a
  held lock on `<output>/.harness-lock`, which the kernel drops on any death, so
  parallel runs are not refused); the refusal has no override and names the
  process, because a leaked process is stopped by pid. A `--resume-run` of a
  case whose harness is running (its lock is held) is refused too; a regrade
  is not, since it starts and stops nothing. That a finished case
  folder served by hand blocks every later launch the same way is a choice: a
  printed warning with a recorded `stale_listeners_at_start` was weighed and not
  taken, because the round-2 contamination was a launch that went ahead.
  Basis: pid 63973, the
  `node server.js` of the r1 Checkers run's model, parent pid 1, bound `*:3457`
  from 10:49 local on 2026-10-08 (that run exited rc 0, so no kill ran, and the
  model's Bash call has a process group of its own, which the harness's
  group kill never reaches); both r2 runs chose `PORT=3457`, both met
  `EADDRINUSE`, and the Checkers run committed a false lesson about a
  "foreign" server to its returned repository (r2-checkers-sonnet
  `docs/shiploop/environment.md`). Limits: non-listening leftovers, UDP and
  unix-socket servers, and a server whose working directory and command line are
  both outside the folder are not reaped; a pair of concurrent runs still
  shares loopback (see Parallel work).
- **A fidelity block is a record, never a verdict** (amended 2026-10-09; anchor S-9, "a check that ran nothing is not a pass", and S-1, S-4, S-5
  and S-6, the clauses its rows are evidence about; the S-15 rule that a measure is scored beside reliability until a style has a baseline).
  Basis: rounds 1 to 3 of the bounded improvement loop spent 17 hand-mined lens reports on counts the run's own records hold (which stages
  rest on a script-run record, how many verify rows ran a test, which refusals came back unchanged, the two `sed -i` edits of
  `return-plan.md` in the round-1 Sonnet runs, the `pkill -f "node server.js"` commands that stopped sibling servers). `metrics.json` therefore
  carries a `fidelity` block (`test/shiploop_e2e/fidelity.py`, built once per run or regrade by `run._main`), and these rules bound it:
  1. It changes no verdict, exit code, baseline row, comparison or run, it is not shown to the model, and it starts no process and sends nothing to a
     model. It is not copied into `result.json`, whose explicit subset is the same as for `planning`.
  2. Unmeasured is unknown. A part whose input is absent, whose engine records are of another layout (an older stage table, a packet layout
     without the older `-improve.md` files, which only an older engine writes) or whose event stream holds no tool call (a regrade of a run whose stream is gone) is null with its reason in the
     block's `unmeasured` map, never 0 and never a pass. A focused or regression row of a verify record whose `counts` are null is unmeasured, not
     a pass (S-9): such a row does not show that a test ran (the v1220 Sonnet run has 34 of 34 such rows and the v1220 Grok run 30 of 30). The same
     holds for a figure nothing measured: `accepted_ran` is null when no verify row carries the key (an engine that does not record it), `zero_ran` is
     null for a suite with no counted row, and `repeated` is null when no refusal could be given a stage. The release-verify record is shown with its
     own `passed` and is never worded as a pass: the engine writes what it observed before it decides. Two readers of the verify records exist (the
     regex `metrics.verifications`, which baselines use, and the JSON reader); a block built from a folder where they disagree names both values in
     `unmeasured["validation.readers"]`.
  3. A heuristic part (script-owned edits, name-pattern kills, model commits, refusals read from tool results) is a list of facts for a reviewer to
     confirm: no hit is not proof, and a hit can be a quoted string that read as a command, so the list is neither a lower nor an upper bound. Known
     misses, each pinned by a test so it is not forgotten: an edit of a script-owned file by interpreter code (the round-1 `python3 - <<EOF ...
     open(p, "w")` rewrite of `return-plan.md`), a shell `apply_patch` or `git apply`, a kill by numeric pid (a model's own job and a sibling's
     process look alike), a relative path after `cd` for any file but the three workspace files that are matched by name (`return-plan.md`,
     `return-receipt.md`, `workspace.md`), and a ShipLoop verb a model's wrapper script hides from the command (the refusal is still found from the
     result text, with the verb `unknown`). The README lists the rest (a kill by port, `install`, `truncate`, `cp -t`, `find -exec` and `xargs`
     writes, a redirect written without a space). The owned set the edit detector reads is anchored to the run directory and the Improve and
     Until Loop directories, so a product file named `start.json` or `packet.json` is not listed. `model_glue` stays frozen so baselines compare, and
     its write reason is narrower than the edit list (it does not read `sed -i`, `perl -i` or the workspace names, and it reads `mkdir`). It also does
     not read inside a Codex `zsh -lc "..."` string, so a Codex glue count is not comparable with the fidelity lists: it misses a command at the
     first position of the wrapper (shown on a constructed string) and, on the one recorded 1.21.0 run, it read three lines of a heredoc's prose as
     commits (events 731, 776 and 779). Only the fidelity detectors unwrap such a string.
  4. There is no pass or fail table. No row of the block is a clause verdict until a style has a baseline for it and a later dated amendment says
     which rows are verdicts. An earlier design that scored eight clauses was set aside because S-10 as written would have failed 2 of the 11
     saved Claude and Grok runs (a work item's first reflect-and-revise has no Improve child by design), S-9 would have passed null counts, S-4
     would have passed beside wrapper scripts, and S-15 says narratives are not a verdict.
  5. What no script checks stays with a reviewer, and the README names it: whether one call carries one step (S-2), whether the cards agree with the
     scripts (S-3), packet size (S-7), technology-agnostic wording (S-8), one implementation of each mechanism (S-12) and generality (S-13), and also
     the truth of a model's sentence, the strength of a test's oracle, and whether a text is clear. The `file` class is satisfied by citing any
     file, so it is a reading aid and never a target.
  The one measure of the main tenet in action (the first call after a Grok compaction) belongs to the clear-context group, as `fresh_starts`, and
  is not built here. Non-regression: only keys are added (`fidelity` in `metrics.json`, and a `tools` argument to `metrics.collect`, an `event` argument to
  `ToolLog.call` and `ToolLog.result`, an optional `limit` to `failure_line`, and the new `ToolLog.sequence`, `ToolLog.failure_events` and `metrics.target_paths`); `shiploop_failures`, `model_glue`, `script_verifications`, the planning
  block and every baseline row keep their shape, and S-1 through S-15 are not weakened because nothing here gates a run.
- **A fresh context is recorded, not scored** (amended 2026-10-09; anchor S-6, the main tenet: "a clear-the-context
  probe at a stage boundary and inside a stage" is the admission test for moving grounding out of a packet, and no run
  ever made one on purpose). Phase 1 of the audited safer alternative: it records what a fresh context did and builds no
  trigger and no kill. The harness writes `<output>/sessions.jsonl`, append-only: a `start` row before each host launch
  (`kind` `first`, `fresh` or `continued`, `reason`, `events_line`, `t`, `told`, the CLI and run directory the resume
  prompt named, stored as values because the Claude host passed its prompt in `-p` and kept no prompt file when this was
  written (since 2026-12-08 the Claude, Codex and Antigravity hosts read the prompt on standard input and Grok from its
  prompt file), and `engine`, the
  ledger as the session inherits it) and an `end`
  row after it (end time, last events line, status, and the engine revision and last accepted action read from the ledger
  at that moment). The host's own events cannot give these boundaries: Grok repeats `available_commands` (the 2026-10-08
  r3 run has 237, so its `unreported_sessions` read 237). `metrics.json` gains a passive `fresh_starts` list: one block for
  every `fresh` start (a `--resume-run`, the session after an `--interrupt-at`) and every compaction (Grok's
  `auto_compact_completed` event; a Codex compaction from its rollouts; no Claude compaction is detected, because no
  recorded Claude stream shows one), each over the events from the fresh start to
  the tool call that got the next accepted action accepted. The action is the first one the ledger accepted after the
  start (the start row's `engine.accepted` names it exactly; without it, the first one stamped at or after the start's
  second). The call is the last `complete` that names it or its Improve stage (an older run's `improve-complete`), did not fail, began before the second of
  its accept stamp ended and returned at or after the stamp. The stamp is whole-second truncated, so a cut at the stamp
  loses the call and a cut a second later keeps the next one (both seconds are recorded), and the producer
  `complete` that parks the action at its Improve stage returns long before the accept and is not the call. A window the records cannot place this way is
  `measured: false` with its reason and is never extended to a later action: the action was accepted by something that
  left no event (an orphan host, a script the window does not see), only a call that parked it was seen, or, in a run
  with no `sessions.jsonl`, another host session began or ended inside the window. A `continued` session does not cut a
  window (it keeps the context); the next `fresh` one does. A run with no `sessions.jsonl` lists only its
  compactions, and `fresh_starts_unmeasured` says `not recorded` (a sibling key: the top-level `unmeasured` map is for counters). The same
  key says `partial` where the first recorded session is not the run's first, and names a host whose compactions are not
  detected (Claude's, a Codex run without rollouts), so an empty list is never read as a measured none.
  *What it tests.* The production recovery path: the resume prompt, which names the `next` command (the rule above), plus
  the packet that command prints. It is not S-6's "a model holding only the next packet", and a compaction carries no
  recovery command at all. The files of the old session stay on disk and the harness reaps its servers, which a real
  `/clear` would not; Claude's auto-memory and the user's global instructions load into both sessions.
  *Lower bounds and unknowns.* `rewrote` (a path a file-edit tool wrote both in the same stage before the fresh start and
  after it) is a lower bound whose scope reads "none seen by file-edit tools": the tool log sees write, edit, replace and
  create tools only, and Claude writes most files by shell. Failures in the window are a lower bound too (a wrapper
  script written in an earlier session is not known to the window). A figure the records cannot show is null with its
  reason; an unknown is never a pass and never a zero.
  *No verdict.* The engine's own records cannot show redone work: S-1 and the navigator refuse a stale or replayed action,
  so such a check cannot fail on a live run, while the r3 fresh session spent its 164 s reading five product files and
  running the test command three times. If a later phase adds such a check it is named `continuity`, it is necessary
  and not sufficient for S-6, it never reads a null as a pass, and S-6's "shows no redone work" stays a reader's
  judgement over the recorded blocks until a redo measure is settled (after three live probes). Nothing here names a
  pass, adds a verdict, a threshold or a baseline key.
  *The recorded accidental probes are not clean samples.* The r3 Grok session was resumed after its old session went
  silent for 126 s at an unfinished auto-compaction; the r2 Claude fresh start follows a 1933 s gap that holds stages
  accepted by an orphan Grok host which wrote no events; the four Luna xhigh resumes mistyped the run directory in two
  of their first `next` calls. They reproduce as fixtures (r2 Claude start: 6 calls, 21.8 s to the submitting call, accept
  stamp 22.7 s; r3 Grok: 23 calls, 163.2 s to the `complete` call, stamp 164.0 s; Luna xhigh: of 4 first `next` calls 2
  failed with exit 2, 1 was exact and 1 differed only by `/./`), and they are not used to set expectations.
  *Non-regression.* Additive keys and one additive file: the baseline row, every verdict and S-6's own text are unchanged,
  and `result.json` gains no key. A fresh context gets no new gate. `ToolLog` is fed through one method for the whole-run
  reading and the windowed one (S-12). The stage rows change in two ways, both corrections, and `result.json` carries the
  stage rows too (it copies `metrics.stages`), so it changes with them: a stage with no events no longer carries a zero-call
  `context`, and a Grok model call is counted in a stage's `context.calls` (a mixed-host run showed `calls: 0` beside a real
  peak; r2's `result.json` carries such a zero context).
  *Dispositions.* `--clear-at`, its kill logic, an `accepted_files` hash compare, the extra snapshot fields and a redo
  measure are not built. The README and LEARNINGS deferral of a stage-named trigger stands: phase 1 does not reverse it,
  and the documented path is an external watcher that creates `<output>/stop` when `state.md` shows the target boundary,
  then `--resume-run`. Phase 2 (`--clear-at`) is built only if the first live probes show that the stop file's overshoot
  (the watcher's 0.5 s poll plus the harness's 2 s one) or the two-invocation procedure is inadequate. Engine movement between the kill and the
  fresh session is read from the revisions the killed session's `end` row, the fresh session's `start` row and its first
  `next` result carry (`after_kill.moved`), never from an invented wait. *Evidence.* test/shiploop-e2e-reorientation.test.py, over compact extracts of the saved runs named
  above (test/fixtures/reorientation/).
- **A planning_review mode is an option of a named case** (amended 2026-10-09; anchor
  S-13, a case's specifics stay in the case catalog, and this SPEC's rule that a baseline
  compares a run only with its own driver and case). `--planning-review stage|none` works
  with `--case` as it did inside a `--prompt`. `none` appends the run option to the case's
  prompt, with the absolute path of the plugin's Improve card as `--improve-skill`, which the
  S-10 carve-out of 2026-10-05 requires for that mode, and the card is looked for as soon as
  the plugin directory is known, before any host CLI runs. `stage` is the engine's default:
  it appends nothing, so a `stage` run has the prompt of a run without the option.
  `invocation.json` records `planning_review` and `improve_skill` (null when the option was
  not given); the mode a baseline row compares by stays the one `state.md` records. A
  resume names the run's own value or none. Basis: the Grok `none` runs of 2026-10-06 and
  2026-10-07 (baseline rows 2026-10-06T18:17 and 2026-10-07T10:17) and rounds 2 and 3 were
  launched with `--prompt` and `--check`, so their case is `custom` and their style null:
  they compare with any other custom run, and no measure a case declares can reach them. A
  regrade cannot give such a saved run a mutation or an acceptance block either: its
  `invocation.json` still says `custom`.
- **Delivered quality is recorded, never judged** (amended 2026-10-09; anchor S-9, whose
  known limit is that the strength of the delivered tests is model-judged: the 15 Battleship
  tests of r3 passed three hand-made page mutants, and 8 of 17 hand-made mutants survived
  there; also "Concurrency must not change a verdict", and S-14 for the stop). After the
  host and the case checks, the harness measures the product the run returned, in this
  order and within these limits:
  - **Gate.** Only a delivery that is finished and returned is measured: `shiploop` and
    `committed` pass, the engine is not active, no stop was requested and the harness was
    not told to end. Otherwise the block is `{observed: false, reason}` (r3-battleship-grok-none
    is active with no tracked file). The measures run under the case lock the harness already
    holds and never take another (a second non-blocking lock in one process fails by
    design); a regrade runs them too, and records `observed: false` when another harness
    holds the case. A regrade that cannot measure keeps the earlier observed block and
    records its own reason beside it (`quality_regrade_skipped`), so it never replaces a
    measurement with a gap.
  - **Order.** The phase runs last. result.json (without `quality`), metrics.json, the Run
    Review export and the baseline row are written before it; the phase then adds its block
    to result.json and nothing else. It can add minutes after the host ends and a task
    launcher's limit is near 30 minutes: a kill in the phase must not lose any record that
    exists today. The baseline row carries no `quality`, so nothing waits for the phase.
  - **Processes.** The copy lives under `<output>/quality`. Every child (a test run, a
    syntax check, the product's server) starts in a group of its own, is registered with the
    harness's live groups so SIGTERM and exit end it, and runs under a preload that refuses
    the case's declared fixed ports (below). When a child's leader exits the harness ends
    the whole group before it reaps the leader, because a process a test run left behind
    shares the group and an unreaped leader still pins its id; a hung leader is ended the
    same way. A group is signalled only while its leader is alive and leads it, or has
    exited and is not yet reaped, never after the leader was reaped (the harness's one guarded
    group kill, `listeners.end_group`, since the 2026-10-09 integration). A requested stop (a
    signal or `<output>/stop`) is checked before every run and ends the phase; listeners are
    stopped under `<output>/quality` only, also in a regrade, which reaps nothing else. The
    time limits are ceilings and not tuning values: a test run that reaches the first
    (10 s, the limit the prototype sweeps used beside suites of 0.23 to 1.27 s) is counted
    as a hang, a caught mutant counted also as a `timeout`, so changing it changes results;
    the second (the whole phase) leaves the mutants it did not reach as `not_run` and sets
    `ceiling_hit`. Mutants are taken round-robin across files so that a ceiling hit leaves a
    sample of every file.
  - **Fixed ports.** A delivered product defaults to a port its prompt names (3000), and a
    mutant of the line that reads the environment, or of the guard that keeps a server from
    starting under test, listens on it whatever `PORT` says. The phase therefore never lets
    a child bind or connect to a port the case declares (`quality.refuse_ports` in
    `cases.json`): a Node preload in the JS catalog makes the call fail as an address in
    use or a refused connection, and counts it (`port_refusals`). A delivery whose own
    unmutated tests touch a declared port is `observed: false` ("its tests bind a fixed
    port; not run") and nothing of it runs further. A mutant that is caught with a refusal
    counted keeps that marker (`port_refused`), and its kill record shows the count. Without
    this, a mutant could answer a sibling case's or a sibling model's `curl` on that port,
    and a held port read as a caught mutant. Recording which declared ports are busy before
    a launch, and refusing a launch when one is bound, is not built here: the record belongs
    to the environment and overlap record of group G4, and refusing or serialising is an
    owner decision (SPEC, Parallel work, is unchanged).
  - **Confirmation.** A failing run is run once more before a mutant counts as caught. A
    mutant that failed once and then passed is `unconfirmed`: neither caught nor survived,
    out of the ratio, both outcomes recorded. Five sweeps of one saved delivery gave 78 of
    86 four times and 80 of 86 once, with the two extra kills passing three of three when
    run alone: a single failing run is not a measurement on a loaded machine. Each caught
    mutant records the first failing line of its run.
  - **Comparability.** A ratio belongs to one operator catalog (`operator_id`, currently `js-3` as of 2026-12-07 after scoping `check|checks|verify` test-runner scripts under `scripts/`, `tools/`, or `bin/` out alongside `js-2`'s 2026-12-04 `e2e/` and generic `e2e`/`smoke` exclusions; `js-3` was published on 2026-12-07 and the owner accepted it that day, after it was published, on the conditions that follow) and is
    compared only with a ratio of the same id. The id is stored beside every ratio the harness
    keeps. A prediction's verdict on a mutation ratio is unknown when the attempts of one arm,
    or the two arms, do not share one id. A ratio of an earlier id is
    counted again under the current rule from its run's saved per-file rows
    (`quality.recount`) before it is set beside a ratio of the current id; a ratio whose
    operators or masking differ from the current ones cannot be, and is not set beside them.
    A ratio is neither an upper nor a lower bound of
    anything: equivalent mutants that survive lower it, and hangs, a port collision or
    load-induced failures counted as caught raise it, which is why timeouts, port refusals
    and unconfirmed mutants are separate counts. A file with no sign of being loaded by
    the tests is reported as such (`loaded_by_tests: false`), because all its sites survive;
    the signs are the baseline run's coverage record and a confirmed, non-timeout caught
    mutant of the file, so false is a lower bound of what ran (a server the tests stop with a
    signal writes no coverage) and true is a sign, not a proof. The saved deliveries keep
    the page's JavaScript in an HTML file or in a string of `server.js`, which no operator
    reaches; the block names the HTML files with inline scripts and their line counts
    (`uncovered`) beside the lines of JavaScript it mutated, and a layout that moves page
    code into a `.js` file changes the ratio for a reason that is not quality. A delivery in
    a language with no operator catalog reports `observed: false`, never 0.
  - **Held-out acceptance** (Checkers only; the Battleship set passed 5 of 5 deliveries and
    separated nothing) is written by hand from the case's prompt, lives only in
    `cases.json` and `checks/`, and runs inside the harness process, so no check text or id
    reaches a harness argv, a prompt or a file under `work/`. A model on the same machine
    reads argv: the r3 Checkers model printed the Grok harness's argv with `pgrep` (events
    550 and 570). `held_out_seen` counts the host events that name a held-out script, the
    checks folder, `shiploop_e2e/cases.json` or `E2E_CHECKS`, and is null, never 0, where
    the events cannot be read. A count of 0 says no event names them, not that the model
    never read the script: the harness prints the repository path of `checks/` in its own
    command line and resume prompt. Each check is calibrated against a hermetic reference
    server with one defect switch before it is admitted.
  - **Hosts.** Attribution (`hosts_used`, `mixed_host`) is `runrecord.hosts_used` and
    `runrecord.mixed_host` of the run's launch records, never `--host` and never a second
    computation: r2-battleship-grok-none was started by Grok and finished by Claude. A run
    with no launch records has `hosts_used: null` and says why.
  - **Claude memory.** The writes a Claude session made under `~/.claude/projects/*/memory`
    are computed from the run's events (a `Write`, `Edit` or `MultiEdit` call), so a
    regrade reproduces them from the run record and not from a profile the owner can prune.
    The list covers Claude's tool calls only: a run that other hosts also worked on says so
    in `notes`. Nothing is deleted and no environment variable changes a host: a run's
    behaviour is unchanged.

  Non-regression: `quality` is an optional key of result.json and is in no baseline row;
  `scan_baseline`, `stage_diff_lines` and every verdict ignore it; no host argv, environment
  or profile changes. Tool knowledge (the operators, how a test runner reports its count,
  which files a run loaded, the port-refusing preload) sits in one catalog keyed by
  extension (S-8, S-12), product knowledge in `cases.json` and `checks/`, and the engine's
  one test-count reader is reused, not copied. Dispositions of the design audit of
  2026-10-09: not built are the port lease and port serialisation (an owner decision), the
  record of busy declared ports and the overlap record (group G4's environment record is
  their home), `CLAUDE_CODE_DISABLE_AUTO_MEMORY` (a behaviour change of every Claude run: an
  owner decision) and the argv exec scrub (classed document-only by the round-3 synthesis;
  a named case carries no check text in its argv, and a custom `--prompt` and `--check` run
  still does; Claude's and Codex's prompts stayed on their hosts' argv then, and since
  2026-12-08 reach the host on standard input instead; abbreviated options such as `--chec` would also have
  bypassed a scrub); the name-pattern kill count belongs to the fidelity record; the UI
  observation waits until a browser can be clicked through a debugging connection; the
  Battleship acceptance set is dropped. Basis: the prototype ratios (r3 Battleship 0.56
  against 0.74 to 0.82 for the other Battleship deliveries, Checkers 0.81 to 0.91) were one
  sweep each by other code with the same operators, two of them (v1230, r2-battleship-grok-none,
  a mixed-host run) never recomputed here, and are read as "r3 is the lowest of the
  Battleship deliveries compared, consistent with the hand finding, not separable from
  run-to-run spread", never as a ranking.
- Start from an empty directory, or for a follow-on case, from a clean copy of
  an earlier run's checkout. The harness leaves no files of its own behind.
- Case products are disposable probes. The repository a run builds (and any
  follow-on copy of it) lives outside skill-craft; the harness refuses an
  output directory inside the checkout. A product is never committed to
  skill-craft, merged into ShipLoop, or copied into a reference or fixture.
  What skill-craft keeps is the harness: its code, case prompts, product
  checks, baselines and learnings.
- Never print packet text or run markers into a session that is not the run's
  host.
- After each run, retain its learning commit under Purpose, including the
  suite, case and clauses confirmed or violated. Retained ShipLoop changes
  also record their qualifying E2E round in LEARNINGS.md; a rejected or
  unqualified experiment keeps the empty learning commit and raw external
  evidence, without adding rejected journal/evidence files.
