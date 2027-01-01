---
name: plan-docs-review
description: >-
  Review any design spec, ADR/RFC, or implementation plan against the working
  repository's docs/ folder (use cases, anti-use cases, evidence/journals,
  architecture decisions, and specs) via an independent reviewer agent before
  approval or execution. Counter-proposes an aligned plan citing exact
  misalignments and surfaces explicit spec-override and spec-addition options.
version: 0.2.10
author: local-skill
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
      - plan-review
      - architecture-review
      - specs
      - portable-skill
---

# Plan Docs Review

Check any non-trivial design spec, RFC/ADR, or implementation plan against the **working repository or active worktree's `docs/` folder** as a pre-approval / pre-execution gate.

**Core principle:** Advise and default to delegating the review to a **fresh, strictly read-only independent leaf reviewer agent** so it inspects raw documentation and code cold rather than defending the author's assumptions. Findings, counter-proposals, and spec-override options go to the owner—never silently edit `docs/` or override settled specs without explicit human approval.

## Package Binding (`SKILL_ROOT`)

Resolve `prompts/...` and `references/...` relative to `SKILL_ROOT` (the parent directory of the selected, loaded `SKILL.md`), **never** relative to the user's project `cwd`.

## When to Run & When to Skip

- **Run at the pre-approval / pre-execution gate** (and re-run only when scope, behavior, or architecture materially changes—do not re-run on every minor drafting edit or read-only explanation request).
- **Docs Discovery Scope:** Target `<repo-root>/docs/` in the **active working repository or git worktree**. If `docs/` is absent, check `doc/`, `adr/`, `architecture/`, `specs/`, `rfcs/`, or root `SPEC.md` / `ARCHITECTURE.md` / `SECURITY.md`. If none exist, still run or emit `No-Docs-Found` with checked paths—never return a silent `Aligned` pass.
- **Skip (`Skipped — Mechanical / Non-Behavioral`):** Purely mechanical refactors, formatting, renames, or typo fixes of any size that introduce zero behavioral, API, security, data-model, or architectural changes. State the skip reason explicitly.

## Strongly Advised Execution Mode — Independent Reviewer Agent

Always advise and default to delegating the review to a **fresh, strictly read-only independent reviewer agent** (never an isolated worktree cut from `main` that hides uncommitted plan/doc changes):

