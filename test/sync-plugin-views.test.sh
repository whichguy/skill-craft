#!/usr/bin/env bash
# Generated plugin bundles are real trees matching the repository source. The
# generator and sync-plugin-views.sh operate on the complete distribution.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

# The cases below intentionally corrupt views and source fixtures. Re-run the
# same test in a disposable copy when invoked from a real checkout so no
# compatibility test can alter a collaborator's active tree.
if [[ "${SKILL_CRAFT_SYNC_FIXTURE:-}" != "1" ]]; then
  fixture_tmp="$(mktemp -d "${TMPDIR:-/tmp}/skill-craft-sync-test.XXXXXX")"
  fixture_root="$fixture_tmp/repo"
  cleanup_fixture() { rm -rf "$fixture_tmp"; }
  trap cleanup_fixture EXIT
  mkdir -p "$fixture_root"
  (cd "$root" && tar \
    --exclude='.git' \
    --exclude='.claude/worktrees' \
    --exclude='.ruff_cache' \
    --exclude='node_modules' \
    --exclude='.results' \
    --exclude='results' \
    --exclude='tasks' \
    --exclude='dist' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    -cf - .) | (cd "$fixture_root" && tar -xf -)
  set +e
  SKILL_CRAFT_SYNC_FIXTURE=1 bash "$fixture_root/test/sync-plugin-views.test.sh"
  fixture_rc=$?
  set -e
  exit "$fixture_rc"
fi

cd "$root"

PLUGIN="skill-craft"
BASE="plugins/$PLUGIN"
SHIP_BASE="plugins/shiploop"
HOOK_BASE="plugins/shiploop-hooks"

fail() {
  printf 'sync-plugin-views.test.sh: FAIL %s\n' "$*" >&2
  exit 1
}

register_temp_skill() {
  python3 -B - "$1" <<'PY'
import json, sys
from pathlib import Path
leaf = sys.argv[1]
p = Path("catalog/plugins.json")
d = json.loads(p.read_text(encoding="utf-8"))
sc = next(x for x in d["plugins"] if x["name"] == "skill-craft")
if leaf not in sc["skills"]:
    sc["skills"] = sorted(sc["skills"] + [leaf])
p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
PY
}

unregister_temp_skill() {
  python3 -B - "$1" <<'PY'
import json, sys
from pathlib import Path
leaf = sys.argv[1]
p = Path("catalog/plugins.json")
d = json.loads(p.read_text(encoding="utf-8"))
sc = next(x for x in d["plugins"] if x["name"] == "skill-craft")
sc["skills"] = [s for s in sc["skills"] if s != leaf]
p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
PY
}

[[ -x scripts/sync-plugin-views.sh ]] || fail "scripts/sync-plugin-views.sh not executable"
# plugins/ is release output; rebuild this fixture's views from source first.
bash scripts/sync-plugin-views.sh >/dev/null || fail "baseline sync"

# An unknown argument (a leaf name) is refused; every skill ships in the one
# bundle, so there is no per-leaf sync any more.
set +e
out_leafarg="$(bash scripts/sync-plugin-views.sh --check shiploop 2>&1)"
rc_leafarg=$?
set -e
[[ "$rc_leafarg" -eq 64 ]] || fail "a leaf argument should be refused with exit 64: rc=$rc_leafarg out=$out_leafarg"
printf '%s\n' "$out_leafarg" | grep -Fq 'unknown argument shiploop' || fail "leaf-argument refusal message missing: $out_leafarg"

# Bytecode and a lint cache anywhere under a bundled skill are not plugin-view
# drift (.gitignore already ignores them). A local .ruff_cache once made
# release.py --dry-run plan an output-only release of unchanged source.
pyc_pin="skills/shiploop/scripts/__pycache__"
ruff_pin="skills/shiploop/scripts/.ruff_cache"
cleanup_pyc_pin() { rm -rf "$pyc_pin" "$ruff_pin"; }
trap cleanup_pyc_pin EXIT
mkdir -p "$pyc_pin" "$ruff_pin"
printf 'x' >"$pyc_pin/pin.pyc"
printf 'x' >"$ruff_pin/CACHEDIR.TAG"
set +e
out_pyc="$(bash scripts/sync-plugin-views.sh --check 2>&1)"
rc_pyc=$?
set -e
cleanup_pyc_pin
trap - EXIT
[[ "$rc_pyc" -eq 0 ]] || fail "__pycache__ or .ruff_cache should not fail --check: $out_pyc"

