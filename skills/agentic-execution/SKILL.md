---
name: agentic-execution
description: Decide what to keep in the main session and how much context to delegate for complex work. Use for delegation boundaries, effort selection and compact evidence handoffs.
version: 0.1.3
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: prompt-only
---

# Agentic Execution

## Overview

The primary session owns user intent, scope, permissions, decisions, coverage, and completion. When another skill owns the workflow, apply the delegation rules here within its existing steps. Respect restrictions on delegation and preserve required independent reviews and execution routes.

## Decision Rule

Keep required independent contrarian reviews fresh and read-only. Prefer a different model family when configured on the host (falling back cleanly if unavailable or if the run fails with a nonzero exit, empty output, or timeout — recording the substitution and reason and never crediting an approval to a failed run), invoke external review runners explicitly in read-only mode rather than assuming their default is read-only, honor runner effort defaults unless overridden, and run one fresh pass per material revision rather than looping until clean. Their value is independent judgment. Count their cost and preserve their scope, isolation and designated route.

For optional execution, start with one capable permitted executor. Keep quick checks local. Reuse valid evidence and batch questions sharing inputs. Prefer existing scripts for deterministic collection, waits and reconciliation. Delegate a bounded investigation when isolation or reduced context justifies it. Parallelize independent work when the time saved warrants startup, repeated reads, coordination and integration. Check actual overlap before claiming a speedup.

## Cost per completed feature

Compare routes at equal scope, quality and required proof. Divide total cost across all attempts by accepted features. With zero accepted, report spend and no completion. Include parent, workers, independent reviews, retries, recovery, verification and cleanup. Count shared overhead once and disclose allocation. Report elapsed time separately.

When routing is discretionary, choose the lowest expected total cost among capable routes. Use available charges or estimate with the applicable model, tier and rates for uncached input, cache reads, cache writes and output. Count each unit once. A cheaper model can use more tokens and still cost less. Label estimates and unknown costs. When rates are unavailable, report usage without claiming monetary savings. Use existing records, without adding a metering step to every task. Keep even small supported net gains after maintenance costs. Prefer the simpler route when evidence is mixed.

## Context and effort

- Default to fresh context (for example, a new session without inherited history). Supply the prompt contract below with relevant decisions, scenario IDs, revision and evidence paths. Include only constraints needed for the slice. Inherit history only when permitted and essential to interpret intent that a short brief cannot preserve. Keep independent reviews fresh.
- Honor user choices, repository routing, fixed roles and recorded run settings. Where effort is discretionary, start at medium for bounded mapping, catalog lookup and routine implementation. Use high for ambiguous dependencies, subtle concurrency or permission failures, and difficult diagnosis. Preserve required judge and test-runner settings. Avoid raising effort for waiting or log volume alone.
- Ask for findings, supporting locations, unresolved risks and the next decision. Keep large inventories and raw logs in existing evidence locations. Inspect the relevant excerpts before accepting conclusions. Reuse a worker for related follow-ups where independence permits. Workers return gaps to the parent without spawning children.

## Apply the decision

Keep one owner per deliverable. Supply separate write scopes and avoid concurrent changes to the same files. Combine related questions in the required review. Verify references, reconcile disagreements and retain accepted findings in the existing plan. For actual background dispatch, parallel execution or dependency scheduling, use the host's existing mechanism or ask-agent, in-parallel or plan-dispatcher when available. Never start a second coordinator for the same work.

## Subagent Prompt Contract

When spawning a subagent, include only:
1. the exact task
2. exact files, commands, or docs to inspect
3. exact files it may edit, if any
4. the required decision, transformation, or artifact
5. the required output shape

Do not put overall workflow philosophy, downstream orchestration, or long background essays in subagent prompts. The parent agent owns orchestration.

## Cost And Safety Guardrails

- Keep subagent depth at one level.
- Stop fan-out if agents are duplicating work.
- Bound speculative exploratory, audit, and research fan-out: pause to synthesize and narrow rather than launching wide parallel sweeps (reassess before exceeding roughly 10 cumulative exploratory launches in one task unless the owner explicitly requested a broader audit).
- For async or shared-checkout reviews where files may change in flight, materialize an isolated read-only snapshot directory outside the editable tree (capturing dirty and untracked inputs, omitting ignored files, and rejecting escaping symlinks) and pass it as the reviewer's working directory with ordinary file paths instead of pasting whole files; for synchronous reviews on an idle worktree, pass live paths directly.
- Do not add new MCP servers, dependencies, or credentials as part of agentic execution unless an evidence-first recommendation justifies it.
- Prefer read-only agents for investigation and review.
- Treat subagent output as evidence, not authority.
