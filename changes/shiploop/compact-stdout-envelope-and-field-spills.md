---
bump: patch
---
Print a universal compact stdout envelope (<= 8,000 UTF-8 bytes) for packets exceeding 8 KB while keeping the complete packet authoritative on disk (`RUN/packets/<action>.md`, with `next --full` / `context` / `SHIPLOOP_PACKET_STDOUT=full` as escape hatches), and spill oversized `changed-paths` / `follows` / `test_cases` sections via single-pass `render_with_fields()` into `RUN/fields/` so packet files fit in a single `read_file` call across hosts.
