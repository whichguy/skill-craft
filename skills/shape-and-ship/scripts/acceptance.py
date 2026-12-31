"""Check a projection of an existing plan. No writes or external calls."""
import json
import re
import sys
from collections import Counter

KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
BINDING = "task source actor outcome revision target".split()
STATES = {"pass", "fail", "blocked", "pending", "skipped", "unknown"}


def require(ok):
    if not ok:
        raise ValueError()


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def fields(row, names):
    require(type(row) is dict and set(row) == set(names))
    for value in row.values():
        require(type(value) is str and KEY.fullmatch(value))


def reconcile(manifest, ledger):
    """Compare independent current obligations to ordered attempt history."""
    require(type(manifest) is dict and manifest and type(ledger) is list)
    for case, expected in manifest.items():
        require(KEY.fullmatch(case))
        fields(expected, BINDING + ["state"])
        require(expected["state"] in {"required", "held", "excluded"})
    require(len({row["task"] for row in manifest.values()}) == 1)
    latest = {}
    attempts = {}
    for index, event in enumerate(ledger, 1):
        require(type(event) is dict and type(event.get("seq")) is int and event["seq"] == index)
        row = {k: v for k, v in event.items() if k != "seq"}
        fields(row, BINDING + ["case", "attempt", "status", "proof"])
        case = row["case"]
        require(case in manifest and row["status"] in STATES)
        require(row["task"] == manifest[case]["task"])
        identity = (case, row["attempt"])
        if identity not in attempts:
            attempts[identity] = row
            latest[case] = identity
        elif attempts[identity] != row:
            attempts[identity] = None
    results = {}
    for case, expected in manifest.items():
        if expected["state"] != "required":
            results[case] = expected["state"]
        elif case not in latest:
            results[case] = "missing"
        else:
            observed = attempts[latest[case]]
            if observed is None:
                results[case] = "conflict"
            elif any(observed[k] != expected[k] for k in BINDING):
                results[case] = "stale"
            else:
                results[case] = observed["status"]
    counts = Counter(results.values())
    gaps = {k: v for k, v in results.items() if v not in {"pass", "excluded"}}
    return {"consistent": bool(counts["pass"]) and not gaps,
            "counts": dict(counts), "gaps": gaps}


def summarize(journeys, expected, gaps):
    """Group current cases without weakening the case-level verdict."""
    require(type(journeys) is dict and journeys.keys() == expected.keys())
    groups = {}
    for case, name in journeys.items():
        require(type(name) is str and KEY.fullmatch(name))
        states = groups.setdefault(name, set())
        if expected[case]["state"] != "excluded":
            states.add(gaps.get(case, "pass"))
    by_id = {}
    for name, states in groups.items():
        if not states:
            status = "excluded"
        elif states == {"pass"}:
            status = "all_passed"
        elif "pass" in states:
            status = "partial"
        elif states == {"missing"}:
            status = "missing"
        else:
            status = "unresolved"
        by_id[name] = status
    return {"counts": dict(Counter(by_id.values())), "by_id": by_id}


def main():
    try:
        raw = sys.stdin.buffer.read(4_194_305)
        require(len(raw) <= 4_194_304)
        packet = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        require(type(packet) is dict and set(packet) - {"journeys"} == {"expected", "events", "length"})
        require(type(packet["length"]) is int and packet["length"] == len(packet["events"]))
        result = reconcile(packet["expected"], packet["events"])
        if "journeys" in packet:
            result["journeys"] = summarize(packet["journeys"], packet["expected"], result["gaps"])
    except (ValueError, TypeError, RecursionError):
        print('{"consistent":false,"error":"invalid projection"}')
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["consistent"] else 1


if __name__ == "__main__":
    sys.exit(main())
