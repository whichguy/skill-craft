# Improve context ownership

Use this host-owned boundary for a bound navigator Improve
child using the ephemeral Until Loop runtime. At an Improve checkpoint, one
valid producer submission moves the run into the `improve` stage, a stage of its own with its own
action id, and ShipLoop binds the card, writes the opening and starts the child for the **whole
Improve invocation**. The child owns
its reviews, applicable experiments, and shared investigation allowance; do not
create a worker or a fresh context for each review iteration. The parent remains
ShipLoop's control channel and alone may run the Improve stage's verified `complete --action=<improve id>`
(it takes `--notes`, `--final-result` and `--no-commit`, no `--result`), with
no separate record to submit, after
the runtime has written its final receipt and every candidate writer has stopped. A parent
pause retains the child; an unfinished child route is not proof that its
executor stopped. A direct `/improve` call remains the normal standalone
entrypoint and needs no bound packet; this binding is only the automatic
internal handoff for an existing ShipLoop run.

Every model-facing command here names the Improve stage's id (`improve_id`, printed in its
packet): `complete`, `improve-bind`, `improve-start --restart-stopped`, `improve-commit`, `improve-pass` and
`improve-reconcile`. A command given the reviewed action's id is refused with "action '<id>' is not
this run's Improve stage". The child's files stay under the reviewed action
(`.shiploop-improve/<stage>-<last 8 characters of the reviewed action>/`, for example `implement-5e2f1a9b`, called `CHILD` in the handoff). The Improve packet is the file
`packets/<improve id>.md` (`packets/<improve id>-bind.md` before a card is bound); it holds two
lines, the improve skill call on the handoff and the `complete` callback, and the handoff file
(`handoff.md` beside the receipt) holds this review's facts, its focus and its exact commands; what is the same in
every review is in the Improve skill's `references/shiploop-route.md`, which the handoff names (`ROUTE`): a short core
with every rule a normal pass needs, which names the file for each case (ownership of the ask-agent route, recovery and
the stopped-child route, the `final_result` rules, the fixed review inputs) and when to open it. (Before 2026-10-11 the model
wrote the opening, ran `improve-start --opening` and finished with `improve-complete`.)

## Route by the run's delegation

The run-level `delegation` setting in `state.md` selects who executes the
invocation:

- `delegation: inline` is the default that `init` and `workspace start` record
  for new runs. The invoking parent conversation runs the whole
  invocation itself; follow the default route below.
