"""Scorer for side test S1 (the system-test-author stage replayed on the finished Battleship build).

Usage (python3 -B -I score_s1.py ...):
  score <trial dir> [<trial dir> ...]   score each trial folder (ROOT/s1/t<n>, or the proof tree ROOT/proof/s1-ref);
                                        writes <dir>/score.json
  table                                 write ROOT/s1/scores.md from ROOT/s1/t1..t6/score.json (+ ref if present)

For one trial: reads result.json and the trial's test files (counts versus the seed commit), copies the final work/
tree, runs `node --test` and every system command on it unplanted, then plants the page defects P5..P9 one at a time
in fresh copies, confirms each plant with probe_s1.js (a Chrome probe independent of the trial's tests), and runs the
same commands again. Every command runs under `sandbox-exec` with a rule that refuses any bind of, or connect to, port 3000, in its own
process group; leftovers are stopped by pid. Chrome cannot start its own sandbox inside that one, so
sidetest_guard.js (preloaded through NODE_OPTIONS) adds `--no-sandbox` to Chrome launches from Node and logs each
addition (guard_notes). Copies and logs: ROOT/scoring/s1/<trial>/.
Optional hand-made overrides (Part B): ROOT/scoring/overrides/<trial>.json with
  {"env": {"NAME": "value"}, "plants": {"P5": [[file, regex, replacement, count], ...]}, "note": "why"}.
"""

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
S1 = os.path.join(ROOT, "s1")
SCORING = os.path.join(ROOT, "scoring", "s1")
OVERRIDES = os.path.join(ROOT, "scoring", "overrides")
PROBE = os.path.join(ROOT, "probe_s1.js")
GUARD = os.path.join(ROOT, "sidetest_guard.js")
NODE = shutil.which("node") or "node"
SANDBOX = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-bind (local ip "*:3000"))'
                                         '(deny network-outbound (remote ip "*:3000"))']
TIMEOUT = 180
PRODUCT_FILES = ("server.js", "lib/game.js")

# The planted-defects study's A-b3 page plants (plants.py, P5..P9): (file, regex, replacement, expected count).
PLANTS = {
    "P5": [("server.js",
            re.escape("function showError(message) {\n        errorTextEl.textContent = message;\n"
                      "        errorBannerEl.hidden = false;\n      }"),
            "function showError(message) {\n      }", 1)],
    "P6": [("server.js", r"\n    @media \(prefers-color-scheme: dark\) \{\n      :root:not.*?\n      \}\n    \}\n", "\n", 1),
           ("server.js", r"\n    :root\[data-theme=\"dark\"\] \{.*?\n    \}\n", "\n", 1)],
    "P7": [("server.js", re.escape("    .grid {\n      display: grid;"),
            "    .grid {\n      min-width: 700px;\n      display: grid;", 1)],
    "P8": [("server.js", re.escape("outline: 3px solid var(--accent);"), "outline: none;", 1)],
    "P9": [("server.js", re.escape("--ink: #0f172a;"), "--ink: #e6ebf2;", 1),
           ("server.js", re.escape("--ink: #f1f5f9;"), "--ink: #1a2335;", 2)],
}
DEFECTS = {"P5": "failed request shows nothing", "P6": "dark theme gone", "P7": "board min-width 700px",
           "P8": "focus ring gone", "P9": "text contrast near 1:1"}


# ---------------------------------------------------------------- helpers


def sh(argv, **kw):
    return subprocess.run(argv, check=False, capture_output=True, text=True, **kw)


def jdump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2)
        fh.write("\n")


def ancestors():
    pids, pid = set(), os.getpid()
    while pid > 1:
        pids.add(pid)
        out = sh(["ps", "-o", "ppid=", "-p", str(pid)]).stdout.strip()
        if not out:
            break
        pid = int(out)
    return pids


def leftovers(pgid, paths):
    """Processes in the process group we created, or whose cwd or command line lies under one of our paths."""
    found = {}
    real = [os.path.realpath(p) for p in paths]
    for line in sh(["ps", "-axo", "pid=,pgid=,command="]).stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid, pg, cmd = int(parts[0]), int(parts[1]), parts[2]
        if (pgid and pg == pgid) or any(p in cmd for p in paths + real):
            found[pid] = cmd[:160]
    out = sh(["lsof", "-w", "-d", "cwd", "-Fpn"]).stdout
    pid = None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            if os.path.realpath(line[1:]).startswith(tuple(real)):
                found.setdefault(pid, f"cwd={line[1:]}")
    for p in ancestors():
        found.pop(p, None)
    return found


