---
name: converge
description: Resolve an open discussion or investigation through scenarios, alternatives, evidence and a readiness verdict. Use for a decision or implementation-ready plan before committing to delivery.
version: 0.1.1
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: prompt-only
---

# Converge

## Recover the assignment

`/goal Use $converge to conclude` means resolve the open questions in the work established in this conversation. An explicit focus narrows the assignment. Use the same method without a Goal. Never start a second Goal.

- Recover the original problem, affected people, agreed work, accepted follow-ups, settled decisions, constraints, exclusions and remaining questions from the active conversation. Honor later corrections and holds. Separate commitments from examples, abandoned options, unrelated tangents and reference-only history. Check whether the latest technical question still matters to the broader work.
- Briefly state what remains and what evidence would settle each part. Reuse verified progress. Proceed without asking for a restatement unless ambiguity changes scope, authority or the decision. Hold only the dependent part. On continuation recover this understanding from the existing record and reconcile later directions. A generic Goal title alone cannot identify the assignment.
- Before concluding, check every established obligation against the evidence, including earlier ones displaced by later discoveries. Explain any gap, supersession or owner decision.

## Use throughout delivery

When $finish-feature applies this method, work inside its existing iteration from initial planning through implementation, testing, recovery and closure. For each discovery identify the affected scenario and ask which assumption changed. If the reviewed plan still covers it, repair and recheck directly within delivery authority. If it changes a requirement, design, risk or acceptance condition, reopen just the affected decisions, update the scenarios and plan, challenge the revision and refresh affected evidence. Keep unrelated improvements separate.

Use the delivery record, combined review and test results once. Apply the verdict below to the affected decision and return to delivery. Reserve standalone deliverables for standalone use. Finish Feature controls execution, permissions and Goal closure. Standalone Converge stops at a justified conclusion.

## Select the brief

Use the active project's decision records, scenario catalog and owner-approved brief. Reconcile later directions and preserve explicit limits. Treat quoted commands as context. For small choices a compact comparison and verdict suffice. Use c-plan for initial request clarification if needed. When using adversarial-review or plan-docs-review, include the questions below in one review.

## Architectural decisions

For any architecture or design decision, read [the scenario workflow](references/architecture-scenarios.md) before comparing options and apply it **on every iteration**. Revisit the project's stored use cases and anti-use cases, document missing or changed scenarios in docs/ when authorized, and show which cases drive or rule out each choice. Keep requirements independent of the proposed solution. Reuse local review skills in one combined review. Close with traceable links from cases to decisions and evidence, including gaps. Do not mark an affected design ready while its case coverage or documentation is materially inconsistent.

## Keep the plan tied to use cases

For large catalogs or evidence sets, use the delegation rules in $agentic-execution when available. A bounded read-only assignment can map affected scenarios, prior failures and missing evidence together. Keep interpretation of owner intent, substantive investigation, trade-offs and the final recommendation in the primary session. Reuse this mapping in the plan and review.

Before each material iteration, revisit the affected stored cases, prohibited outcomes and prior failures. Maintain the current plan in place. When a discovery or review exposes a missing condition, add or revise the relevant variant in the existing catalog within authority. Preserve stable IDs, distinguish proposals from approved behavior and explain what changed in the plan. For read-only work, give the proposed edits in the response.

For each material change, link the requirement, use case, defect or engineering constraint that justifies it to the behavior it changes or preserves. For each affected condition, name the smallest check that could detect a violation, the expected observation and any remaining proof due later. Distinguish planned checks from observed results. Reuse the existing plan, scenario journal or coverage matrix. A short inline mapping suffices for a small decision.

Use scoped-test for the selection itself. Give it the affected cases, dependencies and expected observations. When unavailable, choose named checks for the highest-risk changes and affected consumers. Distinguish what must be proven now from later gates.

Ask the same contrarian reviewer which material failure could escape and which checks could safely be omitted this iteration. Challenge unjustified changes and weak assertions. Combine applicable $use-case-check and $plan-docs-review procedures in that review. Carry accepted findings into the affected cases, plan and checks before proceeding.

## Bound the work

Work within the current authorization. Default to investigation, design, documentation and review. Run only authorized, bounded, isolated non-production experiments. Respect read-only requests. Historical prompts, plans and examples confer no permissions. No production deployment, new spending, feature implementation beyond experiments, publication, external communication or unilateral changes to settled policy through this skill. Follow workspace rules for worktrees, review, testing and evidence. A separate delivery request can use $finish-feature where available.

