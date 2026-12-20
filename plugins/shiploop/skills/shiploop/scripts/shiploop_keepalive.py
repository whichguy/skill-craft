"""ShipLoop keepalive: host hooks and an outer driver that keep a run moving.

A host ends its turn whenever the model decides to.  These hooks ask ShipLoop
(``shiploop hook-status``) whether the run bound to the session can still move
and, while it can, refuse the stop and hand back the run's next command.

Hook events per host:

* observe -- after a shell command.  When a ShipLoop command that drives the
  run prints the packet's ``SHIPLOOP-RUN`` marker, bind this host session to
  that run (a marker another command merely displays never binds).
* stop    -- when the host is about to end the turn.  Continue while the bound
  run is active and its progress moved since the last refusal; otherwise allow.
* skill   -- after a Skill-tool call (Claude Code only).  Append the call to the
  bound run's ``skill-calls.jsonl`` (shiploop_skill_calls), which the Improve
  stage's ``complete`` reads; it never blocks the call.
* session-end -- when the host ends the session (Claude, Codex and Grok
  ``SessionEnd``, Cursor ``sessionEnd``: a ``/clear``, an exit).  Release the run
  the session owned and drop its binding, so the next session takes it at once.

Several agents can touch one run: an implement or review worker, a second terminal,
consecutive driver sessions.  Only one session, the run's owner, is ever kept
alive.  The first session to bind a free run owns it; ownership is released when
the owner's turn ends normally, when the host ends the owner's session
(``session_end``), when the driver finishes a session, when the owner's host
process is gone (``claim_owner``), or after OWNER_STALE_SECONDS without any
activity from the owner.  Every read-modify-write of a binding or
owner record holds an exclusive file lock.

Every failure allows the stop: a broken hook must never trap a session.  The
driver (``shiploop-drive``) covers hosts whose headless mode cannot be kept
going from inside: it starts or resumes host sessions until the run is no
longer active.  Hermes is deliberately not a host here.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHIPLOOP = SCRIPTS / "shiploop"
HOOK = SCRIPTS / "shiploop-hook"
HOOKS_DIR = SCRIPTS.parent / "hooks"
HOSTS = ("claude", "grok", "codex", "cursor", "opencode", "antigravity")
# Plugin hooks ship one registration for every host that loads the plugin.
AUTO = "auto"

# Must match shiploop_navigator.KEEPALIVE_MARKER and the packet line format.
MARKER = re.compile(r"SHIPLOOP-RUN run=(?P<run_id>\S+) rev=(?P<rev>\d+) dir=(?P<dir>[^\r\n]+)")
SESSION_KEYS = ("session_id", "sessionId", "sessionID", "conversation_id", "conversationId")
# Two registrations of one host (say a plugin and settings) can fire for the
# same stop; within this window the second repeats the first decision.
DUPLICATE_WINDOW_SECONDS = 3.0
STATUS_TIMEOUT_SECONDS = 20
# An owner that has shown no hook activity for this long (a crashed or closed
# session) no longer blocks another session from taking the run over.
OWNER_STALE_SECONDS = 1800
# What starts a hook and is not the host session itself: shells and launchers between the host and this script.
LAUNCHERS = frozenset(("sh", "bash", "zsh", "dash", "fish", "ksh", "env", "timeout", "python", "python3"))
# The host session started before its first ShipLoop command; a process that started with this hook is a launcher,
# which exits with the hook. Seconds, as ps rounds them: one second of rounding never lets a launcher through.
HOST_MIN_AGE_SECONDS = 2


# ---------------------------------------------------------------- state

def home() -> Path:
    """Directory holding keepalive records: ``SHIPLOOP_KEEPALIVE_HOME``, else the XDG state directory."""
    override = os.environ.get("SHIPLOOP_KEEPALIVE_HOME")
    if override:
        return Path(override)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "shiploop" / "keepalive"


def disabled() -> bool:
    """True when ``SHIPLOOP_KEEPALIVE`` turns the keepalive off (off, 0, false or no)."""
    return os.environ.get("SHIPLOOP_KEEPALIVE", "").strip().lower() in ("off", "0", "false", "no")


def _binding_path(host: str, session: str) -> Path:
    digest = hashlib.sha256(session.encode()).hexdigest()[:32]
    return home() / "bindings" / f"{host}-{digest}.json"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


@contextlib.contextmanager
def _locked(path: Path, *, read_only: bool = False) -> Iterator[None]:
    """Exclusive lock for writes, or a nonblocking read of an already locked record."""
    lock = path.with_name(path.name + ".lock")
    if not read_only:
        lock.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock, os.O_RDONLY if read_only else os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, (fcntl.LOCK_SH | fcntl.LOCK_NB) if read_only else fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def _owner_path(run_dir: str) -> Path:
    return home() / "runs" / (hashlib.sha256(run_dir.encode()).hexdigest()[:32] + ".json")


def _owner_id(host: str, session: str) -> str:
    return f"{host}:{session}"


def _load_owner(run_dir: str, *, strict: bool = False) -> dict:
    try:
        data = _read_json(_owner_path(run_dir))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        if strict:
            raise
        return {}
    if strict and (not isinstance(data, dict) or not isinstance(data.get("owner"), str) or not data["owner"]):
        raise ValueError("unreadable keepalive owner record")
    return data if isinstance(data, dict) else {}


def _processes(*, timeout: float = 10, check: bool = False) -> dict[int, dict]:
    """{pid: {ppid, age, start, name}} from one ``ps`` call; empty when it cannot run."""
    try:
        listing = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,etime=,lstart=,comm="], capture_output=True, text=True,
                                 timeout=timeout, check=check).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    table = {}
    for line in listing.splitlines():
        fields = line.split(None, 8)  # pid, ppid, etime, the five words of lstart, then the command
        if len(fields) == 9 and fields[0].isdigit() and fields[1].isdigit():
            days, _, clock = fields[2].rpartition("-")
            parts = [int(part) for part in clock.split(":") if part.isdigit()]
            age = (int(days) if days.isdigit() else 0) * 86400 + sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
            table[int(fields[0])] = {"ppid": int(fields[1]), "age": age, "start": " ".join(fields[3:8]),
                                     "name": os.path.basename(fields[8].strip())}
    return table


def host_process() -> dict | None:
    """The host session's process, ``{pid, start}``: the nearest ancestor of this hook that is not a launcher, when it
    started at least HOST_MIN_AGE_SECONDS before this hook.  None otherwise (the walk never guesses past that ancestor),
    and then only OWNER_STALE_SECONDS frees the claim until a later hook finds the process."""
    table, pid = _processes(), os.getppid()
    hook_age = table.get(os.getpid(), {}).get("age", 0)
    for _ in range(12):
        row = table.get(pid)
        if row is None or pid <= 1:
            return None
        if row["name"].lower() not in LAUNCHERS:
            return {"pid": pid, "start": row["start"]} if row["age"] - hook_age >= HOST_MIN_AGE_SECONDS else None
        pid = row["ppid"]
    return None


def owner_process_alive(process: Any) -> bool | None:
    """Whether a recorded owner's host process still runs: the same pid with the same start time (a reused pid is
    another process).  None when nothing was recorded or ``ps`` could not list processes (an empty table says nothing
    about this one), so only time can tell."""
    if not isinstance(process, Mapping) or not isinstance(process.get("pid"), int):
        return None
    table = _processes()
    if not table:
        return None
    row = table.get(process["pid"])
    return row is not None and row["start"] == process.get("start")


def _launch_path(run_dir: str) -> Path:
    return _owner_path(run_dir).with_suffix(".launch.json")


LAUNCH_ENV = {
    "launch": "SHIPLOOP_DRIVE_LAUNCH",
    "host": "SHIPLOOP_DRIVE_LAUNCH_HOST",
    "run_dir": "SHIPLOOP_DRIVE_RUN_DIR",
    "run_id": "SHIPLOOP_DRIVE_RUN_ID",
}


def _load_launch(run_dir: str) -> dict:
    try:
        data = _read_json(_launch_path(run_dir))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _live_launch(launch: Mapping[str, Any]) -> bool:
    deadline = launch.get("deadline")
    return (not launch.get("ended") and isinstance(deadline, (int, float)) and time.time() < deadline
            and owner_process_alive(launch.get("driver")) is not False)


def _same_launch(launch: Mapping[str, Any], scope: Mapping[str, Any]) -> bool:
    return all(scope.get(key) and launch.get(key) == scope[key] for key in LAUNCH_ENV)


@contextlib.contextmanager
def _hook_admission(binding: Mapping[str, Any], host: str, session: str, *,
                    ending: bool = False, rebinding: bool = False) -> Iterator[dict | bool | None]:
    """With the binding locked, guard tagged events under the owner lock through their writes.

    Ordinary hooks still use the public claim/release path. Only an ordinary marker can
    replace an old tagged binding, and it cannot claim while a reservation is live.
    """
    run_dir = binding["run_dir"]
    token = os.environ.get(LAUNCH_ENV["launch"])
    if not token:
        if (not rebinding and binding.get("launch")) or _live_launch(_load_launch(run_dir)):
            yield False
        else:
            yield None
        return
    scope = {"launch": token, "host": host, "run_dir": run_dir, "run_id": binding.get("run_id")}
    if any(os.environ.get(env) != scope[key] for key, env in LAUNCH_ENV.items()):
        yield False
        return
    with _locked(_owner_path(run_dir)):
        launch = _load_launch(run_dir)
        admitted = (_same_launch(launch, scope)
                    and (launch.get("session") or launch.get("expected")) in (None, session)
                    and (rebinding or (binding.get("launch") == token and launch.get("session") == session))
                    and (ending or _live_launch(launch)))
        yield launch if admitted else False


def _owner_is_live(owner: Mapping[str, Any]) -> bool:
    return (bool(owner.get("owner")) and time.time() - owner.get("seen", 0) < OWNER_STALE_SECONDS
            and owner_process_alive(owner.get("process")) is not False)


def _claim_locked(run_dir: str, host: str, session: str, *, refresh_only: bool = False,
                  launch: dict | None = None) -> bool:
    path = _owner_path(run_dir)
    owner = _load_owner(run_dir)
    my_owner_id = _owner_id(host, session)
    token = launch["launch"] if launch else None
    same_owner = owner.get("owner") == my_owner_id and owner.get("launch") == token
    if refresh_only and not same_owner:
        return False
    now = time.time()
    recorded = owner.get("process")
    alive = owner_process_alive(recorded)
    if not same_owner and owner.get("owner") and now - owner.get("seen", 0) < OWNER_STALE_SECONDS and alive is not False:
        return False
    # A resumed session may have a different process, even if its session ID is unchanged.
    kept = same_owner and alive is not False and isinstance(recorded, Mapping) and isinstance(recorded.get("pid"), int)
    process = recorded if kept else host_process()
    record = {"run_dir": run_dir, "owner": my_owner_id, "seen": now, "process": process}
    if launch is not None:
        record.update(launch=token, run_id=launch["run_id"])
    _write_json(path, record)
    if launch is not None and not launch.get("session"):
        launch["session"] = session
        _write_json(_launch_path(run_dir), launch)
        _persist_launch_session(launch, session)
    return True


def claim_owner(run_dir: str, host: str, session: str, *, refresh_only: bool = False) -> bool:
    """Take an unreserved free or stale run, or refresh an ordinary session's own claim."""
    with _locked(_owner_path(run_dir)):
        if _live_launch(_load_launch(run_dir)):
            return False
        return _claim_locked(run_dir, host, session, refresh_only=refresh_only)


