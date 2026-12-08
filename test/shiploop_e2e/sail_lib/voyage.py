"""Main sea-trial voyage controller for Sail the ShipLoop (sail.py)."""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import inspect
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Mapping, Sequence

HARNESS = Path(__file__).resolve().parents[1]
ROOT = HARNESS.parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import hosts  # noqa: E402
import iterate  # noqa: E402
import judge  # noqa: E402
import ladder  # noqa: E402
import learning_records  # noqa: E402
import lifecycle  # noqa: E402
import listeners  # noqa: E402
import review as reviewer  # noqa: E402
import run as runner  # noqa: E402

from . import delivery as delivery_mod  # noqa: E402
from . import dossier as dossier_mod  # noqa: E402
from . import fixer  # noqa: E402
from . import git_ops  # noqa: E402
from . import holistic as holistic_mod  # noqa: E402
from . import hub as hub_mod  # noqa: E402
from . import report  # noqa: E402
from . import triage as triage_mod  # noqa: E402
from . import voyages as voyages_mod  # noqa: E402

MAX_ASSESSMENT_RETRIES = 3

# The roles a voyage runs on when no flag names them (the owner's decision D5 of 2026-12-07): the subject is the driver
# under test, Sonnet at medium (`--host codex --effort medium` sails Sol at medium); the improver (with its repair
# session) is Opus at xhigh. Every other E2E driver keeps hosts.ROLE_DEFAULTS.
# The reviewer and the judge keep the harness's own defaults: the judge needs a read-only sandbox, which judge.py has on
# judge.JUDGE_HOSTS only, and the reviewer is read-only on Antigravity only.
HARNESS_DEFAULT_ROLES = ("reviewer", "judge")
SAIL_ROLE_DEFAULTS: dict[str, dict[str, Any]] = {
    "subject": {"host": "claude", "model": hosts.HOST_DEFAULTS["claude"]["model"], "effort": "medium"},
    "reviewer": dict(hosts.ROLE_DEFAULTS["reviewer"]),
    "judge": dict(hosts.ROLE_DEFAULTS["judge"]),
    "improver": {"host": "claude", "model": hosts.CLAUDE_OPUS_MODEL, "effort": "xhigh"},
}
ROLE_KEYS = ("host", "model", "effort")

# After Ctrl-C (SIGINT) or SIGTERM reaches a voyage, how long the child it waits on (a run, a model session, a
# verification step) has to end itself and its process group before the group is killed: a run ends its host sessions
# and writes its records in that time. A second signal kills at once.
STOP_GRACE_SECONDS = 60.0
STOP_POLL_SECONDS = 0.5


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _role_flag(role: str, key: str) -> str:
    """The command-line flag that sets ``key`` of ``role``: ``--host`` for the subject, ``--judge-model`` for the judge."""
    return f"--{key}" if role == "subject" else f"--{role}-{key}"


def _role_attr(role: str, key: str) -> str:
    """The attribute of the parsed arguments that holds ``key`` of ``role``."""
    return key if role == "subject" else f"{role}_{key}"


def sail_roles(args, base: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, dict[str, Any]]:
    """The host, model and effort of each role: ``base`` (Sail's defaults, or the roles a resumed voyage recorded), then
    the flags. A flag that names another host takes the harness's defaults for that host (hosts.resolve_role); an
    explicit model or effort then wins. A reviewer or judge the voyage has not recorded resolves exactly as the harness
    resolves it (hosts.resolve_role), with its Antigravity orchestrator alias and environment override; the alias given
    for any other Antigravity role resolves too."""
    recorded = base or {}
    roles: dict[str, dict[str, Any]] = {}
    for role, default in SAIL_ROLE_DEFAULTS.items():
        given = {key: getattr(args, _role_attr(role, key), None) for key in ROLE_KEYS}
        start = dict(recorded.get(role) or default)
        if (role in HARNESS_DEFAULT_ROLES and not recorded.get(role)) or (
                given["host"] is not None and given["host"] != start["host"]):
            roles[role] = hosts.resolve_role(role, given)
            continue
        profile = {**start, **{key: value for key, value in given.items() if value is not None}}
        if profile["host"] == "antigravity":
            profile["model"] = hosts.resolve_antigravity_model(profile["model"])
        roles[role] = profile
    return roles


def refuse_self_judgment(roles: Mapping[str, Mapping[str, Any]]) -> None:
    """A judge or an improver on the subject's own host and model would judge or fix its own work: refused, naming
    the two roles and the flags that change either."""
    subject = roles["subject"]
    for role in ("judge", "improver"):
        other = roles[role]
        if (other["host"], other["model"]) == (subject["host"], subject["model"]):
            raise SystemExit(
                f"the {role} would run on the subject's own host and model ({subject['host']} {subject['model']}): "
                f"give the {role} another model with {_role_flag(role, 'model')} (or another host with "
                f"{_role_flag(role, 'host')}), or give the subject another one with --model or --host"
            )


def _with_roles(args, roles: Mapping[str, Mapping[str, Any]]) -> argparse.Namespace:
    """A copy of ``args`` whose role flags hold the voyage's roles, so every reader (run.py's flags, the reviewer, the
    judge, the improver through iterate.role_profile) runs the roles the state records."""
    settled = argparse.Namespace(**vars(args))
    for role, profile in roles.items():
        for key in ROLE_KEYS:
            setattr(settled, _role_attr(role, key), profile[key])
    return settled


class Stopper:
    """Stops what a voyage waits on when the voyage is told to stop (Ctrl-C, SIGTERM).

    Each child of the voyage that leads a process group of its own (a run, a review, judge, improver or repair session,
    a verification step) is sent the signal the voyage received, as a terminal sends Ctrl-C to its foreground group;
    its group is killed once STOP_GRACE_SECONDS have passed, at once on a second signal, and when the voyage ends.
    Only this process's own children that it has not reaped are signalled, by pid: a child in the voyage's own group
    (git, a build, a delivery step) is left to the terminal's signal. ``event`` is set at the first signal: from then on
    no unit starts, and a unit that returns is taken as cut short."""

    def __init__(self, active_holder: Mapping[str, Any]):
        self.event = threading.Event()
        self._now = threading.Event()
        self._ended = threading.Event()
        self._active = active_holder
        self._thread: threading.Thread | None = None
        self.signal_name: str | None = None
        self.signalled: list[int] = []
        self.killed: list[int] = []

    def on_signal(self, signum: int, _frame: Any) -> None:
        if self.event.is_set():
            self._now.set()  # a second signal: kill now
            return
        self.signal_name = signal.Signals(signum).name
        self.event.set()
        self._thread = threading.Thread(target=self._stop, args=(signum,), name="sail-stop", daemon=True)
        self._thread.start()

    def _groups(self) -> list[int]:
        """This process's running, unreaped children that lead a process group of their own."""
        me, pids = os.getpid(), set()
        proc = self._active.get("proc")
        if proc is not None:
            pids.add(proc.pid)
        with contextlib.suppress(listeners.Unobserved):
            pids.update(pid for pid, row in lifecycle.table().items() if row["ppid"] == me)
        leaders = []
        for pid in sorted(pids):
            if listeners.unreaped(pid) != "running":
                continue
            with contextlib.suppress(ProcessLookupError):
                if os.getpgid(pid) == pid:
                    leaders.append(pid)
        return leaders

    def _stop(self, signum: int) -> None:
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT, signal.SIGTERM})  # a second signal reaches the main thread
        deadline = time.monotonic() + STOP_GRACE_SECONDS
        while True:
            ended = self._ended.is_set()
            late = ended or self._now.is_set() or time.monotonic() >= deadline
            for leader in self._groups():  # read again each time: a session that began as the signal came is stopped too
                if late:
                    if listeners.end_group(leader):
                        self.killed.append(leader)
                elif leader not in self.signalled and listeners.signal_adopted_group(leader, signum):
                    self.signalled.append(leader)
            if ended:
                return
            (self._ended if late else self._now).wait(STOP_POLL_SECONDS)

    def finish(self) -> None:
        """The voyage is ending: a child of a stopped voyage still running is killed now, and the stop is waited for."""
        if self._thread is None:
            return
        self._ended.set()
        self._now.set()
        self._thread.join()

    def summary(self) -> str:
        signalled = ", ".join(map(str, self.signalled)) or "no running session"
        killed = ", ".join(map(str, self.killed)) or "none"
        return f"{self.signal_name}: sent to the group of {signalled}; killed after the grace: {killed}"


def _sanitize_campaign_id(repo_root: Path, raw_name: str) -> str:
    """Return a Git-branch-safe, collision-free campaign slug for sail/<id>."""
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_name).strip("-.") or f"sail-{secrets.token_hex(3)}"
    candidate = base
    while (
        (repo_root / ".worktrees" / f"sail-{candidate}").exists()
        or git_ops.git_run(repo_root, "show-ref", "--verify", "--quiet", f"refs/heads/sail/{candidate}").returncode == 0
    ):
        candidate = f"{base}-{secrets.token_hex(2)}"
    return candidate


