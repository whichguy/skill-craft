---
bump: patch
---
Under Claude Code, a step that waits on the owner now waits inside an open question card, so a `/goal` cannot loop on it. This holds when the owner answers "later" or waives a step the Goal line does not let them waive.
