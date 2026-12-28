#!/usr/bin/env python3
"""Validate complete generated packages without installing or executing skills.

This is an offline payload gate, not proof of host/model execution. Host-specific
validators and installed-consumer tests remain separate release requirements.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys


NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
SCRIPT_SUFFIX_INTERPRETERS = {
    ".py": "python3",
    ".sh": "bash",
    ".js": "node",
    ".cjs": "node",
    ".mjs": "node",
}
CODEX_HOOK_COMPANION = "shiploop-hooks"
CODEX_HOOK_VERSION_MARKER = ".codex-plugin/shiploop-hooks-version"
ANTIGRAVITY_QC_COMPANION = "question-cards-ui"
NON_ANTIGRAVITY_MARKETPLACES = (
    ".claude-plugin/marketplace.json",
    ".agents/plugins/marketplace.json",
    ".cursor-plugin/marketplace.json",
    ".grok-plugin/marketplace.json",
)
CODEX_INTERFACE_TEXT_FIELDS = (
    "displayName",
    "shortDescription",
    "longDescription",
    "developerName",
    "category",
)

NATIVE_SCRIPT_ENTRYPOINTS: dict[str, dict[str, str]] = {
    "ask-agent": {"scripts/ask_agent_workspace.py": "python3"},
    "plan-dispatcher": {"scripts/dispatch.js": "node"},
    "improve": {"runtime/until-loop/scripts/until_loop_ephemeral.py": "python3"},
    "shiploop": {"scripts/shiploop": "python3"},
    "skill-interop": {
        "scripts/marketplace-run.sh": "bash",
        "scripts/scaffold-skill.sh": "bash",
    },
}


def frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        return {}
    body = text[4:text.index("\n---\n", 4)]
    return {
        match[1]: match[2].strip().strip("\"'")
        for match in re.finditer(r"^([A-Za-z][A-Za-z0-9_-]*):[ \t]*([^\n]*)$", body, re.M)
    }


def confined(root: Path, value: str) -> bool:
    if not value.startswith("./") or "\\" in value:
        return False
    if ".." in Path(value).parts:
        return False
    try:
        (root / value).resolve().relative_to(root.resolve())
    except (ValueError, OSError, RuntimeError):
        return False
    return True


def confined_relative(root: Path, value: str) -> bool:
    if not isinstance(value, str) or not value.strip() or value.startswith("/") or "\\" in value:
        return False
    if ".." in Path(value).parts:
        return False
    try:
        (root / value).resolve().relative_to(root.resolve())
    except (ValueError, OSError, RuntimeError):
        return False
    return True


def script_interpreter(path: Path, source: str) -> str | None:
    if path.suffix in SCRIPT_SUFFIX_INTERPRETERS:
        return SCRIPT_SUFFIX_INTERPRETERS[path.suffix]
    first_line = source.splitlines()[0] if source else ""
    if not first_line.startswith("#!"):
        return None
    command = first_line[2:].strip().split()
    if not command:
        return None
    interpreter = Path(command[0]).name
    if interpreter == "env":
        command = command[1:]
        if command[:1] == ["-S"]:
            command = command[1:]
        if not command:
            return None
        interpreter = Path(command[0]).name
    if re.fullmatch(r"python(?:3(?:\.\d+)?)?", interpreter):
        return "python3"
    if interpreter in ("bash", "sh"):
        return "bash"
    if interpreter == "node":
        return "node"
    return None


def validate_script_file(path: Path, expected: str | None) -> str | None:
    if not path.is_file() or path.is_symlink():
        return "is missing or not a regular file"
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return f"is unreadable: {exc}"
    actual = script_interpreter(path, source)
    if actual is None:
        return "is not a recognized script (expected a supported extension or shebang)"
    if expected is not None and actual != expected:
        return f"expected {expected}, found {actual}"
    if expected is None and not path.suffix and not path.stat().st_mode & 0o111:
        return "is an extensionless shebang command but is not executable"
    return None


def validate_script_entrypoints(name: str, skill_root: Path, kind: str, errors: list[str]) -> None:
    declared = NATIVE_SCRIPT_ENTRYPOINTS.get(name)
    if declared is not None:
        for relative, expected in declared.items():
            problem = validate_script_file(skill_root / relative, expected)
            if problem:
                errors.append(f"{kind} declared entrypoint {relative} {problem}")
        return

    scripts = skill_root / "scripts"
    if not scripts.is_dir():
        errors.append(f"{kind} SKILL.md has no runnable bundled script entrypoint")
        return
    for candidate in sorted(scripts.rglob("*")):
        if not candidate.is_file() or candidate.is_symlink():
            continue
        problem = validate_script_file(candidate, None)
        if problem is None:
            return
        if problem.endswith("but is not executable"):
            relative = candidate.relative_to(skill_root).as_posix()
            errors.append(f"{kind} script candidate {relative} {problem}")
            return
    errors.append(f"{kind} SKILL.md has no runnable bundled script entrypoint")


def validate_codex_interface(codex: dict, errors: list[str], *, hook_only: bool = False) -> None:
    interface = codex.get("interface")
    if not isinstance(interface, dict):
        errors.append("Codex interface must be an object")
        return
    for field in CODEX_INTERFACE_TEXT_FIELDS:
        value = interface.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"Codex interface {field} must be a non-empty string")
    capabilities = interface.get("capabilities")
    if not isinstance(capabilities, list) or not capabilities or not all(
        isinstance(value, str) and value.strip() for value in capabilities
    ):
        errors.append("Codex interface capabilities must be a non-empty string array")
    if hook_only:
        if "defaultPrompt" in interface:
            errors.append("Codex hooks companion must not advertise skill prompts")
        return
    prompts = interface.get("defaultPrompt")
    if not isinstance(prompts, list) or not prompts or len(prompts) > 3 or not all(
        isinstance(value, str) and value.strip() and len(value) <= 128 for value in prompts
    ):
        errors.append("Codex interface defaultPrompt must contain one to three short strings")


HOOK_FILES = {
    "hooks.json": ("${CLAUDE_PLUGIN_ROOT}", None),
    "codex.json": ("$PLUGIN_ROOT", ".codex-plugin"),
    "cursor.json": ("${CURSOR_PLUGIN_ROOT}", ".cursor-plugin"),
}


def validate_hooks(package: Path, skills: list[str], errors: list[str]) -> None:
    """Hooks may only be the generated per-host files, each running a bundled skill's own script."""
    hook_dir = package / "hooks"
    present = sorted(item.name for item in hook_dir.iterdir()) if hook_dir.is_dir() else []
    for file_name in present:
        if file_name not in HOOK_FILES:
            errors.append(f"hooks/{file_name}: not a generated host hook file")
    for file_name, (variable, adapter) in HOOK_FILES.items():
        if adapter is not None:
            try:
                manifest = json.loads((package / adapter / "plugin.json").read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ValueError):
                manifest = {}
            declared = manifest.get("hooks") if isinstance(manifest, dict) else None
            expected = f"./hooks/{file_name}" if file_name in present else None
            if declared != expected:
                errors.append(f"{adapter}/plugin.json: hooks must be {expected!r}, found {declared!r}")
        if file_name not in present:
            continue
        try:
            data = json.loads((hook_dir / file_name).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"hooks/{file_name}: unreadable or invalid JSON: {exc}")
            continue
        if package.name == "shiploop" and file_name == "codex.json" and data == {"hooks": {}}:
            # Codex uses this explicit empty override to suppress its Claude fallback.
            marker = package / CODEX_HOOK_VERSION_MARKER
            try:
                version = marker.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                version = ""
            if not version.endswith("\n") or not SEMVER.fullmatch(version[:-1]):
                errors.append(f"hooks/codex.json: empty override requires {CODEX_HOOK_VERSION_MARKER}")
            continue
        groups = (data.get("hooks") or {}) if isinstance(data, dict) else {}
        entries = []
        for _event, items in groups.items() if isinstance(groups, dict) else ():
            for item in items if isinstance(items, list) else ():
                entries.extend(item.get("hooks", [item]) if isinstance(item, dict) else [item])
        if not entries:
            errors.append(f"hooks/{file_name}: declares no hook commands")
        pattern = re.compile(re.escape(variable) + r"/skills/([a-z0-9][a-z0-9-]*)/scripts/([A-Za-z0-9._-]+)")
        for entry in entries:
            command = entry.get("command") if isinstance(entry, dict) else None
            match = pattern.fullmatch(command) if isinstance(command, str) else None
            if match:
                target = package / "skills" / match.group(1) / "scripts" / match.group(2)
            else:
                target = None
            if (not match or match.group(1) not in skills or target is None or not target.is_file()
                    or not os.access(target, os.X_OK)):
                errors.append(f"hooks/{file_name}: command must run an executable in a bundled "
                              f"skills/<skill>/scripts/ via {variable}: {command!r}")

    root_hooks = package / "hooks.json"
    if root_hooks.is_file():
        try:
            data = json.loads(root_hooks.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"hooks.json: unreadable or invalid JSON: {exc}")
            data = None
        if data is not None:
            if not isinstance(data, dict) or not data:
                errors.append("hooks.json: declares no hook commands")
            else:
                entries = []
                for spec in data.values():
                    if not isinstance(spec, dict):
                        continue
                    for items in spec.values():
                        if not isinstance(items, list):
                            continue
                        for item in items:
                            if isinstance(item, dict) and isinstance(item.get("hooks"), list):
                                entries.extend(item["hooks"])
                            else:
                                entries.append(item)
                if not entries:
                    errors.append("hooks.json: declares no hook commands")
                pattern = re.compile(r"\./skills/([a-z0-9][a-z0-9-]*)/scripts/([A-Za-z0-9._-]+)")
                for entry in entries:
                    command = entry.get("command") if isinstance(entry, dict) else None
                    match = pattern.fullmatch(command) if isinstance(command, str) else None
                    target = package / "skills" / match[1] / "scripts" / match[2] if match else None
                    if (not match or match[1] not in skills or not target.is_file()
                            or not os.access(target, os.X_OK)):
                        errors.append(f"hooks.json: command must run an executable in a bundled "
                                      f"skills/<skill>/scripts/ via ./: {command!r}")


