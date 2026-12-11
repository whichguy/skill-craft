#!/usr/bin/env python3
"""Timing probe for the slice stop: how wide is the window in which a stop leaves a transaction pending, and how far was
each poll from it. The fake host is the suite's FAKE_HOST with timestamps only (no delay): for the transaction that moves
the run past the inner loop it logs when state.md was written and when the journal was removed; the harness side logs
each poll's time and answer (step_slice.slice_complete, which drive's stop_when asks). Usage:
timing.py <repo root> <n> <jsonl out>"""
import importlib.util
import json
import sys
import time
from pathlib import Path

repo, n, sink = Path(sys.argv[1]).resolve(), int(sys.argv[2]), Path(sys.argv[3])
sys.path.insert(0, str(repo / "test"))
spec = importlib.util.spec_from_file_location("slice_suite", repo / "test" / "shiploop-e2e-slice.test.py")
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)

STAMPS = '''_stamp_log = run_dir.parent.parent.parent / "fake-stamps.jsonl"
_write_target, _remove_journal = store._write_target, store._remove_journal
def _stamped_write(root, relative, text):
    _write_target(root, relative, text)
    if relative == "state.md":
        with _stamp_log.open("a") as h: h.write(json.dumps({"ev": "state", "t": time.time()}) + "\\n")
def _stamped_remove(root):
    _remove_journal(root)
    with _stamp_log.open("a") as h: h.write(json.dumps({"ev": "journal-removed", "t": time.time()}) + "\\n")
store._write_target, store._remove_journal = _stamped_write, _stamped_remove
'''
ANCHOR = "run_dir = Path(run_dir)\n"
assert suite.FAKE_HOST.count(ANCHOR) == 1
suite.FAKE_HOST = suite.FAKE_HOST.replace(ANCHOR, ANCHOR + STAMPS)

polls = []
real_complete = suite.step_slice.slice_complete


def logged(state):
    answer = real_complete(state)
    polls.append({"t": time.time(), "complete": answer})
    return answer


suite.step_slice.slice_complete = logged


class Probe(suite.SliceCase):
    def runTest(self):
        pass


for i in range(n):
    case = Probe()
    case.setUp()
    polls.clear()
    try:
        seeded = case.seed()
        run_dir = Path(seeded["run_dir"])
        process = case.fake(seeded, "normal")
        log = case.out / "fake-stamps.jsonl"
        stamps = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    finally:
        case.doCleanups()
    # Pair each state write with the journal removal after it; the last pair is the transaction that ended the loop.
    pairs, pending = [], None
    for row in stamps:
        if row["ev"] == "state":
            pending = row["t"]
        elif pending is not None:
            pairs.append((pending, row["t"]))
            pending = None
    stop = next((p["t"] for p in polls if p["complete"]), None)
    last = pairs[-1] if pairs else None
    record = {"i": i, "status": process["status"], "transactions": len(pairs),
              "last_window_ms": round((last[1] - last[0]) * 1000, 2) if last else None,
              "all_windows_ms": [round((b - a) * 1000, 2) for a, b in pairs],
              "stop_after_window_end_ms": round((stop - last[1]) * 1000, 1) if stop and last else None,
              "unfinished_at_stop": pending is not None}
    with sink.open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    print(json.dumps(record), flush=True)
