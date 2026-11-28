#!/usr/bin/env python3
"""Check host manifests describe the published shiploop & skill-craft plugins,
and that Improve ships correctly inside shiploop."""
import json
from pathlib import Path

import package_build

root = Path(__file__).resolve().parents[1]
# plugins/ is release output; package tests read a build of the current source.
PLUGINS = package_build.plugins()
catalog = json.loads((root / "catalog" / "plugins.json").read_text(encoding="utf-8"))

for entry in catalog["plugins"]:
    pname = entry["name"]
    plugin = PLUGINS / pname
    claude = json.loads((plugin / ".claude-plugin/plugin.json").read_text())
    codex = json.loads((plugin / ".codex-plugin/plugin.json").read_text())
    for field in ("name", "version", "description", "author", "repository", "license"):
        assert codex[field] == claude[field], f"{pname} host manifest mismatch: {field}"
    assert codex["skills"] == "./skills/", f"{pname}: Codex must discover the packaged skill tree"
    assert "mcpServers" not in codex and "apps" not in codex
    for field in (
        "displayName",
        "shortDescription",
        "longDescription",
        "developerName",
        "category",
    ):
        assert codex["interface"].get(field), f"{pname} Codex interface missing: {field}"
    assert codex["interface"].get("capabilities"), f"{pname} Codex capabilities missing"
    assert codex["interface"].get("defaultPrompt"), f"{pname} Codex default prompt missing"
    assert (plugin / "LICENSE").read_bytes() == (root / "LICENSE").read_bytes()

plugin = PLUGINS / "shiploop"
readme = (plugin / "README.md").read_text()
assert "skills/improve/SKILL.md" in readme, "shiploop package README must list the Improve skill"
improve_skill = plugin / "skills/improve/SKILL.md"
assert improve_skill.is_file(), "Improve must publish inside the shiploop package"
assert (plugin / "skills/improve/README.md").is_file(), \
    "Improve's authored guide must still ship inside the package"
cards = sorted(path.relative_to(plugin).as_posix() for path in plugin.rglob("SKILL.md"))
assert "skills/improve/SKILL.md" in cards, f"Improve missing from discoverable skills: {cards}"
assert not (PLUGINS / "skill-craft" / "skills/improve").exists(), \
    "Improve must not duplicate into skill-craft"
print("improve-plugin.test.py: PASS host metadata parity and Improve ships in shiploop")
