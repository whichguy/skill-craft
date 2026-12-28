#!/usr/bin/env python3
"""Refresh and verify installed skill-craft & shiploop plugins across hosts after a release.

Reads public plugins from catalog/plugins.json and refreshes `skill-craft` before
`shiploop` so upgrading from a pre-split `skill-craft` never exposes duplicate
skills across flat-namespace hosts.

For each plugin:
  - Claude Code: `claude plugin marketplace update <mp>`, then `update` if
    installed or `install <id> --scope user` if absent.
  - Codex: check live processes under cache/marketplace dirs, run
    `codex plugin marketplace upgrade <mp>`, and `codex plugin add <id>` for any
    plugin not yet installed. Verify ShipLoop has retired its old Codex hooks
    before adding the Codex-only hook companion. Hook approval stays in Codex.
  - Antigravity: check live processes under `<ANTIGRAVITY_PLUGINS_DIR>/<plugin>`,
    then `agy plugin install <antigravity-source-base>/<plugin>`.
  - Grok (when installed or requested): check live processes under
    `<GROK_CONFIG_DIR>/installed-plugins/*`, run `grok plugin marketplace update <mp>`,
    then `update` if installed or `install <plugin> --trust` if absent.
  - Cursor: verifies no shadowing `<CURSOR_CONFIG_DIR>/plugins/local/<plugin>`
    copy exists and confirms Claude Code's `installed_plugins.json` carries the
    expected `<plugin>@<mp>` version for Cursor's automatic import.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys

DEFAULT_MARKETPLACE = "whichguy"
DEFAULT_ANTIGRAVITY_SOURCE_BASE = "https://github.com/whichguy/skill-craft/tree/main/plugins"
ALL_HOSTS = ("claude", "codex", "antigravity", "grok", "cursor")
REQUIRED_ALL_HOSTS = frozenset({"claude", "codex", "antigravity"})
FRONT_VERSION = re.compile(r"\A---\n(?:(?!---\n).*\n)*?version:[ \t]*(\S+)[ \t]*\n")
IGNORED_TREE_DIRS = frozenset({"__pycache__", ".ruff_cache", ".git"})
IGNORED_TREE_FILES = frozenset({".DS_Store"})
CODEX_HOOKS_PLUGIN = "shiploop-hooks"
ANTIGRAVITY_QC_PLUGIN = "question-cards-ui"
CODEX_MANIFEST = ".codex-plugin/plugin.json"
CODEX_HOOKS = "hooks/codex.json"
CODEX_HOOK_VERSION_MARKER = ".codex-plugin/shiploop-hooks-version"
SHIPLOOP_CLI = "skills/shiploop/scripts/shiploop"
# Keep this aligned with the version-name rule in shiploop_hook_runtime_cli.py.
CODEX_CACHE_VERSION = re.compile(r"\d+\.\d+\.\d+(?:[-+][\w.+-]+)?")


class RefreshError(Exception):
    pass


def card_version(card_path: Path) -> str | None:
    try:
        text = card_path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = FRONT_VERSION.match(text)
    return match.group(1) if match else None


def ordered_catalog_plugins(catalog: dict, selected: list[str] | None) -> list[dict]:
    plugins = catalog.get("plugins") or []
    by_name = {p["name"]: p for p in plugins if isinstance(p, dict) and p.get("name")}
    if selected:
        unknown = [n for n in selected if n not in by_name]
        if unknown:
            raise RefreshError(f"unknown plugin(s) in --plugin: {', '.join(unknown)}")
        names = list(dict.fromkeys(selected))
    else:
        names = list(by_name.keys())
    # Refresh skill-craft before shiploop so pre-split 4.x installs drop moved skills first.
    names.sort(key=lambda n: (0 if n == "skill-craft" else 1, n))
    return [by_name[n] for n in names]


def expected_release(repo: Path, *, allow_unreleased: bool, selected_plugins: list[str] | None = None) -> dict:
    repo = repo.resolve(strict=True)
    catalog_path = repo / "catalog" / "plugins.json"
    if not catalog_path.is_file():
        raise RefreshError(f"missing {catalog_path}")
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RefreshError(f"unreadable {catalog_path}: {exc}") from exc

    changes_dir = repo / "changes"
    pending = sorted(
        str(p.relative_to(repo))
        for p in (changes_dir.glob("*/*.md") if changes_dir.is_dir() else ())
    )
    if pending and not allow_unreleased:
        raise RefreshError(
            "pending unreleased change notes in checkout (pass --allow-unreleased to override): "
            + ", ".join(pending)
        )

    sync_script = repo / "scripts" / "sync-plugin-views.sh"
    if sync_script.is_file() and not allow_unreleased:
        sync_check = subprocess.run(
            ["bash", str(sync_script), "--check"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if sync_check.returncode != 0:
            detail = (sync_check.stderr or sync_check.stdout).strip()
            raise RefreshError(
                f"release output is out of sync with source (pass --allow-unreleased to override): {detail}"
            )

    hooks_catalog = repo / "catalog" / "shiploop-hooks.json"
    has_companion = hooks_catalog.is_file()
    if has_companion:
        try:
            hooks_version = json.loads(hooks_catalog.read_text(encoding="utf-8"))["version"]
        except (KeyError, TypeError, ValueError) as exc:
            raise RefreshError(f"invalid {hooks_catalog}: {exc}") from exc
        catalog["plugins"] = [*catalog["plugins"], {"name": CODEX_HOOKS_PLUGIN, "version": hooks_version}]
    qc_catalog = repo / "catalog" / "question-cards-ui.json"
    has_qc_companion = qc_catalog.is_file()
    if has_qc_companion:
        try:
            qc_version = json.loads(qc_catalog.read_text(encoding="utf-8"))["version"]
        except (KeyError, TypeError, ValueError) as exc:
            raise RefreshError(f"invalid {qc_catalog}: {exc}") from exc
        if (repo / "plugins" / ANTIGRAVITY_QC_PLUGIN).is_dir() or not allow_unreleased:
            catalog["plugins"] = [*catalog["plugins"], {"name": ANTIGRAVITY_QC_PLUGIN, "version": qc_version}]
    chosen = ordered_catalog_plugins(catalog, selected_plugins)
    codex_pair = {"shiploop", CODEX_HOOKS_PLUGIN} if has_companion else set()
    target_names = {p["name"] for p in chosen}
    candidates = ordered_catalog_plugins(catalog, None)
    plugins_expected: list[dict] = []
    for p in candidates:
        pname = p["name"]
        pver = p.get("version")
        if not isinstance(pver, str) or not pver.strip():
            raise RefreshError(f"catalog/plugins.json plugin {pname!r} has no version")
        released_skills_root = repo / "plugins" / pname / "skills"
        skills_root = released_skills_root if released_skills_root.is_dir() else (repo / "skills")
        skill_versions: dict[str, str] = {}
        for leaf in sorted(p.get("skills") or []):
            card = skills_root / leaf / "SKILL.md"
            ver = card_version(card)
            if not ver:
                raise RefreshError(f"missing frontmatter version in {card.relative_to(repo)}")
            skill_versions[leaf] = ver
        if not skill_versions and pname not in (CODEX_HOOKS_PLUGIN, ANTIGRAVITY_QC_PLUGIN):
            raise RefreshError(f"no skills found for plugin {pname!r}")
        has_antigravity_hooks = any(
            (repo / "skills" / leaf / "host-hooks.json").is_file()
            and any(
                "antigravity" in (h.get("hosts") or [])
                for h in (json.loads((repo / "skills" / leaf / "host-hooks.json").read_text(encoding="utf-8")).get("hooks") or [])
                if isinstance(h, dict)
            )
            for leaf in skill_versions
        )
        plugins_expected.append({
            "plugin": pname,
            "plugin_version": pver,
            "skill_count": len(skill_versions),
            "skill_versions": skill_versions,
            "shiploop_version": skill_versions.get("shiploop"),
            "released_skills_root": str(skills_root),
            "has_antigravity_hooks": has_antigravity_hooks,
            "package_dir": repo / "plugins" / pname,
        })

    return {
        "repo": str(repo),
        "plugins": [p for p in plugins_expected if p["plugin"] in target_names],
        "all_plugins": plugins_expected,
        "codex_pair": [p for p in plugins_expected if p["plugin"] in codex_pair],
    }


def resolve_bin(host: str, env: dict[str, str]) -> str | None:
    env_keys = {
        "claude": "CLAUDE_BIN",
        "codex": "CODEX_BIN",
        "antigravity": "AGY_BIN",
        "grok": "GROK_BIN",
    }
    default_names = {
        "claude": "claude",
        "codex": "codex",
        "antigravity": "agy",
        "grok": "grok",
    }
    override = env.get(env_keys[host], "").strip()
    if override:
        return override if (os.path.isfile(override) and os.access(override, os.X_OK)) else shutil.which(override, path=env.get("PATH"))
    return shutil.which(default_names[host], path=env.get("PATH"))


def read_process_lines(env: dict[str, str]) -> list[tuple[int, str]]:
    ps_file = env.get("RELEASE_REFRESH_PS_FILE", "").strip()
    if ps_file:
        try:
            raw = Path(ps_file).read_text(encoding="utf-8")
        except OSError as exc:
            raise RefreshError("cannot establish live plugin process state from the requested process snapshot") from exc
    else:
        try:
            done = subprocess.run(
                ["ps", "-ax", "-ww", "-o", "pid=,command="],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RefreshError(f"cannot establish live plugin process state: {exc}") from exc
        if done.returncode != 0:
            raise RefreshError(f"cannot establish live plugin process state (ps exit {done.returncode})")
        raw = done.stdout
    rows: list[tuple[int, str]] = []
    self_pid = os.getpid()
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2:
            continue
        try:
            pid = int(parts[0])
        except ValueError:
            continue
        if pid == self_pid:
            continue
        rows.append((pid, parts[1]))
    return rows


def live_processes_under(prefixes: list[Path], env: dict[str, str]) -> list[dict]:
    candidates: set[str] = set()
    for prefix in prefixes:
        candidates.add(str(prefix))
        try:
            candidates.add(str(prefix.resolve()))
        except OSError:
            pass
    patterns = [
        re.compile(r"(?<![\w/.-])" + re.escape(cand.rstrip("/")) + r"(?:/|[\s\"']|$)")
        for cand in sorted(candidates)
        if cand
    ]
    hits: list[dict] = []
    for pid, command in read_process_lines(env):
        if any(pat.search(command) for pat in patterns):
            hits.append({"pid": pid, "command": command[:240]})
    return hits


def live_grok_processes(grok_dir: Path, plugin_names: list[str], env: dict[str, str]) -> list[dict]:
    installed_dir = grok_dir / "installed-plugins"
    cands = {str(installed_dir)}
    try:
        cands.add(str(installed_dir.resolve()))
    except OSError:
        pass
    names = sorted(set(plugin_names) | {"skill-craft", "shiploop"})
    name_pat = "(?:" + "|".join(re.escape(n) for n in names) + ")"
    patterns = [
        re.compile(r"(?<![\w/.-])" + re.escape(base.rstrip("/")) + rf"/{name_pat}(?:-[A-Za-z0-9._-]+)?(?:/|[\s\"']|$)")
        for base in sorted(cands)
    ]
    hits: list[dict] = []
    for pid, command in read_process_lines(env):
        if any(pat.search(command) for pat in patterns):
            hits.append({"pid": pid, "command": command[:240]})
    return hits


def run_cmd(
    argv: list[str], *, env: dict[str, str], timeout: float, umask: int | None = None,
) -> subprocess.CompletedProcess[str]:
    try:
        kwargs = {}
        if umask is not None:
            if os.name != "posix" or not 0 <= umask <= 0o777:
                raise RefreshError("a child umask requires a POSIX host and a valid permission mask")
            kwargs["umask"] = umask
        done = subprocess.run(
            argv, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, **kwargs,
        )
    except subprocess.TimeoutExpired as exc:
        raise RefreshError(f"command timed out after {timeout}s: {' '.join(argv)}") from exc
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()
        raise RefreshError(f"command failed ({done.returncode}): {' '.join(argv)}\n{detail}")
    return done


def _collect_skill_digests(skill_dir: Path, *, strict: bool = False) -> tuple[dict[str, str], list[str]]:
    digests: dict[str, str] = {}
    symlinks: list[str] = []

    def walk(directory: Path) -> None:
        for entry in sorted(directory.iterdir(), key=lambda p: p.name):
            rel = entry.relative_to(skill_dir).as_posix()
            if entry.is_symlink():
                symlinks.append(rel)
            elif entry.is_dir():
                if strict or entry.name not in IGNORED_TREE_DIRS:
                    walk(entry)
            elif entry.is_file():
                if not strict and (entry.name in IGNORED_TREE_FILES or entry.name.endswith(".pyc")):
                    continue
                digests[rel] = hashlib.sha256(entry.read_bytes()).hexdigest()

    if skill_dir.is_dir():
        walk(skill_dir)
    return digests, symlinks


def verify_installed_tree(package_dir: Path, exp: dict) -> dict:
    skills_dir = package_dir / "skills"
    if not skills_dir.is_dir():
        return {"ok": False, "path": str(package_dir), "error": f"missing skills/ directory in {package_dir}"}
    found_versions: dict[str, str | None] = {}
    for entry in sorted(skills_dir.iterdir()):
        card = entry / "SKILL.md"
        if entry.is_dir() and card.is_file():
            found_versions[entry.name] = card_version(card)
    expected_versions: dict[str, str] = exp["skill_versions"]
    missing = sorted(set(expected_versions) - set(found_versions))
    extra = sorted(set(found_versions) - set(expected_versions))
    mismatched = {
        leaf: {"expected": expected_versions[leaf], "installed": found_versions[leaf]}
        for leaf in sorted(set(expected_versions) & set(found_versions))
        if found_versions[leaf] != expected_versions[leaf]
    }

    missing_files: list[str] = []
    extra_files: list[str] = []
    differing_files: list[str] = []
    released_root_raw = exp.get("released_skills_root")
    if isinstance(released_root_raw, str) and released_root_raw:
        released_root = Path(released_root_raw)
        if released_root.is_dir():
            for leaf in sorted(set(expected_versions) & set(found_versions)):
                want_files, _ = _collect_skill_digests(released_root / leaf)
                got_files, got_links = _collect_skill_digests(skills_dir / leaf)
                for rel in got_links:
                    differing_files.append(f"{leaf}/{rel} (symlink)")
                for rel in sorted(set(want_files) - set(got_files)):
                    missing_files.append(f"{leaf}/{rel}")
                for rel in sorted(set(got_files) - set(want_files)):
                    extra_files.append(f"{leaf}/{rel}")
                for rel in sorted(set(want_files) & set(got_files)):
                    if want_files[rel] != got_files[rel]:
                        differing_files.append(f"{leaf}/{rel}")

    byte_mismatches: dict[str, list[str]] = {}
    if missing_files:
        byte_mismatches["missing"] = missing_files
    if extra_files:
        byte_mismatches["extra"] = extra_files
    if differing_files:
        byte_mismatches["differing"] = differing_files

    want_shiploop = exp.get("shiploop_version")
    shiploop_installed = found_versions.get("shiploop")
    ok = (
        not missing
        and not extra
        and not mismatched
        and not byte_mismatches
        and (want_shiploop is None or shiploop_installed == want_shiploop)
    )
    result: dict = {
        "ok": ok,
        "path": str(package_dir),
        "skill_count": len(found_versions),
    }
    if want_shiploop is not None:
        result["shiploop_version"] = shiploop_installed
    if missing:
        result["missing_skills"] = missing
    if extra:
        result["extra_skills"] = extra
    if mismatched:
        result["version_mismatches"] = mismatched
    if byte_mismatches:
        result["byte_mismatches"] = byte_mismatches
    return result


def codex_hook_payload(package_dir: Path, *, companion_version: str | None) -> dict[str, str]:
    if package_dir.is_symlink() or not package_dir.is_dir():
        raise RefreshError(f"missing or symlinked Codex package directory {package_dir}")
    companion = companion_version is None
    paths = (CODEX_MANIFEST, CODEX_HOOKS) if companion else (CODEX_MANIFEST, CODEX_HOOKS, CODEX_HOOK_VERSION_MARKER)
    assets = {}
    for rel in paths:
        asset = package_dir / rel
        if asset.parent.is_symlink() or asset.is_symlink() or not asset.is_file():
            raise RefreshError(f"missing or symlinked Codex hook asset {asset}")
        assets[rel] = asset.read_bytes()
    try:
        manifest = json.loads(assets[CODEX_MANIFEST])
        hooks = json.loads(assets[CODEX_HOOKS])["hooks"]
        if manifest["hooks"] != f"./{CODEX_HOOKS}" or not isinstance(hooks, dict) or bool(hooks) != companion:
            raise ValueError("unexpected hook registration")
    except (KeyError, TypeError, ValueError) as exc:
        raise RefreshError(f"invalid Codex hook declaration in {package_dir}: {exc}") from exc
    if not companion:
        if assets[CODEX_HOOK_VERSION_MARKER] != f"{companion_version}\n".encode():
            raise RefreshError(
                f"{package_dir / CODEX_HOOK_VERSION_MARKER} must contain companion version {companion_version} and a newline"
            )
        return {rel: hashlib.sha256(content).hexdigest() for rel, content in assets.items()}
    digests, symlinks = _collect_skill_digests(package_dir, strict=True)
    if symlinks:
        raise RefreshError(f"symlinked files in Codex hook payload {package_dir}: {', '.join(symlinks)}")
    if any(Path(rel).name == "SKILL.md" for rel in digests):
        raise RefreshError(f"unexpected skill in Codex hook companion {package_dir}")
    return {rel: f"{digest}:{(package_dir / rel).stat().st_mode & 0o111:o}" for rel, digest in digests.items()}


def verify_codex_tree(package_dir: Path, exp: dict) -> dict:
    if exp["plugin"] == CODEX_HOOKS_PLUGIN:
        tree = {"ok": True, "path": str(package_dir), "skill_count": 0}
    else:
        tree = verify_installed_tree(package_dir, exp)
    wanted = exp.get("codex_hook_payload")
    if wanted is None:
        return tree
    try:
        actual = codex_hook_payload(package_dir, companion_version=exp["codex_companion_version"])
    except RefreshError as exc:
        tree.update(ok=False, hook_payload_error=str(exc))
        return tree
    mismatches = {
        "missing": sorted(wanted.keys() - actual.keys()),
        "extra": sorted(actual.keys() - wanted.keys()),
        "differing": sorted(rel for rel in wanted.keys() & actual.keys() if wanted[rel] != actual[rel]),
    }
    if any(mismatches.values()):
        tree.update(ok=False, hook_payload_mismatches={k: v for k, v in mismatches.items() if v})
    return tree


def repair_codex_hook_modes(expected: dict, env: dict[str, str]) -> list[str]:
    """Opt-in repair of execute bits on byte-identical hook files in private roots."""
    home = codex_home_dir(env).resolve(strict=True)
    candidates = (
        (
            home / "plugins" / "cache" / DEFAULT_MARKETPLACE / CODEX_HOOKS_PLUGIN,
            lambda exp: home / "plugins" / "cache" / DEFAULT_MARKETPLACE / CODEX_HOOKS_PLUGIN
            / exp["plugin_version"],
        ),
        (
            home / ".tmp" / "marketplaces" / DEFAULT_MARKETPLACE / "plugins",
            lambda exp: home / ".tmp" / "marketplaces" / DEFAULT_MARKETPLACE / "plugins" / CODEX_HOOKS_PLUGIN,
        ),
    )
    wanted_plugins = [
        exp for exp in expected["plugins"] if exp["plugin"] == CODEX_HOOKS_PLUGIN
    ]
    if not wanted_plugins:
        return []
    changes: list[tuple[int, str, int]] = []
    with ExitStack() as descriptors:
        for root, package_for in candidates:
            if not root.exists():
                continue
            if root.is_symlink() or root.resolve(strict=True) != root or not root.is_dir():
                raise RefreshError(f"refusing executable-mode repair outside a direct Codex plugin root: {root}")
            if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
                raise RefreshError(f"refusing executable-mode repair outside a private user-owned root: {root}")
            for exp in wanted_plugins:
                package = package_for(exp)
                if not package.exists():
                    continue
                if package.is_symlink() or package.resolve(strict=True) != package:
                    raise RefreshError(f"refusing executable-mode repair through a linked plugin path: {package}")
                if package.stat().st_uid != os.getuid() or package.stat().st_mode & 0o077:
                    raise RefreshError(f"refusing executable-mode repair outside a private user-owned package: {package}")
                source = exp["package_dir"].resolve(strict=True)
                wanted = codex_hook_payload(source, companion_version=None)
                actual = codex_hook_payload(package, companion_version=None)
                if wanted.keys() != actual.keys():
                    raise RefreshError(f"refusing executable-mode repair on a partial Codex hook payload: {package}")
                for rel, source_value in wanted.items():
                    source_digest, source_exec = source_value.rsplit(":", 1)
                    actual_digest, actual_exec = actual[rel].rsplit(":", 1)
                    if actual_digest != source_digest:
                        raise RefreshError(f"refusing executable-mode repair on changed hook bytes: {package / rel}")
                    if source_exec == actual_exec:
                        continue
                    if (source_exec, actual_exec) != ("111", "100"):
                        raise RefreshError(f"refusing executable-mode repair on unexpected mode mismatch: {package / rel}")
                    target = package / rel
                    if target.is_symlink() or target.resolve(strict=True) != target:
                        raise RefreshError(f"refusing executable-mode repair on linked or special file: {target}")
                    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
                    try:
                        fd = os.open(target, flags)
                    except OSError as exc:
                        raise RefreshError(f"refusing executable-mode repair on unsafe hook file {target}: {exc}") from exc
                    descriptors.callback(os.close, fd)
                    st = os.fstat(fd)
                    if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1
                            or st.st_mode & 0o077 or stat.S_IMODE(st.st_mode) != 0o700):
                        raise RefreshError(f"refusing executable-mode repair on shared or unexpected mode: {target}")
                    digest = hashlib.sha256()
                    while chunk := os.read(fd, 1024 * 1024):
                        digest.update(chunk)
                    if digest.hexdigest() != source_digest:
                        raise RefreshError(f"refusing executable-mode repair on changed hook bytes: {target}")
                    changes.append((fd, str(target), stat.S_IMODE(st.st_mode) | 0o011))
        # Validate all descriptors before changing any file, then chmod by descriptor.
        for fd, target, mode in changes:
            st = os.fstat(fd)
            if (not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_nlink != 1
                    or stat.S_IMODE(st.st_mode) != 0o700 or mode != stat.S_IMODE(st.st_mode) | 0o011):
                raise RefreshError(f"Codex hook file changed during mode repair preflight: {target}")
        try:
            for fd, _, mode in changes:
                os.fchmod(fd, mode)
        except OSError as exc:
            raise RefreshError(f"Codex hook executable-mode repair failed: {exc}") from exc
    return [target for _, target, _ in changes]


def verify_codex_main_runtime(cache_path: Path) -> None:
    versions = sorted(
        entry.name for entry in cache_path.parent.iterdir() if CODEX_CACHE_VERSION.fullmatch(entry.name)
    ) if cache_path.parent.is_dir() else []
    if versions != [cache_path.name]:
        raise RefreshError(
            f"Codex ShipLoop cache at {cache_path.parent} requires exactly the active version "
            f"{cache_path.name}; found {', '.join(versions) or 'none'}"
        )
    cli = cache_path / SHIPLOOP_CLI
    try:
        contained = cli.resolve() == cli
    except RuntimeError:
        contained = False
    if not contained or not cli.is_file() or not os.access(cli, os.X_OK):
        raise RefreshError(f"Codex ShipLoop cache requires a contained executable CLI at {cli}")


def home_dir(env: dict[str, str]) -> Path:
    return Path(env.get("HOME") or str(Path.home()))


def claude_config_dir(env: dict[str, str]) -> Path:
    return Path(env.get("CLAUDE_CONFIG_DIR") or str(home_dir(env) / ".claude"))


def codex_home_dir(env: dict[str, str]) -> Path:
    return Path(env.get("CODEX_HOME") or str(home_dir(env) / ".codex"))


def antigravity_plugins_dir(env: dict[str, str]) -> Path:
    return Path(env.get("ANTIGRAVITY_PLUGINS_DIR") or str(home_dir(env) / ".gemini" / "config" / "plugins"))


def grok_config_dir(env: dict[str, str]) -> Path:
    return Path(env.get("GROK_CONFIG_DIR") or str(home_dir(env) / ".grok"))


def cursor_config_dir(env: dict[str, str]) -> Path:
    return Path(env.get("CURSOR_CONFIG_DIR") or str(home_dir(env) / ".cursor"))


def _claude_rows(binary: str, env: dict[str, str], timeout: float) -> list[dict]:
    done = run_cmd([binary, "plugin", "list", "--json"], env=env, timeout=timeout)
    try:
        parsed = json.loads(done.stdout)
    except ValueError as exc:
        raise RefreshError(f"claude plugin list --json returned invalid JSON: {exc}") from exc
    rows = parsed.get("plugins", []) if isinstance(parsed, dict) else parsed
    if not isinstance(rows, list):
        raise RefreshError("claude plugin list --json returned unexpected shape")
    return [r for r in rows if isinstance(r, dict)]


def readback_claude(binary: str, marketplace: str, expected: dict, env: dict[str, str], timeout: float) -> dict:
    rows = _claude_rows(binary, env, timeout)
    per_plugin: dict[str, dict] = {}
    all_ok = True
    errors: list[str] = []
    for exp in expected["plugins"]:
        pname = exp["plugin"]
        plugin_id = f"{pname}@{marketplace}"
        matches = [r for r in rows if r.get("id") == plugin_id]
        if len(matches) != 1:
            all_ok = False
            msg = f"expected 1 {plugin_id} entry in claude plugin list, found {len(matches)}"
            errors.append(msg)
            per_plugin[pname] = {"status": "failed", "error": msg}
            continue
        row = matches[0]
        version = row.get("version")
        enabled = bool(row.get("enabled"))
        install_path = Path(row["installPath"]) if isinstance(row.get("installPath"), str) and row["installPath"] else (
            claude_config_dir(env) / "plugins" / "cache" / marketplace / pname / str(version or "")
        )
        if exp["plugin"] == ANTIGRAVITY_QC_PLUGIN:
            expected_tree = exp["package_dir"]
            if expected_tree.is_dir():
                def _snap(root_dir: Path) -> dict[str, tuple[bool, bytes]]:
                    snap: dict[str, tuple[bool, bytes]] = {}
                    for item in sorted(root_dir.rglob("*")):
                        if item.is_symlink():
                            raise ValueError(f"symlink in {item}")
                        if item.is_file():
                            rel = item.relative_to(root_dir).as_posix()
                            snap[rel] = (bool(item.stat().st_mode & stat.S_IXUSR), item.read_bytes())
                    return snap
                try:
                    tree_ok = install_path.is_dir() and _snap(install_path) == _snap(expected_tree)
                except (OSError, ValueError):
                    tree_ok = False
            else:
                tree_ok = install_path.is_dir()
            tree = {"ok": tree_ok, "skill_count": 0}
            hooks_ok = not listed_hooks and not (install_path / "hooks.json").exists()
            skills_listed_ok = not listed_skills
            mcp_listed = sorted(row.get("mcpServers") or [])
            mcp_ok = mcp_listed == ["cards"] and (install_path / "mcp_config.json").is_file()
            ok = enabled and version == exp["plugin_version"] and tree_ok and hooks_ok and skills_listed_ok and mcp_ok
            entry = {
                "status": "ok" if ok else "failed",
                "name": pname,
                "enabled": enabled,
                "version": version,
                "skill_count": 0,
                "hooks": listed_hooks,
                "mcpServers": mcp_listed,
                "tree": tree,
            }
            if not ok:
                all_ok = False
                if not enabled:
                    entry["error"] = f"{pname} is disabled in Antigravity"
                elif version != exp["plugin_version"]:
                    entry["error"] = f"Antigravity has {pname} {version!r}, expected {exp['plugin_version']!r}"
                elif not mcp_ok:
                    entry["error"] = f"Antigravity {pname} is missing mcp_config.json or mcpServers ['cards']"
                elif not hooks_ok or not skills_listed_ok:
                    entry["error"] = f"Antigravity {pname} must have no skills or hooks"
                else:
                    entry["error"] = f"Antigravity installed {pname} payload does not match release"
                errors.append(entry["error"])
            per_plugin[pname] = entry
            continue
        tree = verify_installed_tree(install_path, exp)
        ok = enabled and version == exp["plugin_version"] and tree["ok"]
        entry = {
            "status": "ok" if ok else "failed",
            "plugin_id": plugin_id,
            "enabled": enabled,
            "version": version,
            "skill_count": tree.get("skill_count"),
            "tree": tree,
        }
        if exp.get("shiploop_version") is not None:
            entry["shiploop_version"] = tree.get("shiploop_version")
        if not ok:
            all_ok = False
            if not enabled:
                entry["error"] = f"{plugin_id} is disabled in Claude Code"
            elif version != exp["plugin_version"]:
                entry["error"] = f"Claude Code has {plugin_id} {version!r}, expected {exp['plugin_version']!r}"
            else:
                entry["error"] = f"Claude Code installed {pname} skill tree does not match release"
            errors.append(entry["error"])
        per_plugin[pname] = entry
    out = {
        "status": "ok" if all_ok else "failed",
        "plugins": per_plugin,
        "note": "Restart open Claude Code sessions to load updated plugin hooks and skills.",
    }
    if errors:
        out["error"] = "; ".join(errors)
    return out


def _codex_rows(binary: str, marketplace: str, env: dict[str, str], timeout: float) -> tuple[list[dict], list[dict]]:
    done = run_cmd([binary, "plugin", "list", "--marketplace", marketplace, "--json"], env=env, timeout=timeout)
    try:
        parsed = json.loads(done.stdout)
    except ValueError as exc:
        raise RefreshError(f"codex plugin list --json returned invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RefreshError("codex plugin list --json returned unexpected shape")
    installed = [r for r in (parsed.get("installed") or []) if isinstance(r, dict)]
    available = [r for r in (parsed.get("available") or []) if isinstance(r, dict)]
    return installed, available


def readback_codex(binary: str, marketplace: str, expected: dict, env: dict[str, str], timeout: float) -> dict:
    installed_rows, _ = _codex_rows(binary, marketplace, env, timeout)
    per_plugin: dict[str, dict] = {}
    all_ok = True
    errors: list[str] = []
    for exp in expected["plugins"]:
        pname = exp["plugin"]
        plugin_id = f"{pname}@{marketplace}"
        matches = [r for r in installed_rows if r.get("pluginId") == plugin_id or r.get("name") == pname]
        if len(matches) != 1:
            all_ok = False
            msg = f"expected 1 {plugin_id} entry in codex plugin list, found {len(matches)}"
            errors.append(msg)
            per_plugin[pname] = {"status": "failed", "error": msg}
            continue
        row = matches[0]
        version = row.get("version")
        enabled = bool(row.get("installed")) and bool(row.get("enabled", True))
        candidates: list[Path] = []
        cache_path = codex_home_dir(env).resolve() / "plugins" / "cache" / marketplace / pname / str(version or "")
        if cache_path.is_dir() or exp.get("codex_hook_payload") is not None:
            candidates.append(cache_path)
        src = row.get("source")
        if isinstance(src, dict) and isinstance(src.get("path"), str) and Path(src["path"]).is_dir():
            src_path = Path(src["path"])
            if src_path not in candidates:
                candidates.append(src_path)
        if not candidates:
            candidates.append(cache_path)
        trees = [verify_codex_tree(p, exp) for p in candidates]
        if exp.get("codex_companion_version") is not None:
            try:
                verify_codex_main_runtime(cache_path)
            except (RefreshError, OSError) as exc:
                trees[0].update(ok=False, codex_runtime_error=str(exc))
        trees_ok = all(t["ok"] for t in trees)
        ok = enabled and version == exp["plugin_version"] and trees_ok
        primary = trees[0]
        entry = {
            "status": "ok" if ok else "failed",
            "plugin_id": plugin_id,
            "enabled": enabled,
            "version": version,
            "skill_count": primary.get("skill_count"),
            "trees": trees,
        }
        if exp.get("shiploop_version") is not None:
            entry["shiploop_version"] = primary.get("shiploop_version")
        if not ok:
            all_ok = False
            if not enabled:
                entry["error"] = f"{plugin_id} is not enabled in Codex"
            elif version != exp["plugin_version"]:
                entry["error"] = f"Codex has {plugin_id} {version!r}, expected {exp['plugin_version']!r}"
            else:
                entry["error"] = f"Codex installed {pname} payload does not match release"
            errors.append(entry["error"])
        per_plugin[pname] = entry
    out = {
        "status": "ok" if all_ok else "failed",
        "plugins": per_plugin,
        "note": "Start a new Codex thread/task to pick up the refreshed plugins.",
    }
    if CODEX_HOOKS_PLUGIN in per_plugin:
        out["note"] += " Review newly installed or changed hooks in /hooks."
    if errors:
        out["error"] = "; ".join(errors)
    return out


def readback_antigravity(binary: str, expected: dict, env: dict[str, str], timeout: float) -> dict:
    done = run_cmd([binary, "plugin", "list", "--json"], env=env, timeout=timeout)
    try:
        rows = json.loads(done.stdout)
    except ValueError as exc:
        raise RefreshError(f"agy plugin list --json returned invalid JSON: {exc}") from exc
    if not isinstance(rows, list):
        raise RefreshError("agy plugin list --json returned unexpected shape")
    per_plugin: dict[str, dict] = {}
    all_ok = True
    errors: list[str] = []
    for exp in expected["plugins"]:
        pname = exp["plugin"]
        matches = [r for r in rows if isinstance(r, dict) and r.get("name") == pname]
        if len(matches) != 1:
            all_ok = False
            msg = f"expected 1 {pname} entry in agy plugin list, found {len(matches)}"
            errors.append(msg)
            per_plugin[pname] = {"status": "failed", "error": msg}
            continue
        row = matches[0]
        version = row.get("version")
        enabled = bool(row.get("enabled"))
        install_path = Path(row["path"]) if isinstance(row.get("path"), str) and row["path"] else (
            antigravity_plugins_dir(env) / pname
        )
        listed_skills = sorted(row.get("skills") or [])
        listed_hooks = sorted(row.get("hooks") or [])
        if exp["plugin"] == ANTIGRAVITY_QC_PLUGIN:
            expected_tree = exp["package_dir"]
            if expected_tree.is_dir():
                def _snap(root_dir: Path) -> dict[str, tuple[bool, bytes]]:
                    snap: dict[str, tuple[bool, bytes]] = {}
                    for item in sorted(root_dir.rglob("*")):
                        if item.is_symlink():
                            raise ValueError(f"symlink in {item}")
                        if item.is_file():
                            rel = item.relative_to(root_dir).as_posix()
                            snap[rel] = (bool(item.stat().st_mode & stat.S_IXUSR), item.read_bytes())
                    return snap
                try:
                    tree_ok = install_path.is_dir() and _snap(install_path) == _snap(expected_tree)
                except (OSError, ValueError):
                    tree_ok = False
            else:
                tree_ok = install_path.is_dir()
            tree = {"ok": tree_ok, "skill_count": 0}
            hooks_ok = not listed_hooks and not (install_path / "hooks.json").exists()
            skills_listed_ok = not listed_skills
            mcp_listed = sorted(row.get("mcpServers") or [])
            mcp_ok = mcp_listed == ["cards"] and (install_path / "mcp_config.json").is_file()
            ok = enabled and version == exp["plugin_version"] and tree_ok and hooks_ok and skills_listed_ok and mcp_ok
            entry = {
                "status": "ok" if ok else "failed",
                "name": pname,
                "enabled": enabled,
                "version": version,
                "skill_count": 0,
                "hooks": listed_hooks,
                "mcpServers": mcp_listed,
                "tree": tree,
            }
            if not ok:
                all_ok = False
                if not enabled:
                    entry["error"] = f"{pname} is disabled in Antigravity"
                elif version != exp["plugin_version"]:
                    entry["error"] = f"Antigravity has {pname} {version!r}, expected {exp['plugin_version']!r}"
                elif not mcp_ok:
                    entry["error"] = f"Antigravity {pname} is missing mcp_config.json or mcpServers ['cards']"
                elif not hooks_ok or not skills_listed_ok:
                    entry["error"] = f"Antigravity {pname} must have no skills or hooks"
                else:
                    entry["error"] = f"Antigravity installed {pname} payload does not match release"
                errors.append(entry["error"])
            per_plugin[pname] = entry
            continue
        tree = verify_installed_tree(install_path, exp)
        if exp["has_antigravity_hooks"]:
            hooks_ok = "shiploop" in listed_hooks and (install_path / "hooks.json").is_file()
        else:
            hooks_ok = not listed_hooks and not (install_path / "hooks.json").exists()
        skills_listed_ok = listed_skills == sorted(exp["skill_versions"])
        ok = enabled and version == exp["plugin_version"] and tree["ok"] and hooks_ok and skills_listed_ok
        entry = {
            "status": "ok" if ok else "failed",
            "name": pname,
            "enabled": enabled,
            "version": version,
            "skill_count": tree.get("skill_count"),
            "hooks": listed_hooks,
            "tree": tree,
        }
        if exp.get("shiploop_version") is not None:
            entry["shiploop_version"] = tree.get("shiploop_version")
        if not ok:
            all_ok = False
            if not enabled:
                entry["error"] = f"{pname} is disabled in Antigravity"
            elif version != exp["plugin_version"]:
                entry["error"] = f"Antigravity has {pname} {version!r}, expected {exp['plugin_version']!r}"
            elif not hooks_ok:
                entry["error"] = (
                    f"Antigravity {pname} is missing root hooks.json or shiploop hook registration"
                    if exp["has_antigravity_hooks"]
                    else f"Antigravity {pname} must have no hooks.json or registered hooks"
                )
            elif not skills_listed_ok:
                entry["error"] = f"Antigravity {pname} discovered skill list differs from expected release skills"
            else:
                entry["error"] = f"Antigravity installed {pname} skill tree does not match release"
            errors.append(entry["error"])
        per_plugin[pname] = entry
    out = {
        "status": "ok" if all_ok else "failed",
        "plugins": per_plugin,
        "note": "Antigravity App and agy CLI share ~/.gemini/config/plugins/ live."
        + (
            " Reload MCP servers or restart Antigravity if question-cards-ui updated."
            if ANTIGRAVITY_QC_PLUGIN in per_plugin
            else ""
        ),
    }
    if errors:
        out["error"] = "; ".join(errors)
    return out


def _grok_rows(binary: str, env: dict[str, str], timeout: float) -> list[dict]:
    done = run_cmd([binary, "plugin", "list", "--json"], env=env, timeout=timeout)
    try:
        rows = json.loads(done.stdout)
    except ValueError as exc:
        raise RefreshError(f"grok plugin list --json returned invalid JSON: {exc}") from exc
    if not isinstance(rows, list):
        raise RefreshError("grok plugin list --json returned unexpected shape")
    return [r for r in rows if isinstance(r, dict)]


def readback_grok(binary: str, marketplace: str, expected: dict, env: dict[str, str], timeout: float) -> dict:
    rows = _grok_rows(binary, env, timeout)
    per_plugin: dict[str, dict] = {}
    all_ok = True
    errors: list[str] = []
    for exp in expected["plugins"]:
        pname = exp["plugin"]
        matches = [r for r in rows if r.get("name") == pname]
        if len(matches) != 1:
            all_ok = False
            msg = f"expected 1 {pname} entry in grok plugin list, found {len(matches)}"
            errors.append(msg)
            per_plugin[pname] = {"status": "failed", "error": msg}
            continue
        row = matches[0]
        version = row.get("version")
        enabled = row.get("status", "installed") == "installed" and row.get("enabled", True) is not False
        install_path = Path(row["path"]) if isinstance(row.get("path"), str) and row["path"] else (
            grok_config_dir(env) / "installed-plugins" / pname
        )
        if exp["plugin"] == ANTIGRAVITY_QC_PLUGIN:
            expected_tree = exp["package_dir"]
            if expected_tree.is_dir():
                def _snap(root_dir: Path) -> dict[str, tuple[bool, bytes]]:
                    snap: dict[str, tuple[bool, bytes]] = {}
                    for item in sorted(root_dir.rglob("*")):
                        if item.is_symlink():
                            raise ValueError(f"symlink in {item}")
                        if item.is_file():
                            rel = item.relative_to(root_dir).as_posix()
                            snap[rel] = (bool(item.stat().st_mode & stat.S_IXUSR), item.read_bytes())
                    return snap
                try:
                    tree_ok = install_path.is_dir() and _snap(install_path) == _snap(expected_tree)
                except (OSError, ValueError):
                    tree_ok = False
            else:
                tree_ok = install_path.is_dir()
            tree = {"ok": tree_ok, "skill_count": 0}
            hooks_ok = not listed_hooks and not (install_path / "hooks.json").exists()
            skills_listed_ok = not listed_skills
            mcp_listed = sorted(row.get("mcpServers") or [])
            mcp_ok = mcp_listed == ["cards"] and (install_path / "mcp_config.json").is_file()
            ok = enabled and version == exp["plugin_version"] and tree_ok and hooks_ok and skills_listed_ok and mcp_ok
            entry = {
                "status": "ok" if ok else "failed",
                "name": pname,
                "enabled": enabled,
                "version": version,
                "skill_count": 0,
                "hooks": listed_hooks,
                "mcpServers": mcp_listed,
                "tree": tree,
            }
            if not ok:
                all_ok = False
                if not enabled:
                    entry["error"] = f"{pname} is disabled in Antigravity"
                elif version != exp["plugin_version"]:
                    entry["error"] = f"Antigravity has {pname} {version!r}, expected {exp['plugin_version']!r}"
                elif not mcp_ok:
                    entry["error"] = f"Antigravity {pname} is missing mcp_config.json or mcpServers ['cards']"
                elif not hooks_ok or not skills_listed_ok:
                    entry["error"] = f"Antigravity {pname} must have no skills or hooks"
                else:
                    entry["error"] = f"Antigravity installed {pname} payload does not match release"
                errors.append(entry["error"])
            per_plugin[pname] = entry
            continue
        tree = verify_installed_tree(install_path, exp)
        ok = enabled and version == exp["plugin_version"] and tree["ok"]
        entry = {
            "status": "ok" if ok else "failed",
            "name": pname,
            "marketplace": row.get("marketplace") or marketplace,
            "enabled": enabled,
            "version": version,
            "skill_count": tree.get("skill_count"),
            "tree": tree,
        }
        if exp.get("shiploop_version") is not None:
            entry["shiploop_version"] = tree.get("shiploop_version")
        if not ok:
            all_ok = False
            if not enabled:
                entry["error"] = f"{pname} is not installed/enabled in Grok"
            elif version != exp["plugin_version"]:
                entry["error"] = f"Grok has {pname} {version!r}, expected {exp['plugin_version']!r}"
            else:
                entry["error"] = f"Grok installed {pname} skill tree does not match release"
            errors.append(entry["error"])
        per_plugin[pname] = entry
    out = {
        "status": "ok" if all_ok else "failed",
        "plugins": per_plugin,
        "note": "Start a new Grok session so its leader loads updated plugin hooks.",
    }
    if errors:
        out["error"] = "; ".join(errors)
    return out


def readback_cursor(marketplace: str, expected: dict, env: dict[str, str]) -> dict:
    for exp in expected["plugins"]:
        pname = exp["plugin"]
        local_shadow = cursor_config_dir(env) / "plugins" / "local" / pname
        if local_shadow.exists() or local_shadow.is_symlink():
            return {
                "status": "failed",
                "mode": "shadowed",
                "error": (
                    f"local Cursor plugin copy at {local_shadow} shadows Claude Code's Imported copy; "
                    "move or remove it so skills do not load twice or lag releases"
                ),
            }
    inventory_path = claude_config_dir(env) / "plugins" / "installed_plugins.json"
    if not inventory_path.is_file():
        return {
            "status": "unavailable",
            "mode": "no-claude-inventory",
            "note": f"{inventory_path} not present; Cursor imports Claude Code's plugins on machines with Claude Code.",
        }
    try:
        data = json.loads(inventory_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"status": "failed", "error": f"unreadable {inventory_path}: {exc}"}
    plugins_map = data.get("plugins") if isinstance(data, dict) else None
    if not isinstance(plugins_map, dict):
        plugins_map = {}

    per_plugin: dict[str, dict] = {}
    all_ok = True
    errors: list[str] = []
    for exp in expected["plugins"]:
        pname = exp["plugin"]
        plugin_id = f"{pname}@{marketplace}"
        records = plugins_map.get(plugin_id)
        if not isinstance(records, list) or not records or not isinstance(records[0], dict):
            all_ok = False
            msg = f"{plugin_id} is absent from {inventory_path}; update Claude Code so Cursor imports it"
            errors.append(msg)
            per_plugin[pname] = {"status": "failed", "error": msg}
            continue
        rec = records[0]
        version = rec.get("version")
        install_path = Path(rec["installPath"]) if isinstance(rec.get("installPath"), str) and rec["installPath"] else (
            claude_config_dir(env) / "plugins" / "cache" / marketplace / pname / str(version or "")
        )
        if exp["plugin"] == ANTIGRAVITY_QC_PLUGIN:
            expected_tree = exp["package_dir"]
            if expected_tree.is_dir():
                def _snap(root_dir: Path) -> dict[str, tuple[bool, bytes]]:
                    snap: dict[str, tuple[bool, bytes]] = {}
                    for item in sorted(root_dir.rglob("*")):
                        if item.is_symlink():
                            raise ValueError(f"symlink in {item}")
                        if item.is_file():
                            rel = item.relative_to(root_dir).as_posix()
                            snap[rel] = (bool(item.stat().st_mode & stat.S_IXUSR), item.read_bytes())
                    return snap
                try:
                    tree_ok = install_path.is_dir() and _snap(install_path) == _snap(expected_tree)
                except (OSError, ValueError):
                    tree_ok = False
            else:
                tree_ok = install_path.is_dir()
            tree = {"ok": tree_ok, "skill_count": 0}
            hooks_ok = not listed_hooks and not (install_path / "hooks.json").exists()
            skills_listed_ok = not listed_skills
            mcp_listed = sorted(row.get("mcpServers") or [])
            mcp_ok = mcp_listed == ["cards"] and (install_path / "mcp_config.json").is_file()
            ok = enabled and version == exp["plugin_version"] and tree_ok and hooks_ok and skills_listed_ok and mcp_ok
            entry = {
                "status": "ok" if ok else "failed",
                "name": pname,
                "enabled": enabled,
                "version": version,
                "skill_count": 0,
                "hooks": listed_hooks,
                "mcpServers": mcp_listed,
                "tree": tree,
            }
            if not ok:
                all_ok = False
                if not enabled:
                    entry["error"] = f"{pname} is disabled in Antigravity"
                elif version != exp["plugin_version"]:
                    entry["error"] = f"Antigravity has {pname} {version!r}, expected {exp['plugin_version']!r}"
                elif not mcp_ok:
                    entry["error"] = f"Antigravity {pname} is missing mcp_config.json or mcpServers ['cards']"
                elif not hooks_ok or not skills_listed_ok:
                    entry["error"] = f"Antigravity {pname} must have no skills or hooks"
                else:
                    entry["error"] = f"Antigravity installed {pname} payload does not match release"
                errors.append(entry["error"])
            per_plugin[pname] = entry
            continue
        tree = verify_installed_tree(install_path, exp)
        ok = version == exp["plugin_version"] and tree["ok"]
        entry = {
            "status": "ok" if ok else "failed",
            "mode": "imported-from-claude",
            "plugin_id": plugin_id,
            "version": version,
            "skill_count": tree.get("skill_count"),
            "tree": tree,
        }
        if exp.get("shiploop_version") is not None:
            entry["shiploop_version"] = tree.get("shiploop_version")
        if not ok:
            all_ok = False
            if version != exp["plugin_version"]:
                entry["error"] = (
                    f"Claude Code's installed_plugins.json (imported by Cursor) has {plugin_id} {version!r}, "
                    f"expected {exp['plugin_version']!r}"
                )
            else:
                entry["error"] = f"Claude Code {pname} cache imported by Cursor does not match release skill tree"
            errors.append(entry["error"])
        per_plugin[pname] = entry
    out = {
        "status": "ok" if all_ok else "failed",
        "mode": "imported-from-claude",
        "plugins": per_plugin,
        "note": "Relaunch Cursor after a Claude Code plugin update so Cursor reloads the Imported plugins.",
    }
    if errors:
        out["error"] = "; ".join(errors)
    return out


def selected_hosts(raw_hosts: list[str] | None) -> tuple[list[str], bool]:
    if not raw_hosts or "all" in raw_hosts:
        return list(ALL_HOSTS), False
    ordered: list[str] = []
    for item in raw_hosts:
        if item not in ordered:
            ordered.append(item)
    return ordered, True


def antigravity_target(base: str, pname: str) -> str:
    stripped = base.rstrip("/")
    return f"{stripped}/{pname}"


def refresh_host(
    host: str,
    *,
    explicit: bool,
    expected: dict,
    marketplace: str,
    antigravity_source_base: str,
    check_only: bool,
    dry_run: bool,
    allow_live: bool,
    repair_codex_modes: bool,
    env: dict[str, str],
    timeout: float,
) -> dict:
    targets = expected["plugins"]
    if host != "codex":
        targets = [exp for exp in targets if exp["plugin"] != CODEX_HOOKS_PLUGIN]
    if host != "antigravity":
        targets = [exp for exp in targets if exp["plugin"] != ANTIGRAVITY_QC_PLUGIN]
    if not targets:
        return {"status": "skipped", "note": "No selected plugins are distributed to this host."}
    expected = {**expected, "plugins": targets}
    plugin_names = [exp["plugin"] for exp in targets]
    if host == "cursor":
        if dry_run and not check_only:
            for pname in plugin_names:
                local_shadow = cursor_config_dir(env) / "plugins" / "local" / pname
                if local_shadow.exists() or local_shadow.is_symlink():
                    return {
                        "status": "blocked",
                        "error": f"local Cursor plugin copy at {local_shadow} shadows Claude Code's Imported copy",
                    }
            return {
                "status": "dry-run",
                "commands": [],
                "note": "Cursor imports Claude Code's whichguy plugins; no separate CLI command runs.",
            }
        return readback_cursor(marketplace, expected, env)

    binary = resolve_bin(host, env)
    if not binary:
        required = explicit or host in REQUIRED_ALL_HOSTS
        return {
            "status": "failed" if required else "unavailable",
            "error": f"{host} CLI binary not found on PATH" if required else None,
        }

    live_hits: list[dict] = []
    codex_installed_names: set[str] = set()
    if host == "codex":
        prefixes = []
        known_names = {exp["plugin"] for exp in expected.get("all_plugins", targets)}
        for pname in set(plugin_names) | known_names | {"skill-craft", "shiploop", CODEX_HOOKS_PLUGIN}:
            prefixes.append(codex_home_dir(env) / "plugins" / "cache" / marketplace / pname)
            prefixes.append(codex_home_dir(env) / ".tmp" / "marketplaces" / marketplace / "plugins" / pname)
        live_hits = live_processes_under(prefixes, env)
    elif host == "antigravity":
        prefixes = [
            antigravity_plugins_dir(env) / pname
            for pname in (set(plugin_names) | {"skill-craft", "shiploop"}) - {ANTIGRAVITY_QC_PLUGIN}
        ]
        live_hits = live_processes_under(prefixes, env)
    elif host == "grok":
        live_hits = live_grok_processes(grok_config_dir(env), plugin_names, env)

    if not check_only and live_hits and not allow_live:
        return {
            "status": "blocked",
            "error": (
                f"refusing to refresh {host} while {len(live_hits)} live process(es) execute from its installed "
                "plugin directories (wait for the run to finish or pass --allow-live)"
            ),
            "live_processes": live_hits,
        }

    if host == "codex" and not dry_run:
        installed_rows, _ = _codex_rows(binary, marketplace, env, timeout)
        codex_installed_names = {
            row.get("name") for row in installed_rows if isinstance(row.get("name"), str)
        }

    if host == "codex" and expected["codex_pair"]:
        pair_names = {exp["plugin"] for exp in expected["codex_pair"]}
        if pair_names.intersection(set(plugin_names) | codex_installed_names):
            hook_version = next(
                exp["plugin_version"] for exp in expected["codex_pair"] if exp["plugin"] == CODEX_HOOKS_PLUGIN
            )
            pair = []
            for exp in expected["codex_pair"]:
                companion_version = None if exp["plugin"] == CODEX_HOOKS_PLUGIN else hook_version
                pair.append({
                    **exp,
                    "codex_companion_version": companion_version,
                    "codex_hook_payload": codex_hook_payload(
                        exp["package_dir"], companion_version=companion_version,
                    ),
                })
            expected["plugins"] = [exp for exp in targets if exp["plugin"] not in pair_names] + pair
            plugin_names = [exp["plugin"] for exp in expected["plugins"]]

    # Marketplace upgrade affects every installed package. Include all known
    # installed release packages in readback, while the install/add list remains
    # limited to the explicit selection and the required ShipLoop companion.
    if host == "codex":
        known_by_name = {exp["plugin"]: exp for exp in expected.get("all_plugins", targets)}
        known_by_name.update({exp["plugin"]: exp for exp in expected["plugins"]})
        verify_names = set(plugin_names) | codex_installed_names
        expected["plugins"] = [known_by_name[name] for name in known_by_name if name in verify_names]

    if check_only:
        if host == "claude":
            result = readback_claude(binary, marketplace, expected, env, timeout)
        elif host == "codex":
            result = readback_codex(binary, marketplace, expected, env, timeout)
        elif host == "antigravity":
            result = readback_antigravity(binary, expected, env, timeout)
        else:
            result = readback_grok(binary, marketplace, expected, env, timeout)
        if live_hits:
            result["live_processes"] = live_hits
        return result

    commands_run: list[list[str]] = []
    if dry_run:
        if host == "claude":
            commands_run.append([binary, "plugin", "marketplace", "update", marketplace])
            for pname in plugin_names:
                commands_run.append([binary, "plugin", "update|install", f"{pname}@{marketplace}", "--scope", "user"])
        elif host == "codex":
            commands_run.append([binary, "plugin", "marketplace", "upgrade", marketplace])
            for pname in plugin_names:
                commands_run.append([binary, "plugin", "add (if absent)", f"{pname}@{marketplace}"])
        elif host == "antigravity":
            for pname in plugin_names:
                commands_run.append([binary, "plugin", "install", antigravity_target(antigravity_source_base, pname)])
        elif host == "grok":
            commands_run.append([binary, "plugin", "marketplace", "update", marketplace])
            for pname in plugin_names:
                commands_run.append([binary, "plugin", "update|install", pname])
        out = {"status": "dry-run", "commands": commands_run}
        if host == "codex" and expected["codex_pair"]:
            out["note"] = (
                "Marketplace upgrade refreshes all installed plugins. A selected or installed ShipLoop pair "
                "is refreshed together, with the main Codex hook declaration checked before adding the companion."
            )
        if live_hits:
            out["live_processes"] = live_hits
        return out

    if host == "claude":
        cmd = [binary, "plugin", "marketplace", "update", marketplace]
        run_cmd(cmd, env=env, timeout=timeout)
        commands_run.append(cmd)
        installed_ids = {r.get("id") for r in _claude_rows(binary, env, timeout)}
        for pname in plugin_names:
            pid = f"{pname}@{marketplace}"
            verb = "update" if pid in installed_ids else "install"
            pcmd = [binary, "plugin", verb, pid, "--scope", "user"]
            run_cmd(pcmd, env=env, timeout=timeout)
            commands_run.append(pcmd)
    elif host == "codex":
        cmd = [binary, "plugin", "marketplace", "upgrade", marketplace]
        run_cmd(cmd, env=env, timeout=timeout, umask=0o022)
        commands_run.append(cmd)
        installed_rows, _ = _codex_rows(binary, marketplace, env, timeout)
        installed_names = {r.get("name") for r in installed_rows}
        installed_ids = {r.get("pluginId") for r in installed_rows}
        for pname in plugin_names:
            pid = f"{pname}@{marketplace}"
            if pname not in installed_names and pid not in installed_ids:
                if pname == CODEX_HOOKS_PLUGIN:
                    main = next(exp for exp in expected["plugins"] if exp["plugin"] == "shiploop")
                    preflight = readback_codex(binary, marketplace, {"plugins": [main]}, env, timeout)
                    if preflight["status"] != "ok":
                        return {
                            **preflight,
                            "error": f"Cannot install {pid} before verifying the upgraded main plugin: {preflight['error']}",
                            "commands_run": commands_run,
                        }
                pcmd = [binary, "plugin", "add", pid]
                run_cmd(pcmd, env=env, timeout=timeout, umask=0o022)
                commands_run.append(pcmd)
        installed_names = {
            row.get("name") for row in _codex_rows(binary, marketplace, env, timeout)[0]
            if isinstance(row.get("name"), str)
        }
        if expected["codex_pair"] and pair_names.intersection(installed_names) and not pair_names <= verify_names:
            raise RefreshError("ShipLoop appeared during marketplace upgrade. Verify the pair before proceeding.")
        verify_names.update(installed_names)
        expected["plugins"] = [exp for name, exp in known_by_name.items() if name in verify_names]
        repaired_modes = repair_codex_hook_modes(expected, env) if repair_codex_modes else []
        result = readback_codex(binary, marketplace, expected, env, timeout)
        result["commands_run"] = commands_run
        if repaired_modes:
            result["repaired_executable_modes"] = repaired_modes
        return result
    elif host == "antigravity":
        for pname in plugin_names:
            pcmd = [binary, "plugin", "install", antigravity_target(antigravity_source_base, pname)]
            run_cmd(pcmd, env=env, timeout=timeout)
            commands_run.append(pcmd)
    elif host == "grok":
        cmd = [binary, "plugin", "marketplace", "update", marketplace]
        run_cmd(cmd, env=env, timeout=timeout)
        commands_run.append(cmd)
        installed_names = {r.get("name") for r in _grok_rows(binary, env, timeout)}
        for pname in plugin_names:
            if pname in installed_names:
                pcmd = [binary, "plugin", "update", pname]
            else:
                pcmd = [binary, "plugin", "install", pname, "--trust"]
            run_cmd(pcmd, env=env, timeout=timeout)
            commands_run.append(pcmd)
    else:
        raise RefreshError(f"unsupported host {host!r}")

    if host == "claude":
        result = readback_claude(binary, marketplace, expected, env, timeout)
    elif host == "codex":
        result = readback_codex(binary, marketplace, expected, env, timeout)
    elif host == "antigravity":
        result = readback_antigravity(binary, expected, env, timeout)
    else:
        result = readback_grok(binary, marketplace, expected, env, timeout)
    result["commands_run"] = commands_run
    if live_hits:
        result["live_processes"] = live_hits
    return result


def main(argv: list[str] | None = None) -> int:
    default_repo = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=default_repo, help="skill-craft checkout root")
    parser.add_argument(
        "--host",
        action="append",
        choices=(*ALL_HOSTS, "all"),
        help="target host (repeatable; default: all)",
    )
    parser.add_argument(
        "--plugin",
        action="append",
        default=[],
        help="target a public plugin (repeatable; default: all in safe migration order)",
    )
    parser.add_argument("--marketplace", default=DEFAULT_MARKETPLACE, help="marketplace catalog name (default: whichguy)")
    parser.add_argument(
        "--antigravity-source-base",
        default=DEFAULT_ANTIGRAVITY_SOURCE_BASE,
        help="base URL or local plugins/ directory passed as <base>/<plugin> to `agy plugin install`",
    )
    parser.add_argument("--check-only", action="store_true", help="verify installed host versions and skills without updating")
    parser.add_argument("--dry-run", action="store_true", help="validate preconditions and print planned commands only")
    parser.add_argument(
        "--repair-codex-hook-modes", action="store_true",
        help="repair verified 700-to-711 modes on byte-identical hook files in private Codex roots",
    )
    parser.add_argument("--allow-live", action="store_true", help="allow refreshing Codex/Antigravity/Grok despite live runs")
    parser.add_argument(
        "--allow-unreleased",
        action="store_true",
        help="allow running when the checkout has pending change notes or unsynced views",
    )
    parser.add_argument("--timeout", type=float, default=300.0, help="per-command timeout in seconds (default: 300)")
    args = parser.parse_args(argv)

    if args.check_only and args.dry_run:
        print(json.dumps({"status": "blocked", "error": "--check-only and --dry-run are mutually exclusive"}, sort_keys=True),
              file=sys.stderr)
        return 1
    if args.repair_codex_hook_modes and (args.check_only or args.dry_run or args.allow_live or args.allow_unreleased):
        print(json.dumps({
            "status": "blocked",
            "error": "--repair-codex-hook-modes requires a guarded released Codex refresh",
        }, sort_keys=True), file=sys.stderr)
        return 1
    if args.repair_codex_hook_modes and (
        args.marketplace != DEFAULT_MARKETPLACE or not args.host or any(host != "codex" for host in args.host)
    ):
        print(json.dumps({
            "status": "blocked",
            "error": "--repair-codex-hook-modes requires --host codex and the whichguy marketplace",
        }, sort_keys=True), file=sys.stderr)
        return 1
    if args.timeout <= 0:
        print(json.dumps({"status": "blocked", "error": "--timeout must be positive"}, sort_keys=True), file=sys.stderr)
        return 1

    env = dict(os.environ)
    try:
        expected = expected_release(
            args.repo, allow_unreleased=args.allow_unreleased, selected_plugins=args.plugin or None
        )
        hosts, explicit = selected_hosts(args.host)
        results: dict[str, dict] = {}
        failed = False
        for name in hosts:
            try:
                host_result = refresh_host(
                    name,
                    explicit=explicit,
                    expected=expected,
                    marketplace=args.marketplace,
                    antigravity_source_base=args.antigravity_source_base,
                    check_only=args.check_only,
                    dry_run=args.dry_run,
                    allow_live=args.allow_live,
                    repair_codex_modes=args.repair_codex_hook_modes,
                    env=env,
                    timeout=args.timeout,
                )
            except RefreshError as exc:
                host_result = {"status": "failed", "error": str(exc)}
            results[name] = host_result
            if host_result.get("status") in {"failed", "blocked"}:
                failed = True

        overall = (
            "blocked"
            if failed
            else ("dry-run" if args.dry_run else ("verified" if args.check_only else "refreshed"))
        )
        summary = {
            "status": overall,
            "expected": {
                "plugins": [
                    {
                        "plugin": exp["plugin"],
                        "plugin_version": exp["plugin_version"],
                        "shiploop_version": exp["shiploop_version"],
                        "skill_count": exp["skill_count"],
                        "skills": sorted(exp["skill_versions"]),
                    }
                    for exp in expected["plugins"]
                ]
            },
            "hosts": results,
        }
        stream = sys.stderr if failed else sys.stdout
        print(json.dumps(summary, indent=2, sort_keys=True), file=stream)
        return 1 if failed else 0
    except (RefreshError, OSError) as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}, sort_keys=True), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
