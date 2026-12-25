---
bump: minor
---
Auto-stop `run-status` refreshers when `WAITING` has no `running[]` items (after posting the full board once) or when any non-terminal state shows no progress (status file, phases, running items, tailed logs, start time, or file mtime) for more than 60 minutes. Exports `DEAD_STALE_MINUTES`, `STOP_CUE`, and `autoStopReason()`, flattens multiline `summary` lines to prevent banner truncation/spoofing, forwards `fileMtime` into `render()`, and updates `SKILL.md`, `references/hosts.md` (banner-scoped terminal loop break + Desktop Haiku prompt + Display Recovery), and `test/run-status.test.js`.
