"""Supplementary to Check A: run the mutants measured for one build against another of its commands.

Usage:
  python3 -I run_extra.py MUTANTS_JSONL BUILD PRISTINE_DIR WORK_DIR OUT_JSONL COMMAND [--timeout S]

Reads the build's mutant rows from MUTANTS_JSONL (``run_mutants.py`` output) and, for each, applies its ``mutated``
line to a fresh copy of PRISTINE_DIR and runs COMMAND through ``sh -c`` at the copy's root (``TMPDIR`` in WORK_DIR,
``NODE_TEST_CONTEXT`` removed, cut at ``--timeout``). A failing run is run once more; a differing result is
"unstable". The unmodified copy runs first and must pass.
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_mutants import sweep


def run(command, cwd, work, tag, timeout):
    tmp = Path(work) / "tmp" / tag
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("NODE_TEST_CONTEXT", None)
    env["TMPDIR"] = str(tmp) + "/"
    started = time.monotonic()
    proc = subprocess.Popen(["sh", "-c", command], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        code = "timeout"
    (Path(work) / "logs").mkdir(exist_ok=True)
    (Path(work) / "logs" / (tag + ".log")).write_text(out, encoding="utf-8")
    tail = [line for line in out.strip().splitlines() if line.strip()][-1:] if out.strip() else []
    return {"exit": code, "seconds": round(time.monotonic() - started, 2), "last_line": tail[0][:200] if tail else "",
            "stopped": [pid for pid, _why in sweep(str(work))]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("mutants", "build", "pristine", "work", "out", "command"):
        ap.add_argument(name)
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()
    rows = [json.loads(line) for line in Path(args.mutants).read_text(encoding="utf-8").splitlines()]
    rows = [r for r in rows if r["build"] == args.build and r["kind"] == "mutant"]
    work = Path(args.work).resolve() / (args.build + "-extra")
    work.mkdir(parents=True, exist_ok=False)
    base = work / "unmodified"
    shutil.copytree(args.pristine, base)
    head = {"build": args.build, "kind": "unmodified", "command": args.command, **run(args.command, base, work,
                                                                                       "unmodified", args.timeout)}
    out = Path(args.out)
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(head) + "\n")
    print(json.dumps(head), flush=True)
    if head["exit"] != 0:
        return 1
    for row in rows:
        copy = work / row["id"]
        shutil.copytree(args.pristine, copy)
        target = copy / row["file"]
        lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
        line = lines[row["line"] - 1]
        body = line.rstrip("\r\n")
        start = row["column"] - 1
        assert body[start:start + len(row["original"])] == row["original"], row["id"]
        lines[row["line"] - 1] = body[:start] + row["replacement"] + body[start + len(row["original"]):] \
            + line[len(body):]
        target.write_text("".join(lines), encoding="utf-8")
        runs = [run(args.command, copy, work, row["id"] + "-a1", args.timeout)]
        if runs[0]["exit"] != 0:
            runs.append(run(args.command, copy, work, row["id"] + "-a2", args.timeout))
        failed = [r["exit"] != 0 for r in runs]
        outcome = ("unstable" if len(failed) == 2 and failed[0] != failed[1]
                   else "killed" if failed[0] else "survived")
        rec = {"build": args.build, "kind": "mutant", "id": row["id"], "file": row["file"], "line": row["line"],
               "column": row["column"], "original": row["original"], "replacement": row["replacement"],
               "command": args.command, "outcome": outcome, "runs": runs}
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(row["id"], row["line"], repr(row["original"]), outcome, runs[-1]["last_line"][:90], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
