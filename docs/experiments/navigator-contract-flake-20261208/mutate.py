"""Mutation check for the fixed test: make one refused command write a progress page into the run folder, the kind of
file the observer writes, and confirm the test still catches it. Applies or reverts in place; revert is done with
`git checkout -- skills/shiploop/scripts/shiploop_protocol.py` by the caller.

usage: mutate.py <repo> next|init
"""
import sys
from pathlib import Path

repo, which = Path(sys.argv[1]), sys.argv[2]
path = repo / "skills" / "shiploop" / "scripts" / "shiploop_protocol.py"
text = path.read_text(encoding="utf-8")
if which == "next":
    old = '            if args.command != "init":\n                core.die(core.EXIT_BLOCKED, f"no authoritative state.md in {root}")\n'
    new = ('            if args.command != "init":\n                (root / "progress.html").write_text("MUTANT\\n")\n'
           '                core.die(core.EXIT_BLOCKED, f"no authoritative state.md in {root}")\n')
elif which == "init":
    old = '            need(\n                not any(path.name != ".lock" for path in root.iterdir()),\n'
    new = ('            if (root / "results").is_dir():\n                (root / "progress.html").write_text("MUTANT\\n")\n'
           '            need(\n                not any(path.name != ".lock" for path in root.iterdir()),\n')
else:
    raise SystemExit("next|init")
assert text.count(old) == 1, "anchor not found exactly once"
path.write_text(text.replace(old, new), encoding="utf-8")
print("mutated", which)
