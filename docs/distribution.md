# Install and distribute Skill Craft

```mermaid
flowchart TD
  S[Authoritative skills] --> I[Local installer]
  I --> H[Grok Claude Cursor Codex OpenCode]
  S --> P[Generated shiploop and skill-craft plugins]
  S --> G[Gemini CLI extension]
  P --> A[Antigravity marketplace and GitHub Releases]
  P --> N[Grok and Cursor catalogs]
  P --> M[Claude and Codex catalogs]
```

Edit `skills/<leaf>/`, then add a change note under `changes/<leaf>/`
([format](../changes/README.md)). At release, `scripts/release.py` runs
`./scripts/sync-plugin-views.sh`, which copies each public skill from
`catalog/plugins.json` into its assigned plugin (`plugins/shiploop/skills/<leaf>/`
or `plugins/skill-craft/skills/<leaf>/`), excludes `internalSkills` from
`plugins/`, and derives host metadata from frontmatter and `catalog/plugins.json`.
Each native catalog lists both plugins once (`./plugins/shiploop` and
`./plugins/skill-craft`), so hosts expose them as `shiploop:<leaf>` and
`skill-craft:<leaf>` (Claude `/shiploop:shiploop`, Codex `$shiploop:shiploop`,
`/skill-craft:skill-interop`). Root `gemini-extension.json` serves Gemini CLI. All
hosts receive the same skill body; host-specific files describe how to find it.

## Your own use

