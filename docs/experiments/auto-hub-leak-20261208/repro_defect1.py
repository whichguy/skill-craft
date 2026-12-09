#!/usr/bin/env python3
"""Reproduce defect 1: an auto hub whose runs cannot be read never stops.

Starts a hub exactly as ``ensure_viewer()`` does (``--serve --auto --lock-viewer --state-home``, cwd ``/``, own
session) from a temporary copy of the ShipLoop package, with a temporary state home holding one active run.  Then it
deletes part of what a test file deletes and watches the hub past ``--idle-timeout`` and the 20 s ``auto_grace``.

usage: repro_defect1.py <worktree> <variant> <base-dir> [idle-timeout] [watch-seconds]
variant: runs (control: delete the run folder only), state (delete the state home only),
         package (delete the package copy only), all (delete run folder, package copy and state home)
"""
from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

worktree = Path(sys.argv[1])
variant = sys.argv[2]
base = Path(sys.argv[3]).resolve()
idle = sys.argv[4] if len(sys.argv) > 4 else "8"
watch_seconds = float(sys.argv[5]) if len(sys.argv) > 5 else 45.0
# "early": delete as soon as the hub is listening, before any /api/runs request or watchdog tick (as a test that ends
# within a second of `init` does); "late": first let the hub read its runs.
timing = sys.argv[6] if len(sys.argv) > 6 else "late"
base.mkdir(parents=True)
log_path = base.parent / f"defect1-{base.name}.log.txt"
log = open(log_path, "w")


def say(text: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {variant}: {text}"
    print(line, flush=True)
    log.write(line + "\n")
    log.flush()


package = base / "relocated package"
shutil.copytree(worktree / "skills/shiploop", package, ignore=shutil.ignore_patterns("__pycache__"))
xdg = base / "skill-craft-suite-state-repro"
xdg.mkdir()
state_home = xdg / "shiploop"
repo = base / "product with spaces"
repo.mkdir()
subprocess.run(["git", "init", "-q", str(repo)], check=True)
run = repo / ".shiploop"
env = {k: v for k, v in os.environ.items()
       if k not in ("SHIPLOOP_STATE_HOME", "SHIPLOOP_KEEPALIVE_HOME", "UNTIL_LOOP_STATE_DIR")}
env.update(XDG_STATE_HOME=str(xdg), PYTHONDONTWRITEBYTECODE="1")
init = subprocess.run([sys.executable, str(package / "scripts/shiploop"), "init", "--repo", str(repo),
                       "--run-dir", str(run), "--prompt", "Hub lifecycle reproduction"],
                      cwd=repo, env={**env, "SHIPLOOP_PROGRESS": "off"}, capture_output=True, text=True, timeout=60)
assert init.returncode == 0, init.stderr
say(f"init exit 0; registry entries: {sorted(p.name for p in (state_home / 'registry').glob('*.json'))}")

command = [sys.executable, "-B", str((package / "scripts/shiploop_progress.py").resolve()), "--serve",
           "--interval", "2.0", "--idle-timeout", idle, "--state-home", str(state_home), "--lock-viewer", "--auto"]
stderr_path = base.parent / f"defect1-{base.name}.hub-stderr.txt"
hub = subprocess.Popen(command, cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=open(stderr_path, "w"), start_new_session=True, close_fds=True, env=env)
started = time.monotonic()
say(f"hub pid {hub.pid}: {' '.join(command)}")
port = None
deadline = time.monotonic() + 10
while time.monotonic() < deadline and port is None:
    try:
        info = json.loads((state_home / "viewer.json").read_text())
        if info.get("pid") == hub.pid:
            port = int(info["port"])
    except (OSError, ValueError):
        pass
    time.sleep(.1)
assert port is not None, "hub did not publish viewer.json"


def api_runs() -> str:
    try:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        t0 = time.monotonic()
        conn.request("GET", "/api/runs")
        response = conn.getresponse()
        body = response.read()
        conn.close()
        if response.status != 200:
            return f"HTTP {response.status}"
        payload = json.loads(body)
        return f"HTTP 200 counts={payload['counts']}"
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {exc} after {time.monotonic() - t0:.3f}s"


if timing == "late":
    say(f"port {port}; before deletion /api/runs -> {api_runs()}")
    # Let the watchdog tick at least once on good readings, as a hub does during a long test.
    time.sleep(6)
else:
    say(f"port {port}; deleting at once, before any reading of the runs")
say(f"t+{time.monotonic() - started:.1f}s alive={hub.poll() is None}; deleting ({variant})")
if variant in ("runs", "all"):
    shutil.rmtree(repo)
if variant in ("package", "all"):
    shutil.rmtree(package)
if variant in ("state", "all"):
    shutil.rmtree(xdg)
deleted_at = time.monotonic()
stopped_at = None
while time.monotonic() - deleted_at < watch_seconds:
    time.sleep(5)
    alive = hub.poll() is None
    if not alive and stopped_at is None:
        stopped_at = time.monotonic()
        say(f"t+{stopped_at - started:.1f}s hub EXITED code {hub.returncode} "
            f"({stopped_at - deleted_at:.1f}s after deletion)")
        break
    say(f"t+{time.monotonic() - started:.1f}s alive={alive} /api/runs -> {api_runs()}")
if hub.poll() is None:
    say(f"RESULT: still running {time.monotonic() - deleted_at:.0f}s after deletion "
        f"(idle-timeout {idle}s, auto_grace 20s); stopping my own hub pid {hub.pid} with SIGTERM")
    hub.send_signal(signal.SIGTERM)
    try:
        hub.wait(timeout=10)
    except subprocess.TimeoutExpired:
        hub.kill()
        hub.wait(timeout=5)
    say(f"hub pid {hub.pid} exit code after SIGTERM: {hub.returncode}")
else:
    say(f"RESULT: stopped on its own, exit code {hub.returncode}")
shutil.rmtree(base, ignore_errors=True)
