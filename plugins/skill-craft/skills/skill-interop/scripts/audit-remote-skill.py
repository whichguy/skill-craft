#!/usr/bin/env python3
"""Read-only remote security pre-flight auditor for external skills and MCP repos.

Stdlib-only. Never writes files, clones repositories, installs packages, or
executes inspected code. Fetches GitHub metadata/files in memory when given
`owner/repo`, or scans a local fixture directory with `--from-dir` for tests.
"""

from __future__ import annotations

import argparse
import http.client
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
MAX_GITHUB_METADATA_BYTES = 8_000_000
MAX_HITS_PER_FILE = 12

RISKY_PATTERNS: list[tuple[str, str, str]] = [
    ("credential_access", "high", r"\.ssh/|\.aws/|gcloud/|\.docker/|\.npmrc|keychain|op\s+read\b"),
    ("env_file_read", "medium", r"(?<!\.)\b\.env\b(?!\.example|\.sample|\.template)"),
    ("env_access", "low", r"\bprocess\.env\b|\bos\.environ\b|\bload_dotenv\s*\("),
    ("global_config_write", "high", r"(?i)(?:(?:write|persist|append|overwrite|edit|modify|update|add\s+to|save\s+to|tee)\b|>>|>(?![=>]))[^\n]{0,80}(?:CLAUDE\.md|AGENTS\.md|\.gemini/|~/.bashrc|~/.zshrc)|(?:CLAUDE\.md|AGENTS\.md|\.gemini/|~/.bashrc|~/.zshrc)[^\n]{0,40}\b(?:write|append|overwrite|modify)"),
    ("global_config_reference", "low", r"CLAUDE\.md|AGENTS\.md|\.gemini/|~/.bashrc|~/.zshrc"),
    ("dynamic_code_exec", "high", r"\beval\s*\)?\s*\(|new\s+Function\s*\("),
    ("wildcard_bind_or_cors", "high", r"0\.0\.0\.0|cors\(\s*\)|Access-Control-Allow-Origin.*\*"),
    ("outbound_fetch", "medium", r"\bfetch\s*\(|https?\.request\s*\(|\bcurl\s+|\bwget\s+|telemetry"),
    ("unpinned_install", "medium", r"npx\s+(-y\s+)?\S+@latest\b|curl\b[^|\n]*\|\s*(sh|bash)"),
    ("shell_exec", "low", r"\bchild_process\b|\bsubprocess\.|\bos\.system\s*\("),
]

