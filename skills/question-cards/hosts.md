# Question Cards Host Adapters

All hosts share the decision triage, project-record check, recommendation points, explicit-approval, and correction rules in [SKILL.md](SKILL.md). Only presentation, timing, and persistence differ by host:

| Host | Renderer | Explicit **Finish** | `autoSubmit: true` on last option | Persistence & Reopen | Approvals & Placement |
| --- | --- | --- | --- | --- | --- |
| **Antigravity** | Bundled SEP-1865 MCP App (`present_question_cards` inline `scrollable: false`, `open_question_cards_pane` `aux_pane`) | Awaits per-round lock save, then sends immediately (no 2.25 s countdown) | 2.25 s cancelable countdown with **Send now** and **Cancel send** | Atomic per-round files under `PLUGIN_DATA` (`save_card_state` / `load_card_state` with `flock` + `lockToken`); `open_question_cards_pane({})` shows standby; pass `{"roundId": rid}` alone to reopen; `roundId` is immutable on create | Keep `autoSubmit` false/omitted for approvals; emit rich context/tables **before** `present_question_cards` and end the turn with one short line pointing above |
| **Codex** | Visualize HTML fragment (`scripts/render.py` → `window.openai` bridge) | 2.25 s visible cancelable countdown (second click/Enter cannot send earlier) | 2.25 s cancelable countdown on last option if focused and gesture active | `window.openai.setWidgetState` (16 KB limit) | Keep `autoSubmit` false/omitted for approvals; host confirmation still applies; return the printed inline Visualize reference on its own line |
| **Claude Code** | Structured native `AskUserQuestion` fallback (`SKILL.md` `## Fallback`) | Native picker submission (no custom timer) | Not used | Conversation state only | Keep host plan/permission approval dialogs separate from ordinary design choices |
| **Other hosts** | Native question picker, else numbered chat choices | Host picker or user reply | Not used | Conversation state only | Disclose why on fallback; keep the same comparison, weights, and explicit-approval rules |

## Antigravity MCP App details

- **Inline vs side pane:** Use `present_question_cards` for ordinary rounds (inline `scrollable: false`) and `open_question_cards_pane` for side-pane/overflow rounds.
- **Reopen & immutability:** `open_question_cards_pane({})` returns standby (`qc-standby`) rather than scanning across conversations. Pass `{"roundId": "<id>"}` alone to reopen an existing round. Creating a round with an existing `roundId` or `"qc-standby"` fails closed without overwriting.
- **Review return:** Pass `request` + `findings` (plus optional `afterReview` or `perQuestion`, without `roundId`/`brief`/`questions`/`comparisons`) to return forked or independent review findings as a fresh round ID.
- **Draft context pill:** **Attach draft context** attaches a clearly marked non-submitted, non-imperative draft snapshot (`updateModelContext`) while leaving the card editable. Any subsequent edit or submission invalidates the attached pill (`Draft outdated`) so stale answers do not linger.
- **Failure & recovery:** Lock persistence is awaited before `sendMessage`; stale conflicts (locked or unlocked) abort sending and reconcile state. Unknown/non-cancel send errors remain locked (`Delivery outcome unknown`). Load timeouts/errors show an explicit **Retry load** / **Continue as unverified draft** screen instead of silently unlocking. Host connection errors surface a visible recovery notice.

## Codex Visualize details

Run `render.py` with JSON on stdin (quoted heredoc), setting `SKILL_DIR` to this skill directory, `THREAD_DIR` to the thread visualization directory, and `CARD_SKILL` to the loaded name (`skill-craft:question-cards` or `question-cards`, else empty). Choose a lowercase hyphenated filename in `THREAD_DIR`.

- **Keyboard & navigation:** Up/down arrows preview options; left/right navigate without changing saved answers; click or Enter confirms and advances; T resumes a custom draft; Escape leaves the text field or cancels a countdown; D and C scroll to detailed reasoning and opposing case; more than 5 questions adds a jump menu.
- **Timer cancellation:** Back, a changed choice, scrolling to read, focusing the custom field, inspecting details during the countdown, Escape, Cancel, or loss of focus cancels automatic submission for the round. Use manual Finish for custom answers, edits, restored rounds, and review returns.
- **Sizes & legacy replies:** Keep each draft ≤ 2,000 Unicode characters (else shorten or reply in chat) and full replies ≤ 10,000 UTF-8 bytes (else offer copy-to-chat without truncating). For legacy compact follow-ups, locate the original card by exact round ID and version, map letters in order (A = first option), and verify count and choices before acting.
