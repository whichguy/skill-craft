#!/usr/bin/env python3
"""Build or check the read-only Codex companion runtime under skills/shiploop/scripts."""

import argparse
import ast
from pathlib import Path
import shutil
import stat


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "skills" / "shiploop" / "scripts"
WRAPPERS = (
    "shiploop-status-hook",
    "shiploop-keepalive-observe",
    "shiploop-keepalive-stop",
    "shiploop-keepalive-session-end",
)
# Local imports on the hook paths that load after module initialization:
# core's retired-state check, and keepalive's routing, telemetry and registry.
HOOK_MODULES = (
    "shiploop_keepalive",
    "shiploop_status_hook",
    "shiploop_protocol",
    "shiploop_model_routing",
    "shiploop_registry",
    "shiploop_trace",
)
PYTHON_ENV = (
    b"unset PYTHONPATH PYTHONHOME\n"
    b"export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\n"
)


def source_bytes(path):
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"companion runtime source must be a regular file without symlinks: {path}")
    return path.read_bytes()


def dependencies(path):
    """Follow eager sibling imports, leaving lazy non-hook command paths out."""
    for stmt in ast.parse(source_bytes(path), filename=str(path)).body:
        if isinstance(stmt, ast.Import):
            names = (item.name for item in stmt.names)
        elif isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and stmt.module:
            names = (stmt.module,)
        else:
            continue
        for name in names:
            if name.startswith("shiploop_"):
                yield SOURCE / (name + ".py")


def payload():
    core = SOURCE / "shiploop"
    hook = SOURCE / "shiploop-hook"
    files = {
        "shiploop": (source_bytes(HERE / "shiploop_hook_runtime_cli.py"), 0o755),
        "shiploop_hook_core.py": (source_bytes(core), 0o644),
        hook.name: (source_bytes(hook), 0o755),
    }
    for name in WRAPPERS:
        first, body = source_bytes(SOURCE / name).split(b"\n", 1)
        files[name] = (first + b"\n" + PYTHON_ENV + body, 0o755)

    pending = {*dependencies(core), *dependencies(hook), *(SOURCE / (name + ".py") for name in HOOK_MODULES)}
    while pending:
        path = pending.pop()
        if path.name not in files:
            files[path.name] = (source_bytes(path), 0o644)
            pending.update(dependencies(path))
    return files


def destination(root):
    path = root.absolute()
    for name in ("skills", "shiploop", "scripts"):
        if path.is_symlink():
            raise ValueError(f"companion runtime path contains a symlink: {path}")
        path = path / name
    if path.is_symlink():
        raise ValueError(f"companion runtime path is a symlink: {path}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugin_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        dest = destination(args.plugin_root)
        files = payload()
        if args.check:
            if not dest.is_dir() or {path.name for path in dest.iterdir()} != set(files):
                raise ValueError(f"companion runtime file inventory differs: {dest}")
            for name, (content, mode) in files.items():
                path = dest / name
                if (path.is_symlink() or not path.is_file() or path.read_bytes() != content
                        or bool(path.stat().st_mode & stat.S_IXUSR) != bool(mode & stat.S_IXUSR)):
                    raise ValueError(f"companion runtime file differs: {path}")
        else:
            if dest.exists():
                shutil.rmtree(dest)
            dest.mkdir(parents=True)
            for name, (content, mode) in sorted(files.items()):
                path = dest / name
                path.write_bytes(content)
                path.chmod(mode)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
