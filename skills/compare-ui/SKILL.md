---
name: compare-ui
description: >-
  Compare UI layouts side by side. Produce two independent drafts, check rendered task fidelity, and get a blind recommendation before choosing a design.
version: 0.1.0
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: prompt-only
  hermes:
    category: software-development
    tags:
      - portable-skill
      - multi-host
---

# Compare UI

Use directly to compare designs, or once during planning when the result could change a substantial layout decision. Examples include a new workspace, reorganizing a dense form, or deciding which information must precede an irreversible action. Skip automatic comparison for copy, token tweaks, isolated defects or implementing an accepted composition. Honor an explicit single-draft request.

## Before drawing

- Follow the calling workflow's authority and experiment review first. A comparison grants no product edits, deployment, purchases or permission to share private data.
- State the task, actor, unresolved choice, what would change the choice and when to stop. Freeze the same sanitized reference, synthetic data, copy, actions, permissions, constraints, required states and viewport sizes for both drafts. For new screens use the host shell and a task description. Identify the original separately when available.
- Predeclare A as the single-draft baseline. Keep the identity map, work paths and cost log private from the judge. Reuse a completed comparison only for the same decision, inputs, constraints and required independence.

## Run once

1. Start two fresh independent design sessions in parallel where available. Use the same permitted model, effort, time budget and [draft instructions](prompts/main.prompt.md#draft). Give each a separate disposable location and only the frozen brief. Use plain generation without extra design skills or style prompts by default. Explicit method comparisons vary only the requested factor. If parallelism is unavailable, use separate clean sessions sequentially and report it.
2. Inspect the actual renders at matching dimensions. Check required text, data, actions, hierarchy, state, overflow, clipped labels, overlapping or piercing edges, floating unconnected boxes, detached labels, text-on-fill contrast, orphan grid cards, typos in generated imagery, console errors, and failed network requests against the brief. Keep every attempt and apply the same single correction allowance. Reject a draft that hides a required warning or drops a control. Never reroll for taste.
3. For each screen, shuffle the two valid renders independently. Give a fresh read-only judge only neutral copies, the reference, task, rubric and [judge instructions](prompts/main.prompt.md#judge). Strip paths, labels and metadata revealing origin. Freeze the verdict before revealing names. Keep linked states of one flow together. Check consistency across screens before adopting any combination.
4. Return the comparison below and stop. A judge advises. Preserve owner decisions, required proposal review, real interaction and accessibility checks, and independent closure. Continue implementation only under the calling workflow's authority.

## Deliver

Show the original when available and both drafts side by side at equal scale, with full-size access. Give the choice per screen, the visible reason, trade-off, rejected or missing cases and whether the second draft changed the recommendation from A. Record the chosen layout and its observable acceptance checks in the caller's existing decision record when authorized. Never promote prototype files directly into production.

Include actual model and effort where observable, input tokens (cached subset), output tokens, elapsed time from first start through selection, and separate generation and judging totals including failures. Count overlapping time once. Mark unavailable measurements unknown. Do not infer charges or savings.

**Inconclusive:** If a session, renderer, independent judge or valid pair is missing, report the exact gap and show available evidence. Offer a manual comparison or retain the current design where safe. Do not claim an independent win. A tie preserves the accepted design if viable. Escalate only unresolved decisions that require the owner under the caller's rules.
