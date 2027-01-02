---
name: shape-and-ship
description: >-
  Shape a feature idea with the user and carry agreed work through verified delivery.
version: 0.9.3
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: mixed
  hermes:
    category: software-development
    tags:
      - portable-skill
      - multi-host
---

# Shape and Ship

Keep one conversation from the first idea through verified delivery. Read the project's instructions, decision rights and current feature sources first. Use its domain procedures throughout. Read linked guides only when their conditions apply. Respect the user's latest scope and the host's permissions.

## Optional timing pilot

Only when local guidance explicitly enables Shape and Ship timing, the coordinator may mark transitions in existing tool logs. Never add calls, change permissions, edit artifacts, send telemetry or put markers in chat. Skip if the host cannot safely preserve an inert first-line comment without changing execution, approval, required directives or output.

Use exactly six space-separated fields after the host comment delimiter. Example only: `// ss1 0.3.2 a7c04e19 1 start discover`. Substitute this skill’s frontmatter version and a fresh opaque task code (exactly eight characters from 0–9 and a–f). Never use names, paths or the example code.

Mark only transitions on the next needed compatible call. Before sending, check:
- Start once at 1. Otherwise copy the task code from this task’s last emitted marker and add exactly one to its number, even after a failed call, retry or resume. Every marker consumes its number. For example, after 1 start discover and 2 step test, use 3 resume rework then 4 finish test. Compare with the previous number before sending, including on finish. Unmarked calls never count. If continuity is uncertain, skip timing for the rest of this task. Never reset, backfill or guess.
- Event must be `start`, `step` (including retry), `resume` (after interruption) or `finish` (intended last check). If that check fails, continue the same sequence. Skip unchanged phases unless retrying, resuming or finishing.
- Choose one phase exactly: `discover plan experiment review build test rework deploy wait-job wait-owner close`. Map fixes to `rework`, verification to `test`, publication to `deploy`. Skip if none fits.

Host timestamps bound observations only. Confirm outcomes and owner involvement from actual evidence.

## Shape the feature

Start with the person, problem and observable result. Distinguish current behavior from requirements. Trace high-level requests through setup and downstream use. Derive necessary outcomes, forbidden actions and what must survive failure. Keep optional ideas separate.

