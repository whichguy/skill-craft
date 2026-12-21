# What the next iteration should know

**Keep one durable history for each scenario.** Start with the repository’s own docs, test catalog, decisions and journals. If there is no convention, one feature page at `docs/<feature>.md` with the sections below is enough. Give each scenario a stable, searchable ID or anchor and link it from the affected use case. Reuse existing IDs. The theme example is hypothetical.

## Before each plan

Search the docs by actor, task, entry point, state, failure mode and relevant IDs. Check adjacent workflows and earlier failures even when the latest run passed. Read the rules, decision records and test history behind matches. Compare their revision, environment, role and assumptions with the current task. After a rebase, check newly changed docs and resolve overlapping edits without erasing another contributor’s work.

| Record | What to keep | How it shapes the next plan |
|---|---|---|
| Use cases and specs | Stable ID, status, source or owner decision, actor, starting state, action, observable outcome, forbidden effects, exceptions and recovery. | Map each affected condition to a task or preserved behavior and a named positive or negative check. Flag gaps and conflicts. |
| Architecture decisions | Decision, status, context, alternatives, rationale, trade-offs, constraints, downstream effects and when to revisit. Link supporting cases and evidence. | Preserve the intent or explain what changed. Link superseding decisions and keep the older rationale. |
| Best practices and insights | What worked or failed, why, evidence, applicable conditions, counterexamples, confidence and when to reconsider. | Reuse a supported practice where its assumptions hold. Turn an uncertain explanation into a testable question. |
| Scenario results | A reproducible scenario and a dated history of outcomes, including failures, fixes, reruns and relevant limits. | Add a regression check, change the plan or explain why prior evidence does not apply. Retest the current candidate. |

*The spec states what should happen. Scenario history shows what actually happened. An architecture decision explains the choice.*

## Capture the operating limits in the spec

Link the applicable use case and canonical rule to the decision and key scenario results, with a return link to the rule. Reuse existing pages. Include the approved scope, measurement conditions, guarantees, exclusions, exceptions, authority and fallback where relevant. Keep observations dated and mark superseded guidance. Missing policy stays proposed until decided.

**Hypothetical example.** An approved interactive report must render within two seconds at the 95th percentile for up to 100 rows. Larger reports may queue. At 100 rows verify the latency requirement. At 101 verify the permitted completion path and unchanged access checks. A separate urgent workflow may explicitly require synchronous completion at 101. Prove that rule for the urgent case only. If the urgency requirement is merely proposed, record the need and alternatives without applying it as a release gate.

## Investigation record

For a question that could change the plan, add a short entry beside the relevant scenario or decision. Update it as evidence arrives.

| Record | What to include |
|---|---|
| Question and stakes | What is uncertain, the leading explanation and alternatives, related spec and decision, and which tasks depend on the answer. |
| Evidence so far | Existing behavior, source references and dates, prior attempts, conflicting evidence and remaining gaps. |
| Method and decision rule | Discovery, research or isolated comparison. Name what would distinguish the alternatives, what stays constant, the safe boundary, cost limit and cleanup. State the next step for each possible result. |
| Outcome and impact | Supported, contradicted or inconclusive. Give observations and limits, evidence links, cleanup status, resulting plan or architecture change and regression check. |
| Retry decision | Attempts, cumulative time and cost across sessions, remaining budget, missing evidence and the change that would make the next attempt decisive. Keep the question open without repeating an equivalent trial. |

**Example question, hypothetical.** If someone explicitly chooses the same accent as today’s default, will the choice survive a change of default? Inspect how the product stores inheritance and look up migration guarantees. If still unclear, prepare two otherwise identical disposable workspaces. Leave one inheriting and explicitly set the other to the same color. Change the default, upgrade and reload both. Check stored settings and rendered colors.

If only the inheriting workspace changes, preserve that distinction and add the regression test. If both change despite the explicit choice being saved, investigate where the distinction was lost. If the setup could not establish two different starting states, the comparison is inconclusive. Record that limitation. Reopen when a fixture or independent read can establish the starting states. Simply repeating the color comparison will not settle it.

## Reusable scenario entry

**Scenario ID and short name** · Related use cases, negative cases, spec rules and decisions · Named automated check or manual steps · Last verified result and any outstanding gap

**Reproduce** · Actor and permissions · Surface and environment · Initial data and settings · Action sequence, including concurrency or timing · Expected visible and durable result · Forbidden effects

| Date and tested revision | Conditions and method | Observed result and evidence | Lesson and next action |
|---|---|---|---|
| One row per distinct attempt | Version, role, load, settings and relevant differences | Outcome, actual behavior or measurement, and a durable sanitized evidence link | Confirmed cause or hypothesis, decision, fix or regression check, what to try next |

Use explicit outcomes such as pass, fail, flaky, blocked or not run. A skipped or blocked test supplies no passing evidence. Keep the original failed attempt when recording a later pass. Retain raw attempts in the test system and summarize repeated identical outcomes with a count and links. If an artifact expires, retain enough sanitized detail to reproduce the result. Keep private data, secrets and raw production logs out of docs.

**Batch journal edits before qualification.** Record each attempt as it happens. Where repository rules allow, group related journal changes with the next candidate before freezing it. During qualification, attach results to the tested revision in the existing evidence store. Avoid making a new candidate just to record a passing run. If required documentation or a changed finding alters the candidate, reassess affected evidence and run every mandatory check on the new revision before landing.

**Where results live.** Publish the scenario, findings and recovery steps in the repository. Give each scenario a stable link to its durable result history, such as a test report indexed by scenario and revision. Capture final E2E and CI runs there under the exact commit, environment and attempt. When a rerun confirms the documented behavior, leave the journal unchanged. Update the journal when the outcome, explanation, decision or test changes. Reconcile concurrent edits by scenario and attempt so a retry cannot erase a failure or duplicate an observation.

## Worked example · Hypothetical

**THEME-07 · An administrator’s override survives an upgrade.** The example spec requires explicit choices to persist until reset. A second workspace must remain unchanged.

An authorized administrator saves an accent override in a busy workspace. A second administrator changes the inherited default. Upgrade, open a fresh browser session and inspect both workspaces. Reset the first workspace and check that it follows the new inherited value.

| Attempt | Observation | Consequence |
|---|---|---|
| Build A · upgrade from a saved override | **Fail.** The accent reverted to the new default. A fresh-install check on the same build passed. | Suspect the upgrade path. Compare persisted values before and after migration. The display alone cannot identify the cause. |
| Build B · same upgrade after the repair | **Pass.** The override survived until reset. The other workspace kept its original value. | Keep the upgrade fixture beside the fresh-install test. Add the missing permission-refusal case before claiming full coverage. |

**Architectural lesson.** In this example, recording whether a value is inherited or explicit lets the migration preserve user intent. Record why this design was chosen, alternatives and migration costs in the linked decision. Treat the lesson as specific to settings with inheritance until there is evidence for broader reuse.

**Effect on the following plan.** A proposal to cache theme settings must cite THEME-07 and repeat the upgrade and reset journeys with the cache warm. A stale cached value would expose a regression that the previous clean-session test could miss.