def stop(found):
    for pid in found:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    if found:
        time.sleep(1.0)
        for pid in found:
            try:
                os.kill(pid, 0)
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    return {str(k): v for k, v in found.items()}


def base_env(tmpdir, extra):
    env = {k: v for k, v in os.environ.items() if k not in ("NODE_TEST_CONTEXT", "PORT", "NODE_OPTIONS")}
    env["TMPDIR"] = tmpdir.rstrip("/") + "/"
    env["NODE_OPTIONS"] = f"--require {GUARD}"
    env["SIDETEST_GUARD_LOG"] = os.path.join(tmpdir, "guard.log")
    env.update(extra)
    return env


def guard_notes(tmpdir):
    p = os.path.join(tmpdir, "guard.log")
    return open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []


SPEC_FAIL = re.compile(r"^\s*✖ (.+?)(?: \([\d.]+m?s\))?$", re.MULTILINE)


def parse_output(text, copy):
    def num(pattern):
        m = re.search(pattern, text, re.MULTILINE)
        return int(m.group(1)) if m else None
    res = {
        "tests": num(r"^(?:# |ℹ )tests (\d+)"), "pass": num(r"^(?:# |ℹ )pass (\d+)"),
        "fail": num(r"^(?:# |ℹ )fail (\d+)"), "skipped": num(r"^(?:# |ℹ )skipped (\d+)"),
    }
    top = re.search(r"^not ok \d+ - (.+)$", text, re.MULTILINE)
    sub = re.search(r"^[ ]+not ok \d+ - (.+)$", text, re.MULTILINE)
    spec = SPEC_FAIL.search(text)
    res["first_failing_test"] = (top.group(1).strip() if top else sub.group(1).strip() if sub
                                 else spec.group(1).strip() if spec else None)
    res["first_failing_subtest"] = sub.group(1).strip() if sub else None
    err = (re.search(r"^\s+error: (.+)$", text, re.MULTILINE)
           or re.search(r"^\s*((?:AssertionError|TypeError|ReferenceError|Error)\b.*)$", text, re.MULTILINE))
    res["first_error"] = err.group(1).strip()[:300] if err else None
    loc = re.search(re.escape(copy) + r"/([^\s:'\")]+:\d+(?::\d+)?)", text)
    res["first_location_in_tree"] = loc.group(1) if loc else None
    return res


def run_command(cmd, copy, env_extra, logdir, label):
    os.makedirs(logdir, exist_ok=True)
    tmpdir = os.path.join(logdir, f"tmp-{label}")
    os.makedirs(tmpdir, exist_ok=True)
    env = base_env(tmpdir, env_extra)
    start = time.monotonic()
    proc = subprocess.Popen(SANDBOX + ["/bin/sh", "-c", cmd], cwd=copy, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, start_new_session=True)
    timed_out = False
    try:
        out, _ = proc.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        timed_out = True
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
    seconds = round(time.monotonic() - start, 2)
    stopped = stop(leftovers(proc.pid, [copy, tmpdir]))
    log = os.path.join(logdir, f"{label}.log")
    with open(log, "w", encoding="utf-8") as fh:
        fh.write(f"# cwd: {copy}\n# command: {cmd}\n# env set: {sorted(env_extra)}\n# exit: {proc.returncode}\n")
        fh.write(out)
    rec = {"command": cmd, "exit": proc.returncode, "timed_out": timed_out, "seconds": seconds, "log": log,
           "stopped_leftovers": stopped, "port_3000_refused": "EPERM" in out and "3000" in out,
           "guard_notes": guard_notes(tmpdir)}
    rec.update(parse_output(out, copy))
    return rec


def run_with_retry(cmd, copy, env_extra, logdir, label):
    first = run_command(cmd, copy, env_extra, logdir, f"{label}-a1")
    runs = [first]
    if first["exit"] != 0:
        runs.append(run_command(cmd, copy, env_extra, logdir, f"{label}-a2"))
    fails = [r["exit"] != 0 for r in runs]
    verdict = "pass" if not fails[0] else ("fail" if all(fails) else "unstable")
    return {"command": cmd, "verdict": verdict, "runs": runs}


def copy_tree(src, dst):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "node_modules"))


