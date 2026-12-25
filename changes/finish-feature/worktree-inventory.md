---
bump: patch
---
Add `scripts/worktree-inventory.mjs`, a fail-closed read-only git worktree and branch inventory helper (`--json`, `GIT_OPTIONAL_LOCKS=0`, active-CWD guard, untracked detection, and `unknown_base`/`probe_failed` safety states) referenced from `Starting on main? Create a worktree first`.