- `delegation: agents` is the direct native-agents hybrid route, chosen by
  passing `--delegation agents` or switching with `delegation --set agents`.
  One native coding-capable review worker runs the bound Improve child directly
  from `CHILD/worker-brief.md` (forked for planning/outer reviews where
  supported, fresh for code and end-of-work reviews), without Ask Agent's
  workspace helpers or `host-owner.md`; follow
  [Direct review workers](#direct-review-workers-delegation-agents) below.
- `delegation: ask-agent` is the legacy opt-in route, chosen by passing
  `--delegation ask-agent` to `init` or `workspace start`, or by switching an
  existing run with `delegation --set ask-agent`. One fresh native worker runs the invocation through Ask Agent; follow the
  delegated route at the end of this guide.

The setting is run configuration, not an owner record. Change it for an
existing run only with
`python3 "$CLI" delegation --run-dir "$RUN_DIR" --set inline|agents|ask-agent`; a
retried `init` or `workspace start` cannot change it. The change applies from the next issued action: the action pending when you switch, including its Improve checkpoint, keeps the route it was issued with,
so a bound child keeps the route it started under; the CLI refuses it only on
halted or done runs. If a `host-owner.md` launch-intent,
native handle or other evidence shows that a child may already have been
delegated, recover it with the delegated recovery rules whatever the current
setting says. The workspace, context-first, completion and acceptance sections
apply to both routes.

## Default route: the parent runs Improve (`delegation: inline`)

The inline route's text, "Keep the invoking parent alive and run this Improve
invocation inline." and the runtime lines that follow it, is in the Improve skill's
`references/shiploop-route-recovery.md` (`Route: inline` in the handoff), and the route's core states
its rules for every pass; a handoff no longer prints it. The parent conversation runs the selected
Improve card's ShipLoop whole-skill subcall once, in the exact Child
workspace; its review iterations share this context. Do not hand the invocation
to Ask Agent, a native worker or an extra worktree, and write no `host-owner.md`.
Run its reviews and checks in this conversation too; start no reviewer,
test-runner or executor agent unless the user asked for independent review. Do
not clear, hand off or pause for a clear during the invocation. This
conversation is both executor and parent: the only candidate writer until the
runtime writes its final receipt, then the sole submitter of ShipLoop
callbacks. No script checks who executes; the Improve stage's `complete` imports this child
from its receipt and the reviews directory's `review-<n>.md`/`checks.md` files.

ShipLoop sets the child up at the transition into the Improve stage, so the model writes no
opening and starts no runtime. It writes `opening.md` itself from state (four sections: `## Current
context and desired improvements`, `## Scope`, `## Authority` and `## Environment`), then freezes
the child contract from it: the binding line alone and first in `context.request`, the workspace,
work, exit and repeat conditions, commit policy, exclusions, and `context.resources` locators for the
receipt, review evidence directory (where each pass writes `review-<n>.md` and `checks.md`), parent
`state.md`, and the exact parent return (`parent-return.md` beside the receipt), so the terminal
packet can locate the parent return after context loss. It writes that contract to `start.json`
beside the receipt and starts the runtime with `--receipt`, so a bound run already has an active
`packet.json` when the Improve packet is printed. Before the review, verify the process cwd and Git
root against the packet and follow the unchanged workspace and commit rules below. Never write the
contract or start the runtime yourself. An existing invocation keeps its frozen authority. The model
continues the child from the receipt: run the improve skill on the handoff the packet names, and
follow the receipt's `next_argv` and `done_argv`.

If ShipLoop could not start the child (the runtime refused the contract), the stage stays pending
and its packet says so; run `improve-start --action <improve id> --restart-stopped`. If the recorded
card no longer resolves, the packet prints `improve-bind --action <improve id> --skill-card ...`
instead; the transition then starts the child.

After each review pass, write `reviews/review-<n>.md` (front matter `classification`, `exit`,
`continuation`; the lines `Read:`, `Found:`, `Changed:`, `Checked:`, `Class:`; a `## Handoff` section) and
run `improve-pass --action <improve id>`. In this order it refuses until the improve skill's call is
recorded (where the hooks enforce it), refuses a review missing its form, refuses a non-trivial pass after
three passes that each changed 1-10 lines unless its review has the line `Later-stage defect: <stage>:
<what would fail there without this change>` (the reviewed stage or a later one; otherwise classify the
pass trivial, which ends the review), commits the pass's uncommitted
edits with `commit-message.md` (the `improve-commit` rules below; `--no-commit` carries a user's
instruction not to commit), writes `checks.md` itself when neither the tree nor the reviewed result changed
since the bind (keeping a `checks.md` the review wrote), refuses a `checks.md` older than the review's last
edit of the tree or of its result otherwise, then writes `report-<n>.json` and `pass-<n>.json` (with the
tree's and the result's fingerprints, `changed`, `result_changed`, `edited` and `lines`, the pass's size:
lines removed plus added in the tree and in the result, unknown when either is) and prints the runtime's
`done` for the pass (literal, with the report as standard input) and the stage's `complete`. It runs
neither. The reviewed result is `RUN/inbox/<action>-final-result.md` once written, else `RUN/inbox/<action>.md`,
which lies outside the tree. At import `complete` writes `RUN/improve/<reviewed action>/passes.md`: one row
per pass (stage, pass, label, tree changed, result changed, edited, lines, seconds, skill call recorded).
When the hooks enforce the call and the loop ended without one, `complete` refuses and names
`improve-start --restart-stopped`: a call after the loop ended would review nothing.

To commit a review iteration's changes on this route, write the message to
`commit-message.md` (beside the receipt) with a file-writing tool and
run the `improve-commit --action <improve id>` command; the same command and its message rules
are in `parent-return.md` beside the receipt, which the frozen contract names, so
a child that lost its packet still finds them. ShipLoop stages and commits exactly
the files this review changed and has not committed (work that was uncommitted
before the review is left alone); never write the message with a shell heredoc or
run `git commit` yourself. The message needs a `Key learnings:` line (`Key
learnings: none` when nothing was learned; a review that changed no file makes no
commit and is not asked for one); `Learned-from: <commit id> <what it
contributed>` lines are optional and checked; `--remote-change` with a `Remote
change:` line records a change to a remote system as a commit with no files. A
commit that changes code, not only tests, at the end-of-work review also needs a
`Regression test:` line: the test in the same commit that fails without the fix,
or `none: <why no test can show it>`. A
refusal's first line is the fix and the command to run next.

ShipLoop starts the runtime once, before any review work, with
`--receipt` set to the per-action receipt path and its state in
the run directory's `until-loop/`: the
runtime writes every start, next and done packet to the receipt itself, the
terminal one before it deletes its state, so the receipt survives a lost
context. Do not write or edit it. `improve-start` only restarts: it requires
`--restart-stopped`, takes no opening, and archives a stopped child, or one whose single unchanged
pass the change gate refused, before starting it again; it refuses while the receipt shows the
review still running. Recover a started child from its receipt instead. Only after the runtime
has written its final receipt,
run the packet's callback (`complete --action=<improve id>`, with no separate record: it imports the reviews
directory's own `review-<n>.md`/`checks.md`). It refuses a `review-<n>.md` of three or more
sentences when all but one of them repeat a review of another Improve stage of this run: run
the improve skill on this result and write what this review checked and found. Runtime completion alone never advances the action, and no ShipLoop
callback runs earlier. For the selected initial Plan Improve child (a `planning_review: stage`
run; a `none` run has no Plan Improve child and no such route), the
parent-only `improve-reconcile` route applies once the runtime has returned its
stopped packet in this conversation and no candidate write is in progress.

A later user decision in this conversation applies from the next review
iteration. Record its source, receipt and effect, and any already-performed
action, in the existing review notes and replacement handoff; keep the frozen
launch context unchanged and continue the same runtime. A decision arriving
after completion cannot retroactively change the saved receipt.

After interruption or lost context, run the Recovery command and read the
reprinted child receipt locator. For an active child use the saved receipt's
exact `next_argv` once; for a complete child validate and import without
rerunning Improve. Start another runtime for this action only through the
stopped-child restart route below. Missing
active-child ephemeral state, a lost final receipt, or a start that may have
run before its receipt was saved is incomplete, never success or permission to
start over. Recover in one conversation at a time; if an earlier conversation
may still be writing the candidate, confirm it stopped before continuing.

## One existing workspace and one writer

Use the exact **Child workspace** printed by the bound packet. Both routes
preserve ShipLoop's existing candidate identity; the delegated route also
isolates conversation context. Do not create, rebase, remove or switch to
another worktree, or rewrite receipt paths to make evidence from another
checkout appear local.

The executor, which is the parent on the default route and the worker on the
delegated route, has exclusive write ownership of the scoped candidate, child
runtime, packet receipt and review evidence until it and any delegates finish.
Every other writer must stop competing writes, including check/build commands
that generate files in that workspace. Continue only unrelated work that cannot
change the child's inputs. This is a scheduling rule, not a process sandbox or a
script-enforced lock over the executor's lifetime.

On the delegated route, use native launch cwd only if exposed. Otherwise, and
always on the default route, require the Child workspace as the operation
directory on **every** shell call, and absolute paths for file tools. Before
task work, verify actual process cwd and Git root against the packet; report a
mismatch instead of operating in the inherited parent cwd.
For a genuinely new child, after the meaningful checks required by its scope,
commit authorized scoped changed files, including tests, documentation,
configuration and skills when in scope. Never commit
runtime evidence or inherited unrelated staged work, and do not create an empty
commit unless an explicit audit-every-iteration rule authorizes it. An explicit
user- or repository-authorized no-commit instruction overrides this default.
An already frozen child contract keeps its recorded authority on recovery.
Record the exact scoped contribution SHA in the handoff, or the authorized
no-commit/no-change reason. The parent validates that handoff and performs the
existing guarded workspace return; a delegated worker does not execute a
callback or return itself.

## Prepare the context-first assignment

ShipLoop writes the opening **Current context and desired improvements** section
itself, from state (`improve_opening_text`): the reviewed stage and work item, the
result's headline and summary, the files the item changed, and the locators for
the whole handoff, the accepted result and the knowledge files. The navigator
cannot synthesize facts from the parent's conversation, so the model adds
context the opening lacks through the review itself: material user corrections,
repository conventions and design decisions with their rationale, observed
failures/checks with revision or content identity, and worktree-specific pitfalls
or inherited work to preserve, recorded in the review notes and the replacement
handoff. Distinguish facts, hypotheses and suggested next work. Retain material
unresolved findings and failed attempts; they can be more useful than successful
lessons. If context is unavailable on recovery, name that gap instead of
inventing it. On the delegated route, put the opening ShipLoop wrote (read
`opening.md` beside the receipt) first in the native worker prompt, before the
skill invocation, route markers and orchestration details.

ShipLoop's opening has the four sections `## Current context and desired
improvements`, `## Scope`, `## Authority` and `## Environment`. On the delegated
route the parent composes the worker prompt in this order, putting that opening
first:

```markdown
## Current context and desired improvements
<The intended outcome, present candidate state, and the parent's assessment of
what would improve it and why. Name the relevant repository/worktree.>

### Current learnings
- Facts/corrections: <observations and supporting locators>
- Decisions: <accepted choices, approval/decline implications and their reasons>
- Hypotheses: <unverified concerns to investigate, not assumed defects>
- Execution pitfalls: <relevant failed attempts, tool or worktree constraints>

## Execute Improve
Run /improve using <selected absolute Improve SKILL.md>.

## Workspace, authority, and return
<All four literal route/owner markers; exact candidate/root/base/HEAD/scope and
inherited state; selected card/runtime identities; actual stage checks; scoped
approvals, declines and pending decisions with sources and conditions; input and
output locators; receipt/evidence/owner outputs; and parent-only continuation
and cleanup.>
```

That whole template is the delegated worker prompt. On the default route there
is no worker prompt: ShipLoop freezes the opening in the child contract, the
parent runs `/improve` with the selected card itself, and the workspace,
authority and return facts are in `context.authority` and `context.resources`;
the route/owner markers and owner outputs do not apply.

Omit empty learning categories, or state when none are known. Preserve essential
meaning inline with locators for supporting detail; there is no word, bullet or
size quota. Be concise by removing repetition, not consequential context. The opening
is orientation, not a second authority contract or an exhaustive review checklist.
Improve may reject a suggestion, investigate beyond the supplied hypotheses,
choose a better approach and make substantial warranted changes. Derive edit
scope from the actual task and explicit boundaries; do not invent a narrower
allowlist merely from the currently changed files. Explicit candidate exclusions
and an already frozen scope remain binding.

Retain this opening once near the start of the child's existing
`context.request`, alongside the canonical request and binding marker; the
marker stays on its own line, alone and first. Use the
existing handoff to retain, correct or retire learnings across iterations. For
planning this opening supplies the compact planning summary; keep full
packets and verbose logs behind their existing locators rather than copying
them into child context.

For the initial Plan Improve child (only a `planning_review: stage` run has one; `none` starts no
Improve stage at `spec`, `test-strategy`, `plan` or `step-plan`), retain the packet's experiment objective
and exit criteria, applicable original constraints, current source/action
locators, and decision consequences in that compact context. Keep essential
findings and rationale inline; locators cannot replace critical reasoning.
Identify valid producer evidence, unresolved outcomes, remaining allowance,
pending cleanup, and the exact terminal condition for the parent return.
These are existing contract and handoff contents, not a new result schema.

## Complete assignment and return

The current approval/decline decision record, which is Ask Agent's on the
delegated route, is carried in the child's `context.authority`, frozen by ShipLoop
at the transition; a decision made later goes through the review notes and the
handoff. Summarize its practical implications in the review without reducing a binding
decline to a review suggestion. Existing approvals remain usable under their
conditions; pending approval is not consent. Keep action/target boundaries and
parent-only ownership explicit.

The executor runs `/improve` using the selected absolute Improve card once and
follows that card and its bound runtime, saving each exact raw packet. At
return, preserve edits and all evidence in place. The return, which is the
worker's native return on the delegated route and the parent's own completion
evidence and handoff on the default route, includes:

- Improve's cumulative completion summary inline: key implemented changes and
  why they matter, what was learned or corrected across the run, actual
  validation and remaining work; distinguish actual checks from claims. For a
  successful terminal `complete` child, ShipLoop derives the outcome and key
  changes from the last one or two `review-<n>.md` files and `checks.md` and
  writes the summary itself; pass lessons for later steps as a plain-text file
  via `complete --notes`, and a revised step result only when the review
  changed a decision, via `--final-result`. An incomplete child returns a partial
  summary in its return and
  retained handoff/evidence, following the existing recovery route without
  claiming or submitting successful completion.
- Observed workspace, binding marker, exact latest packet receipt and reviews
  directory paths, final trivial self-pass review/check locators and any revised producer
  result. Include the unchanged parent return instruction as a locator for the
  parent to execute, not a worker action.
- Confirmation that candidate writes and delegates have stopped, no parent
  callback or workspace return was executed, and which paths changed.
- Canonical candidate/target and Git root, initial/final HEAD, scoped diff or
  changed-content locators, exact scoped contribution SHA or authorized
  no-commit/no-change reason,
  inherited dirty-state preservation, and next owner/retention action. Distinguish
  the bound candidate from the original caller; no helper delivery receipt exists
  for this in-place route.

Keep bulky review logs in the named evidence files. A summary does not replace
the terminal JSON receipt, and two callbacks do not replace two real reviews.

## Parent acceptance and recovery

Only the parent may run the Improve stage's `complete`, and only after every candidate writer
has stopped and it verifies the candidate edits, current checks, and exact
successful terminal receipt against this action. On the delegated route, first
collect the actual native return and confirm the worker and its delegates
stopped. Check that newer user instructions and parent state still allow
acceptance. Missing, active, blocked or stopped evidence leaves the parent
incomplete; a paused parent still retains its child and an unfinished child
route does not prove its executor stopped. The only settlement exception is the
packet-issued `stopped` reconciliation route for the selected initial Plan
Improve child using the bundled ephemeral runtime; it still requires confirmed
owner evidence and the parent's `improve-reconcile`, never the Improve stage's `complete`.
On the default route that evidence is the stopped packet returned in this
conversation with no candidate write in progress. Resolve conflicting scope or
stale checks before acceptance; changes after convergence require fresh review
evidence, not an unchanged old receipt.
To continue after a stop that cannot be reconciled, once its blocker is resolved or the user authorizes continuing, confirm no candidate write is in progress, record the decision in the review notes and run `improve-start --action <improve id> --restart-stopped`: ShipLoop archives `packet.json` as `packet.stopped-<UTC timestamp>.json` and the sibling `reviews` directory as `reviews.stopped-<same timestamp>`, rewrites the opening from its own text, then starts a new child with the same binding line. The same verb restarts a child whose single unchanged pass the change gate refused. On the delegated route, confirm the recorded owner stopped first; the parent then runs the same `improve-start --restart-stopped` and dispatches a worker to continue the new child. Its `review-<n>.md` and `checks.md` files must be ones the new child writes, since ShipLoop imports those into `review_refs` and `check_refs` at completion. To pause instead, run the parent pause command and leave the child active; never report `cancelled` for a pause.
On the delegated route, append the actual acceptance outcome,
candidate/check/diff evidence, and any later caller-delivery outcome to
`host-owner.md`; retain earlier launch and stop events. This record is not
authorization to bypass the runtime's importer.

On success the edits are already in the bound candidate; there is no second
worker patch to merge. At final `handoff` in workspace mode, the parent performs
the packet's existing guarded workspace return before the Improve stage's `complete`.
For other stages it imports once using the exact parent callback, then follows
the returned packet. Do not report delivery to the caller just because Improve
or its worker finished: a failed return retains the candidate and is still
incomplete. Do not clean up the execution worktree when Improve completes.

Carry the accepted changes and learning synthesis into the parent-facing result
and subsequent relevant context. Reconcile the reported integration/deployment
state with the parent's actual return outcome; do not substitute receipt paths
for the substantive summary or report candidate completion as caller delivery.

Recover a default-route child as described in its section above. Recover a
delegated child, or any child that may already have been delegated, with the
delegated recovery rules below.

This host instruction does not add machine enforcement of agent identity,
collection, exclusive writers or semantic review quality. The existing importer
continues to validate binding, workspace and receipt structure. A durable Until
Loop runtime is not supported and is refused at bind and import.

## Direct review workers (`delegation: agents`)

This route runs the bound Improve child in one coding-capable native subagent
directly from `CHILD/worker-brief.md`, without `improve-agent`, Ask Agent's
workspace helpers, or `host-owner.md`:

- **Hybrid context selection:** Planning and outer reviews (`spec`,
  `test-strategy`, `plan`, `step-plan`, `system-test-author`, `release-plan`)
  use a **forked** native subagent inheriting parent conversation history where
  the host supports native fork (Cursor IDE `resume="self"`, Claude Code
  `subagent_type="fork"`, Codex `fork_turns="all"`), avoiding re-reads of
  unchanged files already in inherited context, and fall back cleanly to
  a **fresh** worker with a 2-line Conversation context note when native fork
  is absent (Grok Build) or after a cold crash recovery. Code and end-of-work
  reviews (`document` step review and final `reflect-and-revise`) always run in a
  strictly **fresh** coding-capable worker with no inherited conversation
  history (Codex passes `fork_turns="none"`) and read independently from disk.
- **Optional read-only failure diagnosis (`implement`, `test`):** Routine
  builds, clean lint passes, and obvious failures stay inline. Only when a lint
  or test failure is ambiguous or noisy and prior conversation decisions matter
  may the parent fork ONE strictly read-only native investigator inheriting
  session model, effort, tools, and permissions (prefer blocking/foreground; if
  async, one observation wait of at least 120 s with same-handle retry on timeout
  or non-terminal wake-up until the terminal result arrives; no second worktree
  or cloud VM). Give it the recorded failure output and relevant diff; ask for
  the likely cause, exact `path:line` evidence, and one check that could
  disprove it. If the host cannot inherit conversation, investigate inline. The
  parent verifies the native return (never from files alone), applies any fix
  itself, and alone submits `complete`.
- **Single-hop dispatch:** ShipLoop writes `CHILD/worker-brief.md` beside
  `CHILD/handoff.md` and `CHILD/packet.json`, and prints a 2-line emit-time
  host hint from `references/host-bindings.json` (live tool schema wins). The
  parent launches one blocking/foreground worker where supported (or
  `spawn_agent` + `wait_agent(timeout_ms=120000)` on Codex), inheriting full
  model, effort, tools, and permissions, with no second worktree or cloud VM.
  Prefer blocking/foreground; if async, one observation wait of at least 120 s;
  on timeout or non-terminal wake-up wait again on the same handle until the
  terminal result arrives; never launch a second concurrent writer while the
  first is alive.
- **Leaf-worker contract:** The worker verifies canonical `pwd` and Git root
  against `WORKTREE`, invokes the selected `improve/SKILL.md` FIRST (before
  running any `improve-pass`) with `ShipLoop Improve: <CHILD/handoff.md>`,
  drives `CHILD/packet.json`'s `next_argv` until terminal `complete`
  (`improve-pass` and `improve-commit` as printed; classify substantive file
  edits as `non-trivial`; no commits during a `document` step review), spawns
  no subagents, and never runs `shiploop complete` or workspace return.
- **Verification, fallback and recovery:** After collecting the worker's actual
  native return (never from files alone), the parent reviews returned
  findings/changes/checks, confirms `CHILD/packet.json` is `complete` and the
  worker finished writing, and runs the packet's
  `complete --action=<improve id> --review-mode=<fork|fresh>` (Claude Code's
  `PostToolUse(Skill)` gate stays enforced because subagent `Skill` calls
  record under the parent's `session_id` with `agent_id`). Collection and
  semantic review quality remain prompt-followed, not machine-enforced. Replace
  that mode with `--review-mode=fresh` when a fork stage had to launch a fresh
  worker, or `--review-mode=inline-fallback` when no native subagent tool is
  available and the review ran inline. On crash recovery, `next` reprints the
  packet and refreshes `CHILD/worker-brief.md`; if `CHILD/packet.json` is already
  `complete`, verify and import without spawning another worker; if still
  `active`, launch one fresh worker to continue from `next_argv`.

## Opt-in delegated route: Ask Agent executor (`delegation: ask-agent`)

This route applies when the issued action uses recorded `ask-agent` delegation.
If a saved run has no recorded delegation, the navigator refuses to resume it.
Preserve that run and use `init` or `workspace start` with a fresh `--run-dir`
for new work. See [execution delegation](run-options.md#execution-delegation).

The route text begins "Keep the invoking
parent alive and follow Improve's selected context ownership." (the Improve skill's
`references/shiploop-route-ask-agent.md`, `Route: ask-agent`). One fresh native
worker owns the whole invocation. The worker retains useful within-loop context
while the parent receives a compact return and durable locators. This reduces
parent-context growth, not necessarily total tokens or latency.

For a new delegated invocation, run the host-selected `improve-agent` card for
this bound child, after ShipLoop has started it at the transition. That card resolves the host-selected Ask Agent card, requires
its declared `ask-agent/consumer-owned-workspace/v1` capability, selects
`workspace_route: consumer-owned` and `delivery_mode: in-place`, composes the
context-first assignment and the worker contract, and verifies the return. It
fails closed when the capability or a contract field is missing and never
substitutes Ask Agent's helper-managed extra worktree, which is not compatible
with this bound child. Do not guess a sibling checkout or use an older installed
wrapper. This section adds only what ShipLoop's bound child needs beyond that
card. This route is a Codex native pilot;
old helper-managed host results do not qualify this composition on Claude, Grok
or another host. Check actual capabilities and retain honest host-specific
evidence before making those claims.

### Select and retain the native owner

The `improve-agent` card owns the host capability check and the worker's
capabilities: one general-purpose worker with a regular coding agent's tools,
skills and the task's existing authorization, inheriting model settings unless
the user selected otherwise. A restricted reviewer that cannot apply fixes is
not an equivalent executor. If the host filters a needed capability, disclose
the specific gap and coordinate the authorized operation through the parent.
The parent-only ShipLoop control callbacks and workspace return below are
ownership boundaries, not a blanket prohibition on deployment or tool use.
The worker runs `/improve` inline and starts no reviewer, test-runner or
executor agent unless the user asked for independent review.

Prefer native background execution where supported, keeping the parent alive
to collect the return. A synchronous native fresh worker can isolate context
too; disclose that the parent cannot keep working during its call. If no usable
fresh route exists, disclose the limitation and use the existing same-context
Improve route only when separate context was not explicitly required. Otherwise
keep the action pending and report the missing capability. Do not shell-launch
models, invent an API, or silently use an inherited conversation. To make
same-context execution the normal route for later assignments, switch the run
to `delegation: inline`; the switch applies from the next issued action.

An existing bound parent packet or named source/evidence locator is an input:
verify that it exists and identifies the intended candidate and content before
relying on it, while keeping its essential meaning inline in the binding. The
printed **Child latest packet receipt** and reviews directory are
output destinations for a genuinely new child; they need not exist before start
and must not be fabricated. Before dispatch, derive `host-owner.md` beside the
expected `packet.json` location in the same action directory and retain its
exact absolute locator with the existing ShipLoop recovery command in host-owned
durable handoff material. Create an append-only launch-intent entry before
dispatch containing the exact binding marker, Child workspace, packet receipt,
timestamp, package identities and parent recovery command. Also record the
initial HEAD, candidate inventory, inherited staged/unstaged/untracked ownership
and allowed writes. That entry means *possibly launched*, not not-launched:
interruption between the native launch and recording its returned handle leaves
ownership unknown. On recovery, the saved child receipt is required input and is
read with its sibling `host-owner.md` before work resumes.

Append the returned native job/thread handle, any host-exposed delegate identity,
and later collection or stopped evidence without replacing earlier entries. The
absence of a returned handle is never proof that launch did not happen. Keep the
raw child receipt as exact runtime JSON; `host-owner.md` is a host coordination
record, not another runtime state machine, graph field, or success receipt.
Never change `state.md` to track the agent; its run-level `delegation` value is
run configuration, not an owner record. Announce the assignment and current
parent/child boundary.

### Supply the worker and forward decisions

Compose the assignment with the `improve-agent` card. For this bound child its
binding also carries the Child workspace's canonical Git root, the binding
marker, the exact frozen candidate/base and HEAD, scope and exclusions,
inherited staged/unstaged/untracked ownership, the selected absolute Ask Agent
and Improve cards with their runtime identities, the current producer result,
relevant work-item context and actual stage checks, explicit user/repository
authority including any no-commit override, the expected packet receipt and
reviews directory paths, the exact `host-owner.md` locator, the exact parent
return instruction, and the cleanup owner. Keep these facts inline with
supporting locators; read full values at an existing input locator before
writing the opening. Include the host-owner locator in the frozen child
`context.resources` as parent coordination data; the worker may inspect it for
recovery orientation but does not update it or use it as authority to select a
parent transition. The consumer-owned route does not call helper `prepare`,
`inspect`, `check-context` or `close` for this workspace, invent a helper
receipt, or perform a second patch/commit transfer; read-only package `identity`
remains available. Route selection belongs to the parent, not Improve.
The packet's ShipLoop callbacks and workspace-return commands are **parent-only**,
except `improve-commit`, which the worker uses to commit a review iteration (the
frozen contract says so and points at `parent-return.md` for the command).
Do not ask the worker to read the entire parent conversation or run another
ShipLoop instance. For a genuinely new child ShipLoop has already written the
opening, frozen the contract (binding line first in `context.request`, the
host-owner locator among its resources) and started the runtime at the
transition, as on the default route; the parent dispatches the worker after
that. The worker continues that child from the saved receipt's `next_argv` and
never writes the contract, starts the runtime or replaces the child. (A
hand-built contract lost its binding line in a live Codex run, so the Improve
stage's `complete` refused the review.)

When a relevant main-context decision changes, the parent appends its source,
action/target, conditions and forwarding status to `host-owner.md`, then forwards
the update through the native channel to the current worker. The worker honors
the latest applicable user instruction and records receipt, its effect and any
already-performed action in the existing review notes and replacement handoff.
The launch context stays immutable; do not rewrite it or restart the runtime to
carry a new approval or decline. On recovery, reconcile the launch authority with
these later source-bound decisions before dependent work resumes. If delivery or
an external outcome is unknown, resolve it before further dependent effects or
acceptance; a parent log entry alone does not prove the worker received it.
For a revocation, obtain worker acknowledgement before treating it as applied;
use native interruption if needed while receipt is unknown. Record a possibly
started operation as possibly performed and reconcile its actual outcome.
The owner record remains coordination evidence, never callback authority. A
decision arriving after completion cannot retroactively change the saved receipt.

### Worker execution and return

The worker runs `/improve` using the selected absolute Improve card once inside
its native context and follows that card and its bound runtime. It saves each
exact raw packet, must not recursively delegate the whole Improve invocation,
and starts no reviewer, test-runner or executor agent unless the user asked for
independent review. It returns the completion contents listed above without
executing a ShipLoop callback or workspace return; the parent collects that
native return before acceptance.

### Delegated recovery

After interruption, recover the parent with its saved `next` command, read the
reprinted child receipt locator, then derive and read its sibling `host-owner.md`
before assigning another writer. A launch-intent, partial record, missing returned
handle, or unknown collection outcome is *possibly launched* and blocks
replacement; it is never evidence that the original worker did not start. Use
the recorded host handle to collect the old worker or obtain host-specific proof
that it never launched or has stopped. Preserve every earlier handle and stop
evidence when appending that outcome. If it is still running, collect or confirm
it stopped; an unknown job status is not permission to spawn a replacement.
A missing owner record on recovery is also unknown ownership. Only a positively
known new binding in the continuing parent, with no prior dispatch, can acquire
its first owner. Do not label a recovered binding new because its files are absent.

Once sole ownership is established, recover the same parent with `next` and the
same child from its saved packet. For an active child use its exact `next_argv`;
for a complete child validate and import without rerunning Improve. Missing
active-child ephemeral state or a lost final receipt is incomplete, never success or
permission to start over. A resumed host may recover the same invocation in a
fresh worker only after the old owner is confirmed stopped or never launched. No
automatic return is promised after the parent session ends.
