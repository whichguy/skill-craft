"""Measure 3 of Check A: does ShipLoop make a mutant on a line a page defect's patch changed?

Usage:
  python3 -I reach.py PATCHES_DIR OUT_JSON LABEL=COUNT_JSON [LABEL=COUNT_JSON ...]

PATCHES_DIR holds ``<build>-P<n>.diff`` (``diff -ruN pristine/<build> work/plants/<build>-P<n>``). COUNT_JSON is
``count.py`` output. A patch's changed lines are the pristine-side line numbers of its ``-`` lines. A hunk that only
adds lines has none; for it the pristine lines just before and just after the insertion are used, and the cell says
``insertion``. Defects P5 to P10.
"""

import json
import re
import sys
from pathlib import Path

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
DEFECTS = ["P5", "P6", "P7", "P8", "P9", "P10"]


def patch_lines(text):
    """{file: {"removed": [...], "around_insertions": [...]}} on the pristine side."""
    files, current, old_no, pending_insert = {}, None, 0, False
    for line in text.splitlines():
        if line.startswith("--- "):
            continue
        if line.startswith("+++ "):
            target = line[4:].split("\t", 1)[0]
            current = "/".join(target.split("/")[3:])  # work/plants/<build>-P<n>/<file>
            files.setdefault(current, {"removed": [], "around_insertions": []})
            continue
        hunk = HUNK.match(line)
        if hunk:
            old_no = int(hunk.group(1))
            pending_insert = False
            continue
        if current is None or not line:
            continue
        tag = line[0]
        if tag == "-":
            files[current]["removed"].append(old_no)
            old_no += 1
        elif tag == "+":
            pending_insert = True
        elif tag == " ":
            if pending_insert:
                files[current]["around_insertions"] += [old_no - 1, old_no]
                pending_insert = False
            old_no += 1
    for entry in files.values():
        entry["around_insertions"] = sorted(set(entry["around_insertions"]) - set(entry["removed"]))
    return files


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    patches, out = Path(argv[0]), Path(argv[1])
    counts = {}
    for spec in argv[2:]:
        label, path = spec.split("=", 1)
        counts[label] = json.loads(Path(path).read_text(encoding="utf-8"))
    builds = sorted(next(iter(counts.values()))["builds"])
    result = {"rule": __doc__.strip().splitlines()[0], "cells": []}
    for build in builds:
        for defect in DEFECTS:
            patch = patches / (build + "-" + defect + ".diff")
            cell = {"build": build, "defect": defect}
            if not patch.is_file():
                cell["reach"] = {label: "n-a" for label in counts}
                result["cells"].append(cell)
                continue
            changed = patch_lines(patch.read_text(encoding="utf-8"))
            cell["patch"] = changed
            for label, data in counts.items():
                hits, kind = [], None
                for rel, entry in changed.items():
                    lines = set(entry["removed"]) or set(entry["around_insertions"])
                    kind = "lines" if entry["removed"] else "insertion"
                    file_entry = data["builds"][build]["files"].get(rel, {})
                    hits += [{"file": rel, "line": r["line"], "column": r["column"], "operator": r["operator"],
                              "original": r["original"], "place": r["place"]}
                             for r in file_entry.get("mutants", ()) if r["line"] in lines]
                cell.setdefault("reach", {})[label] = ("yes" if hits else "no") + ("" if kind == "lines"
                                                                                  else " (insertion)")
                cell.setdefault("mutants_on_lines", {})[label] = hits
            result["cells"].append(cell)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for cell in result["cells"]:
        print(cell["build"], cell["defect"], json.dumps(cell["reach"]),
              [(h["line"], h["original"]) for h in cell.get("mutants_on_lines", {}).get("after", [])][:6])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
