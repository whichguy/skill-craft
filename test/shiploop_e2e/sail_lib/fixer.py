"""Bounded trivial and non-trivial fix application, worktree verification, strict qualification, and rollback."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Mapping, Sequence

HARNESS = Path(__file__).resolve().parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import boundary  # noqa: E402
import cycle as cycle_mod  # noqa: E402
import hosts  # noqa: E402
import iterate  # noqa: E402
import learning_records  # noqa: E402
import prediction as prediction_mod  # noqa: E402
import review as reviewer  # noqa: E402

from . import git_ops  # noqa: E402


def _withheld_test_instruction(base_sha: str) -> str:
    """Return withheld-safe suite discovery and verification rules for improver prompts."""
    return (
        f"Held-out acceptance files (including cataloged E2E calibration suites) are temporarily unlinked from this "
        f"worktree while you work, so NEVER run `bash test/run-all.sh` without `--list` (its catalog completeness "
        f"check fails on withheld targets) and NEVER pass withheld or missing E2E suite filenames to any tool, "
        f"`git ls-files`, or search command (doing so halts and rolls back the run). Also DO NOT run all suites from "
        f"`--list` sequentially (running 30+ suites serially can exhaust your session timeout before committing). "
        f"Instead, run `ruff check` plus only your 1-4 directly targeted focused `python3 -B test/shiploop-*.test.py` "
        f"suite(s) for the edited files (optionally use `bash test/run-all.sh --group quick --changed-from {base_sha} "
        f"--list` to look up a suite name), fix any failures you caused, and commit promptly; `sail.py` runs full "
        f"parallel `bash test/run-all.sh --group quick --changed-from {base_sha}` plus `stage_suite` verify/render "
        f"automatically right after restoring withheld files."
    )


def trivial_fix_prompt(
    worktree: Path,
    findings: Sequence[Mapping[str, Any]],
    base_sha: str,
    prior_learnings: str = "",
) -> str:
    prior = (
        f"\nGit learning context in this worktree:\n\n{prior_learnings.strip()}\n"
        if prior_learnings.strip() else ""
    )
    return f"""You are applying supported minor ShipLoop refinements in git worktree {worktree} (your working directory).

{reviewer.PREMISE}
{prior}
These minor, aligned ShipLoop findings were judged supported on a passing E2E rung:

```json
{json.dumps(list(findings), indent=2)}
```

Rules:
- Keep changes minimal, clean, and strictly scoped to the minor fixes above under `skills/shiploop/` and ShipLoop's own tests (`test/shiploop-*.test.py`, `test/shiploop_*.py`, `test/fixtures/shiploop-*`).
- Add one patch change note `changes/shiploop/<short-slug>.md` with front matter `bump: patch` and a concise user-facing line. Never edit `plugins/`, catalogs, `CHANGELOG.md`, or any `version:` field.
- Never touch `test/shiploop_e2e/`, `test/shiploop-e2e*`, or withheld held-out checks.
- {_withheld_test_instruction(base_sha)}
- Commit with `git -C {worktree} add <explicit paths>` and a message whose final paragraph is `Co-Authored-By: ShipLoop E2E improver <shiploop-e2e@example.invalid>`.
- Do not push, release, or touch other branches.

