"""Manual native probe: python3 test/shiploop-codex-hooks-smoke.py BUILD_ROOT.

Pass the output of scripts/build-packages.py. Requires Codex on PATH.
Uses a local marketplace, an isolated home and read-only hooks/list RPCs.
Runs the generated executables directly, without a Codex turn or approval.
"""

import argparse
import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

MAIN = "shiploop"
COMPANION = "shiploop-hooks"
MARKETPLACE = "whichguy"
MANIFEST = ".codex-plugin/plugin.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    path.write_text(json.dumps(value) + "\n")


def inventory(cwd, env):
    def timeout(*_):
        raise TimeoutError("Codex hook inventory did not answer")

    previous = signal.signal(signal.SIGALRM, timeout)
    try:
        with subprocess.Popen(
            ["codex", "app-server"], cwd=cwd, env=env, text=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ) as server:
            def send(method, params, request_id=None):
                message = {"method": method, "params": params}
                if request_id is not None:
                    message["id"] = request_id
                print(json.dumps(message), file=server.stdin, flush=True)
                if request_id is None:
                    return
                for line in server.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == request_id:
                        require("result" in reply, f"Codex rejected {method}")
                        return reply["result"]
                raise RuntimeError(f"Codex closed before answering {method}")

            signal.alarm(20)
            try:
                send("initialize", {
                    "clientInfo": {"name": "shiploop-hooks-smoke", "version": "1"},
                    "capabilities": {"experimentalApi": True},
                }, 1)
                send("initialized", {})
                (row,) = send("hooks/list", {"cwds": [str(cwd)]}, 2)["data"]
                require(not row["errors"], "Codex reported hook errors")
                require(Path(row["cwd"]).resolve() == cwd, "Codex inventoried the wrong workspace")
                by_key = {hook["key"]: hook for hook in row["hooks"]}
                require(len(by_key) == len(row["hooks"]), "Duplicate hook keys")
                return by_key, row["warnings"]
            finally:
                signal.alarm(0)
                server.kill()
    finally:
        signal.signal(signal.SIGALRM, previous)


