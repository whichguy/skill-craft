---
bump: patch
---

Commit dirty or untracked `.gitignore` on accepted `prepare` completion before W1's lint base snapshot is captured (respecting workspace exclusions and uncited in-place edits), commit untracked declared paths during work-item step commits, and forbid `&&`, `||`, and newline command chaining in the stage callback prompt contract and status-hook command parser.
