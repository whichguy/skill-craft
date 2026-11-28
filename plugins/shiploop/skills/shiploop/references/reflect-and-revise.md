# Reflect-and-revise checkpoint

`reflect-and-revise` is the last INNER stage of each work item, after the last step's
`document` stage (whose acceptance, together with its review, commits the step).
Like every inner stage, its work runs inside one
Until Loop started by the packet's command, with a ShipLoop-written contract. It records what the
item learned, decides on a reusable skill and revises the future work queue
before the script selects the next item's `step-plan`, or returns ownership to
`system-test-author` after the final item. It uses the normal producer result
and callback; there is no separate ledger or command.

```mermaid
flowchart TD
    V[Last step documented, reviewed and committed] --> C[reflect-and-revise result with skill decision]
    C --> Q{Future queue}
    Q -->|omitted| K[Every future item kept]
    Q -->|work_items supplied| R[Entire future queue replaced]
    K --> N{Items left?}
    R --> N
    N -->|yes| S[Next item's step-plan]
    N -->|no| I[End-of-work Improve stage, then system-test-author]
```

Only the successful `reflect-and-revise` that leaves no work item pending starts an
Improve stage. That end-of-work review covers every executed item together
(code, tests, documentation and the queue) before the OUTER stages. If it adds
work items, the review moves to the new last item's reflect-and-revise.

Local checks and this checkpoint do not prove remote publication, a deployed
effect, or an external system's current state.

## Record the item's learning

Record in the result `summary` and a linked run note, named in `evidence_refs`:

- reusable learning, newly discovered risks and unresolved dependencies;
- system-test obligations, release prerequisites and their owners;
- repeatable tests, fixture lifecycle decisions, harness/case locators and
  focused/smoke/full-suite commands, kept in repository test documentation
  rather than only in transient run notes;
- for selected local skills, the repo index/entrypoint, applicable inputs,
  validation evidence and revalidation trigger.

Keep completed evidence separate from future plans. Update appropriate project
knowledge (see
[retain learnings for the next invocation](project-knowledge.md#retain-learnings-for-the-next-invocation))
and preserve concrete revalidation conditions; do not silently expand scope or
turn tentative ideas into adopted policy. `spec.md` is not edited at this stage
except for a requirement an owed owner note asks to change, and is not edited
during the end-of-work review (it stays as the spec stage, the steps,
`step-plan` send-back rewrites, and owed owner-note rewrites left it; any
remaining gap goes to the queue or an open item).

## Decide on a reusable skill

A done result records
`"skill": {"decision": "none" | "reuse" | "update" | "create", "reason": "...", "path": "<SKILL.md>", "evidence": ["..."], "index": ["..."]}`.
Read the skill index (or the README/AGENTS.md skill links; a missing index is not
a blocker) and the skills the host offers. Create or update a skill only when
the same procedure ran in two or more steps or items of this run, or a pending
item or `R-<n>` says it will recur, and no existing skill covers it. Keep it in
the repository (`environment.md` `## Skills` names the directory), never install
it globally, add a dependency or publish it; link it from the index and run it
once on this run's real procedure. For `update` and `create`, ShipLoop refuses a
`path` that is not an existing `SKILL.md` with `name` and `description`
frontmatter, or empty `evidence`, and on accept commits the skill's directory
and the listed `index` files as their own commit.

<a id="mandatory-post-inner-mapping"></a>

## Map observations to the future queue

Every observation that affects work still to come must reach an owner in the
future queue:

- **Current item.** A defect found in the item just completed is corrective
  work: add a corrective item ahead of its consumers, or report `blocked` when
  it cannot wait. The stage's Until Loop repeats only this reflect-and-revise's work;
  it does not reopen an earlier stage.
- **Future items and progressive enrichment.** Revise the queue so each affected future item carries the
  compact decision/convention locator, rationale and revalidation condition in
  its existing `context`, with supporting sources in `evidence_refs`. When pending
  enrichment items (`W2+`) remain after a vertical spine or earlier slice lands,
  sharpen their `context`, interfaces, deferred concerns and `follows` from what
  the completed slice revealed, carrying the working E2E smoke check forward as
  the next item's regression baseline; if a new consequential unknown surfaced,
  settle it with a small isolated probe in `RUN/experiments/` before revising the
  queue; whenever a completed slice or live probe reveals a new setup
  prerequisite or real-world setup-error signature on the target, record it in
  `KNOWLEDGE/environment.md` (`## Platform facts` / `## Access and accounts`),
  update the Setup-Error Interception Matrix in `KNOWLEDGE/architecture.md`, and
  propagate it into pending `W2+` `context` (or queue a corrective item ahead of
  consumers if already-shipped code lacks interception). An item that follows a requirement this item's step plan revised is affected: its
  `context` also carries the changed behaviour and its `R-<n>` in
  `KNOWLEDGE/spec.md`. A needed
  research or preparation prerequisite becomes its own item that precedes every
  affected consumer. Scheduling it is not answering it.
- **Incompatible findings.** A requirement first found here to need a change, or
  a changed permission or invocation contract, is not a queue edit: report
  `blocked` or pause for direction. In a step (`test-spec` through `document`) a
  requirement that must change is a `send-back`, and step-plan revises it and
  re-plans ([inner loop](inner-loop.md#send-back-back-to-the-step-plan)): a
  revision accepted there is no finding to block on. A completed-work assumption
  that new evidence invalidates is corrective work (below).
- **Owner notes.** An owner note this stage owes a row for (one written or
  carried since the item began) is that direction, so it is no reason to block.
  This stage settles each such note: `applied` with the pending work item of the
  queue it leaves that does the work in `item` (never the current item or a
  finished one), `already` when the run already does it, or `declined` with the
  reason; it may not carry one. When a note changes a requirement, revise that
  requirement's entry in `KNOWLEDGE/spec.md` in place (the ID stays; the entry
  says the owner note revised it; keep no copy of the old clause inside it) and
  queue the item that follows it, so its step plan and tests are written for the
  revised text. The item just finished stays as it was planned.

Omitting `work_items` keeps every future item. Supplying it replaces the
**entire future queue** after the current item; it does not append. Read the
full `state.md` field `work_items`, including pending contexts the packet's
short queue summary omits. Include all still-required future work and exclude
current and completed items; an empty array removes all future work. Explain
removals, merges or approved supersession in the plan note. Independent required
work cannot disappear just because no other item consumes it. The queue it leaves
keeps every primary requirement (spec `primary`) in some item's `follows`; ShipLoop
refuses one that does not. A completed
prerequisite invalidated by new evidence needs corrective work and revalidation
before its consumer; do not rewrite past completion evidence.

Outer stages use `add-work` for corrective work items instead.

## Safe observations

Record operational facts as observations, not timeless guarantees. An
observation may state when it was observed, the expected account **role**, and
the documented non-mutating **probe** to revalidate it. It must never include a
credential value, secret ID, account address, signed URL, raw credential-bearing
output, or a claim that the role will remain available. Name the safe check
required before authorized use. Keep secrets out at the source instead of
relying on a later rejection.

The navigator validates the result envelope and the queue replacement; it does
not judge whether every observation reached the right owner. That remains the
host's judgment and the end-of-work Improve review's challenge.
