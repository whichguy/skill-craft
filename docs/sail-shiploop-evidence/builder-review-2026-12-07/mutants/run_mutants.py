"""Measure 2 of Check A: run each page mutant alone against the build's own ``node --test``.

Usage:
  python3 -I run_mutants.py COUNT_JSON BUILD PRISTINE_DIR WORK_DIR OUT_JSONL [--seed N] [--limit N] [--timeout S]

COUNT_JSON is ``count.py`` output for the "after" code. Page mutants are those whose place is
``page-script-in-string``, ``page-script-own-file``, ``style`` or ``markup``. All are run when there are ``--limit``
(40) or fewer; otherwise ``random.Random(seed).sample`` of them, sorted by (file, line, column, operator) first.

For each: a fresh copy of PRISTINE_DIR under WORK_DIR; the mutant's line replaced by its ``mutated`` text (line ending
kept, as ``shiploop_mutation._check`` does); parse checks (``node --check`` on a mutated ``.js`` file; the page's
executable ``<script>`` bodies, rendered by the page module or read from the ``.html`` file, through ``node --check``);
then ``node --test --test-timeout=120000 --test-reporter=tap`` at the copy's root with ``TMPDIR`` in WORK_DIR and
``NODE_TEST_CONTEXT`` removed, cut at ``--timeout`` seconds. A failing run is run once more. The unmodified copy runs
first and must pass. After every run, processes whose working folder lies under WORK_DIR, or whose command line names
WORK_DIR, are stopped by pid (their command lines are not written anywhere).
"""

import argparse
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

PAGE_PLACES = ("page-script-in-string", "page-script-own-file", "style", "markup")
RENDER = ("const m = require(process.argv[1]); const f = m.renderPage || m.renderGameHtml;"
          " process.stdout.write(f());")
SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.DOTALL | re.IGNORECASE)
NODE = shutil.which("node") or "node"


def ancestors():
    found, pid = set(), os.getpid()
    while pid > 1:
        found.add(pid)
        out = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], check=False, capture_output=True,
                             text=True).stdout.strip()
        if not out:
            break
        pid = int(out)
    return found


def sweep(work):
    """Stop processes left under ``work`` (by cwd or by a command line naming it); return [(pid, why)]."""
    work_real = os.path.realpath(work)
    names = {work, work_real, work_real.replace("/private", "", 1)}
    found = {}
    out = subprocess.run(["lsof", "-w", "-d", "cwd", "-Fpn"], check=False, capture_output=True, text=True).stdout
    pid = None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None and os.path.realpath(line[1:]).startswith(work_real):
            found[pid] = "cwd under the work folder"
    listing = subprocess.run(["ps", "-axo", "pid=,command="], check=False, capture_output=True, text=True).stdout
    for line in listing.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and any(name in parts[1] for name in names):
            found.setdefault(int(parts[0]), "command line names the work folder")
    for own in ancestors():
        found.pop(own, None)
    for pid in found:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    if found:
        time.sleep(1.0)
        for pid in found:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    return sorted(found.items())


def parse_tap(text):
    top = re.search(r"^not ok \d+ - (.+)$", text, re.MULTILINE)
    any_level = re.search(r"^\s*not ok \d+ - (.+)$", text, re.MULTILINE)
    counts = {key: int(m.group(1)) if (m := re.search(r"^# " + key + r" (\d+)", text, re.MULTILINE)) else None
              for key in ("tests", "pass", "fail")}
    counts.update(first_failing_top=top.group(1).strip() if top else None,
                  first_failing=any_level.group(1).strip() if any_level else None)
    return counts


def run_tests(cwd, work, tag, timeout, logs):
    tmp = Path(work) / "tmp" / tag
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.pop("NODE_TEST_CONTEXT", None)
    env["TMPDIR"] = str(tmp) + "/"
    argv = [NODE, "--test", "--test-timeout=120000", "--test-reporter=tap"]
    started = time.monotonic()
    proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
    seconds = round(time.monotonic() - started, 2)
    (Path(logs) / (tag + ".log")).write_text(out, encoding="utf-8")
    stopped = sweep(work)
    row = {"exit": proc.returncode, "timed_out": timed_out, "seconds": seconds,
           "stopped_after": [{"pid": pid, "why": why} for pid, why in stopped]}
    row.update(parse_tap(out))
    return row