def _launch_owns(launch: Mapping[str, Any], owner: Mapping[str, Any]) -> bool:
    session = launch.get("session")
    return (isinstance(session, str) and bool(session)
            and owner.get("owner") == _owner_id(launch["host"], session)
            and owner.get("launch") == launch["launch"] and owner.get("run_id") == launch["run_id"]
            and owner.get("run_dir") == launch["run_dir"])


def _release_launch_claim(launch: dict, *, end_admission: bool = True) -> bool:
    """Release only this launch's exact owner, with the owner lock already held."""
    run_dir = launch["run_dir"]
    matched = _launch_owns(launch, _load_owner(run_dir, strict=True))
    if matched:
        _owner_path(run_dir).unlink(missing_ok=True)
    if end_admission and not launch.get("ended"):
        launch["ended"] = True
        _write_json(_launch_path(run_dir), launch)
    return matched


def release_owner(run_dir: str, host: str | None = None, session: str | None = None) -> bool:
    """Release an ordinary session's claim or, without a session, clear the owner explicitly."""
    path = _owner_path(run_dir)
    with _locked(path):
        owner = _load_owner(run_dir, strict=session is not None)
        if session is None:
            existed = path.exists()
            path.unlink(missing_ok=True)
            return existed
        if not owner.get("launch") and owner.get("owner") == _owner_id(host or "", session):
            path.unlink(missing_ok=True)
            return True
        return False


def load_binding(host: str, session: str) -> dict | None:
    """The stored binding for ``session`` on ``host``, or None when absent, unreadable or for another session."""
    path = _binding_path(host, session)
    try:
        data = _read_json(path)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("session") == session else None


def bindings_for_run(host: str, run_dir: str) -> list[dict]:
    """Bindings of ``host`` sessions to ``run_dir``, most recently bound first."""
    found = []
    for path in (home() / "bindings").glob(f"{host}-*.json"):
        try:
            data = _read_json(path)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("run_dir") == run_dir:
            found.append(data)
    return sorted(found, key=lambda item: item.get("bound_at", 0), reverse=True)


def run_status(run_dir: str) -> dict:
    """Ask ShipLoop about a run.  Never raises; an unanswerable run has ``error``."""
    try:
        proc = subprocess.run(
            [sys.executable, str(SHIPLOOP), "hook-status", "--run-dir", run_dir],
            capture_output=True, text=True, timeout=STATUS_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL, check=False)
        answer = json.loads(proc.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired) as exc:
        return {"run_dir": run_dir, "error": f"hook-status failed: {exc}"}
    return answer if isinstance(answer, dict) else {"run_dir": run_dir, "error": "hook-status gave no object"}


# ---------------------------------------------------------------- payloads

def session_of(payload: Mapping[str, Any]) -> str | None:
    """The host session id from a hook payload, or None."""
    for key in SESSION_KEYS:
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def detected_host(payload: Mapping[str, Any]) -> str | None:
    """Which host sent this payload, when its shape says so.

    Antigravity and Grok both send ``hookEventName``, so Antigravity's
    artifactDirectoryPath / conversationId+workspacePaths markers win first.
    Grok also runs Cursor's ~/.cursor/hooks.json and a project's
    .claude/settings.json, so one Grok event can reach another host's entry.
    """
    if "artifactDirectoryPath" in payload or ("conversationId" in payload and "workspacePaths" in payload):
        return "antigravity"
    if "promptId" in payload or "hookEventName" in payload:
        return "grok"
    if "turn_id" in payload:
        return "codex"
    if "cursor_version" in payload or "generation_id" in payload:
        return "cursor"
    if "transcript_path" in payload and "prompt_id" in payload:
        return "claude"
    return None


def resolve_auto_host(payload: Mapping[str, Any]) -> str:
    """Host for a plugin hook, which every plugin-loading host runs unchanged.

    Grok and Cursor set their own plugin-root variables next to the
    CLAUDE_PLUGIN_ROOT alias; otherwise the payload shape decides.
    """
    if os.environ.get("GROK_PLUGIN_ROOT"):
        return "grok"
    if os.environ.get("CURSOR_PLUGIN_ROOT"):
        return "cursor"
    return detected_host(payload) or "claude"


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


# A ShipLoop command in the tool input names its run even when the model
# filtered the output and the packet's marker never reached the hook.
# Only commands that drive the run bind; a read-only query (hook-status, status,
# report, context) from another session must never claim someone else's run.
COMMAND_RUN_DIR = re.compile(
    r"\bshiploop[\w.-]*['\"]?\s+(?:init|next|resume|complete|check|improve-bind|improve-start|improve-pass|improve-reconcile)\b"
    r"[^\n|;&]*?--run-dir[= ]['\"]?([^\s'\"|;&]+)")


def command_run_dir(payload: Any) -> str | None:
    """The run a driving command names, read from the command only, never its output.

    Output text (a log, a transcript, a packet that prints its own callbacks)
    names runs the session is only reading.
    """
    command = invoking_command(payload) if isinstance(payload, Mapping) else None
    found = None
    for match in COMMAND_RUN_DIR.finditer(command or ""):
        found = match[1]
    return found


# The program that prints a packet: the ShipLoop CLI (or a wrapper named after
# it) with a verb that drives the run.  Printing a packet file, a log or a
# transcript that happens to contain a marker is not one.
DRIVING_COMMAND = re.compile(
    r"shiploop[\w.-]*['\"]?\s+(?:workspace\s+start|init|next|resume|complete|improve-bind|improve-start|"
    r"improve-pass|improve-reconcile)\b")


def invoking_command(payload: Mapping[str, Any]) -> str | None:
    """The shell command whose output the hook sees, when the host names it."""
    tool_call = payload.get("toolCall")
    if isinstance(tool_call, Mapping):
        args = tool_call.get("args")
        if isinstance(args, Mapping) and isinstance(args.get("CommandLine"), str):
            return args["CommandLine"]
    for container in (payload.get("tool_input"), payload.get("toolInput"), payload):
        if isinstance(container, Mapping) and isinstance(container.get("command"), str):
            return container["command"]
    return None


def last_marker(payload: Any) -> dict | None:
    """The last ShipLoop marker (run id, revision, run directory) found in any string of ``payload``, or None."""
    found = None
    for text in _strings(payload):
        for match in MARKER.finditer(text):
            found = {"run_id": match["run_id"], "rev": int(match["rev"]),
                     "run_dir": match["dir"].strip()}
    return found


# ---------------------------------------------------------------- hook events

def _is_subagent(payload: Mapping[str, Any]) -> bool:
    return any(payload.get(key) for key in ("subagentType", "agent_id", "agent_type"))


def _newest_transcript_rows(path_value: Any, max_bytes: int = 262144) -> Iterator[dict[str, Any]]:
    """Yield JSON rows from the transcript tail, newest first, parsing only as callers advance."""
    if not isinstance(path_value, str) or not path_value:
        return
    path = Path(path_value)
    if not path.is_file():
        return
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            offset = max(0, size - max_bytes)
            handle.seek(offset)
            chunk = handle.read().decode("utf-8", errors="ignore")
    except OSError:
        return
    lines = chunk.splitlines()
    if offset > 0 and lines:
        lines = lines[1:]
    for line in reversed(lines):
        s = line.strip()
        if not s.startswith("{"):
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        if isinstance(obj, dict):
            yield obj


def _telemetry_host(host: str) -> str:
    if host in HOSTS:
        return host
    import shiploop_model_routing as model_routing
    return model_routing.normalize_host(host)


