"""Probe: dossier._rework_loops on copies of the saved voyage's run folders, beside the hand rule of b3_dossier.py
(every (item, stage) accepted more than once by a successful `complete`).

Usage: python3 -B probe_rework.py <worktree> <label>=<run folder> [...]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "test"))
from shiploop_e2e.sail_lib import dossier  # noqa: E402


def hand(trace: Path) -> dict:
    counts: dict[str, int] = {}
    for raw in trace.read_text(encoding="utf-8", errors="replace").splitlines():
        row = json.loads(raw)
        if row.get("verb") != "complete" or row.get("exit") != 0:
            continue
        for entry in row.get("accepted") or []:
            key = f"{entry.get('item') or 'outer'}/{entry.get('stage')}"
            counts[key] = counts.get(key, 0) + 1
    return {k: v for k, v in sorted(counts.items()) if v > 1}


for arg in sys.argv[2:]:
    label, folder = arg.split("=", 1)
    run = Path(folder)
    found = dossier._rework_loops(run)
    print(json.dumps({"run": label, "hand_rule": hand(run / "trace.jsonl"),
                      "rework_loops": [f"{r['workitem']}/{r['stage']} visits={r['accepted_visits']}" for r in found],
                      "count": len(found)}))
