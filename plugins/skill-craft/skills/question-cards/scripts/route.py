"""Select the first owner interface before rendering a new Codex round."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from render import CURRENT_SCHEMA_VERSION, strings, validate_fact, validate_payload


def dispatch(payload, present, *, answered=False, text=False, unavailable=False):
    """Return the first handoff. Never retry a possibly delivered question."""
    if answered:
        return "Already answered. Continue without asking."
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
    if text:
        return "Use chat as requested."
    if unavailable:
        return "Disclose that inline cards are unavailable before using the fallback."
    try:
        return present(payload)
    except OSError:
        return "Disclose that inline rendering failed before using the fallback."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", choices=("", "question-cards", "skill-craft:question-cards"), default="")
    parser.add_argument("output", type=Path)
    for flag in ("answered", "text", "unavailable"):
        parser.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()

    def present(payload):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("render.py")), "--strict",
             "--skill", args.skill, str(args.output)],
            input=json.dumps(payload), text=True, stdout=subprocess.PIPE,
        )
        if result.returncode:
            raise OSError("No card produced")
        return result.stdout.strip()

    try:
        print(dispatch(json.load(sys.stdin), present, answered=args.answered,
                       text=args.text, unavailable=args.unavailable))
    except ValueError as exc:
        parser.error(f"Repair the assessment before asking. {exc}")



if __name__ == "__main__":
    main()