# Check mode must pass after regenerating
bash scripts/sync-plugin-views.sh --check || fail "plugin view out of sync or still symlinked"

# No symlinks under any plugin view
for pdir in "$BASE" "$SHIP_BASE" "$HOOK_BASE"; do
  if find "$pdir" -type l 2>/dev/null | grep -q .; then
    fail "symlinks under $pdir (Claude git-subdir cannot follow them): $(find "$pdir" -type l | tr '\n' ' ')"
  fi
done

# skill-interop lives in skill-craft; shiploop + hooks live in shiploop; internalSkills stay outside plugins/
[[ -f "$BASE/skills/skill-interop/SKILL.md" ]] || fail "missing materialised skill-interop SKILL.md"
[[ -f "$BASE/agents/skill-interop.md" ]] || fail "missing materialised skill-interop agent card"
[[ -f "$BASE/assets/icon.png" ]] || fail "missing skill-craft assets/icon.png"
[[ ! -e "$BASE/hooks" && ! -e "$BASE/hooks.json" ]] || fail "skill-craft must not carry hooks"
[[ -f "$SHIP_BASE/skills/shiploop/SKILL.md" ]] || fail "missing materialised shiploop SKILL.md"
[[ -f "$SHIP_BASE/agents/shiploop.md" ]] || fail "missing materialised shiploop agent card"
[[ -f "$SHIP_BASE/assets/icon.png" ]] || fail "missing shiploop assets/icon.png"
[[ -f "$SHIP_BASE/hooks.json" ]] || fail "missing Antigravity shiploop root hooks.json"
[[ -f "gemini-extension.json" ]] || fail "missing root gemini-extension.json"
for pdir in "$BASE" "$SHIP_BASE"; do
  [[ -f "$pdir/.claude-plugin/plugin.json" ]] || fail "missing $pdir/.claude-plugin/plugin.json"
  [[ -f "$pdir/.antigravity-plugin/plugin.json" ]] || fail "missing $pdir/.antigravity-plugin/plugin.json"
  [[ -f "$pdir/.codex-plugin/plugin.json" ]] || fail "missing $pdir/.codex-plugin/plugin.json"
  [[ -f "$pdir/.cursor-plugin/plugin.json" ]] || fail "missing $pdir/.cursor-plugin/plugin.json"
done

# plugin.json is derived from every bundled SKILL.md (version/description/license)
node scripts/skill-frontmatter-to-plugin-json.js --package --check \
  || fail "bundle plugin.json not derived from frontmatter"

# Every public skill must be materialized in its catalog plugin, and internalSkills excluded.
[[ -f LICENSE ]] || fail "source root LICENSE missing"
for pdir in "$BASE" "$SHIP_BASE"; do
  [[ -f "$pdir/LICENSE" ]] || fail "missing package-root LICENSE in $pdir"
  cmp -s LICENSE "$pdir/LICENSE" || fail "package-root LICENSE drift in $pdir"
  [[ -s "$pdir/README.md" ]] || fail "missing package-root README in $pdir"
done
python3 -B - <<'PY' || fail "catalog skill partition mismatch"
import json
from pathlib import Path
cat = json.loads(Path("catalog/plugins.json").read_text(encoding="utf-8"))
internal = set(cat["internalSkills"])
for p in cat["plugins"]:
    pdir = Path("plugins") / p["name"] / "skills"
    for s in p["skills"]:
        assert (pdir / s / "SKILL.md").is_file(), f"missing plugins/{p['name']}/skills/{s}/SKILL.md"
    for i in internal:
        assert not (pdir / i).exists(), f"internal skill {i} leaked into plugins/{p['name']}"
PY

# --check fails on a stray plugins/<name> directory other than the one bundle
orphan="plugins/_zz-orphan-sync-test_"
mkdir -p "$orphan/.claude-plugin"
printf '%s\n' '{"name":"_zz-orphan-sync-test_","version":"0.0.0","description":"orphan"}' \
  >"$orphan/.claude-plugin/plugin.json"
