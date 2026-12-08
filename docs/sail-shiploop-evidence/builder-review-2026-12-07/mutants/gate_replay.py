"""Supplementary to Check A: replay a saved zero-mutant gate call with the "after" code, tests included.

Usage:
  python3 -I gate_replay.py SCRIPTS_DIR REPO BASE_TREE CANDIDATE_TREE WORK_DIR OUT_JSONL LABEL \
      --files F [F ...] --commands C [C ...] [--timeout S]

What the gate does, rebuilt from ``shiploop_mutation._check`` with the saved call's own trees and focused commands:
the lines each file changed between the trees (``git diff -U0``), ``candidates()`` on them, ``sample()`` of
``MUTANT_SAMPLE``; a copy of the candidate tree (``git archive``, read only); the focused commands unmutated (must
pass), then each sampled mutant alone, the commands in order until one exits non-zero (killed) or all pass
(survived), each command through ``sh -c`` at the copy's root with ``TMPDIR`` in WORK_DIR, cut at ``--timeout``.
A killed mutant's command set is run once more; a differing result is "unstable".
"""

import argparse
import io
import json
import os
import re
import signal
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_mutants import sweep

# The first failing test in TAP (``not ok N - name``) or spec (``\u2716 name (1.2ms)``) output.
FAILED = re.compile(r"^\s*(?:not ok \d+ - |\u2716 )(?!failing tests)(.+?)(?: \([\d.]+m?s\))?$", re.MULTILINE)


def git(repo, *args):
    return subprocess.run(["git", "--no-optional-locks", "-C", repo, *args], check=True, capture_output=True).stdout


def export(repo, tree, dest):
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(git(repo, "archive", tree))) as tar:
        tar.extractall(dest, filter="data")


def run_commands(commands, cwd, work, tag, timeout):
    tmp = Path(work) / "tmp" / tag
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("NODE_TEST_CONTEXT", None)
    env["TMPDIR"] = str(tmp) + "/"
    for command in commands:
        proc = subprocess.Popen(["sh", "-c", command], cwd=cwd, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return "timeout", command, None, sweep(work)
        (Path(work) / "logs").mkdir(exist_ok=True)
        with (Path(work) / "logs" / (tag + ".log")).open("a", encoding="utf-8") as log:
            log.write("# " + command + "\n" + out)
        if proc.returncode != 0:
            first = FAILED.search(out)
            return "killed", command, first.group(1).strip() if first else None, sweep(work)
    return "survived", "", None, sweep(work)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("scripts", "repo", "base", "candidate", "work", "out", "label"):
        ap.add_argument(name)
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--commands", nargs="+", required=True)
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()
    sys.path.insert(0, str(Path(args.scripts).resolve()))
    import shiploop_mutation as mutation

    by_file, texts = {}, {}
    for rel in args.files:
        diff = git(args.repo, "diff", "--no-color", "--no-ext-diff", "--no-renames", "-U0", args.base, args.candidate,
                   "--", rel).decode("utf-8", "surrogateescape")
        lines = []
        for raw in diff.splitlines():
            hunk = mutation._HUNK.match(raw)
            if hunk:
                start = int(hunk.group(1))
                lines.extend(range(start, start + int(hunk.group(2) if hunk.group(2) is not None else 1)))
        texts[rel] = git(args.repo, "cat-file", "blob", args.candidate + ":" + rel).decode("utf-8")
        by_file[rel] = mutation.candidates(texts[rel], lines, path=rel)
    chosen = mutation.sample(by_file)
    work = Path(args.work).resolve() / args.label
    copy = work / "copy"
    export(args.repo, args.candidate, copy)
    status, by, _first, stopped = run_commands(args.commands, copy, str(work), "unmodified", args.timeout)
    out = Path(args.out)
    head = {"label": args.label, "kind": "unmodified", "candidates": sum(map(len, by_file.values())),
            "sampled": len(chosen), "commands": args.commands, "status": status, "by": by,
            "stopped": [pid for pid, _why in stopped]}
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(head) + "\n")
    print(json.dumps(head), flush=True)
    if status != "survived":
        return 1
    for index, mutant in enumerate(chosen, 1):
        target = copy / mutant["file"]
        original = target.read_bytes()
        lines = texts[mutant["file"]].splitlines(keepends=True)
        line = lines[mutant["line"] - 1]
        lines[mutant["line"] - 1] = mutant["mutated"] + line[len(line.rstrip("\r\n")):]
        results = []
        try:
            target.write_bytes("".join(lines).encode("utf-8"))
            started = time.monotonic()
            results.append(run_commands(args.commands, copy, str(work), f"m{index:02d}-a1", args.timeout))
            if results[0][0] != "survived":
                results.append(run_commands(args.commands, copy, str(work), f"m{index:02d}-a2", args.timeout))
            seconds = round(time.monotonic() - started, 2)
        finally:
            target.write_bytes(original)
        states = [r[0] != "survived" for r in results]
        outcome = ("unstable" if len(states) == 2 and states[0] != states[1]
                   else "killed" if states[0] else "survived")
        row = {"label": args.label, "kind": "mutant", "file": mutant["file"], "line": mutant["line"],
               "column": mutant["column"], "operator": mutant["operator"], "original": mutant["original"],
               "replacement": mutant["replacement"], "outcome": outcome, "by": results[-1][1],
               "failing_test": results[-1][2], "seconds": seconds,
               "stopped": [pid for r in results for pid, _why in r[3]]}
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