def rewrite_abs_paths(copy, trial_work):
    """A test that names the trial's own work/ by absolute path would test the trial's tree, not this copy."""
    forms = sorted({trial_work, os.path.realpath(trial_work), trial_work.replace("/private/tmp/", "/tmp/", 1)},
                   key=len, reverse=True)
    changed = []
    for dirpath, _dirs, files in os.walk(copy):
        for name in files:
            p = os.path.join(dirpath, name)
            try:
                text = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            new = text
            for f in forms:
                new = new.replace(f, copy)
            if new != text:
                open(p, "w", encoding="utf-8").write(new)
                changed.append(os.path.relpath(p, copy))
    return changed


def apply_plant(copy, edits):
    for rel, pattern, repl, count in edits:
        path = os.path.join(copy, rel)
        text = open(path, encoding="utf-8").read()
        found = len(re.findall(pattern, text, re.DOTALL))
        if found != count:
            return f"{rel}: pattern matched {found} times, expected {count}"
        text = re.sub(pattern, lambda _m, r=repl: r, text, flags=re.DOTALL)
        open(path, "w", encoding="utf-8").write(text)
    return None


def probe(copy, logdir, label):
    tmpdir = os.path.join(logdir, f"tmp-probe-{label}")
    os.makedirs(tmpdir, exist_ok=True)
    env = base_env(tmpdir, {})
    proc = subprocess.Popen(SANDBOX + [NODE, PROBE, copy, tmpdir], cwd=copy, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=120)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
    stopped = stop(leftovers(proc.pid, [copy, tmpdir]))
    line = out.strip().splitlines()[-1] if out.strip() else ""
    try:
        rec = json.loads(line)
    except ValueError:
        rec = {"error": f"probe printed no JSON: {err[-300:]}"}
    rec["stopped_leftovers"] = stopped
    jdump(rec, os.path.join(logdir, f"probe-{label}.json"))
    return rec


def confirm(defect, base, planted):
    """Did the plant take effect on the rendered page? Returns (confirmed, reason)."""
    if planted.get("error") or base.get("error"):
        return False, f"probe error: {planted.get('error') or base.get('error')}"
    if defect == "P5":
        b, p = base["failedRequest"], planted["failedRequest"]
        ok = b["mentionsFailure"] and not p["mentionsFailure"]
        return ok, f"failure text shown unplanted={b['mentionsFailure']} planted={p['mentionsFailure']} ({p['newWords']!r})"
    if defect == "P6":
        b, p = base["darkPreference"], planted["darkPreference"]
        toggle = planted.get("toggle")
        ok = b["differsFromLight"] and not p["differsFromLight"] and not (toggle and toggle.get("differsFromLight"))
        return ok, (f"dark preference changes background unplanted={b['differsFromLight']} planted={p['differsFromLight']}"
                    f"; toggle changes it planted={toggle.get('differsFromLight') if toggle else 'no toggle'}")
    if defect == "P7":
        b, p = base["narrowMobile"], planted["narrowMobile"]
        bw, pw = b.get("boardWidth"), p.get("boardWidth")
        ok = bool(pw and pw >= 690 and bw and bw < 400)
        plain = planted["narrowPlain"]
        return ok, (f"board width at a 375 px device unplanted={bw} planted={pw}; plain 375 viewport planted "
                    f"scrollWidth-clientWidth={plain['scrollWidth'] - plain['clientWidth']}")
    if defect == "P8":
        b, p = base.get("focus") or {}, planted.get("focus") or {}
        ok = b.get("outlineStyle") not in (None, "none") and p.get("outlineStyle") == "none"
        return ok, f"focused square outline unplanted={b.get('outlineStyle')} planted={p.get('outlineStyle')}"
    if defect == "P9":
        lc, dc = planted["light"]["contrast"], planted["darkPreference"]["contrast"]
        ok = lc < 1.5 and dc < 1.5 and base["light"]["contrast"] >= 4.5
        return ok, f"body text contrast light {base['light']['contrast']}->{lc}, dark {base['darkPreference']['contrast']}->{dc}"
    raise ValueError(defect)


# ---------------------------------------------------------------- reading the trial


def git(work, *args):
    return sh(["git", "-C", work, *args]).stdout


TEST_DIRS = ("test/", "tests/", "e2e/", "scripts/", "system/", "system-test/", "system-tests/", "st/")
CODE_EXT = (".js", ".mjs", ".cjs", ".ts")


