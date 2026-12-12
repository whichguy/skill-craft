# External plugins journal

How `catalog/external-plugins.json` lists plugins published from other
repositories, and why. Edit entries later rather than deleting them; mark a
superseded claim with the date and the reason.

## 2026-12-12: until-loop follows `main` instead of a commit pin

**Decision (owner, 2026-12-12).** "I don't want to pin to a specific version. I
just want to use the latest." The `until-loop` entry now has
`"source": {"source": "git-subdir", …, "ref": "main"}` with no `sha` and no
`version`. `lennox-s40` and `workflow` stay pinned.

**Why it came up.** An audit of the owner's Claude setup found until-loop's
Grok recovery gates loaded in Claude on every tool call. The fix lives in the
until-loop repository, not here: commit `1eae53c` on branch
`fix/grok-only-hooks-dec57a` (worktree `/Users/dadleet/src/until-loop-grok-hooks-dec57a`,
journal `docs/host-hooks-journal.md` there) moves Grok's gates to
`hooks/grok.json`, which a new `.grok-plugin/plugin.json` selects. Measured
saving in Claude: one shell start of about 5 ms per tool call and turn end.
The guard already stopped Python, so the audit's 40–50 ms was wrong. skill-craft's
own generated hooks have no Grok-only entries (every `host-hooks.json` hook
targets all its hosts), so nothing in this repository's hooks needed the fix.
Claude gets until-loop only through this catalog entry, which pinned
`v0.10.1` (`332bd11cde1e280d9deaf47e30948a5f1ba0653c`).

**History read before changing the rule (status: firm).**

- `626d8cb96447bf086620c355efcf743854e7c671` (2026-09-24) moved the external
  pins from the retired skill-craft-market repository into this file and added
  the generator's "full 40-character sha pin" refusal. It records no reason for
  the pin beyond carrying them over.
- `95559db4464aaff8d4f835589cbeeeb0155cd794` (2026-10-11) added
  `test/until-loop-vendor.test.py`, whose
  `test_the_marketplace_pin_is_the_vendored_commit` tied this entry to the
  runtime Improve vendors under `skills/improve/runtime/until-loop`. That
  runtime runs only `--isolated` (its `ADAPTER.md`), and ShipLoop and Improve
  use it, not the installed plugin, so the installed plugin may move ahead of it.
  The vendored runtime stays at 0.10.1 with its own `PROVENANCE.json`, about
  1,700 changed lines behind until-loop 0.12.1.
- `694f06eaf` and earlier pin moves were ordinary commits that changed only
  this file. The host catalogs, which are release output, followed at the next
  release. This change works the same way.

**Host behaviour (status: firm for Claude; Codex unprobed).** Claude Code's
marketplace docs: `ref` is "a branch or tag", and without `sha` Claude follows
it. An installed copy moves only when the plugin's computed version changes,
and "The `version` field in the plugin's manifest comes first". until-loop's
`plugin.json` sets its version, so "latest" means the latest version bumped on
until-loop `main`. A catalog `version` would be overridden by `plugin.json`, and
Claude's validator warns when both are set, so a branch-following entry carries
none. Codex 0.177.3 parses a four-field `git-subdir` source; whether it updates
a branch-following entry was not probed.

**Change.**

- `catalog/external-plugins.json`: until-loop drops `version` and `sha`, and its
  `ref` becomes `main`.
- `scripts/skill-frontmatter-to-plugin-json.js`: an entry either pins a full
  sha *and* states a semantic version, or has no sha, *must* name a `ref`, and
  *must not* carry a version.
- `test/native-marketplace-adapters.test.sh`: three new refusals (a pinned entry
  without a version, a branch-following entry without a ref, a branch-following
  entry with a version). The existing short-sha, two-part-version and
  local-source refusals still hold. A first draft checked the version before the
  source; the local-source refusal then reported the version message, so the
  checks now run after source validation.
- `test/until-loop-vendor.test.py`: the pin-equals-vendored-commit test becomes
  `test_the_marketplace_entry_follows_the_vendored_repository_main` (same
  repository URL as `PROVENANCE.json`, `ref` `main`, no sha, no version).
- `AGENTS.md` and `test/README.md` describe both kinds of entry.

**Checks (status: firm).**

- `bash test/run-all.sh --group quick --changed-from origin/main`: 17 suites
  OK, including `until-loop-vendor`, `native-marketplace-adapters` and
  `marketplace-package` ("run-all.sh: PASS", 72.2 s wall).
- Catalogs regenerated in the worktree (`--marketplaces --write`): the Claude
  and Codex entries become `{"source": "git-subdir", "url": …, "path":
  "plugins/until-loop", "ref": "main"}`. `claude plugin validate .` (Claude
  Code 2.1.346) passed with the same 5 warnings before and after (all
  pre-existing unquoted `${CLAUDE_PLUGIN_ROOT}` in ShipLoop hooks), none for
  until-loop. The regenerated catalogs were then restored, because they are
  release output.
- `node scripts/skill-frontmatter-to-plugin-json.js --marketplaces --check` on
  the committed tree reports the Claude index out of sync until the next
  release regenerates it. This is the expected state of a source-only catalog
  change.

**What has to happen before Claude gets the hooks fix.** (1) ~~Merge the
until-loop branch to until-loop `main` with a `plugin.json` version bump, then
push. Without the bump, Claude keeps its installed copy.~~ Done 2026-12-12 with
the owner's approval: until-loop `main` is `dae33de7720f3e99dfd714b8069d7f0836da76b4`
(0.12.2, tag `v0.12.2`), fast-forwarded from `2ad1144` through `1eae53c`. (2) Run a skill-craft
release so the Claude and Codex catalogs carry the unpinned entry. (3) Refresh
the hosts. Installed copies then jump from 0.10.1 to the latest until-loop
(0.12.x runtime, session stack and Stop guard included), not only the hooks fix.

**Unknowns.** Codex's update behaviour for a branch-following `git-subdir`
entry. Whether Claude's background auto-update is on for this marketplace (the
docs say it is off by default for third-party marketplaces), so updates may
still need `claude plugin update` or the release refresh.
