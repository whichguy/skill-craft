# skill-craft architecture

Host-neutral portable skills monorepo. This document is the packaging contract for
`skills/<leaf>/`, multi-host install, and distribution.

## Learnings (replan)

These drove the final packaging model after advisors review and PR1–P4 landing:

1. **Append, do not renumber** Layer 0/1/2 (contract/prompts/scripts). Silent renumber collides with live checklists and other monorepo “L1/L2” uses.
2. **Hermes abs-symlink was a production bug**, not a docs gap — checklist already required copy; tests enshrined the wrong behavior.
3. **Copy without a lifecycle is a regression** — managed copies need a provenance marker + refresh/skip-foreign state machine.
4. **Frontmatter is the SoT** — optional `skill.manifest.yaml` is dual-SoT; enforce name/version/license/platforms/kind on every leaf first.
5. **`plugin.json` must derive from frontmatter** or version/description drift (and mid-sentence truncation) is inevitable.
6. **Enumerate plugin sync from `skills/`**, not `plugins/` — otherwise new leaves never get Claude views and `--check` stays green.
7. **Discovery ≠ execution** for engines — a four-host skill-dir install is not multi-host runtime.
8. **Foreign real destinations** (a leaf installed by something else) must classify as `foreign` and never be clobbered.
9. **Extend `install.sh`**, do not invent `skillctl` as a second install CLI.
10. **CI is required** — hermetic green alone coexists with broken host binding if nothing runs `--check` / install tests automatically.

## Status labels

| Label | Meaning |
|-------|---------|
| **implemented** | True of the repo today; tests or live code enforce it |
| **partial** | Some of the contract is live; remainder is proposed |
| **proposed** | Documented intent; not yet enforced |
| **optional** | May never ship |

## Package concerns (normative names)

Do **not** renumber legacy Layer 0–2. Skill-interop reviews and checklists already use them.

| Concern | Legacy id | Status |
|---------|-----------|--------|
| Contract | **Layer 0** | **implemented** |
| Prompts | **Layer 1** | **implemented** |
| Scripts / CLI | **Layer 2** | **implemented** |
| Skill card (`SKILL.md` router) | review step (not a Layer 1 rename) | **implemented** |
| Runtime binding | append (**SC-L3**) | **implemented** for Hermes materialize |
| Host adapters + distribution | append (**SC-L4 / SC-L5**) | **implemented** (skill-dir install, shared plugin views, Antigravity/Grok/Cursor indexes, Claude/Codex pins) |
| Provenance (managed installs) | append | **implemented** — schema-2 marker + append-only `receipts.jsonl` + `--status` / `--uninstall` |
| Operator / CI | control plane (not a runtime layer) | **implemented** — hermetic suite + GitHub Actions |

Optional numbered aliases: `SC-L0`… only when disambiguating from unrelated monorepo “L1/L2” tiers.

### Layer 0 — contract (**implemented**)

Inputs/outputs, artifacts, success vs failure (including empty/no-op), honest product labels.

### Layer 1 — prompts (**implemented**)

Host-agnostic prompt bodies; placeholders only; no model pins; no host-only sole procedure.

#### Product UI continuity (**partial**; owner decision, 2026-11-06)

