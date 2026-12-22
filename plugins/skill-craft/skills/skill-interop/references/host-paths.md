# Install destinations (skill-craft)

Each host has one normal route. Do not use both on one host, or a skill loads twice.

| Host | Normal route |
|------|--------------|
| Claude Code | `claude plugin marketplace add whichguy/skill-craft`, then `claude plugin install skill-craft@whichguy` |
| Codex | `codex plugin marketplace add whichguy/skill-craft`, then `codex plugin add skill-craft@whichguy` |
| Grok Build | `grok plugin marketplace add whichguy/skill-craft`, then `grok plugin install skill-craft --trust` |
| Antigravity | `agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/skill-craft` |
| Cursor | imports Claude Code's installed copy; no separate command |
| Gemini CLI | `gemini extensions install https://github.com/whichguy/skill-craft` |
| OpenCode | no skill marketplace: `./install.sh` from a checkout |
| Hermes | opt-in only: `./install.sh --hermes-only` from a checkout |

ShipLoop and its companion skills are in a second plugin, `shiploop`, installed the
same way. Maintainers refresh the first five hosts after a release with
`scripts/release-refresh.py`.

## `install.sh` (skill-dir)

Repo root `./install.sh` (skill-craft monorepo) installs skill packages into local skill homes.
Without a host flag it installs for **OpenCode only**. Name any other host with its flag, or
use `--all` for all six in the table below; Antigravity and Gemini CLI have no `install.sh` route.

- **Claude / Grok / Codex / Cursor / OpenCode:** symlink into skill homes
- **Hermes:** **materialized copy** (default), not an abs-symlink to an external checkout

Optional `--agents` symlinks thin agent cards for Claude and Grok only; it exits 64 unless
`--claude-only`, `--grok-only` or `--all` is given. Foreign real destinations are never overwritten.

## Skills

Per skill leaf (`skill-interop`, or any `skills/<name>` / `--from DIR`), when that host is selected:

| Host | Destination | Mode |
|------|-------------|------|
| Claude Code | `~/.claude/skills/<leaf>` | symlink |
| Grok Build | `~/.grok/skills/<leaf>` | symlink |
| Codex | `~/.codex/skills/<leaf>` | symlink |
| Cursor | `~/.cursor/skills/<leaf>` | symlink |
| OpenCode | `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/<leaf>` | symlink |
| Hermes (host) | `~/.hermes/skills/software-development/<leaf>` | **copy** |
| Hermes (Docker bind) | `/opt/data/skills/software-development/<leaf>` when `~/.hermes` is mounted at `/opt/data` | same tree as host |

Hermes provenance marker (outside the leaf):

`~/.hermes/skills/software-development/.skill-craft/<leaf>.json`

### Hermes materialization ≠ synced content

The Hermes leaf is a **local materialization** of skill-craft (or `--from`) source.
It is not the git SoT and should not be edited in place. Re-run `./install.sh` to refresh
a **managed** copy (marker present). Foreign real trees (no marker) are skipped forever.

If `~/.hermes` is a git work tree, prefer gitignoring skill-craft materializations so the
hermes home repo does not track divergent copies. `install.sh` may print a gitignore hint;
it does not write `~/.hermes/.gitignore`.

## Agents (`--agents` with `--claude-only`, `--grok-only` or `--all`)

Only when `agents/<leaf>.md` exists in the repo. **Claude + Grok only** — Codex, Cursor, OpenCode, and Hermes are skipped.

| Host | Destination |
|------|-------------|
| Claude Code | `~/.claude/agents/<leaf>.md` |
| Grok Build | `~/.grok/agents/<leaf>.md` |
| Codex | *(not installed)* |
| Cursor | *(not installed)* |
| OpenCode | *(not installed)* |
| Hermes | *(not installed)* |

## Examples

```sh
# All skills under skills/, OpenCode only (the default host)
./install.sh

# All skills, all six hosts, Hermes included
./install.sh --all

# skill-interop only (OpenCode)
./install.sh --skill skill-interop

# Explicit all skills
./install.sh --skill all

# Arbitrary leaf under skills/
./install.sh --skill my-skill

# External package (leaf = basename)
./install.sh --from /path/to/sample-skill

# Skills + thin agent cards (Claude/Grok; --agents needs one of these host flags)
./install.sh --claude-only --skill all --agents
./install.sh --grok-only --skill all --agents

# One host
./install.sh --skill skill-interop --claude-only
./install.sh --skill skill-interop --grok-only
./install.sh --skill skill-interop --codex-only
./install.sh --skill skill-interop --hermes-only
./install.sh --skill skill-interop --cursor-only
./install.sh --skill skill-interop --opencode-only

# Force modes (for the selected hosts)
./install.sh --all --skill skill-interop --symlink   # all six symlink (overrides Hermes copy)
./install.sh --all --skill skill-interop --copy      # all six materialize

# Preview
./install.sh --claude-only --skill skill-interop --agents --dry-run
```

Sources in this repo: every `skills/<name>` with `SKILL.md`. Agent cards: `agents/<leaf>.md`.

OpenCode's [Agent Skills documentation](https://opencode.ai/docs/skills/) defines
its global location as the documented XDG config path. `install.sh` never
creates or edits `opencode.json`, permission settings, provider configuration, or
experimental task flags. OpenCode also searches the Claude-compatible global
skill directory. Matching symlinks to one source package are a shared install;
an isolated OpenCode 1.18.31 `debug skill` check selected one native `ask-agent`
root in that arrangement. Divergent copies with the same name are not a portable
selection contract, so keep one source per name or use `--opencode-only`.

Architecture: [published skill-craft architecture](https://github.com/whichguy/skill-craft/blob/main/docs/ARCHITECTURE.md).
