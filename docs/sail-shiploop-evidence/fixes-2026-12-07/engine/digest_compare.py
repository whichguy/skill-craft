"""Compare failure digests on a saved verification log: the raw tail, HEAD's digest, and the worktree's digest.

Usage: python3 -B digest_compare.py LOG HEAD_FIXER TREE
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
log_file, head_fixer, tree = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
log = log_file.read_text(encoding="utf-8")

# HEAD's digest: exec just its regex and function, which use only `re`.
src = head_fixer.read_text(encoding="utf-8")
start = src.index("_FAILURE_TRIGGER_RE = re.compile(")
end = src.index("def run_worktree_verification(")
head_ns: dict = {"re": re}
exec(src[start:end], head_ns)  # noqa: S102 - our own repository's code at HEAD

sys.path.insert(0, str(tree / "test" / "shiploop_e2e"))
from sail_lib import fixer  # noqa: E402

names_re = fixer._FAILURE_NAME_RE
all_names = [line for line in log.splitlines() if names_re.search(line)]
saved_path = Path("<campaign>/stages/battleship-c2/nontrivial-fix/verify-1/quick_tier.log")
variants = {
    "raw tail [-4000:] (engine that ran the voyage)": log[-4000:],
    "HEAD digest (b8a9a414)": head_ns["_extract_failure_digest"](log),
    "worktree digest": fixer._extract_failure_digest(log, log_path=saved_path),
}
print(f"log: {len(log.splitlines())} lines, {len(log)} chars; failing-name lines in the whole log: {len(all_names)}")
for name in all_names:
    print(f"    {name}")
for label, text in variants.items():
    shown = [n for n in all_names if n in text.splitlines()]
    note = re.search(r"\.\.\. \d+ more lines? of failure output (?:is|are) not shown[^\n]*", text)
    print(f"\n{label}: {len(text)} chars; names shown {len(shown)} of {len(all_names)}; "
          f"note: {note.group(0) if note else 'none'}")
