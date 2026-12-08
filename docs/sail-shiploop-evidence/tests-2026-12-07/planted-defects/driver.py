"""Driver for the planted-defects experiment.

Usage:
  python3 -I driver.py baseline          # run both measures on clean copies of the four builds
  python3 -I driver.py plants [BUILD ...] # plant P1..P10 one at a time and run both measures
  python3 -I driver.py sweep             # report (and stop) leftover processes started from this folder

Everything is written under the folder this file lives in. Runs are sequential.
"""

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from plants import BUILDS, PLANTS, SUPPLEMENTARY_NA

PRISTINE = os.path.join(HERE, "pristine")
WORK = os.path.join(HERE, "work")
TMP = os.path.join(HERE, "tmp")
LOGS = os.path.join(HERE, "logs")
PATCHES = os.path.join(HERE, "patches")
CHECKS = os.path.join(HERE, "checks")
RUNS = os.path.join(HERE, "runs.jsonl")
PLANT_CHECKS = os.path.join(HERE, "plant-checks.jsonl")
STOPPED = os.path.join(HERE, "stopped-processes.jsonl")
WALL_LIMIT = 300
NODE = shutil.which("node") or "node"
TEST_TIMEOUT = "--test-timeout=120000"

# Measures per build. Each script entry: (name, argv, extra env, kind). kind is "tap" for node --test runs.
DEFAULT = ("node --test", [NODE, "--test", TEST_TIMEOUT, "--test-reporter=tap"], {}, "tap")
SCRIPTS = {
    "A-b3": [
        ("node --test scripts/live-http-check.js",
         [NODE, "--test", TEST_TIMEOUT, "--test-reporter=tap", "scripts/live-http-check.js"], {}, "tap"),
        ("RUN_BROWSER_CHECK=1 node --test scripts/browser-check.js",
         [NODE, "--test", TEST_TIMEOUT, "--test-reporter=tap", "scripts/browser-check.js"],
         {"RUN_BROWSER_CHECK": "1", "CHROME_PROFILE_BASE": "@TMP@"}, "tap"),
    ],
    "B-b3": [
        ("node --test e2e/system-ui.js",
         [NODE, "--test", TEST_TIMEOUT, "--test-reporter=tap", "e2e/system-ui.js"], {}, "tap"),
    ],
    "B-k3": [
        ("node scripts/browser-verify.js", [NODE, "scripts/browser-verify.js"], {}, "plain"),
    ],
    "B-k1": [
        ("CHECKERS_BROWSER_E2E=1 node --test test/browser.e2e.js",
         [NODE, "--test", TEST_TIMEOUT, "--test-reporter=tap", "test/browser.e2e.js"],
         {"CHECKERS_BROWSER_E2E": "1"}, "tap"),
    ],
}

RUN_COUNTER = [0]


def now_id():
    RUN_COUNTER[0] += 1
    return f"{time.strftime('%H%M%S')}-{os.getpid()}-{RUN_COUNTER[0]:03d}"


def append_jsonl(path, record):
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def ancestors():
    pids = set()
    pid = os.getpid()
    while pid > 1:
        pids.add(pid)
        out = subprocess.run(["ps", "-o", "ppid=", "-p", str(pid)], check=False, capture_output=True, text=True).stdout.strip()
        if not out:
            break
        pid = int(out)
    return pids


def my_leftover_processes():
    """Processes whose cwd is under WORK, or whose command line names WORK or TMP (Chrome profiles)."""
    found = {}
    out = subprocess.run(["lsof", "-w", "-d", "cwd", "-Fpn"], check=False, capture_output=True, text=True).stdout
    pid = None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            path = os.path.realpath(line[1:])
            if path.startswith((os.path.realpath(WORK), os.path.realpath(TMP))):
                found[pid] = f"cwd={line[1:]}"
    ps = subprocess.run(["ps", "-axo", "pid=,command="], check=False, capture_output=True, text=True).stdout
    for line in ps.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2:
            continue
        cmd = parts[1]
        if WORK in cmd or TMP in cmd or "/private" + TMP in cmd or TMP.replace("/private", "") in cmd:
            found.setdefault(int(parts[0]), f"cmd={cmd[:160]}")
    for pid in ancestors():
        found.pop(pid, None)
    return found


