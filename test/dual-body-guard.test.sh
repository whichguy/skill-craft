#!/usr/bin/env bash
# Fail if the monorepo ships a second body for one skill identity.
# - External pins: lennox-s40 -> whichguy/lennox-s40 (standalone wins).
# - Every public skill ships in its assigned plugin under plugins/<plugin>;
#   no internal skill may appear under plugins/.
# - The Codex hooks companion and Antigravity MCP App companion have no skill bodies.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
fail() { printf 'dual-body-guard.test.sh: FAIL %s\n' "$*" >&2; exit 1; }

packages="${SKILL_CRAFT_PACKAGES:-}"
if [[ -z "$packages" ]]; then
  build_parent="$(mktemp -d "${TMPDIR:-/tmp}/dual-body-guard.XXXXXX")"
  trap 'rm -rf "$build_parent"' EXIT
  python3 -B "$root/scripts/build-packages.py" "$build_parent/build" >/dev/null
  packages="$build_parent/build"
fi

external_leaves=(lennox-s40)
for leaf in "${external_leaves[@]}"; do
  [[ ! -e "$root/skills/$leaf" ]] || fail "skills/$leaf must not exist (external SoT)"
  [[ ! -e "$packages/plugins/$leaf" ]] || fail "plugins/$leaf must not exist (external SoT)"
  for pdir in "$packages"/plugins/*/; do
    [[ ! -e "${pdir}skills/$leaf" ]] || fail "${pdir}skills/$leaf must not exist (external SoT)"
  done
done

python3 - "$root" "$packages" <<'PY' || exit 1
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
packages = Path(sys.argv[2])
plugins_dir = packages / "plugins"
catalog = json.loads((root / "catalog" / "plugins.json").read_text(encoding="utf-8"))
expected_plugins = {p["name"] for p in catalog["plugins"]}
internal = set(catalog.get("internalSkills") or [])
hook_companion = "shiploop-hooks"
qc_companion = "question-cards-ui"


def packaged(view):
    return any(
        path.is_file() and path.name != ".DS_Store" and path.suffix != ".pyc"
        and "__pycache__" not in path.parts
        for path in view.rglob("*")
    )


problems = [
    f"plugins/{view.name} is not in catalog/plugins.json"
    for view in sorted(plugins_dir.iterdir())
    if view.is_dir() and view.name not in expected_plugins | {hook_companion, qc_companion} and packaged(view)
]

for card in (plugins_dir / hook_companion).rglob("SKILL.md"):
    problems.append(f"{card.relative_to(plugins_dir)} exposes a skill from the Codex hooks companion")

for card in (plugins_dir / qc_companion).rglob("SKILL.md"):
    problems.append(f"{card.relative_to(plugins_dir)} exposes a skill from the Antigravity MCP companion")

seen = {}
for pname in sorted(expected_plugins):
    sdir = plugins_dir / pname / "skills"
    if not sdir.is_dir():
        problems.append(f"plugins/{pname}/skills missing")
        continue
    for leaf_dir in sorted(sdir.iterdir()):
        if not (leaf_dir / "SKILL.md").is_file():
            continue
        leaf = leaf_dir.name
        if leaf in internal:
            problems.append(f"internal skill {leaf} leaked into plugins/{pname}")
        if leaf in seen:
            problems.append(f"duplicate skill {leaf} in plugins/{seen[leaf]} and plugins/{pname}")
        seen[leaf] = pname

if problems:
    sys.exit("dual-body-guard.test.sh: FAIL " + "; ".join(problems))
PY

printf 'dual-body-guard.test.sh: PASS\n'
