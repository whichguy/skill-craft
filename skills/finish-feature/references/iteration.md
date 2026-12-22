# Keep progress across iterations

Use the existing private companion note. Keep the current decisions short and link prior attempts. Carry only the note locator through conversation handoffs. Never include secrets or private fixture data.

## What remains

At start, after each rebase or interruption, and before landing and closure, reconcile the original objective, later instructions, approved rules, review findings and discovered journeys against this table. Update it when evidence changes.

| Obligation ID and source | Due checkpoint and owner | State and next action | Proof or blocker |
|---|---|---|---|
| Example F2, reviewer found stale permission | Before publishing save, feature owner | Open, revoke between preview and save | Prior refusal test exercised only initial access |

Use open, blocked, proven or superseded with reason and authority. A deferred item stays open. Link the actual observation, build, environment, test and date. Retain failures beside repairs. Restore missing obligations from the original sources. Keep accepted findings until their named checks pass. Include cleanup, shared fixes and promised polish. A passing checkpoint closes only the obligations it proves.

In the proof cell, link the result and tested revision, actor, environment, deciding dependencies and what would invalidate it. Prefer identifiers from existing receipts or manifests. Share a reference for common inputs. Distinguish live observation, deterministic test, demonstrated equivalence, inference and unknowns. Preserve the original observation when carrying evidence forward.

When comparing runs, match the work and measurement boundaries. Separate elapsed time from overlapping worker time and distinguish parent, worker, cached and uncached usage where reported. Identify missing breakdowns and avoid attributing savings or shares across unlike measures.

## Hand off parallel work

Read the existing shared plan as a teammate without the chat, private note or retired branch. Where authorized, keep the controlling decision and reason, rejected alternatives, current limits and next permitted action there. Name the feature responsible for each joint check and when it is due. Test ownership grants no control over another feature. Verify inclusion in the candidate separately from a peer landing and from combined test success.

Keep each case’s actor, surface, tested revision and actual outcome together. Preserve historical passes with their limits. Mark missing observations explicitly, even when listed in the test plan. Leave unaffected closed work closed.

