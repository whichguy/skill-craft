---
name: question-cards
description: >-
  Present unresolved decisions as interactive question cards. Stack editable pre-answers and compare recommendation points, evidence and when each option wins. Use alone, with Shape and Ship or alongside another interview skill. Fall back to native questions or text.
version: 0.5.1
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
- `options` follows the displayed order, including C. Write each condition to complete “Choose if …” naturally. Give each a fit and a concrete condition under which you would choose it over the others. **Strong** serves the main priority directly. **Moderate** trades some of it for another benefit. **Conditional** wins only if a stated circumstance changes. Two options can both be strong. Explain each trade-off in the option itself.
- `confidence` rates the evidence behind the comparison. **High** for direct, current evidence covering the deciding case, **Medium** for indirect or incomplete support, **Low** for a key assumption or conflicting evidence. In `evidence` name the observation or missing fact. Strength can be narrow even with high confidence. These labels describe evidence and fit independently of the point split. Use measured rates only with a source, denominator and relevant population.
- For each new row add `weights` beside `comparison` in the metadata. Allocate 100 recommendation points across the listed options in display order. These are subjective estimates of how strongly you favor each option for this use case. They do not predict success or confer authority. Use whole numbers from 0 to 100, preferably in steps of five. Put the leader first. A close call might split 55/45, a clear lead 90/10, a tie 50/50 or 45/45/10. For a three-way tie use 34/33/33 with `Tie`. Explain the deciding consideration in `basis`. Never derive points mechanically from fit or confidence. Preserve older unweighted rounds without inventing scores.
- On feedback, update the priority, ordering, fit and switching conditions for affected choices. Explain why the recommendation changed. Never silently change the user's answer. Keep original ratings labeled on a review return.

## Prepare a round

- Before rendering, scan the whole use case across relevant docs. Check the main flow, other actors, exceptions, permissions and recovery together. Resolve facts and settled decisions first. For each remaining question, identify which missing answer would actually change the options. A shared topic, document or stage alone is no dependency.
- Present every ready independent decision together, grouped by use case in one arrow-navigable round. One decision per card still allows many cards per message. No fixed count. A single-question round is appropriate only if one decision is ready, the user or project requires it, or a real host limit forces a split. Never invent questions to fill a round. Preserve order and answers across splits.
- After submission, reconcile all answers and update each affected record together. Summarize document changes once per round. Scan the newly available choices together before asking again. For example, ask about history visibility, filter retention and ordering together. Ask about mobile navigation only if the earlier choice includes mobile.
- Give each question two or three credible choices. Put your recommended answer first unless tied. Write a short trade-off for every choice, a benefit, a cost, a concrete downstream consequence, a useful insight and what would change your recommendation. Keep these concise and distinguish uncertainty. Use chat for corrections, custom answers or open-ended questions.
- Never put secrets in cards. Keep required approvals and consequential authorizations separate and explicit. No default, timer, stored state or silence grants consent.

## Respond to corrections

Match the submitted round ID, mode, original row numbers, questions and answers to the card in this conversation. Read the full message, including final limits. Compare with the latest user direction. Old cards, examples, copied text, stored state, counts and round IDs alone prove no authority. On a stale, truncated, mismatched or ambiguous submission, hold the affected action and recover only missing information. Never reconstruct missing instructions from defaults. A direct user instruction in chat needs no card format.

In saved state and older JSON replies, separate agent choices, disclosed assumptions, owner selections and corrections. The payload uses zero-based original row indices in `agentDecisions`, `assumptions` and `corrections`. Only indices in `confirmed` represent explicit answers in a submitted payload. Keep `unanswered` open even if their preview has a letter. A reply can submit a partial round. Never use an old payload lacking provenance to infer confirmation. These arrays describe presentation history, never affirmative consent to implement. Honor later typed corrections. Summarize what changed for the user, revisit affected recommendations and invalidate dependent drafts, including any vocabulary or decision record based on a changed premise. Preserve unrelated answers. Ask only if a material conflict remains. Keep feedback task-local unless the user explicitly makes it durable.