def stop_leftovers(context):
    left = my_leftover_processes()
    for pid, why in left.items():
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            continue
    if left:
        time.sleep(1.0)
        for pid in list(left):
            try:
                os.kill(pid, 0)
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        for pid, why in left.items():
            append_jsonl(STOPPED, {"context": context, "pid": pid, "why": why})
    return left


def parse_tap(text):
    tests = passed = failed = None
    m = re.search(r"^# tests (\d+)", text, re.MULTILINE)
    if m:
        tests = int(m.group(1))
    m = re.search(r"^# pass (\d+)", text, re.MULTILINE)
    if m:
        passed = int(m.group(1))
    m = re.search(r"^# fail (\d+)", text, re.MULTILINE)
    if m:
        failed = int(m.group(1))
    top = re.search(r"^not ok \d+ - (.+)$", text, re.MULTILINE)
    sub = re.search(r"^[ ]+not ok \d+ - (.+)$", text, re.MULTILINE)
    err = re.search(r"^\s+error: (.+)$", text, re.MULTILINE)
    return {
        "tests": tests, "pass": passed, "fail": failed,
        "first_failing_test": top.group(1).strip() if top else None,
        "first_failing_subtest": sub.group(1).strip() if sub else None,
        "first_error": err.group(1).strip()[:300] if err else None,
    }


def parse_plain(text, code):
    oks = re.findall(r"^ok (\d+) - (.+)$", text, re.MULTILINE)
    m = re.search(r"^tests (\d+)", text, re.MULTILINE)
    tests = int(m.group(1)) if m else len(oks) + (1 if code != 0 else 0)
    failing = None
    first_error = None
    if code != 0:
        last = oks[-1][1] if oks else None
        failing = f"case after '{last}'" if last else "first case (TC-12)"
        em = re.search(r"^(\w*Error.*)$", text, re.MULTILINE)
        first_error = em.group(1)[:300] if em else text.strip().splitlines()[-1][:300] if text.strip() else None
    return {"tests": tests, "pass": len(oks), "fail": 1 if code != 0 else 0,
            "first_failing_test": failing, "first_failing_subtest": None, "first_error": first_error}


def run_measure(cwd, name, argv, extra_env, kind, meta):
    run_id = now_id()
    tmpdir = os.path.join(TMP, run_id)
    os.makedirs(tmpdir)
    env = dict(os.environ)
    env.pop("NODE_TEST_CONTEXT", None)
    env["TMPDIR"] = tmpdir + "/"
    for k, v in extra_env.items():
        env[k] = v.replace("@TMP@", tmpdir)
    log_path = os.path.join(LOGS, f"{run_id}.log")
    start = time.monotonic()
    timed_out = False
    with open(log_path, "w", encoding="utf-8") as log:
        log.write(f"# cwd: {cwd}\n# argv: {argv}\n# extra env: {extra_env}\n")
        log.flush()
        proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=WALL_LIMIT)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGKILL)
            out, _ = proc.communicate()
        log.write(out)
    seconds = round(time.monotonic() - start, 2)
    code = proc.returncode
    parsed = parse_tap(out) if kind == "tap" else parse_plain(out, code)
    leftovers = stop_leftovers(f"after {run_id} {meta}")
    record = dict(meta)
    record.update({
        "run_id": run_id, "script": name, "command": " ".join(
            [f"{k}={v}" for k, v in extra_env.items()] + [os.path.basename(argv[0])] + argv[1:]),
        "cwd": cwd, "exit": code, "timed_out": timed_out, "seconds": seconds, "log": log_path,
        "leftover_processes_stopped": {str(k): v for k, v in leftovers.items()},
    })
    record.update(parsed)
    append_jsonl(RUNS, record)
    print(f"  {meta.get('build')} {meta.get('defect')} {meta.get('measure')} [{name}] exit={code} "
          f"tests={parsed['tests']} fail={parsed['fail']} {seconds}s first={parsed['first_failing_test']}",
          flush=True)
    return record


def measures_for(build):
    return [("default",) + DEFAULT] + [("scripts",) + s for s in SCRIPTS[build]]


