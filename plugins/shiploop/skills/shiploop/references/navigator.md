# Navigator execution mode

Navigator protocol 4 is the only ShipLoop protocol. It is a small,
script-owned graph that returns exactly one current owner: a producer stage or
the selected actual Improve skill for that producer. Improve is a stage of its own (`improve`) with
its own action id after each reviewed stage. ShipLoop's `state.md`
persists SDLC traversal. Improve follows the Until Loop runtime bound by its
selected card and owns review iterations, child state, and convergence. The
script imports one matching child result before it selects another producer.

Every run recorded with `planning_review: stage` (the default) includes
[experiment-informed planning](planning-experiments.md); a `none` run has no Plan Improve
child, so no experiment and no reconciliation. Its initial Plan Improve
child can return a stopped, evidenced upstream-reconciliation need. The parent
archives it through `improve-reconcile`, records a non-success result, and reruns
the fixed suffix from discovery, research, spec, or test strategy. This is the
only pre-dispatch return edge; successful Improve import keeps its normal gate.
A saved run from navigator v1/v2/v3 or the removed managed and legacy modes is
refused with an error naming it.

```mermaid
flowchart LR
  P[Current producer prompt] --> R[Producer result]
  R -->|Reviewed planning stage, a step's document stage or last reflect-and-revise| I[Improve stage: actual Improve skill]
  R -->|Any other stage| F
  I --> U[Bound Until Loop cycle]
  U -->|Incomplete| U
  U -->|Accepted| C[Import evidence and final result]
  C --> F[Script routes the final result]
  F -->|done| N[Next producer]
  F -->|blocked| B[Wait for resume, then same stage]
  F -->|send-back, test-spec to document| SB[The item goes back to its step plan]
  F -->|send-back, system-test or release-verify| SO[The stage that wrote the plan reruns]
  F -->|add-work, outer only| W[New work items enter the inner loop]
  N --> P
```

The route is the same for a direct result and an Improve stage's final result.
The Improve review can change the result the stage imports, so a reviewed `done` can become
`blocked`, `send-back` where the stage allows it or, at an outer stage, `add-work`.