def observed_model(host: str, payload: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """Extract ``(model, effort)`` observed from a host hook payload; fail open."""
    norm = _telemetry_host(host)
    if norm == "antigravity":
        model_name = payload.get("modelName")
        if not isinstance(model_name, str) or not model_name.strip():
            return None, None
        model_name = model_name.strip()
        from shiploop_model_routing import EFFORT_SUFFIXES
        for suffix in EFFORT_SUFFIXES:
            if model_name.endswith(suffix):
                return model_name, suffix[1:]
        return model_name, None
    if norm == "codex":
        model_name = payload.get("model") if isinstance(payload.get("model"), str) else None
        effort = payload.get("effort") if isinstance(payload.get("effort"), str) else None
        if not effort:
            for row in _newest_transcript_rows(payload.get("transcript_path")):
                if row.get("type") == "turn_context" and isinstance(row.get("payload"), Mapping):
                    tc = row["payload"]
                    effort = tc.get("effort") or tc.get("reasoning_effort")
                    if not model_name and isinstance(tc.get("model"), str):
                        model_name = tc["model"]
                    break
        return (model_name.strip() if model_name else None), (effort.strip() if isinstance(effort, str) and effort.strip() else None)
    if norm == "claude":
        effort = payload.get("effort") if isinstance(payload.get("effort"), str) else None
        model_name = payload.get("model") if isinstance(payload.get("model"), str) else None
        if not model_name or not effort:
            for row in _newest_transcript_rows(payload.get("transcript_path")):
                msg = row.get("message")
                if isinstance(msg, Mapping) and msg.get("role") == "assistant" and isinstance(msg.get("model"), str):
                    if not model_name:
                        model_name = msg["model"]
                    if not effort:
                        raw_eff = row.get("effort") or row.get("perTurnEffort")
                        if isinstance(raw_eff, str) and raw_eff.strip():
                            effort = raw_eff
                    break
        return (model_name.strip() if model_name else None), (effort.strip() if effort and effort.strip() else None)
    raw_model = payload.get("model") or payload.get("modelName")
    raw_effort = payload.get("effort")
    return (
        raw_model.strip() if isinstance(raw_model, str) and raw_model.strip() else None,
        raw_effort.strip() if isinstance(raw_effort, str) and raw_effort.strip() else None,
    )


def _record_observed_model(
    host: str,
    session: str,
    binding: dict[str, Any],
    payload: Mapping[str, Any],
    *,
    stage: str | None = None,
    profile: str | None = None,
    reviewed_stage: str | None = None,
    run_id: str | None = None,
) -> bool:
    """Update ``binding`` and append a trace row when the observed ``(model, effort)`` changes."""
    obs_model, obs_effort = observed_model(host, payload)
    if not obs_model and not obs_effort:
        return False
    prev_model = binding.get("observed_model")
    prev_effort = binding.get("observed_effort")
    if obs_effort is None and obs_model == prev_model and prev_effort:
        obs_effort = prev_effort
    prev = (prev_model, prev_effort)
    curr = (obs_model, obs_effort)
    if curr == prev:
        return False
    binding["observed_model"] = obs_model
    binding["observed_effort"] = obs_effort
    run_dir = binding.get("run_dir")
    if isinstance(run_dir, str) and run_dir:
        if stage is None:
            st = run_status(run_dir)
            if not st.get("error"):
                stage = st.get("stage")
                profile = st.get("profile")
                reviewed_stage = st.get("reviewed_stage")
                run_id = st.get("run_id")
        if stage:
            from shiploop_model_routing import active_profile
            routed_profile = active_profile(
                stage, run_id or binding.get("run_id"), reviewed_stage=reviewed_stage
            )
            if routed_profile is not None:
                profile = routed_profile
        if profile is None and stage:
            try:
                from shiploop_stage_spec import stage_profile
                profile = stage_profile(stage, reviewed_stage=reviewed_stage)
            except ValueError:
                profile = None
        session_hash = hashlib.sha256(session.encode()).hexdigest()[:12]
        from shiploop_trace import record_model
        record_model(run_dir, host, session_hash, model=obs_model, effort=obs_effort, stage=stage, profile=profile)
    return True


def _int_or_none(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _extract_codex_usage(path_value: Any) -> dict[str, int] | None:
    """Latest session-cumulative token_count snapshot from a Codex rollout JSONL; fail open."""
    for row in _newest_transcript_rows(path_value):
        if row.get("type") != "event_msg" or not isinstance(row.get("payload"), Mapping):
            continue
        pl = row["payload"]
        if pl.get("type") != "token_count" or not isinstance(pl.get("info"), Mapping):
            continue
        info = pl["info"]
        tot = info.get("total_token_usage")
        if not isinstance(tot, Mapping):
            continue
        usage: dict[str, int] = {}
        for src, dst in (
            ("input_tokens", "input"),
            ("cached_input_tokens", "cached_input"),
            ("cache_write_input_tokens", "cache_write"),
            ("output_tokens", "output"),
            ("reasoning_output_tokens", "reasoning_output"),
            ("total_tokens", "total"),
        ):
            val = _int_or_none(tot.get(src))
            if val is not None:
                usage[dst] = val
        last = info.get("last_token_usage") if isinstance(info.get("last_token_usage"), Mapping) else {}
        ctx = _int_or_none(last.get("total_tokens"))
        if ctx is None:
            ctx = _int_or_none(last.get("input_tokens"))
        if ctx is not None:
            usage["context_tokens"] = ctx
        if any(v > 0 for v in usage.values()):
            return usage
    return None


def _extract_claude_usage(path_value: Any, max_bytes: int = 8 * 1024 * 1024) -> dict[str, int] | None:
    """Deduplicated cumulative assistant message.usage totals from a Claude Code JSONL; fail open."""
    if not isinstance(path_value, str) or not path_value:
        return None
    path = Path(path_value)
    if not path.is_file():
        return None
    try:
        size = path.stat().st_size
        if size <= 0 or size > max_bytes:
            return None
        by_msg: dict[str, tuple[int, int, int, int]] = {}
        order = 0
        last_ctx: int | None = None
        with path.open("r", encoding="utf-8", errors="ignore") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line.startswith("{"):
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                msg = row.get("message")
                if not isinstance(msg, Mapping) or msg.get("role") != "assistant":
                    continue
                raw_usage = msg.get("usage")
                if not isinstance(raw_usage, Mapping):
                    continue
                inp = _int_or_none(raw_usage.get("input_tokens")) or 0
                cache_read = _int_or_none(raw_usage.get("cache_read_input_tokens")) or 0
                cache_create = _int_or_none(raw_usage.get("cache_creation_input_tokens")) or 0
                out = _int_or_none(raw_usage.get("output_tokens")) or 0
                if inp + cache_read + cache_create + out <= 0:
                    continue
                msg_id = msg.get("id") if isinstance(msg.get("id"), str) and msg.get("id") else (
                    row.get("uuid") if isinstance(row.get("uuid"), str) and row.get("uuid") else f"row:{order}"
                )
                order += 1
                by_msg[msg_id] = (inp, cache_read, cache_create, out)
                last_ctx = inp + cache_read + cache_create
    except OSError:
        return None
    if not by_msg:
        return None
    inp_sum = sum(v[0] for v in by_msg.values())
    cached_sum = sum(v[1] for v in by_msg.values())
    write_sum = sum(v[2] for v in by_msg.values())
    out_sum = sum(v[3] for v in by_msg.values())
    usage: dict[str, int] = {
        "input": inp_sum,
        "cached_input": cached_sum,
        "cache_write": write_sum,
        "output": out_sum,
        "total": inp_sum + cached_sum + write_sum + out_sum,
        "turns": len(by_msg),
    }
    if last_ctx is not None and last_ctx > 0:
        usage["context_tokens"] = last_ctx
    return usage


def observed_usage(host: str, payload: Mapping[str, Any]) -> tuple[dict[str, int], str] | None:
    """Extract normalized ``(usage, basis)`` from a hook payload or host transcript; fail open."""
    if not isinstance(payload, Mapping):
        return None
    raw_usage = payload.get("usage")
    if isinstance(raw_usage, Mapping):
        mapped: dict[str, int] = {}
        for src, dst in (
            ("input", "input"), ("input_tokens", "input"), ("prompt_tokens", "input"),
            ("cached_input", "cached_input"), ("cached_input_tokens", "cached_input"), ("cache_read_input_tokens", "cached_input"),
            ("cache_write", "cache_write"), ("cache_write_input_tokens", "cache_write"), ("cache_creation_input_tokens", "cache_write"),
            ("output", "output"), ("output_tokens", "output"), ("completion_tokens", "output"),
            ("reasoning_output", "reasoning_output"), ("reasoning_output_tokens", "reasoning_output"),
            ("total", "total"), ("total_tokens", "total"),
            ("context_tokens", "context_tokens"), ("turns", "turns"),
        ):
            val = _int_or_none(raw_usage.get(src))
            if val is not None and dst not in mapped:
                mapped[dst] = val
        if any(v > 0 for v in mapped.values()):
            basis = str(payload.get("usage_basis") or raw_usage.get("basis") or "session_cumulative")
            if basis not in ("session_cumulative", "delta"):
                basis = "session_cumulative"
            return mapped, basis
    transcript = payload.get("transcript_path")
    if not isinstance(transcript, str) or not transcript:
        return None
    norm = _telemetry_host(host)
    if norm == "codex":
        codex_usage = _extract_codex_usage(transcript)
        return (codex_usage, "session_cumulative") if codex_usage else None
    if norm == "claude":
        claude_usage = _extract_claude_usage(transcript)
        return (claude_usage, "session_cumulative") if claude_usage else None
    # Unknown/other hosts with transcripts may use either format; try Codex tail then Claude lines fail-open.
    found = _extract_codex_usage(transcript) or _extract_claude_usage(transcript)
    return (found, "session_cumulative") if found else None


def _record_observed_usage(
    host: str,
    session: str,
    binding: dict[str, Any],
    payload: Mapping[str, Any],
    *,
    action: str | None = None,
    stage: str | None = None,
    item: str | None = None,
) -> bool:
    """Update ``binding`` and append a trace usage row when cumulative usage changed; fail open."""
    try:
        extracted = observed_usage(host, payload)
    except Exception:  # noqa: BLE001
        return False
    if extracted is None:
        return False
    usage, basis = extracted
    sig = [usage.get("total"), usage.get("output"), usage.get("turns"), usage.get("context_tokens")]
    if basis != "delta" and binding.get("observed_usage") == sig:
        return False
    binding["observed_usage"] = sig
    run_dir = binding.get("run_dir")
    if not isinstance(run_dir, str) or not run_dir:
        return False
    try:
        session_hash = hashlib.sha256(session.encode()).hexdigest()[:12]
        from shiploop_trace import record_usage
        record_usage(
            run_dir,
            host,
            session_hash,
            usage=usage,
            action=action,
            stage=stage,
            item=item,
            model=binding.get("observed_model"),
            effort=binding.get("observed_effort"),
            basis=basis,
        )
    except Exception:  # noqa: BLE001
        return False
    return True


def observe(host: str, payload: Mapping[str, Any]) -> dict | None:
    """Bind the session to the run named by a marker in this tool output.

    Any tool call from a bound owner also refreshes its claim, so a long
    stage does not let another session take the run over.
    """
    session = session_of(payload)
    if session is None or _is_subagent(payload):
        # A subagent works for its parent; it never owns the parent's run.
        return None
    command = invoking_command(payload)
    # A reading command cannot bind by printing a live marker. Commandless
    # adapters still use markers, and check can bind via the command fallback.
    marker = last_marker(payload) if command is None or DRIVING_COMMAND.search(command) else None
    if marker is None and command is not None:
        run_dir = command_run_dir(payload)
        if run_dir is not None:
            status = run_status(run_dir)
            if not status.get("error") and status.get("run_id"):
                marker = {"run_id": status["run_id"], "run_dir": status["run_dir"]}
    path = _binding_path(host, session)
    if marker is None:
        if not path.exists():
            return None
        with _locked(path):
            current = load_binding(host, session)
            if current is None:
                return None
            with _hook_admission(current, host, session) as launch:
                if launch is False:
                    return None
                changed_model = _record_observed_model(host, session, current, payload)
                changed_usage = _record_observed_usage(host, session, current, payload,
                                                       action=current.get("observed_action"))
                if changed_model or changed_usage:
                    _write_json(path, current)
                run_dir = current["run_dir"]
                if launch is not None:
                    _claim_locked(run_dir, host, session, refresh_only=True, launch=launch)
                elif _load_owner(run_dir).get("owner") == _owner_id(host, session):
                    claim_owner(run_dir, host, session, refresh_only=True)
        return None
    status = run_status(marker["run_dir"])
    if status.get("error") or status.get("run_id") != marker["run_id"]:
        # Marker text copied from a log or file does not name a live run here.
        return None
    with _locked(path), _hook_admission(status, host, session, rebinding=True) as launch:
        if launch is False:
            return None
        previous = load_binding(host, session) or {}
        binding = {
            "host": host,
            "session": session,
            "run_dir": status["run_dir"],
            "run_id": status["run_id"],
            "bound_at": time.time(),
            # Whether the hooks that bound this session also record its Skill calls (see skill_gate).
            "skill_hook": host == "claude" and skill_hook_registered(),
        }
        token = launch["launch"] if launch else None
        if token:
            binding["launch"] = token
        same_binding = previous.get("run_id") == status["run_id"] and previous.get("launch") == token
        resumed_binding = (
            launch is not None and launch.get("expected") == session and bool(launch.get("resume_launch"))
            and previous.get("launch") == launch["resume_launch"] and previous.get("host") == host
            and previous.get("run_dir") == status["run_dir"] and previous.get("run_id") == status["run_id"]
        )
        if same_binding or resumed_binding:
            # Binding the same run again keeps the stop memory: running `next` is not progress, and a turn's
            # continuation count is the host's, not this command's.
            binding.update({key: previous[key] for key in STOP_MEMORY if key in previous})
        _record_observed_model(
            host, session, binding, payload,
            stage=status.get("stage"), profile=status.get("profile"),
            reviewed_stage=status.get("reviewed_stage"), run_id=status.get("run_id"),
        )
        prev_action = previous.get("observed_action") if same_binding or resumed_binding else None
        cur_action = status.get("action")
        usage_action = (prev_action if isinstance(prev_action, str) and prev_action and cur_action
                        and prev_action != cur_action and command and re.search(r"\bcomplete\b", command)
                        else cur_action)
        _record_observed_usage(host, session, binding, payload, action=usage_action, stage=status.get("stage"))
        if isinstance(cur_action, str) and cur_action:
            binding["observed_action"] = cur_action
        if launch is not None:
            if not _claim_locked(status["run_dir"], host, session, launch=launch):
                return None
            _write_json(path, binding)
        else:
            _write_json(path, binding)
            claim_owner(status["run_dir"], host, session)
    # Registry updates must never block keepalive.
    with contextlib.suppress(Exception):
        import shiploop_registry as registry
        registry.register_from_hook(Path(status["run_dir"]), host=host)
    return binding


# ---------------------------------------------------------------- Skill calls (Claude Code)

# The plugin hook script that records Skill calls; the generated hooks.json and the settings entry both run it.
SKILL_HOOK_SCRIPT = "shiploop-skill-call"


def skill_hook_registered() -> bool:
    """True when the hook configuration this hook was loaded from also registers the Skill-call hook.

    Judged from where this script runs, so a stale install can never bind a session the gate would then hold to a
    record nothing writes: a plugin package lists it in its own ``hooks/hooks.json``; a skill-directory install lists it
    in ``~/.claude/settings.json`` (``status`` is ``installed`` only when every wanted entry is there).  Never raises.
    """
    try:
        package = SCRIPTS.parents[2]
        listed = package / "hooks" / "hooks.json"
        if SCRIPTS.parents[1].name == "skills" and listed.is_file():
            return SKILL_HOOK_SCRIPT in listed.read_text(encoding="utf-8")
        return status("claude") == "installed"
    except Exception:  # noqa: BLE001 - a diagnostic must never block binding
        return False


def skill_call(host: str, payload: Mapping[str, Any]) -> bool:
    """Record a Skill-tool call of a bound Claude Code session in its run; True when a line was written.

    Never blocks the call and reads no run state: the binding names the run, and the record is appended inside it.
    """
    if host != "claude" or payload.get("tool_name") != "Skill":
        return False
    session = session_of(payload)
    binding = load_binding(host, session) if session else None
    if binding is None or not isinstance(binding.get("run_dir"), str):
        return False
    tool_input = payload.get("tool_input")
    from shiploop_skill_calls import record_call
    return record_call(
        binding["run_dir"], tool_input, session=session, tool_use_id=payload.get("tool_use_id"),
        agent_id=payload.get("agent_id"))


# A host started from a Claude shell inherits Claude's variables and has no Skill-call hook: Antigravity, Codex,
# Cursor and OpenCode set their own, which win over the inherited Claude session (shiploop_grants.detect_host reads
# the same markers; Grok's pair is SESSION_ENV, read first).  OpenCode sets OPENCODE=1 at startup and its shells inherit it.
NESTED_NON_CLAUDE = ("ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID", "CODEX_SANDBOX", "CODEX_THREAD_ID",
                     "CURSOR_PLUGIN_ROOT", "OPENCODE")


def skill_gate(run_dir: str, env: Mapping[str, str] | None = None) -> tuple[bool, str]:
    """(enforce, why not): whether the Improve stage's ``complete`` holds this run to a recorded improve-skill call.

    It does only when this command runs in a Claude Code session whose hooks bound this very run and whose hooks include
    the Skill-call hook; anywhere else (Grok, Codex, no hooks, hooks off) no record can exist, so nothing is enforced and
    ``why`` says so.
    """
    env = os.environ if env is None else env
    if disabled():
        return False, "SHIPLOOP_KEEPALIVE turns ShipLoop's hooks off"
    found = _host_session(env)
    if found is None or found[0] != "claude" or any(env.get(name) for name in NESTED_NON_CLAUDE):
        return False, "only Claude Code's hooks record Skill calls, and this is not a Claude Code session"
    binding = load_binding(*found)
    if binding is None or os.path.realpath(str(binding.get("run_dir"))) != os.path.realpath(run_dir):
        return False, "ShipLoop's hooks have not bound this Claude Code session to this run"
    if not binding.get("skill_hook"):
        return False, "the hooks that bound this session do not include the Skill-call hook"
    return True, ""


# Hosts that force a turn to end after this many stop-hook continuations.
CONTINUATION_CAPS = {"grok": 8}
# What a stop remembers about the last refusal; a re-bind of the same run keeps it (``observe``).
STOP_MEMORY = ("last_block_progress", "turn_blocks", "observed_model", "observed_effort",
               "observed_usage", "observed_action")
# A refused callback counts as progress so the host fixes and resubmits it.  No
# count of continuations without an accepted result releases the turn (owner
# 2026-10-24: no run caps); only a host's own cap above ends one.
# From this many continuations before a cap, the reason asks harder not to stop.
CAP_WARNING_MARGIN = 2


def _continue_reason(status: Mapping[str, Any], host: str = "", turn_blocks: int = 0,
                     waiting: bool = False) -> str:
    continuation = status.get("completion") or f"run `{status['next']}` and follow the packet it prints."
    text = (f"ShipLoop run {status['run_dir']} is still active at stage {status['stage']} "
            f"(revision {status['revision']}). Do not end the turn: {continuation} "
            f"If context was lost, recover with `{status['next']}`. "
            "Only an explicit user stop or pause ends the run; "
            "then run the packet's pause command.")
    if waiting:
        text += (" A background task is still running: wait for it in this turn (poll its "
                 "output), then continue the packet; do not end the turn to wait.")
    cap = CONTINUATION_CAPS.get(host)
    if cap and turn_blocks >= cap - CAP_WARNING_MARGIN:
        text += (f" This is continuation {turn_blocks} of {host}'s {cap} per turn; the host ends "
                 "the turn after that. Do not end the turn to report progress: keep following "
                 "packets until the run is done or needs the user.")
    return text


def _turn_continued(payload: Mapping[str, Any]) -> bool:
    """True when this stop follows a stop-hook continuation within the same turn."""
    if payload.get("stopHookActive") or payload.get("stop_hook_active") or payload.get("continuationActive"):
        return True
    execution_num = payload.get("executionNum")
    return isinstance(execution_num, int) and not isinstance(execution_num, bool) and execution_num > 0


def _background_tasks(payload: Mapping[str, Any]) -> bool:
    tasks = payload.get("backgroundTasks") or payload.get("background_tasks")
    return bool(tasks)


def stop(host: str, payload: Mapping[str, Any]) -> dict:
    """Decide one stop.  Returns {"decision": "continue"|"allow", ...}."""
    if payload.get("reason") not in (None, "end_turn") or _is_subagent(payload):
        # Grok's session-end stop and subagent stops never keep anything alive.
        return {"decision": "allow", "why": "not a turn end"}
    term_reason = payload.get("terminationReason")
    if term_reason not in (None, "NO_TOOL_CALL"):
        return {"decision": "allow", "why": f"not a turn end ({term_reason})"}
    if host == "antigravity" and payload.get("fullyIdle") is False:
        # Antigravity parent turns yield with fullyIdle=False while awaiting reactive
        # subagent wakeup; allow without releasing ownership or touching duplicate window.
        return {"decision": "allow", "why": "waiting on background task or subagent"}
    session = session_of(payload)
    if session is None:
        return {"decision": "allow", "why": "no session id"}
    path = _binding_path(host, session)
    with _locked(path):
        binding = load_binding(host, session)
        if binding is None:
            return {"decision": "allow", "why": "no run bound to this session"}
        with _hook_admission(binding, host, session) as launch:
            if launch is False:
                return {"decision": "allow", "why": "driver launch does not own this session"}
            last = binding.get("last_decision")
            if isinstance(last, dict) and time.time() - last.get("at", 0) < DUPLICATE_WINDOW_SECONDS:
                # A second registration of this host for the same stop.
                return {key: value for key, value in last.items() if key != "at"}
            if not _turn_continued(payload):
                binding["turn_blocks"] = 0
            status = run_status(binding["run_dir"])
            decision = _decide(host, session, binding, waiting=_background_tasks(payload), status=status, launch=launch)
            # Keep the binding available until the owner lock is acquired and release finishes.
            if decision["decision"] == "allow":
                if launch is None:
                    release_owner(binding["run_dir"], host, session)
                else:
                    _release_launch_claim(launch)
            # A release interrupted by the host must not emit usage again on retry.
            if not status.get("error") and status.get("run_id") == binding["run_id"]:
                _record_observed_model(
                    host, session, binding, payload,
                    stage=status.get("stage"), profile=status.get("profile"),
                    reviewed_stage=status.get("reviewed_stage"), run_id=status.get("run_id"),
                )
                _record_observed_usage(host, session, binding, payload,
                                       action=status.get("action") or binding.get("observed_action"),
                                       stage=status.get("stage"))
                if isinstance(status.get("action"), str) and status["action"]:
                    binding["observed_action"] = status["action"]
            if decision.pop("drop", False):
                path.unlink(missing_ok=True)
            else:
                binding["last_decision"] = {**decision, "at": time.time()}
                _write_json(path, binding)
    # The bound run, so the hook can record the decision in that run's trace.
    return {**decision, "run_dir": binding["run_dir"]}


def _decide(host: str, session: str, binding: dict, *, waiting: bool = False,
            status: Mapping[str, Any] | None = None, launch: dict | None = None) -> dict:
    """Decide whether a stop hook lets the host stop or asks it to continue the run; stopping is allowed when the
    run is unreadable, not active, owned by another session, crossed a driver routing boundary, or made no progress
    without a pending completion.
    """
    if status is None:
        status = run_status(binding["run_dir"])
    if status.get("error") or status.get("run_id") != binding["run_id"]:
        return {"decision": "allow", "drop": True,
                "why": f"run cannot be read: {status.get('error', 'run changed')}"}
    if status["status"] != "active":
        reason = status.get("status_reason")
        waiting = ((" (waiting on an outside service)" if status.get("awaiting") == "service" else " (waiting on the user)")
                   if status.get("awaiting") else "")
        return {"decision": "allow", "drop": True,
                "why": f"run is {status['status']}{waiting}" + (f": {reason}" if reason else "")}
    claimed = (claim_owner(binding["run_dir"], host, session) if launch is None
               else _claim_locked(binding["run_dir"], host, session, launch=launch))
    if not claimed:
        return {"decision": "allow", "why": "another session owns this run",
                "notice": ("ShipLoop keepalive: another session owns this run, so this one is not "
                           "kept going. Continue the run from that session, or close it and run: "
                           + status["next"])}
    from shiploop_model_routing import active_boundary
    boundary = active_boundary(
        status.get("stage"), status.get("run_id"), reviewed_stage=status.get("reviewed_stage")
    )
    if boundary is not None:
        return {"decision": "allow",
                "why": f"profile boundary reached ({boundary['from_label']} -> {boundary['to_label']} at {boundary['stage']})"}
    # Revision, callback attempts and reported loop iterations all count as progress.
    progress = status.get("progress", str(status["revision"]))
    if binding.get("last_block_progress") == progress and not waiting and not status.get("completion"):
        return {"decision": "allow", "why": "no progress",
                "notice": ("ShipLoop keepalive: the run made no progress since the last "
                           "continuation, so the turn may end. Resume with: " + status["next"])}
    binding["last_block_progress"] = progress
    binding["turn_blocks"] = int(binding.get("turn_blocks", 0)) + 1
    cap = CONTINUATION_CAPS.get(host)
    why = "run can move" + (" (background task running)" if waiting else "")
    why += f"; continuation {binding['turn_blocks']}" + (f"/{cap}" if cap else "")
    return {"decision": "continue", "why": why,
            "reason": _continue_reason(status, host, binding["turn_blocks"], waiting)}


def _log_decision(host: str, payload: Mapping[str, Any], decision: Mapping[str, Any]) -> None:
    """One line per stop decision, so "why did it stop?" has an answer."""
    session = session_of(payload) or ""
    record = {"at": time.time(), "host": host,
              "session": hashlib.sha256(session.encode()).hexdigest()[:12] if session else None,
              "decision": decision["decision"], "why": decision.get("why", "run can move")}
    try:
        path = home() / "decisions.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
    except OSError:
        pass


def host_reply(host: str, decision: Mapping[str, Any]) -> dict | None:
    """Translate a decision into the host's own stop-hook output."""
    if decision["decision"] == "continue":
        if host == "antigravity":
            return {"decision": "continue", "reason": decision["reason"]}
        if host in ("cursor", "opencode"):
            return {"followup_message": decision["reason"]}
        return {"decision": "block", "reason": decision["reason"]}
    if host == "antigravity":
        return {"decision": "allow"}
    if decision.get("notice") and host in ("claude", "grok", "codex"):
        return {"systemMessage": decision["notice"]}
    return None


def _log_error(event: str, host: str, exc: BaseException) -> None:
    try:
        path = home() / "errors.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": time.time(), "event": event, "host": host,
                                     "error": repr(exc)}) + "\n")
    except OSError:
        pass


