---
bump: patch
---
Add an **Iterate on open items before closing** step so authorized Shape and Ship runs triage remaining open items into `actionable` (resolve autonomously within owner rules and loop), `needs-owner` (batch into `question-cards` and pause the host Goal loop), `deferred` (with a concrete trigger), or `dropped` before closing. On Antigravity, delegate deterministic enforcement to `agy-goal-state.mjs open-item`.
