# Keep progress across iterations

Use the private Run Ledger (`$COMMON_DIR/finish-feature/<THREAD_ID>-<GOAL_CREATED_AT>.md`, `0700` dir / `0600` file). Carry only its locator across handoffs; never include secrets or private fixture data.

## What remains

At start, after rebase/interruption, and before landing/closure, reconcile objective, owner directions, rules, review findings, and discovered journeys against one table:

| Obligation ID and source | Due checkpoint and owner | State and next action | Proof or blocker |
| --- | --- | --- | --- |
| Example F2, stale permission | Before publishing save, owner | Open: revoke between preview and save | Prior refusal tested initial access only |

States: `open`, `blocked`, `proven`, or `superseded` (with reason/authority). Link actual observation, revision, actor, env, test, and date. Retain failures beside repairs. Never delete open items, unresolved findings, or active/failed receipts; archive only proven/settled rows to `## History`.

## Hand off parallel work

Write shared plans so a teammate without chat/private note can act safely: link decisions + rejected alternatives, name joint-check owners, keep actor/surface/revision/outcome together, and mark missing links unknown. **Verify inclusion in the candidate separately from a peer landing and from combined test success. Event order alone cannot establish which build handled an operation or who carried it out.** Keep restrictions explicit even with unknown attribution. Put [safe handoff no-repeat rules](recovery.md#shared-restrictions-parallel-handoffs) on authorized shared surfaces without copying private notes.

## Spend the next iteration on the user outcome

- Run the earliest realistic check that could disprove the main journey before optional polish.
- Check recent base churn before long qualification runs; use bounded integration windows or smaller checkpoints if churn would invalidate results.
- Verify selector syntax before narrowing reruns — a green command can run zero requested cases. Reconcile **named cases per attempt** (matching totals alone prove nothing).
- Batch related repairs, freeze inputs (SHA/tree or dirty fingerprint), and give one observer each live job ID with a bounded wait. Stop identical retries that add no new diagnostic signal; isolate the cause or coordinate a stable window.
- Before claiming shared environments, inspect actual locks, owner, jobs, installed build, and remaining capacity (counting baseline + delta + peer reservations once each). Release only your claim; never clear someone else's.
- Separate feature regressions from pre-existing failures, competing changes, exhausted budgets, or broken harnesses. Coordinate shared repairs once with an owner and check.
- In the private Run Ledger, keep each meaningful iteration's change, moved obligation, next discriminating check, and cost. Compare runs on equal work/boundaries (separating wall time from worker time, parent/worker/cached/uncached usage).

## Rebase and evidence

1. Record old/new base, candidate SHAs, and trees. Inspect the whole intervening change (conflicts, shared dependencies, generated inputs, tests, specs, workflows). Verify a peer's fix by identity, behavior, and test before dropping duplicate work.
2. For each expensive observation, compare all inputs that could change the result: built bytes, test logic, settings/defaults, permissions, data, environment, runtime versions, deployment identity, and timing.
3. Keep prior evidence as supporting only when all relevant inputs are demonstrably equivalent and policy permits. Changed or unknown inputs require a rerun. A filename, equal subtree, unchanged feature diff, or green CI alone cannot prove equivalence.
4. Run mandatory candidate checks and due/affected journeys on the exact candidate before landing. Verify landed SHA and CI (or repo stand-in). If `main` advances after landing, reassess via rules 2–3 and rerun only changed/unknown cases.

## Stalled work

- Keep a dedicated candidate while an external gate is closed; integrate only changes affecting requirements, shared contracts, or the gate.
- At a stall, record exact prerequisite, unblocking signal, and owner. On resume check that signal with the smallest read. Reopen only when the signal or a relevant input changes; churn, elapsed time, or a quiet review never prove completion.

## Scenario history and investigations

Keep **one durable history per scenario** inside the repository's own docs/test catalog/journals (if none exists, one `docs/<feature>.md` page). Assign stable, searchable IDs linked from the affected use case; reuse existing IDs.

- **Pre-plan search:** Search by actor, task, entry point, state, failure mode, and IDs — including adjacent workflows and earlier failures even when the latest run passed. Compare revision, environment, role, and assumptions against the current task; after a rebase, resolve overlapping doc edits without erasing another contributor's work.
- **Operating limits:** Link approved use cases, canonical rules, decisions, and key scenario results bidirectionally with dates and superseded markers; keep missing policy clearly marked *proposed* (never apply as a release gate until decided).
- **Investigation records:** For plan-changing uncertainty, record (1) question & stakes, (2) evidence so far, (3) discriminating method & decision rule (safe boundary, cost limit, cleanup, next step per outcome), (4) outcome (`supported`, `contradicted`, or `inconclusive`, with limits, evidence links, cleanup status) & regression check, and (5) retry decision (attempts, cumulative cost/time, what makes the next run decisive — never repeat an equivalent trial).
- **Reusable scenario entries:** Record reproducible steps, actor/role, surface/env, initial state, expected visible/durable & forbidden outcomes, and one dated row per attempt (with tested revision and env) using explicit states (`pass`, `fail`, `flaky`, `blocked`, `not run`; skipped/blocked is not passing). Keep original failures beside later passes, reconcile concurrent edits by scenario and attempt, retain sanitized reproduction detail if artifacts expire, and keep **secrets, private data, and raw production logs out of repo docs**. Batch journal edits with the next candidate before freezing qualification — never mint a new candidate solely to log a passing run.