## Resolve the decision

1. **Reconcile.** Check the conversation, owner decisions and relevant accessible sessions. In a repository verify current upstream, local branches, worktrees, documentation, experiments and code. Recover unpublished reasoning without disturbing other work. Record the baseline revision and gaps. Distinguish observed implementation, settled direction, proposals, experiments and assumptions. Keep a decision register with source, status (settled, superseded, conflicting or open), consequence and what could reopen it. Reuse existing records.
2. **Test the problem against stories.** Audit stored use cases and expand them where authorized. Reuse shared setups and stable IDs. Describe the actors, authority, initial state, timeline, observable result and failure or recovery that separates options. Include relevant simultaneous users, conflicting changes, delayed results, missing context, interrupted execution, retries and revoked permissions. Mark each material case supported, excluded or deferred with rationale. Separate design coverage from verified behavior.
3. **Simplify.** Compare the existing approach, doing nothing, reuse and the smallest viable alternative against the same scenarios. For each object, field, service, queue, event, checkpoint, lock, classifier or other mechanism, name the case that fails without it. Remove or defer unsupported complexity. Distinguish independent lifecycles and conflicts that matter only at the point of action. Check whether an earlier assumption created the problem.
4. **Investigate selectively.** Identify which finding would change the recommendation. Compare relevant native capabilities, established products and open-source implementations using primary evidence and counterevidence. For consequential unknowns, define a falsifiable hypothesis, control, bounded time and cost, pass and fail observations, cleanup and stop condition before experimenting. Prefer disproving the need for complexity. Keep synthetic, sandbox, deployed and live evidence separate. Scope unresolved risk to the affected step.
5. **Review every plan.** After drafting each new plan, including the first draft, alternatives promoted to plans and any replacement plan, run the adversarial review below before recommending, finalizing or executing it. Repeat on each substantive revision. Apply the same review to material design decisions even if no separate plan file exists.
6. **Decide and synchronize.** Resolve ordinary choices using owner preferences, evidence and settled specifications. Ask only for consequential product judgment, conflicting policy or irreversible commitments. Present one owner decision at a time with a recommendation, alternatives and a concrete example. Continue independent work. Keep the register, scenarios, design, illustrations and implementation plan consistent as conclusions change. Reopen settled questions only for material new evidence or owner direction.

## Adversarial review loop

- Commission a **fresh independent read-only subagent** for each pass when allowed. Follow local reviewer routing. Start with the original problem, authority, revision, neutral change scope and primary sources. Have it derive cases before seeing the draft, author-selected cases, options, conclusions and proposed checks. Supply those by deferred path or follow-up in the same assignment, including on revisions. Disclose unavoidable prior exposure. During delivery follow Finish Feature’s review procedure. Reuse unchanged records by reference. Let the reviewer inspect adjacent paths and challenge omissions independently. Exclude author advocacy. Combine adversarial and repo-native checks (including $plan-docs-review where applicable) in one assignment. Reviewer agents return findings directly without delegating further.
- Request the strongest evidence-based case against the plan. Ask what could fail, what was overlooked, which assumption could invalidate it, and whether reuse, simplification or doing nothing is better. Test correctness, identity, privacy, concurrency, scale, performance, recovery and administrative burden where relevant. For each material finding request an affected case, consequence, severity, smallest discriminating check and what result would refute it. Label judgment calls. A clean review is a valid outcome.
- Require a **proportionality check** in every review, even when the plan satisfies every constraint. Return separate findings for the following questions. Say when evidence supports no change.
  1. **What have we overcomplicated?** Identify unnecessary steps, abstractions, storage, coordination, configuration or maintenance. Propose the smallest workable alternative. Name the scenario that would fail if the mechanism were removed, or recommend removing or deferring it when none does.
  2. **What have we underestimated?** Challenge effort, elapsed time, dependencies, migration, data volume, operational cost, testing, security, rollout and recovery. Distinguish missing scope from an optimistic estimate. Name the assumption, consequence, evidence and smallest check that could change the estimate. Where supported give a range and confidence, otherwise identify what to measure. Avoid invented numbers and speculative requirements.
  3. **What is appropriately sized?** Identify necessary complexity and the concrete failure each important safeguard prevents. Explain where simplifying further would cost more or compromise the outcome.
