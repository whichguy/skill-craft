#!/usr/bin/env python3
"""Pair each run_command tool call in the main brain transcript_full.jsonl with the next GENERIC step (its output),
and report truncated outputs of commands that invoke `shiploop complete`.
Usage: trunc.py RUN_DIR [-v]"""
import collections, json, os, re, sys

run = sys.argv[1]
verbose = "-v" in sys.argv
ids = collections.Counter(re.findall(r"brain/([0-9a-f-]{36})", open(os.path.join(run, "events.jsonl")).read()))
bid = ids.most_common(1)[0][0]
tf = os.path.join(run, "home/.gemini/antigravity-cli/brain", bid, ".system_generated/logs/transcript_full.jsonl")
steps = [json.loads(l) for l in open(tf) if l.strip()]
COMPLETE = re.compile(r"""shiploop["']?\s+complete\b""")
SEP = re.compile(r"&&|\|\||;|\n|\|")
pending = []
res = collections.Counter()
for st in steps:
    if st.get("tool_calls"):
        pending = [tc for tc in st["tool_calls"]]
        continue
    if st.get("type") == "GENERIC" and pending:
        tc = pending.pop(0)
        if tc.get("name") != "run_command":
            continue
        cmd = tc["args"].get("CommandLine", "")
        if not COMPLETE.search(cmd):
            continue
        chained = bool(SEP.search(cmd))
        trunc = "output was truncated" in (st.get("content") or "")
        res[(("chained" if chained else "standalone"), ("truncated" if trunc else "whole"))] += 1
        if verbose and trunc:
            print(st["step_index"], "chained" if chained else "standalone")
print(os.path.basename(run.rstrip("/")), dict(res))
