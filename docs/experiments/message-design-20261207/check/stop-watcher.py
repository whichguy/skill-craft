#!/usr/bin/env python3
"""The README's stop watcher ("The S-6 pair, a stage boundary and the inside of a stage"), with three changes:

* it finds the repository root from its own location, so it runs from any current directory;
* it takes the pid of the run.py it watches and exits 3, writing no stop file, when that process has ended before the
  stage was reached (and 4, writing no stop file, when the stage is in the history but run.py had already ended);
* it prints one line when it writes the stop file.

    python3 stop-watcher.py <output> after|inside <stage> <run.py pid>

Exit status: 0 the stop file was written; 3 run.py ended before the stage was reached; 4 the stage was reached but
run.py had already ended, so no stop file was written; 2 a usage error.
"""
import os
import pathlib
import sys
import time


def repo_root() -> pathlib.Path:
    here = pathlib.Path(__file__).resolve().parent
    for folder in (here, *here.parents):
        if (folder / "test" / "shiploop_e2e" / "metrics.py").is_file():
            return folder
    raise SystemExit(f"stop-watcher: no test/shiploop_e2e/metrics.py above {here}")


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


if len(sys.argv) != 5 or sys.argv[2] not in ("after", "inside") or not sys.argv[4].isdigit():
    print(__doc__, file=sys.stderr)
    raise SystemExit(2)
sys.path.insert(0, str(repo_root() / "test" / "shiploop_e2e"))
import metrics  # noqa: E402

out, where, stage, pid = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
while True:
    running = alive(pid)  # read before the state, so a stage seen below was reached while run.py was still running
    run = next(iter(out.glob(".shiploop-runs/*/run")), None)          # exists once ShipLoop has started the run
    state = metrics.engine_state(run) if run else {}
    history = state.get("history", [])
    waiting = [p.stem for p in (run / "inbox").glob("*.md") if p.stem not in {h.get("action") for h in history}] if run else []
    if (where == "after" and stage in [h.get("stage") for h in history]) or \
       (where == "inside" and metrics.current_stage(state) == stage and waiting):
        if not running:
            print(f"stop-watcher: {where} {stage} reached in {out}, but run.py pid {pid} had already ended: no stop file written",
                  flush=True)
            raise SystemExit(4)
        (out / "stop").write_text("")
        print(f"stop-watcher: {where} {stage} reached; wrote {out / 'stop'} at {time.strftime('%Y-%m-%d %H:%M:%S')}",
              flush=True)
        break
    if not running:
        print(f"stop-watcher: run.py pid {pid} ended before {where} {stage} was reached in {out}: no stop file written",
              flush=True)
        raise SystemExit(3)
    time.sleep(0.5)
