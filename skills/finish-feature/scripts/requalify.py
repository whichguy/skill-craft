#!/usr/bin/env python3
"""Advisory only. Summarize one reviewed scenario from stdin without touching its evidence."""
import json
import sys

INPUTS = {"dependencies", "build", "assertions", "settings", "authority",
          "data", "environment", "timing", "policy"}
FIELDS = {"scenario", "prior", "candidate", "proof", "inputs", "gates"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def advise(row):
    if not isinstance(row, dict) or not FIELDS <= row.keys() <= FIELDS | {"focus"}:
        raise ValueError("expected scenario, prior, candidate, proof, inputs, gates and optional focus")
    if not all(text(row[k]) for k in ("scenario", "prior", "candidate", "proof")):
        raise ValueError("identify both snapshots, scenario and prior proof")
    gates = row["gates"]
    if not isinstance(gates, list) or not all(map(text, gates)):
        raise ValueError("list current required gates explicitly")
    inputs = row["inputs"]
    if not isinstance(inputs, dict) or inputs.keys() - INPUTS:
        raise ValueError("invalid input names")
    invalid, possible = [], []
    for key in sorted(INPUTS):
        item = inputs.get(key)
        if not isinstance(item, list) or len(item) != 2 or not text(item[1]):
            invalid.append(key)
        elif item[0] == "possible":
            possible.append(key)
        elif item[0] != "equivalent":
            invalid.append(key)

    focus = row.get("focus")
    if invalid or (possible and not text(focus)):
        advice = "invalidated"
        action = "rerun"
    elif possible:
        advice = "potentially affected"
        action = focus
    else:
        advice = "equivalent with evidence"
        action = "review supporting evidence"

    return dict(advisory=True, scenario=row["scenario"], prior=row["prior"],
                candidate=row["candidate"], proof=row["proof"], gates=gates,
                invalid=invalid, possible=possible, advice=advice, action=action)


if __name__ == "__main__":
    try:
        print(json.dumps(advise(json.load(sys.stdin, object_pairs_hook=unique))))
    except ValueError as error:
        sys.exit(f"No advice. Keep required checks and resolve invalid input. {error}")
