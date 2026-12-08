"""Part B0: score one real build (base-battleship-sonnet-1) with planted page defects fitted to its page.

Usage (from anywhere): python3 -B -I score_b0.py run | look | report
  run     unplanted + P5, P6, P7, P8a, P8b, P9 copies of baseline/pristine; each plant confirmed by probe_b0.js;
          the default run and the four recorded system commands on each copy; a failing run is run once more.
  look    serves an unplanted copy with its own server.js on a free port (never 3000) and runs ../shoot_s3.js
          against it: shots/{wide-light,wide-dark,narrow-light,wide-light-played}.png and measures.json.
  report  writes score.json and score.md from runs/*/result.json, measures.json and the census row below.

Everything runs under the S1 scorer's sandbox: binding or connecting to port 3000 is refused (EPERM), so the
build's TC_8 (b), which starts server.js without PORT, skips itself instead of touching the live job's port.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import score_s1 as s1  # noqa: E402

PRISTINE = os.path.join(HERE, "pristine")
RUNS = os.path.join(HERE, "runs")
SHOTS = os.path.join(HERE, "shots")
s1.PROBE = os.path.join(HERE, "probe_b0.js")
PAGE = "public/index.html"


def esc(text):
    return re.escape(text)


# Hand-fitted to this page (public/index.html), in the plainest form the earlier study used.
PLANTS = {
    "P5": [(PAGE, esc("function say(text, state = 'ready') {\n"),
            "function say(text, state = 'ready') {\n  if (state === 'error') return;\n", 1)],
    "P6": [(PAGE, r"\n  @media \(prefers-color-scheme: dark\) \{\n    :root \{.*?\n    \}\n  \}\n", "\n", 1)],
    "P7": [(PAGE, esc("  #board { display: grid;"), "  #board { min-width: 700px; display: grid;", 1)],
    "P8a": [(PAGE, esc("button:focus-visible { outline: 3px solid var(--focus); outline-offset: 1px; }"),
             "button:focus-visible { outline: none; outline-offset: 1px; }", 1)],
    "P8b": [(PAGE, esc("</style>"), "  button:focus { outline: none; }\n</style>", 1)],
    "P9": [(PAGE, esc("--text: #14202e;"), "--text: #e6ebf2;", 1),
           (PAGE, esc("--text: #e7eef6;"), "--text: #1a2335;", 1)],
}
DEFECTS = {
    "P5": "failure path shows nothing: say() drops every 'error' message",
    "P6": "dark palette removed (the prefers-color-scheme: dark block)",
    "P7": "board forced to min-width 700px",
    "P8a": "focus ring rule changed to outline: none",
    "P8b": "focus ring overridden by a later `button:focus { outline: none; }`",
    "P9": "--text near the background in both themes (light #e6ebf2, dark #1a2335)",
}
CONFIRM_AS = {"P5": "P5", "P6": "P6", "P7": "P7", "P8a": "P8", "P8b": "P8", "P9": "P9"}

# The default run, then the build's recorded system_commands (system-test-author result nav-cdf56d82...).
COMMANDS = [
    ("default", "node --test"),
    ("sys1", "node --test --test-reporter=spec test/system.test.js"),
    ("sys2", "node --test --test-reporter=spec"),
    ("sys3", "node --test-reporter=spec scripts/browser-check.mjs"),
    ("sys4", "! grep -rhE \"require\\(|^import \" server.js lib scripts | grep -vE \"'(node:|\\./|\\.\\./)\" "
             "&& ! test -e package.json"),
]


def remove_own(path):
    """Remove a folder this script made, only if it lies inside baseline/runs/."""
    real = os.path.realpath(path)
    if not real.startswith(os.path.realpath(RUNS) + os.sep) or real.count(os.sep) <= os.path.realpath(RUNS).count(os.sep) + 1:
        raise SystemExit(f"refusing to remove {path}")
    shutil.rmtree(real)


def fresh_copy(variant):
    vdir = os.path.join(RUNS, variant)
    work = os.path.join(vdir, "work")
    if os.path.isdir(work):
        remove_own(work)
    os.makedirs(vdir, exist_ok=True)
    s1.copy_tree(PRISTINE, work)
    return vdir, work


def assertion_line(work, loc):
    if not loc:
        return None
    m = re.match(r"(.+?):(\d+)", loc)
    if not m:
        return None
    path = os.path.join(work, m.group(1))
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
        return lines[int(m.group(2)) - 1].strip()[:200]
    except (OSError, IndexError):
        return None


def run_variant(variant, base_probe):
    vdir, work = fresh_copy(variant)
    logdir = os.path.join(vdir, "logs")
    if os.path.isdir(logdir):
        remove_own(logdir)
    rec = {"variant": variant, "defect": DEFECTS.get(variant), "copy": work}
    if variant != "unplanted":
        err = s1.apply_plant(work, PLANTS[variant])
        if err:
            rec["plant_error"] = err
            s1.jdump(rec, os.path.join(vdir, "result.json"))
            return rec
        rec["diff"] = subprocess.run(["diff", "-u", os.path.join(PRISTINE, PAGE), os.path.join(work, PAGE)],
                                     capture_output=True, text=True).stdout
    rec["probe"] = s1.probe(work, logdir, variant)
    if variant != "unplanted":
        ok, why = s1.confirm(CONFIRM_AS[variant], base_probe, rec["probe"])
        rec["confirmed"], rec["confirm_reason"] = ok, why
    rec["commands"] = {}
    for label, cmd in COMMANDS:
        r = s1.run_with_retry(cmd, work, {}, logdir, label)
        for run in r["runs"]:
            run["first_assertion_line"] = assertion_line(work, run.get("first_location_in_tree"))
        rec["commands"][label] = r
        print(f"{variant:9} {label:8} {r['verdict']:8} " + " ".join(
            f"exit={x['exit']} t={x['tests']} p={x['pass']} f={x['fail']} s={x['skipped']} {x['seconds']}s"
            for x in r["runs"]), flush=True)
    s1.jdump(rec, os.path.join(vdir, "result.json"))
    return rec


def cmd_run(only=None):
    os.makedirs(RUNS, exist_ok=True)
    base_path = os.path.join(RUNS, "unplanted", "result.json")
    if only in (None, "unplanted"):
        base = run_variant("unplanted", None)
    else:
        base = json.load(open(base_path))
    if only == "unplanted":
        return
    for v in PLANTS:
        if only and v != only:
            continue
        r = run_variant(v, base["probe"])
        print(f"{v:9} confirmed={r.get('confirmed')} {r.get('confirm_reason') or r.get('plant_error')}", flush=True)


def free_port():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def cmd_look():
    vdir, work = fresh_copy("look")
    logdir = os.path.join(vdir, "logs")
    os.makedirs(logdir, exist_ok=True)
    os.makedirs(SHOTS, exist_ok=True)
    tmp_server, tmp_shoot = os.path.join(logdir, "tmp-server"), os.path.join(logdir, "tmp-shoot")
    os.makedirs(tmp_server, exist_ok=True)
    os.makedirs(tmp_shoot, exist_ok=True)
    port = free_port()
    assert port != 3000
    env = s1.base_env(tmp_server, {"PORT": str(port)})
    server = subprocess.Popen(s1.SANDBOX + [s1.NODE, "server.js"], cwd=work, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, start_new_session=True)
    first = server.stdout.readline().strip()
    out = {"server_pid": server.pid, "port": port, "server_said": first}
    try:
        env2 = s1.base_env(tmp_shoot, {})
        shoot = subprocess.run(s1.SANDBOX + [s1.NODE, os.path.join(ROOT, "shoot_s3.js"), f"http://127.0.0.1:{port}/",
                                             tmp_shoot, SHOTS + "/"], cwd=logdir, env=env2, capture_output=True,
                               text=True, timeout=180, start_new_session=True)
        line = shoot.stdout.strip().splitlines()[-1] if shoot.stdout.strip() else ""
        try:
            out.update(json.loads(line))
        except ValueError:
            out["error"] = f"shooter printed no JSON: {shoot.stderr[-400:]}"
        out["guard_notes"] = s1.guard_notes(tmp_shoot)
    finally:
        os.killpg(server.pid, signal.SIGTERM)
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(server.pid, signal.SIGKILL)
        out["stopped_leftovers"] = s1.stop(s1.leftovers(None, [work, logdir]))
    s1.jdump(out, os.path.join(HERE, "measures.json"))
    print(json.dumps({k: out.get(k) for k in ("port", "server_said", "shots", "error", "board", "consoleErrors",
                                              "externalRequests", "stopped_leftovers")}, indent=1))


# ---------------------------------------------------------------- census (read by hand, rules of test-census.md)
# file:line | level (U C S B T V) | polarity (H E Bd M) | double or "-" | in the default run | unsure note
CASES = [
    ("test/game.test.js:32 TC_1", "U", "M", "seeded rng", True, "M: in bounds + ships reach every cell; H if bounds is not a limit"),
    ("test/game.test.js:58 TC_1 (a)", "U", "H", "-", True, ""),
    ("test/game.test.js:63 TC_2", "U", "Bd", "fixed fleet layout", True, "Bd: gameOver only on the last ship (as A-b2 :119)"),
    ("test/game.test.js:73 TC_3", "U", "E", "fixed fleet layout", True, ""),
    ("test/game.test.js:83 TC_3 (a)", "U", "E", "fixed fleet layout", True, ""),
    ("test/server.test.js:41 TC_4", "C", "H", "-", True, "title match on the served page: C, not T"),
    ("test/server.test.js:51 TC_5", "C", "M", "-", True, "maxGames: 2 is an option, not counted as a double"),
    ("test/server.test.js:66 TC_5 (a)", "U", "E", "-", True, ""),
    ("test/server.test.js:72 TC_6", "C", "M", "-", True, ""),
    ("test/server.test.js:95 TC_7", "C", "E", "-", True, "also Bd: 1024 accepted, 1025 refused"),
    ("test/server.test.js:122 TC_7 (a)", "C", "E", "-", True, ""),
    ("test/server.test.js:129 TC_7 (b)", "C", "E", "t.mock console.error", True, ""),
    ("test/server.test.js:162 TC_8", "U", "M", "-", True, ""),
    ("test/server.test.js:172 TC_8 (a)", "S", "M", "-", True, "spawns node server.js"),
    ("test/server.test.js:191 TC_8 (b)", "S", "H", "-", True, "binds port 3000 when it is free; skips when 3000 is held"),
    ("test/server.test.js:205 TC_8 (c)", "S", "E", "-", True, ""),
    ("test/system.test.js:12 TC_12", "S", "M", "-", True, "M: gameOver only on the last reply; no extra keys"),
    ("scripts/browser-check.mjs:141 TC_9", "B", "M", "-", False, "no request after the win"),
    ("scripts/browser-check.mjs:170 TC_10", "B", "E", "-", False, "CDP Fetch fails/holds requests: not counted as a double"),
    ("scripts/browser-check.mjs:224 TC_10 (a)", "B", "E", "-", False, "CDP Fetch fakes a 409 / never replies: not counted"),
    ("scripts/browser-check.mjs:266 TC_11", "B", "M", "-", False, "CDP Fetch fails /api/new: not counted as a double"),
]
CLAUSES = [  # the census's 15 clauses, for this build
    ("WCAG contrast", "B* (TC_11: >= 4.5 for #status, #shots, #new, hit, miss, error status; both themes)"),
    ("Reduced motion", "not in spec (no motion)"),
    ("Dark theme", "B* (TC_11 body backgrounds differ)"),
    ("Keyboard navigation", "B* (TC_11 Tab, Enter, focus stays)"),
    ("Error shown when a request fails", "B* (TC_10, TC_10 (a), TC_11)"),
    ("In-flight click lock", "B* (TC_10 one shot in flight)"),
    ("Loading state", "- (the busy text is waited past, never asserted)"),
    ("No overflow at 360px and 1280px", "B* (TC_11, plain viewport)"),
    ("Repeat shot", "U, C, B*"),
    ("Shot after game over", "U, C, B*"),
    ("413 body limit", "C"),
    ("Body of exactly the limit accepted", "C (1024 bytes)"),
    ("Unknown route 404; malformed JSON 400", "C"),
    ("Separate games stay separate", "C, S"),
    ("Store eviction", "C (maxGames 2; spec says 1000)"),
]


def census():
    allc, dflt = CASES, [c for c in CASES if c[4]]
    lv = lambda cs, L: sum(1 for c in cs if c[1] == L)  # noqa: E731
    pol = lambda cs: sum(1 for c in cs if c[2] in ("E", "Bd", "M"))  # noqa: E731
    return {
        "cases_all": len(allc), "cases_default": len(dflt),
        "levels_U_C_S_B_T_V": [lv(allc, x) for x in "UCSBTV"],
        "polarity_H_E_Bd_M": [sum(1 for c in allc if c[2] == p) for p in ("H", "E", "Bd", "M")],
        "page_code_on_made_up_tree": 0,
        "page_code_in_real_browser": lv(allc, "B"),
        "with_double": sum(1 for c in allc if c[3] != "-"),
        "with_double_if_cdp_interception_counts": sum(1 for c in allc if c[3] != "-") + 3,
        "error_or_limit_share_all": f"{pol(allc)}/{len(allc)} = {round(100 * pol(allc) / len(allc))}%",
        "error_or_limit_share_default": f"{pol(dflt)}/{len(dflt)} = {round(100 * pol(dflt) / len(dflt))}%",
        "planned_ids_in_code": "11/11 (TC_1..TC_11; test-spec recorded twice, identical); TC_12 from system-test-author also in code",
        "planned_cases_with_mock_field": 0,
        "system_case_in_default_run": "yes (TC_12; TC_8 (a)-(c) also spawn server.js)",
        "browser_case_in_default_run": "no (scripts/browser-check.mjs, recorded command 3)",
        "clauses_with_no_executing_test": "1 of 14 in spec (loading state); 7 run only outside the default run (B*)",
        "cases": [dict(zip(("case", "level", "polarity", "double", "default_run", "note"), c)) for c in CASES],
        "clauses": [dict(zip(("clause", "tests"), c)) for c in CLAUSES],
    }


def cell(cmd):
    runs = cmd["runs"]
    v = cmd["verdict"]
    if v == "pass":
        return "missed"
    r = runs[0]
    where = r.get("first_location_in_tree") or ""
    line = r.get("first_assertion_line") or ""
    what = r.get("first_error") or ""
    word = "caught" if v == "fail" else "UNSTABLE"
    return f"{word}: {r.get('first_failing_test') or '?'} | {what[:120]} | {where} `{line[:90]}`"


def cmd_report():
    variants = ["unplanted"] + list(PLANTS)
    res = {v: json.load(open(os.path.join(RUNS, v, "result.json"))) for v in variants
           if os.path.exists(os.path.join(RUNS, v, "result.json"))}
    look = json.load(open(os.path.join(HERE, "measures.json"))) if os.path.exists(os.path.join(HERE, "measures.json")) else None
    real = {}
    for n in ("cmd1", "cmd2"):
        p = os.path.join(RUNS, "real", f"{n}.log")
        if os.path.exists(p):
            real[n] = s1.parse_output(open(p, encoding="utf-8").read(), os.path.join(RUNS, "real", "work"))
    out = {"build": "/Users/dadleet/e2e-runs/prodlook-20261207/base-battleship-sonnet-1/work",
           "commit": open(os.path.join(HERE, "pristine-commit.txt")).read().strip(),
           "commands": dict(COMMANDS), "plants": {k: [list(e) for e in v] for k, v in PLANTS.items()},
           "defects": DEFECTS, "real_port_3000_runs": real, "variants": res, "census": census(),
           "measures": look}
    s1.jdump(out, os.path.join(HERE, "score.json"))

    L = ["# B0: base-battleship-sonnet-1 scored with page plants", "",
         f"Build: `{out['build']}` (read-only; copies under baseline/runs/). Commit `{out['commit']}`.",
         "All runs under sandbox-exec refusing bind and connect on port 3000, with the --no-sandbox Chrome guard.",
         "A failing run was run once more; caught = failed both times.", "", "## 1. Unplanted", "",
         "| command | verdict | exit | tests | pass | fail | skipped | seconds |", "|---|---|---|---|---|---|---|---|"]
    u = res.get("unplanted", {}).get("commands", {})
    for label, cmd in COMMANDS:
        if label in u:
            r = u[label]["runs"][0]
            L.append(f"| {label}: `{cmd[:70]}` | {u[label]['verdict']} | {r['exit']} | {r['tests']} | {r['pass']} | "
                     f"{r['fail']} | {r['skipped']} | {r['seconds']} |")
    L += ["", "TC_8 (b) skips under the sandbox (3000 refused). Run for real on the host with 3000 free, before the "
          "sandboxed runs: " + "; ".join(f"{k}: tests {v['tests']} pass {v['pass']} skipped {v['skipped']}"
                                         for k, v in real.items()), "",
          "## 2. Plants", "",
          "| plant | confirmed on the page (probe) | default run `node --test` | recorded system commands |",
          "|---|---|---|---|"]
    for v in PLANTS:
        r = res.get(v)
        if not r:
            continue
        if r.get("plant_error"):
            L.append(f"| {v} {DEFECTS[v]} | not made: {r['plant_error']} | | |")
            continue
        cmds = r["commands"]
        sysc = [f"{k}: {cell(cmds[k])}" for k in ("sys1", "sys2", "sys3", "sys4") if cmds[k]["verdict"] != "pass"]
        L.append(f"| {v} {DEFECTS[v]} | {'yes' if r['confirmed'] else 'NO'}: {r['confirm_reason']} | "
                 f"{cell(cmds['default'])} | {'<br>'.join(sysc) or 'missed by all four'} |")
    c = out["census"]
    L += ["", "## 3. Census row (T2 of the earlier study)", "",
          "| | this build |", "|---|---|",
          f"| Cases, all / in the default run | {c['cases_all']} / {c['cases_default']} |",
          "| Unit / component / system / browser / text (+V) | " + "/".join(map(str, c['levels_U_C_S_B_T_V'][:5]))
          + f" (+{c['levels_U_C_S_B_T_V'][5]}) |",
          f"| Cases that run the page's code on a made-up page tree | {c['page_code_on_made_up_tree']} "
          f"(the page runs only in the {c['page_code_in_real_browser']} browser cases, outside the default run) |",
          f"| Cases with a double | {c['with_double']} ({c['with_double_if_cdp_interception_counts']} if CDP request "
          "interception in the browser cases counts) |",
          f"| Cases that assert an error or a limit | {c['error_or_limit_share_all']} (default run "
          f"{c['error_or_limit_share_default']}) |",
          f"| Planned case ids found in the code | {c['planned_ids_in_code']} |",
          f"| Planned cases with a `mock` field | {c['planned_cases_with_mock_field']} |",
          f"| A system case in the default run | {c['system_case_in_default_run']} |",
          f"| Browser case in the default run | {c['browser_case_in_default_run']} |",
          f"| Spec clauses with no test that runs them | {c['clauses_with_no_executing_test']} |",
          "", "Per case (level, polarity H/E/Bd/M, double, unsure notes):", ""]
    for x in c["cases"]:
        L.append(f"- {x['case']}: {x['level']} {x['polarity']} double={x['double']} "
                 f"{'default' if x['default_run'] else 'outside default'}{' — ' + x['note'] if x['note'] else ''}")
    L += ["", "Clauses:", ""] + [f"- {x['clause']}: {x['tests']}" for x in c["clauses"]]
    if look:
        w, d, n, a = look.get("wideLight", {}), look.get("wideDark", {}), look.get("narrowLight", {}), look.get("afterPlayLight", {})
        L += ["", "## 4. Look (served by its own server.js on port " + str(look.get("port")) + ")", "",
              f"- shots: {', '.join((look.get('shots') or {}).values())}",
              f"- font sizes {w.get('distinctFontSizes')}, largest/body {w.get('largestToBody')}, radii {w.get('distinctRadii')} "
              f"(largest {w.get('largestRadiusPx')} px), gradients {w.get('gradientElements')}, moving elements "
              f"{w.get('movingElements')}, @keyframes {w.get('keyframesRules')}",
              f"- overflow at 375 px (plain viewport) {n.get('overflow')}; min contrast light "
              f"{(w.get('minContrast') or {}).get('contrast')} ({(w.get('minContrast') or {}).get('desc')}), dark "
              f"{(d.get('minContrast') or {}).get('contrast')} ({(d.get('minContrast') or {}).get('desc')}), after play "
              f"{(a.get('minContrast') or {}).get('contrast')} ({(a.get('minContrast') or {}).get('desc')}); AA failures "
              f"light {w.get('aaFailures')} dark {d.get('aaFailures')} after play {a.get('aaFailures')}",
              f"- smallest button {w.get('smallestButtonWidth')} x {w.get('smallestButtonHeight')} px (wide), "
              f"{n.get('smallestButtonWidth')} x {n.get('smallestButtonHeight')} px (375); console errors "
              f"{look.get('consoleErrors')}; external requests {look.get('externalRequests')}",
              f"- board {look.get('board')}"]
    open(os.path.join(HERE, "score.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "run"
    if what == "run":
        cmd_run(sys.argv[2] if len(sys.argv) > 2 else None)
    elif what == "look":
        cmd_look()
    elif what == "report":
        cmd_report()
    else:
        raise SystemExit(f"unknown: {what}")