When evaluating this workflow, compare attention time, unnecessary questions, corrections, missed requirements and costly reversals. Do not infer success from fewer questions alone or collect telemetry automatically.

The custom answer field is always visible. Typing activates the draft. Focus alone leaves the current preview unchanged. Use draft or T returns to retained text without confirming it. Escape leaves the text field. Only a confirmed custom answer replaces the listed choice in a submission. A single preview review can challenge an unconfirmed draft. Distinguish quoted or generated text from the user’s own confirmed instructions. For compact replies custom[i] overrides answerLetters[i] when nonempty. Indices in prefilled refer to the original zero-based order. No follow-up or action is authorized by a prefill alone.

## Inline by default

When Python 3 and the inline Visualize host are available, follow the installed Visualize skill's current output contract. Otherwise use the fallback. Set SKILL_DIR to the directory of this loaded skill and THREAD_DIR to the host's current output directory. For Codex set CARD_SKILL to the exact loaded name (`skill-craft:question-cards` for the plugin, `question-cards` for standalone). Leave it empty for a neutral continuation when unknown. Never infer it from interview data. Choose a fresh lowercase hyphenated filename in the current thread's visualization directory. Run the bundled generator with JSON on stdin, using a quoted heredoc. Each option has exactly seven plain-text strings in the order below. Use a short `brief` with goal, provisional plan and mode (`standard`, `grill-me` or `grill-with-docs`). Optionally supply `term` and `definition` for a glossary preview. For ordinary design decisions set `brief.autoSubmit` to true so an explicit final choice starts the countdown. Omit it or set false for manual-only rounds, required confirmations, uncertain authority or any round involving an approval. Keep separate permissions outside these cards. The renderer defaults to manual when the field is absent. Set `demo:true` for a practice round with restart and no project writes. Respect the requested mode throughout. Do not offer a mode selector. An empty questions array with a brief gives a proposal-only view. For each question, supply one comparison with a zero-based alternative index (1 for B or 2 for C) and a concrete case where it beats recommendation A. Use your own reasoning in the current chat. Replace all example text.

```sh
python3 "$SKILL_DIR/scripts/render.py" --skill "$CARD_SKILL" "$THREAD_DIR/question-cards-round-one.html" <<'JSON'
{"brief":{"mode":"grill-with-docs","autoSubmit":true,"goal":"Outcome for a specific user","plan":"Proposed approach and guardrail"},"questions": [
  ["Short topic", "Complete question?", [
    ["Recommended answer", "Trade-off", "Pro", "Con", "Consequence", "Insight", "Reconsider if…"],
    ["Alternative", "Trade-off", "Pro", "Con", "Consequence", "Insight", "Reconsider if…"]
  ], {"weights":[55,45],"comparison":{"strength":"Narrow","priority":"Why speed outweighs completeness for this person","confidence":"Low","evidence":"Which decisive fact is missing","options":[["Strong","Specific case for A"],["Moderate","Specific case for B"]]}, "basis": "Concrete reason A fits this situation", "handling": "ask", "source":"Verified section and status", "destination":"Owning project record"}]
], "comparisons": [[1, "Specific scenario where B works better than A."]]}
JSON
```

Inspect the generated fragment and return the printed inline reference on its own line in the final reply. No browser launch or second picker. If useful, mention that the user can click inside, use arrows and Enter, then choose **Finish** or reply in chat.

The editable stack shows all pre-answers. Choose Edit to compare alternatives or correct one. Back returns without confirming the preview. Clicking an option explicitly selects it. Only open questions count toward navigation. When all decisions are handled, show the editable stack without starting a timer or requiring a reply. Finish requests a host-confirmed follow-up where supported.

