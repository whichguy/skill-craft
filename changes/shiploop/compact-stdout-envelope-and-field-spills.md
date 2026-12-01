---
bump: patch
---
Print a universal compact stdout envelope (<= 8,000 UTF-8 bytes) across active, Improve, and non-active (`done`/`blocked`/`halted`/`paused`) packets exceeding 8 KB while keeping the complete packet authoritative on disk (`RUN/packets/<action>.md`, with `next --full` / `context` / `SHIPLOOP_PACKET_STDOUT=full` escape hatches and fresh-worker pass-through on `ask-agent` inner stages), and spill oversized `changed-paths` / `follows` / `test_cases` / `spec_diff` blocks into wrapped `RUN/fields/` files without overwriting pre-stage inputs during Improve.
