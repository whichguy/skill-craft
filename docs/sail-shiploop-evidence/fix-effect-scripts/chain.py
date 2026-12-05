#!/usr/bin/env python3
"""Count `shiploop complete` invocations and which are chained, from full transcripts.
Usage: chain.py RUN_DIR [-v]"""
import re, subprocess, sys, os

run = sys.argv[1]
verbose = "-v" in sys.argv
here = os.path.dirname(os.path.abspath(__file__))
out = subprocess.run([sys.executable, "-I", os.path.join(here, "tcmds.py"), run, "--tool", "run_command"],
                     capture_output=True, text=True).stdout
COMPLETE = re.compile(r"""shiploop["']?\s+complete\b""")
UDONE = re.compile(r"""until_loop_ephemeral\.py["']?\s+done\b""")
CHECK = re.compile(r"""shiploop["']?\s+check\b""")
RM = re.compile(r"\brm\s+-")
SEP = re.compile(r"&&|\|\||;| \\n |\|")
c = dict(complete=0, chained=0, check_done_complete=0, done_complete=0, rm_complete=0, other_chain=0)
for line in out.splitlines():
    step, tool, cmd = line.split("\t", 2)
    if not COMPLETE.search(cmd):
        continue
    c["complete"] += 1
    if not SEP.search(cmd):
        continue
    c["chained"] += 1
    if UDONE.search(cmd) and CHECK.search(cmd):
        kind = "check_done_complete"
    elif UDONE.search(cmd):
        kind = "done_complete"
    elif RM.search(cmd):
        kind = "rm_complete"
    else:
        kind = "other_chain"
    c[kind] += 1
    if verbose:
        print(step, kind, cmd[:200].replace(run, "$R"))
print(os.path.basename(run.rstrip("/")), " ".join(f"{k}={v}" for k, v in c.items()))
