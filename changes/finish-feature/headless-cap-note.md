---
bump: patch
---
Document in `references/host-claude.md` that `~/.claude/settings.json` `env.CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` overrides child shell env vars (so unattended headless `claude -p "/goal ..."` runs must enforce `--max-turns` and `--max-budget-usd`).
