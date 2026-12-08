"""Replay one saved mutation check's candidate step with another ShipLoop version (no test is run).

Usage:
  python3 -I replay.py SCRIPTS_DIR REPO BASE_TREE CANDIDATE_TREE FILE [FILE ...]

Lists the lines ``FILE`` changed between the two trees with the same ``git diff -U0`` reading as
``shiploop_mutation._changed_lines``, reads the file at the candidate tree, and prints how many mutants
``candidates()`` of SCRIPTS_DIR makes on those lines, and their lines. Git is only read
(``--no-optional-locks``).
"""

import json
import subprocess
import sys
from pathlib import Path


def git(repo, *args):
    return subprocess.run(["git", "--no-optional-locks", "-C", repo, *args], check=True, capture_output=True).stdout


def main(argv):
    if len(argv) < 5:
        print(__doc__)
        return 2
    sys.path.insert(0, str(Path(argv[0]).resolve()))
    import shiploop_mutation as mutation

    repo, base, current = argv[1], argv[2], argv[3]
    for rel in argv[4:]:
        diff = git(repo, "diff", "--no-color", "--no-ext-diff", "--no-renames", "-U0", base, current, "--", rel)
        lines = []
        for raw in diff.decode("utf-8", "surrogateescape").splitlines():
            hunk = mutation._HUNK.match(raw)
            if hunk:
                start = int(hunk.group(1))
                length = int(hunk.group(2) if hunk.group(2) is not None else 1)
                lines.extend(range(start, start + length))
        text = git(repo, "cat-file", "blob", current + ":" + rel).decode("utf-8")
        try:
            rows = mutation.candidates(text, lines, path=rel)
        except TypeError:
            rows = mutation.candidates(text, lines)
        print(json.dumps({"file": rel, "changed_lines": len(lines),
                          "changed_ranges": [min(lines), max(lines)] if lines else [],
                          "mutants": len(rows), "mutant_lines": sorted({r["line"] for r in rows})}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
