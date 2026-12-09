#!/usr/bin/env python3
"""One helper walk over a whole delivery; at each producer stage, in process, exactly what the CLI's `next` does
(navigator.dispatch, command next), then the full packet file it wrote.

usage: walk.py <checkout> <out-dir> <label> [core|ns]
"""
import contextlib
import importlib.util
import io
import sys
import time
import types
from pathlib import Path

checkout, out, label = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3]
mode = sys.argv[4] if len(sys.argv) > 4 else "core"
sys.path.insert(0, str(checkout / "skills/shiploop/scripts"))
sys.path.insert(0, str(checkout / "test"))
started = time.monotonic()
spec = importlib.util.spec_from_file_location("walk_test_loop", checkout / "test/shiploop-test-loop.test.py")
tl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tl)
from importlib.machinery import SourceFileLoader  # noqa: E402
_loader = SourceFileLoader("shiploop_cli_core", str(checkout / "skills/shiploop/scripts/shiploop"))
_spec = importlib.util.spec_from_loader("shiploop_cli_core", _loader)
core_module = importlib.util.module_from_spec(_spec)
_loader.exec_module(core_module)  # what the CLI passes as core

core = core_module if mode == "core" else tl.CORE
case = tl.TestLoopTests("runTest")
case.setUp()
case.start()
seen = {}


def grab(state):
    stage = tl.nav.current_stage(state)
    if stage in seen:
        return
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        tl.nav.dispatch(core, case.run_dir, state, types.SimpleNamespace(command="next", full=False))
    text = tl.nav.packet_path(case.run_dir, state).read_text(encoding="utf-8")
    seen[stage] = text
    (out / f"{label}-{stage}.packet.txt").write_text(text, encoding="utf-8")


try:
    case.drive_to("handoff", each=grab)
    grab(case.state())
finally:
    case.doCleanups()
print(label, "stages", len(seen), "seconds", round(time.monotonic() - started, 2))
