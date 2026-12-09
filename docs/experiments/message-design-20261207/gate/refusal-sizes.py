"""Character counts of each refusal variant of the message-design gate (scratch evidence; writes nothing into the worktree).

Usage: python3 -B refusal-sizes.py <worktree>

Each variant is produced by the real gate (navigator._check_submitted_concerns, plan stage) over a temporary repository;
the temporary path is replaced with the 6-character placeholder "<repo>" before counting, so the counts are those of a
refusal for a repository whose path is "<repo>" (add len(real path) - 6 for each path occurrence: one per part).
Counted text is the NavigatorError message only (no "ShipLoop navigator: " or "ShipLoop check: the check says no. "
prefix).
"""
import sys
import tempfile
from pathlib import Path

WT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(WT / "skills/shiploop/scripts"))
sys.dont_write_bytecode = True
import shiploop_concerns as concerns  # noqa: E402
import shiploop_knowledge_home as knowledge  # noqa: E402
import shiploop_navigator as navigator  # noqa: E402

TABLE = ("### Messages\n| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | "
         "If repeated, late or lost |\n|---|---|---|---|---|---|---|\n"
         "| ask | request | page -> server | HTTP POST /api | R-1 | 200: the reply | repeat is harmless |\n")
HEADER, RULE = TABLE.splitlines()[1:3]


def plan(messaging=None, observability=None):
    anchors = {"messaging": messaging, "observability": observability}
    rows = [({"id": n, "applies": "yes", "decision": "d", "anchor": anchors[n], "owner_stage": "step-plan"}
             if anchors.get(n) else {"id": n, "applies": "no", "reason": "r"}) for n in concerns.CONCERN_IDS]
    return {"outcome": "done", "summary": "s", "work_items": [{"id": "W1", "title": "t"}], "concerns": {"W1": rows}}


def answer(architecture, result):
    with tempfile.TemporaryDirectory() as tmp:
        if architecture is not None:
            home = Path(tmp) / knowledge.HOME
            home.mkdir(parents=True)
            (home / knowledge.ARCHITECTURE).write_text(architecture, encoding="utf-8")
        try:
            navigator._check_submitted_concerns({"repo": tmp, "work_items": []}, "plan", result)
        except navigator.NavigatorError as exc:
            return str(exc).replace(tmp, "<repo>")
    return ""


M = "KNOWLEDGE/architecture.md ### Messages"
variants = {
    "G1 file fault: does not exist": (None, plan(messaging=M)),
    "G1 file fault: has no Messages heading": ("## Interfaces\nGET / serves the page.\n", plan(messaging=M)),
    "G1 file fault: heading with no table": ("### Messages\nGET / serves the page.\n", plan(messaging=M)),
    "G1 file fault: header not the seven columns": ("### Messages\n| Message | Kind | Channel |\n|---|---|---|\n| a | b | c |\n",
                                                    plan(messaging=M)),
    "G1 file fault: no filled row": ("### Messages\n" + HEADER + "\n" + RULE + "\n| ask | request | p -> s | HTTP | R-1 |  | x |\n",
                                     plan(messaging=M)),
    "G1 file fault + anchor fault (anchor \"KNOWLEDGE/spec.md\")": (None, plan(messaging="KNOWLEDGE/spec.md")),
    "G1 anchor fault only (anchor \"KNOWLEDGE/spec.md\")": (TABLE, plan(messaging="KNOWLEDGE/spec.md")),
    "G2 names no AD-<n> (anchor \"KNOWLEDGE/architecture.md\")": (TABLE, plan(observability="KNOWLEDGE/architecture.md")),
    "G2 names AD-9, which has no entry there (anchor \"KNOWLEDGE/architecture.md AD-9\")":
        ("## Decisions\n- AD-1: x. Accepted.\n", plan(observability="KNOWLEDGE/architecture.md AD-9")),
    "G1 + G2 together (no file; anchors \"KNOWLEDGE/spec.md\" and \"KNOWLEDGE/architecture.md\")":
        (None, plan(messaging="KNOWLEDGE/spec.md", observability="KNOWLEDGE/architecture.md")),
}
for name, (text, result) in variants.items():
    reply = answer(text, result)
    first = reply.split("\n", 1)[0]
    print(f"{name}: total {len(reply)} characters, first line {len(first)}")
    print("    " + reply.replace("\n", "\n    "))
print(f"_MESSAGES_RULES paragraph: {len(concerns._MESSAGES_RULES)} characters")
print(f"_OBSERVABILITY_FLOOR paragraph: {len(concerns._OBSERVABILITY_FLOOR)} characters")
for i, words in enumerate(concerns.GATE_WORDS, 1):
    print(f"GATE_WORDS[{i}] (Checked-by addition): {len(words)} characters")
print(f"Checked-by addition as rendered ('; ' + '; '.join(GATE_WORDS)): {2 + len('; '.join(concerns.GATE_WORDS))} characters")