def _archive_incomplete_dir(live_root: Path, rung_dir: Path, label: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    dest = live_root / f"{label}.failed-{stamp}"
    suffix = 2
    while dest.exists():
        dest = live_root / f"{label}.failed-{stamp}-{suffix}"
        suffix += 1
    shutil.move(str(rung_dir), str(dest))
    return dest


def _resolve_initial_source_mode(worktree: Path, requested: str) -> str:
    if requested in ("checkout", "marketplace"):
        return requested
    # auto: use marketplace only if release-refresh --check-only succeeds on this checkout.
    refresh_py = worktree / "scripts" / "release-refresh.py"
    if not refresh_py.is_file():
        return "checkout"
    done = subprocess.run(
        [sys.executable, "-B", str(refresh_py), "--repo", str(worktree), "--check-only"],
        cwd=str(worktree),
        env=git_ops.clean_git_env(),
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    return "marketplace" if done.returncode == 0 else "checkout"


def _run_preflight_hosted(worktree: Path, hosted_cases: Sequence[str], output_dir: Path, args) -> None:
    for case in hosted_cases:
        pre_dir = output_dir / "preflight" / case
        if pre_dir.exists():
            shutil.rmtree(pre_dir)
        cmd = [
            sys.executable, "-B", str(worktree / "test" / "shiploop_e2e" / "run.py"),
            "--preflight-only", "--case", case, "--output", str(pre_dir),
        ]
        if args.host:
            cmd += ["--host", args.host]
        done = subprocess.run(
            cmd,
            cwd=str(worktree),
            env=git_ops.clean_git_env(),
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
        )
        if done.returncode != 0:
            detail = (done.stdout + "\n" + done.stderr).strip()
            raise SystemExit(f"hosted preflight failed for {case!r} before Rung 1:\n{detail}")


def _run_streaming_subprocess(
    cmd: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    log_path: Path,
    quiet: bool,
    active_holder: dict[str, Any],
) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8", errors="replace") as log_file:
        # A group of its own, which a stop of the voyage (Stopper) signals and, after the grace, kills as a whole.
        proc = subprocess.Popen(
            list(cmd),
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=dict(env),
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        active_holder["proc"] = proc
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                if not quiet:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                log_file.write(line)
                log_file.flush()
            return proc.wait()
        finally:
            active_holder["proc"] = None


def _build_worktree_plugin(worktree: Path, build_dir: Path) -> Path:
    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-B", str(worktree / "scripts" / "build-packages.py"), str(build_dir)],
        cwd=str(worktree),
        env=git_ops.clean_git_env(),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    return build_dir / "plugins" / "shiploop"


def _accepted_kwargs(fn, candidate: Mapping[str, Any]) -> dict[str, Any]:
    """Filter optional keyword arguments to those the callable accepts (safe for minimal test doubles)."""
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return {}
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params):
        return dict(candidate)
    names = {p.name for p in params if p.kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)}
    return {k: v for k, v in candidate.items() if k in names}


def _build_attempt_dossier(
    rung_dir: Path,
    result: Mapping[str, Any],
    *,
    case_spec: Mapping[str, Any] | None = None,
    worktree: Path | None = None,
) -> dict[str, Any]:
    metrics_path = rung_dir / "metrics.json"
    metrics_data: dict[str, Any] = {}
    if metrics_path.is_file():
        try:
            loaded = json.loads(metrics_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                metrics_data = loaded
        except (OSError, ValueError):
            metrics_data = {}
    return dossier_mod.build_dossier(rung_dir, result, metrics_data, case_spec=case_spec, worktree=worktree)


def _record_open_defects(
    state: dict[str, Any],
    case: str,
    cycle_num: int,
    findings: Sequence[Mapping[str, Any]],
) -> None:
    ledger = state.setdefault("open_defects", [])
    active_ids = {
        str(d.get("id"))
        for d in ledger
        if isinstance(d, Mapping) and d.get("case") == case and d.get("status") in ("open", "fixed", "resolved_by_sync")
    }
    for f in findings:
        fid = str(f.get("id") or "")
        if not fid or fid in active_ids:
            continue
        ledger.append({
            "id": fid,
            "case": case,
            "discovered_cycle": cycle_num,
            "status": "open",
            "fix_commit": None,
            "verified_cycle": None,
        })
        active_ids.add(fid)


def _mark_case_defects(
    state: dict[str, Any],
    case: str,
    *,
    new_status: str,
    from_statuses: Sequence[str],
    ids: Sequence[str],
    fix_commit: str | None = None,
    verified_cycle: int | None = None,
) -> None:
    """Move the defects ``ids`` of ``case`` that are in ``from_statuses`` to ``new_status``."""
    for entry in state.get("open_defects") or []:
        if not isinstance(entry, dict) or entry.get("case") != case or entry.get("id") not in ids:
            continue
        if entry.get("status") not in from_statuses:
            continue
        entry["status"] = new_status
        if fix_commit is not None:
            entry["fix_commit"] = fix_commit
        if verified_cycle is not None:
            entry["verified_cycle"] = verified_cycle


def _fixed_ids(triage_res: Mapping[str, Any]) -> list[str]:
    return [str(f.get("id")) for f in triage_res.get("non_trivial") or [] if f.get("id")]


def _fixed_records(triage_res: Mapping[str, Any]) -> list[str]:
    """The learning records of the findings a fix is for: a rejected fix defers these, and no other record."""
    return [str(f["record"]) for f in triage_res.get("non_trivial") or [] if f.get("record")]


def _measure_fix(
    state: dict[str, Any],
    rung: dict[str, Any],
    *,
    case: str,
    cycle_num: int,
    result: Mapping[str, Any],
    dossier: Mapping[str, Any],
    ledger: Path,
) -> list[dict[str, Any]]:
    """Count again, on this run of ``case``, the symptom of each finding the fix of the rung's last attempt was for.

    The result is ``gone`` (the run finished and the count is 0), ``came back`` (the count is above 0) or ``not reached``
    (the run did not finish or yielded no count). It goes on the fix record (``symptoms``), on each finding's defect
    (``verified`` only when gone) and, as a ``measured`` row, on each finding's learning record. A fix is measured once:
    by the first run after it."""
    attempts = rung.get("attempts") or []
    fix = (attempts[-1].get("fix") or {}) if attempts else {}
    if fix.get("status") not in ("applied", "resolved_by_sync") or fix.get("symptoms") is not None:
        return []
    finished = (result.get("shiploop") or {}).get("status") == "done"
    measured: list[dict[str, Any]] = []
    for finding in (attempts[-1].get("triage") or {}).get("non_trivial") or []:
        after, why = triage_mod.symptom_count(finding.get("symptom"), dossier)
        if after:
            outcome = "came back"
        elif finished and after == 0:
            outcome = "gone"
        else:
            outcome = "not reached"
        entry = {"finding": finding.get("id"), "record": finding.get("record"), "before": finding.get("symptom_count"),
                 "after": after, "result": outcome, "cycle": cycle_num}
        if after is None and why:
            entry["reason"] = why
        measured.append(entry)
        if learning_records.RECORD_ID.fullmatch(str(finding.get("record") or "")):
            learning_records.append("measured", str(finding["record"]), ledger, fix_commit=fix.get("commit"),
                                    result=outcome, before=entry["before"], after=after, case=case, cycle=cycle_num)
        _mark_case_defects(state, case, new_status="verified" if outcome == "gone" else outcome,
                           from_statuses=("fixed", "resolved_by_sync"), ids=[str(finding.get("id"))],
                           verified_cycle=cycle_num if outcome == "gone" else None)
    fix["symptoms"] = measured
    return measured


def _with_attempts(detail: str, attempts_note: str) -> str:
    return f"{detail} (fix: {attempts_note})" if attempts_note else detail


def _fix_tested_by_this_run(state: Mapping[str, Any], rung: Mapping[str, Any]) -> list[str]:
    """The learnings line for a kept fix that the next run of ``rung`` is the first to test."""
    last: tuple[str, Mapping[str, Any]] | None = None
    for each in state.get("rungs") or []:
        if each.get("attempts"):
            last = (each["case"], each["attempts"][-1])
        if each is rung:
            break
    if last is None:
        return []
    case, attempt = last
    fix = attempt.get("fix") or {}
    note = report.fix_attempts(fix)
    if fix.get("status") != "applied" or not note:
        return []
    return [f"Fix first tested by this run: {case}-c{attempt.get('cycle')} {fix.get('mode')} fix {fix.get('commit')}, {note}."]


def _halt_interrupted(state: dict[str, Any]) -> None:
    state["status"] = "HALT_INTERRUPTED"
    state["stop_reason"] = "interrupted by signal"


def _begin_fix(
    *,
    state: dict[str, Any],
    campaign: Path,
    worktree: Path,
    stop_event,
    attempt_rec: dict[str, Any],
    mode: str,
) -> bool:
    """Put an in-progress fix marker on disk before an improver starts; False if a signal came first."""
    if stop_event.is_set():
        _halt_interrupted(state)
        return False
    attempt_rec["fix"] = {
        "status": "in_progress",
        "mode": mode,
        "pre_fix_sha": git_ops.git(worktree, "rev-parse", "HEAD"),
    }
    state["updated_at"] = utc_now()
    report.write_voyage_artifacts(campaign, state)
    return True


def _apply_pending_fix(
    *,
    state: dict[str, Any],
    rung: dict[str, Any],
    attempt_rec: dict[str, Any],
    case: str,
    cycle_num: int,
    triage_res: Mapping[str, Any],
    worktree: Path,
    campaign_id: str,
    stage_dir: Path,
    campaign: Path,
    stop_event,
    args,
    fix_fn,
    emit,
    resumed_sync_shiploop_changed: bool = False,
    resumed_sync_sha: str | None = None,
) -> tuple[str, int]:
    """Execute a pending fix of the counted material findings cleanly; return (outcome, next_cycle).

    Outcomes: 'reiterate', 'advance' (a rejected fix on a rung whose run passed), or 'halt'.
    """
    fixed_ids = _fixed_ids(triage_res)
    if cycle_num >= args.max_cycles_per_rung:
        rung["status"] = "FAIL"
        state["status"] = "HALT_MAX_CYCLES"
        state["stop_reason"] = f"{case} exceeded --max-cycles-per-rung {args.max_cycles_per_rung}"
        emit("HALT", state["stop_reason"])
        return "halt", cycle_num
    if state["total_fixes"] >= args.max_total_fixes:
        rung["status"] = "FAIL"
        state["status"] = "HALT_MAX_TOTAL_FIXES"
        state["stop_reason"] = f"reached --max-total-fixes {args.max_total_fixes}"
        emit("HALT", state["stop_reason"])
        return "halt", cycle_num
    if not _begin_fix(
        state=state,
        campaign=campaign,
        worktree=worktree,
        stop_event=stop_event,
        attempt_rec=attempt_rec,
        mode="nontrivial",
    ):
        return "halt", cycle_num
    emit("PLANNING_FIXING", f"{case}-c{cycle_num} material fix ({len(triage_res.get('non_trivial') or [])} finding(s))")
    fix_res = fix_fn(
        worktree,
        campaign_id=campaign_id,
        case=case,
        cycle_num=cycle_num,
        mode="nontrivial",
        findings=triage_res.get("non_trivial") or [],
        stage=stage_dir / "nontrivial-fix",
        args=args,
        record_ids=_fixed_records(triage_res),
        **_accepted_kwargs(fix_fn, {"stop_event": stop_event}),
    )
    if fix_res["status"] == "interrupted":  # cut short: the in-progress marker stays, and resume rolls it back
        _halt_interrupted(state)
        return "halt", cycle_num
    attempt_rec["fix"] = fix_res
    attempts_note = report.fix_attempts(fix_res)
    if fix_res["status"] == "rejected" and attempt_rec.get("pass"):
        # The run passed: the fix is rolled back and recorded, and the voyage sails on. A ShipLoop change a resume
        # merged after that run is still untested, so the flag stays set for it (the confirmation smoke runs then).
        _mark_case_defects(state, case, new_status="fix_rejected", from_statuses=("open",), ids=fixed_ids)
        rung["status"] = "PASS"
        state["passed_run_dirs"][case] = str(attempt_rec["run_dir"])
        state["dirty_fix_since_last_e2e"] = bool(resumed_sync_shiploop_changed)
        _terminal_rollback_learnings(
            worktree,
            case=case,
            cycle_num=cycle_num,
            reason=fix_res["reason"],
            rejected_ref=fix_res.get("rejected_ref"),
            stage=stage_dir,
            attempts_note=attempts_note,
            outcome="fix rolled back (verification rollback; the run passed, the voyage sails on)",
        )
        state["updated_at"] = utc_now()
        report.write_voyage_artifacts(campaign, state)
        emit("FIX_REJECTED", _with_attempts(f"{case} passed; fix rolled back ({fix_res['reason']}) -> advancing", attempts_note))
        return "advance", cycle_num
    if fix_res["status"] == "rejected":
        rung["status"] = "FAIL"
        _terminal_rollback_learnings(
            worktree,
            case=case,
            cycle_num=cycle_num,
            reason=fix_res["reason"],
            rejected_ref=fix_res.get("rejected_ref"),
            stage=stage_dir,
            attempts_note=attempts_note,
            outcome="halted (verification rollback)",
        )
        state["status"] = "HALT_VERIFICATION_RED"
        state["stop_reason"] = fix_res["reason"]
        state["updated_at"] = utc_now()
        report.write_voyage_artifacts(campaign, state)
        emit("HALT_VERIFICATION_RED", _with_attempts(fix_res["reason"], attempts_note))
        return "halt", cycle_num
    if fix_res["status"] == "no_commit":
        if resumed_sync_shiploop_changed and resumed_sync_sha:
            short_sync = resumed_sync_sha[:12]
            attempt_rec["fix"] = {"status": "resolved_by_sync", "mode": "nontrivial", "commit": short_sync}
            _mark_case_defects(state, case, new_status="resolved_by_sync", fix_commit=short_sync,
                               from_statuses=("open",), ids=fixed_ids)
            state["dirty_fix_since_last_e2e"] = True
            next_cycle = cycle_num + 1
            state["updated_at"] = utc_now()
            report.write_voyage_artifacts(campaign, state)
            emit("RE_ITERATING", f"{case} fixed via synced main ({short_sync}) -> cycle {next_cycle}")
            return "reiterate", next_cycle
        rung["status"] = "FAIL"
        state["status"] = "HALT_NO_COMMIT"
        state["stop_reason"] = fix_res["reason"]
        state["updated_at"] = utc_now()
        report.write_voyage_artifacts(campaign, state)
        emit("HALT", state["stop_reason"])
        return "halt", cycle_num
    _mark_case_defects(state, case, new_status="fixed", fix_commit=fix_res.get("commit"), from_statuses=("open",),
                       ids=fixed_ids)
    state["total_fixes"] += 1
    state["dirty_fix_since_last_e2e"] = True
    next_cycle = cycle_num + 1
    state["updated_at"] = utc_now()
    report.write_voyage_artifacts(campaign, state)
    emit("RE_ITERATING", _with_attempts(f"{case} -> cycle {next_cycle}", attempts_note))
    return "reiterate", next_cycle


def _assess_run(
    run_dir: Path,
    *,
    worktree: Path,
    cycle_num: int,
    ledger: Path,
    args,
    review_fn,
    judge_fn,
    dossier: Mapping[str, Any] | None = None,
    stop_event=None,
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Run independent read-only review + fresh judge, retrying invalid or incomplete assessments.

    None when the voyage was told to stop (``stop_event``) before or while a session ran: the assessment was cut short,
    and no further session starts."""
    def stopped() -> bool:
        return stop_event is not None and stop_event.is_set()

    prior_learnings = reviewer.last_commit_messages(worktree)
    records_view = learning_records.reviewer_view(ledger)
    rev_profile = iterate.role_profile(args, "reviewer")
    jdg_profile = iterate.role_profile(args, "judge")
    engine_run_dir = dossier_mod.resolve_engine_run_dir(run_dir)
    dossier_path = (run_dir / "anomaly-dossier.json") if isinstance(dossier, Mapping) else None

    last_rev: dict[str, Any] = {}
    last_verdict: dict[str, Any] = {}
    for attempt_idx in range(1, MAX_ASSESSMENT_RETRIES + 1):
        assess_id = f"c{cycle_num}-a{attempt_idx}"
        rev_kwargs = {
            **rev_profile,
            "antigravity_bin": getattr(args, "antigravity_bin", "agy"),
            "grok_bin": getattr(args, "grok_bin", "grok"),
            "claude_bin": getattr(args, "claude_bin", "claude"),
            "codex_bin": getattr(args, "codex_bin", "codex"),
            "skill_root": worktree / "skills" / "shiploop",
            "prior_learnings": prior_learnings,
            "records": records_view,
            "assessment_id": assess_id,
        }
        optional_rev = {
            "engine_run_dir": engine_run_dir,
            "dossier": dict(dossier) if isinstance(dossier, Mapping) else None,
            "dossier_path": dossier_path,
        }
        rev_kwargs.update(_accepted_kwargs(review_fn, optional_rev))
        if stopped():
            return None
        rev = review_fn(run_dir, **rev_kwargs)
        if stopped():
            return None
        rev_valid = (rev.get("validity") or {}).get("status") == "valid"
        disc_ok = bool((rev.get("validity") or {}).get("discovery_qualified"))
        acct_ok, acct_reasons = triage_mod.signal_accounting_valid(rev, dossier)
        parity_ok, parity_reasons = triage_mod.legacy_discovery_parity_valid(rev)
        if rev_valid and disc_ok and acct_ok and parity_ok:
            verdict = judge_fn(
                run_dir,
                rev,
                antigravity_bin=getattr(args, "antigravity_bin", "agy"),
                codex_bin=getattr(args, "codex_bin", "codex"),
                assessment_id=assess_id,
                **jdg_profile,
            )
            if stopped():
                return None
            last_rev, last_verdict = rev, verdict
            if (verdict.get("validity") or {}).get("status") == "valid":
                return rev, verdict
        else:
            last_rev = rev
            reasons = []
            if not rev_valid or not disc_ok:
                reasons.append("review was invalid or not discovery-qualified")
            reasons.extend(acct_reasons)
            reasons.extend(parity_reasons)
            last_verdict = {
                "review_sha256": None,
                "assessments": [],
                "process": {"status": "not_started"},
                "validity": {"status": "invalid", "reason": "; ".join(reasons) or "review incomplete"},
                "admitted": judge.admitted(rev, {"assessments": [], "validity": {"status": "invalid"}}),
            }
    return last_rev, last_verdict


def _learnings_message_for_sail(
    *,
    case: str,
    cycle_num: int,
    sha: str,
    result: Mapping[str, Any],
    rev: Mapping[str, Any],
    verdict: Mapping[str, Any],
    triage_res: Mapping[str, Any],
    prior: Sequence[str],
    note_lines: Sequence[str] = (),
    learning_records_ids: Sequence[str] = (),
) -> str:
    merged_verdict = dict(rev)
    if learning_records_ids:
        merged_verdict["learning_records"] = list(learning_records_ids)
    merged_verdict["judge"] = dict(verdict)
    merged_verdict["actionable"] = list(triage_res.get("non_trivial") or [])
    msg = iterate.learnings_message(cycle_num, argparse.Namespace(case=case), sha, dict(result), merged_verdict, list(prior))
    if note_lines:
        base_body, sep, trailer = msg.rpartition("\nCo-Authored-By:")
        extra = "\n".join(note_lines)
        if sep:
            return f"{base_body}\n\n{extra}\n\nCo-Authored-By:{trailer}"
    return msg


def _terminal_rollback_learnings(
    worktree: Path,
    *,
    case: str,
    cycle_num: int,
    reason: str,
    rejected_ref: str | None,
    stage: Path,
    outcome: str,
    attempts_note: str = "",
) -> str:
    learnings_path = worktree / "test" / "shiploop_e2e" / "LEARNINGS.md"
    heading = f"E2E sail {case}-c{cycle_num} {outcome}"
    body_lines = [
        f"- Case: `{case}` cycle {cycle_num}",
        f"- Reason: {reason}",
        f"- Rejected ref: `{rejected_ref or 'none'}`",
        *([f"- Fix attempts: {attempts_note}"] if attempts_note else []),
    ]
    with learnings_path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n## {heading}\n\n" + "\n".join(body_lines) + "\n")
    msg = (
        f"test(shiploop): record sail {case}-c{cycle_num} verification rollback\n\n"
        + "\n".join(body_lines)
        + "\n\nCo-Authored-By: ShipLoop E2E harness <shiploop-e2e@example.invalid>\n"
    )
    msg_file = stage / "rollback-learnings-commit.txt"
    msg_file.write_text(msg, encoding="utf-8")
    ledger = f"test/shiploop_e2e/{learning_records.LEDGER.name}"
    add_paths = ["test/shiploop_e2e/LEARNINGS.md"]
    if (worktree / ledger).is_file():
        add_paths.append(ledger)
    git_ops.git(worktree, "add", *add_paths)
    git_ops.git(worktree, "commit", "-q", "-F", str(msg_file))
    return git_ops.git(worktree, "rev-parse", "--short", "HEAD")


def _roll_back_interrupted_fix(
    rung: dict[str, Any],
    *,
    worktree: Path,
    campaign_id: str,
    stages_root: Path,
    emit,
) -> None:
    """Undo a fix whose improver never returned: pin its work, reset to the pre-fix commit, and clear the fix."""
    attempts = rung.get("attempts") or []
    if not attempts:
        return
    attempt = attempts[-1]
    fix = attempt.get("fix") or {}
    if fix.get("status") != "in_progress":
        return
    case, cycle = rung["case"], int(attempt.get("cycle") or 1)
    pre_fix_sha = fix["pre_fix_sha"]
    head_sha = git_ops.git(worktree, "rev-parse", "HEAD")
    kept = stages_root / f"{case}-c{cycle}" / "interrupted-fix"
    pinned = git_ops.pin_rejected_commit(
        worktree,
        campaign_id=campaign_id,
        case=f"{case}-interrupted",
        cycle=cycle,
        commit_sha=head_sha if head_sha != pre_fix_sha else None,
        stage=kept,
        base_sha=pre_fix_sha,
    )
    # Keep the dead session's stage beside its patch, so a re-applied fix never finds its fix-plan.md.
    old_stage = kept.parent / f"{fix.get('mode')}-fix"
    if old_stage.exists():
        shutil.move(str(old_stage), str(kept / old_stage.name))
    attempt["interrupted_fix"] = {"pre_fix_sha": pre_fix_sha, **pinned}
    attempt["pre_fix_sha"] = pre_fix_sha
    attempt["fix"] = None
    emit(
        "ROLLED_BACK",
        f"{case}-c{cycle} unfinished {fix.get('mode')} fix: worktree reset to {pre_fix_sha[:8]} "
        f"(work kept at {pinned['ref'] or 'no commit'}, patch {pinned['patch'] or 'none'})",
    )


def _execute_rung_run(
    *,
    worktree: Path,
    case: str,
    rung_dir: Path,
    log_path: Path,
    source_mode: str,
    stage_build_dir: Path,
    baseline_path: Path,
    continue_from: Path | None,
    hub_url: str | None,
    verify_auto_hub: bool,
    args,
    active_holder: dict[str, Any],
    run_subprocess_fn,
) -> dict[str, Any]:
    run_env = git_ops.clean_git_env()
    if verify_auto_hub:
        run_env.pop("SHIPLOOP_VIEWER_URL", None)
    elif hub_url:
        run_env["SHIPLOOP_VIEWER_URL"] = hub_url

    cmd = [
        sys.executable, "-B", str(worktree / "test" / "shiploop_e2e" / "run.py"),
        "--case", case,
        "--output", str(rung_dir),
        "--baseline", str(baseline_path),
    ]
    if source_mode == "checkout":
        plugin_dir = _build_worktree_plugin(worktree, stage_build_dir)
        cmd += ["--source", "checkout", "--plugin-dir", str(plugin_dir)]
    else:
        cmd += ["--source", "marketplace"]

    if continue_from is not None:
        cmd += ["--continue-from", str(continue_from)]

    for flag, val in (
        ("--host", args.host),
        ("--model", args.model),
        ("--effort", args.effort),
        ("--delegation", args.delegation),
        ("--planning-review", args.planning_review),
        ("--max-turns", args.run_max_turns),
        ("--max-budget-usd", args.max_budget_usd),
        ("--timeout", args.timeout),
        ("--idle-timeout", args.idle_timeout),
        ("--antigravity-bin", args.antigravity_bin),
        ("--grok-bin", args.grok_bin),
        ("--claude-bin", args.claude_bin),
        ("--codex-bin", args.codex_bin),
    ):
        if val is not None:
            cmd += [flag, str(val)]

    if getattr(args, "permission_mode", None):
        cmd += hosts.permission_args(args.permission_mode)
    if args.quiet:
        cmd.append("--quiet")

    rc = run_subprocess_fn(
        cmd,
        cwd=worktree,
        env=run_env,
        log_path=log_path,
        quiet=bool(args.quiet),
        active_holder=active_holder,
    )
    return {"returncode": rc, "result": _read_run_result(rung_dir)}


def _read_run_result(rung_dir: Path) -> dict[str, Any]:
    """A run's result.json, or {} where it is missing or unreadable."""
    try:
        return json.loads((rung_dir / "result.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _end_what_a_stopped_run_left(rung_dir: Path, emit) -> None:
    """A run stopped by a signal may be killed before it ends its hosts and servers: stop the groups its ledger records
    and the listeners under its folder, as run.py does after a run (lifecycle.cleanup, listeners.reap)."""
    for line in (lifecycle.cleanup_line(lifecycle.cleanup(rung_dir)), listeners.left_behind_line(listeners.reap(rung_dir))):
        if line:
            emit("CLEANUP", f"{rung_dir.name}: {line.strip()}")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--voyage", default=None, help="named sea-trial voyage from voyages.json (default: voyage)")
    p.add_argument("--suite", default=None, help="named suite from suites.json")
    p.add_argument("--cases", default=None, help="comma-separated local cases in order")
    p.add_argument("--list-voyages", action="store_true", help="list available voyages and suites and exit")
    p.add_argument("--include-hosted", action="append", default=[], help="opt-in hosted case (e.g. cloudybot)")
    p.add_argument("--output", type=Path, default=None, help="campaign directory outside checkout")
    p.add_argument("--resume", action="store_true", help="resume an interrupted campaign in --output")
    p.add_argument("--source", choices=("auto", "checkout", "marketplace"), default="auto")

    open_grp = p.add_mutually_exclusive_group()
    open_grp.add_argument("--open", dest="open_browser", action="store_true", default=None)
    open_grp.add_argument("--no-open", dest="open_browser", action="store_false", default=None)
    p.add_argument("--keep-viewer", action="store_true", help="leave Campaign Hub running after sail exits")

    hub_grp = p.add_mutually_exclusive_group()
    hub_grp.add_argument("--verify-auto-hub-gate", dest="verify_auto_hub_gate", action="store_true", default=None)
    hub_grp.add_argument("--no-verify-auto-hub-gate", dest="verify_auto_hub_gate", action="store_false", default=None)

    p.add_argument("--max-cycles-per-rung", type=int, default=100, help="infinite-loop safety cap on cycles per rung (default: 100)")
    p.add_argument("--max-total-fixes", type=int, default=500, help="infinite-loop safety cap on total fixes per voyage (default: 500)")

    p.add_argument("--strict", action="store_true", help="gate non-trivial fixes via promotion/5")
    p.add_argument("--calibration", type=Path, default=None)
    p.add_argument("--attempts", type=int, default=None)
    p.add_argument("--tolerance", type=float, default=None)
    p.add_argument("--generality-case", default=None)
    p.add_argument("--parallel", type=int, default=1, help="with --strict: concurrent promotion/5 attempts")
    p.add_argument("--skip-reviews", action="store_true", help="with --strict: skip per-attempt promotion reviews")

    p.add_argument("--autopilot", action="store_true",
                   help="after every rung passes, deliver the verified branch (merge, release, push); off by default")

    for role in SAIL_ROLE_DEFAULTS:
        default = SAIL_ROLE_DEFAULTS[role]
        said = f"default {default['host']} {default['model']} at {default['effort'] or 'its default effort'}"
        if role in HARNESS_DEFAULT_ROLES:
            said = f"default the harness's {role}, {default['host']} {default['model']}"
        p.add_argument(_role_flag(role, "host"), choices=sorted(hosts.HOSTS), default=None,
                       help=f"{role} host ({said}); another host takes the harness's defaults for it")
        p.add_argument(_role_flag(role, "model"), default=None, help=f"{role} model")
        p.add_argument(_role_flag(role, "effort"), default=None, help=f"{role} effort")

    perm_grp = p.add_mutually_exclusive_group()
    perm_grp.add_argument("--permission-mode", default="auto")
    perm_grp.add_argument("--codex-auto-review", action="store_const", const=hosts.CODEX_AUTO_REVIEW,
                          dest="permission_mode")

    p.add_argument("--delegation", choices=("inline", "agents", "ask-agent"), default=None)
    p.add_argument("--planning-review", choices=("stage", "none"), default=None)
    p.add_argument("--run-max-turns", type=int, default=None)
    p.add_argument("--improve-max-turns", type=int, default=None)
    p.add_argument("--max-budget-usd", type=float, default=None)
    p.add_argument("--timeout", type=int, default=None)
    p.add_argument("--idle-timeout", type=int, default=None)
    p.add_argument("--improve-timeout", type=int, default=2700)
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--antigravity-bin", default="agy")
    p.add_argument("--grok-bin", default="grok")
    p.add_argument("--claude-bin", default="claude")
    p.add_argument("--codex-bin", default="codex")
    return p.parse_args(argv)


def _settle_roles(args, recorded: Mapping[str, Mapping[str, Any]] | None) -> tuple[dict[str, dict[str, Any]], argparse.Namespace]:
    """The voyage's roles (sail_roles) after the refusals that come before anything starts, and ``args`` holding them."""
    roles = sail_roles(args, recorded)
    if roles["judge"]["host"] not in judge.JUDGE_HOSTS:
        raise SystemExit(f"the judge cannot run on {roles['judge']['host']}: it needs a read-only sandbox, which judge.py "
                         f"has on {' and '.join(judge.JUDGE_HOSTS)} only; choose one with --judge-host")
    refuse_self_judgment(roles)
    if args.permission_mode == hosts.CODEX_AUTO_REVIEW and roles["subject"]["host"] != "codex":
        raise SystemExit("--codex-auto-review requires a Codex subject")
    return roles, _with_roles(args, roles)


def run_voyage(
    args: argparse.Namespace,
    *,
    repo_root: Path = ROOT,
    run_subprocess_fn=_run_streaming_subprocess,
    review_fn=reviewer.review,
    judge_fn=judge.judge,
    fix_fn=fixer.apply_fix_cycle,
    deliver_fn=delivery_mod.deliver_voyage,
    hub_start_fn=hub_mod.start_hub,
    hub_ensure_fn=hub_mod.ensure_hub,
    hub_stop_fn=hub_mod.stop_hub,
    open_url_fn=hub_mod.open_url,
    hosted_preflight_fn=_run_preflight_hosted,
) -> int:
    repo_root = Path(repo_root).resolve()
    emit = lambda phase, detail="": report.emit_banner(phase, detail) if not args.quiet else None

    if args.max_cycles_per_rung < 1 or args.max_total_fixes < 0:
        raise SystemExit("--max-cycles-per-rung must be >= 1 and --max-total-fixes >= 0")

    if args.strict and not args.calibration and not (args.attempts and args.tolerance):
        raise SystemExit("--strict requires --calibration FILE or both --attempts N and --tolerance T")

    if not args.resume:  # a resumed voyage settles its roles from the ones it recorded (below)
        roles, args = _settle_roles(args, None)

    try:
        plan = voyages_mod.resolve_voyage_plan(
            voyage_name=args.voyage,
            suite_name=args.suite,
            cases_arg=args.cases,
            include_hosted=args.include_hosted,
            verify_auto_hub_gate=args.verify_auto_hub_gate,
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from None

    if args.output:
        campaign = Path(args.output).expanduser().resolve()
    elif args.resume:
        raise SystemExit("--resume requires --output DIR")
    else:
        campaign_slug = f"sail-{secrets.token_hex(3)}"
        campaign = (Path(tempfile.gettempdir()) / "shiploop-e2e" / campaign_slug).resolve()

    if campaign == repo_root or repo_root in campaign.parents:
        raise SystemExit(f"--output must be outside the repository checkout: {campaign}")

    state_file = campaign / "voyage-state.json"
    live_root = campaign / "live"
    logs_root = campaign / "logs"
    stages_root = campaign / "stages"
    viewer_state = campaign / ".viewer-state"
    baseline_path = campaign / "baselines.jsonl"

    resumed_sync_res: dict[str, Any] | None = None
    catalog_map = ladder.load_cases()
    if args.resume:
        if not state_file.is_file():
            raise SystemExit(f"cannot --resume without existing state file: {state_file}")
        state = json.loads(state_file.read_text(encoding="utf-8"))
        # The roles the voyage began with, unless a flag changes one: a resume never moves a voyage to other models
        # unasked. A voyage that recorded none (begun before roles were recorded) resumes on Sail's defaults.
        recorded = state.get("roles") if isinstance(state.get("roles"), dict) else None
        roles, args = _settle_roles(args, recorded)
        if recorded is None:
            emit("ROLES", "this voyage recorded no roles; it resumes on Sail's defaults and the flags given")
        state["roles"] = roles
        state["status"] = "RUNNING"
        state["stop_reason"] = None
        state.setdefault("open_defects", [])
        state.setdefault("holistic_audit", None)
        worktree = Path(state["worktree"])
        branch = state["branch"]
        campaign_id = state["campaign_id"]
        if not (worktree / ".git").exists():
            raise SystemExit(f"worktree missing or removed: {worktree}")
        recovered = git_ops.recover_withheld(worktree)
        if recovered:
            emit("RECOVERED", f"restored withheld paths: {', '.join(recovered)}")
        # Before the sync, so its merge commit never lands on an improver's unverified work.
        for rung in state["rungs"]:
            _roll_back_interrupted_fix(rung, worktree=worktree, campaign_id=campaign_id, stages_root=stages_root, emit=emit)
        root_sha = git_ops.git(repo_root, "rev-parse", "HEAD")
        sync_res = git_ops.sync_worktree_from_ref(worktree, root_sha)
        resumed_sync_res = sync_res
        if sync_res["status"] == "conflict":
            state["status"] = "HALT_SYNC_CONFLICT"
            state["stop_reason"] = str(sync_res["error"])
            state["updated_at"] = utc_now()
            report.write_voyage_artifacts(campaign, state)
            emit("HALT_SYNC_CONFLICT", state["stop_reason"])
            emit("DONE", f"status={state['status']} summary={campaign / 'voyage-summary.html'}")
            return 1
        if sync_res["status"] == "merged":
            emit("SYNCED", f"merged repo HEAD {root_sha[:8]} into {branch} -> {str(sync_res['head_sha'])[:8]}")
            if sync_res["shiploop_changed"]:
                state["dirty_fix_since_last_e2e"] = True
        state["updated_at"] = utc_now()
        report.write_voyage_artifacts(campaign, state)
        plan = {"source_label": state["source_label"], "rungs": state["rungs"]}
    else:
        if campaign.exists() and any(campaign.iterdir()):
            raise SystemExit(f"--output already exists and is non-empty: {campaign} (pass --resume)")
        for r in plan["rungs"]:
            runner.require_case_readiness(r["case"], catalog_map.get(r["case"], {}))
        if args.source == "marketplace":
            ladder.check_marketplace_freshness(repo_root)

        campaign_id = _sanitize_campaign_id(repo_root, campaign.name)
        campaign.mkdir(parents=True, exist_ok=True)
        live_root.mkdir(parents=True, exist_ok=True)
        logs_root.mkdir(parents=True, exist_ok=True)
        stages_root.mkdir(parents=True, exist_ok=True)

        hosted_cases = [r["case"] for r in plan["rungs"] if r["role"] == "hosted"]
        if hosted_cases:
            emit("PREFLIGHT", f"hosted cases before Rung 1: {', '.join(hosted_cases)}")
            hosted_preflight_fn(repo_root, hosted_cases, campaign, args)

        base_sha = git_ops.git(repo_root, "rev-parse", "HEAD")
        worktree, branch = git_ops.create_worktree(repo_root, campaign_id, base_ref=base_sha)

        source_mode = _resolve_initial_source_mode(worktree, args.source)
        state = {
            "schema": "sail-shiploop/v1",
            "campaign_id": campaign_id,
            "status": "RUNNING",
            "source_label": plan["source_label"],
            "source_mode": source_mode,
            "worktree": str(worktree),
            "branch": branch,
            "roles": roles,
            "started_at": utc_now(),
            "updated_at": utc_now(),
            "hub_url": None,
            "total_fixes": 0,
            "dirty_fix_since_last_e2e": False,
            "stop_reason": None,
            "passed_run_dirs": {},
            "open_defects": [],
            "holistic_audit": None,
            "confirmation_smoke": None,
            "delivery": None,
            "rungs": [
                {
                    "case": r["case"],
                    "role": r["role"],
                    "follows": r["follows"],
                    "verify_auto_hub": r["verify_auto_hub"],
                    "status": "pending",
                    "attempts": [],
                }
                for r in plan["rungs"]
            ],
        }
        report.write_voyage_artifacts(campaign, state)

    needs_hub = any(not r.get("verify_auto_hub") for r in state["rungs"]) or True
    hub_url: str | None = None
    if needs_hub:
        hub_url = (
            hub_ensure_fn(live_root, viewer_state, repo_root=repo_root)
            if args.resume
            else hub_start_fn(live_root, viewer_state, repo_root=repo_root)
        )
        state["hub_url"] = hub_url
        if hub_url:
            emit("HUB", f"{hub_url}/ (monitoring {live_root})")
            do_open, why_skip = hub_mod.should_auto_open(args.open_browser)
            if do_open:
                ok, err = open_url_fn(hub_url)
                if not ok:
                    emit("HUB_OPEN_SKIPPED", err)
            else:
                emit("HUB_OPEN_SKIPPED", why_skip)

    emit("ROLES", "; ".join(f"{label.lower()} {p['host']} {p['model']} {p['effort'] or '-'}"
                            for label, p in report.role_rows(state)))

    active_holder: dict[str, Any] = {"proc": None}
    stopper = Stopper(active_holder)
    stop_event = stopper.event
    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, stopper.on_signal)
        signal.signal(signal.SIGTERM, stopper.on_signal)

    ledger = worktree / "test" / "shiploop_e2e" / learning_records.LEDGER.name
    needed_predecessors = {
        r["follows"] for r in state["rungs"] if r.get("follows") and r.get("status") != "PASS"
    }

    def _run_and_assess_cycle(
        rung: dict[str, Any],
        case: str,
        cycle_num: int,
        rung_dir: Path,
        stage_dir: Path,
        continue_from: Path | None,
    ) -> dict[str, Any] | None:
        """Launch one cycle, review and judge it, commit its learnings, and record the attempt; None if it halted.

        A run that finished is recorded as ``unassessed_run`` until its assessment is: a stop during the review or the
        judgment then assesses that run on resume, and does not launch it again."""
        unassessed = rung.pop("unassessed_run", None)
        if unassessed and (int(unassessed.get("cycle") or 0) != cycle_num or not (rung_dir / "result.json").is_file()):
            unassessed = None  # not this cycle's, or its folder lost the result: the run is launched again
        stage_dir.mkdir(parents=True, exist_ok=True)
        if unassessed:
            rung["unassessed_run"] = unassessed
            emit("RESUMED_RUN", f"{case}-c{cycle_num}: assessing the finished run without launching it again")
            result = _read_run_result(rung_dir)
            returncode: Any = "-"
        else:
            if rung_dir.exists():
                _archive_incomplete_dir(live_root, rung_dir, f"{case}-c{cycle_num}")

            use_mode = "checkout" if (state["dirty_fix_since_last_e2e"] or state["total_fixes"] > 0) else state["source_mode"]
            emit("LAUNCHING", f"{case} cycle {cycle_num} (source={use_mode}, dir={rung_dir})")

            run_out = _execute_rung_run(
                worktree=worktree,
                case=case,
                rung_dir=rung_dir,
                log_path=logs_root / f"{case}-c{cycle_num}.log",
                source_mode=use_mode,
                stage_build_dir=stage_dir / "build",
                baseline_path=baseline_path,
                continue_from=continue_from,
                hub_url=hub_url,
                verify_auto_hub=bool(rung.get("verify_auto_hub")),
                args=args,
                active_holder=active_holder,
                run_subprocess_fn=run_subprocess_fn,
            )
            if stop_event.is_set():  # cut short: launched again on resume
                _end_what_a_stopped_run_left(rung_dir, emit)
                _halt_interrupted(state)
                return None
            result, returncode = run_out["result"], run_out["returncode"]
        auto_hub_info: dict[str, Any] | None = None
        if rung.get("verify_auto_hub"):
            auto_hub_info = ladder.verify_rung_auto_hub(rung_dir, result or None)
            if not auto_hub_info.get("pass") and result.get("pass"):
                result["pass"] = False

        emit("GRADED", f"{case}-c{cycle_num}: pass={bool(result.get('pass'))}, rc={returncode}")

        invoked_ok = bool((result.get("invoked") or {}).get("pass"))
        plugin_ok = bool((result.get("plugin") or {}).get("pass"))
        if not (invoked_ok and plugin_ok):
            state["status"] = "HALT_ENV_WIRING"
            state["stop_reason"] = (
                f"{case}-c{cycle_num} failed wiring check (invoked={invoked_ok}, plugin={plugin_ok}); "
                "never blaming ShipLoop"
            )
            rung["status"] = "FAIL"
            rung.setdefault("attempts", []).append({
                "cycle": cycle_num,
                "pass": False,
                "run_dir": str(rung_dir),
                **({"auto_hub": auto_hub_info} if auto_hub_info is not None else {}),
                "triage": {"action": "HALT_ENV_WIRING"},
            })
            emit("HALT_ENV_WIRING", state["stop_reason"])
            return None

        if not unassessed:
            rung["unassessed_run"] = {"cycle": cycle_num, "run_dir": str(rung_dir)}
            state["updated_at"] = utc_now()
            report.write_voyage_artifacts(campaign, state)

        emit("REVIEWING_JUDGING", f"{case}-c{cycle_num}")
        dossier = _build_attempt_dossier(
            rung_dir,
            result,
            case_spec=catalog_map.get(case),
            worktree=worktree,
        )
        measured = _measure_fix(state, rung, case=case, cycle_num=cycle_num, result=result, dossier=dossier,
                                ledger=ledger)
        if measured:
            state["updated_at"] = utc_now()
            report.write_voyage_artifacts(campaign, state)
            emit("MEASURED", f"{case}-c{cycle_num}: " + "; ".join(
                f"{m['finding']} {m['before']} -> {'-' if m['after'] is None else m['after']}, {m['result']}" for m in measured))
        assessed = _assess_run(
            rung_dir,
            worktree=worktree,
            cycle_num=cycle_num,
            ledger=ledger,
            args=args,
            review_fn=review_fn,
            judge_fn=judge_fn,
            dossier=dossier,
            stop_event=stop_event,
        )
        if assessed is None:  # cut short: the run stays recorded as unassessed, and resume assesses it
            _halt_interrupted(state)
            return None
        rev, verdict = assessed
        triage_res = triage_mod.triage_run(result, rev, verdict, dossier=dossier)
        emit("TRIAGE", f"{case}-c{cycle_num} -> {triage_res['action']}")

        if triage_res.get("assessment_valid", True) and (rev.get("validity") or {}).get("discovery_qualified"):
            # Only a counted material finding is admitted; minor ones and uncounted ones are recorded with their reason.
            routes = {
                "implementation": triage_res["non_trivial"],
                "owner_challenges": triage_res["owner_challenges"],
                "harness": triage_res["harness"],
                "recorded": [*triage_res["deferred_minor"], *triage_res["uncounted"]],
            }
            ingested_ids = learning_records.ingest(
                rev,
                routes,
                {"run": str(rung_dir), "case": case, "review_sha256": verdict.get("review_sha256"), "exposure": "development"},
                ledger,
            )
            for finding, record in zip(triage_res["non_trivial"], ingested_ids):  # ingest returns ids in route order
                finding["record"] = record
        else:
            ingested_ids = []

        head_sha = git_ops.git(worktree, "rev-parse", "HEAD")
        prior = git_ops.git(worktree, "log", "-3", "--format=%H").split()
        l_msg = _learnings_message_for_sail(
            case=case,
            cycle_num=cycle_num,
            sha=head_sha,
            result=result,
            rev=rev,
            verdict=verdict,
            triage_res=triage_res,
            prior=prior,
            learning_records_ids=ingested_ids,
            note_lines=[
                f"Sail triage: {triage_res['action']}",
                *_fix_tested_by_this_run(state, rung),
                *(
                    [f"Owner challenges: {len(triage_res['owner_challenges'])}"]
                    if triage_res.get("owner_challenges") else []
                ),
                *(
                    [f"Harness notes: {len(triage_res['harness'])}"]
                    if triage_res.get("harness") else []
                ),
            ],
        )
        l_commit = git_ops.commit_learnings(
            worktree,
            l_msg,
            stage_dir,
            run_dir=rung_dir,
            cycle=cycle_num,
            short_sha=head_sha[:8],
        )

        pre_fix_sha = git_ops.git(worktree, "rev-parse", "HEAD")
        attempt_rec: dict[str, Any] = {
            "cycle": cycle_num,
            "pass": bool(result.get("pass")),
            "run_dir": str(rung_dir),
            **({"auto_hub": auto_hub_info} if auto_hub_info is not None else {}),
            "learnings_commit": l_commit,
            "learning_records": ingested_ids,
            "record_ids": _fixed_records(triage_res),
            "pre_fix_sha": pre_fix_sha,
            "dossier": dossier,
            "triage": triage_res,
            "fix": None,
        }
        rung.setdefault("attempts", []).append(attempt_rec)
        rung.pop("unassessed_run", None)
        if triage_res.get("assessment_valid", True) and triage_res["action"] == triage_mod.NON_TRIVIAL_REITERATE:
            _record_open_defects(state, case, cycle_num, triage_res.get("non_trivial") or [])
        state["updated_at"] = utc_now()
        report.write_voyage_artifacts(campaign, state)

        if not triage_res.get("assessment_valid", True):
            rung["status"] = "HALT_ASSESSMENT_INVALID"
            state["status"] = "HALT_ASSESSMENT_INVALID"
            state["stop_reason"] = (
                f"{case}-c{cycle_num} assessment invalid "
                f"(review={(rev.get('validity') or {}).get('status')}, "
                f"judge={(verdict.get('validity') or {}).get('status')})"
            )
            emit("HALT_ASSESSMENT_INVALID", state["stop_reason"])
            return None
        return attempt_rec

    try:
        for rung in state["rungs"]:
            case = rung["case"]
            if stop_event.is_set():
                state["status"] = "HALT_INTERRUPTED"
                state["stop_reason"] = "interrupted by signal"
                break

            if rung.get("status") == "PASS" and case in state["passed_run_dirs"]:
                pred_dir = Path(state["passed_run_dirs"][case])
                needs_work = case in needed_predecessors
                if (pred_dir / "result.json").is_file() and (not needs_work or (pred_dir / "work" / ".git").exists()):
                    emit("RESUMED_PASS", f"{case} (reusing {pred_dir})")
                    continue
                emit("RESUME_RERUN", f"{case} passed directory incomplete ({pred_dir}); re-running")
                rung["status"] = "pending"

            continue_from: Path | None = None
            if rung.get("follows"):
                pred_case = rung["follows"]
                pred_str = state["passed_run_dirs"].get(pred_case)
                if not pred_str or not (Path(pred_str) / "work" / ".git").exists():
                    state["status"] = "HALT_MISSING_PREDECESSOR"
                    state["stop_reason"] = f"{case} follows {pred_case}, whose work/.git is missing"
                    emit("HALT", state["stop_reason"])
                    break
                continue_from = Path(pred_str)

            attempts = rung.get("attempts") or []
            rung_completed_by_pending = False
            if attempts:
                last_att = attempts[-1]
                last_cycle = int(last_att.get("cycle") or 1)
                last_triage = last_att.get("triage") or {}
                last_action = last_triage.get("action")
                if (
                    args.resume
                    and last_att.get("fix") is None
                    and last_triage.get("assessment_valid", True)
                    and last_action == triage_mod.NON_TRIVIAL_REITERATE
                ):
                    pre_sha = last_att.get("pre_fix_sha")
                    actual_head = git_ops.git(worktree, "rev-parse", "HEAD")
                    synced_merged = bool(resumed_sync_res and resumed_sync_res.get("status") == "merged")
                    if pre_sha and not synced_merged and actual_head != pre_sha:
                        rung["status"] = "FAIL"
                        state["status"] = "HALT_DIRTY_WORKTREE_RESUME"
                        state["stop_reason"] = (
                            f"{case}-c{last_cycle} pending fix found unexpected worktree HEAD {actual_head[:12]} "
                            f"(expected {str(pre_sha)[:12]})"
                        )
                        emit("HALT_DIRTY_WORKTREE_RESUME", state["stop_reason"])
                        break
                    last_att["pre_fix_sha"] = actual_head
                    emit(
                        "RESUMED_TRIAGE",
                        f"{case}-c{last_cycle}: fixing {len(last_triage.get('non_trivial') or [])} recorded "
                        "finding(s) without re-running the cycle",
                    )
                    outcome, cycle_num = _apply_pending_fix(
                        state=state,
                        rung=rung,
                        attempt_rec=last_att,
                        case=case,
                        cycle_num=last_cycle,
                        triage_res=last_triage,
                        worktree=worktree,
                        campaign_id=campaign_id,
                        stage_dir=stages_root / f"{case}-c{last_cycle}",
                        campaign=campaign,
                        stop_event=stop_event,
                        args=args,
                        fix_fn=fix_fn,
                        emit=emit,
                        resumed_sync_shiploop_changed=bool(resumed_sync_res and resumed_sync_res.get("shiploop_changed")),
                        resumed_sync_sha=str(resumed_sync_res["head_sha"]) if (resumed_sync_res and resumed_sync_res.get("head_sha")) else None,
                    )
                    if outcome == "halt":
                        break
                    if outcome == "advance":
                        rung_completed_by_pending = True
                        cycle_num = last_cycle
                elif (last_att.get("fix") or {}).get("status") in ("applied", "resolved_by_sync"):
                    cycle_num = last_cycle + 1
                else:
                    cycle_num = last_cycle
            else:
                cycle_num = 1

            while not rung_completed_by_pending:
                if stop_event.is_set():
                    state["status"] = "HALT_INTERRUPTED"
                    state["stop_reason"] = "interrupted by signal"
                    break

                rung_dir = live_root / f"{case}-c{cycle_num}"
                stage_dir = stages_root / f"{case}-c{cycle_num}"
                attempt_rec = _run_and_assess_cycle(rung, case, cycle_num, rung_dir, stage_dir, continue_from)
                if attempt_rec is None:
                    break
                triage_res = attempt_rec["triage"]

                action = triage_res["action"]
                if action == triage_mod.PASS_ADVANCE:
                    # A defect is verified only by its count on the next run (_measure_fix), never by a passing rung.
                    rung["status"] = "PASS"
                    state["passed_run_dirs"][case] = str(rung_dir)
                    state["dirty_fix_since_last_e2e"] = False
                    state["updated_at"] = utc_now()
                    report.write_voyage_artifacts(campaign, state)
                    emit("ADVANCING", f"{case} passed cleanly")
                    break

                if action == triage_mod.NON_TRIVIAL_REITERATE:
                    outcome, cycle_num = _apply_pending_fix(
                        state=state,
                        rung=rung,
                        attempt_rec=attempt_rec,
                        case=case,
                        cycle_num=cycle_num,
                        triage_res=triage_res,
                        worktree=worktree,
                        campaign_id=campaign_id,
                        stage_dir=stage_dir,
                        campaign=campaign,
                        stop_event=stop_event,
                        args=args,
                        fix_fn=fix_fn,
                        emit=emit,
                    )
                    if outcome == "reiterate":
                        continue
                    break
                # HALT_FAILED
                rung["status"] = "FAIL"
                state["status"] = "HALT_FAILED"
                state["stop_reason"] = f"{case}-c{cycle_num} failed with 0 admitted ShipLoop fixes"
                emit("HALT_FAILED", state["stop_reason"])
                break

            if state["status"].startswith("HALT"):
                break

        # Final confirmation smoke while a ShipLoop change no run has tested waits: one a resume merged from main after
        # the last rung's run (a rejected fix on that rung leaves it untested; a kept one is tested by the next run).
        if not state["status"].startswith("HALT") and state["dirty_fix_since_last_e2e"] and stop_event.is_set():
            _halt_interrupted(state)
        if not state["status"].startswith("HALT") and state["dirty_fix_since_last_e2e"]:
            emit("CONFIRMATION_SMOKE", "a ShipLoop change no run has tested waits; running fast hello confirmation smoke")
            confirm_dir = live_root / "hello-confirm-c1"
            if confirm_dir.exists():
                _archive_incomplete_dir(live_root, confirm_dir, "hello-confirm-c1")
            confirm_stage = stages_root / "hello-confirm-c1"
            confirm_stage.mkdir(parents=True, exist_ok=True)
            c_out = _execute_rung_run(
                worktree=worktree,
                case="hello",
                rung_dir=confirm_dir,
                log_path=logs_root / "hello-confirm-c1.log",
                source_mode="checkout",
                stage_build_dir=confirm_stage / "build",
                baseline_path=baseline_path,
                continue_from=None,
                hub_url=hub_url,
                verify_auto_hub=False,
                args=args,
                active_holder=active_holder,
                run_subprocess_fn=run_subprocess_fn,
            )
            c_res = c_out["result"]
            c_inv = bool((c_res.get("invoked") or {}).get("pass"))
            c_plg = bool((c_res.get("plugin") or {}).get("pass"))
            c_dossier = None
            c_assessed = None
            if stop_event.is_set():  # cut short: the smoke runs again on resume
                _end_what_a_stopped_run_left(confirm_dir, emit)
            elif c_inv and c_plg and c_res.get("pass"):
                c_dossier = _build_attempt_dossier(
                    confirm_dir,
                    c_res,
                    case_spec=catalog_map.get("hello"),
                    worktree=worktree,
                )
                c_assessed = _assess_run(
                    confirm_dir,
                    worktree=worktree,
                    cycle_num=1,
                    ledger=ledger,
                    args=args,
                    review_fn=review_fn,
                    judge_fn=judge_fn,
                    dossier=c_dossier,
                    stop_event=stop_event,
                )
            if stop_event.is_set() and c_assessed is None:
                _halt_interrupted(state)
            elif not (c_inv and c_plg and c_res.get("pass")):
                state["status"] = "HALT_CONFIRMATION_FAILED"
                state["stop_reason"] = "final confirmation smoke (hello) failed on a ShipLoop change no other run had tested"
                state["confirmation_smoke"] = {"case": "hello", "pass": False, "run_dir": str(confirm_dir)}
                emit("HALT", state["stop_reason"])
            elif c_assessed is not None:
                rev, verdict = c_assessed
                c_triage = triage_mod.triage_run(c_res, rev, verdict, dossier=c_dossier)
                head_sha = git_ops.git(worktree, "rev-parse", "HEAD")
                prior = git_ops.git(worktree, "log", "-3", "--format=%H").split()
                c_msg = _learnings_message_for_sail(
                    case="hello",
                    cycle_num=1,
                    sha=head_sha,
                    result=c_res,
                    rev=rev,
                    verdict=verdict,
                    triage_res=c_triage,
                    prior=prior,
                    note_lines=[
                        "Confirmation smoke: the first run of a ShipLoop change no other run had tested.",
                        *_fix_tested_by_this_run(state, state["rungs"][-1]),
                    ],
                )
                c_commit = git_ops.commit_learnings(
                    worktree,
                    c_msg,
                    confirm_stage,
                    run_dir=confirm_dir,
                    cycle=1,
                    short_sha=head_sha[:8],
                )
                if not c_triage.get("assessment_valid", True) or c_triage.get("action") != triage_mod.PASS_ADVANCE:
                    state["status"] = "HALT_CONFIRMATION_FAILED"
                    state["stop_reason"] = (
                        f"final confirmation smoke (hello) triage={c_triage.get('action')}, "
                        f"valid={c_triage.get('assessment_valid')}"
                    )
                    state["confirmation_smoke"] = {
                        "case": "hello",
                        "pass": False,
                        "action": c_triage.get("action"),
                        "run_dir": str(confirm_dir),
                        "learnings_commit": c_commit,
                    }
                    emit("HALT", state["stop_reason"])
                else:
                    state["dirty_fix_since_last_e2e"] = False
                    state["confirmation_smoke"] = {
                        "case": "hello",
                        "pass": True,
                        "run_dir": str(confirm_dir),
                        "learnings_commit": c_commit,
                    }

        all_passed = (
            not state["status"].startswith("HALT")
            and all(r.get("status") == "PASS" for r in state["rungs"])
            and not state["dirty_fix_since_last_e2e"]
        )
        if all_passed:
            audit = holistic_mod.build_holistic_audit(campaign, state)
            state["holistic_audit"] = audit
            if not audit.get("gate_pass", True):
                state["status"] = "HALT_HOLISTIC_FINDINGS"
                state["stop_reason"] = (
                    f"holistic gate failed: unresolved_open_defects={len(audit.get('unresolved_open_defects') or [])}, "
                    f"unresolved_hard_invariants={len(audit.get('unresolved_hard_invariants') or [])}"
                )
                emit("HALT_HOLISTIC_FINDINGS", state["stop_reason"])
                all_passed = False
        if all_passed and args.autopilot and stop_event.is_set():  # told to stop before delivery began: none starts
            _halt_interrupted(state)
        elif all_passed:
            if args.autopilot:
                emit("DELIVERY", f"all rungs passed; running autopilot delivery for {branch}")
                dlv = deliver_fn(
                    repo_root=repo_root,
                    worktree=worktree,
                    branch=branch,
                    emit=emit,
                )
                state["delivery"] = dlv
                if dlv.get("status") == "DELIVERED":
                    state["status"] = "DELIVERED"
                elif dlv.get("status") == "PUSHED_REFRESH_DEFERRED":
                    state["status"] = "PUSHED_REFRESH_DEFERRED"
                    emit("FOLLOWUP", f"Push & GitHub Release succeeded. Run manually: {dlv.get('followup_command')}")
                else:
                    state["status"] = "HALT_DELIVERY_BLOCKED"
                    state["stop_reason"] = dlv.get("error")
                    emit("HALT_DELIVERY_BLOCKED", str(dlv.get("error")))
            else:
                state["status"] = "PASS"
                emit("PASS", f"all rungs passed; verified branch {branch} in {worktree} (not delivered: --autopilot delivers it)")

    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt) or stop_event.is_set():
            state["status"] = "HALT_INTERRUPTED"
            state["stop_reason"] = state.get("stop_reason") or "interrupted"
        else:
            state["status"] = "HALT_ERROR"
            state["stop_reason"] = f"unexpected {type(exc).__name__}: {exc}"
        raise
    finally:
        stopper.finish()
        if stop_event.is_set():
            emit("STOPPED", stopper.summary())
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGINT, prev_sigint)
            signal.signal(signal.SIGTERM, prev_sigterm)
        git_ops.recover_withheld(worktree)
        if hub_url and not args.keep_viewer:
            hub_stop_fn(viewer_state, repo_root=repo_root)
            state["hub_url"] = None
        state["updated_at"] = utc_now()
        report.write_voyage_artifacts(campaign, state)

    emit("DONE", f"status={state['status']} summary={campaign / 'voyage-summary.html'}")
    return 0 if state["status"] in ("PASS", "DELIVERED", "PUSHED_REFRESH_DEFERRED") else 1


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_voyages:
        print(voyages_mod.format_voyages_list())
        return 0
    return run_voyage(args)