Claude, Codex, Antigravity, Grok and Cursor install skills from the `shiploop`
and `skill-craft` marketplace plugins ([entry points](#marketplace-entry-points));
Gemini CLI installs the root extension (`gemini extensions install https://github.com/whichguy/skill-craft`). OpenCode has no
skill marketplace, so `install.sh` links it from the source checkout; without
host flags the installer targets only OpenCode (Hermes needs `--hermes-only`):

```sh
./install.sh --dry-run
./install.sh
./install.sh --status
```

To develop against the checkout on a plugin host, link it explicitly (for example
`./install.sh --claude-only --skill shiploop`) and disable the plugin meanwhile;
`--status` warns when an enabled `shiploop` or `skill-craft` plugin would load the same skill
twice. Add `--skill shiploop` to select one skill. Links use `~/.grok/skills`, `~/.claude/skills`, `~/.cursor/skills`, `~/.codex/skills`, and
`${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills`. Keep the checkout in place. Update with `git pull` and rerun
the installer when new skills are added. Restart the host session to refresh discovery.

OpenCode's [Agent Skills documentation](https://opencode.ai/docs/skills/) defines
the XDG path above as its native global target. The installer does not edit
`opencode.json`, permissions, provider configuration, or experimental flags. OpenCode
also discovers `~/.claude/skills`. In an isolated OpenCode 1.18.31 check, matching
Claude and native symlinks to the same `ask-agent` source produced one selected
native skill root. Treat those links as one shared source, not independent copies.
Do not rely on that selection for divergent source trees or copied versions: keep one
source for each name, or use `--opencode-only` when the native path must be unambiguous.

Cursor also discovers Claude/Codex skill directories. Its native links point to
the same canonical files. Do not install another plugin copy of a skill already
provided through skill-dir. Claude's installer status distinguishes
`confirmed-enabled`, `disabled`, and `cached-state-unknown` plugin records. Only
confirmed enabled records produce an active-duplicate warning. When enablement
is unknown, inspect `claude plugin list --json` for the host's current state.

## Marketplace entry points

`whichguy/skill-craft` is the one marketplace for every host:

| Host | Index | Packages |
|------|-------|----------|
| Claude Code | `.claude-plugin/marketplace.json` | `plugins/shiploop`, `plugins/skill-craft`, and external pins |
| Codex | `.agents/plugins/marketplace.json` (falls back to the Claude index) | Same selection |
| Antigravity | `.antigravity-plugin/marketplace.json` (`plugins/<plugin>/.antigravity-plugin/plugin.json` + root `hooks.json`) | Per-plugin deterministic GitHub Release `<plugin>-<version>.zip` + `sha256` (or `tree/main/plugins/<plugin>`) |
| Grok | `.grok-plugin/marketplace.json` | `plugins/shiploop`, `plugins/skill-craft` |
| Cursor | `.cursor-plugin/marketplace.json` | `plugins/shiploop`, `plugins/skill-craft` |
| Gemini CLI | `gemini-extension.json` (`gemini-v<version>` GitHub Release `.tar.gz`) | Public skills & agents only (`internalSkills` excluded) |
| OpenCode | none (no skill marketplace) | `./install.sh` skill directories |

All marketplace indexes and `gemini-extension.json` are generated at release
(`scripts/release.py` runs `scripts/sync-plugin-views.sh`). Marketplace catalogs
are named `whichguy` after the publisher and point at `./plugins/shiploop` and
`./plugins/skill-craft` (or `<plugin>-v<version>/<plugin>-<version>.zip` in
`.antigravity-plugin/marketplace.json`). Install IDs are `shiploop@whichguy` and
`skill-craft@whichguy`. Two repo-internal skills (`sail-shiploop`,
`shiploop-run-review`) stay outside `plugins/` and are
symlinked locally inside this checkout via `.agents/skills/` and `.claude/skills/`.
Lennox S40, Until Loop and Workflow are published from their own repositories and
pinned by full commit in `catalog/external-plugins.json`; they are listed in the
Claude and Codex indexes only.

`plugins/`, `gemini-extension.json`, and the indexes are **release output**.
They change only in a release commit made by `scripts/release.py`, so users of a
marketplace install receive released packages, never work in progress. Each plugin
updates when its `version` (in `catalog/plugins.json`) changes, which happens when
its skills change or on output-only drift; each skill keeps its own `version:` for
the changelog.

Plan Dispatcher is an ordinary skill here (`skills/plan-dispatcher`), shipped in the `shiploop`
plugin alongside ShipLoop, Improve, Improve Agent, Ask-Agent, In-Parallel, CI Strategy, and Test Harness. Backchain, its former planning sibling, was retired on 2026-11-16
(docs/backchain-efficiency-journal-2026-11.md, Round 16); its research harness stays in the
separate Backchain development checkout.
Improve remains owned here and includes its own compatible runtime; the standalone
Until Loop entry does not replace Improve's selected source.

### Grok

Use the local source checkout while developing:

```sh
grok plugin marketplace add /absolute/path/to/skill-craft
grok plugin list --available --json
```

After publishing the native index, consumers register `whichguy/skill-craft`.
Install either plugin with `grok plugin install shiploop --trust` or `grok plugin install skill-craft --trust`, only
after reviewing its contents. Grok
supports these same-repository local source entries and the existing
`.claude-plugin/plugin.json` package manifests. Its installed user guide documents
this under **Plugins → Create your own marketplace**.

### Claude Code and Codex

```sh
claude plugin marketplace add whichguy/skill-craft
claude plugin install shiploop@whichguy
claude plugin install skill-craft@whichguy

codex plugin marketplace add whichguy/skill-craft
codex plugin list --marketplace whichguy --available --json
codex plugin add shiploop@whichguy
codex plugin add shiploop-hooks@whichguy
codex plugin add skill-craft@whichguy
```

For local development, pass the absolute `skill-craft` checkout path to
`marketplace add`. To pick up a release, follow
[Refreshing after a release](#refreshing-after-a-release): on Claude and Grok a
marketplace refresh alone leaves the installed plugin on the old version. When
upgrading from a pre-split `4.x` `skill-craft` install, update `skill-craft` before
installing `shiploop` so moved skills do not collide. Start a new Codex task after
installing. See the [Codex marketplace reference](https://developers.openai.com/plugins/build/plugins#marketplace-metadata).

### Antigravity

Antigravity (`agy` CLI and the Antigravity App) loads native plugins from
`plugins/<plugin>/.antigravity-plugin/plugin.json` and plugin-root
`hooks.json` (generated from `skills/*/host-hooks.json` for `shiploop`), and also
consumes the generated root catalog `.antigravity-plugin/marketplace.json` backed
by deterministic `ZIP_STORED` release archives (`scripts/antigravity-zip.py`)
uploaded to GitHub Releases `<plugin>-v<version>` (`--latest=false`) on every
release push (`scripts/release-push.py`):

```sh
agy plugin validate https://raw.githubusercontent.com/whichguy/skill-craft/main/.antigravity-plugin/marketplace.json --strict
agy plugin validate https://github.com/whichguy/skill-craft/tree/main/plugins/shiploop
agy plugin validate https://github.com/whichguy/skill-craft/tree/main/plugins/skill-craft --strict
agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/shiploop
agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/skill-craft
agy plugin list --json
```

`--strict` passes on `.antigravity-plugin/marketplace.json` (whose deterministic
release `.zip` archives omit `.claude-plugin`, `.codex-plugin`, `.cursor-plugin`,
and `hooks/`) and on `plugins/skill-craft`; validating the multi-host subfolder
`tree/main/plugins/shiploop` directly emits one expected multi-host warning
(`hooks/hooks.json: never loaded` in favor of root `hooks.json`).

`agy plugin install` unpacks each plugin (`shiploop` with ShipLoop + companion delivery skills + native `PostToolUse` and `Stop` keepalive hooks, and `skill-craft` with standalone skills) into
`~/.gemini/config/plugins/<plugin>`, which is shared live across the
Antigravity App and `agy` CLI (`/<skill-name>` or progressive disclosure). Re-running
the same `agy plugin install` command after a release replaces the existing
installation in place. For isolated local smoke testing without publishing, pass
the generated directory path (`/absolute/path/to/skill-craft/plugins/<plugin>`).

#### Hourly refresh & session update notice (optional)

Antigravity plugins cannot self-register global hooks or scheduled daemons, so the thin
wiring stays local in `~/.gemini/config/hooks.json` and
`~/.gemini/config/sidecars/antigravity-skill-craft-refresh/sidecar.json`. The portable
scripts live in this repository (`scripts/antigravity-refresh-gate.py` and
`scripts/antigravity-skill-refresh-hook.py`):

```sh
python3 -B scripts/antigravity-refresh-gate.py --print-setup --tz America/Los_Angeles
python3 -B scripts/antigravity-refresh-gate.py --dry-run
python3 -IS -B scripts/antigravity-skill-refresh-hook.py --status
```

The refresh gate checks commit-pinned `.antigravity-plugin/marketplace.json`, updates only
already-adopted plugins with SHA-256-verified archives and bounded retries on transient
network errors, preserves intentionally disabled plugins, exempts the bundled resident MCP
server processes (`question_cards_mcp.py` and `diagram_annotator_mcp.py` inside `skill-craft`)
from live-process blocking with UTC `(pid, lstart)` `pending_reload` tracking (while still
blocking on non-MCP scripts and `shiploop` runs), and suppresses single-blip
notifications. The `PreInvocation` hook lazily maintains a local skill-version ledger and
sends bounded update notices to active/resuming sessions that loaded a stale `SKILL.md`
(zero wakeups on idle sessions). Override defaults with `ANTIGRAVITY_CONFIG_DIR` or
`SKILL_REFRESH_*` environment variables.

### Gemini CLI

Gemini CLI loads root `gemini-extension.json`, or consumes the pre-built tarball
`skill-craft-gemini-<version>.tar.gz` uploaded to the `gemini-v<version>` GitHub
Release (marked `--latest`, built by `scripts/gemini-archive.py` to include only
`gemini-extension.json`, `LICENSE`, `README.md`, public `skills/`, and public
`agents/`, excluding `internalSkills`, `test/`, `docs/`, and `plugins/`):

```sh
gemini extensions validate .
gemini extensions install https://github.com/whichguy/skill-craft
```

#### Moving from per-skill plugins

Earlier releases published one plugin per skill (`shiploop@skill-craft-market`),
and `4.x` bundled all skills into `skill-craft@whichguy`. Update `skill-craft`
first, then install `shiploop`:

```sh
claude plugin marketplace update whichguy
claude plugin update skill-craft@whichguy --scope user
claude plugin install shiploop@whichguy --scope user
```

For Codex, install ShipLoop after upgrading the marketplace, then follow [ShipLoop hooks in Codex](#shiploop-hooks-in-codex).
Grok: `grok plugin marketplace update whichguy`, `grok plugin update skill-craft`, then `grok plugin install shiploop --trust`.
Plugins from other repositories (Until Loop, Workflow) are separate sources; keep them.

### ShipLoop hooks in Codex

Install `shiploop@whichguy` for skills and `shiploop-hooks@whichguy` for status and keepalive. Codex checks every file in the hook package apart from excluded runtime artifacts. An update to a different skill can now leave all four approvals intact. Changes to shared code used for run status, routing or completion can still require review.

**Upgrading from bundled hooks** — [check for live runs](#check-for-live-runs-before-refreshing-codex-antigravity-or-grok) first. Finish or pause work before changing either installation. Upgrade the main plugin first.

```sh
codex plugin marketplace upgrade whichguy
codex plugin list --marketplace whichguy --json
```

Verify that the installed ShipLoop package has an explicitly empty `hooks/codex.json` and the main manifest points to it. If it still lists commands, finish updating the main plugin before installing the companion. Omitting the file can cause Codex to load Claude hooks.

```sh
codex plugin add shiploop-hooks@whichguy
```

Open a fresh session and review the commands and their source in `/hooks`. Expect exactly two PostToolUse entries for Bash, one Stop and one SessionEnd under `shiploop-hooks@whichguy`. Review these new identities once. Approval remains a human decision. An inventory check against an older saved baseline may separately report removed and added keys.

| What you see | Recovery |
|---|---|
| Entries from both ShipLoop packages | Disable the companion until the main plugin has the empty declaration. Check for separately installed user hooks as well. |
| Missing or mismatched companion, or several cached main versions | Pause the run, refresh the pair and check the active versions. Resolve stale installs through the plugin manager. Start a new session and resume from the saved run directory. |
| A modified companion | Inspect the package changes and review the commands in `/hooks` before approving them again. |
| Rolling back to bundled hooks | Remove the companion with `codex plugin remove shiploop-hooks@whichguy` before restoring the previous main release. Recheck the four entries under the original name. |

### Question Cards across hosts

For [visual Question Cards](../skills/question-cards/visuals.md), the portable renderer pairs current approved previews with explicit choices. Use adjacent frames for native live Goal input. A changed frame invalidates the dependent comparison and answer applicability. Verify image display in the intended host separately from local rendering and bridge tests.

For a missing fact on Codex, `scripts/route.py` dispatches a standalone `shortAnswer` card through Visualize; Antigravity supports the same `{shortAnswer, evidence, impact}` single-fact mode natively through `question_cards_mcp.py`. It requires explicit submission and conveys no approval. Other adapters without this form disclose the limitation before asking for free text. Reuse known answers and honor text requests throughout, including after resume. Scored decisions retain the existing contract.

`skills/question-cards/` is one portable skill shipped in `skill-craft@whichguy` across every host. All hosts share the same decision-triage and comparison contract in `SKILL.md` (check project records first, define scope and complete paths with 2–4 options `A–D`, classify `decide`/`disclose`/`ask`, stack editable pre-answers, split 100 holistic recommendation points, explain priority/strength/confidence and switching vs reversal conditions, keep concise decision cues visible above `Finish` while collapsing detailed option analysis — rendered as compact stacked per-option cards when expanded — and context/sources into drawers below, and keep approvals explicit). Antigravity and Codex currently share one `cards.html` UI through independent host adapters, while the architecture permits each harness to evolve its richest native UI without reducing other hosts to a lowest common denominator (see `skills/question-cards/hosts.md`):

| Harness | Current rendering adapter | Always-on host pointer (optional, local) |
|---------|---------------------------|------------------------------------------|
| **Antigravity** | Bundled SEP-1865 MCP App (`skills/question-cards/host-mcp.json` → plugin root `mcp_config.json`, zero-dependency Python 3 stdlib `question_cards_mcp.py`, pinned `@modelcontextprotocol/ext-apps` IIFE bridge) exposing `present_question_cards` (inline, `scrollable: false`) and `open_question_cards_pane` (`aux_pane`; `{}` opens standby, `{"roundId": "<id>"}` reopens an existing round) for both multi-option rounds and `{shortAnswer, evidence, impact}` single-fact cards, with cross-process locked `PLUGIN_DATA` persistence, awaited lock-before-send, instant Finish, 2.25 s cancelable `autoSubmit` (decision rounds only), non-imperative draft context pill invalidated on edits, and visible connection-failure recovery | `~/.gemini/config/rules/use-question-cards.md` (`trigger: always_on`) |
| **Codex** | Evidence and consequence for owner-only facts through `scripts/route.py`. Invalid assessments stop before fallback. Physical action notices need no form. During an active Goal, `--live-goal` prepares a Markdown comparison and native inline answers because Finish may queue even with Steer enabled. See [delivery and recovery](../skills/question-cards/hosts.md#live-codex-goal). Otherwise use the Codex Visualize inline HTML widget (`skills/question-cards/scripts/render.py` → `window.openai` bridge) with keyboard navigation, 2.25 s cancelable Finish, editable pre-answer stack, and contrarian review | `~/.codex/AGENTS.md` |
| **Claude Code** | Structured `AskUserQuestion` fallback (`SKILL.md` `## Fallback`) preserving pre-answers, 100-point weights, trade-offs, and switching conditions today, ready for a richer Claude-native UI adapter when the host supports inline interactive surfaces | `~/.claude/CLAUDE.md` |
| **Cursor / Grok / Gemini CLI / OpenCode** | Same `SKILL.md` contract via the host's native question picker or numbered chat fallback (disclosing why on fallback) | Host global instructions |

Plugins cannot self-install global user rules, so keeping a short, thin pointer in each host's global rules file (pointing at `skill-craft:question-cards` rather than duplicating the skill body) preserves card routing for ad-hoc questions, `/plan`, decision cards, close-out choices, and post-compaction turns.

In Antigravity, `skill-craft@whichguy` bundles both MCP Apps directly (`cards` and `diagrams`; no separate companion plugin; the pre-minified bridge `skills/question-cards/assets/question-cards-ext-apps-bridge.min.js` is rebuilt via `scripts/build-question-cards-bridge.mjs` in a temp dir). After updating `skill-craft`, reload MCP servers or restart Antigravity so the resident stdio servers pick up the new version. Because both `release-refresh.py` and `antigravity-refresh-gate.py` exempt the resident `question_cards_mcp.py` and `diagram_annotator_mcp.py` processes from Antigravity's live-run process guard (while still blocking live `shiploop` and non-MCP plugin processes), routine releases do not deadlock while Antigravity is open.

### Install IDs and skill namespaces

The marketplace selects a package; the plugin name supplies the skill namespace.
Public skills ship in either `shiploop` (ShipLoop and its companion delivery skills)
or `skill-craft` (architecture, planning, prompt engineering, and skill authoring),
so hosts namespace each skill by the plugin it belongs to. Keep bare `name: <leaf>` in the source
card: the host adds `<plugin>:` when it loads the plugin. Do not
put `<plugin>:` into the source card's name.

| Identity | ShipLoop example | Skill Craft example | Purpose |
|----------|------------------|---------------------|---------|
| Marketplace | `whichguy` | `whichguy` | Catalog registration on every host |
| Plugin install ID | `shiploop@whichguy` | `skill-craft@whichguy` | Install or remove the plugin |
| Plugin skill in Codex | `$shiploop:shiploop` | `$skill-craft:skill-interop` | Select the installed plugin's skill |
| Plugin skill in Claude | `/shiploop:shiploop` | `/skill-craft:skill-interop` | Select the installed plugin's skill |
| Plugin skill in Antigravity | `/shiploop` | `/skill-interop` | Select the installed plugin's skill |
| Skill-dir skill in Codex | `$shiploop` | `$skill-interop` | Select the separately side-loaded skill |

In a fresh task, the host exposes the packaged `skills/shiploop/SKILL.md` as
`shiploop:shiploop`. If a side-loaded `shiploop` also exists, a bare
`$shiploop` does not establish that the marketplace copy was selected. Inspect
the loaded card's path and plugin identity when verifying an installation. A
bare `/shiploop` is not a registered command in headless Claude; use the
qualified name.

The generated Codex action prompts and package README use the qualified plugin
identity. The source card retains its portable bare name for skill-dir installs.

This distinction follows the [OpenAI plugin namespace contract](https://developers.openai.com/plugins/build/plugins#create-a-plugin-manually)
and [Claude plugin skill namespacing](https://code.claude.com/docs/en/plugins#create-your-first-plugin).
`bash test/native-marketplace-adapters.test.sh` checks the generated invocation
examples; runtime discovery remains a separate host check.

### Cursor

The plugin has a generated `.cursor-plugin/plugin.json`. The root marketplace
uses same-repository paths, as required by the
[Cursor multi-plugin format](https://cursor.com/docs/reference/plugins).

For a local plugin smoke test, first remove skill-dir installs of the same skills.
Place or symlink the generated `plugins/shiploop` or `plugins/skill-craft` directory under
`~/.cursor/plugins/local/<plugin>`, reload Cursor, and inspect **Customize →
Plugins** and **Skills**. Do not link the whole monorepo there. Remove the test
link when finished. This tests the package; it is not a public catalog submission.

Cursor also supports a personal marketplace import in the current desktop UI:
**Customize → Browse Marketplace → Add Marketplace → Import from GitHub**. Select
**Scope: User** and enter the source repository root exactly as
`https://github.com/whichguy/skill-craft`. That repository
owns the required root
`.cursor-plugin/marketplace.json`; the retired `skill-craft-market`
repository has no Cursor index. Cursor does not document a ref or `/tree/<branch>` URL syntax for
this field, so use the repository root. To stage a different default branch without
changing the production repository, use a separate staging repository with a valid
root marketplace index.

Verified in Cursor 3.27.22 on 2026-11-01: with the repository registered, **Browse Marketplace → Whichguy → skill-craft →
Add** installs the one `skill-craft` plugin (2.32.1, 23 skills, identical to `plugins/skill-craft` at the indexed commit),
cached under `~/.cursor/plugins/cache/whichguy/skill-craft/<commit>`. The Cursor CLI registers the same marketplace without the
UI, at user scope on the account: `cursor-agent plugin marketplace add https://github.com/whichguy/skill-craft`, and
`cursor-agent plugin marketplace list --format json` shows each registration's `gitRef` and `lastIndexedAt`. The CLI has no
plugin install command; the install is the click.

A registration holds one commit. `add` resolves the ref it is given (the default branch when none is) to the commit that
ref names at that moment, stores that commit as `gitRef` and indexes it; `update` re-indexes the same commit and does not
advance it. Observed on 2026-11-01 (Cursor 3.27.22, twice: `main` moved on from `f5fb7d6446bb461e1a771a7bc64effaabd6822d1` while
the registration stayed there) and again on 2026-11-15 (Cursor 3.30.14, Cursor Agent 2026.09.23-86fc751): a registration added
with `--git-ref main` stored `0eb91fc0bc1860ee158c822d62b81e65c3099a18`, and once `main` had reached
`581791995824c9bce0d7ea32098f664caf67b5a7`, `update` moved `lastIndexedAt` and kept that commit. That is how three registrations
of this repository (`whichguy`, `skill-craft`, `whichguy-skill-craft`), indexed at commits from 2026-09-16 to 2026-09-27 and one
of them still on the per-skill catalog, sat side by side and stale.

The owner's decisions about the registration, both on 2026-11-15. In the morning: never pin it; register the repository root on
its default branch (no `--git-ref`, or `--git-ref main`), never a commit or a tag. Cursor still snapshots the commit, so each
release then needed a re-registration, a reload and a click. In the evening the owner said they did not want it pinned, or unable
to update by itself, and chose **no Cursor registration and no native install of skill-craft on a machine that has Claude
Code**: Cursor runs Claude Code's copy.

Cursor imports Claude Code's installed plugins and marks them **Imported**. It watches `~/.claude/plugins/installed_plugins.json`,
`known_marketplaces.json` and `cache/`, and shows a plugin newly installed in Claude Code within seconds (2026-11-15: 1.8 s and
1.2 s for two plugins). With no native copy, the Installed list shows skill-craft **Imported** at the version Claude Code has installed: 2.42.0
with 26 skills on 2026-11-15, read in the app after the registration was removed and Cursor was quit and reopened (Round 12,
F34 to F38 of [the portability journal](shiploop-portability-audit-journal.md)). So Cursor's refresh after a release is Claude
Code's, `claude plugin update skill-craft@whichguy` and `claude plugin update shiploop@whichguy`, followed by a Cursor launch: a running Cursor did not react to a version
bump for 15 minutes.

On such a machine do not run `cursor-agent plugin marketplace add` for this repository and do not click **Add** for `shiploop` or `skill-craft`:
that installs a native copy pinned to one commit, and the native copy is the one the app shows (2026-11-15: v2.41.1 with 27
skills stayed on screen while Claude Code had 2.41.2 with 26; Round 12, F36). If a registration exists, remove it with
`cursor-agent plugin marketplace remove whichguy`; the app keeps the registration it loaded until it is quit and reopened. Do
not press **Uninstall** on the Imported row: that row is Claude Code's copy, and what the button does to it is untested.

A machine with Cursor but without Claude Code has nothing to import, so it takes the native route, which is pinned: register the
repository root, reload the app (first check that every sidebar chat reads Completed), then **Customize → Browse Marketplace →
Personal → Whichguy → Add** for `skill-craft` and `shiploop`. After each release repeat the remove, the add, the reload and the Add, because
`update` re-indexes the same commit and does not advance it. After a `remove` and a relaunch the plugin was no longer
installed (Round 11, F30), so the Add is a fresh install; if a running app still shows the old install as **Added**,
**Uninstall** it, which leaves Cursor's cloud agents without the plugin until the next Add, reload the window, then **Add**.
Once the marketplace plugins are installed, move any copies under `~/.cursor/plugins/local/` out of the way so the
skills do not load twice.

Team-scoped marketplace import remains a Teams or Enterprise administrator action
through **Dashboard → Settings → Plugins → Import from Repo**. A public listing
additionally requires submitting the public repository through
[Cursor's publication form](https://cursor.com/marketplace/publish) and passing
review. See [Cursor plugin distribution](https://cursor.com/docs/plugins).

Cursor's own documentation names the one route that tracks a branch: a team marketplace imported from GitHub with Auto Refresh,
which needs the Cursor GitHub app installed on the repository and re-indexes at most once every 10 minutes. It needs a Teams
plan (one team marketplace) or Enterprise, and it was not tried here (Round 12, F39).

### Refreshing after a release

Run the guarded multi-host refresh helper from the clean, fast-forwarded canonical
checkout so Claude Code, Codex, Antigravity, Grok, and Cursor update together and
verify both public plugin versions (`shiploop` and `skill-craft`) and every bundled
skill's version (including `shiploop` and newly added skills):

```sh
python3 scripts/release-refresh.py --repo /Users/dadleet/src/skill-craft
python3 scripts/release-refresh.py --repo /Users/dadleet/src/skill-craft --check-only
```

`release-refresh.py` refuses when the checkout carries unreleased `changes/` notes
or unsynced plugin views, checks for live runs executing from the real host plugin
paths before touching Codex, Antigravity, or Grok, runs each host's refresh sequence,
and fails closed if any host's installed `shiploop` or `skill-craft` plugin version,
inner skill versions, or bundled skill inventory disagrees with the release.
On Codex, the helper verifies the main plugin’s empty hook declaration before
adding the companion. It checks the compatibility marker and the companion’s
files against the release. Even a selective marketplace upgrade can update
an installed ShipLoop pair. Review any new or changed entries in `/hooks` yourself.

A targeted Codex check also verifies other installed packages in the
release catalog, including the ShipLoop pair. On POSIX
the marketplace upgrade and plugin installation children use a creation
mask of `022`. Private logs keep the caller’s mask. Under `077`, a new
checkout can produce owner-only executables. Refreshing the same revision
can leave those modes unchanged.

If the installed hook scripts match the published bytes but lack the
published executable bits, the following opt-in pilot can restore those
bits in the private Codex installation. Use a clean released checkout,
wait for live runs to finish and keep trust settings unchanged.

```sh
python3 scripts/release-refresh.py --host codex --plugin skill-craft --repair-codex-hook-modes
python3 scripts/release-refresh.py --host codex --check-only
```

The first command runs a marketplace refresh. The second checks the
installed files. If content, ownership or paths differ, investigate the
installation before attempting another repair. Review hook definitions
and trust in `/hooks` and verify activation in a fresh session.

Under the hood, each host refreshes and reads back differently:

| Host | Refresh the catalog | Move the installed plugins (`skill-craft` first, then `shiploop`) | Read back |
|------|---------------------|------------------------------------------------------------------|----------|
| Claude Code | `claude plugin marketplace update whichguy` | `claude plugin update|install <plugin>@whichguy --scope user`, then restart | `claude plugin list --json` |
| Codex | `codex plugin marketplace upgrade whichguy`; `codex plugin add <plugin>@whichguy` if newly split; [check for live runs first](#check-for-live-runs-before-refreshing-codex-antigravity-or-grok) | verify the updated main package before adding `shiploop-hooks@whichguy`, then start a fresh session | `codex plugin list --marketplace whichguy --json` |
| Antigravity | none (`agy` fetches the GitHub subfolder directly) | `agy plugin install https://github.com/whichguy/skill-craft/tree/main/plugins/<plugin>`; replaces `~/.gemini/config/plugins/<plugin>` in place, so [check for live runs first](#check-for-live-runs-before-refreshing-codex-antigravity-or-grok) | `agy plugin list --json` |
| Grok | `grok plugin marketplace update whichguy` | `grok plugin update <plugin>` (or `install <plugin> --trust` if absent) | `grok plugin list --json` / `grok plugin details <plugin>` |
| Cursor | none: Cursor runs Claude Code's copy (Imported), so the Claude Code row is its refresh | a Cursor launch after `claude plugin update`; do not re-register or Add in Cursor (a native copy pins one commit and shadows the import) | the Installed list rows, or Claude Code's `~/.claude/plugins/installed_plugins.json` |

Checked on 2026-11-09 for 2.36.0 to 2.36.1 (Claude Code 2.1.319, Codex 0.167.0,
Grok 1.0.77, Cursor Agent 2026.09.23):

- **Claude:** after `marketplace update` the plugin was still at 2.36.0:
  `claude plugin update` reported "updated from 2.36.0 to 2.36.1" and says to
  restart to apply the change.
- **Grok:** after `marketplace update`, `grok plugin details skill-craft` still
  reported v2.36.0 (its installed copy is under `~/.grok/installed-plugins/`);
  `grok plugin update skill-craft` then reported "2.36.0 -> 2.36.1".
  `marketplace update` takes the marketplace name, `whichguy`; the URL that
  `grok plugin marketplace list` prints answers "not found".
- **Codex and Cursor** were already current when read, so that check did not
  exercise them. Codex's one-command refresh was checked on 2026-11-04 (2.32.2 to
  2.32.7), and the same day Cursor's CLI re-index left the installed plugin where
  it was ([LEARNINGS](../test/shiploop_e2e/LEARNINGS.md)); the 2026-11-09 byte
  comparison is in [the test-harness journal](test-harness-journal.md).

After a release that adds or changes a skill, also compare one installed skill
directory with the published one: extract `git archive origin/main
plugins/<plugin>/skills/<leaf>` into an empty directory and run `diff -rq`
against each host's copy.

#### Check for live runs before refreshing Codex, Antigravity or Grok

A ShipLoop run calls its CLI by the installed plugin's path, and every packet
repeats that path. On Codex the path names the plugin and version
(`~/.codex/plugins/cache/whichguy/<plugin>/<version>/skills/shiploop/scripts/shiploop`,
using `shiploop` since the plugin split and `skill-craft` in earlier `<= 4.x` releases),
and `codex plugin marketplace upgrade whichguy` deletes every other version
folder. Seen twice while processes of a run started on 3.3.0 (its viewers, and
on the first day its observer) were live from that folder (Codex CLI 0.171.0
when read on 2026-11-20):

- 2026-11-19, refresh for 4.1.0: `3.3.0` and `4.0.0` were gone.
- 2026-11-20, refresh for 4.2.0: `3.3.0` and `4.1.0` were gone.

A run whose CLI is gone would fail its next `check` or `complete`, or the model
would go looking and run a newer CLI against the run's files. Neither was
observed: both times the folder was restored within about a minute, and on
2026-11-19 the run's next `complete`, four minutes later, succeeded.

The other hosts differ:

- **Claude Code** keeps old version folders (36 on 2026-11-20), so its refresh
  leaves a live run's path in place.
- **Antigravity** replaces `~/.gemini/config/plugins/<plugin>` in place on
  `agy plugin install`, so a live Antigravity run executing from that directory
  would have its files replaced mid-run.
- **Grok** updates one folder in place (`~/.grok/installed-plugins/<plugin>-<id>`),
  so a live Grok run would get the new release's files mid-run. No live Grok
  run has been refreshed, so the effect is not measured.
- **Cursor** runs Claude Code's copy.

`python3 scripts/release-refresh.py` checks the real user profile directories
automatically before refreshing Codex, Antigravity, or Grok (ignoring isolated
throwaway E2E homes). To inspect processes manually before refreshing:

```sh
ps -ax -ww -o command | grep -o -E '/[^ ]*(plugins/cache|installed-plugins|\.gemini/config/plugins)/[^ ]*(shiploop|skill-craft)[^ /]*(/[0-9][0-9.]*)?' | sort | uniq -c
```

If a run is live, refresh that host after it ends. To refresh anyway, restore
the deleted version at once. For historical `<= 4.x` releases (`3.3.0`, `4.1.0` —
`diff -rq` showed no difference for either), the cache folder came from
`plugins/skill-craft`; post-split ShipLoop runs come from `plugins/shiploop`
(`Skill-Craft-Release:.*plugin:shiploop@<version>`):

```sh
version=3.3.0
cache=~/.codex/plugins/cache/whichguy/skill-craft
commit=$(git log origin/main -1 --format=%H --grep="^Skill-Craft-Release:.*skill-craft@${version//./\\.}")
scratch=$(mktemp -d)
git archive "${commit:?no release commit for $version}" plugins/skill-craft | tar -x -C "$scratch"
[ -e "$cache/$version" ] || mv "$scratch/plugins/skill-craft" "$cache/$version"
```

Then confirm from the restored path with a command that only reads:
`"$cache/$version/skills/shiploop/scripts/shiploop" view --run-dir <run> --status`.
A call that failed while the folder was missing leaves no line in the run's
`trace.jsonl`, so a clean trace does not show that nothing failed.

## Checking packages

`plugins/` and the catalogs are committed only by `scripts/release.py`, so
between releases they lag the source. Check a build of the current source
instead:

```sh
OUT="$(mktemp -d)/build"
python3 scripts/build-packages.py "$OUT"
python3 scripts/check-marketplace-packages.py --root "$OUT"
python3 test/installed-skill-invocation.test.py
```

`build-packages.py` writes every package, the five host catalogs, `gemini-extension.json`, and the README
inventory into `OUT` without touching the checkout; package tests build the same
way through `test/package_build.py` (or reuse `SKILL_CRAFT_PACKAGES`). The sync
it runs refuses an empty source tree or missing inventory markers. Never run
`sync-plugin-views.sh` to commit its output by hand, and never hand-edit
generated manifests.

Every skill plugin contains its own LICENSE, generated root README, canonical skill
tree, and Antigravity, Claude, Cursor and Codex manifests. Authored skill READMEs remain next
to their SKILL.md. The Codex adapter declares `./skills/`; it does not require
an MCP server. A skill with `host-hooks.json` also gets generated host hook files
under `hooks/` and root `hooks.json` (Antigravity), and its Codex and Cursor manifests name theirs. The offline package checker rejects incomplete payloads,
escaping paths, leftover symlinks and invalid metadata. It is not host approval.

Script-backed cards bind the directory of the **loaded** SKILL.md before running
a quoted absolute bundled-script path. The consumer's working directory remains
the target project. Package resources are read-only; state belongs in that
project or a declared writable data location. In particular, the installed
Skill Interop marketplace helper works without a source checkout. Its optional
`install-local` route instead requires an explicit absolute `MARKETPLACE_INSTALL_SH`
pointing to a trusted source checkout's installer.

Optional real-host checks (installed CLIs required):

```sh
bash test/run-integration.sh marketplace-claude
bash test/run-integration.sh marketplace-codex
bash test/run-integration.sh marketplace-codex-ask-agent
```

These create disposable host profiles and local catalogs, install `skill-craft`
and `shiploop`, invoke `skill-interop` and `rubric-eval` (and `ask-agent` for
`marketplace-codex-ask-agent`) from an unrelated project, and remove the target. They do not inherit
provider credentials, alter personal plugin registrations, call a model, or prove
that remote pins already serve these bytes. Cursor import and public marketplace
review remain separate manual checks.

Remote installs serve only published release commits: cut one with
`scripts/release.py`, then publish it with `scripts/release-push.py` (see the
[release checklist](skill-release-checklist.md)) before giving remote install
instructions to other people. The [external catalog](../catalog/external-plugins.json) pins Lennox and Workflow
by commit. Until Loop follows `main`. The separate **External skills availability**
workflow checks them each Monday at 04:37 UTC and on manual dispatch. It resolves
a floating branch once, reads the manifest and skill card at that commit, and
checks the declared names and pinned versions. It executes no upstream code.

For a failed check, inspect the Actions summary and retry with an authenticated
GitHub CLI using `python3 -B test/external_skills.py`. Investigate missing files
or mismatched versions in the upstream repository before changing a pin.
Network failures leave availability unknown. The check runs independently of
release qualification. Verify installation and behavior on the intended host
separately.

## Runtime limits

Skill discovery is separate from execution. Prompt skills can still reference
optional host agents, external CLIs, or project-specific harnesses.
Benchmark skills retain declared independent-session, harness and project-access
prerequisites; packaging does not manufacture unavailable capabilities.

### ShipLoop's prerequisites

ShipLoop's scripts and hooks need `python3` and `git` on PATH, on Linux or macOS (they use `fcntl`; there is no
Windows support). Their code needs Python 3.9 or newer (the library modules subscript `os.PathLike` and call
`str.removeprefix`), so Apple's `/usr/bin/python3` runs it as it is. That is all `shiploop_pyfloor.FLOOR` holds: it is
what the code needs, not a support policy, and the skill card states no version (owner, 2026-11-18: no artificial
mandates). When `python3` is older still, each entry script runs itself again with the newest `python3` or `python3.N`
on PATH that meets the floor. No particular dependency manager or third-party package is required. The repository's
own tooling, the E2E apparatus included, needs Python 3.15 or newer; the apparatus's throwaway homes put the harness's
own interpreter first as `python3`. CI qualifies latest stable Python (`3.x`, `check-latest: true`) only, so ShipLoop's
floor is checked when it changes, by the local `python-floor` selector (its 76-suite legacy component subset, run with
the caller's `python3`, without selecting another interpreter) under an old `python3`, not on every push.
Below the floor, with no newer Python on PATH, the CLI exits 2 with one line naming the
requirement, and a host hook event does nothing; with no `python3`, the hook entries exit 0 silently. Setting
`SHIPLOOP_KEEPALIVE=off` turns the hooks off whatever the interpreter. Historical behavior measurements:
[the portability audit](shiploop-portability-audit-journal.md).

### Smoke checks after a release

A release is not proven by CI alone: CI runs the source and the built package, not what a stranger installs. After
`scripts/release-push.py`, use a checkout at `origin/main` and Python 3.15 or newer first on PATH.
Step 1 needs the Claude CLI, Git on PATH, and network access to `github.com/whichguy/skill-craft`.
It creates a fresh disposable `CLAUDE_CONFIG_DIR`, downloads the published plugin there, and writes a temporary Git
repository, ShipLoop workspace state and complete command logs under a new scratch directory. The directory must not
exist; the probe leaves it for inspection and never removes existing directories. `PYTHON` may select a supported
interpreter; otherwise it resolves the currently selected `python3`. That absolute interpreter is retained in the clean
environment. Automatic progress observation is disabled so the probe leaves no observer process. Docker is optional:
the old-interpreter check uses only an already-local `node:14` image, without pulling or container network access.
Steps 2 and 3 require the selected authenticated host and network access and launch live model work;
run them only with authorization for that work and its spend (historically about 20 minutes on one machine).

```sh
# 1. No model: install and probe the published plugin in a new disposable Claude config.
#    Use a checkout whose origin/main names the release being checked; the output directory must not exist.
SKILL_CRAFT_CHECKOUT="$PWD" python3 -B test/published-install-smoke.py \
  /tmp/skill-craft-published-install-$(date +%s)

# 2. A live ShipLoop session on the Claude host, on Anthropic's Sonnet 5.5, the harness's default for that host
#    (16 to 21 minutes and $4 to $6 in the two runs so far):
python3 test/shiploop_e2e/run.py --case hello --host claude --source marketplace --max-budget-usd 25

# 3. Optional, the Codex host from a fresh-profile marketplace install (no Anthropic spend):
python3 test/shiploop_e2e/run.py --case hello --host codex --source marketplace
```

For step 1, require `PASS required published clean-install checks` and inspect the scratch directory's numbered
command, stdout, stderr and exit logs. The checks cover native Claude `shiploop@whichguy` install, installed bytes against the recorded
`origin/main` commit's `plugins/shiploop`, all eight entry modes, the installed guard/card agreement (`shiploop_pyfloor.FLOOR`, `3.9` unless bumped),
CLI help and workspace start in a clean environment, and all five hooks quiet without Python. The optional real
old-interpreter check requires CLI refusal exit 2 and quiet hook exit 0; absent Docker, daemon or local image is an
explicit `SKIP`, not a pass of that check. A failed required check exits nonzero. This is a no-model install check;
it does not prove a live session or other hosts. These instructions do not record a new host-install result.
The [2026-11-01 probe and results](experiments/clean-install-20261101/README.md) remain dated evidence only;
the historical script retains its old interpreter and 3.9 prerequisite and is not the current release check.
The separate [marketplace lifecycle procedure](marketplace-e2e-testing.md) checks local-fixture install, upgrade and
removal; it does not replace the published-package checks above.
For steps 2 and 3, read `PASS ... every verdict passed` and the `versions` line, which names the skill-craft and
ShipLoop versions installed; they must match the release. Step 2 proves a real session on the Claude host, but through
`--plugin-dir` on an export of the published tree, not a native Claude install; step 3 proves a real session from a
native Codex marketplace install. The Claude host's
default backend is Anthropic since 2026-11-01; Ollama's monthly usage cap had blocked runs (2026-10-29, 2026-11-01), and
`--backend ollama` still selects it.

Steps 2 and 3 refuse to start while `origin/main` carries an unreleased change note, because the harness insists that what it
tests is what the marketplace serves, and another session's merge can add a note within minutes of a release. The refusal
names the note. If the marketplace payload is still the release you mean to check (`git diff --stat <release commit>
origin/main -- plugins/shiploop .claude-plugin catalog/plugins.json` prints nothing), step 2 can run that
payload through `--plugin-dir`, and the evidence must say that the gate was bypassed and why:

```sh
D=$(mktemp -d) && git archive origin/main plugins/shiploop | tar -x -C "$D"
python3 test/shiploop_e2e/run.py --case hello --host claude --plugin-dir "$D/plugins/shiploop" --max-budget-usd 25
```

Step 3 has no such route, because a native install is its point: wait for the next release, or skip it. Evidence: the 2.27.x
release in [clean-install-20261101](experiments/clean-install-20261101/README.md), and 2.30.0 and 2.31.0, including a refusal
and the route above, in [release-smoke-20261101](experiments/release-smoke-20261101/README.md).
