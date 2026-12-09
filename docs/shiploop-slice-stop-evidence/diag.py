#!/usr/bin/env python3
"""Diagnostic for StopTests.test_the_archive_and_report_cover_every_packet_the_fake_was_sent.

Runs the test's own steps (seed, the fake host in "normal" mode stopped by the slice poll) N times and records, right
after `drive` returns and again one second later: run_trace.read's error, whether RUN/transaction.md exists, whether
the run's .lock can be taken shared (non-blocking, as shiploop_trace.build does), the emissions source, and the last
trace rows. Usage: diag.py <repo root> <n> <jsonl out> [fake mode]
"""
import fcntl
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

repo, n, sink = Path(sys.argv[1]).resolve(), int(sys.argv[2]), Path(sys.argv[3])
mode = sys.argv[4] if len(sys.argv) > 4 else "normal"
sys.path.insert(0, str(repo / "test"))
spec = importlib.util.spec_from_file_location("slice_suite", repo / "test" / "shiploop-e2e-slice.test.py")
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)
packets, run_trace = suite.packets, suite.run_trace

# held-journal: the fake host's own transaction that moves the run past the inner loop keeps its journal for 5 s after
# state.md is written (store.transaction writes targets in path order, state.md before status.md and timeline.json, and
# removes the journal last), so the slice poll, which reads state.md every 2 s without the run lock, stops the host inside
# that transaction. Nothing else about the fake changes.
HELD = '''
_remove_journal = store._remove_journal
def _held_remove_journal(root):
    saved = store.read_record(Path(root) / "state.md")
    if saved["status"] != "active" or saved["work_index"] > 0 or nav.current_stage(saved) in spec.OUTER:
        time.sleep(5)
    _remove_journal(root)
store._remove_journal = _held_remove_journal
'''
IMPORTS = "import shiploop_navigator as nav, shiploop_stage_spec as spec, shiploop_store as store\n"
if mode == "held-journal":
    assert suite.FAKE_HOST.count(IMPORTS) == 1
    suite.FAKE_HOST = suite.FAKE_HOST.replace(IMPORTS, IMPORTS + HELD.lstrip("\n"))
    mode = "normal"


def lock_free(run_dir: Path):
    try:
        fd = os.open(run_dir / ".lock", os.O_RDONLY | os.O_NONBLOCK)
    except FileNotFoundError:
        return "no-lock-file"
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return True
    except BlockingIOError:
        return False
    finally:
        os.close(fd)


def look(out: Path, run_dir: Path) -> dict:
    traced = run_trace.read(run_dir)
    rows = [json.loads(line) for line in (run_dir / "trace.jsonl").read_text().splitlines() if line.strip()]
    return {"t": round(time.time(), 3), "journal": (run_dir / "transaction.md").exists(), "lock_free": lock_free(run_dir),
            "read_error": (traced or {}).get("error") if traced is not None else "None (no trace)",
            "source": packets.emissions(out, run_dir)[1],
            "last_rows": [{k: r.get(k) for k in ("kind", "verb", "exit", "crashed", "stage", "action")} for r in rows[-3:]]}


class Diag(suite.SliceCase):
    def runTest(self):
        pass


for i in range(n):
    case = Diag()
    case.setUp()
    try:
        seeded = case.seed()
        run_dir = Path(seeded["run_dir"])
        process = case.fake(seeded, mode)
        first = look(case.out, run_dir)
        time.sleep(1.0)
        later = look(case.out, run_dir)
        record = {"i": i, "status": process["status"], "wall": round(process["wall"], 2), "first": first, "later": later}
    finally:
        case.doCleanups()
    with sink.open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    print(i, record["status"], "journal", first["journal"], "lock_free", first["lock_free"], "err", first["read_error"],
          "| 1s later err", later["read_error"], flush=True)
