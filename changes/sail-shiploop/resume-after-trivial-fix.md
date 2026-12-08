---
bump: patch
---
`--resume` neither repeats nor loses a finished fix: a kept one stays on the branch and the voyage goes on, and a rejected one stays recorded as rejected and is not tried again.
The voyage state is written after each judged cycle, finished fix and passed rung, so a voyage killed between them resumes without running any of them twice.
The repair session's failure digest names every failing suite and test; output that does not fit is counted, with the path of the whole log.
Each fix in `voyage-state.json` keeps every verification (pass or fail, logs) and every improver or repair session (folder, host, model, minutes), and its banner and learnings entry say when it needed a repair and how many verifications it took.
