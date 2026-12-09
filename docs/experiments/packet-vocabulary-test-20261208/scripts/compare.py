#!/usr/bin/env python3
"""Compare two packet sources stage by stage: text (paths normalised) and the vocabulary verdicts.

usage: compare.py <checkout> <map.json> <cli-packets-dir> <cli-label> <other.json|dir> <other-label>
other: a graph-dry-run --format json file (first event per stage), or a dir of <label>-<stage>.packet.txt files.
"""
import difflib
import json
import re
import sys
from pathlib import Path

checkout, map_path, cli_dir, cli_label, other, other_label = sys.argv[1:7]
sys.path.insert(0, str(Path(checkout) / "skills/shiploop/scripts"))
sys.path.insert(0, str(Path(__file__).parent / "probe/vocabulary"))
sys.path.insert(0, str(Path(__file__).parent / "probe"))
import vocab  # noqa: E402

mapped = json.loads(Path(map_path).read_text())
if other.endswith(".json"):
    events = json.loads(Path(other).read_text())["scenarios"][0]["events"]
    others = {}
    for event in events:
        others.setdefault(event["from"], event["prompt"])
else:
    others = {p.name[len(other_label) + 1:-len(".packet.txt")]: p.read_text()
              for p in Path(other).glob(other_label + "-*.packet.txt")}

PATHS = re.compile(r"(/[^\s`\"'),;]+)")


def norm(text):
    return PATHS.sub("<path>", text)


total_diff = 0
verdict_mismatch = []
for stage in vocab.probe.STAGE_WORDS:
    cli_file = Path(cli_dir) / f"{cli_label}-{stage}.packet.txt"
    if not cli_file.is_file() or stage not in others:
        print(f"{stage:20s} missing cli={cli_file.is_file()} other={stage in others}")
        continue
    a, b = cli_file.read_text(), others[stage]
    diff = [line for line in difflib.unified_diff(norm(a).splitlines(), norm(b).splitlines(), lineterm="", n=0)
            if line[:1] in "+-" and not line.startswith(("+++", "---"))]
    total_diff += len(diff)
    keys = sorted(set(mapped["maps"]["M"].get(stage, {})) | set(mapped["maps"]["M0"].get(stage, {})))
    mism = []
    for key in keys:
        module, name = key.rsplit(".", 1)
        value = vocab.value_at(module, name)
        if value is None:
            continue
        for member in value[0]:
            x, y = vocab.named(a, member), vocab.named(b, member)
            if x != y:
                mism.append((key, member, x, y))
    verdict_mismatch += [(stage, *m) for m in mism]
    print(f"{stage:20s} lines cli={len(a.splitlines()):4d} other={len(b.splitlines()):4d} "
          f"diff_lines={len(diff):4d} verdict_mismatches={len(mism)}")
print("total diff lines", total_diff, "verdict mismatches", len(verdict_mismatch))
for row in verdict_mismatch:
    print("  ", row)
