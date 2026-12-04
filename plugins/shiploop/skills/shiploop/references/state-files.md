# Durable run files

This catalog describes the run directory of a navigator protocol 4 run.
It does not replace the repository's
[maintained product requirements](project-knowledge.md#maintained-product-requirements).
Everything below belongs to a run directory (for a workspace run,
`<workspace-root>/run`), not to the installed ShipLoop package. Markdown is the
authoritative state: each structured record has one `shiploop-state` JSON fence
inside its Markdown file, and there is no writable JSON mirror.

| File or directory | Authority / purpose |
|---|---|
| `state.md` | The navigator state: protocol version, execution mode, run ID, `case_id` (`C-<n>`), and revision, repository and original prompt, current stage/action/status, work queue and `work_index`, per-item `inner_loops`, accepted results and history, the selected Improve card, the active Improve child and imported Improve records, the run's `delegation`, the required run-level `lint` option (`fix`, `report` or `off`; a saved run without it is refused) and the required run-level `planning_review` option (`stage` or `none`; a saved run without it is refused). Protocol 4 adds `planning_reconciliations`; `revisions` counts how many times each work item went back to `step-plan` (at most 2). State version 5, the 8-stage inner loop, is the only supported `version`: a run saved by the 17-stage loop (version 4) is refused with a reason, never migrated. |
| `notes/` | Host-written run notes. ShipLoop creates the empty directory whenever it prints a packet, so a model never needs `mkdir`; the notes and the pass log stay the host's to write. Notes named in results' `evidence_refs` include the canonical `notes/environment-lifecycle.md`. `notes/<action>.md` is the optional pass log: the host creates it when a pass starts and appends what each pass checked and what is left. Every packet names this action's pass log with the same conditional rule (open it first after a reset if it exists; if it does not, nothing was logged) and the context index lists it under "In progress"; neither reads the file, so neither can say whether it exists. It is a recovery aid, never a completion gate and never evidence: ShipLoop's own test-run records are the evidence, and every inner stage keeps its iteration state in its Until Loop receipt. |
| `inbox/<action>.md` | Where the host writes the current action's result before running the printed callback. It is input, not accepted state. It stays after acceptance for two uses: replay (a repeated `complete` of the same action is compared with `accepted`) and the pending draft after a kill. It is refused as a planning dependency because it is mutable. `inbox/<action>-improve-notes.md` is the optional plain-text file an Improve child writes its lessons for later steps to; the Improve stage's `complete` reads it through `--notes`. |
| `results/<action>.md` | The accepted result for one action, written by the script in the same transaction as `state.md`, and the "Read first" copy a packet points at. `state.md` `accepted[<action>]` stays the authority. |
| `commits/<action>.txt` | The commit ShipLoop made for one accepted inline `implement` step (its ID alone); a revisit of that step names it. Absent when the step changed nothing; a commit Git refuses refuses the step's own commit stage instead of being left for later, and the same callback retries it once the cause is fixed ([Step commits](navigator.md#step-commits)). |
| `fields/<action>-<field>.md` | The whole text of a model-written field that a packet's required block prints cut (a field file): a step's task, Proof or criteria (`<step plan action>-S<n>-task`, `-proof`, `-criteria`), a work item's concern rows (`<plan action>-W<n>-concerns`) and the test layers (`<action>-test-layers`). ShipLoop accepts these fields at any length; the block prints them whole within its print budget and otherwise prints the part that fits and names this file. Derived from `state.md`: ShipLoop writes it before it prints the packet that names it. A spilled Proof file runs as it is. |
| `improve/<action>/` | The imported Improve review record, keyed by the reviewed action (the Improve stage has its own action id, but its files stay under the reviewed one): its `receipt.md` (ShipLoop's import record), the child's final receipt (`terminal.json`), the trivial-pass review files (two, or one for an unchanged first pass) and copied evidence. |
| `workspace.md`, `return-plan.md`, `return-receipt.md` | For workspace runs (in the workspace root): the original checkout, branch and baseline, the return plan whose dispositions `review-return` records, and the guarded return receipt that completion requires. |
| `report.html` | Derived report written for done and halted runs; not workflow state. For a worktree run it lists, read live from Git, the branches and worktrees the run left in the source repository with the command to remove each; ShipLoop never removes them itself. |
| `progress.html` | Self-contained live plan, chronological stage visits, recorded attempts, lifecycle assertions, source coverage and embedded evidence previews, published by a read-only observer when what it shows changes. No web server is needed (`view --serve` offers one). |
| `progress-version.js`, `progress-content.js`, `trace-content.js` | The scripts an open page loads, with a `<script>` tag, to update in place without reloading: the version of each page with the time of the observer's last good sample (rewritten at every sample; the display heartbeat), and the content of the progress page and of the trace page (each rewritten with its page). Written only by the observer; display files, not workflow state. See [live progress view](status-display.md#live-html-progress-view). |
| `progress-observations.jsonl` | Optional producer-owned display annotations bound to this run, with provenance, event/observation/logging times and evidence locators. Facts, derived summaries and authored interpretation remain distinct. Never workflow authority; the observer only reads it. See [producer observations](status-display.md#producer-observations). |
| `progress-observer.json`, `.progress.lock`, `.progress-stop`, `.progress-disabled` | Display process status, singleton lock, cooperative stop request and restart preference. None owns workflow state or proves the workflow is running. See [live progress view](status-display.md#live-html-progress-view). |
| `request.md` | Derived at every save from `state.md`'s request: the request verbatim, then the same text split into sentences `S1..Sn`, a display index a stage cites (`S<n>`); the verbatim text governs. A done intake whose summary leaves a sentence uncited is refused, naming each uncited `S<n>`: map it to the outcome, boundary, default or open question it carries (IN1). `follow-on-request.md` is the derived request a recommended follow-on run starts from: written at every save while the accepted handoff recommends one, removed once it does not, so a stale request never outlives its list (see [follow-on](navigator.md)). |
| `skill-calls.jsonl` | Append-only record of the Skill-tool calls a Claude Code session bound to this run made, written by the `skill-calls` hook, plus one gate line when the Improve stage's invocation was not enforceable here (on the host, or under `delegation: ask-agent`); both shapes are in [Skill calls](keepalive.md#skill-calls-claude-code-only). Evidence, not state: the Improve stage's `complete` reads it. See [Skill calls](keepalive.md#skill-calls-claude-code-only). |
| `status.md` | Derived copy of the user-facing [status block](status-display.md), rewritten by every saved transition in the same transaction as `state.md`; not workflow state. |
| `context-index.md`, `reference.md` | Derived at every save: the run's master index and the run-wide rules a packet names by section. Not workflow state; see [Run context index](#run-context-index) and [Run reference](#run-reference). |
| `scratch/` | The host's temporary files, in place of `/tmp`; ShipLoop creates the empty directory when it prints a packet. Never evidence. |
| `experiments/` | Isolated planning probes (`experiments/<exp-id>/decision.md` (`Stage: plan` or `Stage: step-plan`) plus saved command and raw output) and script-written `experiments/plan-iter-<n>.md` snapshots from `plan`'s, `step-plan`'s, and `reflect-and-revise`'s Until Loops. Listed dynamically in `context-index.md` under `## Planning basis` so execution stages inherit settled probe decisions without mutating `WORKTREE`. |
| `backchain/<action>/` | `shiploop backchain-check`'s records for a planning action: `candidate-<sha12>.json` (the graph checked, byte for byte) and `check-<sha12>.json` (the receipt), each written once per distinct candidate. |
| `run-baseline.txt`, `run-starting-knowledge.json` | The run's starting point, written once by `init` in a checkout: the starting HEAD, and the starting bytes of the spec, architecture, and environment files (`{"version": 2, "head": ..., "files": {<name>: <base64 or null>}}`; `version: 1` snapshots with spec + architecture remain readable). The diffs and case delta read the bytes, so an edit the owner made before `init` is not attributed to the run; a run with the HEAD alone has no spec diff (the packet says it is not computed). |
| `case-spec.md` | Script-derived Case `C-<n>` incremental spec comparing `run-starting-knowledge.json` against the working knowledge files: lists `Added Requirements (Implement)`, `Modified Requirements (Implement Delta Only)` with line diffs, `Retired Requirements`, `Architecture Decisions Delta` (including modified-decision line diffs), `Unchanged Master Requirements (Preserve & Regression-Check Only — Do Not Reimplement)`, and `Environment Delta`. |
| `.lock`, `transaction.md` | The run lock every command that changes the run holds (`flock`; the file is empty), and the write-ahead journal of one save. `transaction.md` exists only while a save's writes are being applied: a Markdown record (`shiploop-transaction`, version 1) of every file the save writes and deletes. The next command to take the lock rolls it forward and removes it, and the progress observer waits while it exists. Neither carries workflow state, and neither is ever edited: a journal that cannot be read blocks every command, and it is written atomically, so that follows only an edit or a disk fault. |
| `trace.jsonl` | The [run trace](status-display.md#run-trace): one JSON line per navigator command that loaded the run (not `lint`, `red-check` or `backchain-check`), packet it printed, keepalive stop decision and session end the host reported, appended as it happens without a lock; the fields of each line are listed there. Evidence, not state: nothing resumes from it, a failed append never fails a command, and it stops growing at 32 MB. `shiploop trace` reads it. |
| `packets/sent/<sha>.md` | Each distinct packet text as it was sent (and a printed head when only a head printed), named by the trace's `packet` lines; `packets/<action>.md` is rewritten in place by `next`. |
| `trace.html` | Self-contained page of the run trace, written by `shiploop trace --html` and rewritten by the progress observer when displayed evidence changes. The observer uses the same captured core state for progress and trace and reports trace publication separately; not workflow state. |
| `timeline.json` | Display stamps derived at every save, one JSON object with exactly two keys: `started` (when the run began) and `accepted` (when each action was first seen accepted, by action ID), both as UTC `YYYY-MM-DDTHH:MM:SSZ`. The trace, the pace line and the Run Review exporter read it. A missing or unreadable file is recreated at the next save and stamps every accepted action at that moment. Not workflow state. |
| `callback-attempts` | A counter of callbacks on the run: one decimal integer and a newline, raised by every `complete`, `check`, `improve-bind` or `improve-reconcile` call, accepted or refused. `hook-status` reads it as the middle part of its `progress` value to judge keepalive progress. Not workflow state. |
| `owner-notes/N<k>.md` | The [owner's notes](status-display.md#owner-notes), each written once by `shiploop note` (no run lock). What each stage did with a note is the row in that stage's accepted result (`notes`), not a record here. |
| `decisions/<action>.md` | The user's own reply to a question (or a person's report after steps) a blocked result was `awaiting`, recorded by `resume --answer`/`--observed`. |
| `improve/<action>-bind.md`, `improve/<action>-bind-result.json` | The candidate's tree when that Improve child was bound (`<action>` is the reviewed action); the import compares against it to find the review's own uncommitted edits. `-bind-result.json` is the result text bound at that moment, the first pass's baseline. |
| `loops/<action>-contract.json`, `loops/<action>-terminal.json` | An inner stage's Until Loop contract, written by ShipLoop on entry to the action, and the receipt the runtime writes (rewritten at every step, the final state last). ShipLoop checks the receipt against the contract rebuilt from state, never against the file. Never edit either. `loops/<action>-send-back-open` is the one-line marker a refused implement `done` leaves when its fix is a send-back, so that action's send-back is let through. |
| `expectations/` | `validate-existing`'s records: `<action>.md` lists each expectation check's result at entry, one `.txt` per check holds its command and output, and `<item>-preparatory-commit.txt` names the preparatory fix commit the test stage's base run starts from. |
| `tests/` | ShipLoop's own test runs: `<action>-base<N>.md` (the test stage's base run), `<action>-verify<N>.md` (candidate runs and reruns), `<action>-red-check.md` (the latest `shiploop red-check`), and the latest `shiploop check`'s runs: `<action>-base-check.md` (its base run, whose counts set its floors), `<action>-check.md` (its candidate run) and `<action>-mutation-check.md`; these are replaced on each call and never counted. When `complete` takes the check's yes (`checks/`), it writes each as the next numbered record, which says so under `reused`; without a yes, `complete` still takes a passed candidate check run whose command list and working tree are unchanged. An inline `implement` step's Proof (its step-plan `check`) is `<action>-step-proof<N>.md`, bound to the action, the step, the command and the candidate's working trees, with `<action>-step-proof-check.md` for `shiploop check`; a passed record of the same step and command on an unchanged tree is taken instead of running again, at `complete` and at the step's Improve import, which reruns it when the review changed the candidate. A base-run or mutation-check record whose gate did nothing (no focused command, no item base, no mutant) says `disposition: skipped` with `passed: true` and the reason under `skipped`; `complete` prints a `Gates:` line for each gate after the packet. |
| `checks/` | `<action>.md`: the latest `shiploop check` answer for that action, yes or no with the first refusal, the key it was given on (revision, package version, loop contract, draft, working tree, item base, the counted runs the floors read, lint option), its `Gates:` lines and the check records it made. `complete` takes a yes whose key still matches. |
| `lint/` | Script-owned lint output, never exit-criteria evidence: per-item base snapshots (`items/`), per-action records and patches, byte-exact tool logs (`logs/`, mode 0600), scratch space (`tmp/`) and pending fix journals (`pending-<action>.patch`: a `git apply`-compatible unified diff of what an interrupted pass may have applied, one entry per path, removed once the pass's record is stored). See the [lint catalog](lint-catalog.md). |

The live Improve child keeps its own receipt at
`<workspace>/.shiploop-improve/<stage>-<last 8 characters of the reviewed action>/packet.json` in the execution
worktree; see [Improve context ownership](improve-context.md). Beside that receipt
ShipLoop writes `opening.md`, `start.json` and `parent-return.md` when it starts the child at the
transition into the Improve stage: the `improve-commit` command with its
message rules (the one command the child runs), then the Improve stage's `complete`
callback the parent runs; the child's commit message goes to `commit-message.md`
there.

## Test decisions in `state.md`

`state.md` retains accepted strategy results in `accepted`/`history`, and
initial item test decisions in existing `work_items[*].context`. Packets derive
a bounded **Run-wide test strategy source** from the latest completed root
`test-strategy` result, with its `results/<action>.md` and `accepted.<action>`
locators. An Improve handoff receives that same source plus the **Current item
test-decision source**: the latest completed `step-plan`, `test-spec` or
`test` result owned by the current item.
These producers retain decision revisions in ordinary `evidence_refs`, not by
rewriting the item's initial context. These are untrusted host reports to
revalidate, not a new test-state schema or a passing-check receipt. Follow
[test decision handoffs](repeatable-test-suites.md#carry-test-decisions-through-stages)
to retain fixture, suite and local/remote choices through later work.

Test commands have two homes with different jobs, and no script compares them.
The strategy file the `test-strategy` stage names owns the repository's suite
entry points and is the durable catalog later runs inherit (committed under
`docs/shiploop`); plans point at it rather than restating them. The accepted
`step-plan` result's `test_commands` (with `system_commands` and
`consumer_checks` where recorded) is the per-item run list ShipLoop itself
executes (`test_loop.stage_commands`). A command in one and not the other is not
detected, and neither is a strategy file that keeps its commands outside a
fenced block, as its duty asks.

The planning basis travels the same way. Each stage's References block lists
the accepted results it builds on ("Results this stage builds on"): the prelude
planning packets (discovery through plan) the intake-through-test-strategy
results, and the stages that turn the accepted plan into work (`step-plan`,
`test-spec`, `system-test-author`, `release-plan`) the accepted `spec` and
`plan` results beside the test strategy source, so the steps, tests and release
steps are planned from the accepted plan rather than from memory. A planning
packet prints **Current planning sources** (which results are current, which
finding retired the rest) only for a run with a planning reconciliation.
`test/shiploop-planning-handoff.test.py` pins which results each stage's packet
names.

## Run reference

Every save also regenerates `reference.md` in the run directory (`shiploop_reference.py`). It holds the run-wide detail
that a packet names by section instead of reprinting:
- the rules for every step (`#rules`);
- blocked and awaiting shapes (`#blocked`) and result outcomes (`#outcomes`);
- recovery (`#recovery`) and progress reporting (`#progress`);
- requirements and references (`#requirements`);
- policies and guides (`#policies`);
- the workspace and source return (`#workspace`).

A packet cites a section as `reference#<anchor>` and opens it only when the packet says so, or after a reset. A
stage's own grounding never moves there (SPEC S-6): its goal, operation, Done-when, Checked-by, result contract,
recovery command, and the rules it can hit all stay in its packet.

Like the index, the file is derived. Its first line names the ShipLoop version that wrote it. `next` rewrites it
when it is missing or comes from another version, and the cursor does not move.

## Run context index

Every save regenerates `context-index.md` in the run directory from `state.md`. It is the
run's master index. It opens with a map of about 3 KB: the current stage with its packet file,
the next and recovery commands, and one row per file or folder of the run, per knowledge file
(`KNOWLEDGE/spec.md`, `architecture.md`, `environment.md`) and for the skill's guides, saying what
it holds and when to read it. A test lists a populated run directory and fails on an entry
the map lacks. After the map comes the run's record: the request, each current accepted
planning result (result file, summary, registered notes, Improve receipt and lessons, the
recorded `spec` defaults, the `plan` assumptions, and any `experiments/<exp-id>/decision.md`
probe decisions), the work-item queue with each item's accepted results, the outer loop, and
superseded results. It is a derived view with pointers and short summaries, not
another record; `state.md` stays the authority, and nothing writes the index
but the script.

Every producer packet puts two pointer lines under its header (owner, 2026-10-16; moved
2026-10-17 because a model follows a command and rarely opens a file): the `next` command to run
after lost context or any doubt, then `Full packet: <path>`, the packet file, whose References
block lists this index (`Run records: RUN/context-index.md`) and `reference.md` and what each holds,
so no stage is limited to the result of the stage before it. Each is defined once
(`shiploop_prompts.recovery_pointer`, `packet_pointer`), and `emit` writes the index when a run
lacks it. An Improve packet that asks for a bind or a restart keeps the `next` pointer; the bound one
carries neither pointer. Active packets also print, in
their References block, **Results this stage builds on**: the accepted results
and durable products of the stages named by the script-owned `STAGE_READS` map in
`shiploop_context_index.py` (for example `document` reads the spec, the plan
and the item's step-plan, test-spec, implement and test products), each as
`<item> <stage> <product>: RUN/...`. A stage reads those before acting and
reports a conflict with them rather than choosing silently.

## Delegation

Every run records the run-level `delegation` key: `inline`, `agents`, or
`ask-agent`. New runs created by `init` or `workspace start` record `inline`
unless `--delegation agents` or `--delegation ask-agent` is passed. Change it
only with `delegation --run-dir RUN --set inline|agents|ask-agent`, which applies from the next
issued action: the action pending when you switch, including its Improve
checkpoint, keeps the route it was issued with, and the command is refused on a
halted or done run. A switch made while an action is pending records optional
`delegation_hold: {action, route}` for that action; it is ignored once another
action is issued. See the [navigator guide](navigator.md#run-it).

## Backchain passes

No run records a `backchain_passes` key any longer: the option chose whether planning stages could call
a Backchain child, and Backchain was retired on 2026-11-16. A saved run that records the key is refused
with the fresh-run hint.

## Planning review

Every run records the run-level `planning_review` key: `stage` or `none` (`stage` is the
default for new runs). `stage` starts an Improve stage after each of `spec`, `test-strategy`,
`plan`, `step-plan` and `test-spec`; `none` starts none, so a `none` run's `improve_results` holds
only the records of each step's `document` stage, `system-test-author`, `release-plan` and the last `reflect-and-revise`. It is
set once, by `--planning-review` on `init`
or `workspace start`, and no verb changes it: an `init` or `workspace start` retry that
names another value is refused, and a saved run without the key is refused with the
fresh-run hint like any other missing key. See the
[skill guide](run-options.md#planning-review-option).

## Authority and safety rules

- Do not hand-edit `state.md`, `results/` or `improve/`. Only the script's
  locked Markdown transaction writes them; the host writes only its inbox
  result, notes and product files, then runs the printed callback.
- A state the current code cannot load is refused, never repaired or
  converted. That includes navigator v1/v2/v3 runs, the removed managed and legacy
  modes, and a protocol 4 `state.md` with unexpected or missing keys, such as a run
  without `delegation`. The error names the protocol, mode or keys. Preserve
  the directory as evidence and start the request again in a fresh run
  directory.
- An identical replay of an accepted action is idempotent; a conflicting result
  for a consumed action is refused. A stale or unknown action ID changes
  nothing.
- A symlinked or forged run file, or a corrupt state fence, is refused rather
  than followed or rewritten.
- Results and notes are host reports. Their presence proves neither that tests
  passed nor that an external operation happened. Keep secrets and
  credential-bearing output out of every run file.

## Product documentation is separate

Product README, function docs and enduring test-case docs belong in the product
worktree and Git. They are **not** ShipLoop state. Do not put run cursors,
receipt dumps, raw logs or harness journals in them; link run evidence from the
result instead.