The 23 producer stages are fixed by the stage table (`scripts/shiploop_stage_spec.py`):
prelude `intake`, `discovery`, `research`, `spec`, `test-strategy`, `plan`,
`prepare`; inner `step-plan`, `test-spec`, `validate-existing`, `implement`,
`test`, `document`, `reflect-and-revise`; and outer `system-test-author`,
`system-test`, `product-acceptance`, `release-plan`, `release-check`, `release`,
`release-verify`, `operations`, `handoff`. The 7 inner stages form 4 phases:
Plan (`step-plan`, `test-spec`), Validate existing (`validate-existing`), Build
(`implement`, `test` and `document`, once per step, each step then committed by
ShipLoop's [commit stage](#step-commits)) and Reflect and revise (`reflect-and-revise`).
`verify` is retired (design T §9.1 2b-4): its gates run inside each step, and its
entry-point trace is each step review's. Every instantiated producer records a result,
including a justified N/A output. The planning producers (`spec`,
`test-strategy`, `plan`, `step-plan`, `system-test-author`,
`release-plan`; `step-plan` only for the first work item and for an
item that was sent back), each step's accepted `document` stage and the successful
`reflect-and-revise` that leaves no work item pending are then followed by the actual
Improve skill; every other result is accepted on its own checks and the script
selects the next producer directly.
`plan` and every inner stage do their work inside one bound Until Loop started by the
packet's literal command, with a ShipLoop-authored contract and receipt under `loops/`
([stage Until Loops](inner-loop.md#stage-until-loops)). ShipLoop accepts `plan` or an inner
`done` only with a receipt that matches the contract rebuilt from state,
and only after the stage's script gates pass: the expectation checks at
`validate-existing`, the [lint gate](run-options.md#script-owned-lint) at
`implement`, `test` and `document` (document's on its own lines), ShipLoop's base and candidate
[test runs](test-loop.md#test-loop) at `test`, and at `document` a rerun of what
its own edits could affect. Each loop prints its own repeat condition; the
`implement` and `test` loops carry the
[pass-or-stop rule](test-loop.md#tests-pass-or-the-step-stops).
No stage contains a copied Improve policy or independently counts review passes.

## Whole-run map

```mermaid
flowchart TD
  subgraph PRELUDE[Prelude: root owns the cursor]
    intake --> discovery --> research --> spec[spec ✦] --> ts[test-strategy ✦] --> plan[plan ✦] --> prepare
    plan -. "Plan Improve reconcile" .-> discovery
  end
  prepare --> SP
  subgraph INNER[Inner loop: once per work item, the item record owns the cursor; every stage runs one Until Loop]
    SP[step-plan ✦ steps, commands, expectations] --> TS[test-spec]
    TS --> VE[validate-existing ⛔ expectation checks; all match: no packet]
    VE --> IM[implement, per step ⛔ lint gate]
    IM --> TE[test ⛔ lint gate, base run, candidate run]
    TE --> DOC[document ✦ ⛔ lint gate, rerun; then the step's commit]
    DOC -->|next step| IM
    DOC --> CF[reflect-and-revise, skill decision]
    CF -->|more items| SP
  end
  CF -->|"last item ✦ end review"| STA
  subgraph OUTER[Outer loop: root owns the cursor]
    STA[system-test-author ✦] --> ST[system-test] --> PA[product-acceptance] --> RP[release-plan ✦]
    RP --> REL[release-check → release → release-verify → operations → handoff]
  end
  OUTER -. "add-work: new work items" .-> SP
  REL --> done
```

✦ starts an Improve stage. A run recorded with `planning_review: none` starts no Improve
stage at `spec`, `test-strategy`, `plan` or `step-plan`: those four are accepted on
ShipLoop's checks at `complete` and the graph advances; each step's `document`, `system-test-author`,
`release-plan` and the last `reflect-and-revise` keep their Improve stage. ⛔ is script-enforced:
`validate-existing` is not accepted while an expectation check does not match its state;
`implement`, `test` and `document` are not accepted while the lint gate reports an unwaived new
finding; `test` is not accepted until ShipLoop's base run finds no new test ID passing on the
step's base and its candidate run passes every recorded command at its floor; `document` is not
accepted until what its edits could affect has rerun and exited 0; and a step's review is not
imported while a line it changed has a new finding or a step command fails. The outer
`system-test` and `release-verify` rerun their own recorded commands the same way. No count of
refused runs stops `done`: a failing command is fixed and resubmitted, or, when the plan is what
is wrong, the stage takes its own remedy: `send-back` back to `step-plan` at an INNER stage, or
`add-work` with corrective work items at the two outer stages, which have no step plan to revise.
A command that times out or cannot start refuses the stage but is recorded `could-not-run`; the
stage's remedy is accepted after it on ShipLoop's own record, without a new loop packet. Each
inner stage loops inside its bound Until Loop until its exit condition holds or the step reports
`send-back` (or `blocked` for what only the user, an access grant or an outside dependency can
resolve).

| | Inner loop | Outer loop |
| --- | --- | --- |
| Runs | once per work item, over one shared graph | once, unless `add-work` reopens it |
| Improve stages | `step-plan` (only when `planning_review` is `stage`, and only for the first work item and an item that was sent back), each step's `document` stage (one review of the step's code, tests and docs before ShipLoop commits the step), last `reflect-and-revise` | `system-test-author`, `release-plan` |
| Outcomes | `done`, `blocked`; from `test-spec` to `document` also `send-back`, back to `step-plan`; no `repeat` (the stage's Until Loop repeats) | `done`, `blocked`, `add-work` with new work items; `send-back` at `system-test` (to `system-test-author`) and `release-verify` (to `release-plan`) |
| Going back | `send-back` returns the item to `step-plan`; `reflect-and-revise` replaces the future queue | `add-work` appends items; after their end review, outer restarts at `system-test-author`; `send-back` reruns the target and every stage after it |
| Script-owned checks | a loop contract and terminal receipt at every stage; the step plan's commands, expectations, skills and each step's `proof` at `step-plan` (a Proof needing a test the base lacks or a later step's file is refused); test-spec IDs at `test-spec`; expectation checks and the preparatory commit at `validate-existing`; lint gate at `implement`, `test`, `document`; each inline step's Proof at `implement` (rerun before importing a review that changed the step); base and candidate runs at `test`; a rerun of what the edits could affect at `document`, then the step commit once its review is accepted; skill decision and skill commit at `reflect-and-revise` | test reruns at `system-test` and `release-verify` |

The graph describes order, not a substitute for engineering judgment. The prompt
does not dictate exact prose, a check-manifest layout, a byte comparison, or a
specific command. It requires a substantive producer result and, at an Improve
checkpoint, an actual Improve review before a success edge can release that output. RED is
ShipLoop's base run at `test`: each new test fails on the item's base. Before
`implement`, only `validate-existing`'s known small preparatory fix may change a
product file. A blocked Improve child leaves its parent incomplete.

Apply the [stage readiness and completion map](testing-and-documentation.md#stage-readiness-and-completion)
to the current artifact. Definition fixes criteria; test planning allocates
surface/phase and prerequisites; test authoring supplies checks; verification
records actual outcomes. `product-acceptance` assesses due pre-release evidence
and retains pending release verification. `release-verify` observes the required
post-release consumer behavior. Carry the same clause/case locators through
Improve and recovery; these duties add neither graph nodes nor semantic counters.

### One stage, in detail

Every stage of the map runs this loop. The scripts hold the route; the model does one step and returns one result.

```mermaid
flowchart TD
  PK["Packet: duties, result template, callback"] --> WK["Model does one step and writes the result file"]
  WK --> CB["Model runs the callback: complete, or check first"]
  CB --> GT{"Script gates"}
  GT -->|"refused: the message names the exit"| WK
  GT -->|accepted| RV{"Reviewed by Improve?"}
  RV -->|"yes (✦ in the map)"| IM["Improve stage: review, then complete imports it"]
  RV -->|no| SV
  IM --> SV["Script saves state.md and the trace, picks the next stage"]
  SV --> PK
  HK(["Hooks: keepalive Stop, session end, status"]) -.-> WK
```

A refusal changes nothing: the run stays on the same action, and the model fixes the cause and runs the same callback
again. `check` runs the same gates, accepts and counts nothing, and records one answer that `complete` takes while nothing
it read has changed. A field too long for its place in the packet is printed cut and written whole to
`RUN/fields/<action>-<field>.md`; no gate refuses a field for its length.

### Where each part of the map lives in code

| Part of the map | Source of truth |
| --- | --- |
| The 23 stages and their three phases | `shiploop_stage_spec.STAGES`, `PRELUDE`, `INNER`, `OUTER` |
| ✦ Improve stages | `shiploop_stage_spec.reviewed_stages` (planning stages; `none` drops the four in `PLANNING_CHOICE_STAGES`), `with_improve` rule `item` (each step's `document`) and rule `last-item` (`reflect-and-revise`) |
| Send-back and add-work | `shiploop_stage_spec.SEND_BACK_TO` (inner stages go back to `step-plan`), `OUTER_SEND_BACK_TO`, `with_outcome` |
| The step commit after `document` | `shiploop_stage_spec.ITEM_COMMIT_STAGES`, `shiploop_navigator.step_commit_message` |
| Packet, callback and gates | `shiploop_navigator.emit` (prints the packet), `dispatch` (runs the callback), `_evaluate` (the gates) |
| Fields cut from a packet | `shiploop_fields.path`, `shiploop_navigator.write_field_files` |
| Primary-requirement coverage at plan | `shiploop_primary.check_queue` |
| Proof order at step-plan (a Proof needing an unwritten test or a later step's file) | `shiploop_item_scope.proof_order_refusal` |
| Intake's key-question ledger (shape only, when present) | `shiploop_navigator._check_intake_questions` |
| Hooks and the trace | `shiploop_keepalive`, `shiploop_trace` |
| The knowledge home | `shiploop_knowledge_home.HOME` |

`test/shiploop-improve-schedule.test.py` (`DocsMatchTheStageTableTests`) fails when the map, the README or the Improve
schedule list a stage the table does not, or when a symbol in this table no longer exists.

## Run it

Resolve the installed or checkout-local `scripts/shiploop` path as `CLI`, and
use absolute repository and run-directory paths.

Before any stage duty, choose exactly one entry route: `workspace start` for
new work (it makes an empty starting directory a Git repository), direct `init`
only for an in-place or non-Git run the user explicitly asked for (naming the
current directory is not that), or `next` for an existing run. For an existing
run, verify the printed original goal and repository identity before acting. Do
not replace a missing or relocated run with a new one.

A later feature is a different request: preserve the earlier run, select a fresh
external workspace root (omit `--workspace-root` to get a new default one; an
empty `--run-dir` for direct mode), and initialize
with the new prompt verbatim against the existing product repo. Changed
prompt/repository re-entry is refused, while
matching retries do not reopen completed work. Every packet links the project
`SHIPLOOP.md` index and [cross-run knowledge policy](project-knowledge.md).
Reuse revalidated environment facts and decisions in discovery/planning, not
the old prompt, queue or action state. Maintain lasting knowledge in repository
documents at document/reflect-and-revise/handoff. Shared knowledge is context, not
a second source of traversal state.

```sh
python3 "$CLI" workspace start --repo="$REPO" --prompt='requested outcome'
# Or read the request verbatim from a UTF-8 file (`-` for stdin) to avoid shell argument-length caps:
python3 "$CLI" workspace start --repo="$REPO" --prompt-file=/path/to/spec.md
# Direct entry, only for an in-place or non-Git run the user explicitly asked for; no automatic workspace-return
# protection. In an empty folder that is not a Git repository init refuses, names workspace start and says how to
# override when the user did ask:
python3 "$CLI" init --repo="$REPO" --run-dir="$RUN_DIR" --prompt='requested outcome'
# Same `--prompt-file` option applies on `init`:
python3 "$CLI" init --repo="$REPO" --run-dir="$RUN_DIR" --prompt-file=/path/to/spec.md
# Optional explicit selected actual Improve card for a new run:
python3 "$CLI" init --repo="$REPO" --run-dir="$RUN_DIR" --improve-skill="$IMPROVE_SKILL" --prompt='requested outcome'
# Opt a new run in to direct native agents (hybrid reviews + read-only fan-out) or legacy Ask-Agent delegation:
python3 "$CLI" workspace start --repo="$REPO" --delegation=agents --prompt='requested outcome'
python3 "$CLI" workspace start --repo="$REPO" --delegation=ask-agent --prompt='requested outcome'
# Change an existing run's delegation for its future assignments:
python3 "$CLI" delegation --run-dir="$RUN_DIR" --set=inline
python3 "$CLI" next --run-dir="$RUN_DIR"
python3 "$CLI" complete --run-dir="$RUN_DIR" --action="$ACTION"   # reads $RUN_DIR/inbox/$ACTION.md; --result takes only that path
```

`workspace start` and direct `init` return an `intake` producer packet for a
new run. `next` rereads the saved effective owner after a context reset; it does
not select or persist a successor. At an Improve checkpoint a producer `done`
records the result then parks the parent at `active_improve`; it does not advance
directly. Any other producer `done` advances to the next producer. At the transition ShipLoop
binds the recorded card, writes the child's opening, freezes its contract and starts the child, so
the Improve stage's packet is two lines: run the improve skill on the handoff, then
`complete --action=<improve id>`. When a skill was not selected at initialization, `init` records
the card installed beside ShipLoop and binds that card itself; only when it no longer resolves does the
Improve packet supply the exact `improve-bind --action <improve id> --skill-card ...` command with
that path (where no installed card validates, it prints a marked blank and where ShipLoop looked;
a `--planning-review none` run is refused
without `--improve-skill`: it has no planning child to bind the card before its first `implement`
step's child). Follow that command and
the selected card's bound runtime rather than guessing an adapter. Only an
accepted matching `complete --action=<improve id>` (it takes `--notes`, `--final-result` and
`--no-commit`, no `--result`) imports the child and releases the next graph edge. It refuses a
review that repeats another Improve stage's review of this run. Every improve-* command names the
Improve stage's id; one given the reviewed action's id is refused.
An explicit relative `--improve-skill` locator is made absolute at initialization,
so a later shell cwd cannot change which card the checkpoint selects.

Every run records its execution `delegation`. `workspace start` and direct
`init` record `inline` for a new run unless `--delegation=agents` or
`--delegation=ask-agent` is passed.
Under `inline`, this conversation executes every producer and the whole Improve
invocation itself, and `implement` runs each step directly. Under `agents`,
every producer stage still runs inline (with optional F17 read-only fan-out in
`discovery`, `research`, and `product-acceptance`), while Improve reviews run
in one direct coding-capable native worker from `CHILD/worker-brief.md`
(hybrid: forked for planning/outer reviews where supported, fresh for `document`
and `reflect-and-revise` code reviews), with a 2-line emit-time host hint from
`references/host-bindings.json`. Under the legacy opt-in
`ask-agent` route, INNER producers and Improve prefer native fresh workers, and `implement` is
issued once per step, built by one fresh worker in the shared checkout.
A saved run without the setting is refused with an error naming the
missing `delegation` key. Retrying `init` or `workspace start` cannot change the setting. Use the
`delegation` command instead. It applies from the next issued action: the action pending when you switch, including its Improve checkpoint, keeps the route it was issued with
(the packet prints a `Delegation change:` line), and is refused only on a halted
or done run. Setting the recorded value is a no-op. The
setting selects packet text; no script verifies who executed an assignment, and
the Improve stage's `complete` imports a child the same way on both routes.

Backchain stage packets print the planning guide and the record-only graph check. A saved run that
still records the retired `backchain_passes` option (Backchain, and every Backchain child it chose, was
retired on 2026-11-16) is refused with the fresh-run hint.

Every run also records its `planning_review` option (`stage` or `none`; `stage` unless
`--planning-review` says otherwise), which selects the planning results that start an
Improve stage: `stage` is every planning result, as before, and no packet changes with it;
`none` is no Improve stage after `spec`, `test-strategy`, `plan` or `step-plan` (`test-spec` has none in either mode),
so the Improve line of those packets says none starts and no reconcile route or plan-time
experiment locator is printed. The Improve stages after each step's `document` stage, `system-test-author`,
`release-plan` and the last `reflect-and-revise` start in both modes. No verb changes it mid-run, a retry of `init` or `workspace start` cannot change
it, and a saved run without it is refused with the fresh-run hint. See
[Planning review option](run-options.md#planning-review-option).

Every packet prints the shared
[reference handoff policy](project-knowledge.md#reference-handoffs-and-destinations).
Use its explicit package/repository/run/child roots for requirement and test
locators. Before invoking actual Improve, the host must retain relevant producer
and work-item references in the child's existing contract prose and review notes;
the parent packet alone does not populate that contract. Relevant planning
packets also select the [Backchain adaptation](backchain-planning.md#navigator-planning).

For the current ephemeral adapter, carry those constraints and locators into
frozen `context`, with the exact parent binding line in `context.request` and a
fresh `handoff` on each `done`. Save complete raw runtime responses at the
per-action `.shiploop-improve/<stage>-<last 8 characters of the reviewed action>/packet.json` path (the runtime writes it
through `--receipt`). An active receipt supplies the exact read-only `next_argv`; a complete
receipt survives temporary child state deletion and can be imported without
another review. Missing or stopped child receipts leave the parent incomplete.
The host never creates a replacement child to repair lost terminal output. A
known stopped receipt is different: once the blocker is resolved or the user
authorizes continuing, `improve-start --action <improve id> --restart-stopped` archives
it as `packet.stopped-<UTC timestamp>.json` (and `reviews/` as
`reviews.stopped-<same timestamp>`) and starts a new child with the same binding
line from ShipLoop's own opening, on both routes (the verb takes no opening); on the delegated route the parent first confirms the
recorded owner stopped. A pause keeps the child active and is never reported as `cancelled`.
See [the current runtime binding](../README.md#current-improve-and-until-loop-binding)
for the transition example and validation limits.

Two pointer lines follow the header (`ShipLoop navigator | stage | revision N`) of a producer
packet, whether printed or read from its file: `Lost context, or unsure? Run
<CLI> next --run-dir=<RUN> (it reprints this step).` and `Full packet: <RUN>/packets/<id>.md - ...`,
which says to open the packet file with a file tool before acting when output was truncated or
elided, or the closing line `=== end ShipLoop print ===` is missing. That line detects a cut tail;
it does not rule out a missing middle. ShipLoop prints the complete packet for every state,
without a length-based cutoff; a host may still cut its tool output. Stopped and done packets
also name their saved file. The owner notes a stage owes a row for precede stage guidance to keep their quoted content
early, with the duty to account for each in the result's `notes` (status-display.md#owner-notes). The pointer also explains
that the file's References block lists the other references (the run's `reference.md` and `context-index.md`
among them) and what each holds. The one legal callback for the current owner is the third line
after the header, labelled `Callback for this stage` and giving the reason to run it exactly as
printed (an Improve stage's packet labels it `Next command (` or
`2. When the improve skill has completed, run:`; once its card is bound it carries no pointer line):
`complete` for a producer,
`improve-bind` for an unbound child, or `complete --action=<improve id>` for the Improve stage
(its header reads `ShipLoop navigator | improve | revision N | the <stage> result`).
Paused, blocked, halted and done packets print no callback (they carry the `next` pointer and the owner rule). A producer result fills in
the packet's printed template, for example:

````markdown
```shiploop-state
{"outcome":"done","summary":"Current repository facts and scope are recorded.","evidence_refs":["/absolute/run/notes/A-INTAKE-001.md"]}
```
````

The packet's Current node and Action identify the assignment. Its Last accepted
transition is context and does not replace the current action.

## Recover one existing run

Active INNER packets begin with a context prefix selected by the run's
delegation. Paused, blocked, halted and completed packets do not carry it.

Under `delegation: inline`, the default for new runs, every INNER producer
packet, including the `step-plan` packet that opens each work item, begins
with **Continue in this context and execute the prompt.** Execute it in this
conversation without clearing, pausing for a clear or delegating (see
[context boundaries](#context-boundaries)). This
conversation is the only writer and alone submits ShipLoop callbacks. After an
unplanned reset or lost context, run the Recovery command and continue from the
reprinted packet. ShipLoop issues one `implement` packet per step of the
accepted step plan, in its order, in the execution checkout. Each complete packet and the step's
Improve hand-off, after its document stage, carry the same Step block (task,
criteria, Proof, dependencies, later steps) and end with the step's Until Loop;
ShipLoop runs the step's Proof, its step-plan `proof`, at done. On the inline route it uses
no Ask Agent, native worker or Plan Dispatcher; on both routes `step-plan` records
ordered `steps` rather than a dispatcher execution graph, and ShipLoop has no
implementation chain.

Under the opt-in `delegation: ask-agent` route, every active INNER producer
packet begins with
**Execute the prompt in a fresh context.**
This is the serial execution instruction for the producer only.
An `implement` worker builds the step packet's one step in the shared checkout: it makes
no commit, runs no callback, starts no later step and leaves no delegate writing.
Improve follows its own selected context and ownership policy.
For serial work where delegation is permitted,
save the recovery locators and prefer one native fresh worker at a time, without
inherited conversation. It needs the assignment's tools, the existing workspace
and a return route to the live parent. The parent supplies the current packet,
selected skill locators and necessary durable references, waits, verifies its
return and alone submits the ShipLoop callback. Keep one candidate writer and
collect or confirm an existing owner stopped before replacement. Apply the
boundary once per assignment; an already-fresh worker does not delegate again
because the packet repeats. When no fresh worker is usable, execute the
assignment in this conversation.

Active INNER Improve reviews never clear the invoking parent. Under
`delegation: inline` the Improve route file (named by the handoff) says **Keep the invoking parent alive and run
this Improve invocation inline.** The parent conversation runs the selected
Improve card's ShipLoop whole-skill subcall itself, in the exact Child
workspace. It does not hand the invocation to Ask Agent, a native worker or an
extra worktree and writes no `host-owner.md`. It runs the reviews and checks in
this conversation too and starts no reviewer, test-runner or executor agent
unless the user asked for independent review.
Its review iterations share this context. ShipLoop has already started the child, with the
binding line alone and first in frozen `context.request`; the runtime saves each raw start,
next and done response to the receipt. Only after the
complete receipt is saved, run the parent
return, `complete --action=<improve id>`, with no separate record: it
imports the reviews directory's own `review-<n>.md`/`checks.md` files. A later user decision applies from the next
review iteration and is recorded in the review notes and handoff; the frozen
launch context stays unchanged. Recover an existing child from its receipt's
exact `next_argv`; start another runtime only through the stopped-child restart
route. PRELUDE and
OUTER Improve handoffs carry the same runtime lines without the prefix.

Under `delegation: ask-agent`, the Improve route file instead says **Keep
the invoking parent alive and follow Improve's selected context ownership.** The
fresh-context boundary belongs to the whole Improve executor invocation, not its
invoking parent or individual review iterations. The parent retains collection,
verification and its exact continuation. A parent reset or manual handoff does
not satisfy that executor boundary. Recover the existing child and establish its
owner's stopped status before replacement. If required fresh execution is
unavailable, keep the action pending; same-context execution is allowed only when
the selected policy permits it and separate context was not explicitly required.
Both routes follow [Improve context ownership](improve-context.md).

Every navigator packet includes absolute CLI, repository, and run-directory
locators. It also prints `Recovery command:` followed by an exact shell-quoted
`next` command. Copy those locators and that command to host-owned durable
handoff material before transferring work or discarding context. The handoff is
a locator only: do not copy the current node, action ID, result path, status,
or an expected successor as another source of graph state.

A fresh host starts with the recorded recovery command, reads the reprinted
packet and only its relevant references, then performs that one current action.
The owner of the run submits the action-bound callback and consumes the packet
it returns. Under `delegation: ask-agent`, a delegated worker may do bounded
work under that packet, but does not initialize another ShipLoop run or advance
its parent's graph. The selected Improve owner follows its separately bound
Until Loop runtime.

### Context boundaries

ShipLoop never pauses a run for a context clear. A returned packet can instruct
the host agent to use an available native tool; it cannot execute a host command
by printing its name, and neither can a hook. `/clear` is a command only when the
user types it. In a
[live Claude Code ledger study](https://github.com/whichguy/skill-craft/blob/main/docs/shiploop-clear-ledger-experiments-2026-09-21.md),
packet text reset the context in 0/2 cases, while an external host clear did in
3/3 resets. On Grok 1.0.41, `/clear` followed by a prompt did not clear the
conversation when it came from tool output, a Stop hook's block reason
(headless or interactive) or a headless prompt: 0/4 (same study, Grok section).

A pause for a clear therefore stopped every work item until the user came back.
Instead, an inline run executes every INNER stage in the same conversation, and
the host's own compaction manages the context (Claude Code and Grok compact
automatically). The durable run state and self-contained packets make that
safe: after any compaction, reset or lost context, the Recovery command rewrites
the current packet file (`<run>/packets/<action>.md`; while an Improve stage is
current, the Improve stage's own file, `<improve id>-bind.md` before a card is bound and
`<improve id>.md` after) and reprints its head.

Under `delegation: ask-agent`, each INNER producer assignment takes a fresh
worker where one is usable. Claude documents both
[sequential subagents](https://code.claude.com/docs/en/sub-agents#chain-subagents)
and [fresh context without parent history for non-fork subagents](https://code.claude.com/docs/en/sub-agents#what-loads-at-startup).
Where the assignment permits delegation, use a non-fork worker, such as a fresh
general-purpose agent, through the live tool schema. Select an equivalent
no-history mode on another host only when its
actual schema supports it. Wait for collection before advancing the serial run.
This keeps the worker's intermediate history out of the parent; it does not
erase the parent's conversation or guarantee lower total tokens. An inherited
conversation fork does not satisfy the boundary. When no fresh worker is usable,
execute the assignment in this conversation.

Packets keep long request/context fields, prior evidence lists and producer
results compact. An excerpt identifies the exact field in `state.md`; read the
complete required context there before acting or forming an Improve contract.
Saved values remain complete. An excerpt is neither a revised requirement nor
a structured result to submit. Short context remains inline. V3 packets also
name the existing reference sections relevant to the current stage; recover
applicable convention/decision locators and revalidate them for this item.

After an interruption, run `next`, inspect durable evidence and actual effects,
and reconcile work that may already have happened before deciding what remains.
If the reprinted packet is paused or blocked, resolve its stated condition and
use its printed `resume` command once. A halted or done packet remains stopped.
Pause only when the user asks or a real blocker stops authorized work; the script
refuses a pause for context housekeeping.
If the CLI, repository, or run path is unavailable or relocated, recover the
same run and verify its task/repository identity first; otherwise leave the
delivery incomplete. Never use `init` as a replacement for missing state.

The script neither preserves this host handoff nor launches/resets a model or
host process. The host must retain an accessible locator and run directory.

Every packet also links [early access readiness](research-loop.md#early-access-readiness),
including paused/blocked recovery. The host probes a concrete dependency safely,
raises a needed user sign-in promptly, and retains its non-secret request and
recheck condition in the existing notes. Follow the returned resume/callback
route after the response; do not count the response itself as verified access
or completed stage work. This adds guidance, not an authentication executor or
another graph/state schema.

The semantic result contract is small:

| Field | Meaning |
| --- | --- |
| `outcome` | `done` or `blocked` (with `awaiting`: a person's decision, a person's action, or an outside service) at every stage; `send-back` from `test-spec` through `document` (to `step-plan`) and at `system-test` and `release-verify` (to the stage that wrote their plan); outer stages also allow `add-work` with new corrective work items (the four outcomes; `repeat` is retired: `next` reprints a stage's packet); `reconcile` is recorded only through the initial plan child's `improve-reconcile`. Planning results the run's `planning_review` reviews, every `implement` step and the last reflect-and-revise first wait for actual Improve; other results advance directly. The final disposition then determines the script-owned route. |
| `summary` | Concise statement of the current action’s real result. |
| `headline` | One line, for the user, saying what this step established; the [run narrative](status-display.md#run-narrative) lists it under Achieved, showing its first 100 characters (the result file keeps it whole). The template's placeholder is refused. Without it the narrative uses the summary's first sentence. |
| `evidence_refs` | Absolute paths of the files this stage wrote or of the check output it recorded, or other safe references to source, test, note, or external-operation evidence. A path may lead with `RUN/`, `KNOWLEDGE/`, `WORKTREE/` or `GUIDES/` (the packet's symbols): ShipLoop expands it before any check and stores the absolute path; another all-capital word and a slash is refused as an unknown root. An inner stage's Until Loop receipt is listed by ShipLoop when the result leaves it out. The template's placeholder is refused. |
| `work_items` | Ordered `{id,title,follows?,slice?,context?}` items at `plan` before execution (optional `slice`: `spine`, `enrich`, `prerequisite`, or `corrective`), at `reflect-and-revise` for future-only work, or required new IDs for an outer `add-work`. |
| `delivery_assessment` | Only for runs initialized with `--delivery-contract`: a full consumer-delivery contract/correction or bound observations, using the packet template. See [consumer delivery](consumer-delivery.md). |
| `notes` | On a `done` result of any stage that owes rows for the run owner's notes: one `{"note", "did", "detail"}` per owed note, `did` one of `applied`, `already`, `carried` (not at `reflect-and-revise` or `handoff`) and `declined`; an applied row at `plan` or `reflect-and-revise` also names its `item`. The packet's owner-notes block and template say which notes are owed. See [owner notes](status-display.md#owner-notes). |

Each term in these fields, the packets and the refusals has one meaning, defined in [the glossary](glossary.md),
which also lists the retired terms.

Stage results add their own fields where the stage needs them: `intake` may record its key-question ledger,
`question_categories` (each of K1-K12, applies or not with a reason) and `questions` (id, category, question, what it
changes, route, default, what it blocks); `spec` records
`primary`, the R-<n> that carry the request's primary outcomes, and `defaults`, each choice it made that the request
does not settle; each
`product-acceptance` `unverified` row names its `requirement` and `lower_layer_check`
([test loop](test-loop.md)); `test-strategy` records
`test_layers` (or `test_layers_na`) and `targets`, and `prepare` its `harness_runs`
([test layers](testing-and-documentation.md#test-layers)); `step-plan` records
`steps`, `paths`, `criteria` (each with its `confirm`), `test_commands` (or `test_commands_na`), `check_na`,
`expectations` and each step's `skills`; `validate-existing`'s `send-back` records
`failed_expectations`; `test` may record `red_na` and `retired_tests`; and a done
`reflect-and-revise` records its `skill` decision (see [the skill guide](inner-loop.md#the-inner-loop)).
`test` and `document` are recorded as not applicable, with a history row and a
result file, only on the script's proof; `validate-existing` is recorded done by
script when every expectation check matches.

`blocked` retains unfinished work; after the condition is resolved, `resume` returns the same node. It is not a
successful advance, and only a `done` starts an Improve review. Within the actual Improve child, normal review
iterations continue internally. Each converged campaign submits one successful `done`.
Each new run begins with `W1`, titled from the original goal. A `plan` result
can replace the pending plan with ordered
work items, while completed work-item records remain durable history; optional
`context` is host-written context, not script-inferred progress.

V3's plan template explicitly includes `work_items`. Return the complete ordered
queue when the plan has multiple implementation increments; a note alone does
not populate it. Omission remains compatible when the existing queue represents
the whole approved plan. The script visits queue order serially; the item's
`step-plan` revalidates its prerequisite evidence (the `from` of its executed criteria or
expectations cites the open plan assumptions it consumes) rather than selecting among dependency-ready
alternatives. Keep independent branches and file/resource
conflicts distinct from causal dependencies in the linked plan notes.

At `reflect-and-revise`, omitting `work_items` preserves every future item. Supplying
it replaces the **entire future queue** after the current item; it does not append.
Read the full `state.md` field `work_items`, including pending contexts that the
packet's short queue summary omits. Include all still-required future work and
exclude current/completed items. An empty array removes all future work. Explain
removals, merges or approved supersession in the plan note; independent required
work cannot disappear just because no other item consumes it. A done `plan`, and a
`reflect-and-revise` that supplies `work_items`, must leave every primary requirement (spec
`primary`) in some item's `follows` (an R-<n> or AD-<n> with an entry in the living spec or
architecture); ShipLoop refuses a queue that does not, and its refusal names the exit. During Improve,
`active_improve.seed_result.work_items` holds proposed changes, while `work_items`
still holds the accepted queue. Reconcile both against scope before revising the
producer's final result. Beyond the primary-requirement rule above these are guidance and existing
replacement semantics, not machine verification of semantic coverage or dependency readiness.

Results cannot set a successor, INNER stage, Improve phase, review count, or
another item's action. The one accepted action determines the next effective
cursor. A malformed duplicate owner or a stale/conflicting callback is rejected
without selecting another item.

## Progress reporting

```mermaid
flowchart LR
  S[Saved Markdown state] --> P[Derived progress snapshot]
  P --> U[Owner reports progress]
  U --> A[Owner continues active assignment]
  A --> R[Accepted result]
  R --> S
```

Every packet, including paused, blocked, halted and done packets, includes a
read-only snapshot derived from the existing effective cursor, accepted history
and current work queue. It shows phase/run status, owner/current assignment,
recorded completed and pending stages for the current phase or item, completed
item counts/labels and queued items. A stage recorded not applicable, or done by
script, is recorded like any other.
Only accepted `done` completes a stage; `blocked` does not. These
records are host declarations, not independent evidence of tests or external
effects. Workspace return/merge/push status still comes from the separate return
plan and receipt, not graph position.

The snapshot bounds item labels to three completed and three queued items with
omitted counts, short titles and a short blocking reason. Read `state.md` for
the full queue/history and actual evidence for execution claims. Before
`plan` and its child complete, the queue is provisional.

Every packet but an Improve packet also carries one script-rendered progress
block: at milestones the [run narrative](status-display.md#run-narrative), whose
first line says whether the owner pastes it to the user as written or the host's
hook already showed it; otherwise one status line, `Where: … · Next: … · Goal: …`
(the trailing goal names the run's own request, so a packet between milestones still
says what the run is for; the owner does not paste it). The
full [status block](status-display.md) (between `=== ShipLoop status ===` and
`=== end ShipLoop status ===`: where the run is, the phase and item maps, what
was just accepted, what comes next, the item's plan sentence and the completed
items) is in `status.md` and what `shiploop status` prints. The progress orients
the owner; the owner does not reprint it. Where the host supports one, a status
hook (see the status-display guide) shows the user the narrative or a two-line
summary. At start/recovery and after each callback the owner tells the user at
most one line, for example the stage just finished and the one starting, and
shows the full block unchanged only when the user asks for the full status. During long actions or waits, follow the host's update cadence with an actual observation, or the last
known status and next check.

Run to completion by default within the user's scope and existing authority.
Emit these reports as intermediate updates and immediately continue the active
packet's current owner without waiting for acknowledgement or asking whether to
continue. Do not end the turn merely because a milestone report was delivered.
Submit the exact callback and follow its returned packet, including a bound
Improve child; a producer's `done` or a child's completion does not finish the
whole run. Stop at run completion, an explicit user stop/pause, or a real blocker
that prevents further authorized work. Resolve recoverable conditions within
scope through the printed resume route; ask only for actually missing decisions,
authority, or access. Paused, blocked, halted and done packets retain their
existing boundaries. Reporting itself neither advances nor pauses the graph,
and the script cannot keep a host process alive or force another tool call; the
optional [keepalive hooks and driver](keepalive.md) do that from the host side.

For example, after W1's accepted reflect-and-revise and W2's accepted `test`
result, the next packet assigns W2 `document` (when W2's diff touches a code or
test path). A synthetic user update could
say: “Recorded done: W1 and W2 through its tests. Current: W2 documentation is
assigned. Pending: W2 verification, reflect-and-revise and the outer stages. No
blocker is recorded.” Add “The focused tests are running” only when the host has actually
started and observed that test process. A blocked packet instead reports the
condition and requires resume; a halted packet has unfinished work and no
runnable assignment.

Improve remains one host-owned campaign. Report observed findings, edits,
checks or review results within it as host-reported activity. Never infer its
internal phase, review count or convergence from the DAG. Likewise, do not infer
percent completion, elapsed execution or an ETA from a changing queue. Refresh
after acceptance; future stage labels are context, not additional prompts.

`report` uses the same escaped snapshot in its on-demand HTML output. Automatic
`report.html` persistence remains limited to done/halted runs. Every saved
transition also rewrites `status.md`, the derived copy of the status block, in
the same transaction as `state.md`; `status` prints the block read-only. Neither
adds a timer, state field or traversal rule.

## One shared INNER graph and per-item records

The flat SDLC path from `step-plan` through `reflect-and-revise` is one shared INNER
graph, not a graph copy per work item. Root owns the run's global `status`,
`status_reason`, ordered queue, and `work_index`. While an item is active, root
is parked at `stage: inner-loop` with `action: null`; the active item's entry in
`inner_loops` exclusively owns the effective stage and action. Outside INNER
work, root exclusively owns both stage and action.

```mermaid
flowchart LR
  R[Root: status, queue, work_index, inner-loop, action null] --> A[Active W2 record: stage and action]
  A --> P[One effective prompt and callback]
  R --> D[Completed W1 record: done and action null]
```

This compact state is illustrative rather than a complete persisted schema:

```json
{
  "navigator_protocol_version": 4,
  "version": 5,
  "execution_mode": "navigator",
  "status": "active",
  "stage": "inner-loop",
  "action": null,
  "work_index": 1,
  "work_items": [
    {"id": "W1", "title": "First approved change"},
    {"id": "W2", "title": "Second approved change"}
  ],
  "inner_loops": {
    "W1": {"stage": "done", "action": null},
    "W2": {
      "stage": "step-plan",
      "action": {"id": "W2-step-plan-1", "stage": "step-plan"}
    }
  }
}
```

No record exists for a future W3 until ShipLoop enters it. At an accepted W1
`reflect-and-revise`, one locked transaction marks W1 `done`/`null`, advances the
selection, and creates W2 at `step-plan`; if W1 is final, it instead restores
root ownership at `system-test-author`. W1 remains retained after W2 becomes active.
Calling `next` after a context reset reprints W2's same effective action rather
than advancing it. An identical accepted W1 replay after W2 selection is
non-mutating; a conflicting or unknown old callback fails without changing W2.

An accepted `blocked` result records the root blocker and a fresh pending action
for that item because its reported action is already accepted; no further
new completion is accepted until `resume`. An identical accepted replay remains
non-mutating. Pause/resume preserves the pending item action. Halt is terminal
at the root.

### Illustrative trace, not a recorded run

For a hypothetical request, “add an endpoint that returns the current account
balance,” `init` stores the request and sets the cursor to `intake`. The script
returns the `intake` prompt, which asks the host to establish scope, authority,
consumers, risks, and unknowns. The host might write a result whose outcome is
`done` and whose summary says that the target repository and unanswered account
authorization question were recorded. Only then does `done` move the cursor to
`discovery`; it does not accept a host-supplied `next_stage`. The prompt at
`discovery` then asks for current code, Git/worktree, instructions, consumers,
and local-skill facts. This is an example of the intended input → cursor →
prompt path, not evidence that any repository inspection occurred.

## SDLC responsibilities

Discovery and research use the [shared recursive-discovery policy](research-loop.md#recursive-discovery-and-experiments)
with its [navigator record and checkpoint binding](research-loop.md#navigator-execution-mode-adapter).
Product and outer Improve use it for consequential new environment findings.
Keep the eight-area evidence, reuse decisions, access/setup observations, and
remaining shared allowance in durable notes referenced by the generic result;
do not introduce new schemas or child-phase callbacks.

The prelude establishes repository facts, research, specification, independent
expected outcomes, local test strategy, and prerequisite-aware planning before
implementation. `plan` uses Backchain-style reverse reasoning from outcomes to
suppliers and verification. `step-plan` preserves those prerequisites and test
cases at the local work-item boundary.

The [environment lifecycle policy](environment-lifecycle.md) supplies the
preparation/promotion binding. Discovery maps existing and intended workspace,
runtime and data boundaries. Planning places required preparation producers
before feature consumers, and any necessary staged-candidate producer before
its system tests. Each producer traverses the existing INNER graph; there is
no new outer-before navigator node.

`RUN/reference.md#policies` links the policy and the canonical host-authored
`notes/environment-lifecycle.md`, and stage packets print the policy when their
stage guidance names it. The note is optional when irrelevant; it may reference adequate
existing repo documentation instead of copying it. Carry useful work-item
`context` and result `evidence_refs` too, but the canonical locator does not
depend on the last result retaining them. Inner work updates pending needs there;
system-test, outer Improve and release planning read it and reconcile actual
readiness with the remaining route. Script-enforced queue order is not proof
that the host included all prerequisites or actually prepared a remote target.

### Step commits

On the inline route ShipLoop commits each step once its `document` stage and
that stage's Improve review are accepted, as one commit of the step's code,
tests, docs and knowledge: `feat(<item>/<step>): <headline>` with the step's
summary and its Key learnings, Key decisions, Evidence and Related commits
sections, from the implement result's `learned`, `decisions`, `evidence_refs` and
`learned_from`, then a Knowledge home section from the document result's
`knowledge`. Each inline implement packet quotes the last two commits
that are not ShipLoop records (knowledge or leftover commits) as its look-back,
one line each: the subject and its Key learnings. After
a send-back the interrupted step names its own previous result, if it had one; a
done step is never redone (fix forward, [inner loop](inner-loop.md#send-back-back-to-the-step-plan)). A step
may add an acceptance line inside an existing R-<n> entry of `spec.md`, ending
`(<item>/<step>)`, which its commit carries; any other spec change is refused, at
implement's and document's complete and at the import of the step's review, and a
refusal at a complete opens that action's send-back even though the step's Until
Loop has completed.

**The commit stage** (design T §9 row 3, 2b-4). The step's commit is ShipLoop's
stage, the last of its iteration, and inside an iteration nothing else commits:
the review leaves its edits uncommitted and the knowledge home waits for it. It
runs in the call whose gates accepted the step's last stage (document's complete,
or its review's import), so it commits the tree those gates ran on, as one commit
on the iteration's base. It writes a pending record (the iteration, its parent and
the tree to commit) in `RUN/iterations/<item>.json` before it commits, and records
the commit (the row's `commit`, the `commits/<action>.txt` file) and drops `pending`
in the same journaled save as the state that advances past the step. A call that
stopped after Git committed, at any point before that save, is retried without a
second commit; a call that stopped part way through the save is completed by the
next run, with the state. A call that stopped after the save and before it recorded
the next step's base is repaired by the next call of any command but `status` and
`report`, which records the base from HEAD (inside an iteration only the commit
stage commits, so HEAD is the commit the entry would have recorded). A HEAD that
anything else moved inside the step is refused, with the way back
(`git reset --soft <base>`, which keeps the changes). When the commit cannot land,
the call is refused and nothing is saved: the step does not advance with its
change uncommitted, and the same callback, run again once the cause is fixed,
commits it. A step whose changes cannot be read (no base was captured) is not
committed, with a note, as the gates that need the base are skipped.

**Each step's reflection** (design T §9.1 2b-3, option C, owner 2026-10-28). There
is no knowledge stage: a step's `document` stage is its one place to reflect. With
the step built and tested, it records what the step showed in the knowledge home,
where the next steps' packets read it: a clarified requirement or the files that now
meet it (a marked line in `spec.md`), a decision implement did not record (an
`AD-<n>`), a command, harness or platform fact (`environment.md`). Its result's
`knowledge` names each of the three files with what changed in it or why nothing
did. New work the step showed goes where it belongs: a defect in the step's change
is fixed now, work the step plan lacks is a send-back, work a later step holds is
left to it, and work outside the item is an open item due at the item's
`reflect-and-revise`; every step's open items stay listed until then. The step's review
reads the knowledge edits with the code, tests and docs and corrects them in place.
A step whose change touches no code or test path records `document` as not
applicable: implement's and test's own write-backs stand, and `reflect-and-revise`
reconciles the knowledge home at the item's end. The skill decision stays once per
item, at `reflect-and-revise`.

The inner path makes post-code quality visible: the expectations are checked
before any change, each step is built, tested and documented and then reviewed
by one Improve stage before the next step starts, the tests are written from
the test spec and must fail on the step's base and pass on the candidate,
documentation follows observed behaviour, and each step's review traces every
changed entry point with justified fixes and rechecks. ShipLoop's step commits
after each step's review are
authorized Git work in the execution checkout; they do not assert a merge, push,
or deployment. `reflect-and-revise`
reviews broad scope, dependencies, future system-test requirements, and the
skill decision without pretending future work is complete.

Delivery planning names the intended consumer and distinguishes source updates,
versioned releases, promotion, and access changes by their actual effects and
authority. A local-only decision must match the user's scope; missing access
does not turn a required update into N/A. Improve challenges the original user
outcome rather than treating the generated spec as its own authority.

`system-test` is for actual authorized integration, end-to-end, runtime, or
system-boundary checks, distinct from merely planning them. `product-acceptance`
assesses the whole assembled product against the original outcome. `release-plan` establishes permission,
target, rollback, and checks; `release` may honestly be non-applicable;
`release-verify` examines the actual consumer/runtime boundary. `handoff`
reports source, test, integration, release, consumer status, and remaining
limits as facts.

`spec` also lists in `defaults` each acceptance line that states what the request does not and that a person who uses
or runs the product would notice: the `requirement` (R-<n>) that holds the line, the `question` the request leaves
open, the `default` as what that person sees or must do and what happens if they do not, one workable `alternative`
with what it changes for them, and `why` this one; `[]` when no line qualifies. The script refuses only a mechanical
fault: a missing list, an entry without its five texts, a template text left in, a requirement with no current entry
in the living spec. It cannot judge whether the list is complete or an entry true. ShipLoop shows the list to the
requester three times: the packet of the next stage, `test-strategy`, prints the rows and tells the host to name them
in its progress line; the done packet lists them and tells the host to say them in its last message; and the report
has them under "Decided for you", directly after the request. ShipLoop asks nothing, waits for nothing and never
blocks a stage for what an entry says. The rows are what the spec stage recorded. When a later stage rewrites a
requirement a row names (an owner's note or a step's send-back can lead to that), the done packet and the report mark
the row "changed after the spec stage"; a line added to the requirement is not a rewrite. ShipLoop has no route of its
own that reopens an accepted specification for a sentence sent during the run, so the displays name the way that always
holds: a new run on the delivered project. Beside the list, the done packet (with the instruction to tell the user) and
the report show every requirement a step plan of the run reported revising: each accepted `step-plan` result whose
summary begins `Revised R-<n>`, in order, superseded ones included. ShipLoop compares no text for it.

A done result of any producer stage also carries `notes` when the run's owner wrote notes it owes a row for
(status-display.md#owner-notes): one `{"note", "did", "detail"}` per note, `did` one of `applied`, `already`,
`carried` and `declined`, with `item` on an applied row at `plan` and `reflect-and-revise` naming a work item of the queue
the result leaves (at `reflect-and-revise` a pending one, never the current or a finished item). The notes are read once
per admission, before the loop receipt and every other gate, and a result that misses an owed row, adds one, or holds
a row of the wrong shape is refused with a first line that names the notes, their folder and the result file;
`reflect-and-revise` and `handoff` may not carry. The stored rows are shape-only, so a saved result reloads without the
note files. Where a note stands is read from the rows of every accepted done result in order (`open`, `carried`,
`settled`); the packet quotes what a stage owes, the done packet and the report's "Your notes" say what became of
each, with whether a named item was completed, is still queued or left the queue. ShipLoop checks that a row exists
and that an item it names is in the queue; it does not check that the work does what the row says.

`handoff` also lists in `follow_on` what the run leaves for a later run: one entry for each leftover, classified once
(`gap`, `decision`, `person`, `capability`, `extension`, `debt`, `note`), each citing a record the run holds in `source`.
The script refuses only a mechanical fault: a missing list, an entry without its five texts, a class outside the
vocabulary, a placeholder left in, a source that resolves to no record (an unverified row, an assumption, the
release-verify lessons, a stage's accepted result, or a commit Git finds), and a `gap` that names no request sentence.
A `gap` or a `decision` makes the script write `RUN/follow-on-request.md` and print, in the done packet and the report,
the command that starts a follow-on run from it. ShipLoop starts nothing, asks nothing and never blocks `done` for what
an entry says. A follow-on run is a new run on the delivered baseline, not a back edge: it inherits the living spec,
architecture and environment, and the lessons commit, as any later request does.

For an opt-in delivery-contract run, the existing ledger also carries typed
requirements and separate source/update/identity/behavior observations. The
script checks declared coverage at the relevant boundary, while the host
executes and judges checks. Pre-update checks can be refreshed during release
planning and its Improve review. A material post-plan candidate or target change that
needs replanning blocks for direction; no outcome jumps backward except a `send-back`: to the step plan from an
inner stage, or from `release-verify` to `release-plan` and from `system-test` to `system-test-author`.
An unchanged candidate with a completed update and blocked browser check resumes
verification without automatically re-uploading. See the [full contract and
recovery examples](consumer-delivery.md). No new stages or Improve counters apply.

| Owner | Duties |
| --- | --- |
| Script | Persist mode/cursor/action IDs, return the current prompt, validate the small result envelope, route `done`, `send-back` and `add-work`, and resume `blocked`. |
| Host agent | Inspect and interpret evidence; choose commands; plan and execute authorized work; write/refine tests; assess materiality, convergence, and applicability; record honest evidence. |
| User | Sets desired outcome, scope, permission, and overrides such as no commit or no release. |

### Agentic responsibilities inside existing stages

These are host-executed prompt duties within the existing graph. They add no
nodes, result fields, scripted evidence validators, or required subagents.

#### Project implementation conventions

Discover practices early, select them in planning, and revalidate the relevant
subset for each work item. These are ordinary host judgments within the existing
stages; no conventions schema, extra graph node or new Improve campaign applies.

- **Discovery/research:** identify product purpose and behavior to preserve,
  supported runtime/dependency versions, canonical code/test examples, relevant
  MCP/API contracts and reusable skills. Cite current sources and versions where
  material. Distinguish binding requirements from observed practice and proposals.
  Requirements come from current user/repository instructions and verified
  contracts; historical code and tool descriptions are not automatic authority.
- **Specification:** preserve applicable binding constraints, such as runtime
  compatibility and public interfaces, while defining the requested behavior.
  A discovered default does not become a new requirement merely by being noted.
- **Overall plan:** select applicable conventions, their scope/rationale, useful
  examples and verification commands. Retain one concise section in an appropriate
  existing project document or durable plan note. Include its locator in plan
  `evidence_refs` and applicable work-item `context`; keep context to a short
  locator/decision summary, not a copied manual. Preserve locators on queue edits.
- **Inner planning and implementation:** read that subset and check changed
  assumptions. If a locator is absent or inaccessible, recover it from accepted
  discovery/plan records and canonical sources. Use targeted discovery for stale
  or conflicting facts; block only an unresolved prerequisite for dependent work.
  Record justified departures, rationale and checks. Pass the relevant decisions
  and references to delegated workers; do not copy unsafe or obsolete precedent.
- **Existing Improve, documentation and reflect-and-revise:** challenge unjustified
  drift and stale conventions within the current campaign. Retain validated
  decisions and references for later items; keep proposals and task-specific
  exceptions distinct. Create a focused project document only when authorized
  reuse needs it and no existing home fits. Do not duplicate a general coding guide.

An MCP interface or skill often governs how the agent obtains evidence or does
work; it does not automatically prescribe product architecture, authorize an
external operation, or require adding a dependency. Select only relevant tools
and practices. A docs-only item should not invent runtime conventions.

For example, this repository's `skills/` source and release-output `plugins/`
layout means a prompt change belongs in the canonical skill plus a
`changes/<leaf>/` note; ordinary work items do not regenerate or commit
`plugins/` or catalogs. A work-item context can point to the layout rule and
selected commands. If a dependency change makes an older code example invalid, investigate
the affected API, record a justified exception and update the relevant checks;
do not repeat all discovery or blindly preserve the old pattern.

#### Implementation quality indicator

The planning and code-quality prompts (`plan`, `step-plan`, `implement`,
`test` and `document`) and each step's review carry
error-checking, opt-in diagnostic and concise code-contract duties. This is
prompt guidance for the current assignment, not a result field or a scripted
pass/fail gate.

Planning names relevant failure boundaries, expected handling, negative checks,
diagnostic actions/fields and code-contract locations. Implementation handles
those failures, adds the selected diagnostics and writes concise contracts
alongside code, including these criteria in any delegated task prompt.
Testing exercises meaningful error paths and observable diagnostics;
documentation and review check the contracts against the actual candidate.
Improve assesses these criteria within its own complete campaign; no new Improve
phase or DAG transition is introduced.

Reuse the project's logger and debug controls for **opt-in debug diagnostics**
before and after selected major actions (for example, external calls, writes,
batches or retries). Use bounded, redacted summaries of relevant IDs, counts,
decisions, state changes and timings, with operation/request correlation when
useful. Avoid whole-state dumps and expensive collection while debug is off.

At meaningful failure detection, **snapshot safe relevant context before cleanup
or mutation**; retain stable values rather than references to mutable state.
Include the operation/phase and expected versus observed conditions. Essential
failure context remains available with debug off. Keep messages concise and
appropriate to their audience; internal structured details can carry more context,
with a correlation ID connecting a public message to internal diagnostics when
needed. Redact sensitive fields and emitted exception details. Preserve the
original error type, cause and traceback for propagation, while redacting emitted
causes and stacks; logging or serialization failures must
not mask the original error. Record at the owning handling boundary, avoid
duplicate stacks on rethrow, and distinguish expected control-flow exceptions
from incidents. This guidance does not prescribe a logging framework.

When diagnostics change, select meaningful checks for debug on/off behavior,
pre-cleanup context surviving recovery, redaction, original cause preservation,
and diagnostic failure behavior. Reuse adequate tests and avoid mandatory
instrumentation on every function. For example, a failed reservation might retain
`requested=5, available=3, phase=reserved` even after recovery changes the live
phase to `rolled_back`; verbose tracing can be off while that safe failure context
remains available. This is an illustrative contract, not an implemented logger.

Error checking is proportional to changed boundaries: preserve actionable errors
and needed cleanup/recovery, without swallowing failures or adding speculative
defensive layers. Token-efficient documentation helps a fresh LLM or human
understand purpose, preconditions, outputs/errors, material side effects,
invariants, and rationale. Prefer clear names and concise colocated contracts
over narration or duplicate explanations. Reuse adequate checks/docs, preserve
material caveats and required API/user docs, and explain genuine non-applicability
in ordinary notes. This follows the existing
[code documentation guidance](testing-and-documentation.md#documentation).

For example, a work item that parses configuration should plan its invalid-input
behavior and a negative case, implement that behavior, and document the accepted
input and error contract near the parser. Verification runs the case and reviews
the contract. A docs-only correction need not invent a runtime guard. These are
illustrative expectations; the navigator records the host's completion judgment
and cannot prove that the host performed the checks or wrote good documentation.

| Responsibility | Stage | Expected evidence or decision |
| --- | --- | --- |
| Challenge acceptance and tests | `step-plan` and its Improve review (`stage` runs), `test-spec`, `test` | Resolve ambiguous meaning with positive and nearby negative examples; derive expected results from the specification. For important regressions where practical, show an adequate check rejects the known-bad behavior and passes the candidate. |
| Own delegated work | `step-plan`, `implement`, each step's review (ask-agent route) | If delegating, identify bounded task/file ownership, shared interfaces, inputs, outputs/checks and the integrating owner. The owner inspects actual contributions and checks their combined behavior before its one completion. |
| Diagnose persistent failure | `test`, all Improve campaigns | Distinguish product, test and environment explanations with a small observable experiment. Record the conclusion and why the next action follows; a repeated attempt alone is not progress. |
| Select relevant operational checks | `step-plan`, `document` (later checks as open items) | Identify changed authorization/data boundaries, dependencies, recovery or diagnostic needs. Choose proportional checks and retain genuinely missing prerequisites as incomplete. |
| Review the resulting candidate | Improve campaigns (each step's review) | Available independent review covers the final candidate. Material later edits invalidate affected evidence; integration rechecks shared interfaces and re-reviews changed scope. Whole-product obligations continue to `product-acceptance` and the release-plan Improve review. |
| Place validated learnings | `document`, `reflect-and-revise` (its skill decision), `product-acceptance` | Retain a run-specific lesson, add a repo-local regression/example, or propose a shared change with evidence and a target. Validate shared changes on triggering, failure and other representative cases before adoption within existing authority. |

For example, suppose two step contributions each pass their local tests, but
one emits milliseconds while its consumer interprets seconds. At the item's
review, the owner checks the shared specification and runs the combined path. The
observed unit mismatch prompts a scoped repair, review and affected rechecks;
only then is an honest completion submitted. This hypothetical trace explains
the duty, not a claim that the script detects units or runs these tests.

Negative controls are proportional: an existing failing regression can be enough.
Keep deliberately broken variants in isolated experiments, and never change
the expected behavior merely to make a test pass. A missing required external
check remains incomplete even when an investigation allowance expires.

Prerequisites apply at the stage that needs them. A missing release-only staging
credential stays an open release condition, with its owner and earliest gating
stage recorded; it does not block otherwise-ready authorized local work.

## Implementation constitution

Keep scope ahead of abstraction: solve the approved problem before introducing
a framework, generalized scheduler, or speculative extension. Use meaningful
test oracles tied to observable outcomes and choose checks in proportion to the
change and its risk. Treat materiality semantically, preserve unrelated work,
and stop for user direction when permission, scope, external effects, or an
irreversible decision is not already authorized.

Make acceptance and test expectations independently challengeable. Keep the
owning agent accountable for delegated results. Let observed failures change
the investigation. Refresh affected test and review evidence after material
changes, including integration. Promote lessons only as far as their evidence
and the user's authority support; preserve unvalidated proposals as proposals.

Carry error checking and concise, accurate code documentation from planning
through implementation and review. Token efficiency means removing redundancy,
not omitting a material contract or safety caveat.

## Limits

New workspace/direct entries record their selected actual Improve binding, the
34-producer catalog and `delegation: inline` unless they opt in to `ask-agent`.
The reviewed action is `active_improve` while a bound child is active, and the
sequence stage is `improve`; ShipLoop
does not duplicate the child's cursor or review counter. The `delegation`
command never re-owns a bound Improve child. A saved run the current code cannot load (navigator v1/v2/v3, the removed
managed and legacy modes, or a protocol 4 state with unexpected or missing keys) is
refused with an error naming the protocol, mode or keys; start a fresh run
directory for that request. A malformed/missing selected card or child evidence
keeps the parent incomplete; there is no embedded fallback campaign.

Navigator prompts and graph-walk tests can show that the script returns the
expected stage and transitions only after accepted result envelopes. They cannot
prove source behavior, test adequacy, Git effects, external target identity,
consumer impact, authorization, or release success. Use the graph dry-run for
cheap routing and prompt inspection; it is simulation only and never delivery
evidence.
