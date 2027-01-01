# skill-craft

**Host-neutral portable skills monorepo.** Skills live under `skills/<leaf>/` and install into
Antigravity, Claude Code, Codex, Grok, Cursor, OpenCode, and Hermes.

For setup and marketplace distribution across hosts, start with
[docs/distribution.md](docs/distribution.md).

Architecture (layers, binding, install honesty): [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

This is **not** [claude-craft](https://github.com/whichguy/claude-craft).

| Repo | Role |
|------|------|
| **skill-craft** (this repo) | Skill source of truth and the marketplace for Antigravity, Claude, Codex, Grok, Cursor, and Gemini CLI; `install.sh` for every host including OpenCode |
| **claude-craft** | Claude Code plugin marketplace (GAS, wiki, review suites, …) |

## skill-craft vs claude-craft

- **skill-craft** is host-agnostic. There is no required root `.claude-plugin`. Skills follow an
  [agentskills.io](https://agentskills.io)-style unit: a directory with `SKILL.md` (and optional
  `prompts/`, `scripts/`, `references/`).
- **claude-craft** is a Claude Code **plugin marketplace** (plugins with commands, agents, hooks).
  Different packaging, different install path.

Use **skill-craft** for portable skill packages and their plugin distribution. Use
**claude-craft** for its separate product suites.

## Skills in this monorepo

<!-- skill-craft:inventory:start -->

**27 skills (25 published across 2 plugins, 2 repo-local).** Generated from skill frontmatter and `catalog/plugins.json` by `scripts/sync-plugin-views.sh`.

### `shiploop` plugin (8 skills)

| Skill | Version | Purpose |
|-------|---------|---------|
| [ask-agent](skills/ask-agent/SKILL.md) | 0.12.4 | A delegation skill, not an agent type. Ask native agents to work in the background, continue useful work in the main conversation, and incorporate their results when they return.… |
| [ci-strategy](skills/ci-strategy/SKILL.md) | 0.1.1 | Use when designing, auditing, or refactoring a repository's CI strategy and test-tier pipeline (for ShipLoop test-strategy/release-plan or standalone repos): stop overtesting… |
| [improve](skills/improve/SKILL.md) | 0.7.7 | Use when a repository candidate needs a deliberate review-and-improvement loop: use recent Git history, make warranted changes, run meaningful checks, and repeat until a pass… |
| [improve-agent](skills/improve-agent/SKILL.md) | 0.1.3 | Use when Improve should run in a fresh native agent instead of this conversation: start one agent that runs /improve in its own context, keep useful parent work going, then… |
| [in-parallel](skills/in-parallel/SKILL.md) | 0.1.2 | Use for "in parallel" or when one goal should be divided among independent native agents and returned as one verified aggregate. One coordinator owns decomposition, progress,… |
| [plan-dispatcher](skills/plan-dispatcher/SKILL.md) | 0.6.7 | Use when executing or resuming an agreed dependency graph with one main dispatcher and parallel native workers: claim ready steps, preserve launch state, collect result evidence,… |
| [shiploop](skills/shiploop/SKILL.md) | 2.31.5 | Markdown-authoritative delivery harness. Start or resume once, follow the script's current action packet, and submit its exact callback until the script reports completion with… |
| [test-harness](skills/test-harness/SKILL.md) | 0.1.3 | Run a repository's test suite and audit what the run did beyond its exit code: unintended writes to tracked files, leftover artifacts, live service calls, secret-shaped or… |

### `skill-craft` plugin (17 skills)

| Skill | Version | Purpose |
|-------|---------|---------|
| [adversarial-review](skills/adversarial-review/SKILL.md) | 0.1.1 | Have an independent model try to break a proposed change and return its findings as testable hypotheses, each with the smallest experiment that would refute it. Use before… |
| [agentic-execution](skills/agentic-execution/SKILL.md) | 0.1.4 | Decide what to keep in the main session and how much context to delegate for complex work. Use for delegation boundaries, effort selection and compact evidence handoffs. |
| [c-plan](skills/c-plan/SKILL.md) | 0.1.2 | Resolve ambiguous user prompts by choosing whether to answer now, answer with assumptions, ask 1–2 high-value clarification questions, replan, or stop. Use when the best response… |
| [compare-prompts](skills/compare-prompts/SKILL.md) | 0.1.4 | Compare two prompt versions (A vs B) by running both against a directory of test input files, then evaluating results on three dimensions in priority order: quality > tokens >… |
| [compare-ui](skills/compare-ui/SKILL.md) | 0.1.1 | Compare UI layouts side by side. Produce two independent drafts, check rendered task fidelity, and get a blind recommendation before choosing a design. |
| [converge](skills/converge/SKILL.md) | 0.1.1 | Resolve an open discussion or investigation through scenarios, alternatives, evidence and a readiness verdict. Use for a decision or implementation-ready plan before committing… |
| [finish-feature](skills/finish-feature/SKILL.md) | 0.9.8 | Resume or deliver authorized work from a conversation under one durable Goal. Use for verified Git increments through publication and closure with Codex Goals, Claude Code /goal… |
| [illustrated-authoring](skills/illustrated-authoring/SKILL.md) | 0.8.1 | Create or substantially revise human-facing Markdown and HTML explanations, guides, reports, and technical documentation with purposeful illustrations, medium routing,… |
| [plan-docs-review](skills/plan-docs-review/SKILL.md) | 0.2.10 | Review any design spec, ADR/RFC, or implementation plan against the working repository's docs/ folder (use cases, anti-use cases, evidence/journals, architecture decisions, and… |
| [project-chat-sync](skills/project-chat-sync/SKILL.md) | 0.1.0 | Bring selected regular Claude or Claude Code conversations into a Codex project, or refresh existing mirrors with new context. Use in Claude to prepare the handoff and in Codex… |
| [question-cards](skills/question-cards/SKILL.md) | 0.15.1 | Present unresolved decisions as interactive question cards. Stack editable pre-answers and compare recommendation points, evidence and when each option wins. Use alone, with… |
| [rubric-eval](skills/rubric-eval/SKILL.md) | 0.2.3 | Evaluate a prompt change against a rubric over a scenario catalog: run arms on a subject model (Grok by default), grade blind with one evidence-first judge, and decide by… |
| [run-status](skills/run-status/SKILL.md) | 0.5.0 | Show a status board for any work that runs longer than about 2.5 minutes (a deploy, a test or build run, a migration, a research or review agent, a merge-and-test cycle),… |
| [scoped-test](skills/scoped-test/SKILL.md) | 0.1.7 | Choose a focused test suite for a specific change using project use cases, requirements, evidence and the actual diff. Use for test impact analysis, regression selection or… |
| [shape-and-ship](skills/shape-and-ship/SKILL.md) | 0.9.2 | Shape a feature idea with the user and carry agreed work through verified delivery. |
| [skill-interop](skills/skill-interop/SKILL.md) | 0.3.2 | Use when authoring or reviewing a portable multi-host agent skill (Claude Code, Codex, Grok, Cursor, Antigravity, OpenCode; Hermes opt-in): scaffold a prompt-only skill, make a… |
| [test-runner](skills/test-runner/SKILL.md) | 0.1.2 | Execute a supplied selection of established checks or monitor a specific CI run. Return compact evidence for the requested revision and flag missing results. Use scoped-test for… |

### Internal / repo-local skills (2 skills, not published in marketplace plugins)

| Skill | Version | Purpose |
|-------|---------|---------|
| [sail-shiploop](skills/sail-shiploop/SKILL.md) | 1.3.1 | Sail the ShipLoop end to end from a skill-craft source checkout: run progressive E2E sea-trial voyages with live ShipLoop Hub browser streaming, independent review and fresh… |
| [shiploop-run-review](skills/shiploop-run-review/SKILL.md) | 0.6.3 | Review a ShipLoop E2E run on the owner's Run Review page: export the run's measured numbers, write findings, advice and options for the owner to tick, check that review file, and… |

<!-- skill-craft:inventory:end -->

Operator guides: [ShipLoop developer guide and design record](skills/shiploop/README.md),
[historical planning-artifact handoff implementation/qualification record](docs/shiploop-planning-artifact-handoff-plan-2026-09-19.md)
(supporting references; dispatcher step contracts remain the worker assignment),
[Improve and release-candidate limits](skills/improve/README.md), and
[completed ShipLoop proposals](docs/shiploop-proposal-closeout.md).

**External (not in this monorepo):** [lennox-s40](https://github.com/whichguy/lennox-s40) — thermostat skill; install from that clone. Its catalog pin is in `catalog/external-plugins.json`.

Port inventory: [docs/PORT.md](docs/PORT.md). After editing a skill, add a
change note under `changes/<leaf>/` ([format](changes/README.md)) instead of
editing its version. `plugins/`, the catalogs and this inventory are release
output written by `python3 scripts/release.py`; see the
[release checklist](docs/skill-release-checklist.md).
## Install (`install.sh`)

Installs `skills/<leaf>` into local skill homes. Claude/Grok/Codex/Cursor get **symlinks**.
Hermes gets a **materialized copy** (refreshable managed install; foreign real trees skipped).
Never clobbers a foreign real file/directory. Wrong/dangling symlinks are only replaced with `--relink`.
Switching an existing symlink install to a managed copy needs `./install.sh --copy --relink`;
without `--relink` the symlink is skipped. `--relink` is the only spelling (no `--force`), and
`--skill all` the only all-skills value.

```sh
./install.sh                         # OpenCode (plugin hosts use shiploop@whichguy / skill-craft@whichguy), every skills/<leaf>
./install.sh --skill skill-interop   # one skill
./install.sh --skill all             # explicit: all skills under skills/
./install.sh --from /path/to/pkg     # external package (leaf = basename)
./install.sh --claude-only --agents  # also agents/<leaf>.md → Claude (or --grok-only)
./install.sh --claude-only           # single host
./install.sh --grok-only
./install.sh --codex-only
./install.sh --hermes-only
./install.sh --cursor-only
./install.sh --opencode-only
./install.sh --all                   # all six hosts (Claude, Grok, Codex, Hermes, Cursor, OpenCode)
./install.sh --grok-only --claude-only --cursor-only --codex-only  # these four hosts
./install.sh --relink                # fix wrong/dangling symlinks
./install.sh --copy                  # force copy mode (all hosts)
./install.sh --symlink               # force symlink (overrides Hermes copy default)
./install.sh --status                # report state=… per host (no writes); Claude also reports plugin-track / double-install
./install.sh --uninstall             # remove only owned installs
./install.sh --dry-run               # print actions only
```

| Host | Destination | Mode |
|------|-------------|------|
| OpenCode | `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/<dest>` | symlink (default host) |
| Claude Code | `~/.claude/skills/<dest>` | symlink |
| Grok | `~/.grok/skills/<dest>` | symlink |
| Codex | `~/.codex/skills/<dest>` | symlink |
| Cursor | `~/.cursor/skills/<dest>` | symlink (never `~/.cursor/skills-cursor`) |
| Hermes | `~/.hermes/skills/software-development/<dest>` | **copy** (+ `.skill-craft/<dest>.json` marker) |

`dest` is the source leaf.

`install.sh` never writes host hook config. A marketplace install carries a skill's hooks:
its `host-hooks.json` is generated into each host's plugin hook file, which Antigravity, Claude Code,
Grok, Codex and Cursor load with the plugin. For a skill-directory install, ShipLoop's
own `scripts/shiploop-hook install --host HOST` registers its
[keepalive](skills/shiploop/references/keepalive.md) hooks. Use one route per host.

With `--agents`: `~/.claude/agents/<leaf>.md` and `~/.grok/agents/<leaf>.md` when present.
Re-running install refreshes managed Hermes copies; foreign Hermes trees print `Skipped (foreign)`.

## Marketplace

This repository is the marketplace. Antigravity, Claude, and Codex read
`.antigravity-plugin/marketplace.json`, `.claude-plugin/marketplace.json`, and
`.agents/plugins/marketplace.json`; Grok and Cursor read `.grok-plugin/` and
`.cursor-plugin/`; Gemini CLI reads `gemini-extension.json`. OpenCode has no
skill marketplace and uses `install.sh`.

```sh
# Claude Code — install ShipLoop and/or standalone Skill Craft skills
claude plugin marketplace add whichguy/skill-craft
claude plugin install shiploop@whichguy
claude plugin install skill-craft@whichguy

# Codex
codex plugin marketplace add whichguy/skill-craft
codex plugin list --marketplace whichguy --available --json
codex plugin add shiploop@whichguy
codex plugin add shiploop-hooks@whichguy  # Review the four hooks in /hooks
codex plugin add skill-craft@whichguy

# Antigravity
agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/shiploop
agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/skill-craft

# Grok
grok plugin marketplace add whichguy/skill-craft
grok plugin install shiploop --trust
grok plugin install skill-craft --trust

# Gemini CLI (public skills only; repo-internal maintainer skills excluded)
gemini extensions install https://github.com/whichguy/skill-craft
```

Codex keeps the four ShipLoop hooks in [a separate plugin](docs/distribution.md#shiploop-hooks-in-codex). When upgrading an existing installation, update ShipLoop first to avoid duplicate hooks.

Two skill plugins ship from `catalog/plugins.json`: `shiploop@whichguy` (ShipLoop
and its companion delivery skills: `/shiploop:shiploop` in Claude,
`$shiploop:shiploop` in Codex) and `skill-craft@whichguy` (standalone
skills for planning, prompt evaluation, adversarial review, and skill authoring:
`/skill-craft:skill-interop` in Claude, `$skill-craft:skill-interop` in Codex).
The repo-internal maintainer skills (`internalSkills` in that file) stay outside
`plugins/` and are exposed inside this checkout via `.agents/skills/` and
`.claude/skills/`. Moving from the earlier single-plugin layout
(`skill-craft@whichguy` 4.x) is covered in
[distribution.md](docs/distribution.md#moving-from-per-skill-plugins).
Register a local checkout by passing its absolute root to `marketplace add`.
Do not also link the same skills by skill-dir. Start a new Codex thread after
installing the plugin.

### Install lifecycle

| Mode | Action |
|------|--------|
| **Dev (skill-dir)** | `./install.sh --claude-only --skill <name> [--agents] [--relink]` (default host: OpenCode) |
| **Antigravity, Claude, Codex, Grok or Cursor plugin** | install `shiploop@whichguy` and/or `skill-craft@whichguy` from this marketplace (above) |
| **Gemini CLI extension** | `gemini extensions install https://github.com/whichguy/skill-craft` |
| **Upgrade skill-dir** | `git pull` + re-run install; use `--relink` if links point elsewhere |
| **Uninstall skill-dir** | `./install.sh --skill <name> --uninstall` (removes only owned installs, every host) |


### Grok and Cursor marketplaces

This repo also contains generated native catalogs at `.grok-plugin/marketplace.json`
and `.cursor-plugin/marketplace.json`. Both reference the generated `plugins/shiploop`
and `plugins/skill-craft` packages in this checkout. They omit
the external plugins listed in `catalog/external-plugins.json`. Only
`scripts/release.py` regenerates the catalogs. See
[distribution instructions](docs/distribution.md) for local use, updates, and publication.

## Unit of a skill (agentskills.io)

A skill is a directory containing at least:

```text
skills/<name>/
  SKILL.md                 # frontmatter + card
  prompts/                 # optional prompt bodies
  scripts/                 # optional CLI tools
  references/              # optional docs/checklists
```

## Tests

```sh
bash test/run-all.sh                                  # full hermetic regression
bash test/run-all.sh --group quick --changed-from origin/main  # baseline + suites for your changes
bash test/run-all.sh --group ask-agent                # helper and consumer boundaries
bash test/run-all.sh --group shiploop-composition     # cross-skill integration
bash test/run-all.sh --group ask-agent --group shiploop-composition --list
```

Local and GitHub runs share one explicit catalog, and `test/run-all.sh` is the
only runner command. Ordinary PRs and `main` pushes run `quick` against changed
files; release pushes run `release` (every suite but the 26 long ones); a daily
schedule and CI/catalog infrastructure edits run `full`. Full includes the source E2E apparatus, with balanced ShipLoop shards.
CI uses latest stable runtimes and retains source/version/result receipts.
Component unions execute shared entries once. See [test/README.md](test/README.md)
for the exact policy, cleanup rules, current-Dispatcher qualification and the
separate installed/native/live evidence boundaries.

Hermes is an optional integration, not a prerequisite for repository CI.
Mocked host-binding tests remain in the hermetic suite; tests needing real engines,
installed skills, credentials or environment-specific projects are explicitly
opt-in through `bash test/run-integration.sh --help`.
See [test/README.md](test/README.md) for test groups, prerequisites and evidence boundaries.

## License

MIT — see [LICENSE](LICENSE).

## Shared plugin packages

Skill **SoT** is always `skills/<name>/`. Marketplace hosts consume public **plugin views** defined by `catalog/plugins.json`:

```text
plugins/<plugin>/             # plugins/shiploop/ and plugins/skill-craft/
  .antigravity-plugin/plugin.json
  .claude-plugin/plugin.json
  .codex-plugin/plugin.json
  .cursor-plugin/plugin.json
  assets/icon.png
  hooks.json                  # Antigravity root hooks (shiploop only)
  hooks/                      # Claude/Grok and Cursor hooks, empty Codex declaration (shiploop only)
  skills/<leaf>/              # materialised copy of skills/<leaf> (not a symlink)
  agents/…                    # optional real files
```

Claude `git-subdir` installs **do not follow** relative symlinks outside the pin path,
so each plugin view is a **materialised copy**. `plugins/` and `gemini-extension.json`
are release output:
`scripts/release.py` regenerates them with `scripts/sync-plugin-views.sh` and
commits them, so between releases they lag `skills/`. After editing a skill, add a
change note and check a build of the current source instead:

```sh
python3 scripts/build-packages.py "$(mktemp -d)/build"   # prints the build dir
```

Package tests build the same way (`test/package_build.py`). Never commit
`sync-plugin-views.sh` output by hand. Copy and `--check` ignore `__pycache__/`
and `*.pyc`; bytecode next to a leaf script is not view drift.

Catalog entries select `./plugins/<plugin>` (or the per-plugin Antigravity GitHub
Release `.zip` archives), not a bare skill leaf.
