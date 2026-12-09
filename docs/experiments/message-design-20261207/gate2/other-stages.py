"""Render ShipLoop packets for every stage a synthetic walk reaches, plus every stage's result-contract block, and
digest each text (scratch evidence; writes nothing into the tree it reads).

Usage: python3 -B other-stages.py <tree> <out file>

Walks (pure navigator, no repository, "/simulation-only/..." paths): for each delegation x planning-review mode x
improve_skill in ("", "improve"), a new run answered with synthetic done results (the plan with one work item W1 and a
16-row concern map of "no" rows), rendering the packet of every action before answering it and the packet of every
active Improve; a walk ends at 400 actions, at the stage "done", or at the first answer the navigator refuses (recorded).
Direct: shiploop_navigator._result_contract_lines for every stage of shiploop_stage_spec.STAGES on the start state and
on the step-plan state, and _allowed_outcome_lines for every stage.  uuid.uuid4 is replaced by a counter and the working
directory is "/", so the run and action IDs and the Improve skill's path are the same on both trees, and the tree's
absolute path is shown as <tree>.  Each plan text is digested a second time without the two
`concerns` lines (name suffix |without-the-two-lines).  Writes <out file> (one line per text: <sha256> <stage> <name>)
and <out file>.stops (where each walk ended).
"""
import hashlib
import sys
from pathlib import Path

WT = Path(sys.argv[1]).resolve()
OUT = str(Path(sys.argv[2]).resolve())
sys.path.insert(0, str(WT / "skills/shiploop/scripts"))
sys.dont_write_bytecode = True
import itertools
import os
import uuid

# Run and action IDs come from uuid4; a counter makes every render the same on both trees.
_ids = itertools.count(1)
uuid.uuid4 = lambda: uuid.UUID(int=next(_ids))
# improve_skill "improve" is made absolute against the working directory (shiploop_navigator.new_state) and printed in
# the Improve packets: a first version run from two directories differed in 93 texts of 438 on one tree.
os.chdir("/")
import shiploop_concerns as concerns
import shiploop_navigator as navigator
import shiploop_stage_spec as stage_spec

RUN = Path("/simulation-only/run")
ROWS = [{"id": name, "applies": "no", "reason": "not touched"} for name in concerns.CONCERN_IDS]
rows = []
stops = []
CONCERN_LINES = ("`concerns`: a `messaging` row that applies", "`concerns`: an `observability` row that applies")


def add(stage, name, text):
    # Packets print the scripts' absolute path (the callback command): the tree's own path is shown as a fixed mark.
    text = text.replace(str(WT), "<tree>")
    rows.append((hashlib.sha256(text.encode()).hexdigest(), stage, name))
    if stage == "plan":
        # The plan text again without the two `concerns` lines: equal on both trees when nothing else moved.
        rest = "\n".join(line for line in text.split("\n") if not line.startswith(CONCERN_LINES))
        rows.append((hashlib.sha256(rest.encode()).hexdigest(), stage, name + "|without-the-two-lines"))


step_plan_state = None
for delegation in navigator.DELEGATIONS if hasattr(navigator, "DELEGATIONS") else (navigator.DEFAULT_DELEGATION,):
    for review in stage_spec.PLANNING_REVIEW_MODES:
        for improve in ("", "improve"):
            key = f"{delegation}|{review}|{improve or '-'}"
            state = navigator.new_state("/simulation-only/repo", "Other-stages fixture.", improve_skill=improve,
                                        delegation=delegation, planning_review=review)
            for n in range(400):
                if navigator.current_stage(state) == "done":
                    stops.append(f"{key}: complete after {n} actions")
                    break
                stage = navigator.current_stage(state)
                action = navigator.current_action(state)["id"]
                add(stage, f"walk|{key}|{n}|packet", navigator.render(None, RUN, state))
                if stage == "step-plan" and step_plan_state is None:
                    step_plan_state = state
                result = {"outcome": "done", "summary": "Synthetic.", "headline": "Synthetic.",
                          "evidence_refs": ["synthetic://e"]}
                if stage == "plan":
                    result.update(work_items=[{"id": "W1", "title": "One"}], concerns={"W1": ROWS})
                try:
                    state = navigator.apply(state, action, result)
                    if state["active_improve"] is not None:
                        add(stage, f"walk|{key}|{n}|improve", navigator.render(None, RUN, state))
                        state = navigator.finish_improve(state, action, {"summary": "Synthetic review.",
                                                                         "review_refs": ["synthetic://r"],
                                                                         "check_refs": ["synthetic://c"]})
                except Exception as exc:  # noqa: BLE001 -- the walk ends, recorded, where a synthetic answer is not enough
                    stops.append(f"{key}: stopped at {stage} after {n} actions: {type(exc).__name__}: "
                                 + str(exc).splitlines()[0][:160])
                    break
            else:
                stops.append(f"{key}: 400 actions")

start = navigator.new_state("/simulation-only/repo", "Other-stages fixture.", improve_skill="")
for label, state in (("start", start), ("step-plan", step_plan_state)):
    if state is None:
        continue
    for stage in stage_spec.STAGES:
        try:
            text = "\n".join(navigator._result_contract_lines(RUN, state, stage, "nav-fixed", "W1"))
        except Exception as exc:  # noqa: BLE001 -- recorded as the text digested
            text = "EXCEPTION " + type(exc).__name__ + ": " + str(exc)
        add(stage, f"direct|_result_contract_lines|{label}", text)
for stage in stage_spec.STAGES:
    add(stage, "direct|_allowed_outcome_lines", "\n".join(navigator._allowed_outcome_lines(start, stage)))

Path(OUT).write_text("".join(f"{h} {s} {n}\n" for h, s, n in rows), encoding="utf-8")
Path(OUT + ".stops").write_text("\n".join(stops) + "\n", encoding="utf-8")
print(len(rows), "texts;", len(stops), "walks")
