---
name: shape-and-ship
description: >-
  Shape a feature idea with the user and carry agreed work through verified delivery.
version: 0.4.1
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

Keep one conversation from the first idea through verified delivery. Read the project's instructions, decision rights and current feature sources first. Use its domain procedures throughout. Respect the user's latest scope and the host's permissions.

## Optional timing pilot

Only when local guidance explicitly enables Shape and Ship timing, the coordinator may mark transitions in existing tool logs. Never add calls, change permissions, edit artifacts, send telemetry or put markers in chat. Skip if the host cannot safely preserve an inert first-line comment without changing execution, approval, required directives or output.

Use exactly six space-separated fields after the host comment delimiter. Example only: `// ss1 0.3.2 a7c04e19 1 start discover`. Substitute this skill’s frontmatter version and a fresh opaque task code (exactly eight characters from 0–9 and a–f). Never use names, paths or the example code.

Mark only transitions on the next needed compatible call. Before sending, check:
- Start once at 1. Otherwise copy the task code from this task’s last emitted marker and add exactly one to its number, even after a failed call, retry or resume. Every marker consumes its number. For example, after 1 start discover and 2 step test, use 3 resume rework then 4 finish test. Compare with the previous number before sending, including on finish. Unmarked calls never count. If continuity is uncertain, skip timing for the rest of this task. Never reset, backfill or guess.
- Event must be `start`, `step` (including retry), `resume` (after interruption) or `finish` (intended last check). If that check fails, continue the same sequence. Skip unchanged phases unless retrying, resuming or finishing.
- Choose one phase exactly: `discover plan experiment review build test rework deploy wait-job wait-owner close`. Map fixes to `rework`, verification to `test`, publication to `deploy`. Skip if none fits.

Host timestamps bound observations only. Confirm outcomes and owner involvement from actual evidence.

## Ask for decisions

Use the companion `question-cards` by default for unresolved owner choices during shaping and delivery. Prefer the skill from the same package. This conversation remains the coordinator. Skip the interview when the outcome and scope are clear. Group all ready independent decisions in one round during exploration and delivery, one decision per card. Respect explicit pacing limits. Prefer inline cards, then the native picker, then text. If the companion is absent, apply the same decision rules here.

Explain how strongly you favor the leading option over the next best, which priorities decide it, how reliable the evidence is and when each alternative would win. Never infer consent from a default, preview, timer or review. After each reply or correction, update authorized project records as decisions settle. At intake and resume reconcile earlier interviews, pending edits, assumptions, corrections and acceptance cases with the original request and current sources in the existing plan. Reuse settled answers through implementation, tests and final documentation.

## Shape the feature

At intake, scope changes, resume and before delivery, trace the request and actual changes through consumers. Does anyone see, do, understand or recover differently, even through data, defaults, permissions or timing? Resolve uncertainty from sources or keep affected checks open. Skip storyboards for invisible work. Check minor visible changes locally. For material effects follow the [storyboard guide](references/journeys.md) before design or at first discovery.

- Start with the person, the problem and one observable result. For a clear build request, skip the interview and check any remaining design choices before building. For exploration, work through the decisions that could change that result.
- Check the code, vocabulary, current decisions and pending answers before asking. Distinguish what happens today from what is intended. If a term hides two behaviors, test it with a concrete case. For example, should muting a team alert silence it for one member or everyone? Show the consequence and recommend an answer. Defer only questions that depend on an earlier answer. Recompute the next round after each reply.
- Test the smallest useful scope against a failure, a permission boundary or a recovery case that matters. Use a sketch or example when it will settle the choice. Record agreed terms, decisions and reasons in the project's existing locations when authorized. Keep proposals distinct. In read-only work keep the record in conversation.

For a high-level request, trace the user's path through the existing system, including setup and downstream effects. Derive the smallest set of observable outcomes needed for it to work. Include who must be unable to do what and what must survive a failure. Separate necessary consequences from optional features. Resolve routine details from project evidence and flag material scope choices before acting on them.

## Test decisions before committing to a design

For every consequential open choice, check current evidence first. Ask privately what observation would change the preferred option. Skip the experiment if the answer is already known, no plausible result would change the choice, or the exercise would only satisfy curiosity. This never waives required validation.

When evidence could change the decision, initiate the smallest credible experiment during design without waiting for a separate request. Before running it, record the decision and current preference, the observable result that would favor the alternative, and when to stop. Use the existing conversation or project record. Follow required reviews first. Stay within scope, permissions, spending limits and holds. Use synthetic data and disposable environments, then clean up. An experiment grants no additional authority.

For complex workflows, mock only what could distinguish the options. Preserve relevant actors, permissions, state changes and event ordering. Never script the disputed behavior into a mock. If it depends on a real service, use an authorized live check or mark it unresolved. Replay the same scenario against each option, including a realistic failure or recovery path when it matters. For example, change a refund while approval is pending, deliver the old approval twice and check which version, if any, executes. A mock can expose a stale approval in the design. It cannot prove real transaction isolation or access enforcement.

Stop at the first decisive result or the stated limit. Record the outcome, limitations and resulting choice. Bring material findings back to the user with the revised recommendation. Recheck affected decisions and required reviews before building. If inconclusive, use a safe alternative or hold only the dependent choice. Continue independent work. Reuse matching evidence across the project workflow and `finish-feature` without repeating the experiment.

