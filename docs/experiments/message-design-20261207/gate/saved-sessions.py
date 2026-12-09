"""The real plan concern gate on the four saved plan-stage sessions (scratch evidence).

Usage: python3 -B saved-sessions.py <worktree> [<output file>]

For each session in <worktree>/docs/experiments/message-design-20261207/check/sessions/<label>/, copy its
architecture.md into a fresh temporary repository at docs/shiploop/architecture.md, read the accepted plan result's
``result`` object from plan-result.md, and call shiploop_navigator._check_submitted_concerns(state, "plan", result)
with state {"repo": <temporary repository>, "work_items": []}: the same call complete and check make
(shiploop_navigator._evaluate).  Prints "accepted" or the refusal text verbatim; writes nothing into the worktree.
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
WT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else None
sys.path.insert(0, str(WT / "skills/shiploop/scripts"))
import shiploop_knowledge_home as knowledge  # noqa: E402
import shiploop_navigator as navigator  # noqa: E402

SESSIONS = WT / "docs/experiments/message-design-20261207/check/sessions"
TEMP_MARK = "<temporary repository>"

report = []
for label in ("a-sonnet", "a-sol", "b-sonnet", "b-sol"):
    text = (SESSIONS / label / "plan-result.md").read_text(encoding="utf-8")
    result = json.loads(re.search(r"```shiploop-state\s*(\{.*\})\s*```", text, re.S).group(1))["result"]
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