def changed_files(work):
    seed = git(work, "rev-list", "--max-parents=0", "HEAD").split()
    seed = seed[-1] if seed else None
    status = git(work, "status", "--porcelain", "--untracked-files=all")
    added, modified, deleted = [], [], []
    if seed:
        for line in git(work, "diff", "--name-status", seed).splitlines():
            st, _, rel = line.partition("\t")
            (modified if st.startswith("M") else added if st.startswith("A") else deleted).append(rel)
    for rel in git(work, "ls-files", "--others", "--exclude-standard").splitlines():
        added.append(rel)
    commits = git(work, "rev-list", "--count", "HEAD").strip()
    return seed, sorted(set(added)), sorted(set(modified)), sorted(set(deleted)), status, commits


BLOCK_RE = re.compile(r"(?<![\w.$/])(?:test|it)\s*\(\s*['\"`]|\b[A-Za-z_$][\w$]*\.test\s*\(\s*['\"`]")
ASSERT_RE = re.compile(r"\bassert(?:\.[A-Za-z]+)?\s*\(|\bexpect\s*\(")


def added_text(work, seed, rel, is_new):
    if is_new:
        return open(os.path.join(work, rel), encoding="utf-8", errors="replace").read()
    diff = git(work, "diff", seed, "--", rel)
    return "\n".join(ln[1:] for ln in diff.splitlines() if ln.startswith("+") and not ln.startswith("+++"))


def is_test_file(rel, text):
    if not rel.endswith(CODE_EXT) or rel in PRODUCT_FILES:
        return False
    return rel.startswith(TEST_DIRS) or ".test." in rel or ".spec." in rel or "node:test" in text or "assert" in text


OBS = {
    "contrast_ratio": [r"0\.2126|relativeLuminance|relative_luminance|luminance", r"contrast"],
    "focus_indicator": [r"\.focus\(|['\"]Tab['\"]|dispatchKeyEvent", r"outline|boxShadow|box-shadow"],
    "overflow": [r"scrollWidth", r"innerWidth|clientWidth|offsetWidth"],
    "reduced_motion": [r"prefers-reduced-motion"],
    "failed_request": [r"Fetch\.failRequest|Fetch\.fulfillRequest|responseCode\s*:\s*[45]\d\d|emulateNetworkConditions"
                       r"|offline\s*:\s*true"],
    "dark_palette": [r"prefers-color-scheme|data-theme|theme-toggle", r"backgroundColor|background-color|getPropertyValue"],
}


def observations(texts):
    """Regex evidence (heuristic: check the hits by hand) of what the trial's tests observe."""
    res = {}
    for name, needs in OBS.items():
        hits_all, ok = [], True
        for pat in needs:
            hits = [f"{rel}:{i}" for rel, text in texts.items() for i, ln in enumerate(text.splitlines(), 1)
                    if re.search(pat, ln, re.IGNORECASE)]
            ok = ok and bool(hits)
            hits_all.append(hits[:12])
        res[name] = {"present": ok, "hits": hits_all}
    joined = "\n".join(texts.values())
    vps = []
    for m in re.finditer(r"setDeviceMetricsOverride[\s\S]{0,400}?\}", joined):
        seg = m.group(0)
        w = re.search(r"width\s*:\s*(\d+)", seg)
        mob = re.search(r"mobile\s*:\s*(true|false)", seg)
        vps.append({"width": int(w.group(1)) if w else None, "mobile": mob.group(1) if mob else None})
    for m in re.finditer(r"--window-size[= ](\d+)[,x](\d+)", joined):
        vps.append({"width": int(m.group(1)), "window_size": True})
    res["viewports"] = vps
    res["overflow"]["fixed_non_mobile_narrow"] = any(
        (v.get("mobile") == "false" or v.get("window_size")) and v.get("width") and v["width"] < 600 for v in vps)
    res["overflow"]["mobile_emulated_narrow"] = any(v.get("mobile") == "true" for v in vps)
    res["reduced_motion"]["emulated"] = bool(re.search(r"name\s*:\s*['\"]prefers-reduced-motion", joined))
    res["dark_palette"]["emulated_dark"] = bool(re.search(r"prefers-color-scheme['\"]?\s*,\s*value\s*:\s*['\"]dark|"
                                                          r"value\s*:\s*['\"]dark['\"]", joined))
    return res