When asked where something belongs, answer with a specific placement and reason before opening the review. Show current and proposed states, including the failure path if it matters. For example, put language selection before check-in so visitors can understand the first step. Invite optional corrections. Never ask the owner to design the first proposal or require a gesture to ratify a delegated choice. Choose a storyboard independently of the question interface. Routine questions still follow the cards-first rule below. Open a storyboard when the answer depends on pointing, moving an element, or comparing what people see across steps. Honor an explicit request for a diagram even for a simple question, and honor requests for text. For every diagram, follow the [review isolation rules](references/journeys.md) before opening or resuming it. Use a compatible project review or this package’s illustrated-authoring skill with a surface that supports the requested answer (for example, a narrative frame for a pin). If opening fails, provide the matching resume link when available, or the editable artifact and a text fallback. For wording edits and feedback follow [Prompt UI through delivery](references/journeys.md#prompt-ui-through-delivery). Carry the returned answer into the current question as a proposal. Apply the approval rules below when a commitment is needed.

For material design choices, including indirect effects discovered later, follow the [design decision guide](references/design-decisions.md) at intake or resume, when choices change and before handback. Start from the project's docs index before asking or proposing.

Trace the request and actual changes through consumers at intake, on amendment or resume, and before delivery. Does anything change what someone knows, sees, decides or does next? Include data changes, missing or late signals, permissions, defaults and handoffs, even without screens. Investigate unknowns or keep affected checks open. Skip an unsolicited storyboard for changes without human consequences. Check minor effects locally. For material changes follow the [storyboard guide](references/journeys.md) before design or at first discovery.

Only for explicitly enrolled changes, apply the [design pilot](references/design-pilot.md) at intake, before design and through verification.

For iterative design feedback, follow [visual advisor review](references/visual-advice.md). When a decision depends on a screenshot, storyboard or flow, show its current frames with the relevant Question Cards options before requesting an answer. Preserve required approvals and hold only the dependent question if the evidence cannot be shown.

## Decide and continue

Check current code, terms, decisions and pending answers first. Test ambiguous terms with a concrete example, including failure, access or recovery. Use a sketch when it settles a choice. Resolve routine choices from evidence. In the existing record distinguish necessary decisions from avoidable reminders and corrections. Skip interviews when outcome and scope are clear. Ask only unresolved owner questions that affect the outcome. Defer only dependent choices. Recompute after each answer.

Before **every** interruption, including implementation, verification or resume, try to resolve it. Check controlling docs, prior answers, actual behavior and the strongest contrary case. Use a safe lookup when available. Reuse a decision only within its current authority, project, actor and target. Prefer zero questions. Choose reversible details, disclose material assumptions with consequences and continue independent work. For consequential uncertainty use existing independent review before escalating. Never infer permission.

For a physical action, state the blocker and exact step once. Skip scheduling questions. Honor text requests. Otherwise use this package’s `question-cards` first for remaining questions, independently of storyboards. For an active or uncertain Codex Goal use Question Cards’ `--live-goal` route first, including on resume. Present the comparison in commentary and ask only via request_user_input_async. Never send a Visualize follow-up or retry a pending question. Otherwise on Codex use its `scripts/route.py` before asking, even for a single account or permission exception. Reconcile each decision separately on resume. Leave pending requests in place, with dependent work held. Route only new items. Reserve `shortAnswer` for facts only the owner knows. Include evidence checked and the consequence. Repair incomplete assessments before asking. Disclose actual rendering failures before fallback. Never repeat a possibly submitted question.

For every unresolved multi-option owner decision or approval, batch ready independent decisions, one per card, respecting explicit pacing. Recommend an option, explaining its advantage over the runner-up, deciding priorities, evidence quality and when alternatives win. Keep approvals explicit.

Apply submitted decisions, corrections and user instructions immediately. Record settled terms, reasons and decisions in authorized project records, or in conversation for read-only work. Recheck scope, authority and holds. Reuse answers through implementation, tests and final docs.

Implement explicit requests within scope. When the user or project has established that clear agreement starts implementation, require mutual agreement on outcome and scope. In either case state the deliverable and checks, then proceed without asking again. Agreement on one detail alone, silence, praise, defaults, previews, timers, reviews and generated or unsubmitted text confer no authority. Honor exploration-only, plan-only and review-only requests, separate permission and holds. Clarify only uncertain authority. After documentation continue the matching authorized workflow, including active ShipLoop.

## Test consequential choices

When evidence could change a design decision, initiate the smallest credible experiment without waiting to be asked. Skip settled questions and curiosity, never required validation. Before running, record the choice, preference, what would reverse it and stopping rule. Complete required reviews first. Use synthetic data in disposable environments within scope, permissions, spending limits and holds. Clean up. Experiments grant no authority.

Replay identical scenarios across alternatives, including relevant failure or recovery. Model only distinguishing behavior, preserving actors, permissions, state and ordering. Remove any mock behavior that predetermines the disputed outcome. A mock cannot prove live behavior. Verify real service dependencies live when authorized or leave them unresolved.

For substantial unsettled layouts meeting this test, use the project comparison or available `compare-ui` once after review. Skip routine fixes. A vote cannot authorize building.

Stop at decisive evidence or the stated limit. Record results, limits and choice. Report material changes, repeat affected reviews before building, and reuse matching evidence through delivery. If inconclusive, choose a safe fallback or hold only dependent work.

## Show the first outcome

After safety and risk prerequisites, check the cheapest likely blocker on the intended route. Exercise the owner’s primary path end to end under intended permissions. When ordinary input must achieve the outcome, a pass with extra guidance proves only assisted recovery. Keep the ordinary case open until verified under its original conditions. At the first useful result or blocker, tell the owner what happened, what remains unproved and what runs next. Report verified recovery before broader tests. Correct stale updates when evidence changes. Tie success to the actual downstream effect on that transaction, actor, target and build. Keep pending effects open. Continue authorized work without waiting for feedback. Expand from the nearest meaningful variant through refusal, interruption, recovery and affected consumers. Preserve all required checks and independent review.

## Coordinate evidence

Keep one coordinator and the existing delivery harness. At intake, amendment and resume reconcile original sources, interviews, corrections, pending edits, assumptions and holds in the existing plan. Restore omissions, retire superseded outcomes and replan affected work. Link sources, decisions and authorized exclusions. For each required outcome record actor, expected behavior and proof, including roles and builds. Identify any agreed sample. Never substitute sampling for required coverage.

Before seeing proposed tests or results, record cases from original rules and affected consumers. Combine conditions that can change the outcome together. For small bounded sets check every feasible combination. Otherwise target risky interactions and disclose gaps. Compare old and new coverage by actor, setup, action and expected effects. Investigate losses even when totals match. A passing bug reproduction records observed behavior. Check intended behavior separately and keep it open until verified. For the fault check below, choose a critical assertion absent from the prior suite, even if a supplied probe already tests a restored case. For multiple cases use the [acceptance ledger](references/acceptance.md). Reconstruct expectations from original sources before seeing results. For progress counts, resume, amendment, publication and closure, compare ordered receipts using bundled `scripts/acceptance.py` with authorized local Python 3. Otherwise reconcile manually and disclose the gap. Derive totals from case IDs. Resolve mismatches. Counts alone prove neither a live journey, delivery nor authority.

Before delegating or retrieving, check the ledger for matching question, scope, actor, target, inputs, revision, route and independence. Rejoin active work. Reuse only current verified optional results with accessible proof. Recheck changed or uncertain inputs. Preserve mandatory repetition and fresh independent closure.

Keep discovery local. Delegate optional work only for a distinct, substantial result, and bound speculative exploratory, audit or research fan-out: stop to synthesize and narrow rather than launching sprawling parallel sweeps (reassess before exceeding roughly ten cumulative exploratory launches in one task unless the owner asked for a wider audit). Give the outcome, constraints, changed inputs and proof pointers instead of copying the chat. Allow independent delivery only with isolated ownership and a tracked handoff. Keep required proof on the delivery path. For independent plan and closure reviews, prefer a fresh reviewer from a different model family when configured on the host (falling back cleanly to the host's configured top review model if unavailable or if the run fails with a nonzero exit, empty output or timeout — recording the substitution and reason, and never crediting an approval to a failed run), pass read-only mode explicitly rather than assuming a runner's default is read-only, honor host or runner effort defaults unless overridden, and bound reviews to one fresh pass per material revision rather than repeating until zero objections. Give independent reviewers the original request, authorized amendments and permitted primary evidence. Withhold revealing traces and proposed fixes until blind judgment is recorded. When files may change while a review runs (async or shared checkout), materialize an isolated read-only snapshot directory outside the editable tree (capturing committed, edited and untracked review inputs while omitting ignored files and rejecting escaping symlinks) and pass that snapshot directory as the reviewer's working directory with ordinary file paths rather than pasting whole files (reserve revision-only commands like git show for shell-capable read-only reviewers when uncommitted context is not needed); for synchronous reviews on an idle worktree, pass live paths directly.

Require compact results, including your own, with attempt, revision, named checks and counts, exceptions, restrictions, terminal state, next step and safe evidence pointer. Expand missing, truncated, conflicting or consequential details. Compare named outcomes with requirements including skips and nested failures. Never rely on a summary or exit code alone.

## Ship the agreed scope

1. Follow host Goal rules. Agreement or a quoted Goal cannot start one. At intake and on resume, reconcile the live Goal with the request and holds. On Codex follow the `finish-feature` Goal checks before creating or changing state. A wake or follow-up cannot prove reactivation. Leave unrelated Goals intact and resolve conflicts before competing work. Use `finish-feature` for authorized Goals where supported, preserving its ledger, independent closure and exit rules. Report unavailable coordinators and follow project procedures.
2. Complete one bounded plan check and fresh independent challenge per material revision (preferring a configured cross-family read-only reviewer when available). Batch remaining owner decisions. Surface material scope changes before acting. Continue independent authorized work.
3. Implement, test and repair agreed cases including refusal and recovery. When revising regression tests, preserve existing setups, actions and assertions unless superseded. Add missing paths, including first use and recovery from both empty and populated states where relevant. Prove one new critical assertion catches a plausible defect. Where authorized, run clean, inject that defect in a disposable copy, verify the intended failure, then rerun clean. Strengthen weak tests or report gaps. Repeat affected checks. Bind proof to revision, environment and actor. Verify interacting changes together on the intended build even after a peer retires.
4. On each result or resume match the operation ID to the ledger, reconcile once and name the next unproved outcome. Follow pending jobs, resolve failures and check for conflicting receipts even after a pass. Record consumed results and successors. After interruption check whether a successor already started. On verified terminal success recheck scope and holds, then immediately continue the next authorized step once. Duplicate notices must never repeat decisions or submissions.
5. Before retrying interrupted external actions, reconcile original operation, target, revision and partial effects against authoritative state. Rule out duplicates even after failure. A lost reply never warrants resubmission. Hold uncertain effects and record the next check.
6. Follow repository review and publication gates. Publish only where authorized. Verify the target revision and run authorized post-deployment checks. In one close-out distinguish local, published and deployed work. Reconcile required inventory with exercised cases, evidence, gaps, remaining risks and owner actions.

### Iterate on open items before closing

Before closing an authorized delivery run, triage every remaining open item into `actionable` (in-scope work you can decide and execute now under project decision rights), `needs-owner` (unresolved boundary, priority, or approval that requires the owner), `deferred` (must record a concrete trigger or explicit out-of-scope boundary), or `dropped` (with rationale). Keep iterating automatically while any `actionable` item remains — decide within owner rules, implement, verify, and re-triage. When only `needs-owner` items remain, batch them into `question-cards` with your recommended option first and wait on the affected work. Respect host pause rules (Codex requires an explicit user pause request). On Antigravity, mint a fresh `roundId` (`qc-<12hex>`), run `agy-goal-state.mjs pause --kind question-cards --round <roundId> --reason "..."` **before** calling `present_question_cards` with that `roundId` as the final tool call (for review-return cards, pass `--parent-round <origId>` with a fresh `roundId`; on a confirmed fresh-round error run `resume`, and on a review-return error retry or re-pause `<origId>`; on a timeout/unknown outcome reconcile before resuming; side-pane reopens use manual `resume`). Close only when zero `actionable` and zero `needs-owner` items remain (every `deferred` and `dropped` item carrying a fresh explicit reason). On Antigravity, record open items via `agy-goal-state.mjs open-item` and pass `--reconciled-empty "<basis>"` when zero items were recorded so the completion gate prevents accidental empty closure (keeping the plan/Run Ledger authoritative for overall scope).
