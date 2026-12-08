---
bump: minor
---
Delivery is off by default: a passing voyage stops at its verified `sail/<id>` branch, and `--autopilot` delivers it. `--worktree-only` is gone.
Sail has its own subject and improver defaults: the subject is Claude Sonnet at medium, and the improver and repair are Claude Opus at xhigh. The reviewer and the judge keep the harness's own defaults (now Antigravity Orchestrator (Neon)), because the judge needs a read-only sandbox, which it has on Codex and Antigravity only. Every role flag wins over its default; the Sol voyage is `--host codex --effort medium`.
Before anything starts, Sail refuses a judge host the judge cannot run on, naming `--judge-host`. It also refuses a voyage whose judge or improver would run on the subject's own host and model, and says which flags change it. So `--host antigravity` alone is refused; an all-Antigravity voyage gives the judge and improver another Antigravity model.
The roles are recorded in `voyage-state.json` and shown in the report header. `--resume` keeps the recorded roles; a voyage that recorded none resumes on Sail's defaults plus the flags given and says so.
Ctrl-C (or SIGTERM) now stops the child Sail waits on: the same signal to its process group, up to 60 s, then a kill (a second Ctrl-C kills at once). A stopped run's hosts and listeners are cleaned up, the state is saved as `HALT_INTERRUPTED`, and `--resume` runs no finished unit twice: a run that finished but was not assessed is assessed, not launched again.
Known limit: under `--strict`, the comparative qualification's attempts run in Sail's own process group, so Ctrl-C reaches them from the terminal but Sail does not signal them itself, and qualification may start further reviews before the voyage halts.