def validate_package(package: Path) -> list[str]:
    """Return all actionable errors, including malformed/unreadable payloads."""
    errors: list[str] = []
    name = package.name
    if not package.is_dir() or package.is_symlink():
        return [f"{package}: package must be a real directory"]
    if not NAME.fullmatch(name):
        errors.append("package folder must be a normalized plugin name")

    links = sorted(
        item.relative_to(package).as_posix()
        for item in package.rglob("*")
        if item.is_symlink()
    )
    if links:
        return [f"residual symlink in payload: {relative}" for relative in links]

    hook_only = name == CODEX_HOOK_COMPANION
    qc_only = name == ANTIGRAVITY_QC_COMPANION
    if hook_only:
        expected = {".codex-plugin", "LICENSE", "hooks", "skills"}
        for item in sorted(package.iterdir()):
            if item.name not in expected:
                errors.append(f"{item.name}: not part of a Codex hooks companion")
        for relative, entry in (
            (".codex-plugin", "plugin.json"),
            ("hooks", "codex.json"),
            ("skills", "shiploop"),
            ("skills/shiploop", "scripts"),
        ):
            directory = package / relative
            if not directory.is_dir() or {item.name for item in directory.iterdir()} != {entry}:
                errors.append(f"{relative}: must contain only {entry}")
    elif qc_only:
        expected = {".antigravity-plugin", "LICENSE", "README.md", "assets", "bin", "mcp_config.json"}
        actual = {item.name for item in package.iterdir()}
        for item in sorted(actual - expected):
            errors.append(f"{item}: not part of an Antigravity MCP companion")
        for missing in sorted(expected - actual):
            errors.append(f"missing {missing} in Antigravity MCP companion")
        for relative, entry in (
            (".antigravity-plugin", "plugin.json"),
            ("assets", "icon.png"),
        ):
            directory = package / relative
            if not directory.is_dir() or {item.name for item in directory.iterdir()} != {entry}:
                errors.append(f"{relative}: must contain only {entry}")
        bin_dir = package / "bin"
        expected_bin = {"question-cards-mcp.py", "render_core.py", "cards.html", "ext-apps-bridge.min.js"}
        if not bin_dir.is_dir() or {item.name for item in bin_dir.iterdir()} != expected_bin:
            errors.append("bin: must contain exact question-cards-ui runtime files")
        else:
            mcp_py = bin_dir / "question-cards-mcp.py"
            if mcp_py.is_symlink() or not mcp_py.is_file() or not os.access(mcp_py, os.X_OK):
                errors.append("bin/question-cards-mcp.py must be an executable regular file")
        mcp_cfg_path = package / "mcp_config.json"
        try:
            mcp_cfg = json.loads(mcp_cfg_path.read_text(encoding="utf-8"))
            cards = (mcp_cfg.get("mcpServers") or {}).get("cards") if isinstance(mcp_cfg, dict) else None
            if not isinstance(cards, dict) or cards.get("command") != "python3":
                errors.append("mcp_config.json: mcpServers.cards must use command 'python3'")
            elif "${PLUGIN_ROOT}/bin/question-cards-mcp.py" not in (cards.get("args") or []):
                errors.append("mcp_config.json: mcpServers.cards must invoke ${PLUGIN_ROOT}/bin/question-cards-mcp.py")
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"mcp_config.json: missing/unreadable/invalid JSON: {exc}")

    for required in (("LICENSE",) if hook_only else ("LICENSE", "README.md")):
        target = package / required
        try:
            if not target.is_file() or not target.read_text(encoding="utf-8").strip():
                errors.append(f"missing or empty {required}")
        except (OSError, UnicodeError) as exc:
            errors.append(f"unreadable {required}: {exc}")

    manifests: dict[str, dict] = {}
    adapters = () if qc_only else ((".codex-plugin",) if hook_only else (".claude-plugin", ".codex-plugin"))
    for adapter in adapters:
        relative = f"{adapter}/plugin.json"
        try:
            manifest = json.loads((package / relative).read_text(encoding="utf-8"))
            if not isinstance(manifest, dict):
                raise ValueError("manifest must be an object")
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"{relative}: missing/unreadable/invalid JSON: {exc}")
            continue
        manifests[adapter] = manifest
        if manifest.get("name") != name:
            errors.append(f"{relative}: name must match folder {name}")
        if not SEMVER.fullmatch(str(manifest.get("version", ""))):
            errors.append(f"{relative}: version must be semantic version")
        for key in ("description", "license"):
            if not isinstance(manifest.get(key), str) or not manifest[key].strip():
                errors.append(f"{relative}: missing {key}")
        for key in ("skills", "apps", "mcpServers", "icon"):
            value = manifest.get(key)
            if value is None or (key == "mcpServers" and isinstance(value, dict)):
                continue
            if not isinstance(value, str) or not confined(package, value):
                errors.append(f"{relative}: {key} must be a confined ./ package path")
            elif not (package / value).exists():
                errors.append(f"{relative}: missing declared {key} path {value}")
        if adapter == ".claude-plugin" and "hooks" in manifest:
            errors.append(f"{relative}: Claude hooks use the default hooks/hooks.json, not a manifest field")

    skills_dir = package / "skills"
    skills = sorted(item.name for item in skills_dir.iterdir()
                    if item.is_dir()) if skills_dir.is_dir() else []
    if hook_only:
        if skills != ["shiploop"]:
            errors.append("Codex hooks companion must bundle only the ShipLoop runtime")
    elif qc_only:
        if skills:
            errors.append("Antigravity MCP companion must bundle no skills/")
    elif not skills:
        errors.append("package bundles no skills/<skill>/SKILL.md")
    validate_hooks(package, skills, errors)

    base = manifests.get(".claude-plugin", {})
    codex = manifests.get(".codex-plugin", {})
    if base and codex:
        for field in ("name", "version", "description", "license"):
            if codex.get(field) != base.get(field):
                errors.append(f"manifest {field} differs across host adapters")
    agy_path = package / ".antigravity-plugin" / "plugin.json"
    if qc_only and not agy_path.is_file():
        errors.append(".antigravity-plugin/plugin.json: required for Antigravity MCP companion")
    if agy_path.exists():
        try:
            agy = json.loads(agy_path.read_text(encoding="utf-8"))
            if not isinstance(agy, dict):
                raise ValueError("manifest must be an object")
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f".antigravity-plugin/plugin.json: missing/unreadable/invalid JSON: {exc}")
            agy = {}
        if agy:
            if agy.get("name") != name:
                errors.append(f".antigravity-plugin/plugin.json: name must match folder {name}")
            if not isinstance(agy.get("displayName"), str) or not agy["displayName"].strip():
                errors.append(".antigravity-plugin/plugin.json: missing displayName")
            if not SEMVER.fullmatch(str(agy.get("version", ""))):
                errors.append(".antigravity-plugin/plugin.json: version must be semantic version")
            if not isinstance(agy.get("description"), str) or not agy["description"].strip():
                errors.append(".antigravity-plugin/plugin.json: missing description")
            logo = agy.get("logo")
            if logo is not None:
                if not confined_relative(package, logo) or not (package / logo).is_file():
                    errors.append(f".antigravity-plugin/plugin.json: logo missing or escaping: {logo!r}")
            for ignored in ("license", "keywords"):
                if ignored in agy:
                    errors.append(f".antigravity-plugin/plugin.json: ignored field {ignored!r} must not be emitted")
            if base:
                for field in ("name", "version", "description"):
                    if agy.get(field) != base.get(field):
                        errors.append(f".antigravity-plugin/plugin.json: manifest {field} differs across host adapters")
    if codex:
        if hook_only:
            if any(key in codex for key in ("skills", "apps", "mcpServers")):
                errors.append("Codex hooks companion must declare only hooks")
            if codex.get("hooks") != "./hooks/codex.json":
                errors.append("Codex hooks companion must declare ./hooks/codex.json")
        elif codex.get("skills") != "./skills/":
            errors.append("Codex skills must declare ./skills/ for the shared package layout")
        validate_codex_interface(codex, errors, hook_only=hook_only)

    cards = set()
    for skill in [] if (hook_only or qc_only) else skills:
        card = skills_dir / skill / "SKILL.md"
        cards.add(card)
        label = f"skills/{skill}/SKILL.md"
        try:
            body = card.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors.append(f"missing/unreadable {label}: {exc}")
            continue
        fields = frontmatter(body)
        if fields.get("name") != skill:
            errors.append(f"{label}: name must match its folder {skill}")
        if not SEMVER.fullmatch(fields.get("version", "")):
            errors.append(f"{label}: version must be semantic version")
        if not fields.get("license"):
            errors.append(f"{label}: missing license")
        kind = re.search(r"^\s+kind:\s*(\S+)\s*$", body.split("\n---\n", 1)[0], re.M)
        if kind and kind[1] in ("script-backed", "mixed"):
            validate_script_entrypoints(skill, card.parent, kind[1], errors)

    for item in package.rglob("*"):
        relative = item.relative_to(package).as_posix()
        if not item.is_file():
            continue
        if item.name == "SKILL.md" and item not in cards:
            errors.append(f"additional public SKILL.md in payload: {relative}")
        if item.suffix == ".py" or (item.parent.name == "scripts" and not item.suffix):
            try:
                source = item.read_text(encoding="utf-8")
                if item.suffix == ".py" or source.startswith("#!/usr/bin/env python"):
                    ast.parse(source, filename=relative)
            except SyntaxError as exc:
                errors.append(f"invalid Python {relative}:{exc.lineno}: {exc.msg}")
            except (OSError, UnicodeError) as exc:
                errors.append(f"unreadable script {relative}: {exc}")
    return errors


