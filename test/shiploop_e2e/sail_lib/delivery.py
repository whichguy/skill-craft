"""Autopilot delivery: safe remote merge (no rebase), ff-only main integration, release, push, and host refresh."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from . import git_ops


def _run_cmd(argv: list[str], *, cwd: Path, timeout: float = 1800) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        cwd=str(cwd),
        env=git_ops.clean_git_env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
        stdin=subprocess.DEVNULL,
    )


def _has_pending_notes(repo: Path) -> bool:
    changes = repo / "changes"
    return changes.is_dir() and any(changes.glob("*/*.md"))


def deliver_voyage(
    *,
    repo_root: Path,
    worktree: Path,
    branch: str,
    remote: str = "origin",
    target_branch: str = "main",
    emit=None,
) -> dict[str, Any]:
    """Merge sail/<id> -> main (ff-only), check boundary/quick, cut release if pending notes exist, push & refresh."""
    def log(msg: str) -> None:
        if emit:
            emit("DELIVERY", msg)

    # 1. Pre-check clean root checkout before mutating main.
    root_branch = git_ops.git(repo_root, "rev-parse", "--abbrev-ref", "HEAD")
    if root_branch != target_branch:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": f"root checkout is on {root_branch!r}, expected {target_branch!r}; branch {branch} preserved",
        }
    root_dirty = git_ops.git(repo_root, "status", "--porcelain=v1", "--untracked-files=all")
    if root_dirty:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": f"root checkout is dirty; commit or clean before --autopilot delivery (branch {branch} preserved)",
        }

    # 2. Fetch remote target_branch and check if origin/main moved ahead of branch.
    fetch_done = _run_cmd(["git", "-C", str(repo_root), "fetch", remote, target_branch], cwd=repo_root, timeout=120)
    if fetch_done.returncode != 0:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": f"git fetch {remote} {target_branch} failed: {(fetch_done.stderr or fetch_done.stdout).strip()}",
        }
    remote_ref = f"{remote}/{target_branch}"
    remote_sha = git_ops.git(repo_root, "rev-parse", remote_ref)
    wt_head = git_ops.git(worktree, "rev-parse", "HEAD")

    is_ancestor = git_ops.git_run(worktree, "merge-base", "--is-ancestor", remote_sha, wt_head).returncode == 0
    if not is_ancestor:
        # Check whether remote moved inside skills/shiploop/ or changes/shiploop/.
        merge_base = git_ops.git(worktree, "merge-base", wt_head, remote_sha)
        foreign_paths = git_ops.git(worktree, "diff", "--name-only", merge_base, remote_sha).splitlines()
        if any(p.startswith(("skills/shiploop/", "changes/shiploop/")) for p in foreign_paths):
            return {
                "status": "blocked",
                "push_succeeded": False,
                "refresh_succeeded": False,
                "error": (
                    f"{remote_ref} moved in skills/shiploop/ or changes/shiploop/; "
                    f"halting autopilot without rebase and preserving {branch}"
                ),
            }
        log(f"merging non-conflicting {remote_ref} ({remote_sha[:8]}) into {branch} (no rebase)")
        merge_done = _run_cmd(
            ["git", "-C", str(worktree), "merge", "--no-edit", remote_sha],
            cwd=worktree,
            timeout=120,
        )
        if merge_done.returncode != 0:
            _run_cmd(["git", "-C", str(worktree), "merge", "--abort"], cwd=worktree, timeout=30)
            return {
                "status": "blocked",
                "push_succeeded": False,
                "refresh_succeeded": False,
                "error": f"merge of {remote_ref} into {branch} conflicted; aborted cleanly and preserved {branch}",
            }
        wt_head = git_ops.git(worktree, "rev-parse", "HEAD")
        # Re-verify quick tier + release boundary after merge.
        quick_after = _run_cmd(
            ["bash", "test/run-all.sh", "--group", "quick", "--changed-from", remote_sha],
            cwd=worktree,
        )
        if quick_after.returncode != 0:
            return {
                "status": "blocked",
                "push_succeeded": False,
                "refresh_succeeded": False,
                "error": f"quick tier failed after merging {remote_ref} into {branch}",
            }

    # Ensure root main can fast-forward cleanly to wt_head (no ahead commits on main outside branch).
    main_head = git_ops.git(repo_root, "rev-parse", "HEAD")
    if git_ops.git_run(repo_root, "merge-base", "--is-ancestor", main_head, wt_head).returncode != 0:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": (
                f"local {target_branch} ({main_head[:8]}) has commits not in {branch} ({wt_head[:8]}); "
                f"preserving {branch}"
            ),
        }

    # 3. Verify release boundary & quick tier inside worktree BEFORE mutating main.
    boundary_cmd = [sys.executable, "-B", "scripts/check-release-boundary.py", "--base", remote_sha]
    b_check = _run_cmd(boundary_cmd, cwd=worktree, timeout=300)
    if b_check.returncode != 0:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": f"release boundary check failed: {(b_check.stderr or b_check.stdout).strip()}",
        }

    quick_cmd = ["bash", "test/run-all.sh", "--group", "quick", "--changed-from", remote_sha]
    q_check = _run_cmd(quick_cmd, cwd=worktree, timeout=1800)
    if q_check.returncode != 0:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": f"quick tier failed on {branch}: {(q_check.stderr or q_check.stdout).strip()[-1000:]}",
        }

    # Fast-forward main to sail/<id> (never squash).
    ff_done = _run_cmd(["git", "-C", str(repo_root), "merge", "--ff-only", wt_head], cwd=repo_root, timeout=120)
    if ff_done.returncode != 0:
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": f"fast-forward merge of {branch} into {target_branch} failed: {(ff_done.stderr or ff_done.stdout).strip()}",
        }

    def _restore_main(err_msg: str) -> dict[str, Any]:
        _run_cmd(["git", "-C", str(repo_root), "reset", "--hard", "-q", main_head], cwd=repo_root, timeout=60)
        return {
            "status": "blocked",
            "push_succeeded": False,
            "refresh_succeeded": False,
            "error": err_msg,
        }

    # 4. Run release.py when pending change notes exist.
    released_commit: str | None = None
    if _has_pending_notes(repo_root):
        log("pending change notes found; running scripts/release.py --dry-run")
        dry = _run_cmd([sys.executable, "-B", "scripts/release.py", "--dry-run"], cwd=repo_root, timeout=300)
        if dry.returncode != 0:
            return _restore_main(f"release.py --dry-run failed: {(dry.stderr or dry.stdout).strip()}")
        log("cutting release via scripts/release.py")
        rel = _run_cmd([sys.executable, "-B", "scripts/release.py"], cwd=repo_root, timeout=600)
        if rel.returncode != 0:
            return _restore_main(f"release.py failed: {(rel.stderr or rel.stdout).strip()}")
        released_commit = git_ops.git(repo_root, "rev-parse", "HEAD")

    # 5. Push + GitHub Release + Host Refresh via scripts/release-push.py.
    expected_head = git_ops.git(repo_root, "rev-parse", "HEAD")
    expected_tree = git_ops.git(repo_root, "rev-parse", "HEAD^{tree}")
    checks: list[list[str]] = [
        [sys.executable, "-B", "scripts/check-release-boundary.py", "--base", remote_sha],
    ]
    if released_commit is not None:
        checks.append(["bash", "scripts/sync-plugin-views.sh", "--check"])
    push_cmd = [
        sys.executable, "-B", "scripts/release-push.py",
        "--repo", str(repo_root),
        "--remote", remote,
        "--branch", target_branch,
        "--expected-head", expected_head,
        "--expected-tree", expected_tree,
        "--expected-base", remote_sha,
        "--github-release", "auto",
        "--refresh-hosts",
    ]
    for chk in checks:
        push_cmd.extend(["--check", json.dumps(chk)])

    log(f"pushing {expected_head[:8]} and refreshing hosts via scripts/release-push.py")
    pushed = _run_cmd(push_cmd, cwd=repo_root, timeout=1800)
    if pushed.returncode == 0:
        try:
            payload = json.loads(pushed.stdout) if pushed.stdout.strip() else {}
        except ValueError:
            payload = {"raw": pushed.stdout.strip()}
        return {
            "status": "DELIVERED",
            "push_succeeded": True,
            "refresh_succeeded": True,
            "head": expected_head,
            "release_commit": released_commit,
            "result": payload,
        }

    # 6. Distinguish remote push+GH release success from live-host refresh lock failure.
    err_text = (pushed.stderr or pushed.stdout).strip()
    if "host refresh failed after push:" in err_text:
        ls_done = _run_cmd(
            ["git", "-C", str(repo_root), "ls-remote", "--exit-code", remote, f"refs/heads/{target_branch}"],
            cwd=repo_root,
            timeout=60,
        )
        if ls_done.returncode == 0 and f"{expected_head}\trefs/heads/{target_branch}" in ls_done.stdout:
            return {
                "status": "PUSHED_REFRESH_DEFERRED",
                "push_succeeded": True,
                "refresh_succeeded": False,
                "head": expected_head,
                "release_commit": released_commit,
                "followup_command": "python3 scripts/release-refresh.py",
                "error": err_text,
            }

    return {
        "status": "blocked",
        "push_succeeded": False,
        "refresh_succeeded": False,
        "head": expected_head,
        "release_commit": released_commit,
        "error": err_text,
    }
