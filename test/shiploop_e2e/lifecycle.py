#!/usr/bin/env python3
"""What a case's run owns: the leases it takes before a host starts, the process groups it starts, and how it gives them back
(SPEC "The resource lifecycle", build step 7; R19 and R20 of the final verdict).

A run appends what it owns to ``<output>/resources.jsonl`` as it goes, so a harness that is killed still leaves the list: on
2026-10-09 a Grok host worked for 28 minutes after its harness died of a SIGTERM, and ShipLoop's progress observer outlived
two stopped runs (2026-10-18, chess run 5 on 2026-10-24) until it was ended by hand. Stopping and disposing are separate:

* ``cleanup`` stops the recorded groups that are still alive, each only while its leader keeps the creation identity the
  ledger holds (pid, group and ``ps`` start time), never by name. It first adopts ShipLoop's progress observer by the pid its
  own record names. It is idempotent and deletes no file.
* ``dispose`` removes the heavy folders only with clean recorded before/after fingerprints that match on HEAD/tree and, when
  ``work/`` still exists as a real directory, after its live clean fingerprint matches the recorded after state. The logs
  and a verified bundle stay.

A lease (``take``) is an exclusive ``flock`` on a file in one folder for the machine, so two runs never hold one platform or
one fixed port at once, and the kernel gives it back on any death. ``orphans`` and ``disk`` are refusals made before a host
starts; ``contention`` records the live runs on the same host and model, which cannot be leased.

Nothing here is a verdict. A process table that cannot be read raises ``listeners.Unobserved``, which a caller records as
not observed, never as none.

    python3 test/shiploop_e2e/lifecycle.py cleanup <output>
    python3 test/shiploop_e2e/lifecycle.py dispose <output>
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import delivery  # noqa: E402
import environment  # noqa: E402
import listeners  # noqa: E402
import runrecord  # noqa: E402

LEDGER = "resources.jsonl"
LEASES_ENV = "SHIPLOOP_E2E_LEASES"
# Free space a case's run needs on its output's file system. Basis (SPEC): 97 run folders under ~/e2e-runs on 2026-10-26, median
# 22 MB, largest 675 MB (chess run 5b, its throwaway home most of it); this is about three times the largest.
HEADROOM_PER_RUN = 2 * 1024 ** 3
# The folders dispose removes; everything else (the records, the logs, the delivery bundle) stays.
HEAVY = ("work", "home", "marketplace", "build", "quality")
LOGS = ("events.jsonl", "stderr.txt", "timeline.jsonl")
DATA_DIRECTORIES = {"work": "the delivered tree", "home": "the host's throwaway home", "marketplace": "the marketplace install",
                    "build": "the plugin build under test", "platform": "the platform's snapshot and guard logs",
                    "quality": "the delivered-quality copy", "delivery": "the delivery bundle",
                    ".shiploop-runs": "ShipLoop's run folders and worktrees"}
OBSERVER_RECORD = "progress-observer.json"  # shiploop_progress.STATUS: the observer writes its pid and instance id here
# ShipLoop's run directories in an output folder: an external workspace root beside the repository, or inside it.
RUN_DIR_GLOBS = (".shiploop-runs/*/run", "work/.shiploop")
GRACE_SECONDS = listeners.GRACE_SECONDS  # after SIGTERM a group gets this long before SIGKILL
FORCE_SECONDS = listeners.FORCE_SECONDS
POLL_SECONDS = listeners.POLL_SECONDS
OBSERVER_SETTLE_SECONDS = 5.0  # how long cleanup waits for an observer whose starter is still running to become an orphan

_WRITE = threading.Lock()  # suite cases run in threads of one harness; each appends to its own ledger, but one lock is enough
STARTUP_ROLES = ("hosted-runner", "host")
_WAIT_FOR_REGISTRATION = """
import os, sys
pipe, lock = map(int, sys.argv[1:3])
os.set_inheritable(lock, False)
if os.read(pipe, 1) != b'G':
    sys.exit(125)
