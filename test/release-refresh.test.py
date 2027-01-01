#!/usr/bin/env python3
"""Hermetic tests for multi-host post-release refresh and verification."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "release-refresh.py"


class ReleaseRefreshTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="release-refresh-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / "repo"
        self.home = self.root / "home"
        self.bin_dir = self.root / "bin"
        self.state_dir = self.root / "host-state"
        self.log_file = self.root / "commands.jsonl"
        self.ps_file = self.root / "ps.txt"
        for d in (self.repo, self.home, self.bin_dir, self.state_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.ps_file.write_text("", encoding="utf-8")

        self._write_repo(
            plugins={
                "shiploop": ("1.0.0", {"shiploop": "2.21.8", "improve": "0.7.5"}),
                "skill-craft": ("5.0.0", {"skill-interop": "0.2.6"}),
            }
        )
        # Seed pre-split stale skill-craft@whichguy 4.20.11 on every host (no shiploop yet).
        self._seed_host_trees(
            plugin_name="skill-craft",
            plugin_version="4.20.11",
            skills={"shiploop": "2.20.0", "improve": "0.7.5"},
        )
        self._write_fake_clis()

        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("CLAUDE", "CODEX", "GROK", "ANTIGRAVITY", "AGY_", "CURSOR_"))
        }
        self.env.update(
            HOME=str(self.home),
            XDG_CONFIG_HOME=str(self.home / ".config"),
            XDG_STATE_HOME=str(self.home / ".local" / "state"),
            PATH=f"{self.bin_dir}{os.pathsep}{self.env.get('PATH', os.defpath)}",
            PYTHONDONTWRITEBYTECODE="1",
            FAKE_STATE_DIR=str(self.state_dir),
            FAKE_RELEASE_REPO=str(self.repo),
            FAKE_COMMAND_LOG=str(self.log_file),
            RELEASE_REFRESH_PS_FILE=str(self.ps_file),
        )

    def _write_skill_tree(
        self,
        base: Path,
        skills: dict[str, str],
        *,
        plugin_name: str = "skill-craft",
        plugin_version: str = "4.20.11",
        with_agy_hook: bool = False,
        with_agy_manifest: bool = False,
        clean: bool = True,
    ) -> None:
        if clean and base.exists():
            shutil.rmtree(base)
        elif (base / "skills").exists():
            shutil.rmtree(base / "skills")
        (base / "skills").mkdir(parents=True, exist_ok=True)
        for leaf, version in skills.items():
            leaf_dir = base / "skills" / leaf
            leaf_dir.mkdir(parents=True, exist_ok=True)
            (leaf_dir / "SKILL.md").write_text(
                f"---\nname: {leaf}\ndescription: {leaf} skill\nversion: {version}\nlicense: MIT\n---\n\n# {leaf}\n",
                encoding="utf-8",
            )
        if with_agy_manifest or with_agy_hook:
            (base / ".antigravity-plugin").mkdir(parents=True, exist_ok=True)
            (base / ".antigravity-plugin" / "plugin.json").write_text(
                json.dumps({"name": plugin_name, "displayName": plugin_name, "version": plugin_version}),
                encoding="utf-8",
            )
        if with_agy_hook:
            (base / "hooks.json").write_text(
                json.dumps({"shiploop": {"Stop": [{"type": "command", "command": "./skills/shiploop/scripts/stop"}]}}),
                encoding="utf-8",
            )

    def _write_repo(self, *, plugins: dict[str, tuple[str, dict[str, str]]], sync_exit: int = 0) -> None:
        (self.repo / "catalog").mkdir(parents=True, exist_ok=True)
        catalog_plugins = []
        all_skills: dict[str, str] = {}
        for pname, (pver, skills) in plugins.items():
            all_skills.update(skills)
            catalog_plugins.append({
                "name": pname,
                "displayName": pname,
                "version": pver,
                "description": f"{pname} fixture",
                "icon": f"catalog/assets/{pname}.png",
                "featuredSkills": [sorted(skills)[0]],
                "suggestedPrompts": [f"Use {pname}"],
                "skills": sorted(skills),
            })
            self._write_skill_tree(
                self.repo / "plugins" / pname,
                skills,
                plugin_name=pname,
                plugin_version=pver,
                with_agy_manifest=True,
                with_agy_hook=(pname == "shiploop"),
            )
        self._write_skill_tree(self.repo, all_skills, clean=False)
        (self.repo / "catalog" / "plugins.json").write_text(
            json.dumps({
                "marketplace": {"name": "whichguy", "displayName": "Skill Craft", "description": "fixture",
                                "owner": {"name": "whichguy", "url": "https://github.com/whichguy"}},
                "geminiExtension": {"name": "skill-craft", "version": "5.0.0", "description": "fixture"},
                "plugins": catalog_plugins,
                "internalSkills": [],
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        hook_decl = self.repo / "skills" / "shiploop" / "host-hooks.json"
        hook_decl.write_text(
            json.dumps({"hooks": [{
                "id": "stop", "event": "turn-end", "script": "scripts/stop",
                "timeout": 10, "hosts": ["antigravity", "claude", "codex", "cursor", "grok"],
            }]}),
            encoding="utf-8",
        )
        scripts_dir = self.repo / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        sync = scripts_dir / "sync-plugin-views.sh"
        sync.write_text(
            f"#!/usr/bin/env bash\nif [[ \"${{1:-}}\" == \"--check\" ]]; then exit {sync_exit}; fi\nexit 0\n",
            encoding="utf-8",
        )
        sync.chmod(0o755)

    def _write_codex_companion(self) -> Path:
        (self.repo / "catalog" / "shiploop-hooks.json").write_text('{"version": "1.0.0"}', encoding="utf-8")
        packages = self.repo / "plugins"
        command = "$PLUGIN_ROOT/skills/shiploop/scripts/stop"
        for name, hooks in (
            ("shiploop", {}),
            ("shiploop-hooks", {"Stop": [{"hooks": [{"type": "command", "command": command}]}]}),
        ):
            package = packages / name
            (package / ".codex-plugin").mkdir(parents=True)
            (package / ".codex-plugin" / "plugin.json").write_text(
                json.dumps({"name": name, "version": "1.0.0", "hooks": "./hooks/codex.json"}),
                encoding="utf-8",
            )
            (package / "hooks").mkdir()
            (package / "hooks" / "codex.json").write_text(json.dumps({"hooks": hooks}), encoding="utf-8")
        (packages / "shiploop" / ".codex-plugin" / "shiploop-hooks-version").write_text("1.0.0\n", encoding="utf-8")
        main_cli = packages / "shiploop" / "skills" / "shiploop" / "scripts" / "shiploop"
        main_cli.parent.mkdir(parents=True)
        main_cli.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        main_cli.chmod(0o755)
        script = packages / "shiploop-hooks" / "skills" / "shiploop" / "scripts" / "stop"
        script.parent.mkdir(parents=True)
        script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        script.chmod(0o755)
        return script

    def _seed_legacy_codex_shiploop(self) -> None:
        version = "0.9.0"
        marketplace_path = self.home / ".codex" / ".tmp" / "marketplaces" / "whichguy" / "plugins" / "shiploop"
        cache_path = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop" / version
        for package in (marketplace_path, cache_path):
            self._write_skill_tree(package, {"shiploop": "2.20.0"})
            (package / "hooks").mkdir()
            (package / "hooks" / "codex.json").write_text('{"hooks": {"Stop": []}}', encoding="utf-8")
        state_path = self.state_dir / "codex.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["installed"]["shiploop"] = {"version": version, "mp_path": str(marketplace_path)}
        state_path.write_text(json.dumps(state), encoding="utf-8")

    def _seed_host_trees(self, *, plugin_name: str, plugin_version: str, skills: dict[str, str]) -> None:
        # Claude cache + installed_plugins.json (which Cursor also reads).
        claude_pkg = self.home / ".claude" / "plugins" / "cache" / "whichguy" / plugin_name / plugin_version
        self._write_skill_tree(claude_pkg, skills)
        claude_inv = self.home / ".claude" / "plugins" / "installed_plugins.json"
        claude_inv.parent.mkdir(parents=True, exist_ok=True)
        claude_inv.write_text(
            json.dumps({
                "version": 2,
                "plugins": {
                    f"{plugin_name}@whichguy": [{
                        "scope": "user",
                        "installPath": str(claude_pkg),
                        "version": plugin_version,
                    }]
                },
            }),
            encoding="utf-8",
        )
        (self.state_dir / "claude.json").write_text(
            json.dumps({
                "catalog_refreshed": False,
                "installed": {plugin_name: {"version": plugin_version, "path": str(claude_pkg)}},
            }),
            encoding="utf-8",
        )

        # Codex cache + .tmp/marketplaces clone.
        codex_cache = self.home / ".codex" / "plugins" / "cache" / "whichguy" / plugin_name / plugin_version
        codex_mp = self.home / ".codex" / ".tmp" / "marketplaces" / "whichguy" / "plugins" / plugin_name
        self._write_skill_tree(codex_cache, skills)
        self._write_skill_tree(codex_mp, skills)
        (self.state_dir / "codex.json").write_text(
            json.dumps({"installed": {plugin_name: {"version": plugin_version, "mp_path": str(codex_mp)}}}),
            encoding="utf-8",
        )

        # Antigravity global plugins directory.
        agy_pkg = self.home / ".gemini" / "config" / "plugins" / plugin_name
        self._write_skill_tree(agy_pkg, skills, plugin_name=plugin_name, plugin_version=plugin_version, with_agy_hook=True)
        (self.state_dir / "agy.json").write_text(
            json.dumps({"installed": {plugin_name: {"version": plugin_version, "path": str(agy_pkg), "skills": sorted(skills)}}}),
            encoding="utf-8",
        )

        # Grok installed-plugins directory.
        grok_pkg = self.home / ".grok" / "installed-plugins" / f"{plugin_name}-b923f37c"
        self._write_skill_tree(grok_pkg, skills)
        (self.state_dir / "grok.json").write_text(
            json.dumps({
                "catalog_refreshed": False,
                "installed": {plugin_name: {"version": plugin_version, "path": str(grok_pkg)}},
            }),
            encoding="utf-8",
        )

    def _write_fake_clis(self) -> None:
        driver = self.root / "fake_host_cli.py"
        driver.write_text(
            textwrap.dedent("""\
                import json
                import os
                from pathlib import Path
                import shutil
                import sys

                host = sys.argv[1]
                args = sys.argv[2:]
                state_dir = Path(os.environ["FAKE_STATE_DIR"])
                repo = Path(os.environ["FAKE_RELEASE_REPO"])
                home = Path(os.environ["HOME"])
                with Path(os.environ["FAKE_COMMAND_LOG"]).open("a", encoding="utf-8") as log:
                    log.write(json.dumps({"host": host, "args": args}) + "\\n")

                bundle = json.loads((repo / "catalog" / "plugins.json").read_text(encoding="utf-8"))
                targets = {p["name"]: p["version"] for p in bundle["plugins"]}
                companion = repo / "catalog" / "shiploop-hooks.json"
                if companion.is_file():
                    targets["shiploop-hooks"] = json.loads(companion.read_text())["version"]

                def copy_pkg(pname: str, dest: Path) -> None:
                    src_pkg = repo / "plugins" / pname
                    if dest.exists():
                        shutil.rmtree(dest)
                    shutil.copytree(src_pkg, dest)
                    if host == "codex" and pname == "shiploop" and dest.is_relative_to(home / ".codex" / "plugins" / "cache"):
                        marker = dest / ".codex-plugin" / "shiploop-hooks-version"
                        marker_override = os.environ.get("FAKE_CODEX_HOOK_MARKER")
                        if marker_override == "missing":
                            marker.unlink()
                        elif marker_override is not None:
                            marker.write_text(marker_override, encoding="utf-8")
                        main_cache_fault = os.environ.get("FAKE_CODEX_MAIN_CACHE_FAULT")
                        if main_cache_fault == "multiple_versions":
                            (dest.parent / "0.9.0-rc.1").mkdir()
                        elif main_cache_fault == "not_executable":
                            (dest / "skills" / "shiploop" / "scripts" / "shiploop").chmod(0o644)

                if host == "claude":
                    st = json.loads((state_dir / "claude.json").read_text(encoding="utf-8"))
                    if args == ["plugin", "marketplace", "update", "whichguy"]:
                        st["catalog_refreshed"] = True
                        (state_dir / "claude.json").write_text(json.dumps(st), encoding="utf-8")
                    elif len(args) == 5 and args[:2] == ["plugin", "update"] and args[3:] == ["--scope", "user"]:
                        pname = args[2].split("@", 1)[0]
                        if pname not in st["installed"]:
                            sys.exit(f"claude update called for uninstalled {pname}")
                        if st.get("catalog_refreshed"):
                            ver = targets[pname]
                            dest = home / ".claude" / "plugins" / "cache" / "whichguy" / pname / ver
                            copy_pkg(pname, dest)
                            st["installed"][pname] = {"version": ver, "path": str(dest)}
                            (state_dir / "claude.json").write_text(json.dumps(st), encoding="utf-8")
                    elif len(args) == 5 and args[:2] == ["plugin", "install"] and args[3:] == ["--scope", "user"]:
                        pname = args[2].split("@", 1)[0]
                        if st.get("catalog_refreshed"):
                            ver = targets[pname]
                            dest = home / ".claude" / "plugins" / "cache" / "whichguy" / pname / ver
                            copy_pkg(pname, dest)
                            st["installed"][pname] = {"version": ver, "path": str(dest)}
                            (state_dir / "claude.json").write_text(json.dumps(st), encoding="utf-8")
                    elif args == ["plugin", "list", "--json"]:
                        rows = []
                        for pname, info in st["installed"].items():
                            rows.append({
                                "id": f"{pname}@whichguy",
                                "version": info["version"],
                                "scope": "user",
                                "enabled": True,
                                "installPath": info["path"],
                            })
                        print(json.dumps(rows))
                    else:
                        sys.exit(f"unexpected claude args: {args}")
                    inv = home / ".claude" / "plugins" / "installed_plugins.json"
                    inv.write_text(json.dumps({
                        "version": 2,
                        "plugins": {
                            f"{pname}@whichguy": [{
                                "scope": "user", "installPath": info["path"], "version": info["version"],
                            }]
                            for pname, info in st["installed"].items()
                        },
                    }), encoding="utf-8")

                elif host == "codex":
                    st = json.loads((state_dir / "codex.json").read_text(encoding="utf-8"))
                    if args == ["plugin", "marketplace", "upgrade", "whichguy"]:
                        for pname in list(st["installed"]):
                            ver = targets[pname]
                            cache_parent = home / ".codex" / "plugins" / "cache" / "whichguy" / pname
                            if cache_parent.exists():
                                shutil.rmtree(cache_parent)
                            copy_pkg(pname, cache_parent / ver)
                            mp = Path(st["installed"][pname]["mp_path"])
                            copy_pkg(pname, mp)
                            st["installed"][pname]["version"] = ver
                        if os.environ.get("FAKE_CODEX_MODE_FAULT"):
                            for pname in ("shiploop-hooks",):
                                for package in (
                                    home / ".codex" / "plugins" / "cache" / "whichguy" / pname / targets[pname],
                                    home / ".codex" / ".tmp" / "marketplaces" / "whichguy" / "plugins" / pname,
                                ):
                                    for script in (package / "skills").rglob("*"):
                                        if script.is_file() and script.stat().st_mode & 0o111:
                                            script.chmod(0o700)
                                    if os.environ.get("FAKE_CODEX_PRIVATE_ROOTS"):
                                        package.chmod(0o700)
                                        package.parent.chmod(0o700)
                                if os.environ.get("FAKE_CODEX_PRIVATE_ROOTS"):
                                    (home / ".codex" / "plugins" / "cache" / "whichguy").chmod(0o700)
                                    (home / ".codex" / ".tmp" / "marketplaces" / "whichguy").chmod(0o700)
                            if os.environ.get("FAKE_CODEX_BYTE_FAULT"):
                                target = (
                                    home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop-hooks"
                                    / targets["shiploop-hooks"] / "skills" / "shiploop" / "scripts" / "stop"
                                )
                                target.write_text("# changed bytes\\n", encoding="utf-8")
                        probe = os.environ.get("FAKE_CODEX_UMASK_PROBE")
                        if probe:
                            Path(probe).write_text("probe", encoding="utf-8")
                            Path(os.environ["FAKE_CODEX_UMASK_RESULT"]).write_text(
                                oct(Path(probe).stat().st_mode & 0o777), encoding="utf-8"
                            )
                        (state_dir / "codex.json").write_text(json.dumps(st), encoding="utf-8")
                    elif len(args) == 3 and args[:2] == ["plugin", "add"]:
                        pname = args[2].split("@", 1)[0]
                        ver = targets[pname]
                        cache_parent = home / ".codex" / "plugins" / "cache" / "whichguy" / pname
                        if cache_parent.exists():
                            shutil.rmtree(cache_parent)
                        copy_pkg(pname, cache_parent / ver)
                        if pname == "shiploop" and os.environ.get("FAKE_STALE_CODEX_HOOKS"):
                            (cache_parent / ver / "hooks" / "codex.json").write_text(
                                json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "old-hook"}]}]}})
                            )
                        mp = home / ".codex" / ".tmp" / "marketplaces" / "whichguy" / "plugins" / pname
                        copy_pkg(pname, mp)
                        st["installed"][pname] = {"version": ver, "mp_path": str(mp)}
                        (state_dir / "codex.json").write_text(json.dumps(st), encoding="utf-8")
                    elif args == ["plugin", "list", "--marketplace", "whichguy", "--json"]:
                        installed = []
                        for pname, info in st["installed"].items():
                            installed.append({
                                "pluginId": f"{pname}@whichguy",
                                "name": pname,
                                "marketplaceName": "whichguy",
                                "version": info["version"],
                                "installed": True,
                                "enabled": True,
                                "source": {"source": "local", "path": info["mp_path"]},
                            })
                        print(json.dumps({"installed": installed, "available": []}))
                    else:
                        sys.exit(f"unexpected codex args: {args}")

                elif host == "agy":
                    st = json.loads((state_dir / "agy.json").read_text(encoding="utf-8"))
                    if len(args) == 3 and args[:2] == ["plugin", "install"]:
                        pname = Path(args[2]).name
                        dest = home / ".gemini" / "config" / "plugins" / pname
                        copy_pkg(pname, dest)
                        leaves = sorted(p.parent.name for p in (dest / "skills").glob("*/SKILL.md")) if (dest / "skills").is_dir() else []
                        mcp_servers = sorted((json.loads((dest / "mcp_config.json").read_text()).get("mcpServers") or {}).keys()) if (dest / "mcp_config.json").is_file() else []
                        st["installed"][pname] = {"version": targets[pname], "path": str(dest), "skills": leaves, "mcpServers": mcp_servers}
                        (state_dir / "agy.json").write_text(json.dumps(st), encoding="utf-8")
                    elif args == ["plugin", "list", "--json"]:
                        rows = []
                        for pname, info in st["installed"].items():
                            dest = Path(info["path"])
                            rows.append({
                                "name": pname,
                                "enabled": True,
                                "version": info["version"],
                                "source": "antigravity",
                                "path": str(dest),
                                "skills": info["skills"],
                                "agents": [],
                                "hooks": ["shiploop"] if (dest / "hooks.json").is_file() else [],
                                **({"mcpServers": info["mcpServers"]} if info.get("mcpServers") else {}),
                            })
                        print(json.dumps(rows))
                    else:
                        sys.exit(f"unexpected agy args: {args}")

                elif host == "grok":
                    st = json.loads((state_dir / "grok.json").read_text(encoding="utf-8"))
                    if args == ["plugin", "marketplace", "update", "whichguy"]:
                        st["catalog_refreshed"] = True
                        (state_dir / "grok.json").write_text(json.dumps(st), encoding="utf-8")
                    elif len(args) == 3 and args[:2] == ["plugin", "update"]:
                        pname = args[2]
                        if st.get("catalog_refreshed") and pname in st["installed"]:
                            dest = Path(st["installed"][pname]["path"])
                            copy_pkg(pname, dest)
                            st["installed"][pname]["version"] = targets[pname]
                            (state_dir / "grok.json").write_text(json.dumps(st), encoding="utf-8")
                    elif len(args) == 4 and args[:2] == ["plugin", "install"] and args[3] == "--trust":
                        pname = args[2]
                        if st.get("catalog_refreshed"):
                            dest = home / ".grok" / "installed-plugins" / f"{pname}-b923f37c"
                            copy_pkg(pname, dest)
                            st["installed"][pname] = {"version": targets[pname], "path": str(dest)}
                            (state_dir / "grok.json").write_text(json.dumps(st), encoding="utf-8")
                    elif args == ["plugin", "list", "--json"]:
                        rows = []
                        for pname, info in st["installed"].items():
                            rows.append({
                                "status": "installed",
                                "name": pname,
                                "repo_key": f"{pname}-b923f37c",
                                "version": info["version"],
                                "path": info["path"],
                                "marketplace": "whichguy",
                            })
                        print(json.dumps(rows))
                    else:
                        sys.exit(f"unexpected grok args: {args}")
            """),
            encoding="utf-8",
        )
        for cli in ("claude", "codex", "agy", "grok"):
            wrapper = self.bin_dir / cli
            wrapper.write_text(
                f"#!/bin/sh\nexec {json.dumps(sys.executable)} -B {json.dumps(str(driver))} {cli} \"$@\"\n",
                encoding="utf-8",
            )
            wrapper.chmod(0o755)

    def invoke(
        self, *args: str, env: dict[str, str] | None = None, umask: int | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--repo", str(self.repo), *args],
            env=env or self.env,
            capture_output=True,
            text=True,
            timeout=30,
            **({"umask": umask} if umask is not None else {}),
        )

    def logged_commands(self) -> list[dict]:
        if not self.log_file.is_file():
            return []
        return [json.loads(line) for line in self.log_file.read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_check_only_detects_stale_versions_and_missing_new_skills_without_mutating(self) -> None:
        result = self.invoke("--check-only")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        report = json.loads(result.stderr)
        self.assertEqual(report["status"], "blocked")
        for host in ("claude", "codex", "antigravity", "grok", "cursor"):
            self.assertEqual(report["hosts"][host]["status"], "failed", host)
        # Only list commands ran; no update/upgrade/install command executed.
        for entry in self.logged_commands():
            self.assertIn("list", entry["args"], entry)

    def test_refreshes_all_hosts_together_and_verifies_shiploop_and_new_skills(self) -> None:
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "refreshed")
        exp_plugins = {p["plugin"]: p for p in report["expected"]["plugins"]}
        self.assertEqual(exp_plugins["skill-craft"]["plugin_version"], "5.0.0")
        self.assertEqual(exp_plugins["skill-craft"]["skills"], ["skill-interop"])
        self.assertEqual(exp_plugins["shiploop"]["plugin_version"], "1.0.0")
        self.assertEqual(exp_plugins["shiploop"]["shiploop_version"], "2.21.8")
        self.assertEqual(exp_plugins["shiploop"]["skills"], ["improve", "shiploop"])

        # Assert skill-craft upgrades BEFORE shiploop installs on Claude/Antigravity/Grok.
        cmds = self.logged_commands()
        claude_cmds = [c["args"] for c in cmds if c["host"] == "claude"]
        self.assertLess(
            claude_cmds.index(["plugin", "update", "skill-craft@whichguy", "--scope", "user"]),
            claude_cmds.index(["plugin", "install", "shiploop@whichguy", "--scope", "user"]),
        )

        for host in ("claude", "codex", "antigravity", "grok", "cursor"):
            info = report["hosts"][host]
            self.assertEqual(info["status"], "ok", info)
            self.assertEqual(info["plugins"]["skill-craft"]["version"], "5.0.0")
            self.assertEqual(info["plugins"]["skill-craft"]["skill_count"], 1)
            self.assertEqual(info["plugins"]["shiploop"]["version"], "1.0.0")
            self.assertEqual(info["plugins"]["shiploop"]["shiploop_version"], "2.21.8")
            self.assertEqual(info["plugins"]["shiploop"]["skill_count"], 2)

        # Follow-up --check-only now passes cleanly.
        checked = self.invoke("--check-only")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(json.loads(checked.stdout)["status"], "verified")

    def test_check_only_catches_inner_shiploop_version_drift_even_when_bundle_version_matches(self) -> None:
        self.assertEqual(self.invoke().returncode, 0)
        agy_shiploop = self.home / ".gemini" / "config" / "plugins" / "shiploop" / "skills" / "shiploop" / "SKILL.md"
        agy_shiploop.write_text(agy_shiploop.read_text(encoding="utf-8").replace("2.21.8", "2.20.0"), encoding="utf-8")
        checked = self.invoke("--check-only", "--host", "antigravity")
        self.assertEqual(checked.returncode, 1)
        report = json.loads(checked.stderr)
        self.assertEqual(report["hosts"]["antigravity"]["status"], "failed")
        self.assertEqual(
            report["hosts"]["antigravity"]["plugins"]["shiploop"]["tree"]["version_mismatches"],
            {"shiploop": {"expected": "2.21.8", "installed": "2.20.0"}},
        )

    def test_codex_companion_migrates_after_main_and_is_visible_only_to_codex(self) -> None:
        self._write_codex_companion()
        self._seed_legacy_codex_shiploop()
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        hosts = json.loads(result.stdout)["hosts"]
        commands = [c["args"] for c in self.logged_commands() if c["host"] == "codex"]
        main_upgrade = commands.index(["plugin", "marketplace", "upgrade", "whichguy"])
        companion_add = commands.index(["plugin", "add", "shiploop-hooks@whichguy"])
        self.assertIn(
            ["plugin", "list", "--marketplace", "whichguy", "--json"], commands[main_upgrade + 1:companion_add]
        )
        for host, result in hosts.items():
            self.assertEqual("shiploop-hooks" in result["plugins"], host == "codex")

    def test_selective_codex_marketplace_upgrade_also_verifies_installed_shiploop_pair(self) -> None:
        self._write_codex_companion()
        self._seed_legacy_codex_shiploop()
        result = self.invoke("--host", "codex", "--plugin", "skill-craft")
        self.assertEqual(result.returncode, 0, result.stderr)
        plugins = json.loads(result.stdout)["hosts"]["codex"]["plugins"]
        self.assertEqual(plugins["shiploop"]["status"], "ok")
        self.assertEqual(plugins["shiploop-hooks"]["status"], "ok")

    def test_codex_check_only_selected_skill_still_checks_installed_hook_pair(self) -> None:
        self._write_codex_companion()
        refreshed = self.invoke("--host", "codex", "--plugin", "shiploop-hooks")
        self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
        hook = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop-hooks" / "1.0.0"
        stop = hook / "skills" / "shiploop" / "scripts" / "stop"
        stop.chmod(0o700)
        checked = self.invoke("--host", "codex", "--plugin", "skill-craft", "--check-only")
        self.assertEqual(checked.returncode, 1)
        report = json.loads(checked.stderr)
        self.assertIn("shiploop-hooks", report["hosts"]["codex"]["plugins"])
        self.assertEqual(stop.stat().st_mode & 0o777, 0o700)

    def test_codex_check_only_checks_all_known_installed_packages_after_explicit_filter(self) -> None:
        self._write_codex_companion()
        refreshed = self.invoke("--host", "codex")
        self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
        checked = self.invoke("--host", "codex", "--plugin", "shiploop", "--check-only")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        names = set(json.loads(checked.stdout)["hosts"]["codex"]["plugins"])
        self.assertEqual(names, {"shiploop", "skill-craft", "shiploop-hooks"})

    def test_codex_marketplace_upgrade_uses_scoped_creation_mask(self) -> None:
        self._write_codex_companion()
        probe = self.root / "umask-probe"
        result = self.invoke(
            "--host", "codex", "--plugin", "skill-craft",
            env=dict(
                self.env,
                FAKE_CODEX_UMASK_PROBE=str(probe),
                FAKE_CODEX_UMASK_RESULT=str(self.root / "umask-result"),
            ),
            umask=0o077,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "umask-result").read_text(encoding="utf-8"), "0o644")

    def test_opt_in_mode_repair_restores_only_verified_private_700_files(self) -> None:
        self._write_codex_companion()
        first = self.invoke("--host", "codex", "--plugin", "shiploop-hooks")
        self.assertEqual(first.returncode, 0, first.stderr)
        repaired = self.invoke(
            "--host", "codex", "--plugin", "shiploop-hooks", "--repair-codex-hook-modes",
            env=dict(self.env, FAKE_CODEX_MODE_FAULT="1", FAKE_CODEX_PRIVATE_ROOTS="1"),
        )
        self.assertEqual(repaired.returncode, 0, repaired.stderr)
        report = json.loads(repaired.stdout)
        self.assertGreater(len(report["hosts"]["codex"]["repaired_executable_modes"]), 0)
        cache = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop-hooks" / "1.0.0"
        stop = cache / "skills" / "shiploop" / "scripts" / "stop"
        self.assertEqual(stop.stat().st_mode & 0o777, 0o711)
        checked = self.invoke("--host", "codex", "--plugin", "shiploop-hooks", "--check-only")
        self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_opt_in_mode_repair_fails_closed_without_mutating_when_sibling_bytes_differ(self) -> None:
        self._write_codex_companion()
        first = self.invoke("--host", "codex", "--plugin", "shiploop-hooks")
        self.assertEqual(first.returncode, 0, first.stderr)
        result = self.invoke(
            "--host", "codex", "--plugin", "shiploop-hooks", "--repair-codex-hook-modes",
            env=dict(self.env, FAKE_CODEX_MODE_FAULT="1", FAKE_CODEX_PRIVATE_ROOTS="1", FAKE_CODEX_BYTE_FAULT="1"),
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("changed hook bytes", result.stderr)
        cache = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop-hooks" / "1.0.0"
        stop = cache / "skills" / "shiploop" / "scripts" / "stop"
        self.assertEqual(stop.stat().st_mode & 0o777, 0o700)

    def test_mode_repair_refuses_check_only_and_live_override(self) -> None:
        for args in (
            ("--host", "codex", "--check-only", "--repair-codex-hook-modes"),
            ("--host", "codex", "--allow-live", "--repair-codex-hook-modes"),
            ("--host", "codex", "--allow-unreleased", "--repair-codex-hook-modes"),
            ("--host", "codex", "--marketplace", "other", "--repair-codex-hook-modes"),
            ("--host", "claude", "--repair-codex-hook-modes"),
            ("--repair-codex-hook-modes",),
        ):
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertEqual(result.returncode, 1)
                self.assertIn("repair-codex-hook-modes", result.stderr)

    def test_codex_mode_repair_refuses_unknown_live_process_state_before_refresh(self) -> None:
        self._write_codex_companion()
        result = self.invoke(
            "--host", "codex", "--plugin", "shiploop-hooks", "--repair-codex-hook-modes",
            env=dict(self.env, RELEASE_REFRESH_PS_FILE=str(self.root / "missing-ps-snapshot")),
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot establish live plugin process state", result.stderr)
        self.assertNotIn("No such file", result.stderr)
        self.assertFalse(any(
            entry["args"][:3] == ["plugin", "marketplace", "upgrade"]
            for entry in self.logged_commands()
        ))

    def test_codex_companion_install_waits_for_empty_main_registration(self) -> None:
        self._write_codex_companion()
        result = self.invoke("--host", "codex", env=dict(self.env, FAKE_STALE_CODEX_HOOKS="1"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("invalid Codex hook declaration", result.stderr)
        self.assertNotIn(
            ["plugin", "add", "shiploop-hooks@whichguy"],
            [c["args"] for c in self.logged_commands()],
        )

    def test_codex_companion_install_waits_for_current_version_marker(self) -> None:
        self._write_codex_companion()
        for override, diagnostic in (
            ("missing", "missing or symlinked Codex hook asset"),
            ("0.9.0\n", "must contain companion version 1.0.0 and a newline"),
            ("1.0.0", "must contain companion version 1.0.0 and a newline"),
        ):
            with self.subTest(marker=override):
                result = self.invoke("--host", "codex", env=dict(self.env, FAKE_CODEX_HOOK_MARKER=override))
                self.assertEqual(result.returncode, 1)
                self.assertIn(diagnostic, result.stderr)
                self.assertIn("shiploop-hooks-version", result.stderr)
                self.assertNotIn(
                    ["plugin", "add", "shiploop-hooks@whichguy"],
                    [c["args"] for c in self.logged_commands()],
                )

    def test_codex_companion_readback_checks_main_version_marker_in_marketplace_source(self) -> None:
        self._write_codex_companion()
        refreshed = self.invoke("--host", "codex", "--plugin", "shiploop-hooks")
        self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
        source = self.home / ".codex" / ".tmp" / "marketplaces" / "whichguy" / "plugins" / "shiploop"
        (source / ".codex-plugin" / "shiploop-hooks-version").write_text("1.0.1\n", encoding="utf-8")
        result = self.invoke("--host", "codex", "--plugin", "shiploop-hooks", "--check-only")
        self.assertEqual(result.returncode, 1)
        self.assertIn("must contain companion version 1.0.0 and a newline", result.stderr)

    def test_codex_companion_install_waits_for_unique_executable_main_cache(self) -> None:
        self._write_codex_companion()
        for fault, diagnostic in (
            ("multiple_versions", "requires exactly the active version 1.0.0; found 0.9.0-rc.1, 1.0.0"),
            ("not_executable", "requires a contained executable CLI"),
        ):
            with self.subTest(fault=fault):
                result = self.invoke("--host", "codex", env=dict(self.env, FAKE_CODEX_MAIN_CACHE_FAULT=fault))
                self.assertEqual(result.returncode, 1)
                self.assertIn(diagnostic, result.stderr)
                self.assertNotIn(
                    ["plugin", "add", "shiploop-hooks@whichguy"],
                    [c["args"] for c in self.logged_commands()],
                )

    def test_codex_companion_readback_detects_duplicate_version_or_nonexecutable_main_cache(self) -> None:
        self._write_codex_companion()
        refreshed = self.invoke("--host", "codex", "--plugin", "shiploop-hooks")
        self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
        cache = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop"
        (cache / "notes").mkdir()
        checked = self.invoke("--host", "codex", "--plugin", "shiploop-hooks", "--check-only")
        self.assertEqual(checked.returncode, 0, checked.stderr)
        duplicate = cache / "0.9.0"
        duplicate.mkdir()
        checked = self.invoke("--host", "codex", "--plugin", "shiploop-hooks", "--check-only")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("found 0.9.0, 1.0.0", checked.stderr)
        duplicate.rmdir()
        (cache / "1.0.0" / "skills" / "shiploop" / "scripts" / "shiploop").chmod(0o644)
        checked = self.invoke("--host", "codex", "--plugin", "shiploop-hooks", "--check-only")
        self.assertEqual(checked.returncode, 1)
        self.assertIn("requires a contained executable CLI", checked.stderr)

    def test_codex_companion_readback_detects_changed_executable_payload(self) -> None:
        source_script = self._write_codex_companion()
        refreshed = self.invoke("--host", "codex", "--plugin", "shiploop-hooks")
        self.assertEqual(refreshed.returncode, 0, refreshed.stderr)
        cache = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop-hooks" / "1.0.0"
        rel = source_script.relative_to(self.repo / "plugins" / "shiploop-hooks")
        (cache / rel).write_text("# changed hook helper\n", encoding="utf-8")
        result = self.invoke("--host", "codex", "--plugin", "shiploop-hooks", "--check-only")
        self.assertEqual(result.returncode, 1)
        trees = json.loads(result.stderr)["hosts"]["codex"]["plugins"]["shiploop-hooks"]["trees"]
        self.assertEqual(trees[0]["hook_payload_mismatches"], {"differing": [rel.as_posix()]})

    def test_selective_codex_refresh_guards_live_process_in_hook_companion(self) -> None:
        self._write_codex_companion()
        live = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop-hooks" / "1.0.0"
        self.ps_file.write_text(f"41001 python3 {live}/skills/shiploop/scripts/stop\n", encoding="utf-8")
        result = self.invoke("--host", "codex", "--plugin", "skill-craft")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stderr)["hosts"]["codex"]["status"], "blocked")
        self.assertEqual(self.logged_commands(), [])

    def test_check_only_catches_byte_drift_in_helper_files_when_versions_match(self) -> None:
        self.assertEqual(self.invoke().returncode, 0)
        # Matching SKILL.md version, but differing helper file content in Claude's installed cache.
        claude_helper = (
            self.home / ".claude" / "plugins" / "cache" / "whichguy" / "shiploop" / "1.0.0"
            / "skills" / "shiploop" / "scripts" / "extra.py"
        )
        claude_helper.parent.mkdir(parents=True, exist_ok=True)
        claude_helper.write_text("# stale extra helper\n", encoding="utf-8")
        checked = self.invoke("--check-only", "--host", "claude")
        self.assertEqual(checked.returncode, 1)
        report = json.loads(checked.stderr)
        self.assertEqual(report["hosts"]["claude"]["status"], "failed")
        self.assertEqual(
            report["hosts"]["claude"]["plugins"]["shiploop"]["tree"]["byte_mismatches"],
            {"extra": ["shiploop/scripts/extra.py"]},
        )

    def test_live_run_guard_protects_real_profiles_and_ignores_throwaway_e2e_homes(self) -> None:
        # Throwaway E2E home does NOT block refreshing the user's real Codex profile.
        self.ps_file.write_text(
            "41001 python3 /tmp/e2e-run/home/.codex/plugins/cache/whichguy/shiploop/1.0.0/skills/shiploop/scripts/shiploop next\n",
            encoding="utf-8",
        )
        ok_res = self.invoke("--host", "codex")
        self.assertEqual(ok_res.returncode, 0, ok_res.stderr)

        # Real profile live processes block Codex, Antigravity, and Grok unless --allow-live is set.
        codex_live = self.home / ".codex" / "plugins" / "cache" / "whichguy" / "shiploop" / "1.0.0" / "skills/shiploop/scripts/shiploop"
        agy_live = self.home / ".gemini" / "config" / "plugins" / "shiploop" / "skills/shiploop/scripts/shiploop"
        grok_live = self.home / ".grok" / "installed-plugins" / "shiploop-b923f37c" / "skills/shiploop/scripts/shiploop"
        self.ps_file.write_text(
            f"42001 python3 {codex_live} view --serve\n"
            f"42002 python3 {agy_live} next\n"
            f"42003 python3 {grok_live} complete\n",
            encoding="utf-8",
        )
        blocked = self.invoke("--host", "codex", "--host", "antigravity", "--host", "grok")
        self.assertEqual(blocked.returncode, 1)
        report = json.loads(blocked.stderr)
        for host in ("codex", "antigravity", "grok"):
            self.assertEqual(report["hosts"][host]["status"], "blocked", host)
            self.assertEqual(len(report["hosts"][host]["live_processes"]), 1)

        allowed = self.invoke("--host", "codex", "--host", "antigravity", "--host", "grok", "--allow-live")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_refuses_pending_change_notes_or_unsynced_views_without_override(self) -> None:
        note = self.repo / "changes" / "shiploop" / "pending.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\nbump: patch\n---\npending change\n", encoding="utf-8")
        blocked = self.invoke("--dry-run")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("pending unreleased change notes", blocked.stderr)
        self.assertEqual(self.logged_commands(), [])

        override = self.invoke("--dry-run", "--allow-unreleased")
        self.assertEqual(override.returncode, 0, override.stderr)
        self.assertEqual(json.loads(override.stdout)["status"], "dry-run")
        self.assertEqual(self.logged_commands(), [])

    def test_cursor_local_shadow_is_rejected(self) -> None:
        self.assertEqual(self.invoke("--host", "claude").returncode, 0)
        shadow = self.home / ".cursor" / "plugins" / "local" / "shiploop"
        shadow.mkdir(parents=True)
        blocked = self.invoke("--check-only", "--host", "cursor")
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("shadows Claude Code", blocked.stderr)

    def test_optional_grok_absence_vs_required_antigravity_absence(self) -> None:
        bash_bin = shutil.which("bash")
        assert bash_bin is not None
        (self.bin_dir / "bash").symlink_to(Path(bash_bin).resolve())
        (self.bin_dir / "grok").unlink()
        env = dict(self.env, PATH=str(self.bin_dir))
        # Under --host all, missing optional grok is reported as unavailable without failing.
        ok_all = self.invoke(env=env)
        self.assertEqual(ok_all.returncode, 0, ok_all.stderr)
        self.assertEqual(json.loads(ok_all.stdout)["hosts"]["grok"]["status"], "unavailable")

        # Explicitly asking for --host grok when missing fails.
        explicit_grok = self.invoke("--host", "grok", env=env)
        self.assertEqual(explicit_grok.returncode, 1)

        # Missing required antigravity (`agy`) fails --host all.
        (self.bin_dir / "agy").unlink()
        missing_agy = self.invoke(env=env)
        self.assertEqual(missing_agy.returncode, 1)
        self.assertEqual(json.loads(missing_agy.stderr)["hosts"]["antigravity"]["status"], "failed")

    def test_antigravity_skill_craft_mcp_readback_and_resident_mcp_allowed(self) -> None:
        # Add question-cards and illustrated-authoring with host-mcp.json to skill-craft in the fixture repo.
        cat = json.loads((self.repo / "catalog" / "plugins.json").read_text(encoding="utf-8"))
        sc_entry = next(p for p in cat["plugins"] if p["name"] == "skill-craft")
        sc_entry["skills"] = sorted({*sc_entry["skills"], "question-cards", "illustrated-authoring"})
        (self.repo / "catalog" / "plugins.json").write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
        qc_dir = self.repo / "skills" / "question-cards"
        qc_dir.mkdir(parents=True, exist_ok=True)
        (qc_dir / "SKILL.md").write_text("---\nname: question-cards\nversion: 0.6.0\n---\n", encoding="utf-8")
        (qc_dir / "host-mcp.json").write_text(
            json.dumps({
                "mcpServers": {
                    "cards": {
                        "hosts": ["antigravity"],
                        "command": "python3",
                        "args": ["-I", "-B", "${PLUGIN_ROOT}/skills/question-cards/scripts/question_cards_mcp.py"],
                    }
                }
            }),
            encoding="utf-8",
        )
        ia_dir = self.repo / "skills" / "illustrated-authoring"
        ia_dir.mkdir(parents=True, exist_ok=True)
        (ia_dir / "SKILL.md").write_text("---\nname: illustrated-authoring\nversion: 0.7.1\n---\n", encoding="utf-8")
        (ia_dir / "host-mcp.json").write_text(
            json.dumps({
                "mcpServers": {
                    "diagrams": {
                        "hosts": ["antigravity"],
                        "command": "python3",
                        "args": ["-I", "-B", "${PLUGIN_ROOT}/skills/illustrated-authoring/scripts/diagram_annotator_mcp.py"],
                    }
                }
            }),
            encoding="utf-8",
        )
        pkg = self.repo / "plugins" / "skill-craft"
        (pkg / "skills" / "question-cards").mkdir(parents=True, exist_ok=True)
        (pkg / "skills" / "question-cards" / "SKILL.md").write_text("---\nname: question-cards\nversion: 0.6.0\n---\n", encoding="utf-8")
        (pkg / "skills" / "illustrated-authoring").mkdir(parents=True, exist_ok=True)
        (pkg / "skills" / "illustrated-authoring" / "SKILL.md").write_text("---\nname: illustrated-authoring\nversion: 0.7.1\n---\n", encoding="utf-8")
        (pkg / "mcp_config.json").write_text(
            json.dumps({
                "mcpServers": {
                    "cards": {
                        "command": "python3",
                        "args": ["-I", "-B", "${PLUGIN_ROOT}/skills/question-cards/scripts/question_cards_mcp.py"],
                    },
                    "diagrams": {
                        "command": "python3",
                        "args": ["-I", "-B", "${PLUGIN_ROOT}/skills/illustrated-authoring/scripts/diagram_annotator_mcp.py"],
                    },
                }
            }),
            encoding="utf-8",
        )
        ps_file = self.root / "ps.txt"
        ps_file.write_text(
            f"12345 python3 -I -B {self.home}/.gemini/config/plugins/skill-craft/skills/question-cards/scripts/question_cards_mcp.py\n"
            f"12346 /usr/bin/python3 -I -B {self.home}/.gemini/config/plugins/skill-craft/skills/question-cards/scripts/question_cards_mcp.py\n"
            f"12347 /opt/homebrew/Cellar/python@3.15/3.15.3/Frameworks/Python.framework/Versions/3.15/Resources/Python.app/Contents/MacOS/Python -I -B {self.home}/.gemini/config/plugins/skill-craft/skills/question-cards/scripts/question_cards_mcp.py\n"
            f"12348 /opt/homebrew/Cellar/python@3.15/3.15.3/Frameworks/Python.framework/Versions/3.15/Resources/Python.app/Contents/MacOS/Python -I -B {self.home}/.gemini/config/plugins/skill-craft/skills/illustrated-authoring/scripts/diagram_annotator_mcp.py --data-dir={self.home}/.gemini/antigravity/plugin_data/skill-craft\n",
            encoding="utf-8",
        )
        env = dict(self.env, RELEASE_REFRESH_PS_FILE=str(ps_file))
        res = self.invoke("--host", "antigravity", env=env)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)["hosts"]["antigravity"]
        self.assertEqual(data["plugins"]["skill-craft"]["status"], "ok")
        self.assertEqual(data["plugins"]["skill-craft"]["mcpServers"], ["cards", "diagrams"])
        self.assertIn("Reload MCP servers", data["note"])

        # A live shiploop process must STILL block refreshing Antigravity.
        ps_file.write_text(
            f"12345 python3 -I -B {self.home}/.gemini/config/plugins/skill-craft/skills/question-cards/scripts/question_cards_mcp.py\n"
            f"12348 python3 -I -B {self.home}/.gemini/config/plugins/skill-craft/skills/illustrated-authoring/scripts/diagram_annotator_mcp.py\n"
            f"23456 python3 {self.home}/.gemini/config/plugins/shiploop/skills/shiploop/scripts/shiploop next\n",
            encoding="utf-8",
        )
        blocked = self.invoke("--host", "antigravity", env=env)
        self.assertEqual(blocked.returncode, 1)
        self.assertEqual(json.loads(blocked.stderr)["hosts"]["antigravity"]["status"], "blocked")

        # Neon Medium-1: A shiploop process referencing either MCP script in its args MUST still block.
        for script_rel in (
            "question-cards/scripts/question_cards_mcp.py",
            "illustrated-authoring/scripts/diagram_annotator_mcp.py",
        ):
            ps_file.write_text(
                f"34567 python3 {self.home}/.gemini/config/plugins/shiploop/skills/shiploop/scripts/shiploop "
                f"inspect /repo/skills/{script_rel}\n",
                encoding="utf-8",
            )
            blocked_bypass = self.invoke("--host", "antigravity", env=env)
            self.assertEqual(blocked_bypass.returncode, 1)
            self.assertEqual(json.loads(blocked_bypass.stderr)["hosts"]["antigravity"]["status"], "blocked")

        # Neon Low-1: Corrupted or symlinked installed mcp_config.json fails --check-only readback.
        inst_mcp = self.home / ".gemini" / "config" / "plugins" / "skill-craft" / "mcp_config.json"
        saved_bytes = inst_mcp.read_bytes()
        inst_mcp.write_text("{}\n", encoding="utf-8")
        corrupt = self.invoke("--check-only", "--host", "antigravity", env=env)
        self.assertEqual(corrupt.returncode, 1)
        self.assertEqual(json.loads(corrupt.stderr)["hosts"]["antigravity"]["status"], "failed")
        outside = self.root / "outside-mcp.json"
        outside.write_bytes(saved_bytes)
        inst_mcp.unlink()
        inst_mcp.symlink_to(outside)
        symlinked = self.invoke("--check-only", "--host", "antigravity", env=env)
        self.assertEqual(symlinked.returncode, 1)
        self.assertEqual(json.loads(symlinked.stderr)["hosts"]["antigravity"]["status"], "failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