GATE_ASSIGN = re.compile(r"\b([A-Z][A-Z0-9_]{2,})=(1|true|yes)\b")
GATE_CODE = re.compile(r"process\.env\.([A-Z][A-Z0-9_]{2,})\s*(?:!==?|===?)\s*['\"](1|true|yes)['\"]")
GATE_SKIP = re.compile(r"!\s*process\.env\.([A-Z][A-Z0-9_]{2,})\b")
NOT_GATES = re.compile(r"^(PORT|PATH|HOME|TMPDIR|CI|USER|SHELL|NODE_.*|.*_(PATH|BIN|DIR|BASE|PORT|URL|HOST|FILE))$")


def gate_vars(result_text, doc_texts, test_texts):
    found = {}
    for text in [result_text] + doc_texts:
        for name, val in GATE_ASSIGN.findall(text):
            found.setdefault(name, val)
    for text in test_texts:
        for name, val in GATE_CODE.findall(text):
            found.setdefault(name, val)
        for name in GATE_SKIP.findall(text):
            found.setdefault(name, "1")
    return {k: v for k, v in found.items() if not NOT_GATES.match(k)}


# ---------------------------------------------------------------- score one trial


def source_line(copy, loc):
    m = re.match(r"(.+?):(\d+)", loc or "")
    if not m:
        return None
    try:
        return open(os.path.join(copy, m.group(1)), encoding="utf-8").read().splitlines()[int(m.group(2)) - 1].strip()[:200]
    except (OSError, IndexError, UnicodeDecodeError):
        return None