set +e
out_orphan="$(bash scripts/sync-plugin-views.sh --check 2>&1)"
rc_orphan=$?
set -e
rm -rf "$orphan"
[[ "$rc_orphan" -ne 0 ]] || fail "stray plugin directory should fail --check: $out_orphan"
printf '%s\n' "$out_orphan" | grep -q 'is not generated' || fail "stray plugin message missing: $out_orphan"
# suite still clean after cleanup
bash scripts/sync-plugin-views.sh --check || fail "check failed after stray-plugin cleanup"

# --check fails when plugin.json drifts from SKILL.md frontmatter
pj="$BASE/.claude-plugin/plugin.json"
cp "$pj" "$pj.bak-sync-test"
python3 - <<PY
import json
p = "$pj"
d = json.load(open(p))
d["version"] = "9.9.9-drift"
json.dump(d, open(p, "w"), indent=2)
open(p, "a").write("\n")
PY
set +e
out_drift="$(bash scripts/sync-plugin-views.sh --check 2>&1)"
rc_drift=$?
set -e
mv "$pj.bak-sync-test" "$pj"
[[ "$rc_drift" -ne 0 ]] || fail "drifted plugin.json should fail --check: $out_drift"
bash scripts/sync-plugin-views.sh --check || fail "check failed after drift restore"

# Package-root distribution artifacts are generated as part of the same
# contract. A changed license must fail closed rather than silently
# publishing a package whose root no longer carries the source license.
license_path="$BASE/LICENSE"
cp "$license_path" "$license_path.bak-sync-test"
printf 'license drift fixture\n' >"$license_path"
set +e
out_license_drift="$(bash scripts/sync-plugin-views.sh --check 2>&1)"
rc_license_drift=$?
set -e
mv "$license_path.bak-sync-test" "$license_path"
[[ "$rc_license_drift" -ne 0 ]] || fail "drifted package LICENSE should fail --check: $out_license_drift"
printf '%s\n' "$out_license_drift" | grep -Fq 'LICENSE' \
  || fail "package LICENSE drift message missing: $out_license_drift"
bash scripts/sync-plugin-views.sh --check || fail "check failed after license drift restore"

readme_path="$BASE/README.md"
cp "$readme_path" "$readme_path.bak-sync-test"
printf '# stale package README\n' >"$readme_path"
set +e
out_readme_drift="$(bash scripts/sync-plugin-views.sh --check 2>&1)"
rc_readme_drift=$?
set -e
mv "$readme_path.bak-sync-test" "$readme_path"
[[ "$rc_readme_drift" -ne 0 ]] || fail "drifted package README should fail --check: $out_readme_drift"
printf '%s\n' "$out_readme_drift" | grep -Fq 'README' \
  || fail "package README drift message missing: $out_readme_drift"
bash scripts/sync-plugin-views.sh --check || fail "check failed after README drift restore"

# base checks ok; continue to SA8 sample-leaf cases

pass_sync() { printf '  ok %s\n' "$*"; }

# --- Internal symlink deref + escape refuse (SA8 sample leaf) ---
sample="_zz-sync-symlink-sample_"
cleanup_sample() {
  unregister_temp_skill "$sample" >/dev/null 2>&1 || true
  rm -rf "skills/$sample" "$BASE/skills/$sample"
}
trap 'cleanup_sample' EXIT

cleanup_sample
mkdir -p "skills/$sample/nested"
printf -- '---\nname: %s\ndescription: sample\nversion: 0.0.1\nlicense: MIT\nplatforms:\n  - macos\nmetadata:\n  skill_craft:\n    kind: prompt-only\n---\n\n# sample\n' "$sample" >"skills/$sample/SKILL.md"
printf 'target-body\n' >"skills/$sample/nested/real.txt"
ln -s "nested/real.txt" "skills/$sample/alias.txt"
register_temp_skill "$sample"

# Internal link: sync succeeds and dereferences
bash scripts/sync-plugin-views.sh || fail "internal symlink sync failed"
[[ -f "$BASE/skills/$sample/alias.txt" ]] || fail "alias missing in view"
[[ ! -L "$BASE/skills/$sample/alias.txt" ]] || fail "alias still symlink in view"
[[ "$(cat "$BASE/skills/$sample/alias.txt")" == "target-body" ]] || fail "alias content"
[[ -f "$BASE/.codex-plugin/plugin.json" ]] || fail "bundle Codex manifest missing"
[[ -s "$BASE/README.md" ]] || fail "bundle package README missing"
cmp -s LICENSE "$BASE/LICENSE" || fail "bundle package LICENSE mismatch"
# residual no symlinks under the new skill's materialized tree
if find "$BASE/skills/$sample" -type l 2>/dev/null | grep -q .; then
  fail "residual symlink in plugin view after internal deref"