def session_end(host: str, payload: Mapping[str, Any]) -> dict | None:
    """The host ended this session (a ``/clear``, an exit): drop its binding and release the run if it owned it, so the
    next session takes the run at once instead of waiting OWNER_STALE_SECONDS.  Returns the bound run's ``run_dir``, the
    ``host`` it was bound under and whether the claim was ``released`` (False when the stop hook had already released it,
    or another session owns the run), or None for a session bound to no run."""
    session = session_of(payload)
    if session is None or _is_subagent(payload):
        return None
    # A session-end payload may lack the per-turn fields that tell hosts apart (Codex's turn_id), so the session id,
    # which each host makes unique, is looked up under every host.
    for bound_host in dict.fromkeys((host, *HOSTS)):
        path = _binding_path(bound_host, session)
        # A driving observer can hold the binding lock before publishing the binding.
        if not path.exists() and not path.with_name(path.name + ".lock").exists():
            continue
        with _locked(path):
            binding = load_binding(bound_host, session)
            if binding is None:
                continue
            # Keep the binding retryable if the host times out waiting for the owner lock.
            with _hook_admission(binding, bound_host, session, ending=True) as launch:
                if launch is False:
                    continue
                if launch is None:
                    released = release_owner(binding["run_dir"], bound_host, session)
                else:
                    released = _release_launch_claim(launch)
                path.unlink(missing_ok=True)
            return {"run_dir": binding["run_dir"], "host": bound_host, "released": released}
    return None


