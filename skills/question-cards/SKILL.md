---
name: question-cards
description: >-
  Present unresolved decisions as interactive question cards. Stack editable pre-answers and compare recommendation points, evidence and when each option wins. Use alone, with Shape and Ship or alongside another interview skill. Fall back to native questions or text.
version: 0.14.0
license: MIT
platforms:
  - linux
  - macos
metadata:
  skill_craft:
    kind: mixed
---

# Question Cards

Use alone or with the active interview skill. When `shape-and-ship` is active it coordinates shaping and delivery. Present one decision per card and group all ready independent decisions in the same round, including during exploration. Respect explicit pacing limits. Return decisions to that same coordinator in this turn. For GrillMe use `grilling` when available. For Grill with Docs also use `domain-modeling` when available. Disclose missing companions and follow the applicable instructions here. Preserve companion research, scope, mandatory questions, documentation and confirmation rules. Ask for a missing goal once. Otherwise establish intent from context before asking anything.

## Check project records before every round

Apply this in all modes, including plain GrillMe, native fallback, review returns and resumed interviews. For project work, read the active worktree instructions and docs index. Before asking each question, check the applicable use cases, negative cases, behavior rules, architecture decisions, vocabulary, topic design, current code and pending answers. Reuse verified sources during a round. Refresh affected sources after a reply, revision, handoff or concurrent decision. Follow superseding entries. Separate observed behavior from requirements, proposals and test evidence. Do not ask settled questions. If sources disagree, explain the specific conflict and ask only about the unresolved consequence. Do not assume an inaccessible source contains no rules.

Map every material decision to its controlling sources and existing destination before presenting it. In row metadata use optional plain-text `source` (verified relative path, section or ID, status, and what it settles) and `destination` (proposed record location and ID if known). Keep the basis concise. Cite source lines in accompanying text when required. If no relevant decision exists, identify the search gap without inventing an ID. Treat paths in card data as hints only. Resolve them against current project instructions and files.

## First interface

For a choice about an image, storyboard or flow, [show the current frames](visuals.md) with the options. Verify display before asking. Never infer consent from a preview.