fi
pass_sync "internal symlink dereferenced"

# .DS_Store below the skill root is noise in the source and in the view: it
# never fails --check and a sync never copies it.
printf 'finder' >"skills/$sample/nested/.DS_Store"
printf 'finder' >"$BASE/skills/$sample/nested/.DS_Store"
bash scripts/sync-plugin-views.sh --check >/dev/null \
  || fail "nested .DS_Store must not fail --check"
bash scripts/sync-plugin-views.sh >/dev/null || fail "sync with nested .DS_Store"
[[ -z "$(find "$BASE/skills/$sample" -name .DS_Store)" ]] || fail "sync copied .DS_Store into the view"
rm -f "skills/$sample/nested/.DS_Store"
pass_sync "nested .DS_Store ignored"

# Escaping symlink: refuse, no partial plugin view materialization of the escape
cleanup_sample
mkdir -p "skills/$sample"
printf -- '---\nname: %s\ndescription: sample\nversion: 0.0.1\nlicense: MIT\nplatforms:\n  - macos\nmetadata:\n  skill_craft:\n    kind: prompt-only\n---\n\n# sample\n' "$sample" >"skills/$sample/SKILL.md"
ln -s "/etc/passwd" "skills/$sample/escape.txt"
rm -rf "$BASE/skills/$sample"
set +e
out_check="$(bash scripts/sync-plugin-views.sh --check 2>&1)"
rc_check=$?
out_esc="$(bash scripts/sync-plugin-views.sh 2>&1)"
rc_esc=$?
set -e
[[ "$rc_check" -ne 0 && "$out_check" == *"symlink escapes package root"* ]] || fail "check accepted escape: $out_check"
[[ "$rc_esc" -ne 0 ]] || fail "escape symlink should fail sync: $out_esc"
printf '%s\n' "$out_esc" | grep -qi 'escape\|escapes' || fail "escape message missing: $out_esc"
# no partial write of the skill tree with the escape file as symlink
if [[ -e "$BASE/skills/$sample/escape.txt" ]]; then
  fail "partial write left escape in plugin view"
fi
cleanup_sample
# Restore trap only cleanup
trap - EXIT
cleanup_sample
bash scripts/sync-plugin-views.sh >/dev/null || fail "restore sync after escape refusal"


# --- B1 dest-symlink tripwire (must not follow/delete through symlinked dest entry) ---
sample_b1="_zz-sync-dest-symlink_"
cleanup_b1() {
  unregister_temp_skill "$sample_b1" >/dev/null 2>&1 || true
  rm -rf "skills/$sample_b1" "$BASE/skills/$sample_b1" "$root/.tmp-b1-home"
}
trap 'cleanup_sample; cleanup_b1' EXIT
cleanup_b1
mkdir -p "skills/$sample_b1"
printf -- '---\nname: %s\ndescription: sample\nversion: 0.0.1\nlicense: MIT\nplatforms:\n  - macos\nmetadata:\n  skill_craft:\n    kind: prompt-only\n---\n\n# sample\n' "$sample_b1" >"skills/$sample_b1/SKILL.md"
printf 'safe-body\n' >"skills/$sample_b1/body.txt"
register_temp_skill "$sample_b1"
# Pre-create the bundle's skill tree with a symlinked path pointing outside (home fixture)
mkdir -p "$BASE/skills/$sample_b1" "$root/.tmp-b1-home"
printf 'DO-NOT-DELETE\n' >"$root/.tmp-b1-home/protected.txt"
# place symlink as child of dest skill tree
ln -s "$root/.tmp-b1-home" "$BASE/skills/$sample_b1/outside-link"
# log rsync implementation
if command -v rsync >/dev/null 2>&1; then
  rsync --version 2>&1 | head -1 || true
