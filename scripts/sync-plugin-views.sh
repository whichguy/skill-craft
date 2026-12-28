#!/usr/bin/env bash
# Materialize every public plugin view defined in catalog/plugins.json from skills/ SoT.
# Every public skills/<leaf> ships in plugins/<plugin>/skills/<leaf> (a real tree,
# never a symlink outside the plugin). Internal skills stay outside plugins/.
# All host manifests, hooks, READMEs, 5 marketplace catalogs, and gemini-extension.json
# are derived from SKILL.md and catalog/plugins.json.
# plugins/, catalogs, and gemini-extension.json are release output: they are committed
# only through scripts/release.py, never by hand.
#
# Usage:
#   ./scripts/sync-plugin-views.sh           # sync every catalog plugin into plugins/<name>
#   ./scripts/sync-plugin-views.sh --check   # exit 1 if out of sync (gates release commits)
#
# A sync removes any non-catalog plugins/<name> directory and any entry of a view
# that generation does not produce; --check reports them.
# Copy and --check ignore __pycache__/, *.pyc, .ruff_cache/ and .DS_Store at every depth.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$root"
derive_js="$root/scripts/skill-frontmatter-to-plugin-json.js"
source_license="$root/LICENSE"
catalog_json="$root/catalog/plugins.json"
[[ -f "$derive_js" ]] || { printf 'sync-plugin-views: missing %s\n' "$derive_js" >&2; exit 1; }
[[ -f "$source_license" ]] || { printf 'sync-plugin-views: missing source root LICENSE\n' >&2; exit 1; }
[[ -f "$catalog_json" ]] || { printf 'sync-plugin-views: missing %s\n' "$catalog_json" >&2; exit 1; }

check_only=0
for arg in "$@"; do
  case "$arg" in
    --check) check_only=1 ;;
    -h|--help)
      sed -n '2,18p' "$0"
      exit 0
      ;;
    *)
      printf 'sync-plugin-views: unknown argument %s\n' "$arg" >&2
      exit 64
      ;;
  esac
done