If a private operation constrains others, include its [safe handoff restriction](recovery.md#shared-restrictions) in the same update. Check that a public reader can distinguish permission to edit from permission to resubmit. Preserve explicit no-repeat instructions for the original action. Use existing records. Do not copy private notes into shared files.

## Spend the next iteration on the user outcome

- Identify the earliest realistic check that could disprove the main journey. Test access, prerequisites and a representative path as soon as safe. Keep optional polish out of that path. Record an unproven step in the existing note.
- Before a long qualification run, compare its expected duration with recent changes to the base and consider an authorized integration window or a smaller checkpoint if those changes are likely to invalidate the results before publication. Limit any coordinated hold to the affected action, set an expiry and release it promptly.
- Where the rules permit, use one broader run for overlapping checks on the exact candidate. Before narrowing a rerun, check whether it can still meet the required coverage for every changed component. Verify selector syntax and granularity for that exact execution mode against a known passing command or primary documentation. A successful submission can run zero requested cases. If a focused run can only diagnose a failure, weigh its cost against running the qualifying set once. Match the environment, execution mode, permissions and required isolation or ordering. Reconcile each expected case by name and outcome. Keep prerequisite checks, required repetitions and separately required invocations. A matching total alone proves no coverage.
- For expensive, capped evidence reads, check the limit and ordering before collecting details. When a cheap count or ID list is available, use it to plan pages or time windows. Resume from the last verified boundary, deduplicate overlap by stable ID and check for gaps. If coverage is uncertain, keep the result open.
- Before repeating an expensive review, build, deployment or suite, identify the changed input, outstanding requirement or new information it will provide. When a dependency keeps generating work, identify the required journey it blocks. Compare the cost and evidence gained by fixing it now, isolating it behind an existing safe boundary or proving another requested journey first. Keep deferred work, its owner, resume condition and integrated checks in the same list. Never defer a prerequisite past the point where it protects the user. Use elapsed time and attempt counts from existing evidence. No extra report or fixed quota is required.
- When testing requires a costly deployment, pair the regression with its repair unless a separate baseline is required or would change the decision. Use a paired control that reaches the same decision point. If setup fails first, record the result as inconclusive and isolate the fixture. Never claim a pre-fix failure you did not observe.
- For a slow feedback loop, group failures by likely cause. Check for the same assumption in adjacent production code, fixtures and generated output before spending another run. For example, when a fixture uses an unqualified name, check the runtime lookup too. Use a small reproducer if it exercises the deciding behavior. Keep unrelated changes out of the comparison where permitted. If integration is required, identify what changed and limit causal claims accordingly.
- Separate external limits from your own estimates. Respect owner, platform and resource limits. Reassess an internal estimate against cumulative cost and expected information before extending it within existing authority. A new plan or a renamed experiment never resets prior costs or grants permission. Use the same review for anticipated repair branches and name the specific assumption that changed when requesting another review.
- When work spans dependent stages, identify what can be qualified independently. Start an approved, immutable upstream input once its own prerequisites pass. Prepare independent downstream inputs and recovery checks while it runs. Bind the exact verified upstream output before downstream submission. Keep any coupled checks together. Avoid rerunning every descendant’s full suite on each upstream commit. Move integration earlier if the change affects a shared contract, a blocker depends on the combined result or repository rules require it. When qualifying an extracted slice, compare the included callers, declarations and metadata dependencies with the reviewed source before spending a scarce build or sandbox run. Use an existing local compile or dependency check when available.
- Check the current repository guide for compact status, impact, environment and job commands before building custom checks. Reuse them when they answer the question. Check freshness and truncation before relying on summaries. Give the designated observer the native wait command and original job ID when available. When a verified job ID can answer whether work is still running, use that status read between milestones. Reconcile the full evidence at terminal status or when identity, ownership or other prerequisites may have changed.
- Batch related repairs, then run the smallest discriminating checks before full qualification. Freeze the relevant inputs before review or testing. Identify the source revision and tree, plus a fingerprint for uncommitted inputs. Wait for writers or use an immutable snapshot. Give one observer responsibility for each continuing job. Follow its original ID with a bounded wait while doing independent work. If delegated, rely on its status reports. Take over on handoff, timeout or a concrete discrepancy, preserving the job ID and verifying identity before resuming. A waiter timing out leaves the job unresolved.
- Within one uninterrupted claim, reuse stable setup observations only where allowed and still valid for the same environment, installed build and relevant inputs. Refresh volatile state such as locks, jobs, access and capacity at the required points. Keep all mandatory candidate, publication and closing checks.
- On a busy branch, check which changes could land through qualification and publication. Before relying on a handoff for an expensive run, confirm the order with known competing writers through authorized channels. A peer’s hold ends when released or expired. Arrange any separately authorized follow-on window in advance with its own start and expiry. If coordination is unavailable, assume the branch can move and follow normal publication rules. Use an existing merge queue where permitted, or resolve conflicts and run focused checks against a pinned preview in isolation. Verify what actually landed before publishing. Keep unlanded peer changes out of your push.
- Before starting an authorized push hold, finish independent checks and recheck readiness. Budget for remaining setup, queue time, execution and publication using observed timings. Move permitted preparation outside the window if needed. Release on success, failure or expiry, whichever comes first. Keep following any live job by ID. A hold coordinates timing only. Once it ends, apply normal publication rules against the actual base.

## Rebase and evidence

1. Record old and new base, candidate commits and trees. Inspect the whole intervening change and integration result, including conflict resolutions, shared dependencies, generated inputs, tests, specs and workflows. Verify a peer's landed fix by identity, behavior and regression test before removing duplicate work from the plan.
2. For each expensive observation record its original scenario, result, source revision and evidence link. Compare all inputs that could change the result, including built bytes, test logic, configuration and inherited defaults, permissions, data, environment, runtime versions, deployment identity and time-sensitive conditions. Ask the reviewer which dependency might have been missed.
3. Keep a prior observation as supporting evidence only when all relevant inputs are demonstrably equivalent and policy permits. Record why, which work this saves and which current checks remain. Do not relabel it as a new run. Changed or unknown dependencies invalidate affected results. Repeat current enforcement tests when roles or rules change. A filename, equal Git subtree, unchanged feature diff or passing CI alone cannot prove equivalence.
4. Run all mandatory candidate checks and all due or affected journeys on the exact candidate before every landing. Verify the actual landed revision and its CI. Prove the full main-case matrix on one integrated closing revision. If main advances, refresh and reassess before claiming closure.

For example, a guide-only change outside the build may let you omit a redundant exploratory pilot after verifying equivalent inputs. An approval rule in that same guide can change the expected refusal. Revisit the plan and replay both allowed and refused paths. A mandatory pilot runs in both cases.

### Optional scenario comparison pilot

When main moves, use `python3 scripts/requalify.py < scenario.json` from the skill directory for an expensive observation. It summarizes a human comparison. It cannot inspect builds, verify references, authorize reuse, modify evidence or waive any mandatory or exact-candidate check above. Keep the existing proof cell and review process. Use one JSON object per scenario.

```json
{
  "scenario": "public-zero",
  "prior": "snapshot-A",
  "candidate": "snapshot-B",
  "proof": "A/acceptance#zero",
  "gates": ["current local gate"],
  "inputs": {
    "dependencies": ["equivalent", "diff#consumer-graph"],
    "build": ["equivalent", "comparison#installed-bytes"],
    "assertions": ["equivalent", "diff#test-logic"],
    "settings": ["possible", "diff#inherited-format"],
    "authority": ["equivalent", "comparison#viewer"],
    "data": ["equivalent", "comparison#fixtures"],
    "environment": ["equivalent", "comparison#runtime"],
    "timing": ["equivalent", "comparison#validity"],
    "policy": ["equivalent", "comparison#requirements"]
  },
  "focus": "Check the effective precision for the public viewer"
}
```

Replace example references with verified comparisons for both snapshots, including why a dimension cannot apply. List all current gates, even when evidence is equivalent. Use an empty list only after confirming none apply. Use `changed` for a changed relevant input, including altered assertions with identical counts. Use `unknown` for unverified dependencies. Either calls for a rerun, as does missing comparison evidence. Reserve `possible` for a specific overlap with a named discriminating check. Prior proof stays invalid for acceptance while investigating. If the check cannot establish equivalence, rerun. Reject malformed advice or conflicting evidence and resolve the gap.

For a pilot sample, record the reviewer’s independent decision before showing advice. Beside each proof cell retain the input, recommendation, actual checks, outcome and reviewer explanation. Count disagreements and missed invalidations. Count a repeat as unnecessary only when independent evidence shows it was optional and all relevant inputs were equivalent. Equal results alone do not establish waste. Report unresolved cases separately. Keep the pilot only if it improves decisions without missed invalidations.

## Shared resources and stalled work

- While an external gate is closed, keep a dedicated candidate for the next delivery decision. Integrate upstream changes that affect its requirements, shared contracts or the gate. Batch other upstream integration when qualification can proceed. Before another diagnostic, name the unresolved acceptance or release decision it can change and the result you will act on. Use the full required checks at qualification and publication.

- When several authorized routes can prove the same outstanding release requirement, choose a primary route and record the observable condition that would make an alternative preferable. Compare readiness, time to evidence and cleanup cost before spending on a second route.
- At a stall, record the exact prerequisite, the observable change that will unblock it and who controls it. On continuation check that signal with the smallest useful read. Poll a live job by its original handle. Before starting independent work, name the unfinished requirement it advances and the result that could change the next decision. Keep a pinned candidate while authorization or a required resource is pending. Reconcile upstream when the next meaningful action requires a new base or repository rules require it. A new upstream commit, another local pass or a rewritten report by itself supplies no new acceptance evidence for a blocked external check. For a human step or unpublished dependency, communicate the exact action or handoff once and follow the host's current native blocked audit when no work can advance. Reopen affected work when the signal or another relevant input changes.
- Check access, human availability and upstream release readiness before reserving a scarce environment or creating fixtures. Do setup early when it removes work from the critical path and the approved lifetime, ownership, cleanup and handoff are clear. When the candidate is pinned and access is approved, overlap reversible environment preparation and read-only preflight with offline checks if they do not share a writer or depend on each other. Wait for required offline results before submitting live work. Otherwise time it for the planned qualification window. If work stalls after setup, clean up or arrange an authorized handoff following local rules. Preserve the claim while live fixtures or unresolved operations require it.
- Before claiming an environment, inspect the repository's actual claim mechanism, current owner, jobs, installed build and capacity. Coordinate through authorized channels. Record resource, owner, required version, expected release, cleanup and handoff. Never infer availability from silence. Use an equivalent authorized alternative or do independent work while waiting.
- When a qualification needs several shared resources, check their concurrent capacity and expected handoffs before starting the shortest lease. If that lease supplies evidence needed for approval, allow time for approval and the other prerequisites, or prepare the checks and start the lease closer to the test.
- Use exclusive access for temporary checkout writers, including deploy scripts that change build stamps. Serialize conflicting readers and writers or isolate readers on a verified identical immutable build. Check identities before and after. Discard contaminated results and rerun cleanly even when the files were restored afterward.
- Recheck shared limits under the applicable claim immediately before use. Count the integrated baseline, feature delta and other outstanding commitments once each. For example, with 10 units free and a peer reserving 7, a request for 5 must wait or shrink. Recheck after handoff. Verify cleanup, release only your claim and preserve outstanding jobs.
- Separate a feature regression from an existing failure, competing change, exhausted shared budget or broken harness. Compare a controlled baseline when needed. A zero feature delta can still leave the integrated release unsafe. Keep mandatory failures blocking. Coordinate a shared repair once with a named owner and verification step. Avoid unrelated rewrites, weakened assertions or reallocating another team's budget to make the feature fit.
- At each iteration state what changed, which obligation moved, the next discriminating action and its cost. When the same failure recurs without a changed input or new diagnostic value, stop identical retries. Follow active jobs, isolate the cause, coordinate a stable integration window, shrink a safe checkpoint or pursue another independent obligation. If blocked, preserve the precise prerequisite and resume point. Never use churn, elapsed time or a quiet review as proof of completion.