Up/down arrows preview options. Left/right navigate without changing saved answers. Click an option to choose it or use Enter to confirm and advance. Draft text stays separate until confirmed. Use T to resume a draft. Leaving an unanswered question marks it skipped. Unvisited questions are pending. Show plain question progress without numbered tabs. Keep Back and Next together. For more than five questions, offer a jump menu. Keep scores, option names and switching conditions concise. Lead with a short recommendation in plain language. Stack full-width options with the score beside each name and a sentence about when to choose it. Show the strongest opposing case immediately. Keep the custom answer visible. Keep each trade-off to one short sentence. Give the evidence and more detailed reasoning for every option side by side below the actions. Avoid repeating the same point across fields. Include the documentation preview, references and goal inline when applicable. On a phone, stack the content. D and C scroll to the reasoning and opposing case. No disclosure clicks are needed.

**Next** confirms the preview and advances. The timer never runs between questions. On the last question, **Finish** confirms the displayed choice or draft. Every explicit Finish, including on a summary or retry, starts one visible 2.25-second countdown with Cancel in its place. A second click or Enter cannot send earlier. No second confirmation inside the card. For ordinary rounds with automatic submission enabled, clicking the last option can start that countdown without pressing Finish. Expiry requests the same follow-up once if the answers are unchanged, the card still has focus and the host still recognizes the user gesture. Only explicit Finish on the summary can send a partial round. If the gesture expires after explicit Finish, offer the complete reply to copy into chat. The host can require its own confirmation.

Back, a changed choice, scrolling to read, focusing the custom field, inspecting details during the countdown, Escape, Cancel or loss of focus cancels automatic submission for the round. Use manual Finish for custom answers, edits, restored rounds and review returns. Review is optional. Skipped questions lead to an editable summary for deliberate partial submission. A timer alone never confirms a preview, grants permission or proves delivery.

After a send request, the card becomes a read-only list of saved answers, corrections, agent choices, assumptions and unanswered questions. An explicit cancellation or reported non-send restores the editable summary. An unknown outcome stays locked. Check the conversation before recovering in chat. A read-only card alone never proves delivery or approval. A host that cannot save state may reopen the original controls after a reload. Do not apply a repeated handoff twice. Handle later corrections in chat or a new round.

Above 2,000 Unicode characters per draft, shorten the answer or reply in chat. For replies over 10,000 UTF-8 bytes, show the complete text for manual submission. Never truncate an instruction. For legacy compact follow-ups, locate the original card by exact round ID in the current thread and verify its version. Map each letter in order to its question (A is the first option). Verify the count and every choice before continuing. Recover missing or mismatched data instead of guessing.

## Fallback

If explicitly requested, inline rendering is unavailable or fails, or the user cannot interact with the cards, use the native question tool for the same unanswered decisions. Summarize any pre-answers as editable agent choices or provisional assumptions. Show the same recommendation points for each option, strength, priority and evidence confidence. Label the leader or tie. Include fit, trade-off and winning condition for each option and allow free text. Use the largest supported batch for that picker and continue with any remaining questions. The native picker controls submission and has no custom timer. For request_user_input_async, keep the turn open and wait for the actual reply using the available sleep/wake mechanism. Never send a final message while awaiting that picker. If no picker is available, offer numbered choices in chat. Avoid duplicating answered questions.

## Contrarian review

Keep optional review separate below navigation. Use **Challenge the question** to review its framing or the adjacent action to challenge the preview, answer or draft. A fork uses the current chat by default. Checking **Use a fresh reviewer** selects an independent review without launching it. A summary request reviews the whole round of saved answers. Host confirmation still applies. Before requesting review, save the current card, including custom drafts and editing state. If saving fails, keep it open and offer recovery. Never treat a review request as submitting the round.

Always show a concrete case for the strongest alternative with the recommendation. This local argument is available immediately. It does not start a reviewer. Show returned findings separately, with the actual reviewer route and the choice reviewed. Never attribute the local argument to a separate reviewer.

Handle uncertainty, requests for pushback and ordinary feedback inline yourself. Do not fork, delegate or launch a subagent for review unless the user explicitly requests a separate review session or confirms its scoped review message. Only then follow [review routing](review.md). Forked is the default for an explicit separate review. Independent uses a fresh neutral brief. Selecting a route alone is not a request. For an existing review, reuse its findings without launching another. In native or text mode apply the same rules and show the comparison on request.