all_leaves=()
shopt -s nullglob
for d in skills/*/; do
  n="$(basename "$d")"
  if [[ -f "skills/$n/SKILL.md" ]]; then
    all_leaves+=("$n")
  fi
done
shopt -u nullglob
if [[ ${#all_leaves[@]} -eq 0 ]]; then
  printf 'sync-plugin-views: FAIL no source skills; refusing empty distribution\n' >&2
  exit 1
fi

fail=0

validate_skill_package_symlinks() {
  python3 -B - "$@" <<'PY'
import os, sys

def check(source, label):
    root = os.path.realpath(source)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                target = os.path.realpath(path)
                if target != root and not target.startswith(root + os.sep):
                    print(f"sync-plugin-views: FAIL ({label}): symlink escapes package root:\n  {path} -> {target}",
                          file=sys.stderr)
                    return False
    return True

failed = False
for i in range(1, len(sys.argv), 2):
    if not check(sys.argv[i], sys.argv[i + 1]):
        failed = True
sys.exit(int(failed))
PY
}

copy_skill_package_deref() {
  local sot="$1"
  local dest="$2"
  local label="$3"
  validate_skill_package_symlinks "$sot" "$label"
  rm -rf "$dest"
  if command -v rsync >/dev/null 2>&1; then
    mkdir -p "$dest"
    rsync -aL --exclude '__pycache__/' --exclude '*.pyc' --exclude '.ruff_cache/' --exclude '.DS_Store' "$sot"/ "$dest"/
  else
    mkdir -p "$(dirname "$dest")"
    cp -R -L "$sot" "$dest"
    find "$dest" -type d \( -name __pycache__ -o -name .ruff_cache \) -exec rm -rf {} + 2>/dev/null || true
    find "$dest" \( -name '*.pyc' -o -name '.DS_Store' \) -delete 2>/dev/null || true
  fi
  local leftover
  leftover="$(find "$dest" -type l 2>/dev/null | head -n 1 || true)"
  if [[ -n "$leftover" ]]; then
    printf 'sync-plugin-views: FAIL (%s): residual symlink after dereference: %s\n' "$label" "$leftover" >&2
    exit 1
  fi
}

skill_package_matches_view() {
  local sot="$1"
  local dest="$2"
  local label="$3"
  local tmp
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/skill-craft-sync-cmp.XXXXXX")"
  if ! validate_skill_package_symlinks "$sot" "$label"; then
    rm -rf "$tmp"
    return 1
  fi
  if command -v rsync >/dev/null 2>&1; then
    mkdir -p "$tmp/norm"
    rsync -aL --exclude '__pycache__/' --exclude '*.pyc' --exclude '.ruff_cache/' --exclude '.DS_Store' "$sot"/ "$tmp/norm"/
  else
    cp -R -L "$sot" "$tmp/norm"
    find "$tmp/norm" -type d \( -name __pycache__ -o -name .ruff_cache \) -exec rm -rf {} + 2>/dev/null || true
    find "$tmp/norm" \( -name '*.pyc' -o -name '.DS_Store' \) -delete 2>/dev/null || true
  fi
  if find "$dest" -type l 2>/dev/null | grep -q .; then
    printf 'sync-plugin-views: FAIL (%s): plugin view still contains symlinks\n' "$label" >&2
    rm -rf "$tmp"
    return 1
  fi
  if diff -rq -x __pycache__ -x '*.pyc' -x .ruff_cache -x .DS_Store "$tmp/norm" "$dest" >/dev/null 2>&1; then
    rm -rf "$tmp"
    return 0
  fi
  rm -rf "$tmp"
  return 1
}

view_entries() {
  local dir="$1"
  [[ -d "$dir" ]] || return 0
  find "$dir" -mindepth 1 -maxdepth 1 ! -name '.DS_Store' ! -name '__pycache__' ! -name '*.pyc' ! -name '.ruff_cache' \
    -exec basename {} \; | LC_ALL=C sort
}

# Validate all source skills before any write (or during --check).
sources=()
for name in "${all_leaves[@]}"; do
  sources+=("$root/skills/$name" "$name")
done
if ! validate_skill_package_symlinks "${sources[@]}"; then
  if [[ "$check_only" -eq 1 ]]; then
    fail=1
  else
    exit 1
  fi
fi

# The generated inventory also includes the Codex-only hooks companion.
catalog_plugins=()
generated_names="$(node "$derive_js" --package --list)"
while IFS= read -r line; do
  [[ -n "$line" ]] && catalog_plugins+=("$line")
done <<< "$generated_names"

# Remove any plugins/<name> outside the generated inventory.
while IFS= read -r entry; do
  [[ -n "$entry" ]] || continue
  known=0
  for p in "${catalog_plugins[@]}"; do
    if [[ "$entry" == "$p" ]]; then known=1; break; fi
  done
  if [[ "$known" -eq 0 ]]; then
    if [[ "$check_only" -eq 1 ]]; then
      printf 'sync-plugin-views: FAIL plugins/%s is not generated\n' "$entry" >&2
      fail=1
    else
      rm -rf "$root/plugins/${entry:?}"
      printf 'sync-plugin-views: removed plugins/%s\n' "$entry"
    fi
  fi
done < <(view_entries "$root/plugins")

if [[ "$check_only" -eq 1 ]]; then
  if ! node "$derive_js" --package --check; then
    fail=1
  fi
else
  node "$derive_js" --package --write
fi

for plugin in "${catalog_plugins[@]}"; do
  # The generator owns the companion payload in full.
  [[ "$plugin" == shiploop-hooks ]] && continue
  view="$root/plugins/$plugin"
  icon_rel="$(python3 -B -c 'import json,sys; d=json.load(open(sys.argv[1])); print(next(p["icon"] for p in d["plugins"] if p["name"]==sys.argv[2]))' "$catalog_json" "$plugin")"
  source_icon="$root/$icon_rel"
  leaves=()
  while IFS= read -r s; do
    [[ -n "$s" ]] && leaves+=("$s")
  done < <(python3 -B -c 'import json,sys; d=json.load(open(sys.argv[1])); p=next(p for p in d["plugins"] if p["name"]==sys.argv[2]); print("\n".join(sorted(p["skills"])))' "$catalog_json" "$plugin")

  agent_leaves=()
  has_hooks=0
  has_antigravity_hooks=0
  has_antigravity_mcp=0
  for name in "${leaves[@]}"; do
    [[ -f "$root/agents/${name}.md" ]] && agent_leaves+=("$name")
    if [[ -f "$root/skills/$name/host-hooks.json" ]]; then
      has_hooks=1
      if python3 -B -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any("antigravity" in (h.get("hosts") or []) for h in d.get("hooks", []) if isinstance(h, dict)) else 1)' "$root/skills/$name/host-hooks.json" 2>/dev/null; then
        has_antigravity_hooks=1
      fi
    fi
    if [[ -f "$root/skills/$name/host-mcp.json" ]]; then
      if python3 -B -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any("antigravity" in (s.get("hosts") or []) for s in (d.get("mcpServers") or {}).values() if isinstance(s, dict)) else 1)' "$root/skills/$name/host-mcp.json" 2>/dev/null; then
        has_antigravity_mcp=1
      fi
    fi
  done

  stale_for_plugin() {
    local top=".antigravity-plugin .claude-plugin .codex-plugin .cursor-plugin LICENSE README.md assets skills"
    if [[ ${#agent_leaves[@]} -gt 0 ]]; then top="$top agents"; fi
    if [[ "$has_hooks" -eq 1 ]]; then top="$top hooks"; fi
    if [[ "$has_antigravity_hooks" -eq 1 ]]; then top="$top hooks.json"; fi
    if [[ "$has_antigravity_mcp" -eq 1 ]]; then top="$top mcp_config.json"; fi
    local entry
    while IFS= read -r entry; do
      [[ -n "$entry" ]] || continue
      case " $top " in *" $entry "*) ;; *) printf '%s\n' "$entry" ;; esac
    done < <(view_entries "$view")
    while IFS= read -r entry; do
      [[ -n "$entry" ]] || continue
      if [[ "$entry" != "icon.png" ]]; then
        printf 'assets/%s\n' "$entry"
      fi
    done < <(view_entries "$view/assets")
    while IFS= read -r entry; do
      [[ -n "$entry" ]] || continue
      case " ${leaves[*]} " in *" $entry "*) ;; *) printf 'skills/%s\n' "$entry" ;; esac
    done < <(view_entries "$view/skills")
    while IFS= read -r entry; do
      [[ -n "$entry" ]] || continue
      case " ${agent_leaves[*]-} " in *" ${entry%.md} "*) [[ "$entry" == *.md ]] && continue ;; esac
      printf 'agents/%s\n' "$entry"
    done < <(view_entries "$view/agents")
    return 0
  }

  if [[ "$check_only" -eq 1 ]]; then
    if [[ ! -f "$view/LICENSE" ]]; then
      printf 'sync-plugin-views: FAIL missing plugins/%s/LICENSE\n' "$plugin" >&2
      fail=1
    elif ! cmp -s "$source_license" "$view/LICENSE"; then
      printf 'sync-plugin-views: FAIL plugins/%s/LICENSE differs from source root LICENSE\n' "$plugin" >&2
      fail=1
    fi
    if [[ ! -f "$view/assets/icon.png" ]]; then
      printf 'sync-plugin-views: FAIL missing plugins/%s/assets/icon.png\n' "$plugin" >&2
      fail=1
    elif ! cmp -s "$source_icon" "$view/assets/icon.png"; then
      printf 'sync-plugin-views: FAIL plugins/%s/assets/icon.png differs from %s\n' "$plugin" "$icon_rel" >&2
      fail=1
    fi
    for name in "${leaves[@]}"; do
      dest_skill="$view/skills/$name"
      if [[ -L "$dest_skill" ]]; then
        printf 'sync-plugin-views: FAIL plugins/%s/skills/%s is a symlink (must be real tree)\n' "$plugin" "$name" >&2
        fail=1
      elif [[ ! -d "$dest_skill" ]]; then
        printf 'sync-plugin-views: FAIL missing plugins/%s/skills/%s\n' "$plugin" "$name" >&2
        fail=1
      elif ! skill_package_matches_view "$root/skills/$name" "$dest_skill" "$name"; then
        printf 'sync-plugin-views: FAIL plugins/%s/skills/%s out of sync with skills/%s\n' "$plugin" "$name" "$name" >&2
        fail=1
      fi
    done
    for name in ${agent_leaves[@]+"${agent_leaves[@]}"}; do
      dest_agent="$view/agents/${name}.md"
      if [[ -L "$dest_agent" ]]; then
        printf 'sync-plugin-views: FAIL plugins/%s/agents/%s.md is a symlink\n' "$plugin" "$name" >&2
        fail=1
      elif [[ ! -f "$dest_agent" ]]; then
        printf 'sync-plugin-views: FAIL missing plugins/%s/agents/%s.md\n' "$plugin" "$name" >&2
        fail=1
      elif ! cmp -s "$root/agents/${name}.md" "$dest_agent"; then
        printf 'sync-plugin-views: FAIL agent card out of sync for %s\n' "$name" >&2
        fail=1
      fi
    done
    while IFS= read -r entry; do
      [[ -n "$entry" ]] || continue
      printf 'sync-plugin-views: FAIL plugins/%s/%s is not generated from skills/\n' "$plugin" "$entry" >&2
      fail=1
    done < <(stale_for_plugin)
  else
    mkdir -p "$view/skills" "$view/assets"
    cp "$source_license" "$view/LICENSE"
    cp "$source_icon" "$view/assets/icon.png"
    for name in "${leaves[@]}"; do
      copy_skill_package_deref "$root/skills/$name" "$view/skills/$name" "$name"
    done
    while IFS= read -r entry; do
      if [[ -n "$entry" ]]; then rm -rf "${view:?}/$entry"; fi
    done < <(stale_for_plugin)
    if [[ ${#agent_leaves[@]} -gt 0 ]]; then
      mkdir -p "$view/agents"
      for name in "${agent_leaves[@]}"; do
        rm -f "$view/agents/${name}.md"
        cp "$root/agents/${name}.md" "$view/agents/${name}.md"
      done
    fi
    printf 'sync-plugin-views: synced plugins/%s from %d skills\n' "$plugin" "${#leaves[@]}"
  fi
done

if [[ "$check_only" -eq 1 ]]; then
  if ! node "$derive_js" --marketplaces --check; then
    fail=1
  fi
  if [[ "$fail" -ne 0 ]]; then
    printf 'sync-plugin-views: CHECK FAILED (run ./scripts/sync-plugin-views.sh)\n' >&2
    exit 1
  fi
  printf 'sync-plugin-views: CHECK OK\n'
  exit 0
fi

node "$derive_js" --marketplaces --write