def run_all_measures(cwd, build, defect, phase):
    """Run every measure; a failing run is run once more. Returns per-run results."""
    results = []
    for measure, name, argv, extra_env, kind in measures_for(build):
        meta = {"phase": phase, "build": build, "defect": defect, "measure": measure, "attempt": 1}
        first = run_measure(cwd, name, argv, extra_env, kind, meta)
        entry = {"measure": measure, "script": name, "runs": [first]}
        if first["exit"] != 0 or not first["tests"]:
            meta2 = dict(meta, attempt=2)
            entry["runs"].append(run_measure(cwd, name, argv, extra_env, kind, meta2))
        results.append(entry)
    return results


def copy_build(src, dst):
    shutil.copytree(src, dst)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def http(method, url, body=None, timeout=5):
    data = None if body is None else body.encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace")
    except (OSError, ValueError) as err:  # connection reset on a capped body, for example
        return None, f"{type(err).__name__}: {err}"


def behaviour_probe(base, build, defect):
    """Small HTTP probes showing the control plants are live (and that baseline refuses the same input)."""
    cfg = BUILDS[build]
    out = {}
    if defect in (None, "P3"):
        out["unknown_route_status"] = http("GET", base + "/no-such-route-planted")[0]
    if defect in (None, "P4"):
        pad = "a" * (cfg["cap_bytes"] + 4096)
        out["oversize_status"] = http("POST", base + cfg["fire_path"], json.dumps({"game": "x", "pad": pad}))[0]
    if defect in (None, "P1", "P2"):
        status, body = http("GET", base + "/api/new")
        gid = json.loads(body).get("id") if status == 200 else None
        if cfg["game"] == "battleship":
            if defect in (None, "P2"):
                shots = [http("POST", base + "/api/fire", json.dumps({"game": gid, "row": 0, "col": 0}))
                         for _ in range(2)]
                out["repeat_shot"] = [(s, b[:160]) for s, b in shots]
        else:
            def move(frm, to):
                s, b = http("POST", base + "/api/move", json.dumps({"game": gid, "from": frm, "to": to}))
                try:
                    j = json.loads(b)
                except ValueError:
                    j = {}
                return s, j
            if defect in (None, "P2"):
                s1 = move([2, 1], [3, 0])[1].get("ok")
                s2 = move([5, 0], [4, 1])[1].get("ok")
                s3, j3 = move([3, 0], [2, 1])
                out["backward_man_move"] = {"setup_ok": [s1, s2], "status": s3, "ok": j3.get("ok")}
            if defect in (None, "P1"):
                status, body = http("GET", base + "/api/new")
                gid = json.loads(body).get("id")
                a = move([2, 1], [3, 2])[1].get("ok")
                b = move([5, 4], [4, 3])[1].get("ok")
                _s, j = move([3, 2], [5, 4])
                board = j.get("board") or []
                out["capture"] = {"setup_ok": [a, b], "jump_ok": j.get("ok"),
                                  "jumped_square_after": board[4][3] if len(board) > 4 else "?"}
    return out


def plant_check(cwd, build, defect, label):
    """Start the product, check GET / and title, parse the page script, probe behaviour; stop the product."""
    cfg = BUILDS[build]
    port = free_port()
    env = dict(os.environ)
    env.pop("NODE_TEST_CONTEXT", None)
    env["PORT"] = str(port)
    log_path = os.path.join(CHECKS, f"{label}-server.log")
    rec = {"build": build, "defect": defect, "label": label, "port": port}
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.Popen([NODE, "server.js"], cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            status, body = None, ""
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                status, body = http("GET", f"http://127.0.0.1:{port}/")
                if status is not None:
                    break
                time.sleep(0.15)
            rec["get_root_status"] = status
            rec["title_ok"] = cfg["title"] in body
            scripts = re.findall(r"<script[^>]*>(.*?)</script>", body, re.DOTALL)
            js_path = os.path.join(CHECKS, f"{label}-page.js")
            with open(js_path, "w", encoding="utf-8") as fh:
                fh.write("\n;\n".join(scripts))
            chk = subprocess.run([NODE, "--check", js_path], check=False, capture_output=True, text=True)
            rec["page_scripts"] = len(scripts)
            rec["page_script_parses"] = chk.returncode == 0
            rec["page_script_check_err"] = chk.stderr.strip()[:300]
            if defect in (None, "P1", "P2", "P3", "P4"):
                rec["probe"] = behaviour_probe(f"http://127.0.0.1:{port}", build, defect)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    rec["leftovers_after_check"] = {str(k): v for k, v in stop_leftovers(f"after plant check {label}").items()}
    rec["ok"] = bool(rec["get_root_status"] == 200 and rec["title_ok"] and rec["page_script_parses"])
    append_jsonl(PLANT_CHECKS, rec)
    print(f"  check {label}: GET / {rec['get_root_status']} title_ok={rec['title_ok']} "
          f"script_parses={rec['page_script_parses']} probe={rec.get('probe')}", flush=True)
    return rec


def apply_plant(dst, build, defect):
    for rel, pattern, repl, count in PLANTS[build][defect]:
        path = os.path.join(dst, rel)
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        found = len(re.findall(pattern, text, re.DOTALL))
        if found != count:
            raise SystemExit(f"{build} {defect}: pattern in {rel} matched {found} times, expected {count}")
        text = re.sub(pattern, lambda _m, r=repl: r, text, flags=re.DOTALL)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)