def page_script_parses(copy, rel, work, tag):
    """(True|False, detail) for the page's executable scripts after the mutation."""
    target = Path(copy) / rel
    if rel.lower().endswith((".html", ".htm")):
        html = target.read_text(encoding="utf-8")
    else:
        res = subprocess.run([NODE, "-e", RENDER, str(target)], cwd=copy, check=False, capture_output=True,
                             text=True, timeout=60)
        if res.returncode != 0:
            last = res.stderr.strip().splitlines()[-1][:200] if res.stderr.strip() else ""
            return False, "render failed: " + last
        html = res.stdout
    script = Path(work) / "tmp" / (tag + "-page.js")
    script.write_text("\n;\n".join(SCRIPT.findall(html)), encoding="utf-8")
    res = subprocess.run([NODE, "--check", str(script)], check=False, capture_output=True, text=True, timeout=60)
    return res.returncode == 0, res.stderr.strip().splitlines()[0][:200] if res.returncode else ""


def apply(copy, mutant):
    target = Path(copy) / mutant["file"]
    lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
    line = lines[mutant["line"] - 1]
    body = line.rstrip("\r\n")
    start = mutant["column"] - 1
    assert body[start:start + len(mutant["original"])] == mutant["original"], (mutant, body)
    lines[mutant["line"] - 1] = mutant["mutated"] + line[len(body):]
    target.write_text("".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("count_json")
    ap.add_argument("build")
    ap.add_argument("pristine")
    ap.add_argument("work")
    ap.add_argument("out_jsonl")
    ap.add_argument("--seed", type=int, default=20261207)
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()
    data = json.loads(Path(args.count_json).read_text(encoding="utf-8"))["builds"][args.build]
    page = sorted(({"file": rel, **row} for rel, entry in data["files"].items() for row in entry.get("mutants", ())
                   if row["place"] in PAGE_PLACES),
                  key=lambda r: (r["file"], r["line"], r["column"], r["operator"]))
    sampled = len(page) > args.limit
    chosen = sorted(random.Random(args.seed).sample(page, args.limit) if sampled else page,
                    key=lambda r: (r["file"], r["line"], r["column"], r["operator"]))
    work = Path(args.work).resolve() / args.build
    logs = work / "logs"
    logs.mkdir(parents=True, exist_ok=False)
    out = Path(args.out_jsonl)
    base_copy = work / "unmodified"
    shutil.copytree(args.pristine, base_copy)
    base = run_tests(base_copy, str(work), "unmodified", args.timeout, logs)
    header = {"build": args.build, "kind": "unmodified", "page_mutants": len(page), "run": len(chosen),
              "sampled": sampled, "seed": args.seed if sampled else None, **base}
    with out.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(header) + "\n")
    print(json.dumps({k: header[k] for k in ("build", "page_mutants", "run", "sampled", "exit", "tests", "seconds")}),
          flush=True)
    if base["exit"] != 0:
        print("unmodified copy did not pass; no mutant run", flush=True)
        return 1
    for index, mutant in enumerate(chosen, 1):
        tag = f"m{index:03d}"
        copy = work / tag
        shutil.copytree(args.pristine, copy)
        apply(copy, mutant)
        file_ok = True
        file_detail = ""
        if mutant["file"].endswith((".js", ".cjs", ".mjs")):
            res = subprocess.run([NODE, "--check", str(copy / mutant["file"])], check=False,
                                 capture_output=True, text=True, timeout=60)
            file_ok = res.returncode == 0
            file_detail = res.stderr.strip().splitlines()[0][:200] if res.returncode else ""
        page_ok, page_detail = page_script_parses(copy, mutant["file"], work, tag) if file_ok else (None, "")
        runs = [run_tests(copy, str(work), tag + "-a1", args.timeout, logs)]
        if runs[0]["exit"] != 0:
            runs.append(run_tests(copy, str(work), tag + "-a2", args.timeout, logs))
        failed = [r["exit"] != 0 for r in runs]
        if not file_ok:
            outcome = "broke the build"
        elif page_ok is False:
            outcome = "broke the page script"
        elif len(failed) == 2 and failed[0] != failed[1]:
            outcome = "unstable"
        elif failed[0] and (len(failed) == 1 or failed[1]):
            outcome = "killed"
        else:
            outcome = "survived"
        row = {"build": args.build, "kind": "mutant", "id": tag, "file": mutant["file"], "line": mutant["line"],
               "column": mutant["column"], "place": mutant["place"], "operator": mutant["operator"],
               "original": mutant["original"], "replacement": mutant["replacement"],
               "mutated_line": mutant["mutated"].strip()[:240], "file_parses": file_ok, "file_parse_error": file_detail,
               "page_script_parses": page_ok, "page_script_parse_error": page_detail, "outcome": outcome,
               "failing_test": runs[-1]["first_failing_top"] if runs[-1]["exit"] else None,
               "failing_subtest": runs[-1]["first_failing"] if runs[-1]["exit"] else None,
               "runs": runs}
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(tag, mutant["file"] + ":" + str(mutant["line"]), repr(mutant["original"]), "->",
              repr(mutant["replacement"]), outcome, row["failing_test"], [r["seconds"] for r in runs], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