def run_hook(event: str, host: str, raw: str) -> str:
    """Handle one hook call; returns what to print (may be empty).  Never raises."""
    try:
        if disabled():
            return ""
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            return ""
        sender = detected_host(payload)
        if host == AUTO:
            if os.environ.get(LAUNCH_ENV["launch"]):
                launch_host = os.environ.get(LAUNCH_ENV["host"])
                if launch_host not in HOSTS or sender not in (None, launch_host):
                    return ""
                host = launch_host
            else:
                host = resolve_auto_host(payload)
        elif sender is not None and sender != host:
            # The sender's own registration handles this event.
            return ""
        if event == "observe":
            observe(host, payload)
            return "{}" if host == "antigravity" else ""
        if event == "skill":
            skill_call(host, payload)
            return ""
        if event == "session-end":
            ended = session_end(host, payload)
            if ended:
                _log_decision(ended["host"], payload, {"decision": "release", "why": "the host ended the session"})
                session = session_of(payload)
                reason = payload.get("reason")
                from shiploop_trace import record_session_end
                record_session_end(ended["run_dir"], ended["host"], hashlib.sha256(session.encode()).hexdigest()[:12],
                                         released=ended["released"], reason=reason if isinstance(reason, str) else None)
            return ""
        decision = stop(host, payload)
        _log_decision(host, payload, decision)
        if run_dir := decision.get("run_dir"):
            from shiploop_trace import record_stop
            session = session_of(payload)
            record_stop(run_dir, host, hashlib.sha256(session.encode()).hexdigest()[:12] if session else None, decision)
        reply = host_reply(host, decision)
        return json.dumps(reply) if reply else ""
    except Exception as exc:  # noqa: BLE001 - fail open by contract
        _log_error(event, host, exc)
        return ""


# ---------------------------------------------------------------- install

OWNED_JS_HEADER = "// shiploop-keepalive: generated by shiploop-hook install; do not edit."


def _config_root() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def hook_command(event: str, host: str) -> str:
    """Shell command line a host runs for hook ``event`` on ``host``."""
    return shlex.join(["python3", str(HOOK), event, "--host", host])


def _is_owned_command(command: Any, host: str) -> bool:
    if not isinstance(command, str):
        return False
    try:
        argv = shlex.split(command)
    except ValueError:
        return False
    return (len(argv) >= 5 and Path(argv[1]).name == "shiploop-hook"
            and argv[-2:] == ["--host", host])


def _claude_style_entries(host: str) -> dict:
    """Each event's entries: Claude Code also records Skill-tool calls, the only host with that hook."""
    matcher = {"matcher": "Bash"} if host == "claude" else {}
    post = [{**matcher, "hooks": [{"type": "command", "command": hook_command("observe", host), "timeout": 30}]}]
    if host == "claude":
        post.append({"matcher": "Skill",
                     "hooks": [{"type": "command", "command": hook_command("skill", host), "timeout": 10}]})
    return {
        "PostToolUse": post,
        "Stop": [{"hooks": [{"type": "command", "command": hook_command("stop", host), "timeout": 30}]}],
        "SessionEnd": [{"hooks": [{"type": "command", "command": hook_command("session-end", host), "timeout": 10}]}],
    }


def _cursor_entries() -> dict:
    return {
        "afterShellExecution": [{"command": hook_command("observe", "cursor"), "timeout": 30}],
        # ShipLoop's own no-progress rule ends loops; the host limit is a backstop.
        "stop": [{"command": hook_command("stop", "cursor"), "timeout": 30, "loop_limit": 50}],
        "sessionEnd": [{"command": hook_command("session-end", "cursor"), "timeout": 10}],
    }


ANTIGRAVITY_HOOK_KEY = "shiploop-keepalive"


def _antigravity_entry() -> dict:
    return {
        "PostToolUse": [{"matcher": "run_command", "hooks": [{"type": "command",
                         "command": hook_command("observe", "antigravity"), "timeout": 30}]}],
        "Stop": [{"type": "command", "command": hook_command("stop", "antigravity"), "timeout": 30}],
    }


