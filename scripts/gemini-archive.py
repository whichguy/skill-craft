#!/usr/bin/env python3
"""Build a deterministic Gemini CLI extension .tar.gz archive from built plugins.

Includes only root gemini-extension.json, LICENSE, README.md, and the dereferenced
public skills and agents from plugins/<plugin>/ (never internalSkills, test/,
docs/, or plugins/ host adapters).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile

sys.dont_write_bytecode = True

IGNORED_DIRS = frozenset({"__pycache__", ".ruff_cache", ".git"})
IGNORED_FILES = frozenset({".DS_Store"})


class GeminiArchiveError(Exception):
    pass


def _walk_tree(src: Path, dest_prefix: str, out: list[tuple[str, Path]]) -> None:
    for entry in sorted(src.iterdir(), key=lambda p: p.name.encode("utf-8")):
        if entry.is_symlink():
            raise GeminiArchiveError(f"refusing symlink in archive source: {entry}")
        if entry.is_dir():
            if entry.name in IGNORED_DIRS:
                continue
            _walk_tree(entry, f"{dest_prefix}/{entry.name}", out)
        elif entry.is_file():
            if entry.name in IGNORED_FILES or entry.name.endswith(".pyc"):
                continue
            out.append((f"{dest_prefix}/{entry.name}", entry))
        else:
            raise GeminiArchiveError(f"unsupported non-regular entry: {entry}")


def _collect_entries(root: Path) -> list[tuple[str, Path]]:
    catalog_path = root / "catalog" / "plugins.json"
    if not catalog_path.is_file():
        raise GeminiArchiveError(f"missing {catalog_path}")
    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise GeminiArchiveError(f"invalid {catalog_path}: {exc}") from exc

    entries: list[tuple[str, Path]] = []
    for rel in ("gemini-extension.json", "LICENSE", "README.md"):
        p = root / rel
        if not p.is_file() or p.is_symlink():
            raise GeminiArchiveError(f"missing or symlinked root file: {p}")
        entries.append((rel, p))

    seen_skills: set[str] = set()
    seen_agents: set[str] = set()
    for plugin in catalog.get("plugins") or []:
        pname = plugin.get("name")
        pdir = root / "plugins" / str(pname)
        if not pdir.is_dir():
            raise GeminiArchiveError(f"missing built plugin directory: {pdir}")
        for leaf in plugin.get("skills") or []:
            if leaf in seen_skills:
                raise GeminiArchiveError(f"duplicate public skill across plugins: {leaf}")
            seen_skills.add(leaf)
            sdir = pdir / "skills" / leaf
            if not (sdir / "SKILL.md").is_file():
                raise GeminiArchiveError(f"missing built skill: {sdir / 'SKILL.md'}")
            _walk_tree(sdir, f"skills/{leaf}", entries)
        agents_dir = pdir / "agents"
        if agents_dir.is_dir():
            for agent in sorted(agents_dir.glob("*.md"), key=lambda p: p.name.encode("utf-8")):
                if agent.is_symlink():
                    raise GeminiArchiveError(f"refusing symlinked agent: {agent}")
                if agent.name in seen_agents:
                    raise GeminiArchiveError(f"duplicate public agent across plugins: {agent.name}")
                seen_agents.add(agent.name)
                entries.append((f"agents/{agent.name}", agent))

    entries.sort(key=lambda item: item[0].encode("utf-8"))
    return entries


def build_archive(root: Path) -> tuple[bytes, str, int]:
    """Return (tar_gz_bytes, sha256_hex, file_count) deterministically from root."""
    entries = _collect_entries(root)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tf:
            for rel, src in entries:
                raw = src.read_bytes()
                st = src.stat()
                info = tarfile.TarInfo(name=rel)
                info.size = len(raw)
                info.mtime = 0
                info.uid = 0
                info.gid = 0
                info.uname = ""
                info.gname = ""
                info.type = tarfile.REGTYPE
                info.mode = 0o755 if (st.st_mode & 0o111) else 0o644
                tf.addfile(info, io.BytesIO(raw))
    data = buf.getvalue()
    return data, hashlib.sha256(data).hexdigest(), len(entries)


def write_archive(root: Path, output: Path) -> dict:
    raw, sha256, count = build_archive(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output.with_name(f".{output.name}.tmp.{os.getpid()}")
    try:
        tmp_path.write_bytes(raw)
        tmp_path.replace(output)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()
    return {"sha256": sha256, "bytes": len(raw), "files": count, "output": str(output)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, required=True, help="checkout or build root holding gemini-extension.json and plugins/")
    parser.add_argument("--output", type=Path, help="optional path to write the deterministic .tar.gz archive")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sha256", action="store_true", help="print the 64-char hex sha256 digest only")
    mode.add_argument("--json", action="store_true", help="print JSON metadata for the archive")
    args = parser.parse_args(argv)

    try:
        if args.output is not None:
            info = write_archive(args.root, args.output)
        else:
            raw, sha256, count = build_archive(args.root)
            info = {"sha256": sha256, "bytes": len(raw), "files": count, "output": None}
    except (GeminiArchiveError, OSError) as exc:
        print(f"gemini-archive: {exc}", file=sys.stderr)
        return 1

    if args.sha256:
        print(info["sha256"])
    else:
        print(json.dumps(info, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
