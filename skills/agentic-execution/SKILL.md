---
name: agentic-execution
description: Decide what to keep in the main session and how much context to delegate for complex work. Use for delegation boundaries, effort selection and compact evidence handoffs.
version: 0.1.0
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

Consider delegating when at least one is true:
- the task has multiple separable areas of investigation or implementation
- the task is risky enough to need independent review
- the codebase area is unfamiliar
- the user asks for deep, agentic, parallel, autonomous, or thorough work
- a plan, diff, or final answer would benefit from adversarial review

Keep quick checks and small edits local. For optional work, delegate only when isolation, parallel progress or compacting a large investigation justifies startup and repeated reading. Reuse valid evidence first. Combine related questions sharing the same inputs. One worker can be enough.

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
- Do not add new MCP servers, dependencies, or credentials as part of agentic execution unless an evidence-first recommendation justifies it.
- Prefer read-only agents for investigation and review.
- Treat subagent output as evidence, not authority.
