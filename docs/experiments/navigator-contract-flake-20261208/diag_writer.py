"""Diagnostic: run the flaky test's own code with a timeline of CLI calls and listings, then name the
files that changed between the `before` listing and the refused commands' listings, when each was
written, by which observer (progress-observer.json pid) and what the new page says."""
import importlib.util
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location("navcontract", ROOT / "test" / "shiploop-navigator-contract.test.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["navcontract"] = mod
spec.loader.exec_module(mod)

T0 = time.time_ns()
events = []


def ms(ns):
    return f"{(ns - T0) / 1e6:9.1f}ms"


class Diag(mod.CliBoundaryRegressionTests):
    def cli(self, *argv, cwd=None):
        start = time.time_ns()
        out = super().cli(*argv, cwd=cwd)
        events.append((start, time.time_ns(), "cli " + " ".join(a for a in argv[:1]) + f" rc={out.returncode}"))
        if argv[0] == "complete" and float(os.environ.get("DIAG_DELAY", "0")) > 0:
            time.sleep(float(os.environ["DIAG_DELAY"]))  # diagnostic only: shift the test against the observer's tick
            events.append((time.time_ns(), time.time_ns(), f"diag delay {os.environ['DIAG_DELAY']}s done"))
        return out

    def _listing(self, root):
        start = time.time_ns()
        snap = super()._listing(root)
        mt = {}
        for p in root.rglob("*"):
            if p.name != ".lock" and p.is_file():
                mt[str(p.relative_to(root))] = p.stat().st_mtime_ns
        events.append((start, time.time_ns(), "listing", snap, mt))
        return snap

    def tearDown(self):
        run = self.base / "run"
        status = run / "progress-observer.json"
        print("progress-observer.json:", status.read_text() if status.exists() else "(none)")
        ps = subprocess.run(["ps", "-axo", "pid,ppid,lstart,command"], check=False, capture_output=True, text=True).stdout
        print("processes naming this test's base or state home:")
        for line in ps.splitlines():
            if str(self.base) in line or os.environ.get("XDG_STATE_HOME", "@@") in line:
                print("  ", line.split()[0], line.split("/scripts/", 1)[-1][:300])
        listings = [e for e in events if e[2] == "listing"]
        # The `before` of the subtests is the listing taken right after state.md was unlinked: the 4th listing
        # (1: before forced init, 2: after forced init ... the test calls _listing at lines 2720, 2725, 2762, 2770x2).
        for e in events:
            print(ms(e[0]), "->", ms(e[1]), e[2])
        # The test's comparisons: listing 0 vs 1 (forced init on the live run, test lines 2720/2725), then listing 2
        # (after state.md was unlinked) vs 3 (refused init) and vs 4 (refused next), lines 2762/2770.
        pairs = [(0, 1, "forced-init on the live run"), (2, 3, "refused init, deleted state.md"),
                 (2, 4, "refused next, deleted state.md")]
        for bi, ai, label in pairs:
            if ai >= len(listings):
                print(f"[{label}]: not reached")
                continue
            before, after = listings[bi], listings[ai]
            b, a = dict(before[3]), dict(after[3])
            changed = sorted(k for k in set(b) | set(a) if b.get(k) != a.get(k))
            print(f"[{label}] window {ms(before[1])} .. {ms(after[0])}: changed files: {changed}")
            for name in changed:
                m = after[4].get(name)
                print(f"   {name}: mtime {ms(m) if m else 'gone'}; before-listing mtime "
                      f"{ms(before[4][name]) if name in before[4] else 'absent'}")
                text = (a.get(name) or b"").decode("utf-8", "replace")
                hit = re.search(r"observation unavailable[^\"<\\]{0,160}", text)
                if hit:
                    print("      contains:", hit.group(0))
        super().tearDown()


suite = __import__("unittest").TestSuite([Diag("test_init_refuses_force_and_non_dedicated_run_directories")])
with open(os.devnull, "w") as quiet:
    res = __import__("unittest").TextTestRunner(verbosity=0, stream=quiet).run(suite)
print("RESULT:", "pass" if res.wasSuccessful() else f"fail ({len(res.failures)} failures, {len(res.errors)} errors)")
