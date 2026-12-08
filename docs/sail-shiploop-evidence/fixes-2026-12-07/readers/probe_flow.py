"""Probe: flow.build on copies of the saved voyage's runs; how many phases have a non-empty `reads`, and the labels.

Usage: python3 -B probe_flow.py <worktree> <run copy folder> [...]
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / "test" / "shiploop_e2e"))
import flow  # noqa: E402

for folder in sys.argv[2:]:
    out = Path(folder)
    built = flow.build(out)
    phases = [p for a in built["actions"] for p in a["phases"]]
    with_reads = [p for p in phases if p["reads"]]
    labels = collections.Counter(r for p in phases for r in p["reads"])
    calls_reading = sum(1 for a in built["actions"] for p in a["phases"] for e in p["events"]
                        if e["kind"] == "call" and e.get("reads_packets"))
    by_kind = collections.Counter(p["kind"] for p in with_reads)
    print(json.dumps({"run": out.name, "events_source": built["events_source"], "phases": len(phases),
                      "phases_with_reads": len(with_reads), "by_kind": dict(by_kind), "read_labels": dict(labels),
                      "calls_with_reads_packets": calls_reading}))