def validate_antigravity_marketplace(root: Path, packages: list[Path]) -> list[str]:
    """Validate .antigravity-plugin/marketplace.json against every plugin package zip."""
    errors: list[str] = []
    mp_path = root / ".antigravity-plugin" / "marketplace.json"
    try:
        catalog = json.loads(mp_path.read_text(encoding="utf-8"))
        if not isinstance(catalog, dict):
            raise ValueError("marketplace must be an object")
    except (OSError, UnicodeError, ValueError) as exc:
        return [f".antigravity-plugin/marketplace.json: unreadable/invalid JSON: {exc}"]
    if catalog.get("name") != "whichguy":
        errors.append(f".antigravity-plugin/marketplace.json: name must be 'whichguy', found {catalog.get('name')!r}")
    plugins = catalog.get("plugins")
    by_pkg = {p.name: p for p in packages}
    if not isinstance(plugins, list) or len(plugins) != len(packages):
        return errors + [
            f".antigravity-plugin/marketplace.json: plugins must list {len(packages)} entries "
            f"({sorted(by_pkg)}), found {len(plugins) if isinstance(plugins, list) else type(plugins).__name__}"
        ]
    zip_helper = root / "scripts" / "antigravity-zip.py"
    if not zip_helper.is_file():
        zip_helper = Path(__file__).resolve().parent / "antigravity-zip.py"
    seen: set[str] = set()
    for entry in plugins:
        if not isinstance(entry, dict):
            errors.append(".antigravity-plugin/marketplace.json: plugin entry must be an object")
            continue
        pname = entry.get("name")
        if pname not in by_pkg or pname in seen:
            errors.append(f".antigravity-plugin/marketplace.json: unexpected or duplicate plugin {pname!r}")
            continue
        seen.add(pname)
        package = by_pkg[pname]
        try:
            pkg_manifest = json.loads((package / ".antigravity-plugin" / "plugin.json").read_text(encoding="utf-8"))
            expected_version = pkg_manifest.get("version")
        except (OSError, UnicodeError, ValueError):
            expected_version = None
        version = entry.get("version")
        if not isinstance(version, str) or not SEMVER.fullmatch(version):
            errors.append(f".antigravity-plugin/marketplace.json ({pname}): plugin version must be semantic version")
        elif expected_version and version != expected_version:
            errors.append(
                f".antigravity-plugin/marketplace.json ({pname}): version {version!r} differs from plugin.json {expected_version!r}"
            )
        source = entry.get("source")
        if not isinstance(source, dict):
            errors.append(f".antigravity-plugin/marketplace.json ({pname}): source must be an object")
            continue
        if source.get("type") != "archive":
            errors.append(f".antigravity-plugin/marketplace.json ({pname}): source.type must be 'archive', found {source.get('type')!r}")
        expected_url = f"https://github.com/whichguy/skill-craft/releases/download/{pname}-v{version}/{pname}-{version}.zip"
        if source.get("url") != expected_url:
            errors.append(
                f".antigravity-plugin/marketplace.json ({pname}): source.url must be {expected_url!r}, found {source.get('url')!r}"
            )
        done = subprocess.run(
            [sys.executable, "-B", str(zip_helper), "--source", str(package), "--sha256"],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            errors.append(f"antigravity-zip.py ({pname}) failed: {(done.stderr or done.stdout).strip()}")
            continue
        expected_sha = done.stdout.strip()
        if source.get("sha256") != expected_sha:
            errors.append(
                f".antigravity-plugin/marketplace.json ({pname}): source.sha256 {source.get('sha256')!r} != zip sha256 {expected_sha!r}"
            )
    return errors


def validate_codex_hook_marketplace(root: Path, companion: Path) -> list[str]:
    errors: list[str] = []
    paths = {
        "version catalog": root / "catalog/shiploop-hooks.json",
        "Codex marketplace": root / ".agents/plugins/marketplace.json",
        "Codex companion manifest": companion / ".codex-plugin/plugin.json",
    }
    data = {}
    for name, path in paths.items():
        try:
            data[name] = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data[name], dict):
                raise ValueError("expected an object")
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
    if errors:
        return errors

    version = data["version catalog"].get("version")
    if data["Codex companion manifest"].get("version") != version:
        errors.append("Codex hooks manifest version differs from catalog/shiploop-hooks.json")
    marketplace_plugins = data["Codex marketplace"].get("plugins")
    entries = [
        entry for entry in marketplace_plugins
        if isinstance(entry, dict) and entry.get("name") == CODEX_HOOK_COMPANION
    ] if isinstance(marketplace_plugins, list) else []
    source = {"source": "local", "path": f"./plugins/{CODEX_HOOK_COMPANION}"}
    if len(entries) != 1 or entries[0].get("version") != version or entries[0].get("source") != source:
        errors.append("Codex marketplace must list the local hooks companion once at its catalog version")

    shiploop = root / "plugins/shiploop"
    try:
        marker = (shiploop / CODEX_HOOK_VERSION_MARKER).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        marker = None
    if marker != f"{version}\n":
        errors.append(f"ShipLoop {CODEX_HOOK_VERSION_MARKER} must match the Codex companion version")
    try:
        main_hooks = json.loads((shiploop / "hooks/codex.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        main_hooks = None
    if main_hooks != {"hooks": {}}:
        errors.append("ShipLoop must carry an explicit empty Codex hook file")
    return errors


def validate_antigravity_qc_marketplace(root: Path, qc_companion: Path) -> list[str]:
    errors: list[str] = []
    try:
        cat_version = json.loads((root / "catalog/question-cards-ui.json").read_text(encoding="utf-8")).get("version")
        manifest_version = json.loads((qc_companion / ".antigravity-plugin/plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, UnicodeError, ValueError) as exc:
        return [f"question-cards-ui version metadata unreadable: {exc}"]
    if manifest_version != cat_version:
        errors.append("question-cards-ui manifest version differs from catalog/question-cards-ui.json")
    for rel in NON_ANTIGRAVITY_MARKETPLACES:
        mp_path = root / rel
        if not mp_path.is_file():
            continue
        try:
            mp = json.loads(mp_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"{rel}: {exc}")
            continue
        if any(isinstance(e, dict) and e.get("name") == ANTIGRAVITY_QC_COMPANION for e in (mp.get("plugins") or [])):
            errors.append(f"{rel}: must not list Antigravity-only {ANTIGRAVITY_QC_COMPANION}")
    return errors


def validate_gemini_extension(root: Path, catalog: dict) -> list[str]:
    errors: list[str] = []
    gem_path = root / "gemini-extension.json"
    try:
        actual = json.loads(gem_path.read_text(encoding="utf-8"))
        if not isinstance(actual, dict):
            raise ValueError("gemini-extension.json must be an object")
    except (OSError, UnicodeError, ValueError) as exc:
        return [f"gemini-extension.json: unreadable/invalid JSON: {exc}"]
    expected = catalog.get("geminiExtension") or {}
    for key in ("name", "version", "description"):
        if actual.get(key) != expected.get(key):
            errors.append(f"gemini-extension.json: {key} {actual.get(key)!r} != {expected.get(key)!r}")
    if not SEMVER.fullmatch(str(actual.get("version", ""))):
        errors.append("gemini-extension.json: version must be semantic version")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", nargs="*", type=Path, help="individual plugin directories")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="checkout or build whose plugins/ and catalogs are checked")
    args = parser.parse_args()
    host_packages: list[Path] = []
    companion = None
    qc_companion = None
    check_antigravity_mp = False
    catalog = None
    if args.packages:
        packages = args.packages
    else:
        leaves = sorted(path.parent.name for path in (args.root / "skills").glob("*/SKILL.md"))
        if not leaves:
            print("FAIL no source skills found", file=sys.stderr)
            return 1
        catalog_path = args.root / "catalog" / "plugins.json"
        if not catalog_path.is_file():
            print(f"FAIL missing {catalog_path}", file=sys.stderr)
            return 1
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        internal = set(catalog.get("internalSkills") or [])
        expected_public = sorted(set(leaves) - internal)
        host_packages = [args.root / "plugins" / p["name"] for p in catalog["plugins"]]
        packages = list(host_packages)
        bundled: list[str] = []
        for p, package in zip(catalog["plugins"], packages):
            p_skills = sorted(path.parent.name for path in (package / "skills").glob("*/SKILL.md"))
            if p_skills != sorted(p["skills"]):
                print(f"FAIL {p['name']}: bundles {p_skills}, catalog has {sorted(p['skills'])}", file=sys.stderr)
                return 1
            if set(p_skills) & internal:
                print(f"FAIL {p['name']}: leaks internal skills {sorted(set(p_skills) & internal)}", file=sys.stderr)
                return 1
            bundled.extend(p_skills)
        if sorted(bundled) != expected_public:
            print(f"FAIL union of plugins has {sorted(bundled)}, expected {expected_public}", file=sys.stderr)
            return 1
        declaration = args.root / "skills/shiploop/host-hooks.json"
        if declaration.is_file() and any(
            plugin["name"] == "shiploop" and "shiploop" in plugin["skills"] for plugin in catalog["plugins"]
        ):
            try:
                hooks = json.loads(declaration.read_text(encoding="utf-8"))["hooks"]
                if any("codex" in hook["hosts"] for hook in hooks):
                    companion = args.root / "plugins" / CODEX_HOOK_COMPANION
                    packages.append(companion)
            except (OSError, UnicodeError, ValueError, KeyError, TypeError) as exc:
                print(f"FAIL {declaration}: invalid hook declarations: {exc}", file=sys.stderr)
                return 1
        if (args.root / "catalog/question-cards-ui.json").is_file() and any(
            plugin["name"] == "skill-craft" and "question-cards" in plugin["skills"] for plugin in catalog["plugins"]
        ):
            qc_companion = args.root / "plugins" / ANTIGRAVITY_QC_COMPANION
            packages.append(qc_companion)
        check_antigravity_mp = (args.root / ".antigravity-plugin" / "marketplace.json").is_file()

    failed = 0
    for package in packages:
        errors = validate_package(package)
        if errors:
            failed += 1
            for error in errors:
                print(f"FAIL {package.name}: {error}", file=sys.stderr)
        else:
            print(f"OK {package.name}: complete marketplace payload")

    extra_errors: list[str] = []
    if check_antigravity_mp:
        antigravity_packages = [*host_packages, qc_companion] if qc_companion is not None else host_packages
        extra_errors.extend(validate_antigravity_marketplace(args.root, antigravity_packages))
    if companion is not None:
        extra_errors.extend(validate_codex_hook_marketplace(args.root, companion))
    if qc_companion is not None:
        extra_errors.extend(validate_antigravity_qc_marketplace(args.root, qc_companion))
    if catalog is not None and (args.root / "gemini-extension.json").exists():
        extra_errors.extend(validate_gemini_extension(args.root, catalog))
    elif catalog is not None:
        extra_errors.append("missing root gemini-extension.json")
    for error in extra_errors:
        print(f"FAIL marketplace: {error}", file=sys.stderr)
    if extra_errors:
        failed += 1

    print(f"marketplace-packages: {len(packages) - min(failed, len(packages))}/{len(packages)} passed (offline payload validation only)")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
