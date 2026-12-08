"""Probe: fidelity.edits on a copy of one saved run's events.jsonl (tool names of the script-owned edits and of every
write-tool call), and the dossier's SIG-OWNERSHIP-SCRIPT-EDIT samples built from that run's saved metrics.json.
The dossier files are written into the copy's folder, never into the saved run.

Usage: python3 -B probe_edits.py <worktree> <run copy folder>
"""
import collections
import json
import sys
from pathlib import Path

worktree, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(worktree / "test" / "shiploop_e2e"))
sys.path.insert(0, str(worktree / "test"))
import fidelity  # noqa: E402
import metrics  # noqa: E402
from shiploop_e2e.sail_lib import dossier  # noqa: E402

log = metrics.ToolLog()
for number, event in metrics.event_range(out / "events.jsonl"):
    log.feed(event, None, number)
found = fidelity.edits(log)
print("script_owned by (tool, form):", dict(collections.Counter((r["tool"], r["form"]) for r in found["script_owned"])))
print("every write-tool call by tool:", dict(collections.Counter(
    row["tool"] for row in log.sequence if not row["command"] and metrics.WRITE_TOOL.search(row["tool"]))))
result = json.loads((out / "result.json").read_text())
saved = json.loads((out / "metrics.json").read_text())
built = dossier.build_dossier(out, result, saved)
for signal in built["signals"]:
    if signal["signal_id"] in ("SIG-OWNERSHIP-SCRIPT-EDIT", "SIG-EFFICIENCY-COSTLY-STAGES"):
        print(signal["signal_id"], "|", signal["title"], "|", signal["samples"])
