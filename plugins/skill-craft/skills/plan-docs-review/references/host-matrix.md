# Host Matrix — `plan-docs-review`

`plan-docs-review` is a `prompt-only` skill (`prompts/review-plan.prompt.md`, `references/override-and-spec-update.md`), packaged canonically in `skill-craft` (`skill-craft@whichguy`).

| Host | Prompt-only | Scripts | Install / Subagent delegation notes |
|---|---|---|---|
| Antigravity | Verified (`research` / `self` / `agy`) | None | Plugin `skill-craft@whichguy` (`~/.gemini/config/plugins/skill-craft/skills/plan-docs-review/`); independent reviews governed by active workflow skills such as `shape-and-ship` |
| Claude Code | Verified | None | Plugin `skill-craft@whichguy`; global guidance in `~/.claude/CLAUDE.md` (explicitly pass `model: "opus"` on `Agent` spawn per `agent_model_default.py` & `CLAUDE_CODE_SUBAGENT_MODEL`) |
| Codex | Configured | None | Plugin `skill-craft@whichguy`; global guidance in `~/.codex/AGENTS.md` (route via judge tier `Opus via ask` or `Astra, medium`) |
| Grok Build | Configured | None | Plugin `skill-craft@whichguy` |
| Cursor | Configured | None | Plugin `skill-craft@whichguy` |
| OpenCode | Configured | None | Symlink via `skill-craft/install.sh --skill plan-docs-review` (`~/.config/opencode/skills/plan-docs-review`) |
| Hermes | Opt-in | None | Materialized copy via `skill-craft/install.sh --hermes-only --skill plan-docs-review` (`~/.hermes/skills/software-development/plan-docs-review` with `.skill-craft/plan-docs-review.json` provenance marker; never external symlink) |