- **Hosts with explicit subagent model selection:** Pass the host's judgment/review model tier explicitly (avoid implicit default inheritance if the host defaults subagents to a lighter tier or denies unnamed spawns).
- **Cross-family preference & explicit read-only invocation:** When the host has a configured reviewer from a different model family, prefer it over same-family review (falling back cleanly to the host's top review model if unavailable or if the run fails with a nonzero exit, empty output, or timeout — recording the substitution and reason and never crediting an approval to a failed run). Pass read-only mode explicitly on external review runners rather than relying on defaults, honor the runner's default review effort unless overridden, and run one bounded pass per material revision rather than looping until zero objections. When files may change while a review runs (async or shared checkout), materialize an isolated snapshot directory outside the editable tree (capturing dirty edits and untracked files, omitting ignored files, and rejecting escaping symlinks) and point all path placeholders (`{{REPO_ROOT}}`, `{{DOCS_DIR}}`, `{{PLAN_INPUT}}`, `{{DESIGN_INPUT}}`, `{{EXTRA_REPO_CHECKS}}`) into that snapshot directory; pass live paths directly on an idle synchronous worktree.
- **Fallback when subagents are unavailable:** If spawning an independent agent is impossible in the active environment, execute `prompts/review-plan.prompt.md` inline, prefix the report with `[Self-Review Fallback — author context]`, and never claim independent review.

## Repo-Native Check Precedence

If the working repository defines its own dedicated plan/design check skill or prompt (for example `.claude/skills/use-case-check/` + `docs/foundations/plan-check.md` or `design-check.md`):

1. **Run ONE combined review** per material revision. Include the contrarian challenge in that assignment when requested. Preserve any separately required independent opinion and fresh closure review.
2. Pass the repo-native check path in `{{EXTRA_REPO_CHECKS}}` and any implemented design doc path in `{{DESIGN_INPUT}}` so the repo-native check runs as primary, appending the `plan-docs-review` delta sections (`Counter-Proposed Plan`, `Override & Spec-Update Package`, `Spec Additions`).
3. If the repo specifies an evidence output path (e.g., `docs/evidence/foundations/<YYYY-MM-DD>-<name>-plan-check.md`), the **orchestrator** (not the read-only reviewer) writes the returned report to that path in the active worktree.

## Procedure

1. **Collect minimal inputs in parent (keep parent reads minimal):**
   - `<repo-root>`: exact working repo or active git worktree path.
   - `<git-head>`: `git -C <repo-root> rev-parse --short HEAD` plus dirty/uncommitted status (if parent lacks shell access, pass `Resolve via read-only inspection if available, else note uncommitted workspace`).
   - `<docs-dir>`: `<repo-root>/docs` (or fallback spec locations).
   - `<plan-input>`: **file path** whenever the plan exists on disk (pass inline text only for short unsaved plans).
   - `<design-input>`: path to the design doc the plan implements, if applicable, else `None`.
   - `<extra-repo-checks>`: paths to any repo-native plan/design check prompts, else `None`.
   - *Leave full `docs/` discovery to the leaf reviewer* so the parent context stays clean.

2. **Render `prompts/review-plan.prompt.md`:**
   - Read `<SKILL_ROOT>/prompts/review-plan.prompt.md`.
   - Verify the template contains only the known placeholders (`{{REPO_ROOT}}`, `{{GIT_HEAD}}`, `{{DOCS_DIR}}`, `{{PLAN_INPUT}}`, `{{DESIGN_INPUT}}`, `{{EXTRA_REPO_CHECKS}}`) **before** substituting user text (never scan substituted plan bodies for `{{...}}`, which breaks plans containing template syntax).

3. **Dispatch to the fresh, strictly read-only leaf reviewer agent:**
   - For standalone review, pass only the rendered prompt (no leading summary or author defense).
   - When combined with a staged independent review, defer the entire rendered prompt, including any inline plan, until the same reviewer has derived cases from the original sources. Supply it at reconciliation by deferred path or follow-up. Keep one reviewer and one report. A self-review fallback cannot satisfy a requirement for independence.

4. **Present the structured review (matching Sections 1–6):**
   1. **Provenance & Docs Inspected** (including `Reviewer mode: independent-subagent | [Self-Review Fallback — author context]`, commit, and sliced/full doc ranges inspected)
   2. **Verdict**
   3. **Misalignment Findings** (ranked Critical → Major → Minor, distinguishing overridable policy decisions from non-overridable empirical facts and security invariants)
   4. **Counter-Proposed Plan**
   5. **Override & Spec-Update Package**
   6. **Spec Additions**

5. **Apply Owner Decision & Update Specs:**
   Ask the user to choose (and in **autonomous/headless runs**, **halt and surface** any required settled-spec override rather than self-approving):
   - **(a) Adopt the Counter-Proposed Plan** (+ any agreed Spec Additions).
   - **(b) Move forward with the original plan** by approving each specific **Overridable Policy Decision** by ID (and, for any `Non-Overridable Without Explicit Security Boundary Amendment` invariant, explicitly naming that `AUC-*` / invariant ID and its accompanying guard/test updates; empirical platform facts `SF-*` cannot be overridden without new spike counter-evidence).
   - **(c) Hybrid** (explicit per-finding selection).

   Only after explicit human approval, apply updates to `<repo-root>/docs/` following `<SKILL_ROOT>/references/override-and-spec-update.md`.

Host capabilities & install paths: `references/host-matrix.md`.