fi
# Sync must succeed (overwrite tree via rm -rf dest then copy) OR fail closed — either way protected must remain
set +e
out_b1="$(bash scripts/sync-plugin-views.sh 2>&1)"
rc_b1=$?
set -e
[[ -f "$root/.tmp-b1-home/protected.txt" ]] || fail "B1 protected target deleted via symlink (rc=$rc_b1 out=$out_b1)"
[[ "$(cat "$root/.tmp-b1-home/protected.txt")" == "DO-NOT-DELETE" ]] || fail "B1 protected content changed"
# After successful sync, outside-link should not remain as a live escape into home
if [[ "$rc_b1" -eq 0 ]]; then
  if [[ -L "$BASE/skills/$sample_b1/outside-link" ]]; then
    fail "B1 residual outside-link symlink after sync"
  fi
fi
pass_sync "dest-symlink tripwire (protected intact; rsync logged)"
cleanup_b1

# --- Exact bundle view: the view holds only what generation produces ---
expect_fail() {
  local label="$1" needle="$2"
  shift 2
  local out rc
  set +e
  out="$("$@" 2>&1)"
  rc=$?
  set -e
  [[ "$rc" -ne 0 ]] || fail "$label should fail: $out"
  printf '%s\n' "$out" | grep -Fq -- "$needle" || fail "$label did not report '$needle': $out"
}

# Plan Dispatcher ships in the shiploop plugin.
[[ -d "$SHIP_BASE/skills/plan-dispatcher" ]] || fail "$SHIP_BASE/skills/plan-dispatcher missing"
source_agent_cards="$(printf '%s\n' agents/*.md | sed 's|^agents/||' | LC_ALL=C sort)"
bundle_agent_cards="$(find "$SHIP_BASE/agents" "$BASE/agents" -maxdepth 1 -type f -exec basename {} \; | LC_ALL=C sort)"
[[ "$bundle_agent_cards" == "$source_agent_cards" ]] \
  || fail "plugins/*/agents does not match source card inventory (source: [$source_agent_cards]; bundle: [$bundle_agent_cards])"

mkdir -p "$BASE/skills/stale-skill"
printf 'stale\n' > "$BASE/skills/stale-skill/SKILL.md"
expect_fail "stale skill in the bundle view" "$BASE/skills/stale-skill is not generated from skills/" \
  bash scripts/sync-plugin-views.sh --check
printf 'stale\n' > "$BASE/agents/stale.md"
expect_fail "stale agent card in the bundle view" "$BASE/agents/stale.md is not generated" \
  bash scripts/sync-plugin-views.sh --check
printf 'stray\n' > "$BASE/notes.md"
expect_fail "stray top-level entry in the bundle view" "$BASE/notes.md is not generated" \
  bash scripts/sync-plugin-views.sh --check
bash scripts/sync-plugin-views.sh >/dev/null || fail "sync over stale bundle entries"
[[ ! -e "$BASE/skills/stale-skill" && ! -e "$BASE/agents/stale.md" \
   && ! -e "$BASE/notes.md" ]] || fail "sync must remove stale bundle entries"
[[ -f "$BASE/agents/skill-interop.md" && -f "$SHIP_BASE/agents/shiploop.md" ]] || fail "sync removed a generated agent card"

# Local noise is not a stale entry.
printf 'finder' > "$BASE/.DS_Store"
printf 'finder' > "$BASE/skills/.DS_Store"
bash scripts/sync-plugin-views.sh --check >/dev/null || fail ".DS_Store must not fail the exact-view check"
rm -f "$BASE/.DS_Store" "$BASE/skills/.DS_Store"
bash scripts/sync-plugin-views.sh --check >/dev/null || fail "check after exact-view repairs"
pass_sync "the plugin views are exact; stale entries reported and removed"

# Host hooks are generated from the skill declarations. Codex gets the
# dedicated companion. ShipLoop keeps the other hosts and an empty override.
hooks_json() { python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))' "$1"; }
[[ -f "$SHIP_BASE/hooks/hooks.json" && -f "$SHIP_BASE/hooks/codex.json" ]] \
  || fail "$SHIP_BASE/hooks missing generated Claude/Codex hook files"
