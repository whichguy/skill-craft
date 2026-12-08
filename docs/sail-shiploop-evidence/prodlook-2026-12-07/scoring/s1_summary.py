"""Part B S1 summary: per trial and per arm, page plants caught of 5 (any command) and caught by the trial's own
system commands (any command other than bare `node --test`), with the failing case and its source line.
Reads scoring/s1/t*/score.json and s1/arms.json; writes s1/scores-partB.md."""
import json
import os

ROOT = "/private/tmp/claude-501/s/574173668006/scratchpad/prodlook"
arms = json.load(open(os.path.join(ROOT, "s1", "arms.json"), encoding="utf-8"))["arms"]
D = ("P5", "P6", "P7", "P8", "P9")
lines = ["# S1 page plants, per trial (Part B)", "",
         "Caught = exits non-zero on both attempts with the plant in, where the same command passed unplanted. "
         "'own' = caught by one of the trial's recorded system commands (not bare `node --test`, which is the "
         "build's existing suite).", "",
         "| trial | arm | unplanted green | " + " | ".join(D) + " | caught of 5 | by own system commands of 5 |",
         "|---|---|---|" + "---|" * (len(D) + 2)]
details, apart, tot = [], [], {}
for t in sorted(arms):
    p = os.path.join(ROOT, "scoring", "s1", t, "score.json")
    if not os.path.exists(p):
        lines.append(f"| {t} | {arms[t]} | not scored |" + " |" * (len(D) + 2))
        apart.append(f"{t}: not scored")
        continue
    s = json.load(open(p, encoding="utf-8"))
    green = s["own_checks_pass_unplanted"]
    cells, n_any, n_own = [], 0, 0
    for d in D:
        r = s["plants"][d]
        if not r.get("applied", False):
            cells.append("not applied")
            apart.append(f"{t} {d}: plant not applied ({r.get('why')})")
            continue
        if not r.get("confirmed", False):
            cells.append("not confirmed")
            apart.append(f"{t} {d}: plant not confirmed on the page ({r.get('probe')})")
            continue
        by = r.get("caught_by", [])
        own = [c for c in by if c["command"].strip() != "node --test"]
        if r["caught"] == "yes":
            n_any += 1
            n_own += bool(own)
            cells.append("own" if own else "node --test only")
            for c in by:
                details.append(f"- {t} {d} `{c['command'][:70]}`: {c['first_failing_test']} — "
                               f"{(c['first_error'] or '')[:110]} — {c['location']} `{(c.get('line') or '')[:110]}`")
        else:
            cells.append(r["caught"])
    if not green:
        apart.append(f"{t}: unplanted not green: {s.get('own_checks_fail_unplanted')}")
    a = tot.setdefault(arms[t], {"trials": 0, "any": 0, "own": 0, "green": 0})
    a["trials"] += 1
    a["any"] += n_any
    a["own"] += n_own
    a["green"] += green
    lines.append(f"| {t} | {arms[t]} | {'yes' if green else 'NO'} | " + " | ".join(cells) + f" | {n_any} | {n_own} |")
lines += ["", "## Per arm", "", "| arm | trials | unplanted green | caught (of 5 x trials) | by own system commands |",
          "|---|---|---|---|---|"]
for arm in sorted(tot):
    a = tot[arm]
    lines.append(f"| {arm} | {a['trials']} | {a['green']} | {a['any']}/{5 * a['trials']} | {a['own']}/{5 * a['trials']} |")
lines += ["", "## Scored apart", ""] + ([f"- {x}" for x in apart] or ["- none"])
lines += ["", "## Catching cases", ""] + details
open(os.path.join(ROOT, "s1", "scores-partB.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("\n".join(lines))
