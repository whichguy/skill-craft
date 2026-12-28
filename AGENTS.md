# AGENTS.md — skill-craft

Host-neutral **portable skills** monorepo. Not Claude-first; not a product harness.

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Layout

- **`skills/<leaf>/`** — skill source of truth (`SKILL.md`, optional `prompts/`, `scripts/`, `references/`)
- **`agents/<leaf>.md`** — thin agent cards that point at the skill (Claude/Grok only)
- **`.agents/skills/` & `.claude/skills/`** — relative symlinks exposing repo-internal `internalSkills` locally inside this checkout
- **`catalog/plugins.json`** — source manifest defining public plugins (`shiploop`, `skill-craft`), `geminiExtension`, and `internalSkills`
- **`install.sh`** — multi-host skill-dir install (symlink Claude/Grok/Codex/Cursor/OpenCode; **copy** Hermes)
- **`plugins/<plugin>/`** — release output: public plugin packages generated from `catalog/plugins.json` — `shiploop@whichguy` (`/shiploop:<leaf>`, ShipLoop + companion delivery skills + hooks) and `skill-craft@whichguy` (`/skill-craft:<leaf>`, standalone skills) — with `.antigravity-plugin/`, `.claude-plugin/`, `.codex-plugin/`, `.cursor-plugin/`, `assets/icon.png`, and (for `shiploop`) host hooks; written only by `scripts/release.py`; never edit here
- **`.antigravity-plugin/`, `.claude-plugin/`, `.agents/plugins/`, `.grok-plugin/`, `.cursor-plugin/`, `gemini-extension.json`** — release output: the marketplace catalogs for Antigravity, Claude, Codex, Grok, Cursor, and the Gemini CLI extension manifest
- **`catalog/external-plugins.json`** — plugins published from other repositories, each pinned by commit or following a branch (`until-loop` follows `main`, owner 2026-12-12)
- **`changes/<leaf>/*.md`, `changes/plugin-<plugin>/*.md`** — pending change notes; `scripts/release.py` turns them into a release
- **`test/`** — hermetic checks for skills and install

## Install

```sh
./install.sh                      # OpenCode (plugin hosts use shiploop@whichguy & skill-craft@whichguy), every skills/<leaf>
./install.sh --skill skill-interop
./install.sh --claude-only --skill all --agents
./install.sh --from /path/to/pkg
./install.sh --claude-only --dry-run
```

Hosts: Claude (`~/.claude/skills`), Grok (`~/.grok/skills`), Codex (`~/.codex/skills`), Cursor (`~/.cursor/skills`),
OpenCode (`${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills`), Hermes (`~/.hermes/skills/software-development`, materialized copy + `.skill-craft` marker).

## Conventions

