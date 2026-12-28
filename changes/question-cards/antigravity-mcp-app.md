---
bump: minor
---
Add Antigravity MCP App support directly inside `skill-craft` via `skills/question-cards/host-mcp.json` (generating `mcp_config.json` in `plugins/skill-craft` only), the shared `cards.html` HostBridge, a zero-dependency Python 3 stdlib stdio server (`skills/question-cards/scripts/question_cards_mcp.py`), and the pinned vendored SEP-1865 `ext-apps` IIFE bridge (`skills/question-cards/assets/question-cards-ext-apps-bridge.min.js`). Supports inline `scrollable: false` + optional `aux_pane`, immediate explicit Finish, `Send now`/`Cancel` countdown on `autoSubmit: true`, non-locking context pill attachment, and review-return support. Codex Visualize and other hosts stay unchanged.
