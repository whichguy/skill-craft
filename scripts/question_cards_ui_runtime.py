#!/usr/bin/env python3
"""Build or check the Antigravity question-cards-ui companion runtime under bin/."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import stat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def source_bytes(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"companion runtime source must be a regular file without symlinks: {path}")
    return path.read_bytes()


def payload() -> dict[str, tuple[bytes, int]]:
    return {
        "question-cards-mcp.py": (source_bytes(HERE / "question_cards_mcp.py"), 0o755),
        "render_core.py": (source_bytes(ROOT / "skills" / "question-cards" / "scripts" / "render.py"), 0o644),
        "cards.html": (source_bytes(ROOT / "skills" / "question-cards" / "assets" / "cards.html"), 0o644),
        "ext-apps-bridge.min.js": (
            source_bytes(ROOT / "catalog" / "assets" / "question-cards-ext-apps-bridge.min.js"),
            0o644,
        ),
    }


def destination(root: Path) -> Path:
    path = root.absolute()
    if path.is_symlink():
        raise ValueError(f"companion runtime path is a symlink: {path}")
    dest = path / "bin"
    if dest.is_symlink():
        raise ValueError(f"companion runtime path is a symlink: {dest}")
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugin_root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        dest = destination(args.plugin_root)
        files = payload()
        if args.check:
            if not dest.is_dir() or {p.name for p in dest.iterdir()} != set(files):
                raise ValueError(f"companion runtime file inventory differs: {dest}")
            for name, (content, mode) in files.items():
                path = dest / name
                if (
                    path.is_symlink()
                    or not path.is_file()
                    or path.read_bytes() != content
                    or bool(path.stat().st_mode & stat.S_IXUSR) != bool(mode & stat.S_IXUSR)
                ):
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
