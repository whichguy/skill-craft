"""Worktree isolation, withheld crash recovery, unique evidence, and Git helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Mapping

HARNESS = Path(__file__).resolve().parents[1]
if str(HARNESS) not in sys.path:
    sys.path.insert(0, str(HARNESS))

import learning_records  # noqa: E402

FORBIDDEN_GIT_VARS = frozenset({
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE", "GIT_SHALLOW_FILE", "GIT_REPLACE_REF_BASE",
})


def clean_git_env(base_env: Mapping[str, str] | None = None) -> dict[str, str]:
    src = os.environ if base_env is None else base_env
    return {
        k: v
        for k, v in src.items()
        if k not in FORBIDDEN_GIT_VARS and not k.startswith("GIT_CONFIG")
    }


def git(repo: Path, *args: str, env: Mapping[str, str] | None = None) -> str:
    run_env = clean_git_env(env)
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=run_env,
        stdin=subprocess.DEVNULL,
    ).stdout.strip()


def git_run(repo: Path, *args: str, env: Mapping[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    run_env = clean_git_env(env)
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False,
        capture_output=True,
        text=True,
        env=run_env,
        stdin=subprocess.DEVNULL,
    )


def create_worktree(repo_root: Path, campaign_id: str, base_ref: str = "HEAD") -> tuple[Path, str]:
    branch = f"sail/{campaign_id}"
    wt_root = repo_root / ".worktrees"
    wt_root.mkdir(parents=True, exist_ok=True)
    worktree = wt_root / f"sail-{campaign_id}"
    git(repo_root, "worktree", "add", "-q", str(worktree), "-b", branch, base_ref)
    return worktree, branch


def recover_withheld(worktree: Path) -> list[str]:
    """Clear any leftover --skip-worktree flags from crashed boundary.withheld() and restore HEAD bytes."""
    done = git_run(worktree, "ls-files", "-v")
    if done.returncode != 0:
        return []
    skipped: list[str] = []
    for line in done.stdout.splitlines():
        if line.startswith("S "):
            rel = line[2:]
            if rel:
                skipped.append(rel)
    if not skipped:
        return []
    git_run(worktree, "update-index", "--no-skip-worktree", "--", *skipped)
    git_run(worktree, "checkout", "HEAD", "--", *skipped)
    return skipped


def unique_evidence_path(
    worktree: Path,
    run_dir: Path,
    *,
    cycle: int,
    short_sha: str,
) -> str | None:
    """Write compact review-export.json to a unique per-cycle path so re-runs never overwrite earlier cycles."""
    try:
        bundle = run_dir / "review-export" / "review-export.json"
        text = bundle.read_text(encoding="utf-8")
        keys = list(json.loads(text)["docs"]["runs"])
        if len(keys) != 1 or not keys[0] or "/" in keys[0] or keys[0].startswith("."):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    safe_sha = short_sha[:12] or "unknown"
    relative = f"test/shiploop_e2e/evidence/{keys[0]}-c{cycle}-{safe_sha}.json"
    dest = worktree / relative
    suffix = 2
    while dest.exists():
        relative = f"test/shiploop_e2e/evidence/{keys[0]}-c{cycle}-{safe_sha}-{suffix}.json"
        dest = worktree / relative
        suffix += 1
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    return relative


def commit_learnings(
    worktree: Path,
    message: str,
    stage: Path,
    *,
    run_dir: Path,
    cycle: int,
    short_sha: str,
) -> str:
    """Append entry to LEARNINGS.md and commit with unique per-cycle evidence and learning-records.jsonl."""
    learnings_path = worktree / "test" / "shiploop_e2e" / "LEARNINGS.md"
    subject, _, body = message.partition("\n\n")
    body = body.split("\nCo-Authored-By:", 1)[0].rstrip()
    heading = subject.removeprefix("test(shiploop): record ")
    with learnings_path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n## {heading}\n\n{body}\n")
    stage.mkdir(parents=True, exist_ok=True)
    commit_msg_file = stage / "learnings-commit.txt"
    commit_msg_file.write_text(message, encoding="utf-8")
    evidence = unique_evidence_path(worktree, run_dir, cycle=cycle, short_sha=short_sha)
    ledger = f"test/shiploop_e2e/{learning_records.LEDGER.name}"
    records = [ledger] if (worktree / ledger).is_file() else []
    git(worktree, "add", "test/shiploop_e2e/LEARNINGS.md", *([evidence] if evidence else []), *records)
    git(worktree, "commit", "-q", "-F", str(commit_msg_file))
    return git(worktree, "rev-parse", "--short", "HEAD")


def pin_rejected_commit(
    worktree: Path,
    *,
    campaign_id: str,
    case: str,
    cycle: int,
    commit_sha: str | None,
    stage: Path,
    base_sha: str,
) -> dict[str, str | None]:
    """Pin rejected commit (if any), save rejected.patch, recover withheld files, and reset worktree."""
    ref_name = f"refs/shiploop-sail/{campaign_id}/{case}-c{cycle}"
    pinned_ref: str | None = None
    patch_path: str | None = None
    stage.mkdir(parents=True, exist_ok=True)
    if commit_sha:
        git(worktree, "update-ref", ref_name, commit_sha)
        pinned_ref = ref_name
    diff = git_run(worktree, "diff", base_sha).stdout
    if diff:
        p = stage / "rejected.patch"
        p.write_text(diff, encoding="utf-8")
        patch_path = str(p)
    recover_withheld(worktree)
    git(worktree, "reset", "--hard", "-q", base_sha)
    git(worktree, "clean", "-fdq")
    return {"ref": pinned_ref, "patch": patch_path}


def sync_worktree_from_ref(worktree: Path, target_ref: str) -> dict[str, object]:
    """Merge target_ref into the worktree branch (without rebasing) if not already an ancestor."""
    target_sha = git(worktree, "rev-parse", target_ref)
    wt_head = git(worktree, "rev-parse", "HEAD")
    if git_run(worktree, "merge-base", "--is-ancestor", target_sha, wt_head).returncode == 0:
        return {
            "status": "up_to_date",
            "target_sha": target_sha,
            "head_sha": wt_head,
            "shiploop_changed": False,
            "changed_paths": [],
        }

    dirty = git(worktree, "status", "--porcelain=v1", "--untracked-files=no")
    if dirty:
        return {
            "status": "conflict",
            "target_sha": target_sha,
            "head_sha": wt_head,
            "shiploop_changed": False,
            "changed_paths": [],
            "error": f"worktree {worktree} has uncommitted tracked changes; refusing to sync {target_sha[:8]}",
        }

    merge_base = git(worktree, "merge-base", wt_head, target_sha)
    changed_paths = [
        p for p in git(worktree, "diff", "--name-only", merge_base, target_sha).splitlines() if p
    ]
    shiploop_changed = any(p.startswith(("skills/shiploop/", "changes/shiploop/")) for p in changed_paths)

    merged = git_run(worktree, "merge", "--no-edit", target_sha)
    if merged.returncode != 0:
        if git_run(worktree, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0:
            git_run(worktree, "merge", "--abort")
        return {
            "status": "conflict",
            "target_sha": target_sha,
            "head_sha": wt_head,
            "shiploop_changed": False,
            "changed_paths": [],
            "error": f"merge of {target_sha[:8]} into worktree failed: {(merged.stderr or merged.stdout).strip()}",
        }

    return {
        "status": "merged",
        "target_sha": target_sha,
        "head_sha": git(worktree, "rev-parse", "HEAD"),
        "shiploop_changed": shiploop_changed,
        "changed_paths": changed_paths,
    }
