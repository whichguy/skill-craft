---
bump: minor
---
The finish line is now posted in the conversation before other work, and problems found outside it are not part of it.
The closure review now passes the exact diff before the last landing, and a repair goes back to the same reviewer; later
unrelated commits on main no longer reopen finished checks. A question card no longer offers to close a Goal, which no
card choice can do. A repository with no CI uses its own test gate as the stand-in.
