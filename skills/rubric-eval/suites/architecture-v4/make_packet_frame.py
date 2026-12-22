#!/usr/bin/env python3
"""Regenerate frames/review-packet.txt from ShipLoop's source: the plan-stage Improve review as a real run sees it.

It takes a synthetic run to the plan stage's Improve review with the bundled Improve card bound, reads the guide
locators from the handoff ShipLoop writes for that review (rewritten to the references/ folder the call's workspace
holds), and places the arm after them in place of the review focus, followed by the plan-stage Improve prompt,
included verbatim; a real review gets most of that prompt through Improve's shiploop-review-inputs.md. Run it after ShipLoop's plan-stage review changes; review-packet.source records a hash of what the
frame took from ShipLoop, so it changes only when that text does. It writes nothing when the handoff names no guide
or names one that does not exist.

usage: make_packet_frame.py [SHIPLOOP_SCRIPTS_DIR]
"""
import hashlib
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[3] / "skills" / "shiploop" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shiploop_improve_flow as improve_flow  # noqa: E402
import shiploop_navigator as nav  # noqa: E402
import shiploop_prompts as guidance  # noqa: E402
import shiploop_standalone_improve as standalone  # noqa: E402


def plan_review_state(repo: Path) -> dict:
    """A synthetic run's state at the plan stage's Improve review, with the bundled Improve card bound."""
    # planning_review is pinned: without the stage reviews there is no plan review to render.
    state = nav.new_state(str(repo), "Synthetic request.", planning_review="stage")
    while not (nav.current_stage(state) == "plan" and state.get("active_improve")):
        act = nav.current_action(state)
        if state.get("active_improve"):
            state = nav.finish_improve(state, act["id"], {"summary": "Synthetic review", "lessons": "none"})
            continue
        extra = {"work_items": [{"id": "W1", "title": "Synthetic", "context": "x"}]} if nav.current_stage(state) == "plan" else {}
        state = nav.apply(state, act["id"], {"outcome": "done", "summary": "Synthetic", **extra})
    child = state["active_improve"]
    skill = standalone.resolve_skill(str(guidance.installed_improve_card()))
    return {**state, "active_improve": standalone.binding(state, child["action_id"], child["stage"], child["seed_result"],
                                                          skill, improve_action=child["improve_action"])}


with tempfile.TemporaryDirectory(prefix="packet-frame-") as folder:
    run = Path(folder) / "run"; run.mkdir()
    state = plan_review_state(Path(folder))
    handoff = improve_flow.improve_handoff_text(None, run, state)
locators = [f"{label}: references/{path}" for label, path in re.findall(r"^([A-Z][^:\n]{2,80}):[ ]+GUIDES/(\S+)$", handoff, re.M)]
if not locators:
    sys.exit("make_packet_frame: the plan-stage Improve handoff names no GUIDES/ locator; nothing written")
missing = [line for line in locators if not (SCRIPTS.parent / line.split(": ", 1)[1].split("#", 1)[0]).is_file()]
if missing:
    sys.exit("make_packet_frame: no such guide, nothing written: " + "; ".join(missing))
improve = guidance.improve_prompt("plan", delegation=nav.delegation(state)).strip()
source = hashlib.sha256("\n".join([*locators, improve]).encode()).hexdigest()[:12]
frame = f"""You are the Improve review of a ShipLoop plan-stage result, inside a ShipLoop run. The packet guidance below is what a real review receives. Run mechanics it mentions (binding an Improve skill, receipts, callbacks, commits, child workspaces, Backchain calls) do not apply in this exercise: apply its review guidance to the plan and return the revised plan.
Your working directory holds the ShipLoop references under references/, which the locators below point to; read what the guidance calls for with your file tools. There is no project to open and no command to run. Answer in this reply.

Packet reference locators:
{chr(10).join(locators)}

{{arm}}
{improve}

Request: {{request}}

Environment: {{environment}}

Plan under review:
<<<
{{plan}}
>>>

Return two sections: "## Findings" (each finding and its fix, or "None"), then "## Revised plan" with the complete revised architecture decision and work items.
"""
(HERE / "frames" / "review-packet.txt").write_text(frame)
(HERE / "frames" / "review-packet.source").write_text(f"shiploop plan-stage Improve packet {source}; {len(locators)} locators; improve prompt {len(improve.split())} words\n")
print(f"review-packet: {len(frame.split())} words, {len(locators)} locators, source {source}")