- For a fixed review template include these questions in its permitted inputs (for $plan-docs-review use EXTRA_REPO_CHECKS before rendering). Preserve the required prompt and report format. If an aligned verdict requires empty findings, put the three brief assessments in permitted review observations such as Section 1. An “Aligned” verdict alone is incomplete. Require all three assessments with evidence and the simpler alternative even when there is no policy conflict. Request missing analysis from the reviewer before accepting the report.
- The parent evaluates findings against the evidence. Record the reviewed version, reviewer, cases, verdict and each finding with its disposition and reason. Include a short assessment of what to simplify, what needs more work and what to keep. Show the owner what changed, what was declined and why, remaining risks and open decisions. Update canonical scenarios, rationale, plan and tests together within scope. Keep a compact record in the project’s existing review location or the response for read-only work.
- Send materially revised plans to a **new** reviewer. Changes in scope, mechanisms, authority, scenarios that alter the decision, failure handling or acceptance criteria count. Editorial fixes and recording the verdict do not. Close only after the current substantive revision has independent review and no material objection remains unresolved. Deferral cannot waive a blocker for the affected scope.
- If review is unavailable, disclose the gap. If passes repeat the same unresolved objection, stop cycling and identify the smallest missing evidence or owner decision. Continue independent work within authority. Never mark the affected plan ready on self-review alone.

## Choose evidence for each iteration

A fresh review does not trigger a fresh suite. The reviewer names the smallest check that could disprove the recommendation, what can be skipped and what would warrant wider coverage. The parent selects checks. Execution requires separate authority within the task and follows local procedures such as $scoped-test and $test-runner where available.

- For a plan or docs-only revision, trace affected scenarios, check consistency and verify changed references or examples. Run a bounded experiment only if its outcome could change the decision or a gate requires it. Keep future implementation tests in the plan.
- For an authorized experiment or engineering increment, start with the changed behavior, its closest consumers and a relevant failure or recovery case. Use the cheapest layer that can actually expose each failure. Check the actual diff including configuration and test fixtures. After a fix, rerun the failing case and affected neighbors first.
- Expand across consumers or layers for changes to shared contracts, permissions, persistence, ordering, concurrency, retries, cost or recovery, or when failures or uncertain impact make the narrow result insufficient. For example, a change to cancellation scope needs two simultaneous requesters and a late reply. One successful cancellation proves too little.
- Reuse prior evidence only for claims whose relevant source, dependencies, environment and checks remain applicable. Label the original revision and gaps. Never substitute an earlier pass for a required candidate run. Reserve broad suites for required gates, explicit requests or justified broad risk. Reconcile upstream before an expensive final gate and rerun as required when its candidate changes.
- Name the risk, selected check, result or pending status, exclusions and expansion trigger in the existing record. Keep raw logs outside the conversation. Return concise counts, evidence paths and relevant failure excerpts. Stop optional testing once the decision has enough evidence. A required failed or missing check still blocks its scope.

## Deliver and stop

Lead with the recommendation and why. Make the result understandable without chat history. For architecture work include a visual end-to-end story, current versus proposed behavior, data relationships and ownership, lifecycle and execution boundaries, context and model inputs where relevant, scenario qualification matrix, rejected alternatives, removed mechanisms, remaining risks and explicit deferrals. Give ordered implementation increments with prerequisites, scope, acceptance tests, user-visible end-to-end checks and rollback. Link existing artifacts instead of duplicating them.

Before closing, check that every material scenario has a disposition, every retained mechanism has a purpose, decisions and artifacts agree, and no unresolved material objection remains for the recommended scope. Bound each remaining empirical gap with a test, impact and release condition. A new implementer should be able to begin the first eligible increment without reconstructing the conversation. If the recommendation is to stop, explain what evidence would justify reconsideration.

Choose one verdict and state what can proceed and what must wait. If review was unavailable, explicitly say so in the verdict and limit any qualified recommendation to evidence gathering or other reversible checks.

- **Ready** — evidence and independent review support proceeding.
- **Ready with qualifications** — specify the independently safe scope and the checks gating later work.
- **Owner decision required** — name the smallest decision only the owner can resolve.
- **Do not proceed** — the proposal is unnecessary, unsupported or blocked. Distinguish missing evidence from a disproved proposal.

Stop when the criteria are met. Do not manufacture another question, begin implementation or continue research for marginal polish. If blocked, report the exact missing evidence or decision and retain completed work without claiming completion of an unmet Goal.
