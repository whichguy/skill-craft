#!/usr/bin/env python3
"""Read-only status entrypoint shipped as skills/shiploop/scripts/shiploop in the Codex companion."""

import json
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace

# Keep the installed payload immutable even when this subprocess is run directly.
sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
COMPANION = SCRIPTS.parents[2]
MANIFEST = Path(".codex-plugin/plugin.json")
MARKER = Path(".codex-plugin/shiploop-hooks-version")
CLI = Path("skills/shiploop/scripts/shiploop")
VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][\w.+-]+)?")


def contained_file(path):
    return path.resolve() == path and path.is_file()


def main_plugin():
    """Select an unambiguous installed main package, without loading any of its code."""
    if COMPANION.name == "shiploop-hooks":
        # Adjacent plugins in a generated marketplace build.
        main = COMPANION.parent / "shiploop"
    elif (COMPANION.parent.name == "shiploop-hooks" and VERSION.fullmatch(COMPANION.name)
          and COMPANION.parents[1].name == "whichguy" and COMPANION.parents[2].name == "cache"
          and COMPANION.parents[3].name == "plugins"):
        # Codex's versioned plugin cache. With multiple installations we
        # cannot tell from the filesystem which version the host selected.
        versions = [path for path in (COMPANION.parents[1] / "shiploop").iterdir()
                    if VERSION.fullmatch(path.name)]
        if len(versions) != 1:
            return None
        main = versions[0]
    else:
        return None
    manifest = COMPANION / MANIFEST
    marker = main / MARKER
    cli = main / CLI
    if not all(contained_file(path) for path in (manifest, marker, cli)) or not os.access(cli, os.X_OK):
        return None
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    version = metadata.get("version") if isinstance(metadata, dict) else None
    if isinstance(version, str) and VERSION.fullmatch(version) and marker.read_bytes() == (version + "\n").encode():
        return main
    return None


def main():
    argv = sys.argv[1:]
    if argv[:2] != ["hook-status", "--run-dir"] or len(argv) != 3:
        return 2
    try:
        main_root = main_plugin()
    except (OSError, RuntimeError, ValueError):
        main_root = None
    if main_root is None:
        print(json.dumps({"run_dir": argv[2], "error": "no unique compatible ShipLoop plugin"}))
        return 2

    import shiploop_hook_core as core
    import shiploop_loops as loops
    from shiploop_protocol import hook_status

    # The legacy fallback checks a receipt against the main package's Improve
    # card. resolve_skill reads card text and checks file identity without
    # loading the runtime. A run's explicit selection still takes priority.
    loops.BUNDLED_IMPROVE_CARD = main_root / "skills" / "improve" / "SKILL.md"

    # Status code and reference locations stay in the companion. Render
    # next and completion commands using the main package path.
    def load_state(run_dir):
        if run_dir.is_relative_to(main_root):
            core.die(core.EXIT_BLOCKED, f"refusing path inside ShipLoop plugin: {run_dir}")
        return core.load_state(run_dir)

    reader = SimpleNamespace(PACKAGE_ROOT=(main_root / CLI).parents[1],
                             REF_DIR=core.REF_DIR, run_dir_from_arg=core.run_dir_from_arg, load_state=load_state)
    return hook_status(reader, argv[1:])


if __name__ == "__main__":
    sys.exit(main())
