# Skill release checklist

Source and release output are separate. Feature work edits source under
`skills/`, `agents/` and `catalog/` and adds a change note. Only a
release commit changes versions, `plugins/`, the five host catalogs, `gemini-extension.json`, the README
inventory and `CHANGELOG.md`.

## Every change

1. Edit the skill. Do **not** edit its `version:` or anything under `plugins/`.
2. Add `changes/<leaf>/<slug>.md` with `bump: patch|minor|major` and a line or
   two for people who install it ([format](../changes/README.md)). An
   `agents/<leaf>.md` card edit needs one too. A change nobody needs to
   receive as an update may instead carry a `No-Change-Note: <reason>` commit
   trailer; it excuses only the commit that carries it. Put trailers in the
   message's final paragraph, together with `Co-Authored-By:` and no blank
   line between them.
3. Test against a build from source: package tests do this themselves through
   `test/package_build.py`; `python3 scripts/build-packages.py <new-dir>` builds
   the same output by hand. Start with
   `bash test/run-all.sh --group quick --changed-from origin/main`, which adds
   the suites matching your changes to a light baseline; the full aggregate (`bash test/run-all.sh`) is for
   concrete cross-subsystem risk. Record the tested SHA and tree.
4. CI's `release-boundary` job runs `scripts/check-release-boundary.py --base`
   over the pushed range. It rejects ordinary commits that edit release output,
   skip a note, or delete a note that was pending before the range (only
   `release.py` consumes notes), and pending notes that `release.py` would
   refuse. It checks each release commit out in a temporary worktree and
   requires its output to match its own source.
5. **Land** the pull request with a merge commit or a rebase/fast-forward,
   never a squash. A squash folds the messages into one, which moves
   trailers out of the final paragraph (and can fold a release commit into
   ordinary work), so the push check then fails on `main`.

## Release

1. **Fresh canonical checkout.** Apply the local checkout policy: clean `main`,
   `git fetch origin`, `git merge --ff-only origin/main`.
