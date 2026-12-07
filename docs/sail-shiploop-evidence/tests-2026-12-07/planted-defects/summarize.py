"""Summarize runs.jsonl into the cell table and counts (markdown on stdout)."""

import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from plants import BUILDS, CONTROL_DEFECTS, DEFECTS, PAGE_DEFECTS, SUPPLEMENTARY_NA

BUILD_ORDER = list(BUILDS)
DEFECT_ORDER = [f"P{n}" for n in range(1, 11)]


def load(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def error_from_log(run):
    """First assertion/error message after the first 'not ok' in a TAP log (YAML block scalars resolved)."""
    if run.get("first_error") and run["first_error"] not in ("|-", "|", ">-"):
        return run["first_error"]
    try:
        with open(run["log"], encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    seen_fail = False
    for i, line in enumerate(lines):
        if "not ok " in line:
            seen_fail = True
        if seen_fail and line.strip().startswith("error:"):
            value = line.strip()[len("error:"):].strip()
            if value in ("|-", "|", ">-") and i + 1 < len(lines):
                value = lines[i + 1].strip()
            return value[:240]
    return None


def script_status(runs):
    runs = sorted(runs, key=lambda r: r["attempt"])
    first = runs[0]
    ok1 = first["exit"] == 0 and (first["tests"] or 0) > 0
    if ok1:
        return "pass", first
    if len(runs) < 2:
        return "fail?", first
    second = runs[1]
    ok2 = second["exit"] == 0 and (second["tests"] or 0) > 0
    return ("unstable", first) if ok2 else ("fail", first)


def cells(runs):
    grouped = defaultdict(list)
    for r in runs:
        if r["phase"] != "plant":
            continue
        grouped[(r["build"], r["defect"], r["measure"], r["script"])].append(r)
    by_cell = defaultdict(list)
    for (build, defect, measure, script), rs in grouped.items():
        status, first = script_status(rs)
        by_cell[(build, defect, measure)].append((script, status, first, rs))
    out = {}
    for key, entries in by_cell.items():
        fails = [e for e in entries if e[1] == "fail"]
        unstable = [e for e in entries if e[1] == "unstable"]
        if fails:
            script, _status, first, _rs = fails[0]
            name = first.get("first_failing_subtest") or first.get("first_failing_test")
            top = first.get("first_failing_test")
            out[key] = {"result": "caught", "script": script, "test": name, "top": top,
                        "error": error_from_log(first),
                        "seconds": sum(e[2]["seconds"] for e in entries), "entries": entries}
        elif unstable:
            out[key] = {"result": "unstable", "script": unstable[0][0], "entries": entries,
                        "seconds": sum(e[2]["seconds"] for e in entries)}
        else:
            out[key] = {"result": "missed", "entries": entries,
                        "seconds": sum(e[2]["seconds"] for e in entries)}
    return out


def main():
    runs = load(os.path.join(HERE, "runs.jsonl"))
    table = cells(runs)
    lines = []
    foot = []
    lines.append("| Defect | " + " | ".join(f"{b} default | {b} scripts" for b in BUILD_ORDER) + " |")
    lines.append("|---" * (1 + 2 * len(BUILD_ORDER)) + "|")
    for d in DEFECT_ORDER:
        row = [f"{d}"]
        for b in BUILD_ORDER:
            for m in ("default", "scripts"):
                c = table.get((b, d, m))
                if c is None:
                    row.append("not run")
                    continue
                label = c["result"]
                if c["result"] == "caught":
                    foot.append((b, d, m, c))
                    label = f"caught [{len(foot)}]"
                if (b, d) in SUPPLEMENTARY_NA:
                    label = f"n/a ({label})"
                row.append(label)
        lines.append("| " + " | ".join(row) + " |")
    print("\n".join(lines))
    print("\nFailing tests (first failing test of the first failing script; both attempts failed):\n")
    for i, (b, d, m, c) in enumerate(foot, 1):
        top = c["top"]
        test = c["test"]
        extra = f" (inside `{top}`)" if top and top != test else ""
        err = f" — error: `{c['error']}`" if c.get("error") else ""
        print(f"{i}. {b} {d} {m}: `{c['script']}` → `{test}`{extra}{err}")

    print("\n## Counts\n")
    for group_name, group in (("Controls P1-P4", CONTROL_DEFECTS), ("Page P5-P10", PAGE_DEFECTS)):
        for m in ("default", "scripts"):
            applicable = [(b, d) for b in BUILD_ORDER for d in DEFECT_ORDER
                          if d in group and (b, d) not in SUPPLEMENTARY_NA and (b, d, m) in table]
            caught = [k for k in applicable if table[(k[0], k[1], m)]["result"] == "caught"]
            unstable = [k for k in applicable if table[(k[0], k[1], m)]["result"] == "unstable"]
            print(f"- {group_name}, {m}: caught {len(caught)} of {len(applicable)} applicable cells"
                  f" ({100 * len(caught) / max(1, len(applicable)):.0f}%); unstable {len(unstable)}")
        applicable = [(b, d) for b in BUILD_ORDER for d in DEFECT_ORDER
                      if d in group and (b, d) not in SUPPLEMENTARY_NA and (b, d, "default") in table]
        either = [k for k in applicable if any(table[(k[0], k[1], m)]["result"] == "caught"
                                               for m in ("default", "scripts"))]
        print(f"- {group_name}, either measure: caught {len(either)} of {len(applicable)}")
    print("\nPer defect across builds (applicable builds only):\n")
    print("| Defect | what | default caught | scripts caught | either |")
    print("|---|---|---|---|---|")
    for d in DEFECT_ORDER:
        bs = [b for b in BUILD_ORDER if (b, d) not in SUPPLEMENTARY_NA and (b, d, "default") in table]
        dc = sum(table[(b, d, "default")]["result"] == "caught" for b in bs)
        sc = sum(table[(b, d, "scripts")]["result"] == "caught" for b in bs)
        ei = sum(any(table[(b, d, m)]["result"] == "caught" for m in ("default", "scripts")) for b in bs)
        print(f"| {d} | {DEFECTS[d]} | {dc}/{len(bs)} | {sc}/{len(bs)} | {ei}/{len(bs)} |")
    print("\nSeconds per cell (sum of all runs in the cell, reruns included):\n")
    print("| Defect | " + " | ".join(f"{b} d | {b} s" for b in BUILD_ORDER) + " |")
    print("|---" * (1 + 2 * len(BUILD_ORDER)) + "|")
    for d in DEFECT_ORDER:
        row = [d]
        for b in BUILD_ORDER:
            for m in ("default", "scripts"):
                c = table.get((b, d, m))
                row.append("-" if c is None else f"{sum(r['seconds'] for e in c['entries'] for r in e[3]):.1f}")
        print("| " + " | ".join(row) + " |")
    print("\nPer-script results inside the scripts cells (A-b3 has two scripts):\n")
    for (b, d, m), c in sorted(table.items(), key=lambda kv: (BUILD_ORDER.index(kv[0][0]),
                                                              DEFECT_ORDER.index(kv[0][1]), kv[0][2])):
        if b == "A-b3" and m == "scripts":
            parts = ", ".join(f"{e[0].split()[-1]}={e[1]}" for e in c["entries"])
            print(f"- A-b3 {d}: {parts}")


if __name__ == "__main__":
    main()