os.close(pipe)
os.execvp(sys.argv[3], sys.argv[3:])
"""


class Refused(SystemExit):
    """A resource conflict found before a host started: nothing was started. A SystemExit, so a run that meets one ends with
    its message, and a suite can catch it and go on with its other cases."""


# ---------------------------------------------------------------- the process table

def _ps(argv: list[str], *, allow_missing_pid: bool = False) -> str:
    """One read-only ps call in the C locale (``lstart`` is then one fixed shape). Raises Unobserved as listeners._run does."""
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=listeners.LSOF_TIMEOUT, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, LC_ALL="C", LANG="C"))
    except FileNotFoundError:
        raise listeners.Unobserved("ps not found") from None
    except subprocess.TimeoutExpired:
        raise listeners.Unobserved(f"ps timed out after {listeners.LSOF_TIMEOUT}s") from None
    except (OSError, UnicodeError) as exc:
        raise listeners.Unobserved(f"ps could not run: {exc}") from None
    if allow_missing_pid and done.returncode == 1 and not (done.stdout or done.stderr):
        return ""
    if done.returncode != 0:
        raise listeners.Unobserved(f"ps exited {done.returncode}")
    if done.stderr or not done.stdout.endswith("\n"):
        raise listeners.Unobserved("ps returned an incomplete process table")
    return done.stdout


def table(pids=None) -> dict[int, dict]:
    """pid -> ``{pid, ppid, pgid, started, command}`` for every process, or for ``pids`` only. ``started`` is ps's ``lstart``
    (``Mon Oct 26 10:49:51 2026``): with the pid and the group it is the creation identity this module compares."""
    pids = sorted(set(pids)) if pids is not None else None
    if pids == []:
        return {}
    text = _ps(["ps", "-ww", "-o", "pid=,ppid=,pgid=,lstart=,command=",
                *(["-p", ",".join(map(str, pids))] if pids else ["-ax"])],
               allow_missing_pid=pids is not None and len(pids) == 1)
    rows = {}
    for line in text.splitlines():
        parts = line.split(None, 8)
        if len(parts) < 8 or not all(part.isascii() and part.isdecimal() for part in parts[:3]):
            raise listeners.Unobserved("ps returned a malformed process row")
        pid, ppid, pgid = map(int, parts[:3])
        started = " ".join(parts[3:8])
        if pid in rows or not re.fullmatch(r"[A-Z][a-z]{2} [A-Z][a-z]{2} [0-9]{1,2} [0-9]{2}:[0-9]{2}:[0-9]{2} [0-9]{4}", started):
            raise listeners.Unobserved("ps returned an invalid process identity")
        rows[pid] = {"pid": pid, "ppid": ppid, "pgid": pgid, "started": started,
                     "command": parts[8] if len(parts) > 8 else ""}
    if pids is None and os.getpid() not in rows:
        # A full inventory must include the process taking it, even if a truncated prefix parses.
        raise listeners.Unobserved("ps process table omitted the caller")
    return rows


def same_leader(recorded: dict | None, now: dict | None) -> bool:
    """Whether the process ``now`` is the leader the ledger recorded: same pid, group and start time (the command may change
    by exec, so it is not compared)."""
    return bool(recorded and now) and all(recorded.get(key) == now.get(key) for key in ("pid", "pgid", "started"))


# ---------------------------------------------------------------- the ledger

def record(out, kind: str, *, durable: bool = False, **fields) -> dict:
    """Append one row to the run's ledger. Raises OSError where it cannot be written; callers that must not fail catch it."""
    row = {"kind": kind, "at": round(time.time(), 3), **fields}
    with _WRITE, open(Path(out) / LEDGER, "a") as handle:
        handle.write(json.dumps(row) + "\n")
        if durable:
            handle.flush()
            os.fsync(handle.fileno())
            fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
    return row


def rows(out, *, strict: bool = False) -> list[dict]:
    """The ledger's rows; a line that is not a JSON object (a write cut by a kill) is passed over."""
    try:
        text = (Path(out) / LEDGER).read_text(errors="strict" if strict else "replace")
    except OSError:
        if strict:
            raise
        return []
    if strict:
        if not text.endswith("\n"):
            raise ValueError("incomplete resource ledger")
        found = [json.loads(line) for line in text.splitlines()]
        if not all(isinstance(row, dict) and isinstance(row.get("kind"), str) for row in found):
            raise ValueError("invalid resource ledger")
        return found
    found = []
    for line in text.splitlines():
        with contextlib.suppress(ValueError):
            row = json.loads(line)
            if isinstance(row, dict):
                found.append(row)
    return found


def own(out, pid: int, role: str, *, durable: bool = False) -> dict | None:
    """Record the group ``pid`` leads, just started for this run, with its leader's creation identity. Never raises: a leader
    ps cannot see is recorded with the reason (cleanup never signals a group without an identity), and a ledger that cannot
    be written returns None."""
    try:
        leader = table([pid]).get(pid)
        reason = None if leader else "ps did not list the leader (it ended at once)"
    except listeners.Unobserved as exc:
        leader, reason = None, str(exc)
    try:
        return record(out, "group", durable=durable, id=f"{pid}@{time.time():.6f}", pgid=pid, role=role, leader=leader,
                      **({"reason": reason} if reason else {}))
    except OSError:
        return None


def startup_lock(state, role):
    return Path(state) / f"{role}.startup.lock"


def initialize_startup(state):
    for role in STARTUP_ROLES:
        with startup_lock(state, role).open("xb"):
            pass
    record(state, "startup-protocol", durable=True)


def startups_clear(state):
    """Check for a live startup shim, including one whose parent died before recording its PID."""
    try:
        for role in STARTUP_ROLES:
            with startup_lock(state, role).open("rb") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def spawn_registered(state, role, argv, *, mirror=None, **kwargs):
    """Start a separate session that can exec only after its identity is durable."""
    with startup_lock(state, role).open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        read_fd, write_fd = os.pipe()
        process = None
        released = False
        try:
            process = subprocess.Popen(
                [sys.executable, "-I", "-S", "-B", "-c", _WAIT_FOR_REGISTRATION,
                 str(read_fd), str(lock.fileno()), *argv],
                pass_fds=(read_fd, lock.fileno()), start_new_session=True, **kwargs)
            group = own(state, process.pid, role, durable=True)
            if not group or not group["leader"] or group["leader"]["pgid"] != process.pid:
                raise RuntimeError("could not durably register the startup process group")
            if mirror is not None:
                record(mirror, "group", durable=True, **{
                    key: group[key] for key in ("id", "pgid", "role", "leader")
                })
            os.write(write_fd, b"G")
            released = True
            return process, group
        finally:
            os.close(read_fd)
            os.close(write_fd)
            if not released and process is not None:
                # The private session may already have received the byte if a
                # signal interrupted os.write after the write took effect.
                listeners.end_group(process.pid)
                process.wait()
                if process.stdout is not None:
                    process.stdout.close()