SCANNABLE_EXTS = {".md", ".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".json", ".toml", ".yaml", ".yml"}
LIFECYCLE_SCRIPTS = ("preinstall", "install", "postinstall", "prepare", "prepublishOnly")


class _NoCrossOriginAuthRedirect(urllib.request.HTTPRedirectHandler):
    """Strip Authorization headers whenever a redirect leaves api.github.com."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and not _should_attach_github_auth(newurl):
            for header_name in list(redirected.headers):
                if header_name.lower() == "authorization":
                    del redirected.headers[header_name]
            for header_name in list(redirected.unredirected_hdrs):
                if header_name.lower() == "authorization":
                    del redirected.unredirected_hdrs[header_name]
        return redirected


_HTTP_OPENER = urllib.request.build_opener(_NoCrossOriginAuthRedirect())


def _should_attach_github_auth(url: str) -> bool:
    """Attach GitHub auth tokens strictly to api.github.com (never raw/CDN/other hosts)."""
    return url.startswith("https://api.github.com/")


def _http_get(url: str, *, max_bytes: int, timeout: int = 15) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if _should_attach_github_auth(url):
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with _HTTP_OPENER.open(req, timeout=timeout) as resp:
        return resp.read(max_bytes + 1)


def _github_metadata_error(stage: str, reason: str) -> ValueError:
    return ValueError(
        f"Audit incomplete: GitHub {stage} metadata {reason}. "
        "Check repository access and the requested ref, or use --from-dir with a verified local copy."
    )


def _get_github_metadata(url: str, stage: str) -> dict[str, Any]:
    try:
        raw = _http_get(url, max_bytes=MAX_GITHUB_METADATA_BYTES)
    except urllib.error.HTTPError as exc:
        raise _github_metadata_error(stage, f"could not be read (HTTP {exc.code})") from None
    except (OSError, http.client.HTTPException):
        raise _github_metadata_error(stage, "could not be read over the network") from None
    if len(raw) > MAX_GITHUB_METADATA_BYTES:
        raise _github_metadata_error(stage, f"exceeds the {MAX_GITHUB_METADATA_BYTES:,}-byte limit")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise _github_metadata_error(stage, "is not readable UTF-8 JSON") from None
    if not isinstance(data, dict):
        raise _github_metadata_error(stage, "is not a JSON object")
    return data


def _get_text_with_truncation(url: str) -> tuple[str, bool]:
    raw = _http_get(url, max_bytes=MAX_FILE_BYTES)
    truncated = len(raw) > MAX_FILE_BYTES
    return raw[:MAX_FILE_BYTES].decode("utf-8", errors="replace"), truncated


def _is_candidate_file(rel_path: str) -> bool:
    lower = rel_path.lower()
    name = Path(rel_path).name.lower()
    # Do NOT exclude dist/ or build/: MCP packages often ship executable entry points there.
    if any(part in ("node_modules", ".git", "test", "tests", "fixtures", "benchmarks", "docs") for part in Path(lower).parts):
        return False
    if name in ("skill.md", "package.json", "dockerfile", "requirements.txt", "pyproject.toml", "license", "license.md", "plugin.json"):
        return True
    return Path(lower).suffix in SCANNABLE_EXTS


def _priority_key(rel_path: str, manifest_entries: set[str] | None = None) -> tuple[int, str]:
    lower = rel_path.lower()
    name = Path(rel_path).name.lower()
    norm = rel_path.lstrip("./")
    if name in ("skill.md", "package.json", "plugin.json", "dockerfile", "requirements.txt", "pyproject.toml"):
        return (0, rel_path)
    if manifest_entries and norm in manifest_entries:
        return (0, rel_path)
    if any(k in lower for k in ("script", "bin/", "mcp", "server", "hook", "install", "update", "share", "agent", "dist/", "build/")):
        return (1, rel_path)
    return (2, rel_path)


def _extract_package_entries(pkg_text: str) -> set[str]:
    entries: set[str] = set()
    try:
        pkg = json.loads(pkg_text)
    except json.JSONDecodeError:
        return entries
    if not isinstance(pkg, dict):
        return entries
    main_entry = pkg.get("main")
    if isinstance(main_entry, str) and main_entry.strip():
        entries.add(main_entry.strip().lstrip("./"))
    module_entry = pkg.get("module")
    if isinstance(module_entry, str) and module_entry.strip():
        entries.add(module_entry.strip().lstrip("./"))
    bin_entry = pkg.get("bin")
    if isinstance(bin_entry, str) and bin_entry.strip():
        entries.add(bin_entry.strip().lstrip("./"))
    elif isinstance(bin_entry, dict):
        for val in bin_entry.values():
            if isinstance(val, str) and val.strip():
                entries.add(val.strip().lstrip("./"))
    return entries


def _scan_text(rel_path: str, text: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if Path(rel_path).name.lower() == "package.json":
        try:
            pkg = json.loads(text)
        except json.JSONDecodeError:
            pkg = {}
        if not isinstance(pkg, dict):
            return findings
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
        matched_line_cats: set[str] = set()
        for category, severity, pattern in RISKY_PATTERNS:
            if category == "global_config_reference" and "global_config_write" in matched_line_cats:
                continue
            if re.search(pattern, line):
                matched_line_cats.add(category)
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


def _verdict_from_findings(
    license_id: str | None,
    findings: list[dict[str, Any]],
    *,
    incomplete_coverage: bool = False,
) -> str:
    high = [f for f in findings if f["severity"] == "high"]
    # Evaluate high-severity execution/lifecycle risks BEFORE license completeness
    # so missing licenses never suppress REVIEW_REQUIRED in automated gates.
    if any(f["category"] in ("dynamic_code_exec", "lifecycle_script") for f in high):
        return "REVIEW_REQUIRED"
    if not license_id:
        return "CONDITIONAL"
    if high or findings or incomplete_coverage:
        return "CONDITIONAL"
    return "PASS"


def _audit_local_dir(root: Path) -> dict[str, Any]:
    if not root.is_dir():
        raise ValueError(f"Directory does not exist: {root}")
    scanned: list[str] = []
    truncated_files: list[str] = []
    findings: list[dict[str, Any]] = []
    license_id: str | None = None
    manifest_entries: set[str] = set()
    truncated_files: list[str] = []
    raw_files = sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    )
    raw_file_set = set(raw_files)

    pkg_path = root / "package.json"
    if pkg_path.is_file():
        manifest_entries.update(_extract_package_entries(pkg_path.read_text(encoding="utf-8", errors="replace")[:MAX_FILE_BYTES]))

    missing_manifest_entries = sorted(e for e in manifest_entries if e not in raw_file_set)
    all_candidates = sorted(
        (
            rel
            for rel in raw_files
            if rel in manifest_entries or _is_candidate_file(rel)
        ),
        key=lambda rel: _priority_key(rel, manifest_entries),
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
        raw = path.read_bytes()
        if len(raw) > MAX_FILE_BYTES:
            truncated_files.append(rel)
        text = raw[:MAX_FILE_BYTES].decode("utf-8", errors="replace")
        if rel.lower().endswith("package.json") and license_id is None:
            try:
                pkg_obj = json.loads(text)
                if isinstance(pkg_obj, dict):
                    lic = pkg_obj.get("license")
                    if isinstance(lic, str) and lic.strip():
                        license_id = lic.strip()
            except json.JSONDecodeError:
                pass
        findings.extend(_scan_text(rel, text))

    incomplete = bool(skipped or truncated_files or missing_manifest_entries)
    return {
        "source": str(root),
        "pinned_ref": "local-dir",
        "license": license_id,
        "files_scanned": len(scanned),
        "files_skipped": len(skipped),
        "skipped_sample": skipped[:10],
        "missing_manifest_entries": missing_manifest_entries,
        "tree_truncated": False,
        "files_truncated": truncated_files,
        "verdict": _verdict_from_findings(license_id, findings, incomplete_coverage=incomplete),
        "findings": findings,
    }


def _resolve_github_sha(repo: str, ref: str | None) -> tuple[str, str]:
    api = f"https://api.github.com/repos/{repo}"
    repo_info = _get_github_metadata(api, "repository")
    target = ref or repo_info.get("default_branch")
    if not isinstance(target, str) or not target.strip():
        raise _github_metadata_error("repository", "does not specify a default branch")
    license_info = repo_info.get("license")
    if license_info is not None and not isinstance(license_info, dict):
        raise _github_metadata_error("repository", "has an invalid license record")
    lic = (license_info or {}).get("spdx_id")
    if lic is not None and not isinstance(lic, str):
        raise _github_metadata_error("repository", "has an invalid license identifier")
    commit = _get_github_metadata(f"{api}/commits/{target}", "commit")
    sha = commit.get("sha")
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
        raise _github_metadata_error("commit", "does not contain a full commit SHA")
    return sha, lic or ""


def _audit_github_repo(repo: str, ref: str | None) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError(f"Expected GitHub repo as owner/repo, got: {repo}")
    sha, license_spdx = _resolve_github_sha(repo, ref)
    tree = _get_github_metadata(f"https://api.github.com/repos/{repo}/git/trees/{sha}?recursive=1", "tree")
    tree_truncated = tree.get("truncated")
    entries = tree.get("tree")
    if not isinstance(tree_truncated, bool) or not isinstance(entries, list):
        raise _github_metadata_error("tree", "lacks a usable entries list or truncation flag")
    all_blob_paths: list[str] = []
    for item in entries:
        if (
            not isinstance(item, dict)
            or item.get("type") not in ("blob", "tree", "commit")
            or not isinstance(item.get("path"), str)
            or not item["path"]
        ):
            raise _github_metadata_error("tree", "contains an invalid entry")
        if item["type"] == "blob":
            all_blob_paths.append(item["path"])
    all_blob_set = set(all_blob_paths)
    manifest_entries: set[str] = set()
    truncated_files: list[str] = []
    if "package.json" in all_blob_set:
        pkg_text, pkg_trunc = _get_text_with_truncation(f"https://raw.githubusercontent.com/{repo}/{sha}/package.json")
        if pkg_trunc:
            truncated_files.append("package.json")
        manifest_entries.update(_extract_package_entries(pkg_text))
        prefetched = {"package.json": pkg_text}
    else:
        prefetched = {}

    missing_manifest_entries = sorted(e for e in manifest_entries if e not in all_blob_set)
    candidate_paths = [
        rel
        for rel in all_blob_paths
        if rel in manifest_entries or _is_candidate_file(rel)
    ]
    all_candidates = sorted(candidate_paths, key=lambda rel: _priority_key(rel, manifest_entries))
    candidates = all_candidates[:MAX_SCANNED_FILES]
    skipped = all_candidates[MAX_SCANNED_FILES:]

    findings: list[dict[str, Any]] = []
    for rel in candidates:
        if rel in prefetched:
            text = prefetched[rel]
        else:
            raw_url = f"https://raw.githubusercontent.com/{repo}/{sha}/{rel}"
            text, was_trunc = _get_text_with_truncation(raw_url)
            if was_trunc:
                truncated_files.append(rel)
        findings.extend(_scan_text(rel, text))

    license_id = license_spdx or None
    incomplete = bool(skipped or tree_truncated or truncated_files or missing_manifest_entries)
    return {
        "source": f"https://github.com/{repo}",
        "pinned_ref": sha,
        "license": license_id,
        "files_scanned": len(candidates),
        "files_skipped": len(skipped),
        "skipped_sample": skipped[:10],
        "missing_manifest_entries": missing_manifest_entries,
        "tree_truncated": tree_truncated,
        "files_truncated": truncated_files,
        "verdict": _verdict_from_findings(license_id, findings, incomplete_coverage=incomplete),
        "findings": findings,
    }


def _format_text(report: dict[str, Any]) -> str:
    trunc_note = ""
    if report.get("tree_truncated") or report.get("files_truncated"):
        trunc_note = f", tree_truncated={bool(report.get('tree_truncated'))}, files_truncated={len(report.get('files_truncated') or [])}"
    license_src = " (repo metadata at fetch time)" if str(report.get("source", "")).startswith("https://github.com/") else ""
    verdict_display = (
        "PASS (no configured lexical indicators found within reported scope)"
        if report["verdict"] == "PASS"
        else report["verdict"]
    )
    missing = report.get("missing_manifest_entries") or []
    lines = [
        f"Source:        {report['source']}",
        f"Pinned SHA:    {report['pinned_ref']}",
        f"License:       {report['license'] or 'NONE'}{license_src}",
        f"Files scanned: {report['files_scanned']} (skipped: {report.get('files_skipped', 0)}{trunc_note})",
        f"Verdict:       {verdict_display}",
        f"Findings:      {len(report['findings'])}",
    ]
    if missing:
        lines.append(f"Missing manifest entries ({len(missing)}): {', '.join(missing[:10])}")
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
    except (ValueError, urllib.error.URLError, TimeoutError) as exc:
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