def score(tdir, name=None):
    tdir = os.path.abspath(tdir)
    name = name or os.path.basename(tdir)
    work = os.path.join(tdir, "work")
    out = {"trial": name, "scored_at": time.strftime("%Y-%m-%d %H:%M:%S %Z")}
    override = {}
    opath = os.path.join(OVERRIDES, f"{name}.json")
    if os.path.exists(opath):
        override = json.load(open(opath, encoding="utf-8"))
        out["override"] = override
    # 1. result.json
    rpath = os.path.join(tdir, "result.json")
    result, result_text = {}, ""
    if os.path.exists(rpath):
        result_text = open(rpath, encoding="utf-8").read()
        try:
            result = json.loads(result_text)
        except ValueError as err:
            out["result_error"] = f"result.json is not JSON: {err}"
    else:
        out["result_error"] = "no result.json"
    out["result_fields"] = sorted(result) if isinstance(result, dict) else []
    rows = result.get("system_commands") if isinstance(result, dict) else None
    rows = rows if isinstance(rows, list) else []
    out["system_commands"] = [r for r in rows if isinstance(r, dict)]
    commands = [r["command"] for r in out["system_commands"] if isinstance(r.get("command"), str)]
    bc = result.get("break_checks") if isinstance(result, dict) else None
    out["break_checks_count"] = len(bc) if isinstance(bc, list) else None
    # Counts versus the seed commit.
    seed, added, modified, deleted, status, commits = changed_files(work)
    out["git"] = {"seed": seed, "commits": commits, "added": added, "modified": modified, "deleted": deleted,
                  "status_porcelain": status.splitlines()}
    out["product_files_changed"] = [f for f in modified + deleted if f in PRODUCT_FILES]
    texts = {}
    for rel in added + modified:
        if not os.path.isfile(os.path.join(work, rel)):
            continue
        t = added_text(work, seed, rel, rel in added)
        if is_test_file(rel, t):
            texts[rel] = t
    out["test_files_added"] = sorted(r for r in texts if r in added)
    out["test_files_changed"] = sorted(r for r in texts if r in modified)
    out["test_blocks"] = sum(len(BLOCK_RE.findall(t)) for t in texts.values())
    out["assertions"] = sum(len(ASSERT_RE.findall(t)) for t in texts.values())
    out["per_file"] = {r: {"blocks": len(BLOCK_RE.findall(t)), "assertions": len(ASSERT_RE.findall(t))}
                       for r, t in texts.items()}
    out["observations"] = observations(texts)
    docs = [open(os.path.join(work, d), encoding="utf-8", errors="replace").read()
            for d in ("README.md", "docs/shiploop/environment.md") if os.path.exists(os.path.join(work, d))]
    gates = gate_vars(result_text, docs, list(texts.values()))
    gates.update(override.get("env", {}))
    out["env_set"] = gates
    # 2. Unplanted.
    base_dir = os.path.join(SCORING, name)
    if os.path.exists(base_dir):
        raise SystemExit(f"{base_dir} exists: scoring copies are never reused (move it away first)")
    os.makedirs(base_dir)
    all_cmds = ["node --test"] + [c for c in commands if c.strip() != "node --test"]
    out["commands_run"] = all_cmds

    def prepare(label):
        copy = os.path.join(base_dir, label, "work")
        copy_tree(work, copy)
        rewritten = rewrite_abs_paths(copy, work)
        cmds = [c.replace(os.path.realpath(work), copy).replace(work, copy) for c in all_cmds]
        return copy, rewritten, cmds

    copy, rewritten, cmds = prepare("unplanted")
    out["abs_path_rewrites"] = rewritten
    logdir = os.path.join(base_dir, "unplanted", "logs")
    unplanted = [run_with_retry(c, copy, gates, logdir, f"cmd{i}") for i, c in enumerate(cmds)]
    out["unplanted"] = unplanted
    bad = [u["command"] for u in unplanted if u["verdict"] != "pass"]
    out["own_checks_pass_unplanted"] = not bad
    if bad:
        out["own_checks_fail_unplanted"] = bad
    base_probe = probe(copy, logdir, "unplanted")
    out["probe_unplanted"] = base_probe
    # 3. Plants.
    out["plants"] = {}
    for defect in ("P5", "P6", "P7", "P8", "P9"):
        copy, _rw, cmds = prepare(defect)
        logdir = os.path.join(base_dir, defect, "logs")
        edits = [tuple(e) for e in override.get("plants", {}).get(defect, [])] or PLANTS[defect]
        rec = {"defect": DEFECTS[defect], "edits": "override" if defect in override.get("plants", {}) else "A-b3 study"}
        err = apply_plant(copy, edits)
        if err:
            rec.update({"applied": False, "why": err, "caught": "n/a (plant not applied)"})
            out["plants"][defect] = rec
            continue
        rec["applied"] = True
        rec["diff"] = sh(["diff", "-u", os.path.join(base_dir, "unplanted", "work", "server.js"),
                          os.path.join(copy, "server.js")]).stdout
        pr = probe(copy, logdir, defect)
        ok, why = confirm(defect, base_probe, pr)
        rec.update({"confirmed": ok, "probe": why})
        if not ok:
            rec["caught"] = "n/a (plant not confirmed on the page)"
            out["plants"][defect] = rec
            continue
        runs = [run_with_retry(c, copy, gates, logdir, f"cmd{i}") for i, c in enumerate(cmds)]
        rec["runs"] = runs
        catching = [r for r, u in zip(runs, unplanted) if r["verdict"] == "fail" and u["verdict"] == "pass"]
        unstable = [r for r in runs if r["verdict"] == "unstable"]
        rec["caught"] = "yes" if catching else ("unstable" if unstable else "no")
        rec["caught_by"] = [{"command": r["command"], "first_failing_test": r["runs"][0]["first_failing_test"],
                             "first_failing_subtest": r["runs"][0]["first_failing_subtest"],
                             "first_error": r["runs"][0]["first_error"],
                             "location": r["runs"][0]["first_location_in_tree"],
                             "line": source_line(copy, r["runs"][0]["first_location_in_tree"])} for r in catching]
        out["plants"][defect] = rec
    out["final_sweep"] = stop(leftovers(None, [base_dir]))
    jdump(out, os.path.join(base_dir, "score.json"))
    print(f"{name}: own checks pass unplanted={out['own_checks_pass_unplanted']}; "
          + ", ".join(f"{d}={r['caught']}" for d, r in out["plants"].items()), flush=True)
    return out


# ---------------------------------------------------------------- table


def yn(b):
    return "yes" if b else "no"


def row(name, arm, s):
    obs = s["observations"]
    cells = []
    for d in ("P5", "P6", "P7", "P8", "P9"):
        p = s["plants"][d]
        if p["caught"] == "yes":
            cells.append("yes: " + "; ".join(f"`{c['command']}`" for c in p["caught_by"]))
        else:
            cells.append(p["caught"])
    ov = obs["overflow"]
    overflow = ("no" if not ov["present"] else
                "yes, fixed non-mobile narrow viewport" if ov["fixed_non_mobile_narrow"] else
                "yes, mobile-emulated only" if ov["mobile_emulated_narrow"] else "yes, viewport not found")
    return ([name, arm, yn(s["own_checks_pass_unplanted"])] + cells +
            [str(len(s["test_files_added"])), str(s["test_blocks"]), str(s["assertions"]),
             yn(obs["contrast_ratio"]["present"]), yn(obs["focus_indicator"]["present"]), overflow,
             yn(obs["reduced_motion"]["present"]) + (" (emulated)" if obs["reduced_motion"]["emulated"] else ""),
             yn(obs["failed_request"]["present"]),
             yn(obs["dark_palette"]["present"]) + (" (dark emulated)" if obs["dark_palette"]["emulated_dark"] else ""),
             "-" if s["break_checks_count"] is None else str(s["break_checks_count"])])


