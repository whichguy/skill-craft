#!/usr/bin/env python3
"""The slice stop against ShipLoop's real CLI (no fake navigator calls). The host runs `shiploop halt` on the seeded run;
inside that command each transaction keeps its journal 5 s after writing its targets (store._remove_journal is wrapped
in the CLI process only), then the host sleeps as a model would. A halted run is no longer active, so the slice poll
stops the host once it reads the halted state.md. Usage: cli_probe.py <repo root> <old-slice.py or "current"> <n> <jsonl>
"old-slice.py" is a copy of test/shiploop_e2e/slice.py from another commit, loaded in place of the current one."""
import importlib.util
import json
import sys
import time
from pathlib import Path

repo, which, n, sink = Path(sys.argv[1]).resolve(), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
sys.path.insert(0, str(repo / "test"))
spec = importlib.util.spec_from_file_location("slice_suite", repo / "test" / "shiploop-e2e-slice.test.py")
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)
packets, run_trace = suite.packets, suite.run_trace
if which == "current":
    slicer = suite.step_slice
else:
    old = importlib.util.spec_from_file_location("slice_under_probe", which)
    slicer = importlib.util.module_from_spec(old)
    old.loader.exec_module(slicer)

HOST = '''
import runpy, sys, time
scripts, cli, run_dir = sys.argv[1:4]
sys.path.insert(0, scripts)
import shiploop_store as store
remove = store._remove_journal
def held(root):
    time.sleep(5)
    remove(root)
store._remove_journal = held
sys.argv = [cli, "halt", "--run-dir=" + run_dir, "--reason", "slice-stop probe"]
try:
    runpy.run_path(cli, run_name="__main__")
except SystemExit:
    pass
time.sleep(120)
'''


class Probe(suite.SliceCase):
    def runTest(self):
        pass


for i in range(n):
    case = Probe()
    case.setUp()
    try:
        seeded = case.seed()
        run_dir = Path(seeded["run_dir"])
        host = case.out / "cli_host.py"
        host.write_text(HOST)
        started = time.time()
        process = slicer.drive([sys.executable, str(host), str(suite.CLI.parent), str(suite.CLI), str(run_dir)],
                               work=case.work, out=case.out, env=suite.GIT_ENV, run_dir=run_dir, timeout=90, watch=False)
        wall = time.time() - started
        traced = run_trace.read(run_dir)
        rows = [json.loads(line) for line in (run_dir / "trace.jsonl").read_text().splitlines() if line.strip()]
        state = suite.store.read_record(run_dir / "state.md")
        record = {"i": i, "slice": "current" if which == "current" else "other", "status": process["status"],
                  "wall": round(wall, 2), "run_status": state["status"],
                  "journal": (run_dir / "transaction.md").exists(),
                  "read_error": (traced or {}).get("error") if traced is not None else "None (no trace)",
                  "emissions_source": packets.emissions(case.out, run_dir)[1],
                  "halt_row_in_trace": any(r.get("kind") == "command" and r.get("verb") == "halt" for r in rows)}
    finally:
        case.doCleanups()
    with sink.open("a") as handle:
        handle.write(json.dumps(record) + "\n")
    print(json.dumps(record), flush=True)
