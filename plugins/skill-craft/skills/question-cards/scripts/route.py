"""Select the first owner interface before rendering a new Codex round."""
import argparse
import hashlib
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import uuid

from render import CURRENT_SCHEMA_VERSION, has_visual, strings, validate_fact, validate_payload


DECISION_FIELDS = {"id", "plan", "revision", "scope", "actor", "target", "effects", "authority", "state", "question", "comparison"}


def reconcile_decisions(payload, *, answered=False):
    """Filter the current round using per-row records from its existing plan/ledger."""
    if not isinstance(payload, dict) or "decisions" not in payload:
        return payload, None
    if answered:
        raise ValueError("Use per-question decision states, not --answered, with a decisions list")
    if set(payload) != {"decisions", "round"} or not isinstance(payload["decisions"], list):
        raise ValueError("Supply exactly one decisions list and one round")
    round_data, records = payload["round"], payload["decisions"]
    if not isinstance(round_data, dict):
        raise ValueError("Supply a current round object")
    if any(key in round_data for key in ("confirmed", "unanswered", "agentDecisions", "assumptions", "corrections")):
        raise ValueError("Reconcile saved answer arrays against the source round before filtering rows")
    if set(round_data) - {"schemaVersion", "brief", "showComparison"} or not records:
        raise ValueError("Supply round settings only and one self-contained decision per question")
    if round_data.get("schemaVersion", CURRENT_SCHEMA_VERSION) != CURRENT_SCHEMA_VERSION:
        raise ValueError("Use the current schema for new rounds")
    if any(not isinstance(item, dict) or set(item) != DECISION_FIELDS
           or not strings([v for k, v in item.items() if k not in ("question", "comparison")])
           or item["state"] not in ("new", "pending", "confirmed", "superseded", "uncertain")
           for item in records):
        raise ValueError("Bind each question and comparison to its id, plan, revision, scope, actor, target, effects, authority and state")
    if len({item["id"].strip() for item in records}) != len(records):
        raise ValueError("Decision IDs must be unique within a round")
    selected = [item for item in records if item["state"] == "new"]
    if not selected:
        return None, "No new decision needs an interface. Continue independent work; check pending or uncertain responses before resuming them."
    filtered = dict(round_data, questions=[item["question"] for item in selected],
                    comparisons=[item["comparison"] for item in selected])
    if isinstance(filtered.get("brief"), dict) and filtered["brief"].get("autoSubmit", False):
        raise ValueError("Decision records require a manual-submit round; set brief.autoSubmit to false")
    return filtered, None


def dispatch(payload, present, *, answered=False, state=None, text=False, unavailable=False):
    """Return the first handoff. Never retry a possibly delivered question."""
    if answered and state is not None:
        raise ValueError("Use either --answered or one --state value, not both")
    if state not in (None, "unresolved", "new", "pending", "confirmed", "superseded", "uncertain"):
        raise ValueError("Use new, pending, confirmed, superseded or uncertain state")
    if isinstance(payload, dict) and "decisions" in payload and state is not None:
        raise ValueError("Use per-question decision states, not --state, with a decisions list")
    payload, handoff = reconcile_decisions(payload, answered=answered)
    if handoff:
        return handoff
    if ((answered or state not in (None, "unresolved", "new")) and isinstance(payload, dict)
            and isinstance(payload.get("questions"), list) and len(payload["questions"]) > 1):
        raise ValueError("Use per-question decision states for a mixed round")
    if answered or state == "confirmed":
        return "Already answered. Continue without asking."
    if state in ("pending", "superseded", "uncertain"):
        return "Do not present this prior decision again. Check its matching response or superseding record before resuming it."
    # The skill judges authority. Invalid authoring never becomes an owner fallback.
    if not isinstance(payload, dict):
        raise ValueError("Supply a current round object")
    if "resolution" in payload:
        kind = payload["resolution"]
        if (set(payload) != {"resolution", "basis"} or not strings([payload["basis"]])
                or kind not in ("settled", "delegated", "action")):
            raise ValueError("Supply one resolution and its basis")
        if kind == "action":
            return "Give a direct action notice. Continue independent work. No question or approval implied."
        return "Continue without asking. Retain the basis in the existing record."
    if "shortAnswer" in payload:
        validate_fact(payload)
    else:
        if payload.get("schemaVersion", CURRENT_SCHEMA_VERSION) != CURRENT_SCHEMA_VERSION:
            raise ValueError("Use the current schema for new rounds")
        _, rows, _, _ = validate_payload(payload, default_schema_version=CURRENT_SCHEMA_VERSION)
        if (text or unavailable) and all(row[3]["handling"] != "ask" for row in rows):
            return "Show the editable assumptions in text. Continue without requesting a reply."
    if (text or unavailable) and has_visual(payload.get("questions")):
        return ("Use text as requested. Clarify any missing visual context without implying consent." if text else
                "Disclose that inline cards are unavailable. Show the current frames before asking or hold this decision.")
    if text:
        return "Use chat as requested."
    if unavailable:
        return "Disclose that inline cards are unavailable before using the fallback."
    try:
        return present(payload)
    except OSError:
        if has_visual(payload.get("questions")):
            return "Disclose the failed render. Hold the visual decision until its current frames can be shown."
        return "Disclose that inline rendering failed before using the fallback."


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field in live round")
    return result