[[ "$(hooks_json "$SHIP_BASE/hooks/hooks.json")" == '{"hooks": {"PostToolUse": [{"hooks": [{"command": "${CLAUDE_PLUGIN_ROOT}/skills/shiploop/scripts/shiploop-status-hook", "timeout": 10, "type": "command"}, {"command": "${CLAUDE_PLUGIN_ROOT}/skills/shiploop/scripts/shiploop-keepalive-observe", "timeout": 30, "type": "command"}], "matcher": "Bash"}, {"hooks": [{"command": "${CLAUDE_PLUGIN_ROOT}/skills/shiploop/scripts/shiploop-skill-call", "timeout": 10, "type": "command"}], "matcher": "Skill"}], "SessionEnd": [{"hooks": [{"command": "${CLAUDE_PLUGIN_ROOT}/skills/shiploop/scripts/shiploop-keepalive-session-end", "timeout": 10, "type": "command"}]}], "Stop": [{"hooks": [{"command": "${CLAUDE_PLUGIN_ROOT}/skills/shiploop/scripts/shiploop-keepalive-stop", "timeout": 30, "type": "command"}]}]}}' ]] \
  || fail "Claude hook file content"
[[ "$(hooks_json "$HOOK_BASE/hooks/codex.json")" == '{"hooks": {"PostToolUse": [{"hooks": [{"command": "$PLUGIN_ROOT/skills/shiploop/scripts/shiploop-status-hook", "timeout": 10, "type": "command"}, {"command": "$PLUGIN_ROOT/skills/shiploop/scripts/shiploop-keepalive-observe", "timeout": 30, "type": "command"}], "matcher": "Bash"}], "SessionEnd": [{"hooks": [{"command": "$PLUGIN_ROOT/skills/shiploop/scripts/shiploop-keepalive-session-end", "timeout": 10, "type": "command"}]}], "Stop": [{"hooks": [{"command": "$PLUGIN_ROOT/skills/shiploop/scripts/shiploop-keepalive-stop", "timeout": 30, "type": "command"}]}]}}' ]] \
  || fail "Codex companion hook file content"
[[ "$(hooks_json "$SHIP_BASE/hooks/codex.json")" == '{"hooks": {}}' ]] \
  || fail "main ShipLoop must override the fallback with an explicit empty Codex hook file"
[[ -z "$(find "$HOOK_BASE" -name SKILL.md)" ]] || fail "the Codex companion exposes a skill card"
[[ "$(hooks_json "$SHIP_BASE/hooks.json")" == '{"shiploop": {"PostToolUse": [{"hooks": [{"command": "./skills/shiploop/scripts/shiploop-keepalive-observe", "timeout": 30, "type": "command"}], "matcher": "run_command"}], "Stop": [{"command": "./skills/shiploop/scripts/shiploop-keepalive-stop", "timeout": 30, "type": "command"}]}}' ]] \
  || fail "Antigravity root hooks.json content"
grep -q '"hooks": "./hooks/codex.json"' "$SHIP_BASE/.codex-plugin/plugin.json" || fail "Codex manifest hooks field"
! grep -q '"hooks"' "$SHIP_BASE/.claude-plugin/plugin.json" || fail "Claude manifest must use the default hooks path"
python3 scripts/check-marketplace-packages.py "$SHIP_BASE" "$HOOK_BASE" >/dev/null || fail "package check of generated hooks"

# Runtime drift and symlinks cannot hide behind a matching hook declaration.
runtime="$HOOK_BASE/skills/shiploop/scripts/shiploop-status-hook"
printf '\n# drift\n' >> "$runtime"
expect_fail "edited runtime" "companion runtime file differs" bash scripts/sync-plugin-views.sh --check
rm "$runtime"
ln -s "$root/skills/shiploop/scripts/shiploop-status-hook" "$runtime"
expect_fail "linked runtime" "companion runtime file differs" bash scripts/sync-plugin-views.sh --check
expect_fail "package check of a linked runtime" "residual symlink" \
  python3 scripts/check-marketplace-packages.py "$HOOK_BASE"
bash scripts/sync-plugin-views.sh >/dev/null || fail "regenerate the altered companion runtime"

# When no skill declares hooks, the plugin may not carry hooks/ or hooks.json at all.
mv skills/shiploop/host-hooks.json skills/shiploop/host-hooks.json.bak-sync-test
mkdir -p "$SHIP_BASE/hooks" && printf '{}\n' > "$SHIP_BASE/hooks/hooks.json"
expect_fail "hooks/ with no declaring skill" "$SHIP_BASE/hooks is not generated" \
  bash scripts/sync-plugin-views.sh --check