def _load_antigravity_config(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = _read_json(path)
    except ValueError as exc:
        raise InstallError(f"{path} is not valid JSON ({exc}); left untouched") from exc
    if not isinstance(data, dict):
        raise InstallError(f"{path} must contain a JSON object; left untouched")
    return data


def _antigravity_owned_commands(data: Mapping[str, Any]) -> list[str]:
    owned = []
    for hook_spec in data.values():
        if not isinstance(hook_spec, Mapping):
            continue
        for event_entries in hook_spec.values():
            if not isinstance(event_entries, list):
                continue
            for entry in event_entries:
                for command in _entry_commands(entry):
                    if _is_owned_command(command, "antigravity"):
                        owned.append(command)
    return owned


def _merge_antigravity(data: Mapping[str, Any], remove: bool) -> dict:
    updated: dict[str, Any] = {}
    for key, spec in data.items():
        if key == ANTIGRAVITY_HOOK_KEY:
            continue
        if isinstance(spec, Mapping):
            cleaned_spec: dict[str, Any] = {}
            for event_name, entries in spec.items():
                if not isinstance(entries, list):
                    cleaned_spec[event_name] = entries
                    continue
                kept = [entry for entry in entries
                        if not any(_is_owned_command(c, "antigravity") for c in _entry_commands(entry))]
                if kept or event_name not in ("PostToolUse", "Stop"):
                    cleaned_spec[event_name] = kept
            if cleaned_spec:
                updated[key] = cleaned_spec
        else:
            updated[key] = spec
    if not remove:
        updated[ANTIGRAVITY_HOOK_KEY] = _antigravity_entry()
    return updated


class InstallError(RuntimeError):
    """A config file exists but is not something this installer may edit."""


def _load_config(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = _read_json(path)
    except ValueError as exc:
        raise InstallError(f"{path} is not valid JSON ({exc}); left untouched") from exc
    if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
        raise InstallError(f"{path} does not have the expected hooks object; left untouched")
    return data


def _entry_commands(entry: Any) -> list:
    if not isinstance(entry, dict):
        return []
    nested = entry.get("hooks")
    if isinstance(nested, list):
        return [item.get("command") for item in nested if isinstance(item, dict)]
    return [entry.get("command")]


def _merge(data: dict, host: str, wanted: Mapping[str, list] | None) -> dict:
    """Remove this host's owned entries, then add ``wanted`` (None = uninstall)."""
    hooks = data.setdefault("hooks", {})
    for event in list(hooks):
        entries = hooks[event]
        if not isinstance(entries, list):
            continue
        kept = [entry for entry in entries
                if not any(_is_owned_command(command, host) for command in _entry_commands(entry))]
        if kept:
            hooks[event] = kept
        else:
            del hooks[event]
    for event, entries in (wanted or {}).items():
        hooks.setdefault(event, []).extend(entries)
    if not hooks:
        del data["hooks"]
    return data


def config_path(host: str) -> Path:
    """Path of the hook configuration file for ``host``."""
    if host == "antigravity":
        return Path.home() / ".gemini" / "config" / "hooks.json"
    if host == "claude":
        return Path.home() / ".claude" / "settings.json"
    if host == "codex":
        return Path.home() / ".codex" / "hooks.json"
    if host == "cursor":
        return Path.home() / ".cursor" / "hooks.json"
    if host == "grok":
        return Path.home() / ".grok" / "hooks" / "shiploop-keepalive.json"
    if host == "opencode":
        return _config_root() / "opencode" / "plugins" / "shiploop-keepalive.js"
    raise InstallError(f"unknown host {host!r}")


def _opencode_plugin() -> str:
    template = (HOOKS_DIR / "opencode-keepalive.js").read_text(encoding="utf-8")
    return OWNED_JS_HEADER + "\n" + template.replace("__SHIPLOOP_HOOK__", json.dumps(str(HOOK)))


def _desired(host: str) -> Mapping[str, list]:
    if host == "antigravity":
        return _antigravity_entry()
    return _cursor_entries() if host == "cursor" else _claude_style_entries(host)


def _desired_commands(host: str) -> list:
    """Every command the wanted entries run."""
    return [command for entries in _desired(host).values() for entry in entries for command in _entry_commands(entry)]


def status(host: str) -> str:
    """installed | stale | absent | foreign"""
    path = config_path(host)
    if host == "opencode":
        if not path.exists():
            return "absent"
        text = path.read_text(encoding="utf-8")
        if not text.startswith(OWNED_JS_HEADER):
            return "foreign"
        return "installed" if text == _opencode_plugin() else "stale"
    if host == "antigravity":
        try:
            data = _load_antigravity_config(path)
        except InstallError:
            return "foreign"
        owned = _antigravity_owned_commands(data)
        if not owned:
            return "absent"
        return "installed" if set(owned) == set(_desired_commands(host)) else "stale"
    try:
        data = _load_config(path)
    except InstallError:
        return "foreign"
    owned = [command for entries in data.get("hooks", {}).values() if isinstance(entries, list)
             for entry in entries for command in _entry_commands(entry)
             if _is_owned_command(command, host)]
    if not owned:
        return "absent"
    return "installed" if set(owned) == set(_desired_commands(host)) else "stale"


def install(host: str, *, remove: bool = False, dry_run: bool = False) -> str:
    """Install (or remove) this host's hooks; returns a one-line report."""
    path = config_path(host)
    verb = "remove" if remove else "install"
    if host == "opencode":
        current = status(host)
        if current == "foreign":
            raise InstallError(f"{path} exists and was not written by shiploop-hook; left untouched")
        if remove:
            if current == "absent":
                return f"opencode: nothing to remove at {path}"
            if not dry_run:
                path.unlink()
            return f"opencode: {'would remove' if dry_run else 'removed'} {path}"
        if not dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_opencode_plugin(), encoding="utf-8")
        return f"opencode: {'would write' if dry_run else 'wrote'} {path}"
    if host == "antigravity":
        data = _load_antigravity_config(path)
        updated = _merge_antigravity(data, remove=remove)
        if updated == data:
            return f"{host}: {path} already {'clean' if remove else 'up to date'}"
        if not dry_run:
            if not updated:
                path.unlink(missing_ok=True)
            else:
                _write_json(path, updated)
        done = {"install": ("would add ShipLoop hooks to", "added ShipLoop hooks to"),
                "remove": ("would remove ShipLoop hooks from", "removed ShipLoop hooks from")}[verb]
        return f"{host}: {done[0] if dry_run else done[1]} {path}"
    data = _load_config(path)
    if host == "cursor" and not remove:
        data.setdefault("version", 1)
    updated = _merge(json.loads(json.dumps(data)), host, None if remove else _desired(host))
    if updated == data:
        return f"{host}: {path} already {'clean' if remove else 'up to date'}"
    if not dry_run:
        # A hooks file left holding nothing but a version stamp is removed;
        # Claude's settings.json carries other settings and always stays.
        if host != "claude" and not set(updated) - {"version"}:
            path.unlink(missing_ok=True)
        else:
            _write_json(path, updated)
    done = {"install": ("would add ShipLoop hooks to", "added ShipLoop hooks to"),
            "remove": ("would remove ShipLoop hooks from", "removed ShipLoop hooks from")}[verb]
    return f"{host}: {done[0] if dry_run else done[1]} {path}"


# Each host's marker and session variables in the shell commands it runs.
# Grok comes before Antigravity and Claude: nested hosts inherit their launcher's variables.
SESSION_ENV = (("grok", "GROK_AGENT", "GROK_SESSION_ID"),
               ("antigravity", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID"),
               ("claude", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID"))
HEALTH_REMEDY = {
    "antigravity": "install ShipLoop's Antigravity plugin or run `scripts/shiploop-hook install --host antigravity`, then start a new Antigravity session",
    "grok": ("restart Grok so its leader loads the ShipLoop plugin hooks (or run "
             "`scripts/shiploop-hook install --host grok`)"),
    "claude": "check /hooks lists ShipLoop's Stop hook, and restart Claude Code after a plugin update",
}


def _host_session(env: Mapping[str, str]) -> tuple[str, str] | None:
    for host, marker, variable in SESSION_ENV:
        if env.get(marker) and env.get(variable):
            return host, env[variable]
    return None



def _process_matches(process: Any, table: Mapping[int, dict]) -> bool:
    if not isinstance(process, dict) or not isinstance(process.get("pid"), int):
        return False
    row = table.get(process["pid"])
    return row is not None and row["start"] == process.get("start")


def driver_owner_confirmed(env: Mapping[str, str]) -> bool:
    """Read the current drive's exact ownership for the caller's native session."""
    scope = {key: env.get(variable, "") for key, variable in LAUNCH_ENV.items()}
    host = scope["host"]
    run_dir = scope["run_dir"]
    if host not in HOSTS or not all(scope.values()):
        return False
    if host == "codex":
        session = env.get("CODEX_THREAD_ID", "")
    else:
        detected = _host_session(env)
        session = detected[1] if detected and detected[0] == host else ""
    if not session:
        return False
    try:
        table = _processes(timeout=1, check=True)
        if not table:
            return False
        with _locked(_binding_path(host, session), read_only=True), _locked(_owner_path(run_dir), read_only=True):
            launch = _load_launch(run_dir)
            binding = load_binding(host, session)
            now = time.time()
            deadline = launch.get("deadline")
            if (binding is None or not _same_launch(binding, scope) or not _same_launch(launch, scope)
                    or launch.get("session") != session or launch.get("ended")
                    or not isinstance(deadline, (int, float)) or not now < deadline < float("inf")
                    or not _process_matches(launch.get("driver"), table)):
                return False
            owner = _load_owner(run_dir, strict=True)
            process = owner.get("process")
            return (_launch_owns(launch, owner) and 0 <= now - owner.get("seen", 0) < OWNER_STALE_SECONDS
                    and (process is None or _process_matches(process, table)))
    except (OSError, OverflowError, RecursionError, TypeError, ValueError):
        return False


def health_notice(run_dir: str, env: Mapping[str, str] | None = None) -> str | None:
    """Warn once when this host session has printed packets but its keepalive never bound.

    The observe hook binds a session after its first ShipLoop command, so a
    second packet with no binding ever seen means the host is not running the
    hooks.  A session bound once and later released (a pause, a block) never warns.
    Never raises.
    """
    try:
        env = os.environ if env is None else env
        found = _host_session(env)
        if disabled() or found is None:
            return None
        host, session = found
        path = home() / "health" / f"{host}-{hashlib.sha256(session.encode()).hexdigest()[:32]}.json"
        with _locked(path):
            try:
                record = _read_json(path)
            except (OSError, ValueError):
                record = {}
            if record.get("run_dir") != run_dir:
                record = {"run_dir": run_dir}
            binding = load_binding(host, session)
            if binding is not None and binding.get("run_dir") == run_dir:
                record["bound"] = True
            record["packets"] = int(record.get("packets", 0)) + 1
            notice = None
            if not record.get("bound") and record["packets"] >= 2 and not record.get("warned"):
                record["warned"] = True
                notice = (f"ShipLoop keepalive is not active in this {host} session: its hooks have "
                          "not bound this run, so the host may end the turn mid-run. To fix it, "
                          + HEALTH_REMEDY.get(host, "check the host's hooks") + ".")
            _write_json(path, record)
        return notice
    except Exception:  # noqa: BLE001 - a diagnostic must never block ShipLoop
        return None


# Hosts that never run a plugin's hooks, keyed to the variable the host sets
# in every shell command it runs.  Grok 1.0.41 lists the ShipLoop plugin's
# hooks but never dispatches them (headless or interactive, trusted or not),
# so ShipLoop installs its global hooks there the first time it runs.
SELF_INSTALL = {"grok": "GROK_AGENT"}


def _script_free(command: str) -> str:
    """An owned command with its shiploop-hook path left out."""
    argv = shlex.split(command)
    return shlex.join(argv[:1] + argv[2:])


def _working_copy(host: str) -> bool:
    """True when this host's owned hooks are the wanted set from any existing ShipLoop copy.

    A host can load ShipLoop from more than one installed copy; a hook that
    already runs a present copy is left alone rather than rewritten each time
    another copy runs.
    """
    data = _load_config(config_path(host))
    owned = [command for entries in data.get("hooks", {}).values() if isinstance(entries, list)
             for entry in entries for command in _entry_commands(entry)
             if _is_owned_command(command, host)]
    wanted = {_script_free(command) for command in _desired_commands(host)}
    return ({_script_free(command) for command in owned} == wanted
            and all(Path(shlex.split(command)[1]).is_file() for command in owned))


def ensure_hooks(env: Mapping[str, str] | None = None) -> str | None:
    """Install or repair the calling host's global hooks when its plugin hooks never run.

    Returns a one-line notice when it wrote a file, else None.  Never raises:
    keepalive is optional, and a failure here must not block ShipLoop.
    """
    env = os.environ if env is None else env
    if disabled():
        return None
    for host, variable in SELF_INSTALL.items():
        if env.get(variable) != "1":
            continue
        try:
            current = status(host)
            if current in ("installed", "foreign") or (current == "stale" and _working_copy(host)):
                return None
            install(host)
        except (InstallError, OSError, ValueError):
            return None
        verb = "installed" if current == "absent" else "updated"
        return (f"ShipLoop keepalive: {verb} the {host} hooks in {config_path(host)} ({host} does not "
                f"run plugin hooks). New {host} sessions load them; this session is not protected until "
                f"you open /hooks and press r, and a headless session never is, so do not end the turn "
                f"while a ShipLoop command runs.")
    return None


TRUST_NOTES = {
    "codex": "Codex asks you to trust new hooks once; approve the ShipLoop entries when prompted.",
    "cursor": "Cursor's stop hook does not fire in `cursor-agent -p`; use shiploop-drive for unattended runs.",
    "opencode": "`opencode run` exits before a plugin's follow-up is answered; use shiploop-drive for unattended runs.",
}


# ---------------------------------------------------------------- driver

RESUMING_HOSTS = ("cursor", "opencode")
EXIT_DONE, EXIT_NEEDS_USER, EXIT_STUCK, EXIT_CAP = 0, 3, 4, 5


def _driver_prompt(
    status: Mapping[str, Any],
    *,
    switched_from: str | None = None,
    switched_to: str | None = None,
) -> str:
    handoff = ""
    if switched_from and switched_to:
        run_dir = status.get("run_dir") or "RUN"
        repo_dir = status.get("repo") or "."
        handoff = (
            f"Profile handoff ({switched_from} -> {switched_to}): ground in `{run_dir}/context-index.md` "
            "(`## Planning basis`, `spec` defaults, `plan` assumptions, `experiments/`), "
            f"`{repo_dir}/docs/shiploop/` (`spec.md`, `architecture.md` `### Design basis`, `environment.md`), "
            f"and `{run_dir}/request.md` before planning or editing. "
        )
    check = shlex.join(["python3", str(SCRIPTS / "shiploop-child"), "--check-owner"])
    return (f"First run `{status['next']}` once on its own to recover the current action, existing artifacts and "
            "exit/repeat conditions in this fresh session. Continue only its remaining work and exact callback; "
            "do not restart, reissue or replay recorded work. "
            f"Before optional delegation, run `{check}`. Delegate optional work only if it reports confirmed. "
            "Preserve issued assignments and required independent review. " + handoff + _continue_reason(status))


def host_argv(host: str, prompt: str, session: str | None, extra: list[str]) -> list[str]:
    """Command line that starts a non-interactive ``host`` session with ``prompt`` (resuming ``session`` where the
    host supports it).
    """
    import shiploop_model_routing as model_routing

    host = model_routing.normalize_host(host)
    if host == "antigravity":
        return ["agy", *(["--resume", session] if session else []), *extra, f"--print={prompt}"]
    if host == "claude":
        return ["claude", "-p", *(["--resume", session] if session else []), prompt, *extra]
    if host == "grok":
        return ["grok", "-p", *(["--resume", session] if session else []), prompt, *extra]
    if host == "codex":
        if session:
            return ["codex", "exec", "resume", *extra, session, prompt]
        return ["codex", "exec", *extra, prompt]
    if host == "cursor":
        return ["cursor-agent", "-p", *(["--resume", session] if session else []), *extra, prompt]
    if host == "opencode":
        return ["opencode", "run", *(["--session", session] if session else []), *extra, prompt]
    raise ValueError(f"unknown host {host!r}")


def drive(host: str, run_dir: str, *, session_timeout: int, extra: list[str], cwd: str | None,
          max_minutes: int | None = None, out: Callable[[str], Any] = print,
          runner: Callable[..., Any] = subprocess.run, clock: Callable[[], float] = time.monotonic,
          routing: Mapping[str, Any] | None = None) -> int:
    """Start or resume host sessions until the run stops being active.

    No ceiling by default (owner, 2026-10-28: runs are meant to go on for a very long time); ``max_minutes``, when
    given, bounds the whole drive by wall clock.  When ``routing`` is given, each session receives its resolved
    profile target and stops cleanly at profile boundaries so the driver can switch models or harnesses.
    """
    if session_timeout < 1 or (max_minutes is not None and max_minutes < 1):
        raise ValueError(f"shiploop-drive needs session_timeout >= 1 and, when given, max_minutes >= 1, "
                         f"got {session_timeout} and {max_minutes}")
    import shiploop_model_routing as model_routing

    host = model_routing.normalize_host(host)
    normalized_routing = model_routing.load_config(routing) if routing is not None else None
    status = run_status(run_dir)
    if status.get("error"):
        out(f"shiploop-drive: cannot read the run: {status['error']}")
        return EXIT_NEEDS_USER
    run_dir = str(Path(status["run_dir"]).resolve())
    run_id = status["run_id"]
    logs = home() / "drive" / run_id
    logs.mkdir(parents=True, exist_ok=True)
    journal = logs / "drive.log"
    # One driver per run: a second one would start competing host sessions.
    lock_fd = os.open(logs / "driver.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(lock_fd)
        out(f"shiploop-drive: another shiploop-drive is already running this run ({run_dir}).")
        return EXIT_NEEDS_USER
    try:
        deadline = None if max_minutes is None else clock() + max_minutes * 60
        return _drive_sessions(host, run_dir, run_id, logs, journal, deadline=deadline, max_minutes=max_minutes,
                               session_timeout=session_timeout, extra=extra, cwd=cwd,
                               out=out, runner=runner, clock=clock, routing=normalized_routing)
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def _sessions_path(run_id: str) -> Path:
    return home() / "drive" / run_id / "sessions.json"


def _load_sessions(path: Path, run_dir: str, run_id: str) -> dict | None:
    try:
        data = _read_json(path)
    except (OSError, ValueError):
        return None
    if (isinstance(data, dict) and data.get("version") == 1 and data.get("run_dir") == run_dir
            and data.get("run_id") == run_id and isinstance(data.get("sessions"), dict)):
        return data
    return None


def _persist_launch_session(launch: Mapping[str, Any], session: str) -> None:
    """Persist the first verified claim while the matching reservation is held."""
    run_id = launch["run_id"]
    path = _sessions_path(run_id)
    history = _load_sessions(path, launch["run_dir"], run_id)
    if history is not None:
        history["sessions"][launch["host"]] = {
            "session": session, "launch": launch["launch"], "target": launch["target"],
        }
        history.update(last_target=launch["target"], last_label=launch["target_label"])
        _write_json(path, history)


def _resume_record(sessions: Mapping[str, Any], host: str) -> dict | None:
    entry = sessions.get(host)
    if isinstance(entry, dict) and all(isinstance(entry.get(key), str) and entry[key] for key in ("launch", "session")):
        return entry
    return None


def _reserve_launch(run_dir: str, run_id: str, host: str, resume: dict | None, *,
                    history: dict, target_key: str | None, target_label: str | None,
                    remaining: Callable[[], float]) -> dict | None:
    pid = os.getpid()
    row = _processes().get(pid)
    launch = {
        "launch": secrets.token_hex(16), "host": host, "run_dir": run_dir, "run_id": run_id,
        "expected": resume["session"] if resume else None, "resume_launch": resume["launch"] if resume else None,
        "target": target_key, "target_label": target_label,
        "driver": {"pid": pid, "start": row["start"]} if row else None,
    }
    with _locked(_owner_path(run_dir)):
        if _live_launch(_load_launch(run_dir)) or _owner_is_live(_load_owner(run_dir, strict=True)):
            return None
        if remaining() <= 0:
            return None
        # Invalidate the prior session before asking a host to create a fresh one.
        if resume is None:
            history["sessions"].pop(host, None)
        _write_json(_sessions_path(run_id), history)
        timeout = remaining()
        if timeout <= 0:
            return None
        launch["deadline"] = time.time() + timeout
        _write_json(_launch_path(run_dir), launch)
    return launch


def _finish_launch(launch: Mapping[str, Any]) -> dict | None:
    run_dir = launch["run_dir"]
    with _locked(_owner_path(run_dir)):
        try:
            receipt = _load_launch(run_dir)
        except RecursionError:
            return None
        if _same_launch(receipt, launch):
            try:
                _release_launch_claim(receipt, end_admission=False)
            finally:
                _launch_path(run_dir).unlink(missing_ok=True)
            return receipt
    return None


def _output_text(output: str | bytes | None) -> str:
    return output.decode("utf-8", errors="replace") if isinstance(output, bytes) else output or ""


def _journal_ownership(host: str, extra: list[str], stdout: str, receipt: Mapping[str, Any] | None) -> str:
    options = extra[:extra.index("--")] if "--" in extra else extra
    if host != "codex" or "--json" not in options or receipt is None:
        return "unverified"
    thread_id = None
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        except RecursionError:
            return "unverified"
        if not isinstance(event, dict) or event.get("type") != "thread.started":
            continue
        started = event.get("thread_id")
        if not isinstance(started, str) or not started.strip() or thread_id not in (None, started):
            return "unverified"
        thread_id = started
    if thread_id is None:
        return "unverified"
    if "session" not in receipt:
        return "missing_claim"
    claimed = receipt["session"]
    if not isinstance(claimed, str) or not claimed or receipt.get("expected") not in (None, claimed):
        return "unverified"
    return "matched" if thread_id == claimed else "mismatch"


def _drive_sessions(host: str, run_dir: str, run_id: str, logs: Path, journal: Path, *, deadline: float | None,
                    max_minutes: int | None, session_timeout: int, extra: list[str], cwd: str | None,
                    out: Callable[[str], Any], runner: Callable[..., Any], clock: Callable[[], float],
                    routing: dict[str, Any] | None = None) -> int:
    """Run host sessions in turn, checking the run's status around each; stops when the run is no longer active,
    needs the user or stalls, or when a given wall-clock ``deadline`` passes.  A session never runs past that deadline:
    its timeout is cut to the time left.
    """
    import shiploop_model_routing as model_routing

    stalled = 0
    number = 0
    routing_file = logs / "routing.json"
    sessions_file = _sessions_path(run_id)

    def remaining() -> float:
        return session_timeout if deadline is None else min(session_timeout, deadline - clock())

    if routing is not None:
        _write_json(routing_file, routing)
    while deadline is None or clock() < deadline:
        number += 1
        before = run_status(run_dir)
        if before.get("error"):
            out(f"shiploop-drive: cannot read the run: {before['error']}")
            return EXIT_NEEDS_USER
        if before.get("run_id") != run_id:
            out("shiploop-drive: the run identity changed. Restart the driver for the new run.")
            return EXIT_NEEDS_USER
        if before["status"] != "active":
            out(f"shiploop-drive: run is {before['status']} after {number - 1} session(s).")
            return EXIT_DONE if before["status"] == "done" else EXIT_NEEDS_USER
        target = (
            model_routing.resolve(routing, before.get("stage"), host, reviewed_stage=before.get("reviewed_stage"))
            if routing is not None
            else None
        )
        active_host = target.host if target is not None else host
        history = _load_sessions(sessions_file, run_dir, run_id)
        if history is None:
            history = {"version": 1, "run_dir": run_dir, "run_id": run_id, "sessions": {}}
        resume = _resume_record(history["sessions"], active_host)
        run_env = {key: value for key, value in os.environ.items() if not key.startswith("SHIPLOOP_DRIVE_")}
        run_env["SHIPLOOP_KEEPALIVE_HOME"] = str(home().resolve())
        if target is not None:
            last_target_key = history.get("last_target")
            last_target_label = history.get("last_label")
            same_target = last_target_key is not None and last_target_key == target.target_key
            if resume and target.resume != "warm" and (not same_target or resume.get("target") != target.target_key):
                resume = None
            session = resume["session"] if resume else None
            switched = last_target_key is not None and last_target_key != target.target_key
            prompt = (
                _continue_reason(before)
                if (session and active_host in RESUMING_HOSTS and not switched)
                else _driver_prompt(
                    before,
                    switched_from=(last_target_label or "previous profile") if (switched and not session) else None,
                    switched_to=target.label if (switched and not session) else None,
                )
            )
            session_extra = [*extra, *model_routing.host_model_args(active_host, target)]
            run_env.update({
                "SHIPLOOP_DRIVE_ROUTING": str(routing_file.resolve()),
                "SHIPLOOP_DRIVE_HOST": host,
                "SHIPLOOP_DRIVE_TARGET": target.target_key,
                "SHIPLOOP_DRIVE_LABEL": target.label,
            })
        else:
            if active_host not in RESUMING_HOSTS:
                resume = None
            session = resume["session"] if resume else None
            prompt = _continue_reason(before) if session else _driver_prompt(before)
            session_extra = extra
        argv = host_argv(active_host, prompt, session, session_extra)
        started = clock()
        run_kwargs: dict[str, Any] = {
            "cwd": cwd or before.get("repo") or None,
            "capture_output": True,
            "text": True,
            "stdin": subprocess.DEVNULL,
        }
        try:
            launch = _reserve_launch(
                run_dir, run_id, active_host, resume, history=history, remaining=remaining,
                target_key=target.target_key if target is not None else None,
                target_label=target.label if target is not None else None,
            )
        except (OSError, ValueError) as exc:
            out(f"shiploop-drive: cannot verify ownership of {run_dir}: {exc}")
            return EXIT_NEEDS_USER
        if launch is None:
            if remaining() <= 0:
                number -= 1
                break
            out(f"shiploop-drive: another session owns {run_dir}. Continue there or close it before restarting the driver.")
            return EXIT_NEEDS_USER
        run_kwargs["env"] = {**run_env, **{env: launch[key] for key, env in LAUNCH_ENV.items()}}
        try:
            timeout = min(remaining(), launch["deadline"] - time.time())
            if timeout <= 0:
                number -= 1
                if remaining() <= 0:
                    break
                out("shiploop-drive: the launch reservation expired before the host could start. Restart the driver.")
                return EXIT_NEEDS_USER
            proc = runner(argv, timeout=timeout, **run_kwargs)
            code, stdout, stderr = proc.returncode, _output_text(proc.stdout), _output_text(proc.stderr)
        except subprocess.TimeoutExpired as exc:
            code, stdout, stderr = "timeout", _output_text(exc.stdout), _output_text(exc.stderr)
        except OSError as exc:
            out(f"shiploop-drive: cannot start {argv[0]}: {exc}")
            return EXIT_NEEDS_USER
        finally:
            ended_at = datetime.now(timezone.utc).isoformat()  # noqa: UP017 - Python 3.9 floor
            receipt = _finish_launch(launch)
        session_log = logs / f"session-{number}.log"
        session_log.write_text(f"$ {shlex.join(argv)}\n{stdout}\n--- stderr ---\n{stderr}", encoding="utf-8")
        after = run_status(run_dir)
        moved = not after.get("error") and after["revision"] != before["revision"]
        entry: dict[str, Any] = {
            "session": number, "host": active_host, "resumed": session, "exit": code,
            "seconds": round(clock() - started), "revision": [before["revision"], after.get("revision")],
            "status": after.get("status"), "log": str(session_log), "ended_at": ended_at,
            "ownership": _journal_ownership(active_host, extra, stdout, receipt),
        }
        if target is not None:
            entry["profile"] = target.profile
            entry["target"] = target.label
            entry["model"] = target.model
            entry["effort"] = target.effort
            entry["stage"] = [before.get("stage"), after.get("stage")]
        with journal.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
        out("shiploop-drive: " + json.dumps(entry))
        if not moved and code not in (0, "timeout"):
            out(f"shiploop-drive: {active_host} exited with {code} without advancing the run; "
                f"it may have failed to start. See {session_log}")
            return EXIT_STUCK
        stalled = 0 if moved else stalled + 1
        if stalled >= 2 and (code == "timeout" or not after.get("completion")):
            out(f"shiploop-drive: two sessions in a row made no progress; stopping. See {journal}")
            return EXIT_STUCK
    out(f"shiploop-drive: reached --max-minutes {max_minutes} after {number} session(s); the run is still active. "
        "Run shiploop-drive again to continue it.")
    return EXIT_CAP


# ---------------------------------------------------------------- CLIs

def hook_main(argv: list[str] | None = None) -> int:
    """Entry point of ``shiploop-hook``: host events (observe, stop, skill, session-end) and install, uninstall, status."""
    parser = argparse.ArgumentParser(
        prog="shiploop-hook",
        description="Keep a ShipLoop run moving across host turns (see references/keepalive.md).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("observe", "stop", "skill", "session-end"):
        event = sub.add_parser(name, help=f"host hook event: {name} (reads the payload on stdin)")
        event.add_argument("--host", choices=(*HOSTS, AUTO), required=True)
    for name in ("install", "uninstall", "status"):
        action = sub.add_parser(name, help=f"{name} the keepalive hooks for hosts")
        action.add_argument("--host", choices=HOSTS, action="append", required=True)
        if name != "status":
            action.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.command in ("observe", "stop", "skill", "session-end"):
        try:
            payload = sys.stdin.read()
        except (AttributeError, OSError, ValueError):  # no stdin, or bytes that are not text: nothing to read, never a failure
            payload = ""
        reply = run_hook(args.command, args.host, payload)
        if reply:
            print(reply)
        return 0
    worst = 0
    for host in args.host:
        try:
            if args.command == "status":
                print(f"{host}: {status(host)} ({config_path(host)})")
                continue
            print(install(host, remove=args.command == "uninstall", dry_run=args.dry_run))
            if args.command == "install" and host in TRUST_NOTES:
                print(f"  note: {TRUST_NOTES[host]}")
        except InstallError as exc:
            print(f"{host}: refused: {exc}", file=sys.stderr)
            worst = 3
    return worst


def _positive_int(raw: str) -> int:
    """argparse type: an integer of at least 1."""
    try:
        value = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be a whole number, got {raw!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {value}")
    return value


def drive_main(argv: list[str] | None = None) -> int:
    """Entry point of ``shiploop-drive``: run host sessions until the run is done, paused, blocked or stuck."""
    import shiploop_model_routing as model_routing

    parser = argparse.ArgumentParser(
        prog="shiploop-drive",
        description="Run host sessions until a ShipLoop run is done, paused, blocked or stuck. "
                    "Arguments after -- go to the host command unchanged (model, permissions).")
    parser.add_argument("--host", choices=(*HOSTS, "agy"),
                        help="default host CLI (required unless --routing pins hosts on both planning and execution)")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--max-minutes", type=_positive_int,
                        help="optional wall-clock ceiling for the whole drive; none unless given")
    parser.add_argument("--session-timeout", type=_positive_int, default=3600, help="seconds per host session")
    parser.add_argument("--cwd", help="directory to run the host in (default: the run's repository)")
    parser.add_argument("--routing",
                        help="optional JSON file, inline JSON, or 'default' preset mapping planning/execution profiles to models")
    parser.add_argument("--no-routing", action="store_true",
                        help="disable built-in per-host default routing and inherit host/CLI flags after --")
    parser.add_argument("--plan-reflect-and-improve", action="store_true",
                        help="also route reflect-and-revise and all improve stages to the planning profile "
                             "(off by default to maximize prompt cache hits)")
    parser.add_argument("--planning-model", help="optional model for planning stages")
    parser.add_argument("--planning-effort", help="optional reasoning effort for planning stages")
    parser.add_argument("--planning-host", choices=(*HOSTS, "agy"), help="optional host override for planning stages")
    parser.add_argument("--execution-model", help="optional model for execution stages")
    parser.add_argument("--execution-effort", help="optional reasoning effort for execution stages")
    parser.add_argument("--execution-host", choices=(*HOSTS, "agy"), help="optional host override for execution stages")
    parser.add_argument("--review-model", help="optional model override for improve stages")
    parser.add_argument("--review-effort", help="optional reasoning effort override for improve stages")
    parser.add_argument("--review-host", choices=(*HOSTS, "agy"), help="optional host override for improve stages")
    parser.add_argument("--resume-mode", choices=model_routing.RESUME_MODES,
                        help="with routing enabled: fresh (default, fresh session on model switch, warm on same-target restart) or warm (--resume across model switches)")
    raw = list(sys.argv[1:] if argv is None else argv)
    extra: list[str] = []
    if "--" in raw:
        split = raw.index("--")
        raw, extra = raw[:split], raw[split + 1:]
    args = parser.parse_args(raw)
    cli_routing = model_routing.from_cli_flags(
        planning_model=args.planning_model,
        planning_effort=args.planning_effort,
        planning_host=args.planning_host,
        execution_model=args.execution_model,
        execution_effort=args.execution_effort,
        execution_host=args.execution_host,
        review_model=args.review_model,
        review_effort=args.review_effort,
        review_host=args.review_host,
        resume_mode=args.resume_mode,
    )
    if args.routing and cli_routing is not None:
        parser.error("pass either --routing or --planning-*/--execution-* flags, not both")
    if args.no_routing and (args.routing or cli_routing is not None or args.plan_reflect_and_improve):
        parser.error("pass --no-routing without --routing, --plan-reflect-and-improve, or --planning-*/--execution-* flags")
    try:
        explicit_routing = model_routing.load_config(args.routing) if args.routing else cli_routing
    except (OSError, ValueError) as exc:
        parser.error(f"invalid routing configuration: {exc}")
    host = args.host
    if not host:
        if explicit_routing and args.planning_host and args.execution_host:
            host = args.planning_host
        elif explicit_routing:
            # Allow omitting --host when both planning and execution resolve to explicit hosts.
            p_res = model_routing.resolve(explicit_routing, "plan", "claude")
            e_res = model_routing.resolve(explicit_routing, "implement", "claude")
            p_bucket = explicit_routing.get("planning")
            e_bucket = explicit_routing.get("execution")
            if (isinstance(p_bucket, Mapping) and p_bucket.get("host")
                    and isinstance(e_bucket, Mapping) and e_bucket.get("host")
                    and p_res is not None and e_res is not None):
                host = p_res.host
            else:
                parser.error("--host is required unless routing specifies explicit hosts for both planning and execution")
        else:
            parser.error("--host is required")
    if explicit_routing is not None:
        routing = explicit_routing
    elif args.no_routing or model_routing.extra_sets_model(extra):
        routing = None
    else:
        routing = model_routing.default_routing(host)
    if args.plan_reflect_and_improve:
        if routing is None:
            parser.error("--plan-reflect-and-improve requires routing to be enabled")
        routing = {**routing, "plan_reflect_and_improve": True}
    return drive(host, str(Path(args.run_dir).expanduser().resolve()),
                 max_minutes=args.max_minutes, session_timeout=args.session_timeout,
                 extra=extra, cwd=args.cwd, routing=routing)
