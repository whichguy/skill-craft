"""Replay the saved voyage's three fixes with the fix rule's count (sail_lib.triage.symptom_count), on copies."""
import json
import sys
from pathlib import Path

WT = Path("/Users/dadleet/src/skill-craft/.claude/worktrees/sf2-rule-40e954/test/shiploop_e2e")
sys.path.insert(0, str(WT))
from sail_lib import triage  # noqa: E402

R = Path(__file__).resolve().parent


def dossier(run: str) -> dict:
    d = json.loads((R / run / "anomaly-dossier.json").read_text(encoding="utf-8"))
    d["engine_run_dir"] = str(R / run / "engine")  # the copy, never the saved run
    return d


def finished(run: str) -> bool:
    return (json.loads((R / run / "result.json").read_text(encoding="utf-8")).get("shiploop") or {}).get("status") == "done"


def outcome(after, done):
    if after:
        return "came back"
    return "gone" if done and after == 0 else "not reached"


FIXES = [
    ("F1 hello-c1 trivial fix 00b389348 (D-ASSUMPTIONS-EVIDENCE-FRAGMENT-STRIP, minor)", "hello-c1", None,
     [{"trace": ".md#"}, {"trace": "does not exist"}]),
    ("F2 battleship-c1 fix 68fbf0680 (D-LOOP-CONTRACT-OMITS-DONE-JSON-OWNERSHIP)", "battleship-c1", "battleship-c2",
     [{"signal": "SIG-OWNERSHIP-SCRIPT-EDIT"}, {"signal": "SIG-CONTEXT-SILENT-RESET"}]),
    ("F3 battleship-c2 fix 59d22b19c (D-DEFERRED-CONCERNS-OMITS-SCHEMA-AND-IDS)", "battleship-c2", "battleship-c3",
     [{"trace": "concern row"}, {"trace": "unknown concern"}, {"trace": "concern"}]),
]
for name, raised, nxt, symptoms in FIXES:
    print(name)
    for symptom in symptoms:
        before, why = triage.symptom_count(symptom, dossier(raised))
        if nxt is None:
            print(f"  {json.dumps(symptom)}: before {before}{' (' + why + ')' if why else ''}; no next run of the case -> not reached")
            continue
        after, why_after = triage.symptom_count(symptom, dossier(nxt))
        print(f"  {json.dumps(symptom)}: before {before} on {raised}, after {after} on {nxt} "
              f"(finished={finished(nxt)}) -> {outcome(after, finished(nxt))}"
              + (f" [{why or why_after}]" if (why or why_after) else ""))