2. **Preview:** `python3 scripts/release.py --dry-run` lists each skill's old
   and new version. A release that ships `shiploop` is refused unless every
   commit since the last release that changes `skills/shiploop/` or
   `changes/shiploop/` comes before the latest commit touching
   `test/shiploop_e2e/LEARNINGS.md` (the E2E round's lessons), or carries its
   own `No-E2E-Round: <reason>` trailer; the refusal names those commits and
   both fixes, and appears in the dry run too. Merge commits are not counted
   (a merge of main into a branch adds no change of its own, and the commits
   it brings in are each read); what a conflict resolution itself wrote is
   the one thing not read.
3. **Cut:** `python3 scripts/release.py`. It bumps versions, writes
   `CHANGELOG.md`, deletes the consumed notes, regenerates `plugins/`, the
   catalogs and the README inventory, checks them, and makes one commit with a
   `Skill-Craft-Release:` trailer. It never pushes. A failed release restores
   the checkout to HEAD and keeps the notes: fix the problem and rerun. Never
   commit release output by hand.
   The Codex-only `shiploop-hooks` companion has a separate version in `catalog/shiploop-hooks.json`. Check that it advances only when its generated payload changes. The main ShipLoop package declares its compatible companion version.
4. **Qualify** the release commit at the tier the notes call for. The opt-in
   `marketplace-claude`, `marketplace-codex`, and
   `marketplace-codex-ask-agent` targets of `test/run-integration.sh` exercise
   real host CLIs in disposable profiles. Record host versions; anything not
   run stays explicitly unverified.
5. **Publish** with [guarded publication](#guarded-publication), then refresh all
   installed hosts together with `python3 scripts/release-refresh.py --repo /Users/dadleet/src/skill-craft`
   (see [Refreshing after a release](distribution.md#refreshing-after-a-release)).
   It updates `skill-craft` before `shiploop` (preventing duplicate skills when
   upgrading from pre-split `4.x`), checks for live runs before touching Codex,
   Antigravity, or Grok, updates/installs both plugins on Claude Code, Codex,
   Antigravity (`tree/main/plugins/<plugin>`), and Grok, verifies Cursor's
   Claude-imported copies are unshadowed, and reads back every host's plugin
   versions, `shiploop` version, and full bundled skill inventories so newly
   added or updated skills are confirmed across every service. Skill-directory
   users (`./install.sh`) track the checkout and need no release.

A change with a note always ships at a new version; a source change carrying
`No-Change-Note` ships with the next release at its unchanged version and
reaches only fresh installs. With no pending notes, `release.py` still cuts an
output-only release (trailer `Skill-Craft-Release: output-only`) when release
output no longer matches source, for example after a skill is deleted or
`LICENSE` or `catalog/` changes; `--dry-run` reports it as output drift.

### Rolling back

Never revert a release commit. Revert the source commit instead and add a
note; the next release ships the rollback at a new version. If a release
commit was already reverted, its card sits below the last released version, so
the note must set an explicit `version:` above that release: `release.py`
refuses any `<leaf>@<version>` that already appears in a `Skill-Craft-Release`
trailer.

## External plugins

Lennox S40, Until Loop and Workflow are published from their own repositories
and listed in `catalog/external-plugins.json` with a full 40-character `sha`.
Advance a pin only after verifying that commit. Edit
`catalog/external-plugins.json` in an ordinary commit (no note); the next
`release.py` run publishes it, as an output-only release when no notes are
pending. Never re-add
`skills/<same-name>/` for an external plugin (`test/dual-body-guard.test.sh`).

## Guarded publication

Prepare and review a local merge candidate against the current remote base. The
candidate must contain that base and be clean, including non-ignored untracked files. Record
its full commit and tree IDs and the current remote branch ID. Run qualification
against those bytes; an identical tree may reuse recorded evidence. Then run:

```sh
python3 scripts/release-push.py --repo /absolute/release/worktree \
  --expected-head <full-candidate-commit> --expected-tree <full-candidate-tree> \
  --expected-base <full-remote-main-commit> \
  --check '["python3", "-B", "scripts/check-release-boundary.py", "--base", "<full-remote-main-commit>"]' \
  --check '["bash", "scripts/sync-plugin-views.sh", "--check"]' \
  --check '["python3", "-B", "scripts/check-marketplace-packages.py"]' \
  --github-release require \
  --refresh-hosts
```

**Post-push verification.** The push to `main` checks the release boundary and
selects coverage for the entire pushed range. A required full run always proceeds.
For a release-only matrix the planner can reuse the same repository and commit’s
successful `ci.yml` release dispatch on `release-candidate/<sha12>`. It checks
the latest release or full dispatch, requires attempt one, a green plan and all
expected release jobs, and links the accepted run in the summary. A missing job,
rerun, newer full dispatch or failed lookup causes a fresh release matrix.
This optimization leaves the pre-publication gate unchanged.

**CI gate.** A release bound for GitHub is published only after the release tier
passes on that exact commit (`--ci auto`, the default). After the local checks,
`release-push.py` pushes the commit to `release-candidate/<sha12>`, dispatches
`ci.yml` with `tier=release` there and waits; `main`, the GitHub releases and the
hosts change only on success. It stops at the first red job. A timeout (`--ci-timeout`,
default one hour) publishes nothing, and running the same command again resumes
the wait. If CI is red or `main` moves (the wait stops at once), drop the
unpublished release commit (`git reset --keep HEAD~1`), fix or fast-forward,
and cut again: a gated push holds one release commit, at the head, so a release
that never passed cannot ride along. Ask other sessions to hold pushes to
`main` for the length of the run. The helper creates the candidate ref only if absent. Reusing an existing CI
run gives no ownership. If the ref exists without a matching run, inspect
it and wait for the original dispatch. Successful cleanup deletes only a
branch this invocation created, with a lease on the original commit. A
moved, reused, failed or interrupted candidate can remain. Its owner should
verify that all runs ended and reconcile publication before deleting it
with an exact lease. Never delete another session’s branch. A failure
after `main` moved requires [manual reconciliation](#reconcile-a-partial-publication).
`--ci never` publishes without the gate: record why. A plain `git push`
of a release commit is not held by it. The release tier leaves
out the long suites (`suite_catalog._NIGHTLY_IDS`), which run in the daily full
run (a red one opens the issue "Daily full run is red"): check it before and after a release, and for a change to what a long
suite covers run its file first.

The checks are operator-selected argument arrays, executed sequentially without
a shell. They supplement the recorded qualification evidence; the helper does
not select tests or independently certify that evidence. A failing check stops
the operation. When pushing a `Skill-Craft-Release:` commit to GitHub,
`release-push.py` also builds deterministic `<plugin>-<version>.zip` archives via
`scripts/antigravity-zip.py` for each released plugin, verifies their `sha256`
matches `.antigravity-plugin/marketplace.json` before pushing, creates or completes
`<plugin>-v<version>` GitHub Releases (`--latest=false`) after pushing, builds
`skill-craft-gemini-<version>.tar.gz` via `scripts/gemini-archive.py` for
`gemini-v<version>` (`--latest`) when `gemini@<version>` is in the release, and with
`--refresh-hosts` runs `scripts/release-refresh.py` afterwards. The helper rechecks the candidate, clean state and remote base
before one non-forced push of the frozen commit. A divergent remote update racing
the push is rejected by Git. It does not bypass hooks, server policy, or required
reviews; use the host's approved merge path where direct pushes are prohibited.
If a push result is uncertain, inspect the remote ref before retrying.

### Recover a missing asset during publication

For a release where you want one bounded recovery attempt, add
`--recover-upload` to the guarded command above. Keep the same base,
commit, tree and CI requirements. The pilot acts within that invocation
only, for one release commit at HEAD. After a timeout or HTTP 500, 502,
503 or 504 during a write, recheck the remote revision and GitHub state.
Skip an accepted write, retry a confirmed missing asset at most once,
and verify the tag and asset digest. This cannot resume a failed push or
authorize a second push.

Treat a failed lookup as unknown unless absence is confirmed. A matching
asset needs no replacement. Never overwrite a different asset to make
the readback green. If the tag, release state or asset identity conflicts
with the plan, stop and follow the checks below. Keep the final blocked
receipt with the preceding diagnostic showing the tag, stage, failure
category and available exit code. A command exit alone
cannot tell you whether the service accepted a write.

### Reconcile a partial publication

If `release-push.py` catches a failure after Git acknowledges the push, it exits
with a blocked receipt on stderr. The receipt records the candidate commit and
tree, the failed phase, and the GitHub release tags with verified assets. The failed step may already have changed remote or installed state.

Sail still reports `push_succeeded: false` after an upload failure or a refresh
failure with an unknown outcome. It recognizes the existing refresh-failure
marker only when the refresh subprocess returns nonzero and Sail can verify the
remote branch tip. Sail also has a 1,800-second timeout for the whole release
command. An interruption can leave side effects without a blocked receipt.

1. Read the remote branch ref and compare it with the intended commit. If the
   branch advanced, check whether it contains the release commit and coordinate
   against the current tip before changing any host.
2. For each planned GitHub release, check the tag resolves to its intended
   commit and verify the downloaded asset's SHA-256. Compare plugin archives
   with the release commit's Antigravity catalog and the Gemini archive with a
   deterministic rebuild from that commit. Repair only the verified omissions
   or mismatches. Keep the push and completed uploads out of the recovery run.
3. From a clean canonical checkout matching the release you intend to verify,
   inspect the affected host and plugin, then refresh only the affected scope
   if needed. Keep the live-run guard in force and repeat the read-back after
   any refresh. For example, to inspect the ShipLoop install on Codex:

   ```sh
   python3 scripts/release-refresh.py --repo /Users/dadleet/src/skill-craft \
     --host codex --plugin shiploop --check-only
   ```

   Record fresh-session activation evidence separately from the installed
   versions and file digests.