bash scripts/sync-plugin-views.sh >/dev/null || fail "sync over undeclared hooks/"
[[ ! -e "$SHIP_BASE/hooks" ]] || fail "sync must remove undeclared hooks/"
[[ ! -e "$SHIP_BASE/hooks.json" ]] || fail "sync must remove undeclared hooks.json"
[[ ! -e "$HOOK_BASE" ]] || fail "sync must remove undeclared Codex companion"
[[ ! -e "$SHIP_BASE/.codex-plugin/shiploop-hooks-version" ]] || fail "sync must remove stale companion marker"
mv skills/shiploop/host-hooks.json.bak-sync-test skills/shiploop/host-hooks.json
bash scripts/sync-plugin-views.sh >/dev/null || fail "restore shiploop's hooks declaration"

# check-marketplace-packages.py rejects a hook file that declares no commands.
cp "$SHIP_BASE/hooks/hooks.json" "$SHIP_BASE/hooks/hooks.json.bak-sync-test"
printf '{}\n' > "$SHIP_BASE/hooks/hooks.json"
expect_fail "package check of an empty hook file" "declares no hook commands" \
  python3 scripts/check-marketplace-packages.py "$SHIP_BASE"
mv "$SHIP_BASE/hooks/hooks.json.bak-sync-test" "$SHIP_BASE/hooks/hooks.json"
cp "$SHIP_BASE/hooks.json" "$SHIP_BASE/hooks.json.bak-sync-test"
printf '{}\n' > "$SHIP_BASE/hooks.json"
expect_fail "package check of an empty Antigravity hooks.json" "declares no hook commands" \
  python3 scripts/check-marketplace-packages.py "$SHIP_BASE"
mv "$SHIP_BASE/hooks.json.bak-sync-test" "$SHIP_BASE/hooks.json"

# Edited or extra hook files are drift; a command outside scripts/ is refused.
printf 'extra\n' > "$SHIP_BASE/hooks/extra.json"
expect_fail "extra hook file" "hooks/ holds" bash scripts/sync-plugin-views.sh --check
rm "$SHIP_BASE/hooks/extra.json"
sed -i.bak 's|/scripts/shiploop-status-hook|/scripts/../SKILL.md|' "$HOOK_BASE/hooks/codex.json" && rm "$HOOK_BASE/hooks/codex.json.bak"
expect_fail "edited hook file" "hooks/codex.json out of sync" bash scripts/sync-plugin-views.sh --check
expect_fail "package check of a command outside scripts/" "command must run an executable" \
  python3 scripts/check-marketplace-packages.py "$HOOK_BASE"
bash scripts/sync-plugin-views.sh >/dev/null || fail "sync over edited hooks"

# The declaration itself is validated before anything is generated.
decl=skills/shiploop/host-hooks.json
cp "$decl" "$decl.orig"
sed 's|scripts/shiploop-status-hook|../SKILL.md|' "$decl.orig" > "$decl"
expect_fail "declaration outside scripts/" "script must be scripts/<file>" bash scripts/sync-plugin-views.sh --check
sed 's|scripts/shiploop-status-hook|scripts/shiploop_status_hook.py|' "$decl.orig" > "$decl"
expect_fail "non-executable declared script" "must be an executable regular file" bash scripts/sync-plugin-views.sh --check
sed 's|"codex"|"unknown-host"|' "$decl.orig" > "$decl"
expect_fail "unknown host" "hosts must be distinct values" bash scripts/sync-plugin-views.sh --check
# The Skill-tool event exists on Claude Code only: a declaration naming another host for it is refused, not dropped.
python3 - "$decl.orig" "$decl" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
[hook] = [item for item in data["hooks"] if item["event"] == "after-skill"]
hook["hosts"].append("codex")
json.dump(data, open(sys.argv[2], "w"), indent=2)
PY
expect_fail "after-skill for another host" "after-skill hooks name only claude" bash scripts/sync-plugin-views.sh --check
mv "$decl.orig" "$decl"
bash scripts/sync-plugin-views.sh --check >/dev/null || fail "check after restoring the declaration"
pass_sync "host hooks are generated per host from host-hooks.json and nowhere else"

printf 'sync-plugin-views.test.sh: PASS (incl. internal deref + escape refuse + B1 + exact views + host hooks)\n'
exit 0
