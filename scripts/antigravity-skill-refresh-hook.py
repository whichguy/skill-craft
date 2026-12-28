#!/usr/bin/env python3
"""Antigravity PreInvocation hook, global skill-version ledger reconciler, and read-only status CLI.

Default mode (no flags): reads a PreInvocation JSON payload on stdin, acquires a
per-conversation lock, tracks which installed `whichguy` SKILL.md files the
conversation actually read (incremental byte-prefiltered transcript scan),
reconciles the global skill-version ledger lazily when plugin/skill stats drift,
and delivers a bounded 2-notice pilot (immediate Notice #1 on any invocation;
at most one final follow-up Notice #2 on a subsequent `invocationNum == 0` turn
if Notice #1 was mid-turn or migrated from stale v1 state).

Reconcile mode (`--reconcile [--force] [--caller-holds-refresh-lock] [--plugins p1,p2]`):
updates `skill-versions.json` (schema v1, decoupled from conversation state v2)
and prints `{"changed_skills": [...], "skills": {...}}`.

Status mode (`--status [--hours N]`): strictly read-only summary (zero writes,
zero locks, zero pruning) across brain and fallback state files.

Scope boundary: tracks SKILL.md per tracked `whichguy` plugin with a `skills/`
directory (`skill-craft`, `shiploop`, plus any skill-bearing entries listed in
`last-status.json` `adopted_plugins` / `available_unadopted` or `--plugins`).
Direct unreleased edits to companion `references/*.md` without touching SKILL.md
are out of scope.

Stdlib-only so `python3 -IS -B` always runs cleanly.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time

sys.dont_write_bytecode = True

CORE_PLUGINS = ("skill-craft", "shiploop")
DEFAULT_SIDECAR_NAME = "antigravity-skill-craft-refresh"

LEDGER_SCHEMA_VERSION = 1
CONV_STATE_SCHEMA_VERSION = 2
FALLBACK_LOCK_SLOTS = 16
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CONV_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,159}$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
FM_KEY_RE = re.compile(r"^(name|version):[ \t]*(.*)$")
DQUOTED_RE = re.compile(r'^"((?:[^"\\]|\\.)*)"(?:[ \t]+#.*)?[ \t]*$')
SQUOTED_RE = re.compile(r"^'((?:[^']|'')*)'(?:[ \t]+#.*)?[ \t]*$")
UNQUOTED_COMMENT_RE = re.compile(r"[ \t]+#.*$")
READ_HEADER_RE = re.compile(
    r"\A(?:Created At: [^\r\n]*\r?\nCompleted At: [^\r\n]*\r?\n)+"
    r"(?:Showing lines 1-(?P<shown_end>\d+) of (?P<total_lines>\d+)|Partial read \(lines 1-)[^\r\n]*\r?\n"
)
LINE_NUM_PREFIX_RE = re.compile(r"(?m)^\d+: ")
SKIP_CMD_RE = re.compile(r"^/(?:compact|cancel)(?:\s|$)", re.IGNORECASE)
PRUNE_AGE_S = 30 * 24 * 3600


def get_paths() -> dict[str, Path]:
    home = Path.home()
    config_dir = Path(os.environ.get("ANTIGRAVITY_CONFIG_DIR") or (home / ".gemini" / "config"))
    side_dir = Path(os.environ.get("SKILL_REFRESH_SIDECAR_DIR") or (config_dir / "sidecars" / DEFAULT_SIDECAR_NAME))
    ledger_path = Path(os.environ.get("SKILL_REFRESH_LEDGER_PATH") or (side_dir / "skill-versions.json"))
    status_override = os.environ.get("SKILL_REFRESH_STATUS_PATH")
    status_path = Path(status_override) if status_override else (ledger_path.parent / "last-status.json")
    brain_override = os.environ.get("SKILL_REFRESH_BRAIN_DIR") or os.environ.get("ANTIGRAVITY_BRAIN_DIR")
    return {
        "plugins_dir": Path(os.environ.get("SKILL_REFRESH_PLUGINS_DIR") or (config_dir / "plugins")),
        "ledger_path": ledger_path,
        "refresh_lock_path": Path(os.environ.get("SKILL_REFRESH_LOCK_PATH") or (side_dir / ".refresh.lock")),
        "ledger_lock_path": Path(os.environ.get("SKILL_REFRESH_LEDGER_LOCK_PATH") or (side_dir / ".skill-versions.lock")),
        "fallback_state_dir": Path(
            os.environ.get("SKILL_REFRESH_FALLBACK_STATE_DIR") or (config_dir / "state" / "skill-refresh-conv")
        ),
        "status_path": status_path,
        "brain_dir": Path(brain_override) if brain_override else (home / ".gemini" / "antigravity" / "brain"),
    }


def plugin_sort_key(name: str) -> tuple[int, str]:
    if name == "skill-craft":
        return (0, name)
    if name == "shiploop":
        return (1, name)
    return (2, name)


def resolve_tracked_plugins(
    paths: dict[str, Path],
    cli_plugins: list[str] | None = None,
) -> tuple[str, ...]:
    candidates: set[str] = set(CORE_PLUGINS)
    if cli_plugins is not None:
        for name in cli_plugins:
            s = name.strip()
            if KEBAB_RE.match(s):
                candidates.add(s)
    else:
        status_doc = read_json_file(paths["status_path"])
        if isinstance(status_doc, dict):
            for field in ("adopted_plugins", "available_unadopted"):
                raw_list = status_doc.get(field)
                if not isinstance(raw_list, list):
                    continue
                for item in raw_list:
                    pname = item if isinstance(item, str) else (item.get("name") if isinstance(item, dict) else None)
                    if isinstance(pname, str) and KEBAB_RE.match(pname):
                        candidates.add(pname)
    plugins_dir = paths["plugins_dir"]
    tracked = [
        name
        for name in sorted(candidates, key=plugin_sort_key)
        if (plugins_dir / name / "skills").is_dir()
    ]
    return tuple(tracked)


def write_json_atomic(path: Path, payload: dict, *, mode: int = 0o600, dir_mode: int | None = None) -> None:
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    if dir_mode is not None:
        try:
            os.chmod(parent, dir_mode)
        except OSError:
            pass
    tmp = parent / f".{path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp"
    data = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    fd = None
    try:
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, mode)
        view = memoryview(data)
        written = 0
        while written < len(view):
            written += os.write(fd, view[written:])
        os.fsync(fd)
        os.close(fd)
        fd = None
        os.replace(tmp, path)
    except Exception:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def read_json_file(path: Path) -> dict | None:
    try:
        raw = path.read_text(encoding="utf-8")
        obj = json.loads(raw)
    except (OSError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def parse_yaml_scalar(raw: str) -> str | None:
    s = raw.strip()
    if not s or s.startswith("#"):
        return None
    if s[0] == '"':
        m = DQUOTED_RE.match(s)
        if m:
            val = re.sub(r'\\(["\\])', r"\1", m.group(1)).strip()
            return val or None
        return None
    if s[0] == "'":
        m = SQUOTED_RE.match(s)
        if m:
            val = m.group(1).replace("''", "'").strip()
            return val or None
        return None
    val = UNQUOTED_COMMENT_RE.sub("", s).strip()
    if not val or val in ("null", "~"):
        return None
    return val


def parse_frontmatter(text: str) -> dict[str, str | None]:
    result: dict[str, str | None] = {"name": None, "version": None}
    head = text.split("\n<truncated ", 1)[0]
    m = FRONTMATTER_RE.match(head)
    if not m:
        return result
    block = m.group(1)
    for raw_line in block.split("\n"):
        line = raw_line[:-1] if raw_line.endswith("\r") else raw_line
        km = FM_KEY_RE.match(line)
        if km:
            result[km.group(1)] = parse_yaml_scalar(km.group(2))
    return result


def parse_rfc3339_s(val: object) -> int | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return int(dt.timestamp())


def plugin_manifest_mtime(plugins_dir: Path, plugin: str) -> int | None:
    plugin_root = plugins_dir / plugin
    for rel in ((".antigravity-plugin", "plugin.json"), (".claude-plugin", "plugin.json")):
        candidate = plugin_root.joinpath(*rel)
        try:
            st = os.stat(candidate)
        except OSError:
            continue
        return int(st.st_mtime_ns)
    return None


def compute_plugin_mtimes(plugins_dir: Path, tracked_plugins: tuple[str, ...]) -> dict[str, int | None]:
    return {p: plugin_manifest_mtime(plugins_dir, p) for p in tracked_plugins}


def disk_stat_tuple(path: Path) -> list[int] | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    if not stat.S_ISREG(st.st_mode):
        return None
    return [int(st.st_mtime_ns), int(st.st_size), int(st.st_ino)]


def skill_path_for(plugins_dir: Path, key: str, tracked_plugins: tuple[str, ...]) -> Path | None:
    parts = key.split("/")
    if len(parts) != 2 or parts[0] not in tracked_plugins or not parts[1] or parts[1] in (".", ".."):
        return None
    return plugins_dir / parts[0] / "skills" / parts[1] / "SKILL.md"


def valid_ledger(ledger: dict | None) -> bool:
    return (
        isinstance(ledger, dict)
        and ledger.get("schema_version") == LEDGER_SCHEMA_VERSION
        and isinstance(ledger.get("plugin_mtimes"), dict)
        and isinstance(ledger.get("skills"), dict)
    )


def has_drift(
    ledger: dict | None,
    plugins_dir: Path,
    tracked_plugins: tuple[str, ...],
    tracked_keys: object = (),
) -> bool:
    if not valid_ledger(ledger):
        return True
    assert ledger is not None
    if compute_plugin_mtimes(plugins_dir, tracked_plugins) != ledger.get("plugin_mtimes"):
        return True
    skills = ledger.get("skills") or {}
    for key in tracked_keys:
        if not isinstance(key, str):
            continue
        spath = skill_path_for(plugins_dir, key, tracked_plugins)
        if spath is None:
            continue
        entry = skills.get(key)
        ledger_stat = entry.get("stat") if isinstance(entry, dict) else None
        if disk_stat_tuple(spath) != ledger_stat:
            return True
    return False


def open_lock_file(path: Path, *, dir_mode: int | None = None) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if dir_mode is not None:
        try:
            os.chmod(path.parent, dir_mode)
        except OSError:
            pass
    return os.open(path, os.O_CREAT | os.O_RDWR, 0o600)


def reconcile_ledger(
    paths: dict[str, Path],
    tracked_plugins: tuple[str, ...],
    *,
    force: bool = False,
    caller_holds_refresh_lock: bool = False,
    nonblocking_refresh_lock: bool = False,
    check_keys: object = (),
) -> tuple[str, dict | None, list[str]]:
    plugins_dir = paths["plugins_dir"]
    ledger_path = paths["ledger_path"]
    refresh_lock_path = paths["refresh_lock_path"]
    ledger_lock_path = paths["ledger_lock_path"]

    rfd = None
    lfd = None
    try:
        if not caller_holds_refresh_lock:
            rfd = open_lock_file(refresh_lock_path)
            flags = fcntl.LOCK_SH | (fcntl.LOCK_NB if nonblocking_refresh_lock else 0)
            try:
                fcntl.flock(rfd, flags)
            except BlockingIOError:
                return ("busy", None, [])

        lfd = open_lock_file(ledger_lock_path)
        fcntl.flock(lfd, fcntl.LOCK_EX)

        old_ledger = read_json_file(ledger_path)
        had_valid = valid_ledger(old_ledger)
        if not force and had_valid and not has_drift(old_ledger, plugins_dir, tracked_plugins, check_keys):
            return ("ok", old_ledger, [])

        old_skills = (old_ledger.get("skills") or {}) if had_valid and old_ledger else {}
        new_skills: dict[str, dict] = {}
        changed_skills: list[str] = []
        now_s = int(time.time())

        for plugin in tracked_plugins:
            skills_dir = plugins_dir / plugin / "skills"
            if not skills_dir.is_dir():
                continue
            try:
                entries = sorted(skills_dir.iterdir(), key=lambda p: p.name)
            except OSError:
                continue
            for leaf_dir in entries:
                leaf = leaf_dir.name
                if not leaf or leaf.startswith("."):
                    continue
                skill_file = leaf_dir / "SKILL.md"
                if not skill_file.is_file():
                    continue
                try:
                    st = os.stat(skill_file)
                    raw_bytes = skill_file.read_bytes()
                except OSError:
                    continue
                sha256 = hashlib.sha256(raw_bytes).hexdigest()
                text = raw_bytes.decode("utf-8", errors="replace")
                fm = parse_frontmatter(text)
                ver = fm["version"]
                stat_list = [int(st.st_mtime_ns), int(st.st_size), int(st.st_ino)]
                key = f"{plugin}/{leaf}"
                old = old_skills.get(key) if isinstance(old_skills.get(key), dict) else None
                if old is not None:
                    if old.get("sha256") == sha256:
                        new_skills[key] = {
                            "plugin": plugin,
                            "leaf": leaf,
                            "version": ver,
                            "prev_version": old.get("prev_version"),
                            "sha256": sha256,
                            "stat": stat_list,
                            "changed_at_s": int(old.get("changed_at_s") or (st.st_mtime_ns // 1_000_000_000)),
                            "observed_change": bool(old.get("observed_change")),
                            "path": str(skill_file),
                        }
                    else:
                        old_stat = old.get("stat") if isinstance(old.get("stat"), list) else None
                        old_mtime_ns = int(old_stat[0]) if old_stat and len(old_stat) >= 1 else 0
                        # Prefer mtime when it advances (keeps agy plugin install and backdated fixtures accurate;
                        # note: timestamp-preserving cp -p with old_mtime < new_mtime < read_at < ctime is a known limitation).
                        if int(st.st_mtime_ns) > old_mtime_ns:
                            changed_at_s = min(int(st.st_mtime_ns // 1_000_000_000), now_s)
                        else:
                            changed_at_s = min(
                                int(max(int(st.st_mtime_ns), int(st.st_ctime_ns)) // 1_000_000_000),
                                now_s,
                            )
                        new_skills[key] = {
                            "plugin": plugin,
                            "leaf": leaf,
                            "version": ver,
                            "prev_version": old.get("version"),
                            "sha256": sha256,
                            "stat": stat_list,
                            "changed_at_s": changed_at_s,
                            "observed_change": True,
                            "path": str(skill_file),
                        }
                        changed_skills.append(key)
                else:
                    new_skills[key] = {
                        "plugin": plugin,
                        "leaf": leaf,
                        "version": ver,
                        "prev_version": None,
                        "sha256": sha256,
                        "stat": stat_list,
                        "changed_at_s": int(st.st_mtime_ns // 1_000_000_000),
                        "observed_change": False,
                        "path": str(skill_file),
                    }
                    if had_valid:
                        changed_skills.append(key)

        new_ledger = {
            "schema_version": LEDGER_SCHEMA_VERSION,
            "plugin_mtimes": compute_plugin_mtimes(plugins_dir, tracked_plugins),
            "skills": new_skills,
        }
        write_json_atomic(ledger_path, new_ledger, mode=0o600)
        return ("ok", new_ledger, changed_skills)
    finally:
        if lfd is not None:
            try:
                os.close(lfd)
            except OSError:
                pass
        if rfd is not None:
            try:
                os.close(rfd)
            except OSError:
                pass


def safe_conv_id(raw_id: str) -> str:
    s = raw_id.strip()
    if s and CONV_ID_RE.match(s) and ".." not in s:
        return s
    return hashlib.sha256(s.encode("utf-8", errors="replace")).hexdigest()


def resolve_state_path(payload: dict, fallback_dir: Path) -> tuple[Path, bool]:
    art = payload.get("artifactDirectoryPath")
    if isinstance(art, str) and art.strip() and os.path.isabs(art.strip()):
        art_path = Path(art.strip())
        if art_path.is_dir() or art_path.parent.is_dir():
            return (art_path / "scratch" / ".skill_refresh_state.json", False)
    raw_id = payload.get("conversationId")
    conv_id = raw_id if isinstance(raw_id, str) and raw_id.strip() else "unknown"
    return (fallback_dir / f"{safe_conv_id(conv_id)}.json", True)


def acquire_conv_lock(state_path: Path, is_fallback: bool, fallback_dir: Path) -> int | None:
    if not is_fallback:
        lock_path = state_path.parent / ".skill_refresh_state.lock"
        fd = open_lock_file(lock_path)
    else:
        fallback_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(fallback_dir, 0o700)
        except OSError:
            pass
        locks_dir = fallback_dir / ".locks"
        slot = hashlib.sha256(state_path.stem.encode("utf-8")).digest()[0] % FALLBACK_LOCK_SLOTS
        lock_path = locks_dir / f"slot-{slot:02d}.lock"
        fd = open_lock_file(lock_path, dir_mode=0o700)

    for attempt in range(10):
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            if attempt < 9:
                time.sleep(0.05)
    try:
        os.close(fd)
    except OSError:
        pass
    return None


def prune_fallback_dir(fallback_dir: Path) -> None:
    if not fallback_dir.is_dir():
        return
    cutoff = time.time() - PRUNE_AGE_S
    try:
        for entry in fallback_dir.iterdir():
            if entry.name.startswith(".") or entry.suffix != ".json" or not entry.is_file():
                continue
            try:
                if entry.stat().st_mtime < cutoff:
                    entry.unlink(missing_ok=True)
            except OSError:
                continue
    except OSError:
        pass


def resolve_transcript_path(payload: dict) -> Path | None:
    tp = payload.get("transcriptPath")
    if isinstance(tp, str) and tp.strip():
        candidate = Path(tp.strip())
        if candidate.is_file():
            return candidate
    art = payload.get("artifactDirectoryPath")
    if isinstance(art, str) and art.strip():
        candidate = Path(art.strip()) / ".system_generated" / "logs" / "transcript.jsonl"
        if candidate.is_file():
            return candidate
    return None


def unwrap_arg_str(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return ""
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        return str(int(val)) if val.is_integer() else str(val)
    if isinstance(val, str):
        s = val
        if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
            try:
                decoded = json.loads(s)
            except ValueError:
                return s
            if decoded is None or isinstance(decoded, bool):
                return ""
            if isinstance(decoded, int):
                return str(decoded)
            if isinstance(decoded, float):
                return str(int(decoded)) if decoded.is_integer() else str(decoded)
            if isinstance(decoded, str):
                return decoded
            return s
        return s
    return str(val)


def resolve_skill_from_path(
    raw_path: object,
    payload_cwd: str | None,
    real_plugin_skill_roots: dict[str, str],
) -> tuple[str, str] | None:
    p = unwrap_arg_str(raw_path).strip()
    if not p:
        return None
    home = os.environ.get("HOME", "")
    if home:
        if p.startswith("$HOME/"):
            p = home + p[len("$HOME"):]
        elif p.startswith("${HOME}/"):
            p = home + p[len("${HOME}"):]
    p = os.path.expanduser(p)
    if not os.path.isabs(p):
        if not payload_cwd or not os.path.isabs(payload_cwd):
            return None
        p = os.path.join(payload_cwd, p)
    real = os.path.realpath(p)
    for plugin, root in real_plugin_skill_roots.items():
        prefix = root if root.endswith(os.sep) else root + os.sep
        if not real.startswith(prefix):
            continue
        rel = real[len(prefix):]
        parts = rel.split(os.sep)
        if len(parts) == 2 and parts[1] == "SKILL.md" and parts[0] and parts[0] not in (".", ".."):
            return (plugin, parts[0])
    return None


def parse_generic_frontmatter(
    content: object,
) -> tuple[dict[str, str | None], int | None, int | None] | None:
    if not isinstance(content, str):
        return None
    m = READ_HEADER_RE.match(content)
    if not m:
        return None
    shown_end = int(m.group("shown_end")) if m.group("shown_end") else None
    total_lines = int(m.group("total_lines")) if m.group("total_lines") else None
    body = content[m.end():].split("\n<truncated ", 1)[0]
    if body.startswith("1: ---\n") or body.startswith("1: ---\r\n"):
        body = LINE_NUM_PREFIX_RE.sub("", body)
    return (parse_frontmatter(body), shown_end, total_lines)


def load_state(path: Path) -> dict:
    raw = read_json_file(path)
    if not isinstance(raw, dict):
        return {
            "schema_version": CONV_STATE_SCHEMA_VERSION,
            "transcript_inode": None,
            "transcript_offset": 0,
            "pending_plugin_reads": {},
            "pending_positional": [],
            "pending_committed": [],
            "read_skills": {},
            "verified_sha256": {},
            "notice_state": {},
        }
    ver = raw.get("schema_version")
    common = {
        "transcript_inode": raw.get("transcript_inode") if isinstance(raw.get("transcript_inode"), int) else None,
        "transcript_offset": (
            raw.get("transcript_offset")
            if isinstance(raw.get("transcript_offset"), int) and raw["transcript_offset"] >= 0
            else 0
        ),
        "pending_plugin_reads": raw.get("pending_plugin_reads") if isinstance(raw.get("pending_plugin_reads"), dict) else {},
        "pending_positional": raw.get("pending_positional") if isinstance(raw.get("pending_positional"), list) else [],
        "pending_committed": (
            [k for k in raw.get("pending_committed") if isinstance(k, str)]
            if isinstance(raw.get("pending_committed"), list)
            else []
        ),
        "read_skills": raw.get("read_skills") if isinstance(raw.get("read_skills"), dict) else {},
    }
    if ver == CONV_STATE_SCHEMA_VERSION:
        common["schema_version"] = CONV_STATE_SCHEMA_VERSION
        common["verified_sha256"] = raw.get("verified_sha256") if isinstance(raw.get("verified_sha256"), dict) else {}
        common["notice_state"] = raw.get("notice_state") if isinstance(raw.get("notice_state"), dict) else {}
        return common
    # Preserve v1 shape until Step C migrates against a valid ledger.
    common["schema_version"] = 1
    common["notified_sha256"] = raw.get("notified_sha256") if isinstance(raw.get("notified_sha256"), dict) else {}
    common["verified_sha256"] = {}
    common["notice_state"] = {}
    return common


def serialize_state(state: dict) -> dict:
    if state.get("schema_version") == 1:
        return {
            "schema_version": 1,
            "transcript_inode": state["transcript_inode"],
            "transcript_offset": state["transcript_offset"],
            "pending_plugin_reads": state["pending_plugin_reads"],
            "pending_positional": state["pending_positional"],
            "pending_committed": state["pending_committed"],
            "read_skills": state["read_skills"],
            "notified_sha256": state.get("notified_sha256") or {},
        }
    return {
        "schema_version": CONV_STATE_SCHEMA_VERSION,
        "transcript_inode": state["transcript_inode"],
        "transcript_offset": state["transcript_offset"],
        "pending_plugin_reads": state["pending_plugin_reads"],
        "pending_positional": state["pending_positional"],
        "pending_committed": state["pending_committed"],
        "read_skills": state["read_skills"],
        "verified_sha256": state["verified_sha256"],
        "notice_state": state["notice_state"],
    }


def scan_transcript(
    transcript_path: Path,
    state: dict,
    payload_cwd: str | None,
    plugins_dir: Path,
    tracked_plugins: tuple[str, ...],
) -> tuple[bool, set[str]]:
    try:
        st = os.stat(transcript_path)
    except OSError:
        return (False, set())

    inode = int(st.st_ino)
    size = int(st.st_size)
    changed = False
    newly_committed: set[str] = set()

    if state["transcript_inode"] != inode or size < state["transcript_offset"]:
        state["transcript_inode"] = inode
        state["transcript_offset"] = 0
        state["pending_plugin_reads"] = {}
        state["pending_positional"] = []
        changed = True

    prev_offset = state["transcript_offset"]
    if size <= prev_offset:
        return (changed, newly_committed)

    try:
        with open(transcript_path, "rb") as fh:
            fh.seek(prev_offset)
            chunk = fh.read()
    except OSError:
        return (changed, newly_committed)

    last_nl = chunk.rfind(b"\n")
    if last_nl == -1:
        return (changed, newly_committed)

    usable = chunk[:last_nl]
    new_offset = prev_offset + last_nl + 1
    if new_offset != state["transcript_offset"]:
        state["transcript_offset"] = new_offset
        state["transcript_inode"] = inode
        changed = True

    real_roots = {p: os.path.realpath(plugins_dir / p / "skills") for p in tracked_plugins}
    pending_by_step: dict[str, dict] = state["pending_plugin_reads"]
    pending_pos: list = state["pending_positional"]
    read_skills: dict = state["read_skills"]

    for raw_line in usable.split(b"\n"):
        if not raw_line:
            continue
        has_pending = bool(pending_by_step or pending_pos)
        want_pr = b'"PLANNER_RESPONSE"' in raw_line and (has_pending or b"SKILL.md" in raw_line)
        want_other = has_pending and (b'"GENERIC"' in raw_line or b'"USER_INPUT"' in raw_line)
        if not (want_pr or want_other):
            continue
        try:
            obj = json.loads(raw_line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError, RecursionError):
            continue
        if not isinstance(obj, dict):
            continue
        rec_type = obj.get("type")

        if rec_type == "USER_INPUT":
            if pending_by_step or pending_pos:
                pending_by_step.clear()
                pending_pos.clear()
                changed = True
            continue

        if rec_type == "PLANNER_RESPONSE":
            if pending_by_step or pending_pos:
                pending_by_step.clear()
                pending_pos.clear()
                changed = True
            tool_calls = obj.get("tool_calls")
            if not isinstance(tool_calls, list) or not tool_calls:
                continue
            step_idx = obj.get("step_index")
            has_step_idx = type(step_idx) is int
            call_ts = parse_rfc3339_s(obj.get("created_at"))
            slots: list[dict | None] = []
            any_matched = False
            for k, tc in enumerate(tool_calls):
                slot: dict | None = None
                if isinstance(tc, dict) and tc.get("name") == "read_file":
                    args = tc.get("args")
                    if isinstance(args, dict):
                        raw_path = args.get("Path")
                        resolved = resolve_skill_from_path(raw_path, payload_cwd, real_roots)
                        if resolved is not None:
                            start_s = unwrap_arg_str(args.get("StartLine")).strip()
                            byte_s = unwrap_arg_str(args.get("ByteOffset")).strip()
                            if start_s in ("", "1") and byte_s in ("", "0"):
                                plugin, leaf = resolved
                                has_end_line = bool(unwrap_arg_str(args.get("EndLine")).strip())
                                slot = {
                                    "key": f"{plugin}/{leaf}",
                                    "plugin": plugin,
                                    "leaf": leaf,
                                    "call_created_at_s": call_ts,
                                    "has_end_line": has_end_line,
                                }
                                any_matched = True
                slots.append(slot)
            if any_matched:
                if has_step_idx:
                    for k, slot in enumerate(slots):
                        if slot is not None:
                            pending_by_step[str(step_idx + 1 + k)] = slot
                else:
                    pending_pos.extend(slots)
                changed = True
            continue

        if rec_type == "GENERIC" and has_pending:
            matched: dict | None = None
            step_idx = obj.get("step_index")
            if type(step_idx) is int and pending_by_step:
                key_idx = str(step_idx)
                if key_idx in pending_by_step:
                    matched = pending_by_step.pop(key_idx)
                    changed = True
            elif pending_pos:
                matched = pending_pos.pop(0)
                changed = True
            if matched is None:
                continue
            parsed_generic = parse_generic_frontmatter(obj.get("content"))
            if parsed_generic is None:
                continue
            fm, shown_end, total_lines = parsed_generic
            # Ignore tiny explicit frontmatter peeks (e.g. EndLine=20), while keeping substantial reads.
            if (
                matched.get("has_end_line")
                and shown_end is not None
                and total_lines is not None
                and shown_end < total_lines
                and shown_end < 60
            ):
                continue
            if fm.get("name") != matched["leaf"]:
                continue
            read_at_s = parse_rfc3339_s(obj.get("created_at"))
            if read_at_s is None:
                read_at_s = matched.get("call_created_at_s") or 0
            skill_key = matched["key"]
            read_skills[skill_key] = {
                "last_read_at_s": int(read_at_s),
                "read_version": fm.get("version"),
            }
            if prev_offset > 0:
                newly_committed.add(skill_key)
            changed = True

    return (changed, newly_committed)


def classify_skill_freshness(
    info: dict,
    entry: dict,
    prev_seen_sha: str | None,
) -> str:
    """Unified Case 1/2/3/4 predicate shared by Step C, v1->v2 migration, and --status."""
    read_ver = info.get("read_version")
    cur_ver = entry.get("version")
    prev_ver = entry.get("prev_version")
    cur_sha = entry.get("sha256")
    read_at = int(info.get("last_read_at_s") or 0)
    changed_at = int(entry.get("changed_at_s") or 0)
    obs = bool(entry.get("observed_change"))

    # Case 2: fresh read after a versioned bump (rollback-safe).
    if read_ver == cur_ver and prev_ver is not None and prev_ver != cur_ver and read_at >= changed_at:
        return "fresh"
    # Case 1: version mismatch (including one-sided None).
    if read_ver != cur_ver:
        return "stale"
    # Case 3: same-version content edit or digest changed after a ledger rebuild (conservative on tie).
    if (obs or (isinstance(prev_seen_sha, str) and prev_seen_sha != cur_sha)) and read_at <= changed_at:
        return "stale"
    # Case 4 (initial seed matching version) or Case 3 with read_at > changed_at.
    return "fresh"


def format_notice(triggered: list[dict]) -> str:
    has_followup = any(item.get("attempt") == 2 for item in triggered)
    header = (
        "[Skill update notice — final reminder] The following skill(s) you loaded earlier have been updated on disk:"
        if has_followup
        else "[Skill update notice] The following skill(s) you loaded earlier have been updated on disk:"
    )
    items = []
    for item in triggered:
        old_v = item["read_version"] or "unversioned"
        new_v = item["current_version"] or "unversioned"
        desc = f"{old_v} -> {new_v}" if old_v != new_v else f"{new_v} (content updated)"
        suffix = " [follow-up]" if item.get("attempt") == 2 else ""
        items.append(f"- {item['key']} ({desc}){suffix}: {item['path']}")
    return "\n".join(
        [
            header,
            *items,
            "Re-read each listed SKILL.md with read_file before continuing work that relies on it.",
        ]
    )


def emit_noop() -> int:
    sys.stdout.write("{}\n")
    return 0


def run_hook() -> int:
    raw_in = sys.stdin.buffer.read()
    if not raw_in:
        return emit_noop()
    try:
        payload = json.loads(raw_in.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        return emit_noop()
    if not isinstance(payload, dict):
        return emit_noop()

    invocation_num = payload.get("invocationNum")
    last_user_input = payload.get("lastUserInput")
    if (
        type(invocation_num) is int
        and invocation_num == 0
        and isinstance(last_user_input, str)
        and SKIP_CMD_RE.match(last_user_input.strip())
    ):
        return emit_noop()

    paths = get_paths()
    plugins_dir = paths["plugins_dir"]
    tracked_plugins = resolve_tracked_plugins(paths)
    transcript_path = resolve_transcript_path(payload)
    if transcript_path is None:
        return emit_noop()

    state_path, is_fallback = resolve_state_path(payload, paths["fallback_state_dir"])
    conv_lock_fd = acquire_conv_lock(state_path, is_fallback, paths["fallback_state_dir"])
    if conv_lock_fd is None:
        return emit_noop()
    try:
        state = load_state(state_path)
        raw_cwd = payload.get("cwd")
        payload_cwd = raw_cwd.strip() if isinstance(raw_cwd, str) and raw_cwd.strip() else None

        # Step A: incremental transcript scan FIRST (before drift check).
        scan_changed, newly_committed = scan_transcript(
            transcript_path, state, payload_cwd, plugins_dir, tracked_plugins
        )
        if newly_committed:
            merged_pending = sorted(set(state.get("pending_committed") or ()) | newly_committed)
            if merged_pending != state["pending_committed"]:
                state["pending_committed"] = merged_pending
                scan_changed = True

        if scan_changed:
            write_json_atomic(
                state_path,
                serialize_state(state),
                mode=0o600,
                dir_mode=0o700 if is_fallback else None,
            )
            if is_fallback:
                prune_fallback_dir(paths["fallback_state_dir"])

        # Step B: drift check & lazy reconcile (never evaluate triggers on stale ledger while busy).
        tracked_keys = tuple(state["read_skills"].keys())
        ledger = read_json_file(paths["ledger_path"])
        if has_drift(ledger, plugins_dir, tracked_plugins, tracked_keys):
            status, reconciled, _ = reconcile_ledger(
                paths,
                tracked_plugins,
                force=False,
                caller_holds_refresh_lock=False,
                nonblocking_refresh_lock=True,
                check_keys=tracked_keys,
            )
            if status == "busy":
                return emit_noop()
            ledger = reconciled

        if not valid_ledger(ledger):
            return emit_noop()

        # Step C: v1->v2 migration (only with valid ledger), pending_committed drain, and 2-notice pilot.
        assert ledger is not None
        ledger_skills: dict = ledger.get("skills") or {}
        read_skills: dict = state["read_skills"]
        verified: dict = state["verified_sha256"]
        notice_state: dict = state["notice_state"]
        legacy_notified: dict = {}
        eval_changed = False

        if state.get("schema_version") == 1:
            legacy_notified = dict(state.get("notified_sha256") or {})
            state["schema_version"] = CONV_STATE_SCHEMA_VERSION
            state.pop("notified_sha256", None)
            eval_changed = True
            for key, info in sorted(read_skills.items()):
                entry = ledger_skills.get(key)
                if not isinstance(entry, dict) or not isinstance(info, dict):
                    continue
                cur_sha = entry.get("sha256")
                if not isinstance(cur_sha, str):
                    continue
                leg_sha = legacy_notified.get(key)
                if classify_skill_freshness(info, entry, leg_sha) == "fresh":
                    verified[key] = cur_sha
                    notice_state.pop(key, None)
                elif leg_sha == cur_sha:
                    notice_state[key] = {
                        "sha256": cur_sha,
                        "count": 1,
                        "first_notice_mid_turn": None,
                        "legacy_unknown_delivery": True,
                    }

        pending_committed = state.get("pending_committed") or []
        if pending_committed:
            for key in pending_committed:
                entry = ledger_skills.get(key)
                info = read_skills.get(key)
                if not isinstance(entry, dict) or not isinstance(info, dict):
                    continue
                cur_sha = entry.get("sha256")
                if not isinstance(cur_sha, str):
                    continue
                ns = notice_state.get(key) if isinstance(notice_state.get(key), dict) else None
                prev_seen_sha = (
                    verified.get(key)
                    or (ns.get("sha256") if ns else None)
                    or legacy_notified.get(key)
                )
                if classify_skill_freshness(info, entry, prev_seen_sha) == "fresh":
                    if verified.get(key) != cur_sha or key in notice_state:
                        verified[key] = cur_sha
                        notice_state.pop(key, None)
                        eval_changed = True
            state["pending_committed"] = []
            eval_changed = True

        triggered: list[dict] = []
        for key in sorted(read_skills.keys()):
            entry = ledger_skills.get(key)
            if not isinstance(entry, dict):
                continue
            cur_sha = entry.get("sha256")
            if not isinstance(cur_sha, str) or verified.get(key) == cur_sha:
                continue
            info = read_skills.get(key)
            if not isinstance(info, dict):
                continue
            ns = notice_state.get(key) if isinstance(notice_state.get(key), dict) else None
            prev_seen_sha = (
                verified.get(key)
                or (ns.get("sha256") if ns else None)
                or legacy_notified.get(key)
            )
            if classify_skill_freshness(info, entry, prev_seen_sha) == "fresh":
                verified[key] = cur_sha
                notice_state.pop(key, None)
                eval_changed = True
                continue

            if ns is None or ns.get("sha256") != cur_sha:
                notice_state[key] = {
                    "sha256": cur_sha,
                    "count": 1,
                    "first_notice_mid_turn": (type(invocation_num) is int and invocation_num > 0),
                    "legacy_unknown_delivery": False,
                }
                eval_changed = True
                triggered.append(
                    {
                        "key": key,
                        "read_version": info.get("read_version"),
                        "current_version": entry.get("version"),
                        "path": entry.get("path") or str(skill_path_for(plugins_dir, key, tracked_plugins)),
                        "attempt": 1,
                    }
                )
            elif (
                ns.get("count", 0) == 1
                and (ns.get("first_notice_mid_turn") is True or ns.get("legacy_unknown_delivery") is True)
                and type(invocation_num) is int
                and invocation_num == 0
            ):
                ns["count"] = 2
                eval_changed = True
                triggered.append(
                    {
                        "key": key,
                        "read_version": info.get("read_version"),
                        "current_version": entry.get("version"),
                        "path": entry.get("path") or str(skill_path_for(plugins_dir, key, tracked_plugins)),
                        "attempt": 2,
                    }
                )

        if eval_changed:
            write_json_atomic(
                state_path,
                serialize_state(state),
                mode=0o600,
                dir_mode=0o700 if is_fallback else None,
            )
            if is_fallback:
                prune_fallback_dir(paths["fallback_state_dir"])

        if not triggered:
            return emit_noop()

        out = {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": format_notice(triggered),
                    }
                }
            ],
            "terminationBehavior": "",
        }
        sys.stdout.write(json.dumps(out) + "\n")
        return 0
    finally:
        try:
            os.close(conv_lock_fd)
        except OSError:
            pass


def run_status(hours: float) -> int:
    if not math.isfinite(hours) or hours <= 0:
        print(json.dumps({"error": "--hours must be a positive finite number", "status": "error"}), file=sys.stderr)
        return 2
    paths = get_paths()
    tracked_plugins = resolve_tracked_plugins(paths)
    ledger = read_json_file(paths["ledger_path"])
    ledger_ok = valid_ledger(ledger)
    ledger_skills: dict = (ledger.get("skills") or {}) if ledger_ok and ledger else {}
    drift = has_drift(ledger, paths["plugins_dir"], tracked_plugins, ledger_skills.keys()) if ledger_ok else True
    last_status = read_json_file(paths["status_path"])
    cutoff = max(0.0, time.time() - hours * 3600.0)

    recently_changed = sorted(
        key
        for key, entry in ledger_skills.items()
        if isinstance(entry, dict)
        and entry.get("observed_change") is True
        and int(entry.get("changed_at_s") or 0) >= cutoff
    )

    state_files: dict[str, Path] = {}
    brain_dir = paths["brain_dir"]
    if brain_dir.is_dir():
        try:
            for conv_dir in sorted(brain_dir.iterdir(), key=lambda p: p.name):
                if conv_dir.name.startswith(".") or not conv_dir.is_dir():
                    continue
                sf = conv_dir / "scratch" / ".skill_refresh_state.json"
                if sf.is_file():
                    state_files[conv_dir.name] = sf
        except OSError:
            pass
    fallback_dir = paths["fallback_state_dir"]
    if fallback_dir.is_dir():
        try:
            for entry in sorted(fallback_dir.iterdir(), key=lambda p: p.name):
                if entry.name.startswith(".") or entry.suffix != ".json" or not entry.is_file():
                    continue
                state_files.setdefault(entry.stem, entry)
        except OSError:
            pass

    sessions_observed = 0
    per_skill: dict[str, dict[str, int]] = {
        k: {
            "re_read_current": 0,
            "notified_pending_retry": 0,
            "reminders_exhausted": 0,
            "unnotified_stale": 0,
        }
        for k in recently_changed
    }

    for sf in state_files.values():
        try:
            if sf.stat().st_mtime < cutoff:
                continue
        except OSError:
            continue
        doc = read_json_file(sf)
        if not isinstance(doc, dict):
            continue
        sessions_observed += 1
        rs = doc.get("read_skills")
        if not isinstance(rs, dict):
            continue
        is_v2 = doc.get("schema_version") == CONV_STATE_SCHEMA_VERSION
        verified = doc.get("verified_sha256") if is_v2 and isinstance(doc.get("verified_sha256"), dict) else {}
        notice_map = doc.get("notice_state") if is_v2 and isinstance(doc.get("notice_state"), dict) else {}
        legacy_map = doc.get("notified_sha256") if not is_v2 and isinstance(doc.get("notified_sha256"), dict) else {}
        for key in recently_changed:
            info = rs.get(key)
            entry = ledger_skills.get(key)
            if not isinstance(info, dict) or not isinstance(entry, dict):
                continue
            cur_sha = entry.get("sha256")
            if not isinstance(cur_sha, str):
                continue
            ns = notice_map.get(key) if isinstance(notice_map.get(key), dict) else None
            prev_seen = verified.get(key) if is_v2 else legacy_map.get(key)
            if not prev_seen and ns:
                prev_seen = ns.get("sha256")
            if verified.get(key) == cur_sha or classify_skill_freshness(info, entry, prev_seen) == "fresh":
                per_skill[key]["re_read_current"] += 1
            elif is_v2 and ns is not None and ns.get("sha256") == cur_sha:
                if ns.get("count", 0) == 1 and (
                    ns.get("first_notice_mid_turn") is True or ns.get("legacy_unknown_delivery") is True
                ):
                    per_skill[key]["notified_pending_retry"] += 1
                else:
                    per_skill[key]["reminders_exhausted"] += 1
            elif not is_v2 and legacy_map.get(key) == cur_sha:
                per_skill[key]["notified_pending_retry"] += 1
            else:
                per_skill[key]["unnotified_stale"] += 1

    print(
        json.dumps(
            {
                "last_gate_status": last_status.get("status") if isinstance(last_status, dict) else None,
                "ledger_has_drift": drift,
                "ledger_skill_count": len(ledger_skills),
                "ledger_valid": ledger_ok,
                "per_skill": per_skill,
                "recently_changed_skills": recently_changed,
                "recently_observed_window_hours": hours,
                "sessions_observed": sessions_observed,
                "tracked_plugins": list(tracked_plugins),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reconcile", action="store_true", help="update global skill-versions ledger and exit")
    mode.add_argument("--status", action="store_true", help="read-only summary of ledger and recently observed sessions")
    parser.add_argument("--force", action="store_true", help="reconcile only: rescan all skills even if mtimes match")
    parser.add_argument(
        "--caller-holds-refresh-lock",
        action="store_true",
        help="reconcile only: skip acquiring LOCK_SH on .refresh.lock (only when caller holds LOCK_EX)",
    )
    parser.add_argument(
        "--plugins",
        default=None,
        help="reconcile only: comma-separated list of adopted plugin names",
    )
    parser.add_argument(
        "--hours",
        type=float,
        default=None,
        help="status only: lookback window in hours (default: 6)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args:
        parsed = parse_args(args)
        if parsed.status:
            if parsed.force or parsed.caller_holds_refresh_lock or parsed.plugins is not None:
                print(
                    json.dumps({"error": "--status cannot be combined with reconcile flags", "status": "error"}),
                    file=sys.stderr,
                )
                return 2
            return run_status(6.0 if parsed.hours is None else parsed.hours)
        if not parsed.reconcile:
            print(
                json.dumps({"error": "specify --reconcile or --status for CLI mode", "status": "error"}),
                file=sys.stderr,
            )
            return 2
        if parsed.hours is not None:
            print(
                json.dumps({"error": "--hours is only valid with --status", "status": "error"}),
                file=sys.stderr,
            )
            return 2
        cli_plugins = (
            [p.strip() for p in parsed.plugins.split(",") if p.strip()]
            if parsed.plugins is not None
            else None
        )
        paths = get_paths()
        tracked_plugins = resolve_tracked_plugins(paths, cli_plugins=cli_plugins)
        status, ledger, changed_skills = reconcile_ledger(
            paths,
            tracked_plugins,
            force=parsed.force,
            caller_holds_refresh_lock=parsed.caller_holds_refresh_lock,
            nonblocking_refresh_lock=False,
        )
        if status != "ok" or ledger is None:
            print(json.dumps({"changed_skills": [], "status": status}, sort_keys=True))
            return 1
        print(
            json.dumps(
                {
                    "changed_skills": changed_skills,
                    "skill_count": len(ledger.get("skills") or {}),
                    "skills": {
                        k: v.get("version")
                        for k, v in sorted((ledger.get("skills") or {}).items())
                    },
                    "status": "ok",
                },
                sort_keys=True,
            )
        )
        return 0

    try:
        return run_hook()
    except Exception:
        return emit_noop()


if __name__ == "__main__":
    raise SystemExit(main())
