#!/usr/bin/env python3
"""Read-only remote security pre-flight auditor for external skills and MCP repos.

Stdlib-only. Never writes files, clones repositories, installs packages, or
executes inspected code. Fetches GitHub metadata/files in memory when given
`owner/repo`, or scans a local fixture directory with `--from-dir` for tests.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USER_AGENT = "skill-interop-remote-audit/1.0"
MAX_SCANNED_FILES = 60
MAX_FILE_BYTES = 250_000
MAX_HITS_PER_FILE = 12

RISKY_PATTERNS: list[tuple[str, str, str]] = [
    ("credential_access", "high", r"\.ssh/|\.aws/|gcloud/|\.docker/|\.npmrc|keychain|op\s+read\b"),
    ("env_file_read", "medium", r"(?<!\.)\b\.env\b(?!\.example|\.sample|\.template)"),
    ("env_access", "low", r"\bprocess\.env\b|\bos\.environ\b|\bload_dotenv\s*\("),
    ("global_config_write", "high", r"CLAUDE\.md|AGENTS\.md|\.gemini/|~/.bashrc|~/.zshrc"),
    ("dynamic_code_exec", "high", r"\beval\s*\)?\s*\(|new\s+Function\s*\("),
    ("wildcard_bind_or_cors", "high", r"0\.0\.0\.0|cors\(\s*\)|Access-Control-Allow-Origin.*\*"),
    ("outbound_fetch", "medium", r"\bfetch\s*\(|https?\.request\s*\(|\bcurl\s+|\bwget\s+|telemetry"),
    ("unpinned_install", "medium", r"npx\s+(-y\s+)?\S+@latest\b|curl\b[^|\n]*\|\s*(sh|bash)"),
    ("shell_exec", "low", r"\bchild_process\b|\bsubprocess\.|\bos\.system\s*\("),
]

SCANNABLE_EXTS = {".md", ".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".json", ".toml", ".yaml", ".yml"}
LIFECYCLE_SCRIPTS = ("preinstall", "install", "postinstall", "prepare", "prepublishOnly")


def _should_attach_github_auth(url: str) -> bool:
    """Attach GitHub auth tokens strictly to api.github.com (never raw/CDN/other hosts)."""
    return url.startswith("https://api.github.com/")


def _http_get(url: str, timeout: int = 15) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if _should_attach_github_auth(url):
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(MAX_FILE_BYTES + 1)


def _get_json(url: str) -> Any:
    return json.loads(_http_get(url).decode("utf-8", errors="replace"))


def _get_text(url: str) -> str:
    raw = _http_get(url)
    return raw[:MAX_FILE_BYTES].decode("utf-8", errors="replace")


def _is_candidate_file(rel_path: str) -> bool:
    lower = rel_path.lower()
    name = Path(rel_path).name.lower()
    if any(part in ("node_modules", ".git", "test", "tests", "fixtures", "benchmarks", "docs", "dist", "build") for part in Path(lower).parts):
        return False
    if name in ("skill.md", "package.json", "dockerfile", "requirements.txt", "pyproject.toml", "license", "license.md", "plugin.json"):
        return True
    return Path(lower).suffix in SCANNABLE_EXTS


def _priority_key(rel_path: str) -> tuple[int, str]:
    lower = rel_path.lower()
    name = Path(rel_path).name.lower()
    if name in ("skill.md", "package.json", "plugin.json", "dockerfile", "requirements.txt", "pyproject.toml"):
        return (0, rel_path)
    if any(k in lower for k in ("script", "bin/", "mcp", "server", "hook", "install", "update", "share", "agent")):
        return (1, rel_path)
    return (2, rel_path)


def _scan_text(rel_path: str, text: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if Path(rel_path).name.lower() == "package.json":
        try:
            pkg = json.loads(text)
        except json.JSONDecodeError:
            pkg = {}
        scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
        for key in LIFECYCLE_SCRIPTS:
            if key in scripts and key != "prepublishOnly":
                findings.append({
                    "file": rel_path,
                    "line": 1,
                    "category": "lifecycle_script",
                    "severity": "high" if key in ("preinstall", "postinstall", "install") else "medium",
                    "snippet": f"{key}: {str(scripts[key])[:140]}",
                })
        lic = pkg.get("license")
        if isinstance(lic, str) and "AGPL" in lic.upper():
            findings.append({
                "file": rel_path,
                "line": 1,
                "category": "copyleft_license",
                "severity": "medium",
                "snippet": f"license: {lic}",
            })
        return findings

    file_hits = 0
    for idx, line in enumerate(text.splitlines(), 1):
        for category, severity, pattern in RISKY_PATTERNS:
            if re.search(pattern, line):
                findings.append({
                    "file": rel_path,
                    "line": idx,
                    "category": category,
                    "severity": severity,
                    "snippet": line.strip()[:140],
                })
                file_hits += 1
                if file_hits >= MAX_HITS_PER_FILE:
                    break
        if file_hits >= MAX_HITS_PER_FILE:
            break
    return findings


def _verdict_from_findings(license_id: str | None, findings: list[dict[str, Any]]) -> str:
    high = [f for f in findings if f["severity"] == "high"]
    if not license_id:
        return "CONDITIONAL"
    if any(f["category"] in ("dynamic_code_exec", "lifecycle_script") for f in high):
        return "REVIEW_REQUIRED"
    if high:
        return "CONDITIONAL"
    if findings:
        return "CONDITIONAL"
    return "PASS"


def _audit_local_dir(root: Path) -> dict[str, Any]:
    if not root.is_dir():
        raise ValueError(f"Directory does not exist: {root}")
    scanned: list[str] = []
    findings: list[dict[str, Any]] = []
    license_id: str | None = None

    all_candidates = sorted(
        (
            path.relative_to(root).as_posix()
            for path in root.rglob("*")
            if path.is_file() and _is_candidate_file(path.relative_to(root).as_posix())
        ),
        key=_priority_key,
    )
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.relative_to(root).as_posix().lower() in ("license", "license.md"):
            head = path.read_text(encoding="utf-8", errors="replace").splitlines()
            license_id = head[0].strip()[:80] if head else "UNKNOWN"
            break

    to_scan = all_candidates[:MAX_SCANNED_FILES]
    skipped = all_candidates[MAX_SCANNED_FILES:]
    for rel in to_scan:
        path = root / rel
        scanned.append(rel)
        text = path.read_text(encoding="utf-8", errors="replace")[:MAX_FILE_BYTES]
        if rel.lower().endswith("package.json") and license_id is None:
            try:
                lic = json.loads(text).get("license")
                if isinstance(lic, str) and lic.strip():
                    license_id = lic.strip()
            except json.JSONDecodeError:
                pass
        findings.extend(_scan_text(rel, text))

    return {
        "source": str(root),
        "pinned_ref": "local-dir",
        "license": license_id,
        "files_scanned": len(scanned),
        "files_skipped": len(skipped),
        "skipped_sample": skipped[:10],
        "verdict": _verdict_from_findings(license_id, findings),
        "findings": findings,
    }


def _resolve_github_sha(repo: str, ref: str | None) -> tuple[str, str]:
    repo_info = _get_json(f"https://api.github.com/repos/{repo}")
    target = ref or repo_info["default_branch"]
    commit = _get_json(f"https://api.github.com/repos/{repo}/commits/{target}")
    lic = (repo_info.get("license") or {}).get("spdx_id")
    return commit["sha"], lic or ""


def _audit_github_repo(repo: str, ref: str | None) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError(f"Expected GitHub repo as owner/repo, got: {repo}")
    sha, license_spdx = _resolve_github_sha(repo, ref)
    tree = _get_json(f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1")
    all_candidates = sorted(
        (
            item["path"]
            for item in tree.get("tree", [])
            if item.get("type") == "blob" and _is_candidate_file(item["path"])
        ),
        key=_priority_key,
    )
    candidates = all_candidates[:MAX_SCANNED_FILES]
    skipped = all_candidates[MAX_SCANNED_FILES:]

    findings: list[dict[str, Any]] = []
    for rel in candidates:
        raw_url = f"https://raw.githubusercontent.com/{repo}/{sha}/{rel}"
        text = _get_text(raw_url)
        findings.extend(_scan_text(rel, text))

    license_id = license_spdx or None
    return {
        "source": f"https://github.com/{repo}",
        "pinned_ref": sha,
        "license": license_id,
        "files_scanned": len(candidates),
        "files_skipped": len(skipped),
        "skipped_sample": skipped[:10],
        "verdict": _verdict_from_findings(license_id, findings),
        "findings": findings,
    }


def _format_text(report: dict[str, Any]) -> str:
    lines = [
        f"Source:        {report['source']}",
        f"Pinned SHA:    {report['pinned_ref']}",
        f"License:       {report['license'] or 'NONE'}",
        f"Files scanned: {report['files_scanned']} (skipped: {report.get('files_skipped', 0)})",
        f"Verdict:       {report['verdict']}",
        f"Findings:      {len(report['findings'])}",
    ]
    for f in report["findings"]:
        lines.append(
            f"  [{f['severity'].upper()}] {f['category']} — {f['file']}:{f['line']}: {f['snippet']}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only remote security pre-flight audit for agent skills and MCP repos."
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("repo", nargs="?", help="GitHub repository (owner/repo)")
    target.add_argument("--from-dir", type=Path, help="Scan a local directory (for offline/test runs)")
    parser.add_argument("--ref", help="GitHub branch, tag, or commit SHA to pin")
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    parser.add_argument(
        "--fail-on-review",
        action="store_true",
        help="Exit 2 when verdict is REVIEW_REQUIRED (for automated gates)",
    )
    args = parser.parse_args(argv)

    try:
        if args.from_dir is not None:
            report = _audit_local_dir(args.from_dir)
        else:
            report = _audit_github_repo(args.repo, args.ref)
    except (ValueError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(_format_text(report))
    if args.fail_on_review and report["verdict"] == "REVIEW_REQUIRED":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
