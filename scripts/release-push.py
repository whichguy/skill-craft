#!/usr/bin/env python3
"""Check a frozen, clean release candidate, push it without force, and publish release assets.

Qualification commands are operator-selected argv arrays, not shell programs.
When the pushed range includes Skill-Craft-Release commits and the target is
GitHub (or `--github-release require` is specified), builds:
  - deterministic `<plugin>-<version>.zip` per released Antigravity plugin via
    scripts/antigravity-zip.py, verifying sha256 against
    .antigravity-plugin/marketplace.json before pushing, then creates or completes
    `<plugin>-v<version>` GitHub Releases with `--latest=false`;
  - deterministic `skill-craft-gemini-<version>.tar.gz` via
    scripts/gemini-archive.py when `gemini@<version>` is in the release,
    creating or completing `gemini-v<version>` marked `--latest` so Gemini CLI
    installs only public skills (excluding internalSkills).

The Codex-only shiploop-hooks package is consumed from the marketplace checkout.

A gated push may hold only one release commit, and it must be the candidate: the run vouches for that commit
alone. A release bound for GitHub is published only after the release tier of `ci.yml` (every suite but the long ones) passes on that exact commit
(`--ci auto`, the default, when the candidate has the workflow). The commit is pushed to a `release-candidate/`
branch, the release tier is dispatched there, and the target branch moves only on success. An earlier green or still
running full dispatch of the same commit is reused, so a rerun resumes the wait. `--ci never` skips the gate.

With `--refresh-hosts`, invokes `scripts/release-refresh.py` after publication.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

PLUGIN_RELEASE_RE = re.compile(r"\bplugin:([a-z0-9-]+)@([0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\b")
LEGACY_SKILL_CRAFT_RE = re.compile(r"(?<!plugin:)\bskill-craft@([0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\b")
GEMINI_RELEASE_RE = re.compile(r"\bgemini@([0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)\b")
GITHUB_REMOTE_RE = re.compile(
    r"^(?:https://github\.com/|ssh://git@github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)
GITHUB_REPO_ARG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
CODEX_ONLY_PLUGIN = "shiploop-hooks"


CI_WORKFLOW = "ci.yml"
# The run-names ci.yml gives the dispatched tiers that vouch for a release; a full run covers a release run.
CI_FULL_TITLE = "CI workflow_dispatch full"
CI_GATE_TITLES = ("CI workflow_dispatch release", CI_FULL_TITLE)
CANDIDATE_PREFIX = "release-candidate/"
# How long a dispatched run may take to appear in the run list.
CI_APPEAR_SECONDS = 180
# Consecutive failed status reads before the wait gives up.
CI_READ_ATTEMPTS = 5


class ReleaseError(Exception):
    pass


class HostRefreshFailed(ReleaseError):
    """The host refresh process returned a nonzero status."""


class PostPushError(ReleaseError):
    def __init__(self, args, phase, uploaded, *, refresh_failed=False, upload_failure=None):
        error = "host refresh failed after push:" if refresh_failed else "release step failed after push"
        super().__init__(error)
        self.receipt = {
            "status": "blocked",
            "error": error,
            "head": args.expected_head,
            "tree": args.expected_tree,
            "failed_phase": phase,
            "completed_release_tags": [release["tag"] for release in uploaded],
        }
        self.upload_failure = upload_failure


class ReleaseUploadError(ReleaseError):
    """Safe upload detail without provider output."""

    def __init__(self, tag, stage, category, exit_code=None):
        super().__init__("release asset operation failed")
        self.tag, self.stage, self.category, self.exit_code = tag, stage, category, exit_code

    def safe_receipt(self):
        result = {"tag": self.tag, "stage": self.stage, "category": self.category}
        if self.exit_code is not None:
            result["exit_code"] = self.exit_code
        return result


RELEASE_FAILURES = (ReleaseError, OSError, ValueError, subprocess.TimeoutExpired)


def run(argv, *, cwd, timeout=120, env=None):
    result = subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise ReleaseError(f"command failed ({result.returncode}): {argv[0]}\n{detail}")
    return result.stdout.strip()


def git(repo, *args):
    return run(["git", *args], cwd=repo)


def git_show(repo: Path, rev: str, rel: str) -> str:
    res = subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{rel}"], capture_output=True, text=True)
    if res.returncode != 0:
        raise ReleaseError(f"missing {rel} at {rev[:12]}")
    return res.stdout


def extract_commit_paths(repo: Path, rev: str, paths: list[str], dest: Path) -> None:
    archive = subprocess.run(["git", "-C", str(repo), "archive", rev, *paths],
                             check=True, capture_output=True).stdout
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tf:
        tf.extractall(dest, filter="data")


def local_identity(repo, head, tree):
    if git(repo, "rev-parse", "HEAD") != head:
        raise ReleaseError("candidate HEAD does not match --expected-head")
    if git(repo, "rev-parse", "HEAD^{tree}") != tree:
        raise ReleaseError("candidate tree does not match --expected-tree")
    if git(repo, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ReleaseError("candidate checkout must be clean, including untracked files")


def remote_identity(repo, remote, branch, expected_base):
    urls = git(repo, "remote", "get-url", "--push", "--all", remote).splitlines()
    if len(urls) != 1:
        raise ReleaseError("release remote must have exactly one push URL")
    url = urls[0]
    refs = git(repo, "ls-remote", "--exit-code", url, f"refs/heads/{branch}").splitlines()
    if refs != [f"{expected_base}\trefs/heads/{branch}"]:
        raise ReleaseError("remote branch moved or differs from --expected-base")
    return url


def resolve_gh_bin() -> str | None:
    override = os.environ.get("GH_BIN", "").strip()
    if override:
        return override if (os.path.isfile(override) and os.access(override, os.X_OK)) else shutil.which(override)
    return shutil.which("gh")


def infer_github_repo(remote_url: str, override: str | None) -> str | None:
    if override is not None:
        cleaned = override.strip()
        if not GITHUB_REPO_ARG_RE.fullmatch(cleaned):
            raise ReleaseError(f"--github-repo must be owner/repo, got {override!r}")
        return cleaned
    match = GITHUB_REMOTE_RE.fullmatch(remote_url.strip())
    return match.group(1) if match else None


def find_releases_in_range(repo: Path, base: str, head: str) -> list[dict]:
    raw = git(
        repo,
        "log",
        "--no-merges",
        "--reverse",
        "--format=%H%x1f%s%x1f%(trailers:key=Skill-Craft-Release,valueonly,unfold)%x1e",
        f"{base}..{head}",
    )
    found: list[dict] = []
    for record in raw.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f", 2)
        if len(parts) != 3:
            continue
        commit, subject, trailer_val = parts
        if not trailer_val.strip():
            continue
        plugins: list[tuple[str, str]] = []
        seen_p: set[str] = set()
        for pname, ver in PLUGIN_RELEASE_RE.findall(trailer_val):
            if pname not in seen_p:
                plugins.append((pname, ver))
                seen_p.add(pname)
        for ver in LEGACY_SKILL_CRAFT_RE.findall(trailer_val):
            if "skill-craft" not in seen_p:
                plugins.append(("skill-craft", ver))
                seen_p.add("skill-craft")
        gem_m = GEMINI_RELEASE_RE.search(trailer_val)
        gemini_ver = gem_m.group(1) if gem_m else None
        body = git(repo, "log", "-1", "--format=%B", commit).strip()
        found.append({
            "commit": commit,
            "subject": subject.strip(),
            "trailer": trailer_val.strip(),
            "plugins": plugins,
            "gemini": gemini_ver,
            "notes": body,
        })
    return found


def prepare_github_releases(repo: Path, releases: list[dict], gh_repo: str, tmp_dir: Path) -> list[dict]:
    """Validate marketplace metadata and build deterministic archives for every release commit in range."""
    asset_releases = [
        {**release, "plugins": [(name, version) for name, version in release["plugins"]
                                if name != CODEX_ONLY_PLUGIN]}
        for release in releases
    ]
    if not any(release["plugins"] or release["gemini"] for release in asset_releases):
        return []
    gh_bin = resolve_gh_bin()
    if not gh_bin:
        raise ReleaseError("gh CLI binary not found on PATH; cannot publish GitHub Release")

    zip_helper = repo / "scripts" / "antigravity-zip.py"
    gemini_helper = repo / "scripts" / "gemini-archive.py"
    plans: list[dict] = []

    for rel in asset_releases:
        rev = rel["commit"]
        if not rel["plugins"] and not rel["gemini"]:
            continue
        commit_root = tmp_dir / f"tree-{rev[:12]}"
        # Extract commit's own catalog, plugins, LICENSE, README, and gemini-extension.json when present.
        extract_paths = ["plugins", "LICENSE", "README.md"]
        if subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{rev}:catalog/plugins.json"],
                          capture_output=True).returncode == 0:
            extract_paths.append("catalog/plugins.json")
        if subprocess.run(["git", "-C", str(repo), "cat-file", "-e", f"{rev}:gemini-extension.json"],
                          capture_output=True).returncode == 0:
            extract_paths.append("gemini-extension.json")
        extract_commit_paths(repo, rev, extract_paths, commit_root)

        if rel["plugins"]:
            if not zip_helper.is_file():
                raise ReleaseError(f"missing {zip_helper}")
            mp = json.loads(git_show(repo, rev, ".antigravity-plugin/marketplace.json"))
            mp_plugins = {p.get("name"): p for p in (mp.get("plugins") or []) if isinstance(p, dict)}

            for pname, version in rel["plugins"]:
                entry = mp_plugins.get(pname)
                if not entry:
                    raise ReleaseError(f".antigravity-plugin/marketplace.json ({rev[:8]}) missing {pname}")
                if entry.get("version") != version:
                    raise ReleaseError(
                        f".antigravity-plugin/marketplace.json ({pname}) version {entry.get('version')!r} != {version!r}"
                    )
                source = entry.get("source")
                if not isinstance(source, dict):
                    raise ReleaseError(f".antigravity-plugin/marketplace.json ({pname}) missing source object")
                asset_name = f"{pname}-{version}.zip"
                expected_url = f"https://github.com/{gh_repo}/releases/download/{pname}-v{version}/{asset_name}"
                # Support legacy v<version> URLs for single-plugin pre-split releases if ever pushed.
                legacy_url = f"https://github.com/{gh_repo}/releases/download/v{version}/{asset_name}"
                tag = f"{pname}-v{version}"
                if source.get("url") == legacy_url and pname == "skill-craft" and not (commit_root / "catalog" / "plugins.json").is_file():
                    expected_url = legacy_url
                    tag = f"v{version}"
                if source.get("url") != expected_url:
                    raise ReleaseError(
                        f".antigravity-plugin/marketplace.json ({pname}) source.url {source.get('url')!r} != {expected_url!r}"
                    )
                expected_sha = source.get("sha256")
                if not isinstance(expected_sha, str) or not SHA256_RE.fullmatch(expected_sha):
                    raise ReleaseError(f".antigravity-plugin/marketplace.json ({pname}) source.sha256 invalid")
                pkg_dir = commit_root / "plugins" / pname
                if not pkg_dir.is_dir():
                    raise ReleaseError(f"missing plugins/{pname} at {rev[:8]}")
                rev_dir = tmp_dir / rev[:8]
                rev_dir.mkdir(parents=True, exist_ok=True)
                zip_path = rev_dir / asset_name
                built = run(
                    [sys.executable, "-B", str(zip_helper), "--source", str(pkg_dir), "--output", str(zip_path), "--json"],
                    cwd=repo,
                )
                meta = json.loads(built)
                if meta.get("sha256") != expected_sha:
                    raise ReleaseError(
                        f"deterministic zip sha256 {meta.get('sha256')!r} != marketplace {expected_sha!r} for {pname}"
                    )
                plans.append({
                    "kind": "plugin",
                    "plugin": pname,
                    "commit": rev,
                    "gh_bin": gh_bin,
                    "gh_repo": gh_repo,
                    "tag": tag,
                    "latest": False,
                    "asset": asset_name,
                    "archive_path": zip_path,
                    "sha256": meta["sha256"],
                    "bytes": meta["bytes"],
                    "files": meta["files"],
                    "url": expected_url,
                    "title": f"{pname} v{version}",
                    "notes": rel["notes"],
                })

        if rel["gemini"]:
            if not gemini_helper.is_file():
                raise ReleaseError(f"missing {gemini_helper}")
            gem_ver = rel["gemini"]
            gem_asset = f"skill-craft-gemini-{gem_ver}.tar.gz"
            rev_dir = tmp_dir / rev[:8]
            rev_dir.mkdir(parents=True, exist_ok=True)
            gem_path = rev_dir / gem_asset
            built = run(
                [sys.executable, "-B", str(gemini_helper), "--root", str(commit_root), "--output", str(gem_path), "--json"],
                cwd=repo,
            )
            meta = json.loads(built)
            plans.append({
                "kind": "gemini",
                "plugin": "gemini",
                "commit": rev,
                "gh_bin": gh_bin,
                "gh_repo": gh_repo,
                "tag": f"gemini-v{gem_ver}",
                "latest": True,
                "asset": gem_asset,
                "archive_path": gem_path,
                "sha256": meta["sha256"],
                "bytes": meta["bytes"],
                "files": meta["files"],
                "url": f"https://github.com/{gh_repo}/releases/download/gemini-v{gem_ver}/{gem_asset}",
                "title": f"skill-craft Gemini CLI v{gem_ver}",
                "notes": rel["notes"],
            })

    return plans


def upload_github_release(plan: dict, *, timeout: float, recovery_guard=None) -> dict:
    tag, repo = plan["tag"], plan["gh_repo"]
    archive = Path(plan["archive_path"])
    root = f"repos/{repo}"
    transient = {"timeout", "http_500", "http_502", "http_503", "http_504"}

    def command(stage, *args, allow_missing=False):
        try:
            result = subprocess.run([plan["gh_bin"], *args], cwd=archive.parent,
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise ReleaseUploadError(tag, stage, "timeout") from None
        except OSError:
            raise ReleaseUploadError(tag, stage, "command_failed") from None
        if not result.returncode:
            return result.stdout
        error = result.stderr.decode(errors="replace").strip()
        if allow_missing and result.returncode == 1 and error == "gh: Not Found (HTTP 404)":
            return None
        match = re.search(r"\(HTTP ([45]\d\d)\)", error)
        category = f"http_{match[1]}" if match else "command_failed"
        raise ReleaseUploadError(tag, stage, category, result.returncode)

    def api(stage, path="", *, missing=False, pages=False):
        flags = ("--paginate", "--slurp") if pages else ()
        data = command(stage, "api", *flags, root + path, allow_missing=missing)
        if data is None:
            return None
        try:
            value = json.loads(data)
        except ValueError:
            value = None
        if not isinstance(value, list if pages else dict):
            raise ReleaseUploadError(tag, stage, "invalid_response")
        return value

    def inspect():
        identity = api("repository")
        permissions = identity.get("permissions")
        if (not isinstance(identity.get("full_name"), str) or identity["full_name"].lower() != repo.lower()
                or not isinstance(permissions, dict) or permissions.get("push") is not True):
            raise ReleaseUploadError(tag, "repository", "unverified_repository")
        release = api("view", f"/releases/tags/{tag}", missing=True)
        ref = api("tag", f"/git/ref/tags/{tag}", missing=True)
        if release is None:
            if ref is not None:
                raise ReleaseUploadError(tag, "tag", "tag_exists_release_missing")
            pages = api("view", "/releases?per_page=100", pages=True)
            if not pages or any(not isinstance(page, list) for page in pages):
                raise ReleaseUploadError(tag, "view", "invalid_response")
            for page in pages:
                for item in page:
                    if not isinstance(item, dict) or not item.get("tag_name") or item["tag_name"] == tag:
                        raise ReleaseUploadError(tag, "view", "ambiguous_release")
            return "create"
        if release.get("tag_name") != tag or release.get("draft") is not False or release.get("prerelease", False) is not False:
            raise ReleaseUploadError(tag, "view", "ambiguous_release")
        obj = (ref or {}).get("object")
        if (not isinstance(obj, dict) or ref.get("ref") != f"refs/tags/{tag}"
                or obj.get("type") != "commit" or obj.get("sha") != plan["commit"]):
            raise ReleaseUploadError(tag, "tag", "tag_mismatch")
        assets = release.get("assets")
        if not isinstance(assets, list) or any(not isinstance(a, dict) or not a.get("name") for a in assets):
            raise ReleaseUploadError(tag, "view", "invalid_response")
        matches = [a for a in assets if a["name"] == plan["asset"]]
        if not matches:
            return "upload"
        if len(matches) != 1 or matches[0].get("state") != "uploaded":
            raise ReleaseUploadError(tag, "view", "ambiguous_asset")
        digest = matches[0].get("digest")
        if digest is None:
            data = command("download", "release", "download", tag, "--repo", repo, "-p", plan["asset"], "-O", "-")
            digest = "sha256:" + hashlib.sha256(data).hexdigest()
        if digest != "sha256:" + plan["sha256"]:
            raise ReleaseUploadError(tag, "view", "asset_mismatch")
        return "already_present"

    def write(operation):
        if hashlib.sha256(archive.read_bytes()).hexdigest() != plan["sha256"]:
            raise ReleaseUploadError(tag, operation, "asset_mismatch")
        args = ["release", operation, tag, str(archive), "--repo", repo]
        if operation == "create":
            args.extend(["--target", plan["commit"], "--title", plan["title"], "--notes", plan["notes"],
                         "--latest" if plan["latest"] else "--latest=false"])
        command(operation, *args)
        return "created" if operation == "create" else "uploaded"

    def verify_target():
        try:
            recovery_guard()
        except RELEASE_FAILURES:
            raise ReleaseUploadError(tag, "reconcile", "unverified_target") from None

    recovered = False
    operation = inspect()
    action = operation
    if operation != "already_present":
        try:
            action = write(operation)
        except ReleaseUploadError as exc:
            if recovery_guard is None or exc.category not in transient:
                raise
            verify_target()
            pending = inspect()
            if pending == "already_present":
                action = pending
            else:
                if pending == "create" and operation != "create":
                    raise ReleaseUploadError(tag, "reconcile", "release_disappeared") from None
                verify_target()
                action = write(pending)
                if inspect() != "already_present":
                    raise ReleaseUploadError(tag, "reconcile", "unverified_asset")
            recovered = True
        else:
            if inspect() != "already_present":
                raise ReleaseUploadError(tag, "reconcile", "unverified_asset")

    return {
        "action": action,
        "recovered": recovered,
        "kind": plan["kind"],
        "repo": repo,
        "tag": tag,
        "latest": plan["latest"],
        "asset": plan["asset"],
        "sha256": plan["sha256"],
        "bytes": plan["bytes"],
        "files": plan["files"],
        "url": plan["url"],
    }


def run_host_refresh(repo: Path, args: argparse.Namespace) -> dict:
    refresh_script = repo / "scripts" / "release-refresh.py"
    refresh_repo = Path(args.refresh_repo).resolve(strict=True) if args.refresh_repo else repo
    cmd = [
        sys.executable, "-B", str(refresh_script),
        "--repo", str(refresh_repo),
        "--timeout", str(args.refresh_timeout),
    ]
    for host in args.refresh_host:
        cmd.extend(["--host", host])
    if args.allow_live:
        cmd.append("--allow-live")

    done = subprocess.run(
        cmd, cwd=refresh_repo, stdin=subprocess.DEVNULL,
        capture_output=True, text=True,
        timeout=max(args.refresh_timeout * 5, 60.0), check=False,
    )
    if done.returncode != 0:
        raise HostRefreshFailed()
    raw = (done.stdout or done.stderr).strip()
    try:
        parsed = json.loads(raw) if raw else None
    except ValueError:
        parsed = None
    return parsed if isinstance(parsed, dict) else {"status": "refreshed", "raw": raw}


def find_gate_run(gh_bin: str, gh_repo: str, head: str, *, repo: Path, timeout: float) -> dict | None:
    """The newest release or full dispatch of exactly this commit that passed or is still running."""
    raw = run([gh_bin, "run", "list", "--repo", gh_repo, "--workflow", CI_WORKFLOW, "--commit", head,
               "--event", "workflow_dispatch", "--limit", "20",
               "--json", "databaseId,headSha,displayTitle,status,conclusion,url"], cwd=repo, timeout=timeout)
    found_runs = [found for found in json.loads(raw or "[]")
                  if found.get("headSha") == head and found.get("displayTitle") in CI_GATE_TITLES]
    # A full run that failed on this commit saw something a release run cannot; the newest finished one decides.
    for found in found_runs:
        if found["displayTitle"] == CI_FULL_TITLE and found.get("status") == "completed" \
                and found.get("conclusion") != "cancelled":
            if found.get("conclusion") != "success":
                raise ReleaseError(f"a full CI run of {head[:12]} failed: {found.get('url')}; no push attempted")
            break
    for found in found_runs:
        if found.get("status") != "completed" or found.get("conclusion") == "success":
            return found
    return None


def latest_daily_run(gh_bin: str, gh_repo: str, *, repo: Path, timeout: float) -> dict | None:
    """Report the newest scheduled full run. A release does not run the long suites, so its result matters here.

    Advisory only: a read that fails says nothing and blocks nothing.
    """
    try:
        raw = run([gh_bin, "run", "list", "--repo", gh_repo, "--workflow", CI_WORKFLOW, "--event", "schedule",
                   "--limit", "1", "--json", "headSha,status,conclusion,createdAt,url"], cwd=repo, timeout=timeout)
        latest = (json.loads(raw or "[]") or [None])[0]
    except (ReleaseError, OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if latest:
        print(f"release CI: latest daily full run {latest.get('conclusion') or latest.get('status')} "
              f"({latest.get('createdAt')}, {str(latest.get('headSha'))[:12]}): {latest.get('url')}",
              file=sys.stderr, flush=True)
    return latest


def wait_for_green_ci(repo: Path, url: str, gh_repo: str, head: str, args: argparse.Namespace) -> dict:
    """Return the passing release or full run of `head`, dispatching one on a candidate branch when none exists."""
    gh_bin = resolve_gh_bin()
    if not gh_bin:
        raise ReleaseError("gh CLI binary not found on PATH; cannot wait for CI")
    daily = latest_daily_run(gh_bin, gh_repo, repo=repo, timeout=args.gh_timeout)
    branch = CANDIDATE_PREFIX + head[:12]
    deadline = time.monotonic() + args.ci_timeout
    found = find_gate_run(gh_bin, gh_repo, head, repo=repo, timeout=args.gh_timeout)
    owned = False
    if found is None:
        ref = f"refs/heads/{branch}"
        receipt = git(repo, "-c", "push.followTags=false", "push", "--porcelain",
                      f"--force-with-lease={ref}:", url, f"{head}:{ref}")
        # A successful up-to-date push does not establish ownership.
        owned = any(line.startswith("*\t") and line.split("\t")[1].endswith(":" + ref)
                    for line in receipt.splitlines())
        if not owned:
            raise ReleaseError("candidate already exists or creation unconfirmed; inspect existing CI before dispatch")
        run([gh_bin, "workflow", "run", CI_WORKFLOW, "--repo", gh_repo, "--ref", branch, "-f", "tier=release"],
            cwd=repo, timeout=args.gh_timeout)
        appear_by = time.monotonic() + CI_APPEAR_SECONDS
        while found is None:
            found = find_gate_run(gh_bin, gh_repo, head, repo=repo, timeout=args.gh_timeout)
            if found is None:
                if time.monotonic() > appear_by:
                    raise ReleaseError(f"no release CI run appeared for {head[:12]} on {branch}; no push attempted")
                time.sleep(args.ci_poll)
    run_id, run_url = str(found["databaseId"]), found.get("url", "")
    print(f"release CI: run {run_url or run_id} for {head[:12]}", file=sys.stderr, flush=True)
    failed_reads = 0
    while True:
        # A moved target means a re-cut whatever CI says, so do not sit out the run.
        try:
            moved_to = git(repo, "ls-remote", url, f"refs/heads/{args.branch}").split("\t")[0]
            state = json.loads(run([gh_bin, "run", "view", run_id, "--repo", gh_repo, "--json",
                                    "status,conclusion,headSha,jobs"], cwd=repo, timeout=args.gh_timeout))
        except (ReleaseError, OSError, ValueError, subprocess.TimeoutExpired):
            failed_reads += 1
            if failed_reads >= CI_READ_ATTEMPTS or time.monotonic() > deadline:
                raise
            time.sleep(args.ci_poll)
            continue
        failed_reads = 0
        if moved_to != args.expected_base:
            raise ReleaseError(f"remote {args.branch} moved while CI ran; no push attempted: {run_url or run_id}")
        if state.get("headSha") != head:
            raise ReleaseError(f"CI run {run_id} is not for the candidate commit; no push attempted")
        # Stop at the first red job rather than at the end of the matrix.
        red = sorted(job.get("name", "?") for job in state.get("jobs") or []
                     if job.get("status") == "completed" and job.get("conclusion") not in ("success", "skipped"))
        done = state.get("status") == "completed"
        if red or (done and state.get("conclusion") != "success"):
            what = ", ".join(red) or state.get("conclusion")
            raise ReleaseError(f"release CI is red ({what}): {run_url or run_id}; no push attempted")
        if done:
            break
        if time.monotonic() > deadline:
            raise ReleaseError(f"release CI did not finish in {args.ci_timeout:g}s: {run_url or run_id}; "
                               "no push attempted, and a rerun resumes the wait")
        time.sleep(args.ci_poll)
    return {"run_id": found["databaseId"], "url": run_url, "conclusion": "success", "candidate_branch": branch,
            "candidate_created": owned, "daily_full_run": daily}


def drop_candidate_branch(repo: Path, url: str, branch: str, head: str) -> None:
    """Best effort: a leftover candidate branch never blocks or fails a publication."""
    try:
        ref = f"refs/heads/{branch}"
        done = subprocess.run(["git", "-c", "push.followTags=false", "push", f"--force-with-lease={ref}:{head}",
                               url, f":{ref}"], cwd=repo, capture_output=True,
                              text=True, timeout=120, check=False)
        failed = done.returncode != 0 and "remote ref does not exist" not in done.stderr
    except (OSError, subprocess.TimeoutExpired):
        failed = True
    if failed:
        print(f"release CI: could not delete {branch}", file=sys.stderr, flush=True)


def publish(args):
    forbidden = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                 "GIT_NAMESPACE", "GIT_SHALLOW_FILE", "GIT_REPLACE_REF_BASE"}
    overrides = sorted(key for key in os.environ if key in forbidden or key.startswith("GIT_CONFIG"))
    if overrides:
        raise ReleaseError("remove Git context overrides: " + ", ".join(overrides))
    repo = Path(args.repo).resolve(strict=True)
    if Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo:
        raise ReleaseError("--repo must name the repository worktree root")
    for name in ("expected_head", "expected_tree", "expected_base"):
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", getattr(args, name)):
            raise ReleaseError(f"--{name.replace('_', '-')} must be a full object ID")
    git(repo, "check-ref-format", f"refs/heads/{args.branch}")
    checks = []
    for raw in args.check:
        check = json.loads(raw)
        if not isinstance(check, list) or not check or any(not isinstance(v, str) or not v for v in check):
            raise ReleaseError("each --check must be a nonempty JSON argv array of nonempty strings")
        checks.append(check)

    if args.refresh_hosts and not (repo / "scripts" / "release-refresh.py").is_file():
        raise ReleaseError(f"missing {repo / 'scripts' / 'release-refresh.py'} for --refresh-hosts")

    local_identity(repo, args.expected_head, args.expected_tree)
    url = remote_identity(repo, args.remote, args.branch, args.expected_base)
    git(repo, "merge-base", "--is-ancestor", args.expected_base, args.expected_head)

    gh_repo = infer_github_repo(url, args.github_repo)
    releases = find_releases_in_range(repo, args.expected_base, args.expected_head)
    should_publish_gh = False
    if args.github_release == "require":
        if not releases:
            raise ReleaseError("no Skill-Craft-Release commit in range for --github-release require")
        if not gh_repo:
            raise ReleaseError("could not infer GitHub owner/repo from push URL; pass --github-repo")
        should_publish_gh = True
    elif args.github_release == "auto":
        should_publish_gh = bool(releases and gh_repo)

    has_workflow = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "-e", f"{args.expected_head}:.github/workflows/{CI_WORKFLOW}"],
        capture_output=True).returncode == 0
    gate_on_ci = False
    if args.ci == "require":
        if not gh_repo or not has_workflow:
            raise ReleaseError(f"--ci require needs a GitHub repository and .github/workflows/{CI_WORKFLOW}")
        gate_on_ci = True
    elif args.ci == "auto":
        gate_on_ci = bool(releases and gh_repo and has_workflow)
    if args.recover_upload:
        inferred = infer_github_repo(url, None)
        if (not should_publish_gh or len(releases) != 1 or releases[0]["commit"] != args.expected_head
                or (inferred and inferred.lower() != gh_repo.lower())):
            raise ReleaseError("--recover-upload requires one release at HEAD and a matching GitHub target")
    if gate_on_ci and any(release["commit"] != args.expected_head for release in releases):
        raise ReleaseError("an earlier release commit in the range never had its own CI run; drop it and cut one "
                           "release at --expected-head")

    tmp_ctx = tempfile.TemporaryDirectory(prefix="release-push-assets-") if should_publish_gh else None
    phase = None
    uploaded = []
    try:
        gh_plans = (
            prepare_github_releases(repo, releases, gh_repo, Path(tmp_ctx.name))
            if should_publish_gh
            else []
        )

        for number, check in enumerate(checks, 1):
            print(f"release check {number}/{len(checks)}: {json.dumps(check)}", file=sys.stderr, flush=True)
            result = subprocess.run(check, cwd=repo, timeout=args.check_timeout, stdout=sys.stderr)
            if result.returncode:
                raise ReleaseError(f"release check {number} failed ({result.returncode}); no push attempted")
            local_identity(repo, args.expected_head, args.expected_tree)
        ci = None
        if gate_on_ci:
            # Refuse a stale base before spending a CI run on it.
            remote_identity(repo, args.remote, args.branch, args.expected_base)
            ci = wait_for_green_ci(repo, url, gh_repo, args.expected_head, args)
        if remote_identity(repo, args.remote, args.branch, args.expected_base) != url:
            raise ReleaseError("release push URL changed during checks")
        local_identity(repo, args.expected_head, args.expected_tree)
        receipt_line = git(
            repo, "-c", "push.followTags=false", "push", "--porcelain", url,
            f"{args.expected_head}:refs/heads/{args.branch}",
        )
        phase = "github_release_upload"
        out = {
            "status": "pushed",
            "head": args.expected_head,
            "tree": args.expected_tree,
            "previous_remote_head": args.expected_base,
            "branch": args.branch,
            "checks_passed": len(checks),
            "push_receipt": receipt_line,
        }
        if ci:
            out["ci"] = ci
        if should_publish_gh:
            def check_target():
                if remote_identity(repo, args.remote, args.branch, args.expected_head) != url:
                    raise ReleaseError("remote changed during upload recovery")

            for plan in gh_plans:
                try:
                    uploaded.append(upload_github_release(
                        plan, timeout=args.gh_timeout, recovery_guard=check_target if args.recover_upload else None,
                    ))
                except ReleaseUploadError as exc:
                    raise PostPushError(args, phase, uploaded, upload_failure=exc.safe_receipt()) from None
            out["github_releases"] = uploaded
            if len(uploaded) == 1:
                out["github_release"] = uploaded[0]
        if args.refresh_hosts:
            phase = "host_refresh"
            out["host_refresh"] = run_host_refresh(repo, args)
        # Last, so nothing that is only tidying can come between the push and the publication.
        if ci and ci["candidate_created"]:
            phase = "candidate_branch_cleanup"
            drop_candidate_branch(repo, url, ci["candidate_branch"], args.expected_head)
        return out
    except PostPushError:
        raise
    except RELEASE_FAILURES as exc:
        if phase is None:
            raise
        raise PostPushError(args, phase, uploaded, refresh_failed=isinstance(exc, HostRefreshFailed)) from None
    finally:
        if tmp_ctx is not None:
            # A cleanup failure must not replace the original failure.
            primary_failure = sys.exc_info()[0] is not None
            try:
                tmp_ctx.cleanup()
            except RELEASE_FAILURES:
                if not primary_failure:
                    if phase is None:
                        raise
                    raise PostPushError(args, "asset_cleanup", uploaded) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--expected-tree", required=True)
    parser.add_argument("--expected-base", required=True)
    parser.add_argument("--check", action="append", required=True, help="JSON argv array; repeat for multiple checks")
    parser.add_argument("--check-timeout", type=float, default=1800)
    parser.add_argument(
        "--github-release",
        choices=("auto", "require", "never"),
        default="auto",
        help="GitHub Release publication mode for Skill-Craft-Release commits (default: auto)",
    )
    parser.add_argument(
        "--ci",
        choices=("auto", "require", "never"),
        default="auto",
        help="wait for a green release CI run of the candidate before pushing (default: auto, for releases on GitHub)",
    )
    parser.add_argument("--ci-timeout", type=float, default=3600, help="seconds to wait for CI (default: 3600)")
    parser.add_argument("--ci-poll", type=float, default=30, help="seconds between CI status reads (default: 30)")
    parser.add_argument("--github-repo", default=None, help="explicit GitHub owner/repo (default: inferred from remote)")
    parser.add_argument("--gh-timeout", type=float, default=300, help="per-command timeout in seconds for gh (default: 300)")
    parser.add_argument("--recover-upload", action="store_true",
                        help="reconcile one transient release asset upload failure before blocking")
    parser.add_argument(
        "--refresh-hosts",
        action="store_true",
        help="run scripts/release-refresh.py after push and GitHub Release upload",
    )
    parser.add_argument("--refresh-repo", default=None, help="checkout path passed to scripts/release-refresh.py")
    parser.add_argument("--refresh-host", action="append", default=[], help="forwarded --host filter for release-refresh.py")
    parser.add_argument("--allow-live", action="store_true", help="forward --allow-live to release-refresh.py")
    parser.add_argument("--refresh-timeout", type=float, default=300, help="per-command timeout for release-refresh.py")
    args = parser.parse_args()
    try:
        if args.check_timeout <= 0:
            raise ReleaseError("--check-timeout must be positive")
        if args.gh_timeout <= 0 or args.refresh_timeout <= 0:
            raise ReleaseError("--gh-timeout and --refresh-timeout must be positive")
        if args.ci_timeout <= 0 or args.ci_poll < 0:
            raise ReleaseError("--ci-timeout must be positive and --ci-poll must not be negative")
        print(json.dumps(publish(args), sort_keys=True))
        return 0
    except PostPushError as exc:
        if exc.upload_failure:
            print(json.dumps({"release_upload_diagnostic": exc.upload_failure}, sort_keys=True), file=sys.stderr)
        print(json.dumps(exc.receipt, sort_keys=True), file=sys.stderr)
        return 1
    except RELEASE_FAILURES as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