For a substantial unsettled layout that passes this test, use the project's comparison procedure or, if available, `compare-ui` once. Reuse matching evidence through planning and delivery. Skip settled layouts and routine fixes. A design vote grants no permission to build.

## Recognize the handoff

After each submitted round, apply confirmed decisions and user-written instructions as you would a direct reply, including changes of scope, authorization and holds. Check the latest agreement immediately after updating records. A documentation update is an intermediate step when delivery is authorized. Do not end the turn there, restart the interview or wait for a handoff request. Resume one matching delivery workflow, including ShipLoop if active. Reconcile changed requirements with its existing plan, replan affected work and recheck affected evidence. Never treat generated follow-up text or an unsubmitted selection as a user instruction.

An explicit implementation request authorizes work within its scope. When the user or project has established that clear agreement starts implementation, move directly to delivery as soon as both sides agree on the feature's outcome and scope. State what you will deliver and how you will verify it, then proceed without a second go-ahead. When breadth could be misunderstood, use the existing plan to say which items, roles or builds need verification and where sampling is agreed. Never substitute a sample for required full coverage.

Silence, praise, or agreement on one detail alone is insufficient. Honor exploration-only, plan-only and review-only requests, explicit holds and actions requiring separate permission. If authority is unclear, resolve only that question. Never turn a recommendation into consent.

Use the existing plan or ledger. Keep the request, exclusions, decisions and holds with source links. For each required outcome, name the actor, expected behavior and proof needed. One line can suffice. On scope changes and resume, compare the original request and amendments with that record. Restore omitted outcomes, retire superseded ones and continue unblocked work without a second interview.

For multi-case delivery, use the [acceptance ledger](references/acceptance.md) in the existing plan. Reconstruct expected cases independently from original sources before reading results. On resume, amendment and before publication or closure, cross-check against ordered receipts with the bundled `scripts/acceptance.py` when Python 3 and authorized local tools are available. Otherwise do the same comparison manually and disclose the gap. Resolve mismatches. A consistent record never authorizes action or proves delivery.

## Coordinate work and evidence

Before dispatch or retrieval, check the existing ledger for the same question, scope, actor, target, inputs, revision, route and independence. Rejoin matching work in flight. Reuse only verified, current results from optional work with accessible proof. Recheck changed or uncertain inputs. Preserve required repetition, blind judgment and fresh closure. Keep discovery context with the coordinator when possible.

For delegated work, pass the relevant outcome, constraints, changed inputs and precise evidence pointers. Give independent reviewers the original request, authorized amendments and permitted primary evidence. For blind review, withhold revealing traces and proposed fixes until the independent judgment is recorded.

Request compact results with attempt and revision, named checks and counts, all exceptions, restrictions, terminal state, next step and a safe pointer to full evidence. Keep detail at source. Expand missing, truncated, conflicting or consequential evidence before relying on it. A clean exit or summary alone cannot clear a gate. Apply the same rule to your own tool output. Compare actual named outcomes with required cases, including skips and nested failures.

On each result or resume, reconcile the original job once in the existing ledger. Duplicate notices cannot trigger duplicate decisions or submissions. Check for conflicting receipts even after a pass. On matching verified terminal success, immediately continue the next authorized step once without waiting for a prompt. Recheck scope and holds first. Follow pending jobs, resolve failures and hold uncertain effects. Continue independent authorized work. Verify interacting changes together on the intended build even after a peer retires. Record the consumed result and successor in the existing coordinator. After interruption verify whether that successor already started before dispatch.

## Ship the agreed scope

Use one coordinator. Keep an existing delivery harness in charge. For an authorized Goal, use `finish-feature` where supported and available, preserving its ledger, independent closure and exit rules. Respect host rules for starting or resuming Goals. Neither agreement nor a quoted Goal starts a Goal. Resume only a matching authorized Goal. Leave unrelated Goals intact and resolve a conflict before starting competing work. If a requested coordinator is unavailable, report the gap. For ordinary implementation, follow the project's delivery procedure directly.

1. Apply required plan checks and independent challenge. Resolve routine choices from evidence. Batch genuine owner decisions with recommendations during delivery. Hold only the dependent work and continue the rest. Revisit agreement if the scope materially changes.
2. Implement and verify the agreed scenarios, including relevant failure and recovery paths. Repair defects and repeat affected checks. Link each result to the revision, environment and actor exercised. Reuse evidence only when inputs, scope, revision and required independence match. Recheck affected or uncertain cases and retain mandatory gates.
3. After an interrupted external action, reconcile the original operation, target and revision against authoritative state before retrying. Follow pending work. Even after a reported failure, rule out duplicate effects before retrying. A lost reply alone never warrants resubmission. If unresolved, hold that action and carry its next check forward.
4. Follow repository review and publication gates. Publish only where authorized. Verify the resulting revision at the intended target and exercise the authorized post-deployment checks. Reconcile each required outcome with its proof or an explicit gap. Report the outcome, evidence, remaining gaps and any owner action in one close-out. For broad checks, reconcile what was inventoried with what was actually exercised and flag unverified cases in that same close-out. Distinguish a local change, a published revision and a deployment.