def ended(out, group: dict | None, how: str, **detail) -> None:
    """Record that a recorded group is over (``how``: why). Never raises."""
    if group:
        with contextlib.suppress(OSError):
            record(out, "ended", id=group["id"], pgid=group["pgid"], role=group.get("role"), how=how, **detail)


def open_groups(out) -> list[dict]:
    """The recorded groups with no ``ended`` row: the ones a cleanup still has to look at."""
    found = rows(out)
    closed = {row.get("id") for row in found if row.get("kind") == "ended"}
    return [row for row in found if row.get("kind") == "group" and row.get("id") not in closed]


class Recorded:
    """The live-group set a phase registers its children in (``run.LIVE_HOST_GROUPS``, so a signal still ends them), that also
    records each group in the run's ledger as it is added and ended. Only ``add`` and ``discard`` are used (quality.start and
    quality.finish)."""

    def __init__(self, groups: set, out, role: str):
        self.groups, self.out, self.role, self.rows = groups, out, role, {}

    def add(self, pid: int) -> None:
        self.groups.add(pid)
        self.rows[pid] = own(self.out, pid, self.role)

    def discard(self, pid: int) -> None:
        self.groups.discard(pid)
        ended(self.out, self.rows.pop(pid, None), "reaped by the harness")


def record_directories(out, host: str | None, work) -> None:
    """Record the run's data directories: those under the output folder, and the one a Claude host keeps outside it (Claude
    Code names its per-project folder after the working directory, every character but a letter or digit made '-')."""
    out = Path(out)
    found = [{"path": name, "role": role} for name, role in DATA_DIRECTORIES.items() if (out / name).exists()]
    if host == "claude":
        outside = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(work))
        found.append({"path": environment._home(outside), "role": "the Claude host's session logs", "outside_output": True,
                      "exists": outside.is_dir()})
    with contextlib.suppress(OSError):
        record(out, "directories", directories=found)


# ---------------------------------------------------------------- ShipLoop's progress observer

VIEWER_RECORD = "home/.local/state/shiploop/viewer.json"


def _flag(words: list[str], name: str) -> str | None:
    prefix = name + "="
    for idx, word in enumerate(words):
        if word == name and idx + 1 < len(words):
            return words[idx + 1]
        if word.startswith(prefix):
            return word[len(prefix):]
    return None


def viewer_records(folder) -> list[Path]:
    """The isolated ``viewer.json`` record under an E2E output folder when present."""
    candidate = Path(folder) / VIEWER_RECORD
    return [candidate] if candidate.is_file() else []


def _viewer_row(path: Path, now: dict[int, dict]) -> dict | None:
    """The live auto-managed viewer process named by ``viewer.json`` under ``out/home``, else None."""
    try:
        found = json.loads(path.read_text())
        pid = int(found["pid"])
        if found.get("managed_by") != "auto":
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    row = now.get(pid)
    if not row:
        return None
    try:
        words = shlex.split(row["command"])
    except ValueError:
        words = row["command"].split()
    state_home = _flag(words, "--state-home")
    if "--serve" not in words or "--auto" not in words or not state_home:
        return None
    if os.path.realpath(state_home) != os.path.realpath(path.parent):
        return None
    return row


def viewer(path: Path, now: dict[int, dict]) -> dict | None:
    """The live orphaned auto-viewer (ppid 1, pgid == pid) a ``viewer.json`` names, or None."""
    row = _viewer_row(path, now)
    if not row or row["ppid"] != 1 or row["pgid"] != row["pid"]:
        return None
    return row


def observer_records(folder) -> list[Path]:
    """The progress-observer records of ShipLoop runs in an output folder (the two run-directory layouts)."""
    folder = Path(folder)
    return sorted(path for pattern in RUN_DIR_GLOBS for path in folder.glob(f"{pattern}/{OBSERVER_RECORD}"))


