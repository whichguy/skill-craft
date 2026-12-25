---
bump: patch
---
Cross-host fixes from the 0.5.0 live validation across Claude Code, Antigravity, and Codex: restore 2-message subagent review as the primary anti-anchoring route (demoting the staged `-plan.md` file to fallback with required visible Turn-1 cases), qualify bundled script paths with `$SKILL_DIR/scripts/`, add Codex record-identity/Goal-creation rules and a 1-line `checkpoint.py` CLI signature, update stale `host-antigravity.md` guidance, support plugin-qualified `/skill-craft:finish-feature` triggers, fail closed on removed Antigravity worktrees without verified `worktreeHeadSha` ancestry, warn successor Goals about prior pending `checkpoint.py` submissions, and add permanent `test/finish-feature-agy-hooks.test.py` coverage.
