---
name: scoped-test
description: Choose a focused test suite for a specific change using project use cases, requirements, evidence and the actual diff. Use for test impact analysis, regression selection or deciding what to rerun.
version: 0.1.7
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: prompt-only
---

# Scoped Test

Select checks for this increment or repair. Return the selection to the owner of the plan. Execution requires authority. For CI pipeline design use ci-strategy where available. For suite side effects use test-harness. Neither is required for selection.

## Resolve project evidence

1. Read the active repository's instructions, documentation index and local testing procedure. Treat a repository skill with the same name as the project procedure. Apply its commands, safety requirements and gates once. Never dispatch this skill recursively.
2. From the conversation, plan and issue, find the affected actors/roles, entry points, surfaces, and outcomes — including paired actions (allow/deny, approve/reject), permissions, failure conditions, concurrency, and recovery. Follow links to use cases, prohibited outcomes, specifications, decision records, incidents, prior failures and test catalogs. Reuse stable IDs. When documentation is incomplete, cite the behavior source and flag assumptions. Propose missing cases in the existing catalog and update it only when authorized. Keep the selection read-only when requested.
3. Independently inspect the intended base, actual diff including uncommitted and new files, configuration, fixtures and direct consumers. Follow changes in contracts, stored state, permissions, retries or ordering through indirect readers and writers. Verify impact reports for truncation or missed dependencies. Before code exists label the selection provisional.

## Assemble one run list

Join both sets of evidence. For each distinct outcome choose the cheapest layer that can expose its failure. Inspect assertions, including the nearest negative or recovery case. Where delayed work can undo a result, check the final effect after that work settles and the neighboring legitimate recovery. Prioritize probes that could invalidate expensive checks without postponing the first useful live observation. Select named methods, cases or files where supported. Include relevant neighboring behavior. For a large inventory the parent may use agentic-execution for one bounded read-only mapping pass. Keep selection and scope approval with the parent.

Reconcile the project's existing plan or coverage matrix against that inspection. Retain valid rows once, correct stale or irrelevant selections with reasons and add missing checks. If none exists, return one selection. A matching case ID alone cannot transfer a pass across builds, targets, permissions or required stages. A single line is sufficient for one small change. Record the target revision or snapshot, environment and exact commands with expected identities. Use stable references for long lists.

| Case and change | Risk and observable result | Selector and layer | When required | Evidence or gap |
| --- | --- | --- | --- | --- |
| Example: retry after a lost reply | A replay returns the original result with one write | Existing replay integration case | This increment | Verify the write count assertion |

Build temporary groups from discovered native selectors. Trace changed contracts to unchanged readers and parity tests. Check shared fixtures, new files and settings outside the diff. If selection is ambiguous, broaden to a known enclosing group or report the gap. The coordinator validates supported arguments and groups checks only on matching inputs, setup, isolation, ordering, route and independence. Never evaluate generated shell text. Give the executor a fixed contract. Record actual expanded units, incidental coverage and each required repetition. Promote a recurring journey to a named suite with stable IDs, an owner and a reproducible command once equivalent coverage is demonstrated. Removing coverage requires approval.

- Share a check only when its assertions prove each linked condition on the same inputs. Keep different actors, race orderings, environments and required repetitions distinct. Explain broader groups, grouped exclusions and what would trigger expansion.
- Verify selector syntax and discovery against the actual runner. If an assertion is missing, name the gap and add it when authorized. A proposed test cannot count as executed evidence.
- Preserve mandatory class, integration, browser, installation and publication checks at the required stages. A small diagnostic run cannot replace them. Include both missed failures and unnecessary checks in any existing plan review.

## Reconcile outcomes

Hand test-runner or the approved executor the commands, expected checks and target identity together. When available, include the repository’s approved result reconciliation helper with its exact invocation, expected case inventory, setup and generated-case accounting rules, and evidence paths for each attempt. Match returned identities to the selection. Flag zero matches, skipped requirements, stale builds and unexplained omissions. Link actual results and remaining gaps to the affected rows. A suite total alone cannot establish individual coverage.

Match each expected combination of case, assertion, layer, effective actor and grants, target and repetition against observed evidence. Seeing both case IDs and both layers separately can conceal a missing pair. Retain failures, missing setup and conflicting receipts. Rejoin an active job by original identity before any retry. If the runner cannot establish a pairing, reconcile explicitly or leave it open.

Keep actor, surface, revision/build, environment and observed outcome together for each case. Separate passes on different builds cannot prove a combined journey. When `main` or the branch moved, use the repo's landing drift receipt or `finish-feature`'s `evidence-diff.mjs` (when active) to preserve valid proof on unchanged inputs/layers (`SAME_COMMIT`/`IDENTICAL_TREE`/unaffected layers where policy permits) and refuse claiming the candidate verified from invalidated proof. Before marking a row blocked or requesting a waiver, check whether an automated or synthetic actor/recovery test can prove the contract; disclose only the genuinely blocked interactive layer and never report an admin/same-user run as proving an invited or restricted role. Name what remains unobserved on the target.

For a lost reply, check both sides of commit. After commit, verify the original effect occurred exactly once without an unauthorized disclosure or second write. Before commit, verify recovery respects current authority. While the outcome is unknown, reconcile before any retry. Exercise these cases with controlled fixtures, never by replaying an unresolved real operation.

## Select a retry

Use existing guarded filters to extract affected IDs. Check linked outcomes when a summary hides lower-priority failures. Reconcile stale or ambiguous evidence, pending jobs and cleanup before suggesting a live retry. Keep every unresolved obligation open.

- Diagnose the first actionable failure. Before blaming defaults/caches or writing a workaround, inspect effective runtime configuration, served build identity, or the measured bottleneck first. Isolate pre-existing base failures via a clean base control without widening scope. Group only supported common causes. After repair, select the failure, affected neighbors and checks that never ran or lost proof. A missing assertion needs new proof.
- Check what the selector actually launches, including whole classes, files, fixtures and teardown. Prefer a focused reproducer when it changes the next decision. If a due qualifying run covers the same work more cheaply overall, run it once. Preserve separately required invocations.
- Reuse unaffected valid results where allowed. Widen for changed dependencies, uncertain impact, new risk or mandatory gates. Reconcile named outcomes per attempt. Return material discoveries to the plan owner.
