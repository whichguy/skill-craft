"""Measure 1 of Check A: the mutants ShipLoop's ``candidates()`` yields over a build's whole product.

Usage:
  python3 -I count.py SCRIPTS_DIR LABEL OUT_JSON NAME=BUILD_DIR [NAME=BUILD_DIR ...]

SCRIPTS_DIR is an exported ``skills/shiploop/scripts`` folder (one ShipLoop version per process, since the module
names are the same in every version). Every file of each build folder (``.git`` and ``node_modules`` skipped) is
treated as changed on every line. The product filter is the static part of ``shiploop_mutation._check``:
``shiploop_item_scope.classify(path) == "code"``, no folder in ``_TEST_DIR_NAMES``, no suffix in
``NON_BEHAVIOURAL_STYLE_EXTENSIONS``, no name in ``PACKAGE_MANIFEST_NAMES``, at most ``MAX_FILE_BYTES``, UTF-8. The
gate's state-dependent filter (scripts a focused or regression command of the step plan names) cannot be read from
a build folder: files whose stem matches ``_TEST_SCRIPT_NAME`` are kept apart as ``check-script``.

Each mutant gets a place from ``regions.place_map`` (an independent line-range rule, not the tool's scanner).
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regions import place_map

SKIP_DIRS = {".git", "node_modules"}


def build_files(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            full = Path(dirpath) / name
            found.append(full.relative_to(root).as_posix())
    return found


def main(argv):
    if len(argv) < 4:
        print(__doc__)
        return 2
    scripts, label, out = Path(argv[0]).resolve(), argv[1], Path(argv[2])
    sys.path.insert(0, str(scripts))
    import shiploop_item_scope as item_scope
    import shiploop_mutation as mutation

    result = {"label": label, "scripts": str(scripts), "builds": {}}
    for spec in argv[3:]:
        name, folder = spec.split("=", 1)
        root = Path(folder).resolve()
        files = {}
        for rel in build_files(root):
            path = Path(rel)
            entry = {}
            cls = item_scope.classify(rel)
            if cls != "code":
                entry["excluded"] = "classify=" + cls
            elif any(p.lower() in mutation._TEST_DIR_NAMES for p in path.parts[:-1]):
                entry["excluded"] = "test folder"
            elif path.suffix.lower() in mutation.NON_BEHAVIOURAL_STYLE_EXTENSIONS:
                entry["excluded"] = "stylesheet"
            elif path.name.lower() in mutation.PACKAGE_MANIFEST_NAMES:
                entry["excluded"] = "package manifest"
            raw = (root / rel).read_bytes()
            if "excluded" not in entry and len(raw) > mutation.MAX_FILE_BYTES:
                entry["excluded"] = "larger than MAX_FILE_BYTES"
            if "excluded" in entry:
                files[rel] = entry
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                files[rel] = {"excluded": "not UTF-8"}
                continue
            check_script = mutation._TEST_SCRIPT_NAME.search(path.stem) is not None
            places, regions = place_map(rel, text)
            lines = list(range(1, len(text.splitlines()) + 1))
            rows = mutation.candidates(text, lines, path=rel)
            for row in rows:
                row["place"] = "check-script" if check_script else places[row["line"]]
            entry.update(role="check-script" if check_script else "product", regions=regions, mutants=rows)
            files[rel] = entry
        result["builds"][name] = {"root": str(root), "files": files}
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for name, build in result["builds"].items():
        tally = {}
        for entry in build["files"].values():
            for row in entry.get("mutants", ()):
                tally[row["place"]] = tally.get(row["place"], 0) + 1
        print(label, name, json.dumps(tally, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