def _observer_row(path: Path, now: dict[int, dict]) -> dict | None:
    """The live process a progress-observer record names, or None: its command line must carry the record's instance id and run
    directory (shiploop_progress.start passes both). Says nothing about whose child it is."""
    try:
        found = json.loads(path.read_text())
        pid, instance = int(found["pid"]), str(found["instance"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    row = now.get(pid)
    if not row:
        return None
    words = row["command"].split()
    run_dir = _flag(words, "--run-dir")
    if _flag(words, "--instance") != instance or not run_dir or os.path.realpath(run_dir) != os.path.realpath(path.parent):
        return None
    return row


def observer(path: Path, now: dict[int, dict]) -> dict | None:
    """The live observer a record names, or None. Accepted only while it is an orphan (parent pid 1: the ShipLoop command that
    started it has exited, so it is no one's foreground watch) and leads its own group."""
    row = _observer_row(path, now)
    if not row or row["ppid"] != 1 or row["pgid"] != row["pid"]:
        return None
    return row


def own_observer_records(folder) -> list[Path]:
    """The observer records of this run's own folder: the two default layouts, plus the run directory of any state.md under the
    folder (a model may pass `--run-dir` anywhere in it). The orphan scan of other folders keeps to the two layouts, since it
    would otherwise walk every earlier run's product tree."""
    folder = Path(folder)
    found = set(observer_records(folder))
    try:
        entries = sorted(folder.iterdir())
    except OSError:
        return sorted(found)
    for entry in entries:
        if entry.name in ("home", "build") or not entry.is_dir():
            continue
        with contextlib.suppress(OSError):
            for state in entry.rglob("state.md"):
                if (state.parent / OBSERVER_RECORD).is_file():
                    found.add(state.parent / OBSERVER_RECORD)
    return sorted(found)


def adopt_observers(out, now: dict[int, dict]) -> list[dict]:
    """Record, as groups of role ``observer`` or ``viewer``, live ShipLoop observers/auto-viewers not yet in ledger."""
    known = {(row.get("pgid"), (row.get("leader") or {}).get("started")) for row in rows(out) if row.get("kind") == "group"}
    adopted = []
    for path in own_observer_records(out):
        row = observer(path, now)
        if row and (row["pgid"], row["started"]) not in known:
            with contextlib.suppress(OSError):
                adopted.append(record(out, "group", id=f"{row['pid']}@{time.time():.6f}", pgid=row["pgid"], role="observer",
                                      leader=row, record=path.relative_to(Path(out)).as_posix()))
    for path in viewer_records(out):
        row = viewer(path, now)
        if row and (row["pgid"], row["started"]) not in known:
            with contextlib.suppress(OSError):
                adopted.append(record(out, "group", id=f"{row['pid']}@{time.time():.6f}", pgid=row["pgid"], role="viewer",
                                      leader=row, record=path.relative_to(Path(out)).as_posix()))
    return adopted


def settle_observers(out) -> list[dict]:
    """Adopt this run's observers and auto-viewers, waiting up to OBSERVER_SETTLE_SECONDS if starter is still running."""
    end = time.monotonic() + OBSERVER_SETTLE_SECONDS
    adopted: list[dict] = []
    while True:
        now = table()
        adopted += adopt_observers(out, now)
        waiting = [path for path in own_observer_records(out) if (row := _observer_row(path, now)) and row["ppid"] != 1]
        waiting += [path for path in viewer_records(out) if (row := _viewer_row(path, now)) and row["ppid"] != 1]
        if not waiting or time.monotonic() >= end:
            return adopted
        time.sleep(POLL_SECONDS)


# ---------------------------------------------------------------- stopping

def _members(pgid: int, now: dict[int, dict]) -> list[dict]:
    return [row for row in now.values() if row["pgid"] == pgid]


def _named(row: dict) -> dict:
    return {"pid": row["pid"], "command": row["command"][:200]}


def _signal_group(pgid: int, number: int) -> None:
    listeners.signal_adopted_group(pgid, number)  # the harness's group signals all live in listeners.py (S-12)


def group_absent(pgid: int) -> bool:
    """Confirm group absence with the kernel. Signal zero does not deliver a signal."""
    if pgid <= 1:
        return False
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    except OSError:
        return False
    return False


def stop(group: dict, *, verify_absence: bool = False) -> tuple[str, dict]:
    """Stop one recorded group if, and only if, it is still the one recorded: ``(how, detail)``.

    ``how`` is ``stopped`` (``ended_by`` SIGTERM or SIGKILL), ``survived`` (still there after SIGKILL), ``gone`` (nothing
    left in the group), ``reused`` (the pid now names another process: not signalled), ``unverified`` (the leader is gone, or
    was never seen, and processes remain in the group: not signalled, listed) or ``protected`` (the group holds this process or
    an ancestor). A leader that is this process's unreaped child is ended by ``listeners.end_group``, the exact path. Between
    the identity check and each signal the group is never seen empty, and a group number is not reused while the group has a
    member, so a signal reaches only the group that was checked. With verify_absence, a missing group must also
    be absent from the kernel before it is considered gone or stopped. Raises Unobserved."""
    pgid, leader = group["pgid"], group.get("leader")

    def finished(how, **detail):
        if verify_absence and not group_absent(pgid):
            return "unverified", {"members": [], "reason": "kernel did not confirm group absence"}
        return how, detail

    if pgid <= 1:
        return "protected", {"members": []}
    now = table()
    members = _members(pgid, now)
    current = now.get(pgid)
    if not members:
        return finished("gone")
    if current is not None and leader and not same_leader(leader, current):
        if not verify_absence or current["pgid"] == pgid:
            return "reused", {"now": _named(current)}
        current = None
    if not leader or current is None:
        return "unverified", {"members": [_named(row) for row in members],
                              "reason": "the leader was never seen" if not leader else "the leader is gone"}
    if any(row["pid"] in listeners.protected_pids() for row in members):
        return "protected", {"members": [_named(row) for row in members]}
    if listeners.unreaped(pgid) is not None:
        listeners.end_group(pgid)  # SIGKILL; the Popen that started it reaps it
        return finished("stopped", ended_by="SIGKILL", members=len(members))
    for name, number, wait in (("SIGTERM", signal.SIGTERM, GRACE_SECONDS), ("SIGKILL", signal.SIGKILL, FORCE_SECONDS)):
        _signal_group(pgid, number)
        end = time.monotonic() + wait
        while time.monotonic() < end:
            time.sleep(POLL_SECONDS)
            if not _members(pgid, table()):
                return finished("stopped", ended_by=name, members=len(members))
    return "survived", {"members": [_named(row) for row in _members(pgid, table())]}


def cleanup(out, *, verify_absence: bool = False) -> dict:
    """Stop what the run's ledger says it owns and is still alive (ShipLoop's observer adopted first), and record each group's
    end. Idempotent: a group with an ``ended`` row is not looked at again, so a second cleanup changes nothing. Deletes no
    file. Returns ``{observed: True, stopped, survived, gone, reused, unverified, protected}`` (each a list) or
    ``{observed: False, reason}``."""
    out = Path(out)
    found: dict = {"observed": True, "stopped": [], "survived": [], "gone": [], "reused": [], "unverified": [], "protected": []}
    try:
        settle_observers(out)
        for group in open_groups(out):
            how, detail = stop(group, verify_absence=verify_absence)
            entry = {"pgid": group["pgid"], "role": group.get("role"),
                     "command": ((group.get("leader") or {}).get("command") or "")[:200], **detail}
            found[how].append(entry)
            if verify_absence and how not in {"gone", "stopped", "reused"}:
                raise listeners.Unobserved(f"could not verify clearance of process group {group['pgid']}")
            if how != "survived":  # a survivor stays open, so a later cleanup (or the orphan refusal) sees it again
                ended(out, group, how, **detail)
    except listeners.Unobserved as exc:
        return {"observed": False, "reason": str(exc), **{key: value for key, value in found.items() if value and key != "observed"}}
    return found


def cleanup_line(record_: dict | None) -> str | None:
    """The one printed line for a cleanup that stopped, could not stop or could not see something; None when it found nothing."""
    if not record_:
        return None
    parts = [f"stopped {item['role']} group {item['pgid']} by {item['ended_by']}" for item in record_.get("stopped") or []]
    parts += [f"could not stop {item['role']} group {item['pgid']}" for item in record_.get("survived") or []]
    parts += [f"left {len(item['members'])} process(es) of {item['role']} group {item['pgid']} alone ({item['reason']})"
              for item in record_.get("unverified") or []]
    if not record_.get("observed", True):
        parts.append(f"not observed: {record_.get('reason')}")
    return "  cleanup   " + "; ".join(parts) if parts else None


# ---------------------------------------------------------------- refusals before a host starts

def orphans(root, own_out=None) -> list[dict]:
    """The recorded groups and observers of runs under ``root`` (``own_out`` aside) whose harness is not alive and whose
    leader still has its recorded identity: what a cleanup of that run would stop. Raises Unobserved."""
    mine = os.path.realpath(own_out) if own_out else None
    candidates = []
    for folder in environment.run_folders(root) if Path(root).is_dir() else []:
        if os.path.realpath(folder) == mine:
            continue
        groups, records, vrecords = open_groups(folder), observer_records(folder), viewer_records(folder)
        if (groups or records or vrecords) and not listeners.case_alive(folder):
            candidates.append((folder, groups, records, vrecords))
    if not candidates:
        return []
    now = table()
    found = []
    for folder, groups, records, vrecords in candidates:
        seen = set()
        for group in groups:
            row = now.get(group["pgid"])
            if same_leader(group.get("leader"), row):
                seen.add(row["pid"])
                found.append({"output": str(folder), "role": group.get("role"), **_named(row)})
        for path in records:
            row = observer(path, now)
            if row and row["pid"] not in seen:
                seen.add(row["pid"])
                found.append({"output": str(folder), "role": "observer", **_named(row)})
        for path in vrecords:
            row = viewer(path, now)
            if row and row["pid"] not in seen:
                found.append({"output": str(folder), "role": "viewer", **_named(row)})
    return found


def orphan_lines(root, own_out=None) -> list[str]:
    """One refusal line per orphan; a table that cannot be read prints a note and refuses nothing (as the stale-listener check)."""
    try:
        found = orphans(root, own_out)
    except listeners.Unobserved as exc:
        print(f"orphan check skipped: {exc}", flush=True)
        return []
    return [f"pid {item['pid']} ({item['role']}: {item['command'][:120]}) belongs to {item['output']}, whose harness is not "
            f"running: stop it with `python3 {Path(__file__).resolve()} cleanup {item['output']}`" for item in found]


def disk(path, runs: int = 1) -> dict:
    """The free space on ``path``'s file system (the nearest folder that exists) against the headroom ``runs`` cases need."""
    place = Path(path).expanduser().absolute()
    while not place.exists() and place != place.parent:
        place = place.parent
    free = shutil.disk_usage(place).free
    need = HEADROOM_PER_RUN * max(1, runs)
    return {"path": environment._home(place), "free_bytes": free, "need_bytes": need, "ok": free >= need}


def disk_line(found: dict) -> str | None:
    """The refusal line for a disk below the headroom, None when there is room."""
    if found["ok"]:
        return None
    return (f"{found['free_bytes'] / 1024 ** 3:.1f} GB free on {found['path']}, below the {found['need_bytes'] / 1024 ** 3:.0f} GB "
            "headroom this invocation's cases need: free space, or run fewer cases at once")


def contention(out, host: str | None, model: str | None) -> dict:
    """The live harness runs under the runs root (``out`` aside), with the host and model each last launched on, and which share
    this run's: provider contention is observed, never reserved. Never raises."""
    try:
        root, mine = environment.runs_root(out), os.path.realpath(out)
        live = []
        for folder in environment.run_folders(root) if root.is_dir() else []:
            if os.path.realpath(folder) == mine or not listeners.case_alive(folder):
                continue
            launched = runrecord.launches(folder)
            last = launched[-1][1] if launched else {}
            live.append({"folder": environment._shown(folder, root), "host": last.get("host"), "model": last.get("model")})
    except Exception as exc:  # noqa: BLE001 - a record that cannot be made is reported, never raised
        return {"observed": False, "reason": " ".join(str(exc).split())[:200] or type(exc).__name__}
    return {"observed": True, "root": environment._home(root), "live_runs": live,
            "same_host": [run["folder"] for run in live if host and run["host"] == host],
            "same_model": [run["folder"] for run in live if model and run["model"] == model]}


# ---------------------------------------------------------------- leases

def leases_dir() -> Path:
    named = os.environ.get(LEASES_ENV)
    if named:
        return Path(named).expanduser()
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "shiploop-e2e" / "leases"


def platform_target_key(platform: dict | None) -> str | None:
    """The declared external target, independent of a run's metadata prefix."""
    if not platform:
        return None
    parts = [platform.get("kind") or "platform", platform.get("org")]
    return "platform-" + "-".join(str(part) for part in parts if part)


def lease_keys(platform: dict | None, ports=()) -> list[str]:
    """Lease the target and its legacy prefix key, plus declared fixed ports."""
    keys = []
    target = platform_target_key(platform)
    if target:
        keys.append(target)
        if platform.get("prefix"):
            keys.append(f"{target}-{platform['prefix']}")
    return keys + [f"port-{int(port)}" for port in sorted(set(ports or ()))]


def _file(key: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".lock"


def holder(key: str) -> dict | None:
    """What the harness that holds ``key`` wrote about itself, or None. Reads only."""
    try:
        found = json.loads((leases_dir() / _file(key)).read_text())
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) else None


def _same_file(descriptor: int, path: Path) -> bool:
    with contextlib.suppress(OSError):
        mine, there = os.fstat(descriptor), os.stat(path)
        return (mine.st_dev, mine.st_ino) == (there.st_dev, there.st_ino)
    return False


class Lease:
    """The leases one harness holds: each an open, exclusively locked file. ``close`` gives them back (``held`` lists of open
    files are closed by main's ``finally``)."""

    def __init__(self, about: dict):
        self.about = about
        self.held: list[tuple[str, int, Path]] = []
        self.out: Path | None = None
        self.notes: list[str] = []

    @property
    def keys(self) -> list[str]:
        return [key for key, _, _ in self.held]

    def _write(self, descriptor: int) -> None:
        data = json.dumps({**self.about, **({"output": str(self.out)} if self.out else {})}).encode()
        os.ftruncate(descriptor, 0)
        os.pwrite(descriptor, data, 0)

    def take(self, key: str) -> None:
        """Lock ``key``'s file, or raise Refused naming its holder. A file a release removed and replaced while this one opened
        it is not the lease: the lock is taken again on the file the path names now."""
        for _ in range(10):
            folder = leases_dir()
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / _file(key)
            try:
                descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
            except FileNotFoundError:  # a release removed the empty folder between the two calls
                continue
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(descriptor)
                held_by = holder(key) or {}
                raise Refused(f"{key} is leased by the harness of {held_by.get('output') or 'another run'} (pid "
                              f"{held_by.get('pid', '?')}, case {held_by.get('case', '?')}): it ends when that harness ends, "
                              "so wait for it or end that run") from None
            if not _same_file(descriptor, path):
                os.close(descriptor)
                continue
            self._write(descriptor)
            self.held.append((key, descriptor, path))
            return
        raise Refused(f"{key}: its lease file kept changing while it was taken; try again")

    def bind(self, out) -> None:
        """Name the run's output folder in each lease (taken before the folder existed) and record the leases in its ledger."""
        self.out = Path(out)
        for key, descriptor, _ in self.held:
            with contextlib.suppress(OSError):
                self._write(descriptor)
                record(self.out, "lease", key=key, folder=environment._home(leases_dir()))

    def close(self) -> None:
        """Give every lease back: remove its file while it is still locked (a harness that opened the old file finds it gone
        and opens the new one), then unlock it. Never raises."""
        for key, descriptor, path in reversed(self.held):
            with contextlib.suppress(OSError):
                if _same_file(descriptor, path):
                    os.unlink(path)
            with contextlib.suppress(OSError):
                os.close(descriptor)
            if self.out is not None:
                with contextlib.suppress(OSError):
                    record(self.out, "released", key=key)
        self.held = []
        folder = leases_dir()
        for empty in (folder, *(() if os.environ.get(LEASES_ENV) else (folder.parent,))):
            with contextlib.suppress(OSError):
                empty.rmdir()  # only when empty: leave the state home as it was


def take(keys, about: dict, ports=()) -> Lease:
    """Lease every key, all or none, and refuse when a declared port has a listener now (this user's processes; a table that
    cannot be read is a note, not a refusal). Raises Refused, with every lease of the attempt already given back."""
    lease = Lease(about)
    try:
        for key in sorted(set(keys)):
            lease.take(key)
        if ports:
            try:
                busy = [item for item in listeners.observe() if set(ports) & set(item.get("ports") or ())]
            except listeners.Unobserved as exc:
                busy = []
                lease.notes.append(f"port check skipped: {exc}")
            if busy:
                raise Refused("; ".join(f"port {','.join(map(str, sorted(set(ports) & set(item['ports']))))} is in use by pid "
                                        f"{item['pid']} {item['command']} (working directory {item.get('cwd')})"
                                        for item in busy) + ": the run's product would meet it, so no host is started")
    except BaseException:
        lease.close()
        raise
    return lease


# ---------------------------------------------------------------- evidence and disposal

def _clean_fingerprint(found) -> bool:
    if not isinstance(found, dict) or found.get("observed") is not True:
        return False
    if any(not isinstance(found.get(key), str) or not found[key].strip() for key in ("head", "tree")):
        return False
    status = found.get("status")
    return isinstance(status, list) and all(isinstance(line, str) for line in status) and not status


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)


def evidence(out) -> dict:
    """What disposal needs kept, and whether it is there: ``{complete, head, after, missing: [...]}``."""
    out = Path(out)
    missing = []
    try:
        result = json.loads((out / "result.json").read_text())
    except (OSError, ValueError):
        result = {}
        missing.append("result.json")
    if not isinstance(result, dict):
        result = {}
        if "result.json" not in missing:
            missing.append("result.json")
    snapshots = result.get("delivery")
    snapshots = snapshots if isinstance(snapshots, dict) else {}
    before = snapshots.get("before")
    after = snapshots.get("after")
    head = before.get("head") if isinstance(before, dict) else None
    if not isinstance(head, str) or not head.strip():
        missing.append("result.json delivery.before.head (the delivery's identity)")
    if not _clean_fingerprint(before):
        missing.append("result.json delivery.before (must be observed and clean)")
    if not _clean_fingerprint(after):
        missing.append("result.json delivery.after (must be observed and clean)")
    if _clean_fingerprint(before) and _clean_fingerprint(after) and (before["head"] != after["head"] or
                                                                       before["tree"] != after["tree"]):
        missing.append("result.json delivery.before and after HEAD/tree differ")
    missing += [name for name in LOGS if not (out / name).is_file()]
    bundle = out / "delivery" / "work.bundle"
    if not bundle.is_file():
        missing.append("delivery/work.bundle")
    elif _git("bundle", "verify", "-q", str(bundle)).returncode != 0:
        missing.append("delivery/work.bundle (git bundle verify failed)")
    elif isinstance(head, str) and head.strip() and not _bundle_holds(bundle, head):
        missing.append(f"delivery/work.bundle with the delivered head {head[:12]}")
    return {"complete": not missing, "head": head, "after": after, "missing": missing}


def _bundle_holds(bundle: Path, head: str) -> bool:
    """Whether the delivered head is in the bundle: a ref's tip, or else a commit of its history, read from a bare clone in a
    temporary folder that is removed."""
    if head in _git("bundle", "list-heads", str(bundle)).stdout.split():
        return True
    with tempfile.TemporaryDirectory(prefix="shiploop-e2e-bundle-") as scratch:
        if _git("clone", "-q", "--bare", str(bundle), scratch + "/clone").returncode != 0:
            return False
        return _git("--git-dir", scratch + "/clone", "cat-file", "-e", head + "^{commit}").returncode == 0


def _dispose_work_blocker(out: Path, kept: dict) -> str | None:
    work = out / "work"
    if not work.is_symlink() and work.exists():
        if not work.is_dir():
            return "work/ exists but is not a real directory: cannot verify it"
        current = delivery.fingerprint(work)
        after = kept["after"]
        if not _clean_fingerprint(current):
            reason = current.get("reason", "Git status is dirty or malformed") if isinstance(current, dict) else "malformed fingerprint"
            return f"work/ does not have an observed clean Git fingerprint ({reason})"
        if current["head"] != after["head"] or current["tree"] != after["tree"]:
            return "work/ no longer matches the recorded delivery.after HEAD/tree"
    return None


def dispose(out, parts=HEAVY) -> dict:
    """Remove the heavy folders of a run that is over, keeping its records, logs and delivery bundle. Refused (nothing removed)
    while a harness holds the case, while a recorded group is alive, or while the evidence is incomplete. Idempotent: a folder
    already gone is not an error. Returns ``{disposed: bool, removed, refused?, missing?}``."""
    out = Path(out)
    lock = listeners.hold_case(out)
    if lock is None:
        return {"disposed": False, "removed": [], "refused": f"a harness holds {out / listeners.LOCK_NAME}, or it cannot be taken"}
    try:
        try:
            alive = [group["pgid"] for group in open_groups(out) if same_leader(group.get("leader"), table([group["pgid"]]).get(group["pgid"]))]
        except listeners.Unobserved as exc:
            return {"disposed": False, "removed": [], "refused": f"the process table cannot be read ({exc})"}
        if alive:
            return {"disposed": False, "removed": [], "refused": f"recorded groups {alive} are alive: run cleanup first"}
        kept = evidence(out)
        if not kept["complete"]:
            return {"disposed": False, "removed": [], "refused": "the evidence is not complete", "missing": kept["missing"]}
        blocker = _dispose_work_blocker(out, kept)
        if blocker:
            return {"disposed": False, "removed": [], "refused": blocker}
        removed = []
        for name in parts:
            target = out / name
            if target.is_symlink() or not target.exists():
                continue
            shutil.rmtree(target)
            removed.append(name)
        with contextlib.suppress(OSError):
            record(out, "disposed", removed=removed, head=kept["head"])
        return {"disposed": True, "removed": removed, "head": kept["head"]}
    finally:
        lock.close()


def _dir_bytes(path: Path) -> int:
    if path.is_symlink():
        return 0
    if path.is_file():
        with contextlib.suppress(OSError):
            return path.stat().st_size
        return 0
    total = 0
    for entry in path.rglob("*"):
        if entry.is_symlink() or not entry.is_file():
            continue
        with contextlib.suppress(OSError):
            total += entry.stat().st_size
    return total


def prune(runs_root: Path, *, older_than_days: float = 7.0, apply: bool = False,
          parts=HEAVY, now: float | None = None) -> dict:
    """Inspect or dispose heavy folders of finished runs under ``runs_root`` older than ``older_than_days``.

    Dry-run by default (``apply=False``). When ``apply=True``, delegates each eligible run to ``dispose()``, which
    refuses active, locked, or incomplete runs and always preserves logs, records, and delivery bundles. Never removes
    Git worktrees, branches, or files outside ``HEAVY``.
    """
    root = Path(runs_root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"{root} is not a directory")
    if (isinstance(older_than_days, bool) or not isinstance(older_than_days, (int, float))
            or not math.isfinite(older_than_days) or older_than_days < 0):
        raise ValueError("older_than_days must be a finite non-negative number")
    if now is not None and (isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now)):
        raise ValueError("now must be a finite timestamp")
    cutoff = (time.time() if now is None else now) - older_than_days * 86400.0
    candidates, disposed, skipped = [], [], []
    for folder in environment.run_folders(root):
        inv = folder / "invocation.json"
        if not inv.is_file():
            continue
        heavy_present = [name for name in parts if (folder / name).exists() and not (folder / name).is_symlink()]
        if not heavy_present:
            continue
        try:
            mtime = inv.stat().st_mtime
        except OSError as exc:
            skipped.append({"run": str(folder), "reason": f"unreadable invocation.json: {exc}"})
            continue
        if mtime > cutoff:
            skipped.append({"run": str(folder), "reason": f"newer than {older_than_days} day(s)"})
            continue
        reclaim_bytes = sum(_dir_bytes(folder / name) for name in heavy_present)
        row = {"run": str(folder), "parts": heavy_present, "bytes": reclaim_bytes}
        if not apply:
            if listeners.case_alive(folder):
                skipped.append({"run": str(folder), "reason": f"a harness holds {folder / listeners.LOCK_NAME}"})
                continue
            try:
                alive = [group["pgid"] for group in open_groups(folder)
                         if same_leader(group.get("leader"), table([group["pgid"]]).get(group["pgid"]))]
            except listeners.Unobserved as exc:
                skipped.append({"run": str(folder), "reason": f"the process table cannot be read ({exc})"})
                continue
            if alive:
                skipped.append({"run": str(folder), "reason": f"recorded groups {alive} are alive: run cleanup first"})
                continue
            kept = evidence(folder)
            if not kept["complete"]:
                skipped.append({"run": str(folder), "reason": "evidence incomplete", "missing": kept["missing"]})
                continue
            blocker = _dispose_work_blocker(folder, kept)
            if blocker:
                skipped.append({"run": str(folder), "reason": blocker})
                continue
            candidates.append(row)
            continue
        outcome = dispose(folder, parts=parts)
        if outcome["disposed"]:
            disposed.append({**row, "removed": outcome["removed"]})
        else:
            skipped.append({"run": str(folder), "reason": outcome.get("refused") or "dispose refused"})
    return {
        "root": str(root), "older_than_days": older_than_days, "applied": apply,
        "candidates": candidates, "disposed": disposed, "skipped": skipped,
        "reclaimable_bytes": sum(item["bytes"] for item in (disposed if apply else candidates)),
    }


# ---------------------------------------------------------------- command line

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("action", choices=("cleanup", "dispose", "prune"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--older-than-days", type=float, default=7.0,
                        help="prune: minimum age in days before a finished run is eligible (default 7)")
    parser.add_argument("--apply", action="store_true",
                        help="prune: actually dispose heavy folders (default is dry-run)")
    args = parser.parse_args(argv)
    out = args.output.expanduser().resolve()
    if args.action == "prune":
        try:
            found = prune(out, older_than_days=args.older_than_days, apply=args.apply)
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        print(json.dumps(found, indent=2))
        return 0
    if not (out / "invocation.json").is_file():
        raise SystemExit(f"{out} is not a run's output folder (no invocation.json)")
    if args.action == "dispose":
        found = dispose(out)
        print(json.dumps(found, indent=2))
        return 0 if found["disposed"] else 1
    lock = listeners.hold_case(out)
    if lock is None:
        raise SystemExit(f"a harness is running {out} (it holds {out / listeners.LOCK_NAME}): nothing was stopped")
    try:
        found = cleanup(out)
    finally:
        lock.close()
    print(json.dumps(found, indent=2))
    return 0 if found.get("observed") and not found.get("survived") else 1


if __name__ == "__main__":
    raise SystemExit(main())