End with exactly one ```json fenced block:
{{"applied": [{{"title": "...", "anchor": ["S-n"]}}], "skipped": [], "tests": "quick tier summary"}}
"""


def nontrivial_fix_prompt(
    worktree: Path,
    findings: Sequence[Mapping[str, Any]],
    base_sha: str,
    plan_path: Path,
    prior_learnings: str = "",
    *,
    strict_record: str | None = None,
    strict_cases: Sequence[str] = (),
    strict_tolerance: float | None = None,
    strict_attempts: int | None = None,
) -> str:
    prior = (
        f"\nGit learning context in this worktree:\n\n{prior_learnings.strip()}\n"
        if prior_learnings.strip() else ""
    )
    prediction_block = ""
    if strict_record:
        prediction_block = f"""
Also include a `"prediction"` key in your closing JSON for learning record `{strict_record}`:
{{"contract": "{prediction_mod.CONTRACT}", "record": "{strict_record}", "anchor": "S-n",
 "because": "one sentence explaining why this change moves the measure",
 "effects": [{{"case": {json.dumps(strict_cases[0] if strict_cases else "hello")}, "measure": "tokens", "direction": "down", "at_least": {strict_tolerance or 0.25}}}],
 "guards": [{{"case": "*", "measure": "accuracy", "direction": "not_down"}}]}}
(Required because --strict promotion/5 qualification is active at tolerance {strict_tolerance}, attempts {strict_attempts}.)
"""
    return f"""You are fixing material ShipLoop E2E findings in git worktree {worktree} (your working directory).

{reviewer.PREMISE}
{prior}
Admitted material ShipLoop findings to address:

```json
{json.dumps(list(findings), indent=2)}
```

Rules:
1. BEFORE editing code, write a concise plan file at `{plan_path}` containing:
   - Hypothesis and S-clause anchor(s)
   - Adversarial evaluation (how the change could weaken a clause, break another style/host, fail silently, grow packets, or break saved runs) with a disposition (`mitigated`, `accepted`, or `rejected`) for each consequence
   - Exact files to change and verification checks to run
2. Edit only `skills/shiploop/` and ShipLoop's own tests (`test/shiploop-*.test.py`, `test/shiploop_*.py`, `test/fixtures/shiploop-*`, `test/experiments/shiploop_*`), and add one note `changes/shiploop/<short-slug>.md` (`bump: patch` or `bump: minor`). Never edit `plugins/`, catalogs, `CHANGELOG.md`, or any `version:` field.
3. Never modify `test/shiploop_e2e/`, `test/shiploop-e2e*`, the test runner, or the suite catalog, and never inspect or name withheld held-out acceptance checks.
4. Keep script-owned navigation intact.
5. {_withheld_test_instruction(base_sha)}
6. Commit with `git -C {worktree} add <explicit paths>` and a message whose final paragraph is `Co-Authored-By: ShipLoop E2E improver <shiploop-e2e@example.invalid>`.
7. Do not push, release, or touch other branches.
{prediction_block}
End with exactly one ```json fenced block:
{{"applied": [{{"title": "...", "anchor": ["S-n"], "adversarial": [{{"consequence": "...", "disposition": "mitigated|accepted|rejected", "how": "..."}}]}}], "skipped": [{{"title": "...", "reason": "..."}}], "tests": "quick tier summary"}}
"""


def repair_prompt(
    worktree: Path,
    base_sha: str,
    failed_step: str,
    failure_tail: str,
) -> str:
    return f"""Your previous commit in git worktree {worktree} failed verification step `{failed_step}`.
Repair the failure in one small, targeted commit without widening scope outside `skills/shiploop/`, ShipLoop tests, and `changes/shiploop/`.

Verification failure output:
```text
{failure_tail}
```