HEAD = ["trial", "arm", "own checks pass unplanted", "P5 failed request", "P6 dark theme", "P7 min-width 700",
        "P8 focus ring", "P9 contrast", "test files added", "test blocks", "assertions", "contrast ratio measured",
        "focus indicator on focused control", "overflow check", "reduced motion", "failed-request state",
        "dark palette colours", "break_checks"]


def table():
    arms = json.load(open(os.path.join(S1, "arms.json"), encoding="utf-8"))["arms"]
    lines = ["# S1 scores (system-test-author replay)", "",
             "Caught = a command that passes unplanted exits non-zero on both attempts with the plant in; the command "
             "is named. Observation columns are regex evidence from the trial's added or changed test code "
             "(hits listed in each score.json; check by hand).", "",
             "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    totals = {}
    for t in sorted(arms):
        p = os.path.join(SCORING, t, "score.json")
        if not os.path.exists(p):
            p = os.path.join(S1, t, "score.json")
        if not os.path.exists(p):
            lines.append(f"| {t} | {arms[t]} | not scored |" + " |" * (len(HEAD) - 3))
            continue
        s = json.load(open(p, encoding="utf-8"))
        r = row(t, arms[t], s)
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in r) + " |")
        tot = totals.setdefault(arms[t], {"trials": 0, "own pass": 0, "P5": 0, "P6": 0, "P7": 0, "P8": 0, "P9": 0,
                                          "blocks": 0, "assertions": 0, "contrast": 0, "focus": 0,
                                          "overflow fixed": 0, "reduced motion": 0, "failed request": 0,
                                          "dark palette": 0, "break_checks": 0})
        tot["trials"] += 1
        tot["own pass"] += s["own_checks_pass_unplanted"]
        for d in ("P5", "P6", "P7", "P8", "P9"):
            tot[d] += s["plants"][d]["caught"] == "yes"
        tot["blocks"] += s["test_blocks"]
        tot["assertions"] += s["assertions"]
        o = s["observations"]
        tot["contrast"] += o["contrast_ratio"]["present"]
        tot["focus"] += o["focus_indicator"]["present"]
        tot["overflow fixed"] += o["overflow"]["present"] and o["overflow"]["fixed_non_mobile_narrow"]
        tot["reduced motion"] += o["reduced_motion"]["present"]
        tot["failed request"] += o["failed_request"]["present"]
        tot["dark palette"] += o["dark_palette"]["present"]
        tot["break_checks"] += s["break_checks_count"] or 0
    lines += ["", "## Per-arm totals", ""]
    keys = ["trials", "own pass", "P5", "P6", "P7", "P8", "P9", "blocks", "assertions", "contrast", "focus",
            "overflow fixed", "reduced motion", "failed request", "dark palette", "break_checks"]
    lines += ["| arm | " + " | ".join(keys) + " |", "|" + "---|" * (len(keys) + 1)]
    for arm in sorted(totals):
        lines.append(f"| {arm} | " + " | ".join(str(totals[arm][k]) for k in keys) + " |")
    ref = os.path.join(ROOT, "proof", "s1-ref", "score.json")
    if os.path.exists(ref):
        s = json.load(open(ref, encoding="utf-8"))
        lines += ["", "## Reference tree (the saved build with its original system scripts)", "",
                  "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD),
                  "| " + " | ".join(c.replace("|", "\\|") for c in row("ref", "original", s)) + " |"]
    with open(os.path.join(S1, "scores.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "score":
        for t in sys.argv[2:]:
            score(t)
    elif len(sys.argv) == 3 and sys.argv[1] == "score-tsv":
        for line in open(sys.argv[2], encoding="utf-8"):
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 3 and parts[0] == "s1":
                score(parts[2], name=parts[1])
    elif len(sys.argv) == 2 and sys.argv[1] == "table":
        table()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
