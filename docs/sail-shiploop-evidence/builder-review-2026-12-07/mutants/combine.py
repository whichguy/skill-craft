"""Write counts.json (measure 1) from ``count.py`` outputs and print the tables of measures 1 and 2.

Usage:
  python3 -I combine.py OUT_COUNTS_JSON MUTANTS_JSONL EXTRA_JSONL LABEL=COUNT_JSON [LABEL=COUNT_JSON ...]
"""

import json
import sys
from collections import Counter
from pathlib import Path

PLACES = ["server", "page-script-in-string", "page-script-own-file", "style", "markup", "check-script"]


def main(argv):
    if len(argv) < 4:
        print(__doc__)
        return 2
    out, mutants, extra = Path(argv[0]), Path(argv[1]), Path(argv[2])
    result = {"places": PLACES, "versions": {}}
    for spec in argv[3:]:
        label, path = spec.split("=", 1)
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        version = {"scripts": data["scripts"], "builds": {}}
        for build, info in data["builds"].items():
            files, total = {}, Counter()
            for rel, entry in info["files"].items():
                if "excluded" in entry:
                    files[rel] = {"excluded": entry["excluded"]}
                    continue
                tally = Counter(row["place"] for row in entry["mutants"])
                total.update(tally)
                files[rel] = {"role": entry["role"], "page_range": entry["regions"], "mutants": dict(tally),
                              "lines": [row["line"] for row in entry["mutants"]]}
            version["builds"][build] = {"total": {p: total.get(p, 0) for p in PLACES}, "files": files}
        result["versions"][label] = version
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print("measure 1 | " + " | ".join(PLACES))
    for label, version in result["versions"].items():
        for build, info in version["builds"].items():
            print(label, build, " ".join(str(info["total"][p]) for p in PLACES))
    rows = [json.loads(line) for line in mutants.read_text(encoding="utf-8").splitlines()]
    print("measure 2 | made | run | sampled | outcomes | killers")
    for head in (r for r in rows if r["kind"] == "unmodified"):
        mine = [r for r in rows if r["kind"] == "mutant" and r["build"] == head["build"]]
        outcomes = Counter(r["outcome"] for r in mine)
        killers = Counter((r["failing_test"] or "")[:40] for r in mine if r["outcome"] == "killed")
        print(head["build"], head["page_mutants"], head["run"], head["sampled"], dict(outcomes), dict(killers))
    if extra.is_file():
        rows = [json.loads(line) for line in extra.read_text(encoding="utf-8").splitlines()]
        both = Counter(r["outcome"] for r in rows if r["kind"] == "mutant")
        print("extra", rows[0]["build"], rows[0]["command"], dict(both))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
