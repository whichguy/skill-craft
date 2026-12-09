"""The real plan concern gate on saved plan-stage sessions (scratch evidence), for any sessions folder.

Usage: python3 -B saved-sessions.py <worktree> <sessions folder> <label>... [--out <output file>]

A copy of ../gate/saved-sessions.py that takes the sessions folder and the labels as arguments, so the same call runs
on the first round (check/sessions: a-sonnet a-sol b-sonnet b-sol) and the second (check/sessions-2: a-sonnet-2 a-sol-2
b-sonnet-2 b-sol-2).  For each <label>, copy its architecture.md into a fresh temporary repository at
docs/shiploop/architecture.md, read the accepted plan result's ``result`` object from plan-result.md, and call
shiploop_navigator._check_submitted_concerns(state, "plan", result) with state {"repo": <temporary repository>,
"work_items": []}: the same call complete and check make (shiploop_navigator._evaluate).  Prints "accepted" or the
refusal text verbatim; writes nothing into the worktree except the --out file.
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
args = sys.argv[1:]
OUT = None
if "--out" in args:
    at = args.index("--out")
    OUT = Path(args[at + 1])
    del args[at:at + 2]
WT = Path(args[0]).resolve()
SESSIONS = Path(args[1]).resolve()
LABELS = args[2:]
sys.path.insert(0, str(WT / "skills/shiploop/scripts"))
import shiploop_knowledge_home as knowledge
import shiploop_navigator as navigator

TEMP_MARK = "<temporary repository>"

report = []
for label in LABELS:
    text = (SESSIONS / label / "plan-result.md").read_text(encoding="utf-8")
    result = json.loads(re.search(r"```shiploop-state\s*(\{.*\})\s*```", text, re.DOTALL).group(1))["result"]
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / knowledge.HOME
        home.mkdir(parents=True)
        shutil.copy(SESSIONS / label / "architecture.md", home / knowledge.ARCHITECTURE)
        try:
            navigator._check_submitted_concerns({"repo": tmp, "work_items": []}, "plan", result)
            answer = "accepted"
        except navigator.NavigatorError as exc:
            # The temporary directory's name changes every run; it is shown as a fixed mark.
            answer = "refused:\n" + str(exc).replace(str(Path(tmp).resolve()), TEMP_MARK).replace(tmp, TEMP_MARK)
    report.append("=== " + label + "\n" + answer + "\n")

text = "\n".join(report)
print(text, end="")
if OUT is not None:
    OUT.write_text(text, encoding="utf-8")
