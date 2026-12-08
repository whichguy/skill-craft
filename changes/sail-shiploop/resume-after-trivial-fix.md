---
bump: patch
---
`--resume` no longer repeats or loses a trivial fix: a kept one stays on the branch and the voyage goes on to the next rung, and a rejected one stays recorded as rejected, is not tried again, and its rung counts as passed. A rejected material fix still runs its cycle again.
The voyage state is written after each judged cycle, finished fix and passed rung, so a voyage killed between them resumes without running any of them twice.
The repair session's failure digest names every failing suite and test; output that does not fit is counted, with the path of the whole log.
Each fix in `voyage-state.json` keeps every verification (pass or fail, logs) and every improver or repair session (folder, host, model, minutes), and its banner and learnings entry say when it needed a repair and how many verifications it took.