Design choices must survive individual runs so later features extend a coherent
product. The [repository knowledge home](../skills/shiploop/references/project-knowledge.md#repository-knowledge-home)
is `docs/shiploop/` in the **product repository**. Requested look and appearance
policy belong in `spec.md`; concrete choices belong in `architecture.md` as
`AD-<n>` decisions under `## Decisions`, linking any product-owned design documents.
Record the choice, rationale, scope and reusable token/component references.
The existing [intent and verification guidance](../skills/shiploop/references/project-knowledge.md#record-intent-not-a-description-of-todays-code)
distinguishes accepted intent, implementation and observed validation in those
records. Run-local notes and conversation history are insufficient.

The [UI planning procedure](../skills/shiploop/references/plan-record.md#concrete-ui-direction)
requires later features to reopen applicable decisions, inspect the current
interface and select concrete choices into their criteria. `architecture.md`
remains the authoritative decision record: implementation packets reference its
applicable decision IDs and sections and may carry relevant excerpts and selected
constraints. Later architecture and design choices are written back to that same
file. Preserve the current
product identity, including reasonable choices made by unattended runs; those
choices remain design decisions rather than newly binding user requirements.
A change needs a reason from the request or current product evidence. Update the
decision in place with its rationale, or move it under `## Superseded` with its
reason and replacement; Git retains earlier versions. The existing
[retention and read-back contract](../skills/shiploop/references/project-knowledge.md#retain-learnings-for-the-next-invocation)
commits and returns the living files in Git-backed runs. It needs no additional
execution-state field or journal.

Script checks cover file presence and decision-ID retention; they do not prove
that a model read or followed a decision. The [UI experiment record](experiments/ui-default-20261105/README.md#design-continuity-review-2026-11-06)
retains an observed gap: the final game's UI decision stayed brief while concrete
values lived only in code. The owner's light Gemini-like starting direction is
governed by the **New graphical UI direction** clause (S-8, S-13, S-14) in the
[standing specification](../test/shiploop_e2e/SPEC.md) and the shipped
[UI profile](../skills/shiploop/references/platforms/ui.md#light-expressive-starting-point).
It informs a new product's first choices; subsequent features inherit that
product's recorded choices and established interface.

### Layer 2 — scripts (**implemented**)

One CLI family per skill; injectable seams; scripts do not re-author planning policy.

### Skill card (**implemented**)

`SKILL.md` is the discovery/router surface. Engines that are CLI-first load this as documentation for chat models, not as the engine’s system prompt.

### Runtime binding — SC-L3 (**implemented** for Hermes materialize)

Binding surfaces are **distinct** (do not collapse into one env var).

| Surface | Role |
|---------|------|
| Package root | Directory containing `SKILL.md` |
| Runtime home | e.g. Hermes hub / container data root |
| Write-safe root | Where engines may create workspaces/traces |
| Target repository | Effectful git work for engines |

**Hermes skill-dir install (implemented):** materialize a **managed copy** under
`~/.hermes/skills/software-development/<leaf>` with provenance at
`…/software-development/.skill-craft/<leaf>.json`. Do **not** abs-symlink an external
host checkout into a tree that is bind-mounted into the container as `/opt/data`.

### Delivery — SC-L4/L5 (**implemented** / **proposed**)

| Track | Status |
|-------|--------|
| Skill-dir symlink (Claude, Grok, Codex, Cursor) | **implemented** |
| Skill-dir materialized copy (Hermes default) | **implemented** |
| Two public plugin views `plugins/shiploop/` (`shiploop:<leaf>`, ShipLoop + its companion delivery skills + hooks) and `plugins/skill-craft/` (`skill-craft:<leaf>`, the standalone skills) via `sync-plugin-views.sh` + `catalog/plugins.json`, which lists each plugin's skills; plus host-specific companions `plugins/shiploop-hooks/` (Codex hooks, `catalog/shiploop-hooks.json`) and `plugins/question-cards-ui/` (Antigravity MCP App UI, `catalog/question-cards-ui.json`); repo-internal `internalSkills` excluded from `plugins/` and symlinked under `.agents/skills/` and `.claude/skills/` | **implemented** |
| Grok/Cursor same-repository catalogs + Gemini CLI `gemini-extension.json` / `scripts/gemini-archive.py` | **implemented** — generated from skill frontmatter and `catalog/plugins.json`; distribution and publication steps in [distribution.md](distribution.md) |
| `plugin.json` metadata/icon/hooks/prompts derived from `SKILL.md` + `catalog/plugins.json` | **implemented** (`scripts/skill-frontmatter-to-plugin-json.js`; sync exhaustively partitions `skills/`) |
| Root catalogs in this repository, all named `whichguy` (install `shiploop@whichguy`, `skill-craft@whichguy`); external plugins pinned in `catalog/external-plugins.json` | **implemented** |
| Release output (`plugins/`, catalogs, `gemini-extension.json`, versions) written only by `scripts/release.py`; enforced by `scripts/check-release-boundary.py`, which also re-verifies each release commit's output against its source | **implemented** |
| Host hooks: a skill may declare `after-shell`, `turn-end`, `session-end` (Claude Code, Codex, Cursor and Grok) and `after-skill` (Claude Code) in `skills/<leaf>/host-hooks.json`. The generator merges each plugin's skill hooks into `plugins/<plugin>/hooks/` (Claude/Grok `hooks.json`, Codex `codex.json`, Cursor `cursor.json`) and the plugin's root `hooks.json` (Antigravity). For ShipLoop, the Codex manifest explicitly selects an empty hook file to suppress Claude fallback. Only `shiploop-hooks@whichguy` registers the four Codex hooks. The companion packages its own executable dependencies without publishing duplicate skills. Cursor keeps its own hook file. Hook commands may only run executables in their skill's own `scripts/`, as enforced by `scripts/check-marketplace-packages.py` | **implemented** |
| `install.sh --status` / `--uninstall` (owned only) | **implemented** |
| skillctl | **optional / not planned** (use `install.sh`) |

ShipLoop's Stop and SessionEnd cleanup holds the session binding lock while
releasing that session's claim. If a hook is interrupted while waiting for the
owner lock, the binding and claim remain available for a later cleanup attempt.
See the [keepalive contract](../skills/shiploop/references/keepalive.md#hosts).

### Operator / CI (**implemented**)

- Hermetic suite: `bash test/run-all.sh` (**implemented**) is the one runner
  command and, with no group, the complete local aggregate. Named groups
  (`core`, `shiploop`, `shiploop-1|2|3`, `ask-agent`, `shiploop-composition`,
  `e2e-apparatus`) select from the one canonical inventory in
  `test/suite_catalog.py`. `--group quick [--changed-from REF]` runs a light
  fixed baseline plus eligible suites matching the files changed since REF; exact
  cataloged runner edits include full-only suites. `smoke` is the fixed baseline
  and `affected` is quick minus smoke, a disjoint union equal to quick. Quick
  is partial evidence, never a full-regression claim. `--group prompt` runs the
  four packet-size suites and the packet obligation ledger plus the changed
  suites, the loop for a ShipLoop prompt edit. `--jobs N` (default: CPU count, capped at 8) runs suites side by
  side and still reports them in catalog order. No installed AI host or engine is required; core's bundled mock also
  covers marketplace-style binding from an empty unrelated directory.
- Release boundary: `python3 scripts/check-release-boundary.py --base REV` (**implemented**)
  runs inside CI's `plan` job before suite selection. Ordinary commits need a
  `changes/<leaf>/` note for every skill or agent card they change; each
  release commit is checked out in a temporary worktree and its
  `sync-plugin-views.sh --check` must pass there. Between releases
  `plugins/` lags source, so package tests read a `scripts/build-packages.py`
  build instead. The job independently verifies the exact candidate and ancestor
  push base, fails on absent/invalid/missing/unrelated history, and uses the PR
  merge candidate's validated first parent. Manual/scheduled checks are explicitly
  not applicable.
- CI: `.github/workflows/ci.yml` (**implemented**); `test/ci_policy.py` selects
  the tier. A single existing prompt-only skill card with optional notes for that leaf
  runs the `card` group under quick. Both Git revisions must identify a regular
  prompt-only card. Frontmatter, package, invocation and all direct targets run.
  Other ordinary PR/main ranges run quick against changed files with `fast` beside it. Unknown
  or non-ancestor ranges and exact selection/runner/catalog infrastructure paths
  run full. A push containing a release commit (including non-tip releases) runs the
  release tier, every suite but the long ones in `suite_catalog._NIGHTLY_IDS`, in eight
  shards. Full escalation takes precedence. A main push can reuse the successful
  [candidate matrix](skill-release-checklist.md#guarded-publication) after the boundary
  passes. Missing, skipped or ambiguous evidence runs the matrix again. A daily scheduled run (14:23 UTC) runs full: it covers the long suites and is
  the drift canary for the floating runtimes and runner image. Manual dispatch requires
  an explicit `tier=quick`, `tier=release` or `tier=full`.
  Manual quick is promoted to full for an unknown parent/range or CI infrastructure edits.
  The ordinary quick group stays one job unless the committed-cost four-worker FIFO estimate exceeds
  600 seconds, then `quick-1` and `quick-2` use a deterministic LPT partition of the
  identical quick selection (60-second fallback costs). Catalog order, exhaustive
  disjoint membership and changed-range inputs are preserved. This scheduling
  threshold affects scheduling only. Full covers the entire catalog in `core`
  (including the E2E apparatus) and three ShipLoop shards. A separate `fast`
  job repeats the short checks for early feedback.
  The local `python-floor` selector retains its 76-suite legacy component subset
  using the caller's `python3`; it is not a separate interpreter validation job.
  ShipLoop's own scripts need Python 3.9+ (`shiploop_pyfloor.FLOOR`), and the
  source E2E harness needs Python 3.13+ on macOS (`os.waitid` in `listeners.py`)
  and 3.9+ on Linux. Both CI Python setups use `python-version: '3.x'` with
  `check-latest: true` to qualify latest stable Python on Linux (not older-floor
  qualification). The matrix starts after planning. GitHub runner isolation
  owns cleanup. Source guards and retained artifacts follow each workload.
  The plan summary states the tier and tested SHA. Both Node setups float to the latest stable (`*`,
  `check-latest: true`) and immediately reject prereleases with a shared guard.
  Checks independently validate receipts against the planned base and changed paths;
  full runs discard the base and report affected change scope as UNAVAILABLE.
  Checks always summarize source-bound receipts: selected/completed and scope
  counts (including selected full-only targets, policy deferrals and other-shard
  assignments), failures/incomplete work, slowest suites, runtimes and wall duration.
  Missing, malformed or stale evidence cannot look passed. These scopes establish
  hermetic qualification, not live acceptance. After its suites, including failed suites, each job's
  guard rejects a moved HEAD, staged or unstaged tracked changes, and untracked
  or ignored files other than `__pycache__` bytecode.
- External integrations: explicitly selected via `bash test/run-integration.sh`;
  never pulled into the required CI aggregate. Live Grok E2E audits are also
  opt-in, use `xhigh` with a 7,200-second cap, and are distinct from hermetic
  graph checks. See [test runners](../test/README.md).

## Materialization policy (Hermes)

- A Hermes leaf is a **local materialization** of a skill-craft package, not content owned by the hermes home git repo.
- Source of truth remains `skill-craft/skills/<leaf>/` (or `--from` path).
- Re-run `./install.sh` to refresh a **managed** copy (marker present). Foreign real trees (no marker) are never clobbered.
- Copy mode is keyed on **host** (Hermes default), not on source path.
- Package trees may contain **package-internal** symlinks (targets resolve under the package root); install **dereferences** them into real files on materialize. Symlinks that escape the package root are **refused** (fail closed).
- When `~/.hermes` is a git work tree, install prints a gitignore hint. Operator applies ignore rules; install never writes `~/.hermes/.gitignore`.

## Package kinds

| Kind | Status |
|------|--------|
| `prompt-only` | **implemented** — `metadata.skill_craft.kind` on every `skills/*/SKILL.md` (enforced by `test/skill-frontmatter.test.js`) |
| `script-backed` | **implemented** (same) |
| `mixed` | **implemented** (vocabulary allowed; use when prompts + scripts are both material) |
| `engine` | **proposed** as orthogonal/subtype of script-backed (not a silent replacement for `mixed`) |

Minimum frontmatter contract (**implemented** for all leaves): `name` (= leaf), `description`, `version`, `license`, `platforms` (linux/macos), `metadata.skill_craft.kind`.  
skill-interop additionally requires Hermes-peer fields (`author`, `metadata.hermes.category`, Use-when description).

## Honesty rules

1. **Discovery ≠ execution.** Installing a skill card on four hosts does not prove multi-host runtime.
2. Host matrix cells for engines mean **runtime** capability (transport + binding), not skill-dir success.
3. Abs external symlink into a bind-mounted Hermes skill home is forbidden.
4. Unprovenanced real directories are **foreign** — never claimed as managed installs.
5. Do not overclaim validation/measurement without packaging or an eval backend.

## Dual-track distribution

```text
skill-craft/skills/<leaf>/     # SoT (all hosts skill-dir)
        │
        ├── install.sh ──► opencode/skills/<leaf>   (symlink; plugin hosts only for dev)
        │              ──► ~/.hermes/skills/software-development/<leaf>  (copy)
        │
        ├── plugins/<plugin>/skills/<leaf>/    # public marketplace packages (shiploop, skill-craft)
        │        ▲
        │        ├── Grok/Cursor indexes: ./plugins/<plugin>
        │        ├── Claude/Codex indexes: ./plugins/<plugin>
        │        ├── Antigravity index: <plugin>-v<ver>/<plugin>-<ver>.zip + sha256
        │        └── Gemini CLI extension: gemini-extension.json + gemini-v<ver> tarball
        │
        └── .agents/skills/ & .claude/skills/  # repo-local symlinks for internalSkills only
```

Each public plugin package holds its assigned skills (from `catalog/plugins.json`) and
each skill's agent card, when it has one; repo-internal maintainer skills stay out of
`plugins/` and public archives. `install.sh --from` refuses generated-view paths in a
skill-craft checkout plus any copy whose plugin manifest names the skill-craft
repository (host plugin caches, git-subdir clones), so the canonical skill-directory
links are not repointed at a marketplace copy that still carries its generated manifests.

## Out of scope (product repos)

claude-craft product suites (wiki, gas, async, …) stay host-native. Portable leaves port here; suite hooks/agents may remain in claude-craft.
A portable leaf’s hooks are generated from `host-hooks.json` and ship through its marketplace package or the [Codex hook companion](distribution.md#shiploop-hooks-in-codex).
Hook code must never import or execute a mutable sibling plugin. Continuation commands must refer to the compatible main ShipLoop installation. `install.sh` never writes host settings or hook config.

## Phase completion

| Phase | Content | Status |
|-------|---------|--------|
| PR1 | ARCHITECTURE + Hermes copy lifecycle + CI + honesty | **done** |
| P1 | Frontmatter contract + kinds | **done** |
| P2 | Derive `plugin.json` from `SKILL.md` | **done** |
| P3 | `--status` / `--uninstall` | **done** |
| P4 | `skills/devloop` probe card | **done**; archived 2026-09-26 with `evidence-gates` (see `docs/PORT.md`) |
| Market pins | skill-craft-market → full commit `sha` for every leaf (superseded 2026-09: root catalogs here, release-only output) | **done** |

### Package-internal symlinks (**implemented**)

Package trees may contain **package-internal** symlinks (targets resolve under the package root).
Both **Hermes materialization** (`install.sh`) and **Claude plugin-view sync**
(`scripts/sync-plugin-views.sh`) **validate** then **dereference** them into real files
(`rsync -aL` / `cp -R -L`). Symlinks that **escape** the package root are **refused**
(fail closed; no partial write). Post-sync / post-materialize trees must contain **no**
residual symlinks (Claude git-subdir cannot follow them under `plugins/`).

Plugin packages under `plugins/` must be self-contained real trees. A 2026-09-24
experiment in disposable profiles found that Codex and Grok, installing from a
local-folder marketplace, silently drop a skill directory that is a symlink
leaving the plugin, while their git-clone installs and Claude's local install
dereferenced it. So `plugins/` holds generated copies, written only at release.

The root catalogs select `./plugins/<plugin>` in this repository; each plugin updates
when its `version` (in `catalog/plugins.json`) changes, which only
`scripts/release.py` does, at every release. External
leaves (e.g. **lennox-s40**) are pinned by full commit `sha` in
`catalog/external-plugins.json`; this monorepo must not also ship
`skills/<same-name>/`.



## Exit codes (`install.sh`)

| Code | Meaning |
|------|---------|
| 0 | Success (no refusals) |
| 2 | Needs human / binding incomplete (reserved; used by engine cards) |
| 3 | **Foreign-refused** — install or uninstall hit an unowned path |
| 4 | **Absent** — uninstall found nothing owned |
| 8 | **Drift-blocked** (reserved for drift-aware uninstall) |
| 64 | Usage / flag error |

Foreign trees are never clobbered; refusals are **nonzero** so automation cannot treat a skip as success.

## Residual / quality review discipline

Hermetic residual×2 and similar loops should run in a **detached git worktree**
at a pinned SHA (not a dirty shared checkout). Use quick for routine iteration;
use full regression for runtime/state/graph/callback changes and release
qualification. Capture the chosen suite status mechanically:

```bash
set -o pipefail
bash test/run-all.sh --group quick --changed-from origin/main 2>&1 | tee run-all.log
echo "EXIT=${PIPESTATUS[0]}" | tee -a run-all.log
```

A quick cycle may not claim full-regression coverage. Any cycle may not claim
PASS without a trailing `EXIT=0` line (or attributed non-packaging failures only).

## Related files

- Install: `install.sh`, `skills/skill-interop/references/host-paths.md`
- Interop review: `skills/skill-interop/references/checklist.md`, `anti-patterns.md`
- Ports inventory: `docs/PORT.md`
