---
bump: minor
---
Extend Antigravity `finish-feature-loop` hooks and `agy-goal-state.mjs` to arm on `/shape-and-ship` (including `/goal ... /shape-and-ship`, preserving read-only `cancel`), track open items with `open-item` (`actionable`, `needs-owner`, `deferred` with trigger, `dropped`, `done`), block `complete` while `actionable` or `needs-owner` items remain, surface remaining open items in `Stop` and `/compact` recovery messages, and auto-resume a `paused` loop when a `Question Cards · qc-...` reply arrives.