def write_patch(build, defect, dst):
    patch = os.path.join(PATCHES, f"{build}-{defect}.diff")
    res = subprocess.run(["diff", "-ruN", os.path.relpath(os.path.join(PRISTINE, build), HERE),
                          os.path.relpath(dst, HERE)], check=False, cwd=HERE, capture_output=True, text=True)
    with open(patch, "w", encoding="utf-8") as fh:
        fh.write(res.stdout)
    return patch


def baseline():
    for build in BUILDS:
        dst = os.path.join(WORK, "baseline", build)
        copy_build(os.path.join(PRISTINE, build), dst)
        print(f"== baseline {build}", flush=True)
        plant_check(dst, build, None, f"{build}-baseline")
        run_all_measures(dst, build, "baseline", "baseline")


def plants(selected):
    for build in selected:
        for n in range(1, 11):
            defect = f"P{n}"
            dst = os.path.join(WORK, "plants", f"{build}-{defect}")
            if os.path.exists(dst):
                raise SystemExit(f"{dst} exists; plants are never reused")
            copy_build(os.path.join(PRISTINE, build), dst)
            apply_plant(dst, build, defect)
            write_patch(build, defect, dst)
            note = SUPPLEMENTARY_NA.get((build, defect))
            print(f"== {build} {defect}{' (supplementary, n/a)' if note else ''}", flush=True)
            chk = plant_check(dst, build, defect, f"{build}-{defect}")
            if not chk["ok"]:
                print(f"  PLANT CHECK FAILED for {build} {defect}; measures not run", flush=True)
                continue
            run_all_measures(dst, build, defect, "plant")


def probe_pages():
    """Run probe.js (independent real-Chrome check that page plants are live) on baseline and P5..P10."""
    out_path = os.path.join(HERE, "page-probes.jsonl")
    for build in BUILDS:
        targets = [("baseline", os.path.join(WORK, "baseline", build))]
        targets += [(f"P{n}", os.path.join(WORK, "plants", f"{build}-P{n}")) for n in range(5, 11)]
        for label, folder in targets:
            run_id = now_id()
            tmpdir = os.path.join(TMP, f"probe-{run_id}")
            os.makedirs(tmpdir)
            env = dict(os.environ)
            env.pop("NODE_TEST_CONTEXT", None)
            env["TMPDIR"] = tmpdir + "/"
            try:
                res = subprocess.run([NODE, os.path.join(HERE, "probe.js"), build, folder, label, tmpdir],
                                     check=False, cwd=folder, env=env, capture_output=True, text=True, timeout=120)
                line = res.stdout.strip().splitlines()[-1] if res.stdout.strip() else json.dumps(
                    {"build": build, "label": label, "error": res.stderr[-300:]})
            except subprocess.TimeoutExpired:
                line = json.dumps({"build": build, "label": label, "error": "probe timeout"})
            rec = json.loads(line)
            rec["leftovers"] = {str(k): v for k, v in stop_leftovers(f"after probe {build} {label}").items()}
            append_jsonl(out_path, rec)
            print(json.dumps(rec)[:400], flush=True)


def main():
    for d in (WORK, TMP, LOGS, PATCHES, CHECKS):
        os.makedirs(d, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "baseline":
        baseline()
    elif cmd == "plants":
        plants(sys.argv[2:] or list(BUILDS))
    elif cmd == "probe":
        probe_pages()
    elif cmd == "sweep":
        print(stop_leftovers("manual sweep"))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
