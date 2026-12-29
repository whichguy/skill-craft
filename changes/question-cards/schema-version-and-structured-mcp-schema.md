---
bump: minor
---
Add explicit `schemaVersion` (`2` strict current-round validation by default on Antigravity MCP and via `schemaVersion: 2` / `--strict` on `render.py`, with `1` legacy compatibility and unchanged SHA-256 round hashing) and expose structured Draft-07/2020-12-safe MCP tool `inputSchema` definitions on `present_question_cards` and `open_question_cards_pane` (completing Astra #9 on top of `0.8.0`'s review lifecycle).