def snapshot(package):
    return {
        str(path.relative_to(package)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in package.rglob("*") if path.is_file()
    }


def execute_hooks(package, manifest, cwd, env):
    hooks = read_json(package / manifest["hooks"])["hooks"]
    fired = 0
    for event, groups in hooks.items():
        for group in groups:
            for hook in group["hooks"]:
                # Resolve the installed, generated command without invoking a shell.
                command, = shlex.split(hook["command"])
                executable = Path(command.replace("$PLUGIN_ROOT/", str(package) + "/", 1)).resolve()
                require(executable.is_relative_to(package), "Hook executable escapes its package")
                payload = {
                    "hook_event_name": event, "session_id": "shiploop-smoke",
                    "transcript_path": str(cwd / "transcript.jsonl"),
                    "cwd": str(cwd),
                }
                if event == "SessionEnd":
                    payload["reason"] = "other"
                else:
                    payload["turn_id"] = "smoke-turn"
                if event == "PostToolUse":
                    payload.update(
                        tool_name="Bash",
                        tool_input={"command": "python3 scripts/shiploop status"},
                        tool_response={"stdout": (
                            "=== ShipLoop status ===\nWhere: Intake\nNext: Review fixture\n"
                            "=== end ShipLoop status ===\n"
                        )},
                    )
                result = subprocess.run(
                    [str(executable)], input=json.dumps(payload), cwd=cwd, env=env,
                    capture_output=True, text=True, check=True, timeout=hook["timeout"],
                )
                require(not result.stderr, f"{executable.name} emitted an error: {result.stderr}")
                if executable.name == "shiploop-status-hook":
                    require("Review fixture" in json.loads(result.stdout)["systemMessage"],
                            "Status hook did not process its fixture")
                fired += 1
    require(fired == 4, "Expected to execute four generated hooks")


def smoke(build, root):
    home = root / "home"
    state = home / ".codex"
    state.mkdir(parents=True)
    cwd = root / "workspace"
    cwd.mkdir()
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "CODEX_HOME": str(state),
           "TMPDIR": str(root), "LANG": "C.UTF-8"}
    marketplace = root / "marketplace"
    catalog_path = Path(".agents/plugins/marketplace.json")
    catalog = read_json(build / catalog_path)
    require(catalog["name"] == MARKETPLACE, "Unexpected publisher")
    catalog["plugins"] = [row for row in catalog["plugins"] if row["name"] in (MAIN, COMPANION)]
    require(len(catalog["plugins"]) == 2, "Build must contain ShipLoop and its hooks companion")
    for row in catalog["plugins"]:
        require(row["source"] == {"source": "local", "path": f"./plugins/{row['name']}"},
                "Expected generated local marketplace sources")
        shutil.copytree(build / "plugins" / row["name"], marketplace / "plugins" / row["name"])
    catalog_file = marketplace / catalog_path
    catalog_file.parent.mkdir(parents=True)
    write_json(catalog_file, catalog)

    main_dir = marketplace / "plugins" / MAIN
    main_manifest = read_json(main_dir / MANIFEST)
    require(main_manifest["hooks"] == "./hooks/codex.json"
            and read_json(main_dir / main_manifest["hooks"]) == {"hooks": {}},
            "Main ShipLoop must explicitly declare an empty Codex hook file")
    require((main_dir / "hooks/hooks.json").is_file(), "No default hook file to suppress")

    def plugin(*args):
        subprocess.run(["codex", "plugin", *args], cwd=cwd, env=env, capture_output=True,
                       text=True, check=True, timeout=45)

    plugin("marketplace", "add", str(marketplace))
    plugin("add", f"{MAIN}@{MARKETPLACE}")
    main_hooks, _ = inventory(cwd, env)
    require(not main_hooks, "Main ShipLoop discovered fallback hooks")
    plugin("add", f"{COMPANION}@{MARKETPLACE}")

    companion_manifest = read_json(marketplace / "plugins" / COMPANION / MANIFEST)
    cache = state / "plugins" / "cache" / MARKETPLACE
    companion_dir = cache / COMPANION / companion_manifest["version"]
    original_inventory = inventory(cwd, env)
    before, warnings = original_inventory
    require(len(before) == 4, "Expected four installed hook identities")
    for key, hook in before.items():
        require(key.startswith(f"{COMPANION}@{MARKETPLACE}") and hook["currentHash"]
                and Path(hook["sourcePath"]).is_relative_to(companion_dir),
                "Unexpected hook identity or source")
        require(hook["trustStatus"] == "untrusted", "Expected an untrusted hook")

    original_files = snapshot(companion_dir)
    execute_hooks(companion_dir, companion_manifest, cwd, env)
    require(snapshot(companion_dir) == original_files, "Hook execution changed its installed package")
    require(inventory(cwd, env) == original_inventory, "Hook execution changed Codex inventory")

    main_row = next(row for row in catalog["plugins"] if row["name"] == MAIN)

    def install_main(version):
        main_manifest["version"] = main_row["version"] = version
        write_json(main_dir / MANIFEST, main_manifest)
        write_json(catalog_file, catalog)
        plugin("add", f"{MAIN}@{MARKETPLACE}")
        require((cache / MAIN / version / MANIFEST).is_file(), "Codex did not install the new main version")

    major = int(main_manifest["version"].split(".")[0]) + 1
    install_main(f"{major}.0.0")
    require(inventory(cwd, env) == original_inventory, "Main-only update changed Codex inventory")
    require(snapshot(companion_dir) == original_files, "Main-only update changed the companion package")

    dependency = companion_dir / "skills/shiploop/scripts/shiploop_status_hook.py"
    with dependency.open("a") as file:
        file.write("\n# Native smoke test: simulate a changed bundled dependency.\n")
    changed, changed_warnings = inventory(cwd, env)
    require(changed_warnings == warnings, "Dependency change altered hook warnings")
    require(changed.keys() == before.keys(), "Dependency change altered hook keys")
    for key, hook in changed.items():
        require(hook["currentHash"] != before[key]["currentHash"], "Codex missed a changed dependency")
        require(hook["trustStatus"] == "untrusted", "Hook trust changed during the probe")

    del main_manifest["hooks"]
    install_main(f"{major}.0.1")
    fallback, _ = inventory(cwd, env)
    require(any(key.startswith(f"{MAIN}@{MARKETPLACE}") for key in fallback),
            "Codex did not discover the default hooks without the explicit empty file")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_root", type=Path)
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="shiploop-codex-hooks-") as directory:
            smoke(args.build_root.resolve(), Path(directory).resolve())
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"{error}\n{error.stderr}")
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print("The explicit empty hook file suppressed main ShipLoop's default hooks.")
    print("Four untrusted hook identities survived execution and a main-only update.")
    print("Codex detected the changed bundled dependency in all four hook hashes.")


if __name__ == "__main__":
    main()