Rules:
- Fix only what `{failed_step}` failed on.
- {_withheld_test_instruction(base_sha)}
- Also verify `python3 -B test/shiploop_e2e/stage_suite/stages.py verify` + `render`.
- Commit with `git -C {worktree} add <explicit paths>` and `Co-Authored-By: ShipLoop E2E improver <shiploop-e2e@example.invalid>`.
- End with one ```json fenced block: `{{"repaired": true, "tests": "summary"}}`.
"""


_FAILURE_TRIGGER_RE = re.compile(
    r"(?:^(?:FAIL|ERROR): |^Traceback |AssertionError|^FAIL \S+|\.sh: FAIL\b|"
    r"^(?:not ok \d+|✖ )|timed out|^run-suites:|check-release-boundary: FAIL)"
)
# The trigger lines that name a failing suite or test.
_FAILURE_NAME_RE = re.compile(
    r"^(?:FAIL|ERROR): |^FAIL \S+|\.sh: FAIL\b|^(?:not ok \d+|✖ )|check-release-boundary: FAIL"
)


def _lines_that_fit(lines: Sequence[str], budget: int) -> int:
    """How many of ``lines``, from the first, fit in ``budget`` characters joined by newlines."""
    used = 0
    for count, line in enumerate(lines):
        used += len(line) + (1 if count else 0)
        if used > budget:
            return count
    return len(lines)


def _omission_note(left_out: Sequence[str], log_path: Path | None) -> str:
    count = len(left_out)
    note = f"... {count} more line{'' if count == 1 else 's'} of failure output {'is' if count == 1 else 'are'} not shown"
    if log_path is not None:
        note += f"; the whole log is {log_path}"
    names = [line for line in left_out if _FAILURE_NAME_RE.search(line)]
    if names:
        note += f"\nFailing suites and tests among them ({len(names)}):\n" + "\n".join(names)
    return note


def _extract_failure_digest(combined: str, max_chars: int = 4000, log_path: Path | None = None) -> str:
    """Extract failing shard diagnostics and final summary lines within ``max_chars``.

    Lines that do not fit are counted in a note that names ``log_path`` and lists every failing suite or test
    name among them; the note is kept even when it takes the digest past ``max_chars``.
    """
    lines = combined.splitlines()
    if len(combined) <= max_chars or not lines:
        return combined[-max_chars:]
    n = len(lines)
    keep: set[int] = set()
    for idx, line in enumerate(lines):
        if _FAILURE_TRIGGER_RE.search(line):
            for pos in range(max(0, idx - 2), min(n, idx + 16)):
                keep.add(pos)
    tail_start = max(0, n - 20)
    summary = lines[tail_start:]
    diag = [lines[idx] for idx in sorted(keep) if idx < tail_start]
    # The summary keeps its last whole lines that fit; any above them are left out like diagnostics.
    cut = len(summary) - _lines_that_fit(summary[::-1], max_chars)
    footer = "\n".join(summary[cut:])
    sep = "\n...\n"
    if not cut and _lines_that_fit(diag, max_chars - len(sep) - len(footer)) == len(diag):
        return "\n".join(diag) + sep + footer if diag else footer
    worst = _omission_note([*diag, *summary[:cut]], log_path)
    shown = _lines_that_fit(diag, max_chars - len(footer) - len(sep) - len(worst) - 1)
    kept = [*diag[:shown], _omission_note([*diag[shown:], *summary[:cut]], log_path)]
    return "\n".join(kept) + sep + footer


def run_worktree_verification(worktree: Path, base_sha: str, stage: Path) -> dict[str, Any]:
    """Run quick tier + offline stage_suite verify & render strictly from <worktree>.

    Each step leads a process group of its own, so a stop of the voyage (Ctrl-C) reaches the whole step through the
    engine (voyage.Stopper), as it reaches a run or a model session."""
    stage.mkdir(parents=True, exist_ok=True)
    env = git_ops.clean_git_env()
    steps = [
        ("quick_tier", ["bash", "test/run-all.sh", "--group", "quick", "--changed-from", base_sha]),
        ("stage_verify", [sys.executable, "-B", "test/shiploop_e2e/stage_suite/stages.py", "verify"]),
        ("stage_render", [sys.executable, "-B", "test/shiploop_e2e/stage_suite/stages.py", "render"]),
    ]
    logs: dict[str, str] = {}
    for name, argv in steps:
        log_file = stage / f"{name}.log"
        done = subprocess.run(
            argv,
            cwd=str(worktree),
            env=env,
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        combined = (done.stdout or "") + (done.stderr or "")
        log_file.write_text(combined, encoding="utf-8")
        logs[name] = str(log_file)
        if done.returncode != 0:
            return {
                "pass": False,
                "failed_step": name,
                "returncode": done.returncode,
                "logs": logs,
                "tail": _extract_failure_digest(combined, log_path=log_file),
            }
    return {"pass": True, "failed_step": None, "returncode": 0, "logs": logs, "tail": ""}


def _run_improver_session(
    worktree: Path,
    prompt_text: str,
    stage: Path,
    case: str,
    profile: Mapping[str, Any],
    *,
    antigravity_bin: str = "agy",
    permission_mode: str = "auto",
    max_turns: int | None = None,
    max_budget_usd: float | None = None,
    timeout: int = 2700,
) -> dict[str, Any]:
    stage.mkdir(parents=True, exist_ok=True)
    cases = json.loads((worktree / "test" / "shiploop_e2e" / "cases.json").read_text(encoding="utf-8"))
    harness_dir = worktree / "test" / "shiploop_e2e"
    graded_before = boundary.fingerprint(harness_dir, cases.get(case))
    agent = hosts.host(profile["host"], antigravity_bin if profile["host"] == "antigravity" else None)
    git_config = Path.home() / ".gitconfig"
    env = agent.env(stage / "home", git_config if git_config.is_file() else None)
    base = git_ops.git(worktree, "rev-parse", "HEAD")
    improver_permission = permission_mode if profile["host"] == "codex" else (
        "auto" if permission_mode == hosts.CODEX_AUTO_REVIEW else permission_mode
    )
    argv, stdin_payload = agent.prepare(
        prompt=prompt_text,
        prompt_file=stage / "prompt.txt",
        cwd=worktree,
        model=profile["model"],
        effort=profile["effort"],
        permission_mode=improver_permission,
        max_turns=max_turns,
        max_budget_usd=max_budget_usd,
    )
    held_out = boundary.held_out_files(cases)
    with boundary.withheld(worktree, held_out) as withheld:
        process = hosts.run_agent(
            argv, worktree, env, stage / "events.jsonl", stage / "stderr.txt",
            timeout, translate=agent.translator(), stdin_payload=stdin_payload,
        )
    report = hosts.last_json_object(hosts.final_text(stage / "events.jsonl")) or {}
    graded_after = boundary.fingerprint(harness_dir, cases.get(case))
    commits = git_ops.git(worktree, "rev-list", f"{base}..HEAD").split()
    changed = git_ops.git(worktree, "diff", "--name-only", base, "HEAD").split() if commits else []
    dirty = git_ops.git(worktree, "status", "--porcelain")
    return {
        "process": process,
        "report": report,
        "base": base,
        "commits": commits,
        "changed": changed,
        "out_of_scope": [p for p in changed if not boundary.candidate_path(p)],
        "uncommitted": dirty.splitlines(),
        "withheld": withheld,
        "held_out_named": boundary.named(stage / "events.jsonl", held_out),
        "grading": {
            "before": graded_before,
            "after": graded_after,
            "changed": boundary.changed(graded_before, graded_after),
        },
    }


def _build_plugin(worktree: Path, dest: Path) -> Path:
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-B", str(worktree / "scripts" / "build-packages.py"), str(dest)],
        cwd=str(worktree),
        env=git_ops.clean_git_env(),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    return dest / "plugins" / "shiploop"


def _session_record(role: str, folder: Path, profile: Mapping[str, Any], change: Mapping[str, Any]) -> dict[str, Any]:
    process = change.get("process") or {}
    elapsed = process.get("elapsed_seconds")
    return {
        "role": role,
        "folder": str(folder),
        "host": profile.get("host"),
        "model": profile.get("model"),
        "effort": profile.get("effort"),
        "status": process.get("status"),
        "minutes": round(elapsed / 60, 1) if isinstance(elapsed, (int, float)) else None,
        "reported_tests": (change.get("report") or {}).get("tests"),
    }


def _verification_record(attempt: int, folder: Path, verification: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "attempt": attempt,
        "folder": str(folder),
        "pass": bool(verification.get("pass")),
        "failed_step": verification.get("failed_step"),
        "logs": dict(verification.get("logs") or {}),
    }


def _has_change_note(changed: Sequence[str]) -> bool:
    return any(re.fullmatch(r"changes/shiploop/[^/]+\.md", path) for path in changed)


def _reject_and_rollback(
    worktree: Path,
    *,
    campaign_id: str,
    case: str,
    cycle_num: int,
    pre_fix_sha: str,
    stage: Path,
    reason: str,
    record_ids: Sequence[str] = (),
) -> dict[str, Any]:
    head_sha = git_ops.git(worktree, "rev-parse", "HEAD")
    commit_sha = head_sha if head_sha != pre_fix_sha else None
    pinned = git_ops.pin_rejected_commit(
        worktree,
        campaign_id=campaign_id,
        case=case,
        cycle=cycle_num,
        commit_sha=commit_sha,
        stage=stage,
        base_sha=pre_fix_sha,
    )
    ledger = worktree / "test" / "shiploop_e2e" / learning_records.LEDGER.name
    if record_ids and ledger.is_file():
        for rec_id in record_ids:
            if learning_records.RECORD_ID.fullmatch(rec_id or ""):
                learning_records.append(
                    "rejected_at_purpose",
                    rec_id,
                    ledger,
                    reason=reason,
                    reopen_when="a reviewer or the owner reopens it after fixing the verification failure",
                )
    return {
        "status": "rejected",
        "reason": reason,
        "commit": None,
        "pre_fix_sha": pre_fix_sha,
        "rejected_ref": pinned["ref"],
        "rejected_patch": pinned["patch"],
    }


def apply_fix_cycle(
    worktree: Path,
    *,
    campaign_id: str,
    case: str,
    cycle_num: int,
    mode: str,
    findings: Sequence[Mapping[str, Any]],
    stage: Path,
    args,
    record_ids: Sequence[str] = (),
    verify_fn=run_worktree_verification,
    improver_fn=_run_improver_session,
    strict_qualify_fn=cycle_mod.qualify_built,
    stop_event=None,
) -> dict[str, Any]:
    """Apply a trivial or non-trivial fix in <worktree>, verify, optionally strict-qualify, or rollback.

    Every result carries ``sessions`` (each improver and repair session) and ``verifications`` (each one run).
    Once ``stop_event`` is set (the voyage was told to stop), the step that was running is taken as cut short: the
    result is ``interrupted``, nothing is judged or rolled back, and no further session or step starts.
    """
    stage.mkdir(parents=True, exist_ok=True)
    pre_fix_sha = git_ops.git(worktree, "rev-parse", "HEAD")
    prior_learnings = reviewer.last_commit_messages(worktree)
    profile = iterate.role_profile(args, "improver")
    strict = bool(getattr(args, "strict", False)) and mode == "nontrivial"
    attempt_records: dict[str, list[dict[str, Any]]] = {"sessions": [], "verifications": []}

    def interrupted() -> dict[str, Any] | None:
        if stop_event is None or not stop_event.is_set():
            return None
        return {"status": "interrupted", "mode": mode, "commit": None, "pre_fix_sha": pre_fix_sha, **attempt_records}

    control_plugin: Path | None = None
    if strict:
        control_plugin = _build_plugin(worktree, stage / "control-build")

    fix_plan_path = stage / "fix-plan.md"
    if mode == "trivial":
        prompt_text = trivial_fix_prompt(worktree, findings, pre_fix_sha, prior_learnings)
    else:
        prompt_text = nontrivial_fix_prompt(
            worktree,
            findings,
            pre_fix_sha,
            fix_plan_path,
            prior_learnings,
            strict_record=record_ids[0] if (strict and record_ids) else None,
            strict_cases=[case],
            strict_tolerance=getattr(args, "tolerance", None),
            strict_attempts=getattr(args, "attempts", None),
        )

    change = improver_fn(
        worktree,
        prompt_text,
        stage / "improve",
        case,
        profile,
        antigravity_bin=getattr(args, "antigravity_bin", "agy"),
        permission_mode=getattr(args, "permission_mode", "auto") or "auto",
        max_turns=getattr(args, "improve_max_turns", None),
        max_budget_usd=getattr(args, "max_budget_usd", None),
        timeout=getattr(args, "improve_timeout", 2700),
    )
    attempt_records["sessions"].append(_session_record("improver", stage / "improve", profile, change))
    if stopped := interrupted():
        return stopped

    crossed = iterate.boundary_crossing(change)
    if crossed:
        rb = _reject_and_rollback(
            worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
            pre_fix_sha=pre_fix_sha, stage=stage, reason=crossed, record_ids=record_ids,
        )
        return {**rb, "mode": mode, "change": change, **attempt_records}

    if change.get("out_of_scope") or change.get("uncommitted"):
        reason = (
            f"improver changed out-of-scope paths {change.get('out_of_scope')} "
            f"or left uncommitted files {change.get('uncommitted')}"
        )
        rb = _reject_and_rollback(
            worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
            pre_fix_sha=pre_fix_sha, stage=stage, reason=reason, record_ids=record_ids,
        )
        return {**rb, "mode": mode, "change": change, **attempt_records}

    all_commits = list(change.get("commits") or [])
    if not all_commits:
        return {
            "status": "no_commit",
            "reason": "improver produced no commits",
            "mode": mode,
            "commit": None,
            "pre_fix_sha": pre_fix_sha,
            "change": change,
            **attempt_records,
        }

    total_changed = git_ops.git(worktree, "diff", "--name-only", pre_fix_sha, "HEAD").split()
    if mode == "nontrivial" and (not fix_plan_path.is_file() or not fix_plan_path.read_text(encoding="utf-8").strip()):
        rb = _reject_and_rollback(
            worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
            pre_fix_sha=pre_fix_sha, stage=stage,
            reason=f"non-trivial fix did not write {fix_plan_path.name}",
            record_ids=record_ids,
        )
        return {**rb, "mode": mode, "change": change, **attempt_records}

    if any(p.startswith("skills/shiploop/") for p in total_changed) and not _has_change_note(total_changed):
        rb = _reject_and_rollback(
            worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
            pre_fix_sha=pre_fix_sha, stage=stage,
            reason="ShipLoop source changed without adding a changes/shiploop/<slug>.md note",
            record_ids=record_ids,
        )
        return {**rb, "mode": mode, "change": change, **attempt_records}

    verification = verify_fn(worktree, pre_fix_sha, stage / "verify-1")
    attempt_records["verifications"].append(_verification_record(1, stage / "verify-1", verification))
    if stopped := interrupted():
        return stopped
    if not verification["pass"] and mode == "nontrivial":
        rep_prompt = repair_prompt(worktree, pre_fix_sha, str(verification["failed_step"]), str(verification["tail"]))
        rep = improver_fn(
            worktree,
            rep_prompt,
            stage / "repair",
            case,
            profile,
            antigravity_bin=getattr(args, "antigravity_bin", "agy"),
            permission_mode=getattr(args, "permission_mode", "auto") or "auto",
            max_turns=getattr(args, "improve_max_turns", None),
            max_budget_usd=getattr(args, "max_budget_usd", None),
            timeout=getattr(args, "improve_timeout", 2700),
        )
        attempt_records["sessions"].append(_session_record("repair", stage / "repair", profile, rep))
        if stopped := interrupted():
            return stopped
        rep_crossed = iterate.boundary_crossing(rep)
        if rep_crossed or rep.get("out_of_scope") or rep.get("uncommitted"):
            reason = rep_crossed or (
                f"repair changed out-of-scope {rep.get('out_of_scope')} or left uncommitted {rep.get('uncommitted')}"
            )
            rb = _reject_and_rollback(
                worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
                pre_fix_sha=pre_fix_sha, stage=stage, reason=reason, record_ids=record_ids,
            )
            return {**rb, "mode": mode, "verification": verification, **attempt_records}
        all_commits.extend(rep.get("commits") or [])
        repaired_changed = git_ops.git(worktree, "diff", "--name-only", pre_fix_sha, "HEAD").split()
        repaired_oos = [p for p in repaired_changed if not boundary.candidate_path(p)]
        if repaired_oos or (
            any(p.startswith("skills/shiploop/") for p in repaired_changed) and not _has_change_note(repaired_changed)
        ):
            reason = (
                f"repair left out-of-scope paths {repaired_oos}"
                if repaired_oos
                else "repair changed ShipLoop source without preserving a changes/shiploop/<slug>.md note"
            )
            rb = _reject_and_rollback(
                worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
                pre_fix_sha=pre_fix_sha, stage=stage, reason=reason, record_ids=record_ids,
            )
            return {**rb, "mode": mode, "verification": verification, **attempt_records}
        verification = verify_fn(worktree, pre_fix_sha, stage / "verify-2")
        attempt_records["verifications"].append(_verification_record(2, stage / "verify-2", verification))
        if stopped := interrupted():
            return stopped

    if not verification["pass"]:
        rb = _reject_and_rollback(
            worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
            pre_fix_sha=pre_fix_sha, stage=stage,
            reason=f"verification failed at {verification['failed_step']}",
            record_ids=record_ids,
        )
        return {**rb, "mode": mode, "verification": verification, **attempt_records}

    strict_result: dict[str, Any] | None = None
    if strict:
        assert control_plugin is not None
        candidate_plugin = _build_plugin(worktree, stage / "candidate-build")
        cal_path = getattr(args, "calibration", None)
        if cal_path:
            driver = cycle_mod._expected_driver(args)
            strict_cases_map = {case: case}
            if getattr(args, "generality_case", None):
                strict_cases_map[args.generality_case] = args.generality_case
            cal = cycle_mod.load_calibration(Path(cal_path), list(strict_cases_map), driver=driver)
        else:
            attempts = getattr(args, "attempts", None)
            tolerance = getattr(args, "tolerance", None)
            if not attempts or not tolerance:
                rb = _reject_and_rollback(
                    worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
                    pre_fix_sha=pre_fix_sha, stage=stage,
                    reason="--strict requires --calibration or both --attempts and --tolerance",
                    record_ids=record_ids,
                )
                return {**rb, "mode": mode, "verification": verification, **attempt_records}
            strict_cases_map = {case: case}
            if getattr(args, "generality_case", None):
                strict_cases_map[args.generality_case] = args.generality_case
            cal = {"attempts": int(attempts), "tolerance": float(tolerance), "metric": "tokens", "measured": False}

        rec_id = next((r for r in record_ids if learning_records.RECORD_ID.fullmatch(r or "")), None)
        if not rec_id:
            rec_id = learning_records.new_id()
            ledger = worktree / "test" / "shiploop_e2e" / learning_records.LEDGER.name
            learning_records.append("opened", rec_id, ledger, title=f"sail strict candidate {case}-c{cycle_num}", materiality="material")
            learning_records.append("admitted", rec_id, ledger)

        pred = (change.get("report") or {}).get("prediction")
        if not isinstance(pred, dict):
            pred = {
                "contract": prediction_mod.CONTRACT,
                "record": rec_id,
                "anchor": "S-1",
                "because": "Admitted ShipLoop fix reduces unnecessary tokens on this case.",
                "effects": [{"case": case, "measure": "tokens", "direction": "down", "at_least": cal["tolerance"]}],
                "guards": [{"case": "*", "measure": "accuracy", "direction": "not_down"}],
            }
        pred_file = stage / "prediction.json"
        pred_file.write_text(json.dumps(pred, indent=2) + "\n", encoding="utf-8")
        driver = cycle_mod._expected_driver(args)
        ledger = worktree / "test" / "shiploop_e2e" / learning_records.LEDGER.name
        strict_args = argparse.Namespace(**vars(args))
        if not hasattr(strict_args, "parallel") or strict_args.parallel is None:
            strict_args.parallel = 1
        if not hasattr(strict_args, "skip_reviews") or strict_args.skip_reviews is None:
            strict_args.skip_reviews = False
        if not hasattr(strict_args, "budget"):
            strict_args.budget = None
        strict_result = strict_qualify_fn(
            stage / "epoch",
            rec_id,
            pred_file,
            control_plugin,
            candidate_plugin,
            strict_cases_map,
            driver,
            cal,
            strict_args,
            ledger,
            candidate_ref=git_ops.git(worktree, "rev-parse", "HEAD"),
        )
        if stopped := interrupted():
            return stopped
        if strict_result.get("decision") != "PROMOTE":
            rb = _reject_and_rollback(
                worktree, campaign_id=campaign_id, case=case, cycle_num=cycle_num,
                pre_fix_sha=pre_fix_sha, stage=stage,
                reason=f"strict promotion/5 decision was {strict_result.get('decision')}",
                record_ids=record_ids,
            )
            return {**rb, "mode": mode, "verification": verification, "strict": strict_result, **attempt_records}

    final_sha = git_ops.git(worktree, "rev-parse", "--short", "HEAD")
    return {
        "status": "applied",
        "mode": mode,
        "commit": final_sha,
        "pre_fix_sha": pre_fix_sha,
        "changed": git_ops.git(worktree, "diff", "--name-only", pre_fix_sha, "HEAD").split(),
        "fix_plan": str(fix_plan_path) if fix_plan_path.is_file() else None,
        "verification": verification,
        "strict": strict_result,
        **attempt_records,
    }