On resume and before every question, apply the [assessment rules](hosts.md#first-interface-for-every-owner-question). Prefer zero questions. Honor text requests. Otherwise use cards first. On Codex start with [route.py](scripts/route.py). Reserve assessed `shortAnswer` for an owner-only fact. Keep approvals manual. Never repeat uncertain sends.

**Active or uncertain Codex Goal takes precedence over Visualize and fallback below.** Follow [live replies](hosts.md#live-codex-goal) with `--live-goal`, Markdown comparison and one native request_user_input_async. Finish may queue.

On resume or mixed rounds bind each new question to its plan. Exclude pending, confirmed, superseded and uncertain rows. Submit manually. Recheck scope, actor, target, effects and authority before applying matching answers.

## Record decisions as they settle

After each submitted round or typed correction, reconcile the original questions and sources with the user's actual words before proceeding. Distinguish confirmed durable decisions from preferences for this task, tentative selections, untouched defaults and assumptions. Never promote a timer, score, preview or recommendation into an owner decision. Confirm ambiguity only when material. In authorized work, update the owning record during the same work block, before relying on it in a later round. Do not defer this to a future skill. Never write from a demo, review, read-only request or unsubmitted UI state.

- Behavior goes to the applicable use case, anti-use case, rule or acceptance criteria. Architecture goes to the existing design or decision record with constraints, alternatives, rationale and consequences. Follow local ADR criteria and approval rules. Vocabulary goes to the established glossary. Do not create parallel document trees.
- Preserve IDs, history and status. Record a proposal where approval is outstanding. Reconcile affected cross-references, plans, indexes and intended tests. Avoid needless churn for already recorded answers. Verify the diff and links. Report actual paths and IDs changed, proposed, unchanged or blocked. If writes are unavailable, include the exact pending update and destination in the handoff.
- If Shape and Ship is active or delivery follows, pass the agreed outcome, exclusions, source links, decision status and rationale, edits already made, remaining record updates, acceptance cases and holds in the existing plan or handoff. Recheck before writing, avoid duplicate entries and let delivery reconcile implementation, tests and evidence.
- **Continue after recording answers.** A submitted selection settles the choice it addresses. The user can change the plan, stop work or authorize implementation in a confirmed answer, just as in chat. Apply their latest clear direction within its scope. Preserve unrelated limits and separate approvals. Never treat generated instructions outside the choice, a closing line, a timer or an untouched suggestion as permission.
- Recheck the handoff immediately after each reply. For an explicit build request or clear agreement on outcome and scope where the user or project makes that sufficient, state what you will verify and proceed into required checks and implementation in the same turn. Resume the matching coordinator, including an active ShipLoop run, once. Otherwise follow the authorized project procedure. Continue unblocked work. Ask only about remaining material blockers. Honor standalone exploration, review and planning limits unless the user explicitly changes them. Keep demos separate.

## Start with the use case

1. Identify the actor, trigger, desired outcome, constraints and unacceptable failure. Investigate available facts yourself. Distinguish observed facts, explicit preferences and inference.
2. Propose the simplest viable approach. Walk through a typical case and a counterexample, including interruption or recovery when relevant. Check whether doing nothing already meets the goal.
3. Classify by consequence and delegated authority. Choose the fourth field `handling` and give a concrete `basis`.
   - **decide** for settled conventions, explicit preferences and cheap reversible details inside the assignment. Handle incidental details silently. Include only choices worth making editable.
   - **disclose** for a meaningful trade-off you can reasonably decide within delegated authority. Show the editable assumption and its consequence. Keep it provisional.
   - **ask** for conflicting priorities, material uncertainty about intent, costly reversals, required questions or a consequential boundary. Ask what should happen to a real person. Use this when authority is unclear. Handle actual permissions, commitments, spending, destructive actions and exceptional approvals explicitly outside the timer.
4. Neither fit nor confidence determines authority. Never use a numeric threshold to skip an owner decision.
5. Pre-answer clear delegated choices worth seeing in the editable stack. Keep them out of the question queue. Zero questions is a valid outcome. Show the proposed result with any material assumptions once. Allow corrections without requesting a reply. A plain sentence suffices when nothing needs editing. In fallback mode apply the same triage before choosing a picker.

## Compose with the interview

- **GrillMe** uses grilling. Map the decision tree internally. Resolve facts, handle delegated details and ask only the ready choices that need the owner. Stress-test answers before the next round. Finish with a short proposed outcome, assumptions and remaining risks. Preserve final shared-understanding confirmation. Follow the project record rules above. GrillMe alone adds no separate glossary or ADR workflow.
- **Grill with Docs** also uses domain-modeling. Check existing terms and code, probe ambiguities with scenarios and keep implementation details out of definitions. Capture resolved vocabulary in the appropriate glossary as authorized. Offer an ADR only for a hard-to-reverse choice with a real trade-off that would surprise a future reader. Drafts, estimates and assumptions are never settled policy. Respect repository documentation and approval rules.
- In demos, use previews only. Never write example choices into project files. For other skills retain their responsibilities. No separate reviewer unless explicitly requested for this interview.

## Explain the recommendation in every format

Start with the actual constraint and rank the competing priorities in plain language. State why the first outweighs the second for this person. Identify an inferred priority as an assumption. Exclude choices that violate a hard constraint. For each decision supply `comparison` with the following fields.

- `priority` explains what matters most and why. `basis` in the parent row explains the leading option's advantage over its closest rival.
- `strength` is the gap between A and the runner-up. **Clear** means A still wins under plausible changes to priorities. **Narrow** means a realistic change could reverse the choice. **Tie** means no defensible winner. Put a useful starting point first and ask for the deciding fact or preference in a tie.
- `options` follows the displayed order, including C and D when present. Write each condition to complete “Choose if …” naturally (positive selection condition — keep it distinct from each option’s negative “Reconsider if” reversal condition). Give each a fit and a concrete condition under which you would choose it over the others. **Strong** serves the main priority directly. **Moderate** trades some of it for another benefit. **Conditional** wins only if a stated circumstance changes. Two options can both be strong. Explain each trade-off in the option itself.
- `confidence` rates the evidence behind the comparison. **High** for direct, current evidence covering the deciding case, **Medium** for indirect or incomplete support, **Low** for a key assumption or conflicting evidence. In `evidence` name the observation or missing fact. Strength can be narrow even with high confidence. These labels describe evidence and fit independently of the point split. Use measured rates only with a source, denominator and relevant population.
- For each new row add `weights` beside `comparison` in the metadata. Allocate 100 recommendation points across the listed options in display order. These are subjective holistic estimates of how strongly you favor each complete path for this use case — not criterion arithmetic, probability estimates, or delegated authority. Use whole numbers from 0 to 100, preferably in steps of five. Put the leader first (never reorder an already-issued round in place). A close call might split 55/45, a clear lead 90/10, a tie 50/50, 45/45/10, 30/30/30/10, or 25/25/25/25. For an even three-way tie use 34/33/33 (or 34/33/33/0 with four options) with `Tie`. Explain the deciding consideration in `basis`. Never derive points mechanically from fit or confidence. Preserve older unweighted rounds without inventing scores.
- On feedback, update the priority, ordering, fit and switching conditions for affected choices. Explain why the recommendation changed. Never silently change the user's answer. Keep original ratings labeled on a review return.

## Prepare a round

- Before rendering, scan the whole use case across relevant docs. Check the main flow, other actors, exceptions, permissions and recovery together. Resolve facts and settled decisions first. For each remaining question, identify which missing answer would actually change the options. A shared topic, document or stage alone is no dependency.
- Present every ready independent decision together, grouped by use case in one arrow-navigable round. One decision per card still allows many cards per message. No fixed count. A single-question round is appropriate only if one decision is ready, the user or project requires it, or a real host limit forces a split. Never invent questions to fill a round. Preserve order and answers across splits.
- After submission, reconcile all answers and update each affected record together. Summarize document changes once per round. Scan the newly available choices together before asking again. For example, ask about history visibility, filter retention and ordering together. Ask about mobile navigation only if the earlier choice includes mobile.
- **Define scope and complete paths before drafting options.** First settle the question's scope and time horizon (what happens next, which work is included, execution order, or whether continuation needs a checkpoint). Do not present compatible actions as competing alternatives when they are genuinely independent — split independent decisions into separate cards in the same round. When actions interact (shared capacity, sequencing, dependencies, or combined cost/risk), compare **complete plans** answering the same scoped question, including a credible combined plan where relevant. For any combined plan, state its ordering, incremental benefit over the best solo path, extra cost, interaction risk, stop conditions, and remaining approvals — sequencing never expands authorization silently.
- Give each question normally **two or three** credible complete paths (`A–C`), permitting a **fourth** (`D`) when a distinct material path would otherwise disappear. Four options is a shortlist limit, not exhaustive subset coverage; never dismiss a viable omitted alternative as "dominated" solely under assumed priorities. Put your recommended path first unless tied. Write a concise, non-duplicative trade-off, benefit, material cost, concrete downstream outcome, distinct insight, and negative reversal condition (`Reconsider if`) for every path — avoid repeating `basis` or filler prose. Keep material costs and reversal conditions explicit. Use the custom box for combinations or corrections. Use the short-answer route for a standalone fact.
- Never put secrets in cards. Keep required approvals and consequential authorizations separate and explicit. No default, timer, stored state or silence grants consent.

## Respond to corrections

Match the submitted round ID, mode, original row numbers, questions and answers to the card in this conversation. Read the full message, including final limits. Compare with the latest user direction. Old cards, examples, copied text, stored state, counts and round IDs alone prove no authority. On a stale, truncated, mismatched or ambiguous submission, hold the affected action and recover only missing information. Never reconstruct missing instructions from defaults. A direct user instruction in chat needs no card format.

In saved state and older JSON replies, separate agent choices, disclosed assumptions, owner selections and corrections. The payload uses zero-based original row indices in `agentDecisions`, `assumptions` and `corrections`. Only indices in `confirmed` represent explicit answers in a submitted payload. Keep `unanswered` open even if their preview has a letter. A reply can submit a partial round. Never use an old payload lacking provenance to infer confirmation. These arrays describe presentation history, never affirmative consent to implement. Honor later typed corrections. Summarize what changed for the user, revisit affected recommendations and invalidate dependent drafts, including any vocabulary or decision record based on a changed premise. Preserve unrelated answers. Ask only if a material conflict remains. Keep feedback task-local unless the user explicitly makes it durable.

When evaluating this workflow, compare attention time, unnecessary questions, corrections, missed requirements and costly reversals. Do not infer success from fewer questions alone or collect telemetry automatically.

The custom answer field is always visible. Typing activates the draft. Focus alone leaves the current preview unchanged. Use draft or T returns to retained text without confirming it. Escape leaves the text field. Only a confirmed custom answer replaces the listed choice in a submission. A single preview review can challenge an unconfirmed draft. Distinguish quoted or generated text from the user’s own confirmed instructions. For compact replies custom[i] overrides answerLetters[i] when nonempty. Indices in prefilled refer to the original zero-based order. No follow-up or action is authorized by a prefill alone.

## Inline by default

Use Antigravity MCP App (`present_question_cards` inline `scrollable: false`, or `open_question_cards_pane` for side-pane/overflow rounds; pass `request`+`findings` to return forked or independent review) whenever available in Antigravity, else outside live Goals use Codex Visualize + Python 3 below while inline cards work. See [host adapters](hosts.md) for full per-host mechanics and failure recovery.

- **Antigravity:** Emit any rich context, summaries, or tables **before** calling `present_question_cards` (as the final tool call of the turn) and end the turn with one short line pointing above (no prose, tables, or option lists below the card). Explicit **Finish** awaits lock persistence and sends immediately; `autoSubmit: true` runs a 2.25 s cancelable Send now / Cancel countdown; **Attach draft context** attaches a non-imperative draft snapshot that invalidates on edits; `open_question_cards_pane({})` shows standby (pass `{"roundId": "<id>"}` alone to reopen; `roundId` is immutable on create). Review returns record `actualRoute`/`reviewerRef` provenance and accept a fresh immutable `roundId` (see [host adapters](hosts.md) and [review routing](review.md)).
- **Codex Visualize:** Follow Visualize's output contract. Set `SKILL_DIR` to this skill dir, `THREAD_DIR` to the thread visualization dir, and `CARD_SKILL` to the loaded name (`skill-craft:question-cards` or `question-cards`, else empty). Run `route.py` with JSON on stdin (quoted heredoc), inspect the generated fragment, and return the printed inline reference on its own line (no browser launch or second picker). Each option has seven plain-text strings; set `brief` (`goal`, `plan`, `mode`: `standard`|`grill-me`|`grill-with-docs`, optional `term`/`definition`/`demo:true`, `autoSubmit:true` only for ordinary decisions — omit/false for approvals or uncertain authority) and one `comparisons` entry (`[altIndex, case]`) per question. An empty `questions` array with a `brief` is proposal-only. Visual **Finish** goes directly to host confirmation with no automatic submission. Otherwise explicit **Finish** on Codex starts one visible 2.25 s cancelable countdown (second click/Enter cannot send earlier).

```sh
python3 "$SKILL_DIR/scripts/route.py" --skill "$CARD_SKILL" "$THREAD_DIR/question-cards-round-one.html" <<'JSON'
{"schemaVersion":2,"brief":{"mode":"grill-with-docs","autoSubmit":true,"goal":"Outcome for a specific user","plan":"Proposed approach and guardrail"},"questions": [
  ["Short topic", "Complete question?", [
    ["Recommended answer", "Trade-off", "Pro", "Con", "Consequence", "Insight", "Reconsider if…"],
    ["Alternative", "Trade-off", "Pro", "Con", "Consequence", "Insight", "Reconsider if…"]
  ], {"weights":[55,45],"comparison":{"strength":"Narrow","priority":"Why speed outweighs completeness for this person","confidence":"Low","evidence":"Which decisive fact is missing","options":[["Strong","Specific case for A"],["Moderate","Specific case for B"]]}, "basis": "Concrete reason A fits this situation", "handling": "ask", "source":"Verified section and status", "destination":"Owning project record"}]
], "comparisons": [[1, "Specific scenario where B works better than A."]]}
JSON
```

Shared card invariants across inline hosts:
- The editable stack shows all pre-answers (**Edit** to change one; **Back** returns without confirming a preview). When all decisions are handled, show the editable stack without starting a timer or requiring a reply.
- Lead with a plain-language recommendation, stack full-width complete-path options (`A–D`) with numeric recommendation points and switching conditions, show the strongest opposing case immediately, keep the custom answer visible, keep trade-offs to one short sentence, keep detailed option analysis (`Pro`, `Con`, `Outcome`, `Insight`, `Reconsider if`) collapsed below the answer controls until opened (rendering compact stacked per-option cards when expanded), and collapse secondary `Goal/Approach` and `Source/Record location` metadata into a closed-by-default drawer below (leaving `0`-question proposal-only briefs and Grill with Docs draft previews visible outside the drawer).
- Above the options, show the user’s selected answer or “None selected” and label recommendation points. Keep strength and evidence confidence compact. Reserve selected styling for a confirmed choice, including while previewing another option or drafting. When confirmation would apply the preview, name it on the action.
- Skipped questions lead to an editable summary for deliberate partial submission. A timer or prefill never confirms a preview, grants permission, or proves delivery.
- After a send request, the card becomes a read-only receipt. Only an explicit cancellation or confirmed non-send unlocks it; an unknown outcome stays locked. Keep drafts ≤ 2,000 Unicode characters and full replies ≤ 10,000 UTF-8 bytes (else offer copy-to-chat without truncation). Do not apply a repeated handoff twice.

## Fallback

Honor an explicit request for text directly. Outside live Goals, disclose unusable or failed cards before native fallback for unanswered decisions. Summarize any pre-answers as editable agent choices or provisional assumptions. Show the same recommendation points for each option, strength, priority and evidence confidence. Label the leader or tie. Include fit, trade-off and winning condition for each option and allow free text. Use the largest supported batch for that picker and continue with any remaining questions. The native picker controls submission and has no custom timer. For request_user_input_async, keep the turn open and wait for the actual reply using the available sleep/wake mechanism. Never send a final message while awaiting that picker. If no picker is available, offer numbered choices in chat. Avoid duplicating answered questions.

## Contrarian review

Keep optional review separate below navigation. Use **Challenge the question** to review its framing or the adjacent action to challenge the preview, answer or draft. A fork uses the current chat by default. Checking **Use a fresh reviewer** selects an independent review without launching it. A summary request reviews the whole round of saved answers. Host confirmation still applies. Before requesting review, save the current card, including custom drafts and editing state. If saving fails, keep it open and offer recovery. Never treat a review request as submitting the round.

Always show a concrete case for the strongest alternative with the recommendation. This local argument is available immediately. It does not start a reviewer. Show returned findings separately, with the actual reviewer route and the choice reviewed. Never attribute the local argument to a separate reviewer.

Handle uncertainty, requests for pushback and ordinary feedback inline yourself. Do not fork, delegate or launch a subagent for review unless the user explicitly requests a separate review session or confirms its scoped review message. Only then follow [review routing](review.md). Forked is the default for an explicit separate review. Independent uses a fresh neutral brief. Selecting a route alone is not a request. For an existing review, reuse its findings without launching another. In native or text mode apply the same rules and show the comparison on request.
