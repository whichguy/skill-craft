#!/usr/bin/env python3
"""Deterministic hourly pre-gate for refreshing adopted whichguy plugins in Antigravity.

Runs with zero LLM tokens on no-op hours: fetches commit-pinned
`.antigravity-plugin/marketplace.json`, refreshes ONLY adopted plugins on disk
(Option 1B) in safe order (`skill-craft`, `shiploop`, then remaining plugins
alphabetically) using SHA-256-verified, safely extracted release archives,
preserves intentional disablement, exempts resident MCP server processes
(`question_cards_mcp.py` and `diagram_annotator_mcp.py` inside `skill-craft`,
plus legacy `question-cards-ui`) from live-process blocking with UTC
`(pid, lstart)` `pending_reload` tracking, and invokes
`agentapi new-conversation` only when a plugin updates or an error occurs.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

sys.dont_write_bytecode = True

GEMINI_CONFIG_DIR = Path(os.environ.get("ANTIGRAVITY_CONFIG_DIR") or (Path.home() / ".gemini" / "config"))
SIDE_DIR = Path(os.environ.get("SKILL_REFRESH_SIDECAR_DIR") or (GEMINI_CONFIG_DIR / "sidecars" / "antigravity-skill-craft-refresh"))
LOCK_PATH = Path(os.environ.get("SKILL_REFRESH_LOCK_PATH") or (SIDE_DIR / ".refresh.lock"))
STATUS_PATH = Path(os.environ.get("SKILL_REFRESH_STATUS_PATH") or (SIDE_DIR / "last-status.json"))
HOOK_SCRIPT = Path(os.environ.get("SKILL_REFRESH_HOOK_SCRIPT") or (Path(__file__).resolve().parent / "antigravity-skill-refresh-hook.py"))
PLUGINS_DIR = Path(os.environ.get("SKILL_REFRESH_PLUGINS_DIR") or (GEMINI_CONFIG_DIR / "plugins"))
REPO_URL = "https://github.com/whichguy/skill-craft.git"
RAW_MANIFEST_TMPL = (
    "https://raw.githubusercontent.com/whichguy/skill-craft/{sha}/.antigravity-plugin/marketplace.json"
)
DOWNLOAD_PATH_PREFIX = "/whichguy/skill-craft/releases/download/"
MCP_RESIDENT_EXEMPT = frozenset({"question-cards-ui"})

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TZ_RE = re.compile(r"^[A-Za-z0-9._+-]+(?:/[A-Za-z0-9._+-]+)*$")
PS_BIN = shutil.which("ps") or "/bin/ps"
MAX_MANIFEST_BYTES = 1 * 1024 * 1024
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 5000
STREAM_CHUNK_BYTES = 64 * 1024
FETCH_RETRY_ATTEMPTS = 2
FETCH_RETRY_DELAY_S = 2.0


class TransientNetworkError(RuntimeError):
    """Retryable network/transport failure (timeouts, DNS/TLS/connection blips, HTTP 408/429/5xx)."""


def _is_transient_http_status(code: int) -> bool:
    return code in (408, 429) or 500 <= code < 600


PERMANENT_GIT_ERROR_MARKERS = (
    "certificate verify failed",
    "ssl certificate problem",
    "certificate has expired",
    "self-signed certificate",
    "authentication failed",
    "could not read username",
    "permission denied",
    "repository not found",
    "http 400",
    "http 401",
    "http 403",
    "http 404",
    "http 410",
    "the requested url returned error: 400",
    "the requested url returned error: 401",
    "the requested url returned error: 403",
    "the requested url returned error: 404",
    "the requested url returned error: 410",
)

TRANSIENT_GIT_ERROR_MARKERS = (
    "timed out",
    "timeout",
    "could not resolve host",
    "temporary failure in name resolution",
    "failed to connect",
    "connection reset",
    "connection refused",
    "connection closed",
    "network is unreachable",
    "no route to host",
    "recv failure",
    "send failure",
    "early eof",
    "unexpected disconnect",
    "http 408",
    "http 429",
    "http 500",
    "http 502",
    "http 503",
    "http 504",
    "the requested url returned error: 408",
    "the requested url returned error: 429",
    "the requested url returned error: 500",
    "the requested url returned error: 502",
    "the requested url returned error: 503",
    "the requested url returned error: 504",
    "service unavailable",
    "bad gateway",
    "gateway timeout",
)


def _is_transient_git_error(detail: str) -> bool:
    low = detail.lower()
    if any(marker in low for marker in PERMANENT_GIT_ERROR_MARKERS):
        return False
    return any(marker in low for marker in TRANSIENT_GIT_ERROR_MARKERS)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def plugin_sort_key(name: str) -> tuple[int, str]:
    if name == "skill-craft":
        return (0, name)
    if name == "shiploop":
        return (1, name)
    return (2, name)


def resolve_git() -> str:
    return shutil.which("git") or "/usr/bin/git"


def resolve_agy() -> str:
    override = os.environ.get("AGY_BIN", "").strip()
    if override:
        return override
    local_bin = Path.home() / ".local" / "bin" / "agy"
    if local_bin.is_file() and os.access(local_bin, os.X_OK):
        return str(local_bin)
    found = shutil.which("agy")
    if found:
        return found
    raise RuntimeError("agy binary not found")


def resolve_agentapi() -> str:
    override = os.environ.get("AGENTAPI_BIN", "").strip()
    if override:
        return override
    found = shutil.which("agentapi")
    if found:
        return found
    default_bin = Path.home() / ".gemini" / "antigravity" / "bin" / "agentapi"
    if default_bin.is_file() and os.access(default_bin, os.X_OK):
        return str(default_bin)
    raise RuntimeError("agentapi binary not found")


def read_json_file(path: Path) -> dict | None:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def write_status_atomic(payload: dict) -> None:
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = STATUS_PATH.with_name(f".{STATUS_PATH.name}.{os.getpid()}.{time.monotonic_ns()}.tmp")
    data = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = None
    try:
        fd = os.open(tmp_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        view = memoryview(data)
        written = 0
        while written < len(view):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = None
        os.replace(tmp_path, STATUS_PATH)
    except Exception:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def fetch_remote_sha(git_bin: str) -> str:
    done = None
    for attempt in range(1, FETCH_RETRY_ATTEMPTS + 1):
        try:
            done = subprocess.run(
                [git_bin, "ls-remote", REPO_URL, "refs/heads/main"],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            if attempt < FETCH_RETRY_ATTEMPTS:
                if FETCH_RETRY_DELAY_S > 0:
                    time.sleep(FETCH_RETRY_DELAY_S)
                continue
            raise TransientNetworkError(
                f"git ls-remote timed out after {attempt} attempt(s): {exc}"
            ) from exc
        if done.returncode == 0:
            break
        detail = (done.stderr or done.stdout).strip()
        if not _is_transient_git_error(detail):
            raise RuntimeError(f"git ls-remote failed (exit {done.returncode}): {detail}")
        if attempt < FETCH_RETRY_ATTEMPTS:
            if FETCH_RETRY_DELAY_S > 0:
                time.sleep(FETCH_RETRY_DELAY_S)
            continue
        raise TransientNetworkError(f"git ls-remote failed (exit {done.returncode}): {detail}")
    assert done is not None
    lines = [line.strip() for line in done.stdout.splitlines() if line.strip()]
    if not lines:
        raise RuntimeError("git ls-remote returned no refs/heads/main entry")
    sha = lines[0].split()[0]
    if not SHA_RE.match(sha):
        raise RuntimeError(f"unexpected remote SHA: {sha!r}")
    return sha


def validate_archive_url(url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.netloc != "github.com":
        raise RuntimeError(f"disallowed archive URL origin: {url!r}")
    if parts.query or parts.fragment:
        raise RuntimeError(f"disallowed query/fragment in archive URL: {url!r}")
    if "\\" in parts.path or "%" in parts.path:
        raise RuntimeError(f"disallowed character in archive URL path: {url!r}")
    if not parts.path.startswith(DOWNLOAD_PATH_PREFIX):
        raise RuntimeError(f"disallowed archive URL path: {url!r}")
    segments = parts.path.lstrip("/").split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        raise RuntimeError(f"invalid path segment in archive URL: {url!r}")


def parse_catalog_manifest(manifest: object) -> tuple[list[dict], dict[str, dict]]:
    if not isinstance(manifest, dict):
        raise RuntimeError("remote marketplace manifest is not a JSON object")
    plugins = manifest.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        raise RuntimeError("remote marketplace manifest has missing, non-list, or empty 'plugins'")
    by_name: dict[str, dict] = {}
    for idx, entry in enumerate(plugins):
        if not isinstance(entry, dict):
            raise RuntimeError(f"manifest plugins[{idx}] is not an object")
        name = entry.get("name")
        if not isinstance(name, str) or not KEBAB_RE.match(name):
            raise RuntimeError(f"manifest plugins[{idx}] has invalid name: {name!r}")
        if name in by_name:
            raise RuntimeError(f"manifest contains duplicate plugin name: {name!r}")
        version = entry.get("version")
        if not isinstance(version, str) or not version.strip():
            raise RuntimeError(f"manifest plugin {name!r} has missing or empty version")
        source = entry.get("source")
        if not isinstance(source, dict) or source.get("type") != "archive":
            raise RuntimeError(f"manifest plugin {name!r} must have source.type == 'archive'")
        url = source.get("url")
        if not isinstance(url, str) or not url:
            raise RuntimeError(f"manifest plugin {name!r} missing source.url")
        validate_archive_url(url)
        sha256 = source.get("sha256")
        if not isinstance(sha256, str) or not SHA256_RE.match(sha256):
            raise RuntimeError(f"manifest plugin {name!r} has invalid source.sha256: {sha256!r}")
        by_name[name] = {
            "name": name,
            "version": version.strip(),
            "url": url,
            "sha256": sha256,
        }
    ordered = [by_name[n] for n in sorted(by_name.keys(), key=plugin_sort_key)]
    return ordered, by_name


def fetch_remote_catalog(sha: str) -> tuple[list[dict], dict[str, dict]]:
    url = RAW_MANIFEST_TMPL.format(sha=sha)
    req = urllib.request.Request(url, headers={"User-Agent": "antigravity-skill-craft-refresh/2.0"})
    raw_bytes: bytes | None = None
    for attempt in range(1, FETCH_RETRY_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                chunks: list[bytes] = []
                total = 0
                while True:
                    buf = resp.read(STREAM_CHUNK_BYTES)
                    if not buf:
                        break
                    total += len(buf)
                    if total > MAX_MANIFEST_BYTES:
                        raise RuntimeError(f"remote manifest exceeds {MAX_MANIFEST_BYTES} bytes: {url}")
                    chunks.append(buf)
                raw_bytes = b"".join(chunks)
                break
        except urllib.error.HTTPError as exc:
            if _is_transient_http_status(exc.code):
                if attempt < FETCH_RETRY_ATTEMPTS:
                    if FETCH_RETRY_DELAY_S > 0:
                        time.sleep(FETCH_RETRY_DELAY_S)
                    continue
                raise TransientNetworkError(
                    f"failed to fetch {url} (HTTP {exc.code}): {exc}"
                ) from exc
            raise RuntimeError(f"failed to fetch {url} (HTTP {exc.code}): {exc}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < FETCH_RETRY_ATTEMPTS:
                if FETCH_RETRY_DELAY_S > 0:
                    time.sleep(FETCH_RETRY_DELAY_S)
                continue
            raise TransientNetworkError(f"failed to fetch {url}: {exc}") from exc
    assert raw_bytes is not None
    try:
        raw = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"failed to decode {url}: {exc}") from exc
    try:
        manifest = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError(f"invalid JSON in {url}: {exc}") from exc
    return parse_catalog_manifest(manifest)


def read_installed_version(plugin: str) -> str | None:
    plugin_root = PLUGINS_DIR / plugin
    for rel in ((".antigravity-plugin", "plugin.json"), (".claude-plugin", "plugin.json")):
        manifest = plugin_root.joinpath(*rel)
        if not manifest.is_file():
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ver = data.get("version")
        if isinstance(ver, str) and ver.strip():
            return ver.strip()
    return None


def _resident_mcp_patterns() -> list[re.Pattern[str]]:
    mcp_roots = {str(PLUGINS_DIR)}
    try:
        mcp_roots.add(str(PLUGINS_DIR.resolve()))
    except OSError:
        pass
    return [
        re.compile(
            r"^\s*(?:\S*/)?[Pp]ython(?:3(?:\.\d+)?)?\s+(?:-[A-Za-z]+\s+)*[\"']?"
            + re.escape(root_str.rstrip("/"))
            + r"/skill-craft/skills/(?:question-cards/scripts/question_cards_mcp|illustrated-authoring/scripts/diagram_annotator_mcp)\.py[\"']?(?:\s|$)"
        )
        for root_str in sorted(mcp_roots)
    ]


def is_exempt_resident_mcp_process(plugin: str, cmd: str) -> bool:
    if plugin in MCP_RESIDENT_EXEMPT:
        return True
    if plugin == "skill-craft":
        return any(pat.match(cmd) for pat in _resident_mcp_patterns())
    return False


def scan_plugin_processes(plugin_names: list[str]) -> dict[str, list[dict]]:
    hits: dict[str, list[dict]] = {p: [] for p in plugin_names}
    if not plugin_names:
        return hits
    patterns_by_plugin: dict[str, list[re.Pattern[str]]] = {}
    for plugin in plugin_names:
        prefixes: set[str] = set()
        path = PLUGINS_DIR / plugin
        prefixes.add(str(path))
        try:
            prefixes.add(str(path.resolve()))
        except OSError:
            pass
        patterns_by_plugin[plugin] = [
            re.compile(r"(?<![\w/.-])" + re.escape(prefix.rstrip("/")) + r"(?:/|[\s\"']|$)")
            for prefix in sorted(prefixes)
            if prefix
        ]
    env = {**os.environ, "LC_ALL": "C", "TZ": "UTC"}
    done = subprocess.run(
        [PS_BIN, "-e", "-ww", "-o", "pid=,lstart=,command="],
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"ps failed (exit {done.returncode})")
    self_pid = os.getpid()
    for line in done.stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split(None, 6)
        if len(parts) != 7:
            continue
        try:
            pid = int(parts[0])
        except ValueError:
            continue
        if pid == self_pid:
            continue
        lstart = " ".join(parts[1:6])
        cmd = parts[6]
        for plugin, pats in patterns_by_plugin.items():
            if any(pat.search(cmd) for pat in pats):
                hits[plugin].append({
                    "pid": pid,
                    "lstart": lstart,
                    "command": cmd[:240],
                    "exempt": is_exempt_resident_mcp_process(plugin, cmd),
                })
    return hits


def reconcile_pending_reload(
    prior_pending: dict | None,
    newly_added: dict[str, dict] | None = None,
) -> dict[str, dict]:
    combined: dict[str, dict] = {}
    if isinstance(prior_pending, dict):
        for name, info in prior_pending.items():
            if isinstance(name, str) and KEBAB_RE.match(name) and isinstance(info, dict):
                combined[name] = info
    if newly_added:
        for name, info in newly_added.items():
            if isinstance(name, str) and KEBAB_RE.match(name) and isinstance(info, dict):
                combined[name] = info
    if not combined:
        return {}
    live_by_plugin = scan_plugin_processes(list(combined.keys()))
    retained: dict[str, dict] = {}
    for name, info in sorted(combined.items()):
        stale_list = info.get("stale_processes")
        if not isinstance(stale_list, list):
            continue
        live_ids = {(h["pid"], h["lstart"]) for h in live_by_plugin.get(name) or []}
        still_live = [
            {"pid": int(item["pid"]), "lstart": str(item["lstart"])}
            for item in stale_list
            if isinstance(item, dict)
            and type(item.get("pid")) is int
            and isinstance(item.get("lstart"), str)
            and (item["pid"], item["lstart"]) in live_ids
        ]
        if still_live:
            retained[name] = {
                "version": info.get("version"),
                "stale_processes": still_live,
            }
    return retained


def list_agy_plugins(agy_bin: str) -> dict[str, dict]:
    done = subprocess.run(
        [agy_bin, "plugin", "list", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()
        raise RuntimeError(f"agy plugin list --json failed (exit {done.returncode}): {detail}")
    try:
        rows = json.loads(done.stdout)
    except ValueError as exc:
        raise RuntimeError(f"invalid JSON from agy plugin list --json: {exc}") from exc
    if not isinstance(rows, list):
        raise RuntimeError("agy plugin list --json returned unexpected non-list payload")
    return {row["name"]: row for row in rows if isinstance(row, dict) and isinstance(row.get("name"), str)}


def download_and_verify_archive(url: str, expected_sha256: str, dest_zip: Path) -> None:
    validate_archive_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": "antigravity-skill-craft-refresh/2.0"})
    actual_sha: str | None = None
    for attempt in range(1, FETCH_RETRY_ATTEMPTS + 1):
        hasher = hashlib.sha256()
        total = 0
        fd = None
        created_file = False
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                try:
                    fd = os.open(dest_zip, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
                    created_file = True
                except OSError as exc:
                    raise RuntimeError(f"local file error writing {dest_zip}: {exc}") from exc
                while True:
                    chunk = resp.read(STREAM_CHUNK_BYTES)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_ARCHIVE_BYTES:
                        raise RuntimeError(f"archive exceeds {MAX_ARCHIVE_BYTES} bytes: {url}")
                    hasher.update(chunk)
                    view = memoryview(chunk)
                    written = 0
                    try:
                        while written < len(view):
                            written += os.write(fd, view[written:])
                    except OSError as exc:
                        raise RuntimeError(f"local file error writing {dest_zip}: {exc}") from exc
                try:
                    os.close(fd)
                except OSError as exc:
                    fd = None
                    raise RuntimeError(f"local file error writing {dest_zip}: {exc}") from exc
                fd = None
            actual_sha = hasher.hexdigest()
            break
        except urllib.error.HTTPError as exc:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
                fd = None
            if created_file:
                dest_zip.unlink(missing_ok=True)
            if _is_transient_http_status(exc.code):
                if attempt < FETCH_RETRY_ATTEMPTS:
                    if FETCH_RETRY_DELAY_S > 0:
                        time.sleep(FETCH_RETRY_DELAY_S)
                    continue
                raise TransientNetworkError(
                    f"failed to download {url} (HTTP {exc.code}): {exc}"
                ) from exc
            raise RuntimeError(f"failed to download {url} (HTTP {exc.code}): {exc}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
                fd = None
            if created_file:
                dest_zip.unlink(missing_ok=True)
            if attempt < FETCH_RETRY_ATTEMPTS:
                if FETCH_RETRY_DELAY_S > 0:
                    time.sleep(FETCH_RETRY_DELAY_S)
                continue
            raise TransientNetworkError(f"failed to download {url}: {exc}") from exc
        except Exception:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
                fd = None
            if created_file:
                dest_zip.unlink(missing_ok=True)
            raise
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
    if actual_sha != expected_sha256:
        dest_zip.unlink(missing_ok=True)
        raise RuntimeError(
            f"SHA-256 mismatch for {url}: expected {expected_sha256}, got {actual_sha}"
        )


def safe_extract_archive(zip_path: Path, dest_dir: Path, expected_name: str, expected_version: str) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(dest_dir, 0o755)
    real_dest = os.path.realpath(dest_dir)
    seen_casefold: set[str] = set()
    total_bytes = 0

    def _ensure_dir_parts(dir_parts: list[str], entry_name: str) -> None:
        cur = Path(real_dest)
        for parent_part in dir_parts:
            cur = cur / parent_part
            real_cur = os.path.realpath(cur)
            if os.path.commonpath([real_dest, real_cur]) != real_dest or real_cur == real_dest:
                raise RuntimeError(f"archive parent dir escapes destination: {entry_name!r}")
            if cur.is_symlink() or (cur.exists() and not cur.is_dir()):
                raise RuntimeError(f"archive parent collides with non-dir: {entry_name!r}")
            if not cur.exists():
                cur.mkdir(mode=0o755)
            os.chmod(cur, 0o755)

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ARCHIVE_ENTRIES:
            raise RuntimeError(f"archive exceeds max entries ({len(infos)} > {MAX_ARCHIVE_ENTRIES})")
        for zi in infos:
            raw_name = zi.filename
            if "\x00" in raw_name or "\\" in raw_name:
                raise RuntimeError(f"unsafe archive entry name: {raw_name!r}")
            if raw_name.startswith("/"):
                raise RuntimeError(f"absolute archive entry path: {raw_name!r}")
            is_dir = zi.is_dir() or raw_name.endswith("/")
            trimmed = raw_name.rstrip("/")
            if not trimmed:
                continue
            parts = trimmed.split("/")
            if any(part in ("", ".", "..") for part in parts):
                raise RuntimeError(f"unsafe path segment in archive entry: {raw_name!r}")
            norm_rel = "/".join(parts)
            key_cf = norm_rel.casefold()
            if key_cf in seen_casefold:
                raise RuntimeError(f"duplicate archive entry: {raw_name!r}")
            seen_casefold.add(key_cf)

            mode_bits = zi.external_attr >> 16
            ifmt = stat.S_IFMT(mode_bits)
            if ifmt not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise RuntimeError(f"disallowed file type in archive entry {raw_name!r}: {oct(ifmt)}")

            target = Path(real_dest).joinpath(*parts)
            real_target = os.path.realpath(target)
            if os.path.commonpath([real_dest, real_target]) != real_dest or real_target == real_dest:
                raise RuntimeError(f"archive entry escapes destination: {raw_name!r}")

            if is_dir or ifmt == stat.S_IFDIR:
                _ensure_dir_parts(parts, raw_name)
                continue

            # Ensure all parent dirs inside dest_dir exist with 0o755
            _ensure_dir_parts(parts[:-1], raw_name)

            if target.is_symlink() or target.exists():
                raise RuntimeError(f"archive file collides with existing path: {raw_name!r}")

            file_mode = 0o755 if (mode_bits & 0o100) else 0o644
            fd = None
            try:
                fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_WRONLY, 0o600)
                with zf.open(zi, "r") as src:
                    while True:
                        buf = src.read(STREAM_CHUNK_BYTES)
                        if not buf:
                            break
                        total_bytes += len(buf)
                        if total_bytes > MAX_ARCHIVE_BYTES:
                            raise RuntimeError(
                                f"extracted archive exceeds {MAX_ARCHIVE_BYTES} bytes"
                            )
                        view = memoryview(buf)
                        written = 0
                        while written < len(view):
                            written += os.write(fd, view[written:])
                os.fchmod(fd, file_mode)
                os.close(fd)
                fd = None
            finally:
                if fd is not None:
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    manifest_path = dest_dir / ".antigravity-plugin" / "plugin.json"
    manifest = read_json_file(manifest_path)
    if not manifest:
        raise RuntimeError(f"extracted archive missing valid .antigravity-plugin/plugin.json for {expected_name}")
    if manifest.get("name") != expected_name or manifest.get("version") != expected_version:
        raise RuntimeError(
            f"extracted manifest mismatch for {expected_name}: "
            f"got name={manifest.get('name')!r} version={manifest.get('version')!r}, "
            f"expected {expected_name!r} {expected_version!r}"
        )


def run_reconcile(force: bool, plugins: list[str] | None) -> list[str]:
    cmd = [
        sys.executable,
        "-IS",
        "-B",
        str(HOOK_SCRIPT),
        "--reconcile",
        "--caller-holds-refresh-lock",
    ]
    if force:
        cmd.append("--force")
    if plugins:
        cmd.extend(["--plugins", ",".join(plugins)])
    done = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()
        raise RuntimeError(f"skill-versions reconcile failed (exit {done.returncode}): {detail}")
    try:
        data = json.loads(done.stdout)
    except ValueError as exc:
        raise RuntimeError(f"invalid JSON from reconcile: {exc}") from exc
    changed = data.get("changed_skills")
    return list(changed) if isinstance(changed, list) else []


def acquire_refresh_lock(lock_fd: int) -> bool:
    for attempt in range(20):
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if attempt < 19:
                time.sleep(0.1)
    return False


def notify_agent(status_payload: dict) -> None:
    agentapi_bin = resolve_agentapi()
    summary_json = json.dumps(status_payload, indent=2, sort_keys=True)
    prompt = (
        "Report this Antigravity plugin refresh result concisely to the user in plain language "
        "(versions before/after, plugins updated, changed_skills, reload_required, "
        "available_unadopted, disabled_plugins, remote SHA, or the error to investigate). "
        "Do NOT run extra commands or modify any files.\n\n"
        f"```json\n{summary_json}\n```"
    )
    done = subprocess.run(
        [
            agentapi_bin,
            "new-conversation",
            "--model=flash_lite",
            "--title=Antigravity Skill-Craft Refresh",
            "--",
            prompt,
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()
        raise RuntimeError(f"agentapi failed (exit {done.returncode}): {detail}")


def verify_installed(
    agy_bin: str,
    expected: dict[str, str],
    adopted_plugins: list[str],
    updated: list[str],
    intentionally_disabled: set[str],
) -> dict[str, str | None]:
    after = {p: read_installed_version(p) for p in adopted_plugins}
    by_name = list_agy_plugins(agy_bin)
    for plugin in updated:
        if after.get(plugin) != expected[plugin]:
            raise RuntimeError(
                f"{plugin} version mismatch after install: expected {expected[plugin]}, got {after.get(plugin)}"
            )
        row = by_name.get(plugin)
        if not row:
            raise RuntimeError(f"{plugin} missing from agy plugin list --json after install")
        if row.get("version") != expected[plugin]:
            raise RuntimeError(
                f"{plugin} agy list version mismatch: expected {expected[plugin]}, got {row.get('version')}"
            )
        expected_enabled = plugin not in intentionally_disabled
        if row.get("enabled") is not expected_enabled:
            raise RuntimeError(
                f"{plugin} enabled state mismatch after install: expected {expected_enabled!r}, got {row.get('enabled')!r}"
            )
    return after


def build_setup_snippet(tz: str) -> dict:
    python_bin = os.path.abspath(shutil.which("python3") or sys.executable)
    gate_path = str(Path(__file__).resolve())
    hook_path = str(HOOK_SCRIPT.resolve())
    config_dir = os.path.abspath(str(GEMINI_CONFIG_DIR))
    sidecar_dir = os.path.abspath(str(SIDE_DIR))
    return {
        "hooks_entry": {
            "skill-refresh-notice": {
                "PreInvocation": [
                    {
                        "command": f"{shlex.quote(python_bin)} -IS -B {shlex.quote(hook_path)}",
                        "timeout": 5,
                        "type": "command",
                    }
                ]
            }
        },
        "hooks_path": os.path.join(config_dir, "hooks.json"),
        "sidecar_json": {
            "agent_permissions": {
                "access_grants": [
                    f"read_file({sidecar_dir})",
                ]
            },
            "args": [
                f"CRON_TZ={tz} 0 * * * *",
                python_bin,
                "-B",
                gate_path,
            ],
            "builtin": "schedule",
            "description": (
                f"Every hour at :00 ({tz}), checks whichguy/skill-craft on GitHub for new versions "
                "of adopted whichguy plugins, refreshes Antigravity when updated, and opens a "
                "flash_lite Automations run only on update or error (zero LLM tokens on no-op hours)."
            ),
            "display_name": "Antigravity Skill-Craft Refresh",
            "restart_policy": "always",
        },
        "sidecar_path": os.path.join(sidecar_dir, "sidecar.json"),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="read-only check: zero filesystem writes, no downloads, no installs, no agentapi call",
    )
    parser.add_argument(
        "--simulate-stale",
        action="append",
        default=[],
        metavar="PLUGIN",
        help="dry-run only: pretend adopted PLUGIN is installed at 0.0.0 to exercise the open-gate path",
    )
    parser.add_argument(
        "--print-setup",
        action="store_true",
        help="read-only: print local sidecar.json and hooks.json snippet for this checkout and exit",
    )
    parser.add_argument(
        "--tz",
        default=None,
        help="timezone for --print-setup CRON_TZ schedule (default: America/Los_Angeles)",
    )
    args = parser.parse_args(argv)
    if args.simulate_stale and not args.dry_run:
        parser.error("--simulate-stale requires --dry-run")
    if args.print_setup and (args.dry_run or args.simulate_stale):
        parser.error("--print-setup cannot be combined with --dry-run or --simulate-stale")
    if args.tz is not None and not args.print_setup:
        parser.error("--tz requires --print-setup")
    if args.print_setup:
        tz = "America/Los_Angeles" if args.tz is None else args.tz
        if not TZ_RE.match(tz) or any(seg in (".", "..") for seg in tz.split("/")):
            parser.error(f"invalid --tz value: {tz!r}")
        args.tz = tz
    return args


def emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_setup:
        print(json.dumps(build_setup_snippet(args.tz), indent=2, sort_keys=True))
        return 0
    lock_fd: int | None = None
    changed_skills: list[str] = []
    adopted_plugins: list[str] | None = None
    available_unadopted: list[dict] | None = None
    disabled_plugins: list[str] | None = None
    started_exempt_reload: dict[str, dict] = {}
    prior_status: dict = {}
    prior_adopted: list | None = None
    prior_unadopted: list | None = None
    prior_pending_reload: dict = {}
    prior_consec = 0
    prior_disabled: list | None = None

    try:
        if not args.dry_run:
            LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
            lock_fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o600)
            if not acquire_refresh_lock(lock_fd):
                emit({"checked_at": utc_now(), "status": "busy"})
                return 0

        # Load prior status only after acquiring LOCK_EX (for modifying runs).
        prior_status = read_json_file(STATUS_PATH) or {}
        prior_adopted = (
            prior_status.get("adopted_plugins") if isinstance(prior_status.get("adopted_plugins"), list) else None
        )
        prior_unadopted = (
            prior_status.get("available_unadopted")
            if isinstance(prior_status.get("available_unadopted"), list)
            else None
        )
        prior_pending_reload = (
            prior_status.get("pending_reload") if isinstance(prior_status.get("pending_reload"), dict) else {}
        )
        prior_consec_raw = prior_status.get("consecutive_fetch_errors")
        prior_consec = prior_consec_raw if type(prior_consec_raw) is int and prior_consec_raw >= 0 else 0
        prior_disabled = (
            prior_status.get("disabled_plugins") if isinstance(prior_status.get("disabled_plugins"), list) else None
        )

        checked_at = utc_now()
        try:
            git_bin = resolve_git()
            remote_sha = fetch_remote_sha(git_bin)
            ordered_catalog, catalog_by_name = fetch_remote_catalog(remote_sha)

            adopted_plugins = []
            available_unadopted = []
            for entry in ordered_catalog:
                pname = entry["name"]
                if (PLUGINS_DIR / pname).is_dir():
                    adopted_plugins.append(pname)
                else:
                    available_unadopted.append({"name": pname, "version": entry["version"]})

            remote_versions = {p: catalog_by_name[p]["version"] for p in adopted_plugins}
            installed_versions = {p: read_installed_version(p) for p in adopted_plugins}
            previous_versions = dict(installed_versions)

            if args.dry_run and args.simulate_stale:
                for sim in args.simulate_stale:
                    if sim not in catalog_by_name:
                        raise RuntimeError(f"unknown plugin in --simulate-stale: {sim!r}")
                    if sim not in adopted_plugins:
                        raise RuntimeError(f"{sim} is not adopted on disk (available_unadopted)")
                    installed_versions[sim] = "0.0.0"

            outdated = [p for p in adopted_plugins if installed_versions[p] != remote_versions[p]]

            # Inspect enabled state once before the noop/update branch.
            agy_bin: str | None = None
            listed_plugins: dict[str, dict] = {}
            intentionally_disabled: set[str] = set()
            list_ok = False
            if adopted_plugins:
                if not outdated or args.dry_run:
                    try:
                        agy_bin = resolve_agy()
                        listed_plugins = list_agy_plugins(agy_bin)
                        list_ok = True
                    except Exception as list_exc:
                        print(f"agy plugin list warning: {list_exc}", file=sys.stderr)
                else:
                    agy_bin = resolve_agy()
                    listed_plugins = list_agy_plugins(agy_bin)
                    list_ok = True
                if list_ok:
                    intentionally_disabled = {
                        p
                        for p in adopted_plugins
                        if (row := listed_plugins.get(p)) is not None and row.get("enabled") is False
                    }
                    disabled_plugins = sorted(intentionally_disabled)
            else:
                disabled_plugins = []

            if not outdated:
                pending_reload = reconcile_pending_reload(prior_pending_reload)
                payload: dict = {
                    "adopted_plugins": adopted_plugins,
                    "available_unadopted": available_unadopted,
                    "checked_at": checked_at,
                    "disabled_plugins": disabled_plugins if disabled_plugins is not None else [],
                    "plugins": {
                        p: {
                            "action": "current",
                            "installed": installed_versions[p],
                            "remote": remote_versions[p],
                        }
                        for p in adopted_plugins
                    },
                    "remote_sha": remote_sha,
                    "status": "noop",
                }
                if pending_reload:
                    payload["pending_reload"] = pending_reload
                if not args.dry_run:
                    try:
                        run_reconcile(force=False, plugins=adopted_plugins)
                    except Exception as rec_exc:
                        print(f"reconcile warning (noop): {rec_exc}", file=sys.stderr)
                    write_status_atomic(payload)
                emit(payload)
                return 0

            live_by_plugin = scan_plugin_processes(outdated)
            blocking_hits: list[dict] = []
            exempt_stale: dict[str, list[dict]] = {}
            for p in outdated:
                for h in live_by_plugin.get(p) or []:
                    is_exempt = (
                        h["exempt"]
                        if isinstance(h.get("exempt"), bool)
                        else is_exempt_resident_mcp_process(p, str(h.get("command") or ""))
                    )
                    if is_exempt:
                        exempt_stale.setdefault(p, []).append(
                            {"pid": h["pid"], "lstart": h["lstart"]}
                        )
                    else:
                        blocking_hits.append(
                            {"plugin": p, **{k: v for k, v in h.items() if k != "exempt"}}
                        )
            if blocking_hits:
                pending_reload = reconcile_pending_reload(prior_pending_reload)
                payload = {
                    "adopted_plugins": adopted_plugins,
                    "available_unadopted": available_unadopted,
                    "checked_at": checked_at,
                    "disabled_plugins": disabled_plugins,
                    "installed_versions": installed_versions,
                    "live_processes": blocking_hits,
                    "outdated_plugins": outdated,
                    "remote_sha": remote_sha,
                    "remote_versions": remote_versions,
                    "status": "deferred-live",
                }
                if pending_reload:
                    payload["pending_reload"] = pending_reload
                if not args.dry_run:
                    write_status_atomic(payload)
                emit(payload)
                return 0

            if agy_bin is None:
                agy_bin = resolve_agy()
            planned_archive_sources = {
                p: {"sha256": catalog_by_name[p]["sha256"], "url": catalog_by_name[p]["url"]}
                for p in outdated
            }
            planned_commands = [
                [agy_bin, "plugin", "install", f"<staged:{p}>"] for p in outdated
            ]
            if args.dry_run:
                payload = {
                    "adopted_plugins": adopted_plugins,
                    "available_unadopted": available_unadopted,
                    "checked_at": checked_at,
                    "disabled_plugins": disabled_plugins if disabled_plugins is not None else [],
                    "installed_versions": installed_versions,
                    "outdated_plugins": outdated,
                    "planned_archive_sources": planned_archive_sources,
                    "planned_commands": planned_commands,
                    "previous_versions": previous_versions,
                    "remote_sha": remote_sha,
                    "remote_versions": remote_versions,
                    "simulated_stale": args.simulate_stale,
                    "status": "dry-run-would-update",
                }
                if exempt_stale:
                    payload["reload_required"] = sorted(exempt_stale.keys())
                emit(payload)
                return 0

            # All-or-nothing commit-pinned SHA-256 staging before any reconcile or install.
            with tempfile.TemporaryDirectory(prefix="agy-refresh-stage-") as stage_root:
                stage_path = Path(stage_root)
                staged_dirs: dict[str, Path] = {}
                for p in outdated:
                    meta = catalog_by_name[p]
                    zip_path = stage_path / f"{p}.zip"
                    dest_dir = stage_path / p
                    download_and_verify_archive(meta["url"], meta["sha256"], zip_path)
                    safe_extract_archive(zip_path, dest_dir, p, meta["version"])
                    staged_dirs[p] = dest_dir

                try:
                    run_reconcile(force=True, plugins=adopted_plugins)
                except Exception as rec_exc:
                    print(f"pre-install reconcile warning: {rec_exc}", file=sys.stderr)

                install_error: BaseException | None = None
                try:
                    for p in outdated:
                        if p in exempt_stale:
                            started_exempt_reload[p] = {
                                "version": catalog_by_name[p]["version"],
                                "stale_processes": exempt_stale[p],
                            }
                        cmd = [agy_bin, "plugin", "install", str(staged_dirs[p])]
                        done = subprocess.run(
                            cmd,
                            capture_output=True,
                            text=True,
                            timeout=180,
                            check=False,
                        )
                        if done.returncode != 0:
                            detail = (done.stderr or done.stdout).strip()
                            raise RuntimeError(
                                f"command failed ({' '.join(cmd)}, exit {done.returncode}): {detail}"
                            )
                        # Immediately restore intentional disablement before installing the next plugin.
                        if p in intentionally_disabled:
                            after_one = list_agy_plugins(agy_bin)
                            if after_one.get(p, {}).get("enabled") is True:
                                dis = subprocess.run(
                                    [agy_bin, "plugin", "disable", p],
                                    capture_output=True,
                                    text=True,
                                    timeout=30,
                                    check=False,
                                )
                                if dis.returncode != 0:
                                    detail = (dis.stderr or dis.stdout).strip()
                                    raise RuntimeError(
                                        f"failed to restore disabled state for {p} (exit {dis.returncode}): {detail}"
                                    )
                except BaseException as exc:
                    install_error = exc
                    raise
                finally:
                    try:
                        changed_skills = run_reconcile(force=True, plugins=adopted_plugins)
                    except Exception as rec_exc:
                        print(f"post-install reconcile warning: {rec_exc}", file=sys.stderr)
                        if install_error is None:
                            raise

            after_versions = verify_installed(
                agy_bin,
                remote_versions,
                adopted_plugins,
                outdated,
                intentionally_disabled,
            )
            pending_reload = reconcile_pending_reload(prior_pending_reload, started_exempt_reload)
            reload_required = sorted(started_exempt_reload.keys())
            payload = {
                "adopted_plugins": adopted_plugins,
                "available_unadopted": available_unadopted,
                "changed_skills": changed_skills,
                "checked_at": checked_at,
                "disabled_plugins": disabled_plugins,
                "installed_versions": after_versions,
                "previous_versions": previous_versions,
                "remote_sha": remote_sha,
                "remote_versions": remote_versions,
                "status": "updated",
                "updated_plugins": outdated,
            }
            if reload_required:
                payload["reload_required"] = reload_required
            if pending_reload:
                payload["pending_reload"] = pending_reload
            write_status_atomic(payload)
            emit(payload)
            try:
                notify_agent(payload)
            except Exception as notify_exc:
                print(f"notify_agent failed: {notify_exc}", file=sys.stderr)
            return 0

        except Exception as exc:
            err_adopted = adopted_plugins if adopted_plugins is not None else prior_adopted
            err_unadopted = available_unadopted if available_unadopted is not None else prior_unadopted
            combined_reload: dict[str, dict] = {}
            if isinstance(prior_pending_reload, dict):
                combined_reload.update(prior_pending_reload)
            combined_reload.update(started_exempt_reload)
            try:
                reconciled_reload = reconcile_pending_reload(prior_pending_reload, started_exempt_reload)
            except Exception as ps_exc:
                print(f"pending_reload reconcile warning (error): {ps_exc}", file=sys.stderr)
                reconciled_reload = combined_reload

            error_payload: dict = {
                "checked_at": checked_at,
                "error": str(exc),
                "status": "error",
            }
            if isinstance(exc, TransientNetworkError):
                consec = prior_consec + 1
                error_payload["transient"] = True
                error_payload["consecutive_fetch_errors"] = consec
                suppress_notify = consec < 2
                if suppress_notify:
                    error_payload["notification_suppressed"] = True
            else:
                suppress_notify = False
            if err_adopted is not None:
                error_payload["adopted_plugins"] = err_adopted
            if err_unadopted is not None:
                error_payload["available_unadopted"] = err_unadopted
            if disabled_plugins is not None:
                error_payload["disabled_plugins"] = disabled_plugins
            elif prior_disabled is not None:
                error_payload["disabled_plugins"] = prior_disabled
                error_payload["disabled_plugins_stale"] = True
            if changed_skills:
                error_payload["changed_skills"] = changed_skills
            if started_exempt_reload:
                error_payload["reload_required"] = sorted(started_exempt_reload.keys())
            if reconciled_reload:
                error_payload["pending_reload"] = reconciled_reload
            if not args.dry_run:
                try:
                    write_status_atomic(error_payload)
                except OSError as write_exc:
                    suppress_notify = False
                    error_payload.pop("notification_suppressed", None)
                    error_payload["status_write_error"] = str(write_exc)
            emit(error_payload)
            if not args.dry_run and not suppress_notify:
                try:
                    notify_agent(error_payload)
                except Exception as notify_exc:
                    print(f"notify_agent failed: {notify_exc}", file=sys.stderr)
            return 1
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


if __name__ == "__main__":
    raise SystemExit(main())
