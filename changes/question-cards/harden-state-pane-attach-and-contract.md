---
bump: minor
---
Harden Question Cards state safety, side-pane scoping, draft context attachments, and host contract clarity:
- Antigravity `followUp()` now awaits per-round lock persistence (with cross-process `flock`, strict version matching, and per-attempt `lockToken`/`unlockToken`) before calling `sendMessage`, fails closed on unknown send errors, surfaces explicit recovery on `loadState` timeout/error or bridge connection failure, and reconciles unlocked stale conflicts without sending.
- `open_question_cards_pane({})` now returns standby instead of scanning across conversations; pass `{"roundId": "<id>"}` alone to reopen an existing round; creating rounds rejects `"qc-standby"` and uses atomic no-clobber writes so existing round IDs cannot be overwritten.
- `Attach draft context` emits a non-imperative draft snapshot and invalidates the attached pill on subsequent edits or submission.
- Distinguished inline vs side-pane tool result wording (with non-empty 1-line Antigravity card-last rule), reconciled Finish timing between Antigravity and Codex, and moved verbose host adapter mechanics into `hosts.md`.