def live_packet(payload, records, *, shown=None):
    """Prepare one native call. Only the coordinator can check the Goal and send."""
    packet = {"roundId": "qc-" + uuid.uuid4().hex, "bindings": []}
    questions = []
    visual_round = False

    def ask(title, index, options=None):
        binding = {"sourceIndex": index, "questionIndex": len(questions)}
        if records:
            item = records[index]
            binding.update({k: item[k] for k in sorted(DECISION_FIELDS - {"question", "comparison"})})
            title += " · " + " · ".join(f"{key}={item[key]}" for key in
                                      ("id", "revision", "scope", "actor", "target", "effects", "authority"))
        packet["bindings"].append(binding)
        question = {"title": f"{len(questions)+1}. {title}"}
        if options:
            question["options"] = options
        questions.append(question)

    if "shortAnswer" in payload:
        ask(f'{payload["shortAnswer"]} Checked {payload["evidence"]} Impact {payload["impact"]}', 0)
    else:
        if set(payload) - {"brief", "schemaVersion", "questions", "comparisons", "showComparison"}:
            raise ValueError("Use only fresh live rows without saved answers")
        if payload["brief"].get("autoSubmit"):
            raise ValueError("Live replies require manual submission")
        packet["context"] = deepcopy(payload)
        indexes = ([i for i, item in enumerate(records) if item["state"] == "new"]
                   if records else range(len(payload.get("questions", []))))
        for i, index in enumerate(indexes):
            topic, title, options, meta = payload["questions"][i]
            if meta["handling"] == "ask":
                labels = [f"{letter}. {o[0]} — {o[4]}" for letter, o in zip("ABCD", options)]
                ask(title, index, labels)
                if "visual" in meta:
                    visual = packet["context"]["questions"][i][3]["visual"]
                    # Only approved local frames belong in commentary, never the native
                    # input schema or the model's JSON context.
                    for frame in visual["frames"]:
                        del frame["src"]
                    packet["bindings"][-1]["visual"] = visual
                    visual_round = True
    if visual_round:
        body = json.dumps([packet["context"], packet["bindings"]], sort_keys=True)
        fingerprint = hashlib.sha256(body.encode()).hexdigest()
        packet["visualFingerprint"] = fingerprint
        if shown is None:
            packet["hold"] = "Show and verify these exact frames before preparing input with --shown."
            return json.dumps(packet, ensure_ascii=False)
        if shown != fingerprint:
            raise ValueError("Visual evidence or decision changed. Reconcile before asking.")
    elif shown is not None:
        raise ValueError("No current visual evidence matches --shown")
    if questions:
        packet["request_user_input_async"] = {"questions": questions}
    return json.dumps(packet, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", choices=("", "question-cards", "skill-craft:question-cards"), default="")
    parser.add_argument("--live-goal", action="store_true", help="Prepare native inline input for an active Codex Goal")
    parser.add_argument("--shown", help="Live Goal only: fingerprint of visuals already presented and checked")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--state", action="append", choices=("unresolved", "new", "pending", "confirmed", "superseded", "uncertain"),
                        help="Current state of this exact question in the existing plan or ledger")
    for flag in ("answered", "text", "unavailable"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()

    if args.shown is not None and not args.live_goal:
        parser.error("--shown requires --live-goal")
    if args.state and len(args.state) > 1:
        parser.error("Supply --state only once")

    if not args.live_goal and args.output is None:
        parser.error("Supply an output path for Visualize")

    def present(payload):
        if args.live_goal:
            return live_packet(payload, source.get("decisions"), shown=args.shown)
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("render.py")), "--strict",
             "--skill", args.skill, str(args.output)],
            input=json.dumps(payload), text=True, stdout=subprocess.PIPE,
        )
        if result.returncode:
            raise OSError("No card produced")
        return result.stdout.strip()

    try:
        source = json.load(sys.stdin, object_pairs_hook=unique_fields)
        print(dispatch(source, present, answered=args.answered, state=args.state[0] if args.state else None,
                       text=args.text, unavailable=args.unavailable and not args.live_goal))
    except ValueError as exc:
        parser.error(f"Repair the assessment before asking. {exc}")



if __name__ == "__main__":
    main()
