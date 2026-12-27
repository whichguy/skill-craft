"""Plugin CLI responses shared by the hermetic Codex executables."""

import json
import os


def respond(argv, home):
    if argv[:1] != ["plugin"]:
        return
    marketplace = home / "fixture-marketplace"
    catalog = marketplace / ".agents/plugins/marketplace.json"
    if argv[:3] == ["plugin", "marketplace", "add"]:
        if os.environ.get("FAKE_PLUGIN_FAIL"):
            raise SystemExit("no marketplace catalog in " + argv[3])
        packages = [{"name": "shiploop", "version": "9.9.9"}]
        if os.environ.get("FAKE_SPLIT_HOOKS"):
            packages.append({"name": "shiploop-hooks", "version": "1.0.1"})
        catalog.parent.mkdir(parents=True, exist_ok=True)
        catalog.write_text(json.dumps({"name": "whichguy", "plugins": packages}))
        raise SystemExit(0)
    if argv[:3] == ["plugin", "marketplace", "list"]:
        print(json.dumps({"marketplaces": [{"name": "whichguy", "root": str(marketplace)}]}))
        raise SystemExit(0)
    packages = json.loads(catalog.read_text())["plugins"]
    cache = home / "plugins/cache/whichguy"
    if argv[:2] == ["plugin", "add"]:
        plugin_id = argv[2]
        package = next((row for row in packages if f"{row['name']}@whichguy" == plugin_id), None)
        if package is None or os.environ.get("FAKE_PLUGIN_ADD_FAIL") == plugin_id:
            raise SystemExit(f"could not install {plugin_id}")
        root = cache / package["name"] / package["version"]
        manifest = root / ".codex-plugin/plugin.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({**package, "hooks": "./hooks/codex.json"}))
        hooks = root / "hooks/codex.json"
        hooks.parent.mkdir(parents=True, exist_ok=True)
        scripts = root / "skills/shiploop/scripts"
        scripts.mkdir(parents=True, exist_ok=True)
        if package["name"] == "shiploop":
            (scripts / "shiploop").write_text("")
            (scripts.parent / "SKILL.md").write_text("")
            companion = next((row for row in packages if row["name"] == "shiploop-hooks"), None)
            if companion:
                marker = os.environ.get("FAKE_HOOKS_MARKER", companion["version"] + "\n")
                if marker:
                    (manifest.parent / "shiploop-hooks-version").write_text(marker)
        active = (len(packages) == 1 or package["name"] == "shiploop-hooks"
                  or bool(os.environ.get("FAKE_DUPLICATE_HOOKS")))
        command = "$PLUGIN_ROOT/skills/shiploop/scripts/shiploop-keepalive-stop"
        hooks.write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": command}]}]} if active else {}}))
        if active:
            (scripts / "shiploop-keepalive-stop").write_text("")
        raise SystemExit(0)
    if argv[:2] == ["plugin", "list"]:
        rows = [{**package, "pluginId": f"{package['name']}@whichguy", "installed": True, "enabled": True}
                for package in packages if (cache / package["name"] / package["version"]).is_dir()]
        print(json.dumps({"installed": rows}))
        raise SystemExit(0)
    raise SystemExit(f"unexpected plugin operation {argv}")
