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

    def test_markup_kinds_region_arrow_ink_and_pin_default(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            res = srv._handle_save_annotations({
                "roundId": "markup-round",
                "revision": 1,
                "packetId": "pkt-markup",
                "annotations": [
                    {"id": 1, "frameId": "main", "x": 10, "y": 20, "comment": "legacy pin"},
                    {
                        "id": 2,
                        "kind": "region",
                        "frameId": "main",
                        "x": 100,
                        "y": 100,
                        "region": {
                            "x": 50, "y": 60, "w": -10, "h": 80,
                            "enclosedIds": [f"n{i}" for i in range(50)],
                            "enclosedLabels": [f"Node {i}" for i in range(50)],
                        },
                        "comment": "group these",
                    },
                    {
                        "id": 3,
                        "kind": "arrow",
                        "frameId": "main",
                        "x": 200,
                        "y": 150,
                        "arrow": {
                            "x1": 100, "y1": 100, "x2": 300, "y2": 200,
                            "fromId": "n1", "fromLabel": "A", "toId": "n2", "toLabel": "B",
                        },
                        "comment": "reroute here",
                    },
                    {
                        "id": 4,
                        "kind": "ink",
                        "frameId": "main",
                        "x": 20,
                        "y": 30,
                        "points": [[i, i * 2] for i in range(100)],
                        "comment": "highlight",
                    },
                ],
                "pngDataUrl": VALID_PNG,
            })["structuredContent"]
            doc = json.loads(Path(res["jsonPath"]).read_text(encoding="utf-8"))
            anns = doc["annotations"]
            self.assertEqual(anns[0]["kind"], "pin")
            self.assertEqual(anns[1]["kind"], "region")
            self.assertEqual(anns[1]["region"]["w"], 0.0)
            self.assertEqual(len(anns[1]["region"]["enclosedIds"]), 40)
            self.assertEqual(anns[2]["arrow"]["fromId"], "n1")
            self.assertEqual(anns[2]["arrow"]["toId"], "n2")
            self.assertEqual(len(anns[3]["points"]), 80)

            # Reject missing geometry, <2 ink points, and non-finite coordinates.
            for bad in (
                {"id": 1, "kind": "region", "frameId": "main", "x": 0, "y": 0, "comment": "no box"},
                {"id": 1, "kind": "arrow", "frameId": "main", "x": 0, "y": 0, "comment": "no arrow"},
                {"id": 1, "kind": "ink", "frameId": "main", "x": 0, "y": 0, "points": [[1, 2]], "comment": "1 pt"},
                {"id": 1, "kind": "pin", "frameId": "main", "x": float("nan"), "y": 0, "comment": "nan"},
                {"id": 1, "kind": "pin", "frameId": "main", "x": float("inf"), "y": 0, "comment": "inf"},
            ):
                with self.assertRaises(ValueError, msg=str(bad)):
                    srv._handle_save_annotations({
                        "roundId": "markup-round",
                        "revision": 1,
                        "annotations": [bad],
                    })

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
            mod = _load_mod()
            srv = mod.DiagramAnnotatorServer(Path(tmp) / "data")
            save_tool = next(t for t in srv.tools() if t["name"] == "save_annotations")
            self.assertIn("updateLatest", save_tool["inputSchema"]["properties"])


if __name__ == "__main__":
    unittest.main()