- Skills are **prompt-first** and host-agnostic. Prefer one CLI contract for scripts.
- Layer 0/1/2 = contract / prompts / scripts (do not renumber). Binding + honesty in ARCHITECTURE.
- This repository is the marketplace for every host. `.antigravity-plugin/marketplace.json` (Antigravity remote archives + sha256), `.claude-plugin/marketplace.json` (Claude; Codex legacy fallback), `.agents/plugins/marketplace.json` (Codex), `.grok-plugin/`, `.cursor-plugin/`, and root `gemini-extension.json` are generated side by side from skill frontmatter and `catalog/plugins.json`; none is another source of skill metadata. The Codex catalog additionally lists the independently versioned `shiploop-hooks@whichguy` companion from `catalog/shiploop-hooks.json`, and the Antigravity catalog additionally lists the independently versioned `question-cards-ui@whichguy` MCP App companion from `catalog/question-cards-ui.json`. Only the release tool changes either version. Keep all executable dependencies inside each companion package. Every catalog is named `whichguy` (the publisher) and lists two local skill plugins (`shiploop@whichguy` and `skill-craft@whichguy`) while `internalSkills` stay excluded from `plugins/`. Plugins published from other repositories are listed in `catalog/external-plugins.json`, each with a full commit pin and its version, or with only a `ref` to follow and no version. On release push, `scripts/release-push.py` also builds deterministic `<plugin>-<version>.zip` archives (`scripts/antigravity-zip.py`), verifies sha256 against `.antigravity-plugin/marketplace.json`, publishes `<plugin>-v<version>` GitHub Releases (`--latest=false`), builds `skill-craft-gemini-<version>.tar.gz` (`scripts/gemini-archive.py`) for `gemini-v<version>` (`--latest`), and with `--refresh-hosts` runs `scripts/release-refresh.py`.
- **Source vs release output.** Edit `skills/`, `agents/`, `catalog/`. `plugins/`, the catalogs, `gemini-extension.json`, the README inventory, `CHANGELOG.md`, every frontmatter `version:` field, and `version` fields inside `catalog/plugins.json` are release output: only `scripts/release.py` writes them, in a commit with a `Skill-Craft-Release:` trailer. CI (`scripts/check-release-boundary.py`) rejects ordinary commits that touch them, and checks out each release commit in a temporary worktree to verify its output matches its source. Never commit `sync-plugin-views.sh` output by hand.
- **A release waits for CI.** `scripts/release-push.py` publishes only after the release tier (every suite but the long ones, which run daily) passes on the exact release commit (dispatched on a `release-candidate/` branch); publish with it, never with a plain `git push`. Details: [skill release checklist](docs/skill-release-checklist.md#guarded-publication).
- **Release preflight.** `scripts/release.py` (and its `--dry-run`) refuses a release that ships the `shiploop` skill unless every commit since the last release (all of history before the first) that changes `skills/shiploop/` or `changes/shiploop/` comes before the latest commit touching `test/shiploop_e2e/LEARNINGS.md`, or carries its own `No-E2E-Round: <reason>` trailer (final paragraph with `Co-Authored-By:`, non-empty reason). Merge commits are not counted (a merge of main into a branch adds no change of its own); every non-merge commit they bring in is. The refusal names the uncovered commits. Releases that do not ship `shiploop` are not asked. The ShipLoop E2E round and its journal entry come after the change they vouch for.
- **Every skill change adds a note** `changes/<leaf>/<slug>.md` (`bump: patch|minor|major`; see `changes/README.md`) instead of editing its version, or carries a `No-Change-Note: <reason>` trailer (per commit, in the final message paragraph with `Co-Authored-By:`). An `agents/<leaf>.md` edit needs a note too. Only `scripts/release.py` deletes a pending note. Merge verified work directly to `main`; do not create PRs. Preserve individual commits and their learning messages; never squash.
- Tests that need packages read `scripts/build-packages.py` output (via `test/package_build.py`), never the committed `plugins/`.
- Unit of a skill: agentskills.io-style package (`SKILL.md` + optional tree).
- Discovery ≠ execution for engine multi-host claims.

## Testing

Owner, 2026-12-22: CI should be efficient and still effective, with small or targeted tests finding problems early.
Measurements: [release CI journal](docs/release-ci-journal.md). Tiers: [test guide](test/README.md).

```sh
bash test/run-all.sh --group quick --changed-from origin/main   # baseline + targeted suites for your diff
bash test/run-all.sh --group fast                               # <=15s/file suites + shiploop-head-order (early push/PR check)
bash test/run-all.sh --group release                            # release tier (excludes _NIGHTLY_IDS)
```

- **Small by default.** A new test checks one behavior directly, in-process where it can. Start a real repository,
  process or host only when that is the behavior under test. Aim under 15 s a file (the `fast` group).
  Owner, 2026-12-28: for one existing prompt-only `SKILL.md` and optionally its own change
  note, CI runs frontmatter, packaging, invocation and all directly affected checks.
  Preserve ordinary fast and quick coverage for mixed changes and the release and daily tiers.
  A file over two minutes does not run at release, only in the daily full run: it needs an entry in
  `suite_catalog._NIGHTLY_IDS` and a reason in its commit.
- **Test behavior.** Do not assert wording, host names, counts or file lists unless that text or list is itself the
  contract (a line a gate reads, a generated catalog). In the 100 runs to 2026-12-22 no red was a product defect;
  most were stale assertions of this kind.
- **Targeted while editing.** Run the test file for what you changed first. Before releasing a change to what a long
  file covers, run that file.
- **Red first.** Fix a red `main` or daily full run before new work; a flaky test counts, so fix it or record why
  not. A red daily run opens the issue "Daily full run is red", which a later green one
  closes: look for it when you start work and before a release (`release-push.py` prints
  the latest).
- **Shrink, do not delete.** Cut a long file's cost one file at a time, keeping what it checks. Removing coverage is
  the owner's decision.

## Decisions

Owner, 2026-10-30: before each subsequent change and commit, read the full relevant Git commit messages, including
empty learning-only commits. Recent messages are a starting point; search older history for the affected behavior,
paths and referenced decisions. Use prior measurements, rejected approaches and known unknowns to decide what to do
or avoid. Preserve earlier decisions unless new evidence or an explicit owner decision warrants changing them.

Every completed unit of work gets a very verbose commit message describing what was learned, the actual measurements
and checks, the decision, contrary evidence, remaining unknowns and evidence locations. Cite the full hashes and specific
contents of earlier commits that materially influenced the decision. Distinguish a generic ShipLoop improvement from an
E2E apparatus improvement or retained learning. Unaccepted candidate code stays out of `main`.

Owner, 2026-10-28: a session makes routine decisions itself and records each one (what, why, the evidence) in the
commit message or journal where the work lands. Routine:

- publishing a release once `scripts/release.py`'s preflight and CI pass on a commit that fast-forwards `main`, and
  refreshing the hosts after it (`python3 scripts/release-refresh.py`, updating Claude Code, Codex, Antigravity, Grok, and Cursor together);
- choosing between equivalent fixes;
- launching verification runs.

Ask the owner first for anything one-way or that sets direction:

- deleting data, branches or runs that are not the session's own;
- deploying to the owner's orgs or other external services;
- changing a default that breaks comparability with earlier evidence (the E2E subject model, a baseline);
- a ShipLoop product behaviour trade-off, or any limit on ShipLoop's loops.

Another session's runs, branches and releases stay its own: message that session instead of acting on them.

## First skill

**skill-interop** — author/review portable multi-host skills (Grok, Claude Code, Codex, Hermes).
