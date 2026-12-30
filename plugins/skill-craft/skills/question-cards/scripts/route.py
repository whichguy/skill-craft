"""Select the first owner interface before rendering a new Codex round."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def dispatch(payload, present, *, answered=False, text=False, unavailable=False):
    """Return the first handoff. Never retry a possibly delivered question."""
    if answered:
        return "Already answered. Continue without asking."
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

    print(dispatch(json.load(sys.stdin), present, answered=args.answered,
                   text=args.text, unavailable=args.unavailable))


if __name__ == "__main__":
    main()
