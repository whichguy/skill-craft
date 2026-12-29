"""Hermetic checks for skills/illustrated-authoring/scripts/diagram_annotator_mcp.py."""

from __future__ import annotations

import base64
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "illustrated-authoring"
MCP_SCRIPT = SKILL_DIR / "scripts" / "diagram_annotator_mcp.py"
BUILD_PACKAGES_PY = ROOT / "scripts" / "build-packages.py"

VALID_PNG = "data:image/png;base64," + base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
).decode("ascii")


def _load_mod():
    spec = importlib.util.spec_from_file_location("diagram_annotator_mcp", str(MCP_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DiagramAnnotatorMcpTest(unittest.TestCase):
    def test_immutable_packets_orphan_draft_isolation_and_rollback(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            srv._handle_save_annotations({
                "roundId": "test-round",
                "revision": 1,
                "annotations": [{"id": 1, "frameId": "main", "x": 1, "y": 2, "comment": "newer-draft"}],
            })
            res = srv._handle_save_annotations({
                "roundId": "test-round",
                "revision": 1,
                "packetId": "pkt-snap",
                "annotations": [{"id": 1, "frameId": "main", "x": 1, "y": 2, "comment": "snap", "orphan": True}],
                "pngDataUrl": VALID_PNG,
            })["structuredContent"]
            ann_dir = srv._ann_round_dir("test-round")
            latest = json.loads((ann_dir / "annotations.json").read_text(encoding="utf-8"))
            snap = json.loads(Path(res["jsonPath"]).read_text(encoding="utf-8"))
            self.assertEqual(latest["annotations"][0]["comment"], "newer-draft")
            self.assertTrue(snap["annotations"][0]["orphan"])

            with self.assertRaisesRegex(ValueError, "already exists"):
                srv._handle_save_annotations({
                    "roundId": "test-round",
                    "revision": 1,
                    "packetId": "pkt-snap",
                    "annotations": [],
                    "pngDataUrl": VALID_PNG,
                })

            with self.assertRaises(ValueError):
                srv._handle_save_annotations({
                    "roundId": "test-round",
                    "revision": 2,
                    "packetId": "pkt-bad-frame",
                    "annotations": [],
                    "pngDataUrl": VALID_PNG,
                    "framePngs": [{"frameId": "f1", "pngDataUrl": "data:image/png;base64,NOTPNG"}],
                })
            self.assertFalse((ann_dir / "packets" / "pkt-bad-frame").exists())

            orig_write = mod._atomic_write_bytes
            calls = {"n": 0}

            def fail_second(base, target, raw):
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("disk full")
                return orig_write(base, target, raw)

            mod._atomic_write_bytes = fail_second
            try:
                with self.assertRaises(OSError):
                    srv._handle_save_annotations({
                        "roundId": "test-round",
                        "revision": 2,
                        "packetId": "pkt-rollback",
                        "annotations": [],
                        "pngDataUrl": VALID_PNG,
                    })
            finally:
                mod._atomic_write_bytes = orig_write
            self.assertFalse((ann_dir / "packets" / "pkt-rollback").exists())

    def test_packaged_mcp_config_registers_diagram_annotator(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built_root = Path(tmp) / "built"
            subprocess.run(
                [sys.executable, "-B", str(BUILD_PACKAGES_PY), str(built_root)],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            sc_pkg = built_root / "plugins" / "skill-craft"
            mcp_cfg = json.loads((sc_pkg / "mcp_config.json").read_text(encoding="utf-8"))
            self.assertIn("cards", mcp_cfg["mcpServers"])
            self.assertIn("diagram-annotator", mcp_cfg["mcpServers"])
            mcp_bin = sc_pkg / "skills" / "illustrated-authoring" / "scripts" / "diagram_annotator_mcp.py"
            self.assertTrue(os.access(mcp_bin, os.X_OK))


if __name__ == "__main__":
    unittest.main()
