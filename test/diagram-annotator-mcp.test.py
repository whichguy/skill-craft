"""Hermetic checks for skills/illustrated-authoring/scripts/diagram_annotator_mcp.py."""

from __future__ import annotations

import base64
import html
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
import re
import select
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
import unittest
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fixture_process import stop_child

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "illustrated-authoring"
MCP_SCRIPT = SKILL_DIR / "scripts" / "diagram_annotator_mcp.py"
BUILD_PACKAGES_PY = ROOT / "scripts" / "build-packages.py"
RELAY_SCRIPT = SKILL_DIR / "scripts" / "serve_codex_review.py"
RELAY_FIXTURE = ROOT / "test" / "fixtures" / "codex-review-relay"

VALID_PNG = "data:image/png;base64," + base64.b64encode(
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
).decode("ascii")


def _load_mod():
    spec = importlib.util.spec_from_file_location("diagram_annotator_mcp", str(MCP_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DiagramAnnotatorMcpTest(unittest.TestCase):
    def present(self, server, **kwargs):
        return server._handle_present(
            {"roundId": "test-round", "svg": "<svg/>", **kwargs}, allow_empty=False,
        )["structuredContent"]

    def load(self, server):
        return server._handle_load_annotations({"roundId": "test-round"})["structuredContent"]

    def test_source_refs_are_bound_and_sanitized_without_fetching_paths(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            server = mod.DiagramAnnotatorServer(Path(tmp))
            svg = '<svg viewBox="0 0 100 50"><g id="gate" data-label="Ask First (BEH-816)" /></svg>'
            good = {
                "id": "beh-816", "label": "BEH-816", "nodeId": "gate",
                "path": "docs/foundations/behavior.md", "startLine": 88, "endLine": 91,
                "excerpt": "Ask first and wait for confirmation.",
                "relevance": "This node is the authorization gate before any external route.",
                "href": "https://example.invalid/behavior#L88-L91",
            }
            result = server._handle_present({
                "roundId": "source-context", "svg": svg, "sourceRefs": [good],
            }, allow_empty=False)["structuredContent"]
            self.assertEqual(result["frames"][0]["sourceRefs"], [good])
            self.assertFalse(result["frames"][0]["sourceRefsWarning"])
            state = server._read_state("source-context")[0]
            self.assertEqual(state["frames"][0]["sourceRefs"], [good])
            ambiguous_svg = '<svg viewBox="0 0 100 50"><title id="gate">Label</title><g id="gate" /></svg>'
            ambiguous = server._handle_present({
                "roundId": "source-context-ambiguous-node", "svg": ambiguous_svg,
                "sourceRefs": [good],
            }, allow_empty=False)["structuredContent"]["frames"][0]
            self.assertEqual(ambiguous["sourceRefs"], [])
            self.assertEqual(ambiguous["sourceRefsWarnings"], ["beh-816:ambiguous-node"])
            duplicate = {**good, "label": "Second ambiguous BEH-816"}
            duplicated = server._handle_present({
                "roundId": "source-context-duplicate", "svg": svg, "sourceRefs": [good, duplicate],
            }, allow_empty=False)["structuredContent"]["frames"][0]
            self.assertEqual(duplicated["sourceRefs"], [])
            self.assertEqual(duplicated["sourceRefsWarnings"], ["beh-816:duplicate-id"])
            missing_node = {**good, "id": "missing", "nodeId": "removed"}
            absolute_path = {**good, "id": "absolute", "path": "/private/docs/behavior.md"}
            javascript_link = {**good, "id": "unsafe", "href": "javascript:alert(1)"}
            invalid_url_host = {**good, "id": "invalid-host", "href": "https://[bad/"}
            malformed = server._handle_present({
                "roundId": "source-context-next", "svg": svg,
                "sourceRefs": [missing_node, absolute_path, javascript_link, invalid_url_host],
            }, allow_empty=False)["structuredContent"]["frames"][0]
            self.assertEqual(malformed["sourceRefs"], [])
            self.assertTrue(malformed["sourceRefsWarning"])
            self.assertEqual(malformed["sourceRefsWarnings"], [
                "missing:missing-node", "absolute:invalid-path", "unsafe:invalid-link", "invalid-host:invalid-link",
            ])
            reopened = server._handle_present({
                "roundId": "source-context-reopened", "svg": svg,
                "sourceRefs": [], "sourceRefsWarnings": malformed["sourceRefsWarnings"],
            }, allow_empty=False)["structuredContent"]["frames"][0]
            self.assertEqual(reopened["sourceRefs"], [])
            self.assertEqual(reopened["sourceRefsWarnings"], malformed["sourceRefsWarnings"])
            legacy = server._handle_present({"roundId": "source-context-legacy", "svg": "<svg/>"}, allow_empty=False)["structuredContent"]["frames"][0]
            self.assertEqual(legacy["sourceRefs"], [])
            self.assertFalse(legacy["sourceRefsWarning"])

    def draft(self, server, annotations, *, revision=1, generation=0, **kwargs):
        return server._handle_save_annotations({
            "roundId": "test-round", "revision": revision, "draftGeneration": generation,
            "annotations": annotations, **kwargs,
        })["structuredContent"]

    def test_immutable_packets_orphan_draft_isolation_and_rollback(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv)
            self.draft(srv, [{"id": 1, "frameId": "main", "x": 1, "y": 2, "comment": "newer-draft"}])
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
            snapshot = self.draft(
                srv, [{"id": 2, "orphan": True, "orphanReason": "missing-frame"}],
                updateLatest=False, packetId="pkt-json-only",
            )
            self.assertEqual(snapshot["packetId"], "pkt-json-only")
            json_only = json.loads(Path(snapshot["jsonPath"]).read_text(encoding="utf-8"))
            self.assertEqual(json_only["annotations"][0]["orphanReason"], "missing-frame")
            self.assertEqual(self.load(srv)["draftGeneration"], 1)

            with self.assertRaises(mod.DraftConflict):
                self.draft(
                    srv, [], updateLatest=True, pngDataUrl=VALID_PNG, packetId="pkt-stale",
                )
            self.assertFalse((ann_dir / "packets" / "pkt-stale").exists())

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

            latest_export = self.draft(
                srv, [], generation=1, updateLatest=True, pngDataUrl=VALID_PNG, packetId="pkt-latest",
            )
            self.assertEqual(latest_export["draftGeneration"], 2)
            self.assertEqual((ann_dir / "annotated.png").read_bytes(), Path(latest_export["pngPath"]).read_bytes())
            self.assertEqual(self.load(srv)["pngPath"], latest_export["pngPath"])
            self.assertEqual(json.loads(Path(res["jsonPath"]).read_text(encoding="utf-8")), snap)

            def fail_preview(base, target, raw):
                if target == ann_dir / "annotated.png":
                    raise OSError("preview copy unavailable")
                return orig_write(base, target, raw)

            mod._atomic_write_bytes = fail_preview
            try:
                with self.assertRaisesRegex(OSError, "preview copy unavailable"):
                    self.draft(
                        srv, [], generation=2, updateLatest=True, pngDataUrl=VALID_PNG, packetId="pkt-no-preview",
                    )
            finally:
                mod._atomic_write_bytes = orig_write
            latest = self.load(srv)
            self.assertEqual((latest["draftGeneration"], latest["packetId"]), (3, "pkt-no-preview"))
            self.assertTrue(Path(latest["pngPath"]).is_file())

    def test_legacy_load_and_compare_and_set(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv, revision=3)
            missing = self.load(srv)
            self.assertEqual((missing["found"], missing["revision"], missing["draftGeneration"]), (False, 3, 0))

            path = srv._ann_round_dir("test-round") / "annotations.json"
            path.parent.mkdir(parents=True)
            path.write_text('{"revision":2,"annotations":[{"id":1,"status":"open"}]}', encoding="utf-8")
            loaded = self.load(srv)
            self.assertEqual((loaded["found"], loaded["revision"], loaded["draftGeneration"]), (True, 3, 0))
            self.assertEqual(self.draft(srv, loaded["annotations"], revision=3)["draftGeneration"], 1)
            self.assertEqual(self.load(srv)["annotations"][0]["id"], 1)

            with self.assertRaisesRegex(ValueError, "require revision and draftGeneration"):
                srv._handle_save_annotations({"roundId": "test-round", "revision": 3, "annotations": []})
            with self.assertRaisesRegex(ValueError, "revision must exceed 3"):
                self.present(srv, revision=3)
            with self.assertRaisesRegex(ValueError, "revision must exceed 3"):
                self.present(srv, revision=2)
            path.write_text("null", encoding="utf-8")
            reply = srv.dispatch({
                "id": 1, "method": "tools/call",
                "params": {"name": "load_annotations", "arguments": {"roundId": "test-round"}},
            })["result"]
            self.assertTrue(reply["isError"])
            self.assertNotIn("structuredContent", reply)

    def test_recover_interrupted_resolve_on_either_side_of_round_commit(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv)
            self.draft(srv, [{"id": 1, "comment": "chosen"}, {"id": 2, "comment": "held"}])
            self.draft(
                srv, self.load(srv)["annotations"], updateLatest=False, packetId="resolve-chosen", focusPinId=1,
            )
            write = mod._atomic_write_bytes

            for failure_target, expected in (("test-round.json", (1, 1, "open")), ("annotations.json", (2, 2, "resolved"))):
                def fail_write(base, target, raw):
                    if target.name == failure_target:
                        raise OSError("interrupted resolve")
                    return write(base, target, raw)

                with self.subTest(failure_target=failure_target):
                    mod._atomic_write_bytes = fail_write
                    try:
                        with self.assertRaisesRegex(OSError, "interrupted resolve"):
                            self.present(srv, resolvePins=[1], resolvePacketId="resolve-chosen")
                    finally:
                        mod._atomic_write_bytes = write
                    reopened = mod.DiagramAnnotatorServer(Path(tmp))
                    loaded = self.load(reopened)
                    self.assertEqual((loaded["revision"], loaded["draftGeneration"], loaded["annotations"][0]["status"]), expected)
                    self.assertEqual(loaded["annotations"][1]["status"], "open")
                    folder = reopened._ann_round_dir("test-round")
                    self.assertFalse((folder / "pending-resolution.json").exists())
                    persisted = json.loads((folder / "annotations.json").read_text(encoding="utf-8"))
                    self.assertEqual(persisted["annotations"], loaded["annotations"])

            with self.assertRaises(mod.DraftConflict):
                self.draft(srv, [], revision=1, generation=1)
            self.assertEqual(self.present(srv)["revision"], 3)
            self.assertEqual(self.load(srv)["draftGeneration"], 2)

    def test_one_compare_and_set_wins_across_two_stdio_processes(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv)

            def save(comment):
                request = {
                    "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {"name": "save_annotations", "arguments": {
                        "roundId": "test-round", "revision": 1, "draftGeneration": 0,
                        "annotations": [{"id": 1, "comment": comment}],
                    }},
                }
                proc = subprocess.run(
                    [sys.executable, "-B", str(MCP_SCRIPT), "--data-dir", tmp],
                    input=json.dumps(request) + "\n", capture_output=True, text=True,
                    check=True, timeout=10,
                )
                return comment, json.loads(proc.stdout)["result"]

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = dict(pool.map(save, ("browser A", "browser B")))
            winners = [name for name, response in results.items() if response["structuredContent"].get("ok")]
            self.assertEqual(len(winners), 1)
            loser = next(response for response in results.values() if response.get("isError"))
            self.assertEqual(loser["structuredContent"], {"code": "DRAFT_CONFLICT", "revision": 1, "draftGeneration": 1})
            loaded = self.load(srv)
            self.assertEqual((loaded["annotations"][0]["comment"], loaded["draftGeneration"]), (winners[0], 1))

    def test_conflicted_challenge_cannot_resolve_the_winning_pane_pin(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            winner = mod.DiagramAnnotatorServer(Path(tmp))
            loser = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(winner)
            winning_pins = [{"id": 1, "comment": "Winner's concern"}, {"id": 2, "comment": "Held concern"}]
            losing_pins = [{"id": 1, "comment": "Loser's unrelated concern"}]
            self.assertEqual(self.load(winner), self.load(loser))
            self.draft(winner, winning_pins)
            with self.assertRaises(mod.DraftConflict):
                self.draft(loser, losing_pins)
            rejected_packet = self.draft(
                loser, losing_pins, updateLatest=False, packetId="loser-challenge", focusPinId=1,
            )
            self.assertEqual(
                json.loads(Path(rejected_packet["jsonPath"]).read_text())["annotations"][0]["comment"],
                "Loser's unrelated concern",
            )
            with self.assertRaisesRegex(ValueError, "Pin #1 does not match"):
                self.present(winner, resolvePins=[1], resolvePacketId="loser-challenge")
            with self.assertRaisesRegex(ValueError, "requires resolvePacketId"):
                self.present(winner, resolvePins=[1])
            with self.assertRaisesRegex(ValueError, "not found for this round"):
                self.present(winner, resolvePins=[1], resolvePacketId="unavailable-packet")

            still_open = self.load(winner)
            self.assertEqual((still_open["revision"], still_open["draftGeneration"]), (1, 1))
            self.assertEqual([pin["status"] for pin in still_open["annotations"]], ["open", "open"])
            self.draft(
                winner, winning_pins, updateLatest=False, packetId="winner-challenge", focusPinId=1,
            )
            with self.assertRaisesRegex(ValueError, "focused pin"):
                self.present(loser, resolvePins=[2], resolvePacketId="winner-challenge")
            winning_pins[0]["status"] = "reviewing"
            self.draft(winner, winning_pins, generation=1)
            self.present(winner, resolvePins=[1], resolvePacketId="winner-challenge")
            resolved = self.load(winner)
            self.assertEqual((resolved["revision"], resolved["draftGeneration"]), (2, 3))
            self.assertEqual([pin["status"] for pin in resolved["annotations"]], ["resolved", "open"])
            with self.assertRaisesRegex(ValueError, "different diagram revision"):
                self.present(winner, resolvePins=[1], resolvePacketId="winner-challenge")

    def test_bridge_requires_confirmed_load_and_save(self):
        js = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const builder = fs.readFileSync(process.argv[1], "utf8");
const entry = vm.runInNewContext(builder.slice(
  builder.indexOf("const ENTRY_SOURCE"), builder.lastIndexOf("`;", builder.length) + 2
) + "\nENTRY_SOURCE;");
let response;
const sandbox = {
  window: {}, console,
  App: class {
    async connect() {}
    getHostContext() {}
    async callServerTool() { return response; }
  },
};
vm.runInNewContext(entry.replace(/^\s*import[^;]+;/, ""), sandbox);
const bridge = sandbox.window.__daHostBridge;
const draft = {roundId: "test-round", revision: 2, draftGeneration: 1, annotations: []};
const missing = {found: false, roundId: draft.roundId, revision: 2, draftGeneration: 0, annotations: []};
(async () => {
  response = {};
  await assert.rejects(bridge.loadAnnotations(draft.roundId), /no confirmed result/);
  await assert.rejects(bridge.saveAnnotations(draft), /no confirmed result/);
  response = {isError: true, content: [{text: "disk unreadable"}]};
  await assert.rejects(bridge.loadAnnotations(draft.roundId), /disk unreadable/);
  response = {structuredContent: {...missing, revision: 0}};
  await assert.rejects(bridge.loadAnnotations(draft.roundId), /Could not confirm/);
  response = {structuredContent: missing};
  assert.equal(await bridge.loadAnnotations(draft.roundId), missing);
  response = {structuredContent: {...draft, ok: true}};
  await assert.rejects(bridge.saveAnnotations(draft), /Could not confirm/);
  response = {
    isError: true, content: [{text: "Reload the latest draft"}],
    structuredContent: {code: "DRAFT_CONFLICT", revision: 3, draftGeneration: 2},
  };
  await assert.rejects(bridge.saveAnnotations(draft), err =>
    err.code === "DRAFT_CONFLICT" && err.revision === 3 && err.draftGeneration === 2);
  response = {structuredContent: {...draft, ok: true, draftGeneration: 2}};
  assert.equal(await bridge.saveAnnotations(draft), response.structuredContent);
  await assert.rejects(bridge.saveAnnotations({...draft, updateLatest: false}), /Could not confirm/);
  response = {structuredContent: {...draft, ok: true, packetId: "old-rev", jsonPath: "/packet.json"}};
  const snapshot = {...draft, updateLatest: false, framePngs: [{frameId: "main"}]};
  await assert.rejects(bridge.saveAnnotations(snapshot), /Could not confirm/);
  response.structuredContent.framePngPaths = [{frameId: "main", path: "/main.png"}];
  assert.equal(await bridge.saveAnnotations(snapshot), response.structuredContent);
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        subprocess.run(
            ["node", "-e", js, str(ROOT / "scripts" / "build-diagram-annotator-bridge.mjs")],
            check=True, timeout=10,
        )

    def test_markup_kinds_region_arrow_ink_and_pin_default(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            srv._handle_present({"roundId": "markup-round", "svg": "<svg/>"}, allow_empty=False)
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
                        "draftGeneration": 0,
                        "annotations": [bad],
                    })

    def test_markup_draft_recovers_geometry_after_interrupted_resolution(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv)
            draft_path = srv._ann_round_dir("test-round") / "annotations.json"
            draft_path.parent.mkdir(parents=True)
            draft_path.write_text(json.dumps({
                "revision": 1,
                "annotations": [{"id": 1, "x": 5, "y": 7, "comment": "legacy pin"}],
            }), encoding="utf-8")
            legacy = self.load(srv)
            self.assertEqual(legacy["draftGeneration"], 0)
            source = legacy["annotations"] + [
                {"id": 2, "kind": "region", "region": {
                    "x": 8, "y": 6, "w": 10, "h": 20, "enclosedIds": ["node"], "enclosedLabels": ["Node"],
                }},
                {"id": 3, "kind": "arrow", "orphan": True, "orphanReason": "missing-target", "arrow": {
                    "x1": 4, "y1": 1, "x2": 8, "y2": 9, "fromId": "node", "toId": "removed-node",
                }},
                {"id": 4, "kind": "ink", "points": [[2, 1], [5, 4], [6, 3]]},
            ]
            accepted = self.draft(srv, source)
            first = self.load(srv)
            self.assertEqual(accepted["draftGeneration"], 1)
            self.assertEqual([pin["kind"] for pin in first["annotations"]], ["pin", "region", "arrow", "ink"])
            # A packet saved before focused pin metadata remains usable if the
            # explicitly named pin still matches its immutable observation.
            snapshot = self.draft(srv, first["annotations"], updateLatest=False, packetId="old-geometry")
            snapshot_path = Path(snapshot["jsonPath"])
            original_packet = snapshot_path.read_bytes()

            write = mod._atomic_write_bytes

            def interrupt_resolution(base, target, raw):
                if target == draft_path:
                    raise OSError("interrupted markup resolution")
                return write(base, target, raw)

            mod._atomic_write_bytes = interrupt_resolution
            try:
                with self.assertRaisesRegex(OSError, "interrupted markup resolution"):
                    self.present(srv, resolvePins=[2], resolvePacketId="old-geometry")
            finally:
                mod._atomic_write_bytes = write

            reopened = mod.DiagramAnnotatorServer(Path(tmp))
            with self.assertRaises(mod.DraftConflict):
                self.draft(reopened, source, revision=1, generation=1)
            with self.assertRaises(mod.DraftConflict):
                self.draft(reopened, source, revision=2, generation=1)
            recovered = self.load(reopened)
            self.assertEqual((recovered["revision"], recovered["draftGeneration"]), (2, 2))
            expected = [{**pin, "status": "resolved"} if pin["id"] == 2 else pin for pin in first["annotations"]]
            self.assertEqual(recovered["annotations"], expected)
            self.assertEqual(snapshot_path.read_bytes(), original_packet)

    def test_reattached_pin_preserves_original_coordinates_in_draft_and_packet(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv)
            pin = {"id": 1, "x": 60, "y": 80, "origX": 10.25, "origY": 20.75, "targetId": "reattached"}
            self.draft(srv, [pin])
            latest = self.load(srv)
            evidence = latest["annotations"][0]
            self.assertEqual((evidence["x"], evidence["y"], evidence["origX"], evidence["origY"]), (60, 80, 10.2, 20.8))
            self.assertEqual(evidence["targetId"], "reattached")
            packet = self.draft(srv, [pin], updateLatest=False, packetId="reattachment", focusPinId=1)
            stored = json.loads(Path(packet["jsonPath"]).read_text(encoding="utf-8"))
            self.assertEqual(stored["annotations"], [evidence])

            with self.assertRaisesRegex(ValueError, "origX"):
                self.draft(srv, [{**pin, "origX": float("inf")}], generation=1)
            self.assertEqual(self.load(srv), latest)
            self.present(srv, resolvePins=[1], resolvePacketId="reattachment")
            self.assertEqual(self.load(srv)["annotations"], [{**evidence, "status": "resolved"}])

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
            self.assertIn("diagrams", mcp_cfg["mcpServers"])
            mcp_bin = sc_pkg / "skills" / "illustrated-authoring" / "scripts" / "diagram_annotator_mcp.py"
            self.assertTrue(os.access(mcp_bin, os.X_OK))
            mod = _load_mod()
            srv = mod.DiagramAnnotatorServer(Path(tmp) / "data")
            save_tool = next(t for t in srv.tools() if t["name"] == "save_annotations")
            self.assertIn("updateLatest", save_tool["inputSchema"]["properties"])

    def test_standby_privacy_and_reserved_round_id(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp) / "data")
            self.present(srv)

            # Empty open_diagram_pane({}) must ALWAYS return standby (never scan prior rounds).
            standby = srv.dispatch({
                "id": 1, "method": "tools/call",
                "params": {"name": "open_diagram_pane", "arguments": {}},
            })["result"]
            self.assertFalse(standby.get("isError", False))
            self.assertEqual(standby["structuredContent"]["roundId"], mod.STANDBY_ROUND_ID)
            self.assertEqual(standby["structuredContent"]["frames"], [])

            # Explicit open_diagram_pane({"roundId": "da-standby"}) also returns standby cleanly.
            reopen_standby = srv.dispatch({
                "id": 2, "method": "tools/call",
                "params": {"name": "open_diagram_pane", "arguments": {"roundId": mod.STANDBY_ROUND_ID}},
            })["result"]
            self.assertFalse(reopen_standby.get("isError", False))
            self.assertEqual(reopen_standby["structuredContent"]["roundId"], mod.STANDBY_ROUND_ID)
            self.assertEqual(reopen_standby["structuredContent"]["frames"], [])

            # Explicit roundId still reopens saved rounds.
            reopened = srv.dispatch({
                "id": 3, "method": "tools/call",
                "params": {"name": "open_diagram_pane", "arguments": {"roundId": "test-round"}},
            })["result"]
            self.assertFalse(reopened.get("isError", False))
            self.assertEqual(reopened["structuredContent"]["roundId"], "test-round")
            self.assertEqual(len(reopened["structuredContent"]["frames"]), 1)

            # Writes/loads against reserved da-standby and non-empty open_diagram_pane without roundId fail closed.
            for tool_name, arguments in (
                ("present_diagram", {"roundId": mod.STANDBY_ROUND_ID, "svg": "<svg/>"}),
                ("open_diagram_pane", {"roundId": mod.STANDBY_ROUND_ID, "svg": "<svg/>"}),
                ("open_diagram_pane", {"svg": "<svg/>"}),
                ("save_annotations", {"roundId": mod.STANDBY_ROUND_ID, "annotations": []}),
                ("load_annotations", {"roundId": mod.STANDBY_ROUND_ID}),
            ):
                with self.subTest(tool=tool_name, arguments=arguments):
                    reply = srv.dispatch({
                        "id": 4, "method": "tools/call",
                        "params": {"name": tool_name, "arguments": arguments},
                    })["result"]
                    self.assertTrue(reply.get("isError"))

    def test_private_dirs_default_data_dir_and_server_version(self) -> None:
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            existing_parent = Path(tmp) / "shared-parent"
            existing_parent.mkdir(mode=0o755)
            os.chmod(existing_parent, 0o755)
            nested_base = existing_parent / "nested" / "data"
            srv = mod.DiagramAnnotatorServer(nested_base)
            self.present(srv)
            self.draft(srv, [{"id": 1, "comment": "check"}], updateLatest=False, packetId="pkt-perm")

            if os.name == "posix":
                # Pre-existing parent keeps its permissions; newly created dirs are 0o700 at every level.
                self.assertEqual(existing_parent.stat().st_mode & 0o777, 0o755)
                for created in (
                    existing_parent / "nested",
                    nested_base,
                    srv.storage,
                    srv.rounds_dir,
                    srv.ann_dir,
                    srv.locks_dir,
                    srv._ann_round_dir("test-round"),
                    srv._ann_round_dir("test-round") / "packets",
                    srv._ann_round_dir("test-round") / "packets" / "pkt-perm",
                ):
                    with self.subTest(path=str(created)):
                        self.assertEqual(created.stat().st_mode & 0o777, 0o700)

            # Default server_version reads SKILL.md frontmatter; explicit arg overrides.
            skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
            fm_ver = next(
                line.split(":", 1)[1].strip().strip("\"'")
                for line in skill_text.splitlines()
                if line.startswith("version:")
            )
            init_default = srv.dispatch({"id": 1, "method": "initialize", "params": {}})["result"]
            self.assertEqual(init_default["serverInfo"]["version"], fm_ver)
            srv_override = mod.DiagramAnnotatorServer(nested_base, server_version="9.9.9")
            init_override = srv_override.dispatch({"id": 2, "method": "initialize", "params": {}})["result"]
            self.assertEqual(init_override["serverInfo"]["version"], "9.9.9")

            # Standalone --data-dir fallback aligns with plugin_data/skill-craft (not legacy diagram-annotator).
            fake_home = Path(tmp) / "fake-home"
            fake_home.mkdir()
            env = {**os.environ, "HOME": str(fake_home)}
            for flag in ("--data-dir=", "--data-dir=${PLUGIN_DATA}"):
                with self.subTest(flag=flag):
                    req = {
                        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                        "params": {"name": "present_diagram", "arguments": {
                            "roundId": "fallback-round", "svg": "<svg/>",
                        }},
                    }
                    proc = subprocess.run(
                        [sys.executable, "-B", str(MCP_SCRIPT), flag],
                        input=json.dumps(req) + "\n", capture_output=True, text=True,
                        check=True, timeout=10, env=env,
                    )
                    res = json.loads(proc.stdout)["result"]
                    self.assertFalse(res.get("isError", False))
            expected_round = (
                fake_home / ".gemini" / "antigravity" / "plugin_data" / "skill-craft"
                / "diagram-annotator" / "rounds" / "fallback-round.json"
            )
            self.assertTrue(expected_round.is_file())
            self.assertFalse((fake_home / ".gemini" / "antigravity" / "plugin_data" / "diagram-annotator").exists())


    def test_validates_annotation_ids_orig_pairs_and_stages_packet_writes(self):
        mod = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            srv = mod.DiagramAnnotatorServer(Path(tmp))
            self.present(srv)

            # Upper boundary matches browser normalizePins (id < Number.MAX_SAFE_INTEGER so nextId stays safe).
            max_ok = 2**53 - 2
            accepted = self.draft(srv, [{"id": max_ok, "comment": "max valid"}], updateLatest=False, packetId="pkt-max-ok")
            self.assertEqual(json.loads(Path(accepted["jsonPath"]).read_text())["annotations"][0]["id"], max_ok)

            for bad_items, pattern in (
                ([{"id": True, "comment": "bool id"}], "positive safe integer"),
                ([{"id": 0, "comment": "zero id"}], "positive safe integer"),
                ([{"id": 2**53 - 1, "comment": "max safe int rejected"}], "below MAX_SAFE_INTEGER"),
                ([{"id": 1, "comment": "dup"}, {"id": 1, "comment": "dup2"}], "duplicate annotation id"),
                ([{"id": 1, "comment": "half", "origX": 10}], "origX and origY"),
                ([{"id": 1, "comment": "half", "origY": 20}], "origX and origY"),
            ):
                with self.subTest(pattern=pattern, bad_items=bad_items):
                    with self.assertRaisesRegex(ValueError, pattern):
                        self.draft(srv, bad_items, updateLatest=False, packetId=f"bad-{abs(hash(str(bad_items))) % 10000}")

            # Prove staging isolates incomplete packet writes: final dir never exists mid-write,
            # while a sibling .staging-* dir holds the in-progress files, and disappears on failure.
            packets_dir = srv._ann_round_dir("test-round") / "packets"
            saw_staging_only = False
            orig_write = mod._atomic_write_bytes
            def boom(base, path, data):
                nonlocal saw_staging_only
                if path.name == "packet.json":
                    saw_staging_only = (
                        not (packets_dir / "pkt-fail").exists()
                        and len(list(packets_dir.glob(".staging-pkt-fail-*"))) == 1
                    )
                    raise RuntimeError("simulated mid-packet crash")
                return orig_write(base, path, data)
            mod._atomic_write_bytes = boom
            try:
                with self.assertRaisesRegex(RuntimeError, "simulated mid-packet crash"):
                    self.draft(srv, [{"id": 1, "comment": "staged"}], updateLatest=False, packetId="pkt-fail")
            finally:
                mod._atomic_write_bytes = orig_write
            self.assertTrue(saw_staging_only, "final packet dir must not exist while staging")
            self.assertFalse((packets_dir / "pkt-fail").exists())
            self.assertEqual(list(packets_dir.glob(".staging-*")), [])

        annotator_html = (SKILL_DIR / "assets" / "annotator.html").read_text(encoding="utf-8")
        # Behavioral check (A): makePacket must gate hosted dispatch on confirmed draft persistence,
        # while still building the local downloadable packet when draft saving fails.
        js = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync(process.argv[1], "utf8");
function extract(startMarker, endMarker) {
  const s = html.indexOf(startMarker);
  const e = html.indexOf(endMarker, s);
  assert.ok(s >= 0 && e > s, `missing ${startMarker}`);
  return html.slice(s, e);
}
const flushSrc = extract("  async function flushDraft(state) {", "  popSave.addEventListener");
const makeSrc = extract("  async function makePacket(action, pin = null, requestedRoute = null, options = {}) {", "  async function deliverFileDownload(");
const statusLog = [];
const events = [];
let draftShouldFail = true;
const ctx = {
  document: { activeElement: null, body: {}, documentElement: {} },
  currentDoc: { roundId: "r", revision: 2, title: "T", frames: [{ id: "f1", label: "F1", svg: "<svg/>" }] },
  annotations: [{ id: 1, frameId: "f1", kind: "pin", status: "open", comment: "c", x: 1, y: 1, pinX: 1, pinY: 1, orphan: true }],
  draftSession: { generation: 0, dirty: true, writing: false, writePromise: null, error: "", conflict: false },
  pendingHostedDoc: null,
  loadingDraft: false,
  exporting: false,
  mountSeq: 1,
  PACKET_SCHEMA: "s",
  frameHistory: new Map(),
  exportBox: { scrollIntoView() {}, classList: { add() {}, remove() {} } },
  exportPacket: { textContent: "" },
  crypto: { getRandomValues(arr) { arr.fill(1); return arr; } },
  relay: null,
  bridge: {
    async saveAnnotations(args) {
      if (args.packetId) {
        events.push("packet");
        return { ok: true, packetId: args.packetId };
      }
      events.push("draft");
      if (draftShouldFail) throw new Error("boom");
      return { ok: true, draftGeneration: args.draftGeneration + 1 };
    },
  },
  getActiveFrame: () => ({ id: "f1" }),
  reconcileAnnotationsToFrames: () => {},
  rasterizeFrameToPng: async () => "data:image/png;base64,AAAA",
  showPacket: () => events.push("local_packet"),
  snapshotText: () => "handoff",
  dispatchAction: async () => { events.push("dispatch"); return "sent"; },
  markupKindTitle: () => "Pin",
  renderPins: () => {},
  captureWidgetFocus: () => null,
  restoreWidgetFocus: () => {},
  hasExternalFocus: () => false,
  renderDraftNotice: () => {},
  persistJsonOnly: () => {},
  mountHosted: () => {},
  setStatus: (m, isAlert) => statusLog.push(isAlert ? `ALERT:${m}` : m),
  structuredClone,
  Number, Date, Array, Uint8Array, Error, JSON,
};
vm.runInNewContext(`${flushSrc}\n${makeSrc}\nthis.flushDraft = flushDraft; this.makePacket = makePacket;`, ctx);
(async () => {
  // 1. Failing draft save blocks hosted packet & dispatch, keeps local packet.
  await ctx.makePacket("challenge_pin", ctx.annotations[0]);
  assert.deepEqual(events, ["local_packet", "draft"]);
  assert.equal(ctx.draftSession.dirty, true);
  assert.match(statusLog.at(-1), /Draft save failed\. The downloadable review is still available/);

  // 2. Clearing error and succeeding saves draft BEFORE packet & dispatch.
  events.length = 0;
  draftShouldFail = false;
  ctx.draftSession.error = "";
  const okRes = await ctx.makePacket("challenge_pin", ctx.annotations[0]);
  assert.equal(okRes.ok, true);
  assert.deepEqual(events, ["local_packet", "draft", "packet", "dispatch"]);
  assert.equal(ctx.draftSession.dirty, false);
  assert.equal(ctx.draftSession.generation, 1);

  // 3. Raster failure returns { ok: false } so callers never reuse a prior packet.
  ctx.rasterizeFrameToPng = async () => { throw new Error("boom-raster"); };
  const failRes = await ctx.makePacket("export", null, null, { openPanel: false });
  assert.equal(failRes.ok, false);
  assert.match(statusLog.at(-1), /Could not export review\. boom-raster/);
  console.log("ok");
})().catch((err) => { console.error(err); process.exit(1); });
"""
        proc = subprocess.run(
            ["node", "-e", js, str(SKILL_DIR / "assets" / "annotator.html")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('"clippathunits"', annotator_html)
        self.assertIn(
            'title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 64) || "diagram"',
            annotator_html,
        )


class CodexReviewRelayTest(unittest.TestCase):
    thread = "01234567-8901-4321-8123-012345678901"
    other_thread = "01234567-8901-4321-8123-012345678902"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "storyboard.json"
        self.queue_log = self.root / "queue-attempts.jsonl"
        self.state = self.root / "review-state"
        self.doc = {
            "roundId": "relay-review", "revision": 2, "sourceRevision": "a" * 40,
            "title": "Independent review", "description": "Keep </script> inside JSON data.",
            "frames": [{"id": "draft", "label": "Draft", "svg":
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40">'
                '<rect id="clause" data-label="Clause" width="20" height="10"/></svg>'}],
        }
        self.source.write_text(json.dumps(self.doc), encoding="utf-8")
        self.cmd = [sys.executable, "-B", str(RELAY_SCRIPT), str(self.source), "--state-dir", str(self.state)]

    @contextmanager
    def serve(self, *, thread=None, unknown=False):
        env = {**os.environ, "CODEX_THREAD_ID": thread or self.thread,
               "PATH": os.pathsep.join((str(RELAY_FIXTURE), os.defpath, os.environ.get("PATH", ""))),
               "REVIEW_QUEUE_LOG": str(self.queue_log), "REVIEW_QUEUE_UNKNOWN": "1" if unknown else ""}
        with subprocess.Popen(self.cmd, cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
            try:
                self.assertTrue(select.select([child.stdout], [], [], 5)[0], "Relay did not announce a URL")
                url = child.stdout.readline().strip()
                if not url and child.poll() is not None:
                    self.fail(child.stderr.read())
                self.assertRegex(url, r"^http://127\.0\.0\.1:[0-9]+/resume/[A-Za-z0-9_-]+$")
                yield url
            finally:
                stop_child(child)

    def request(self, url, *, packet=None, token=None, origin=None, host=None):
        headers = {} if host is None else {"Host": host}
        body = None
        if packet is not None:
            body = json.dumps(packet).encode()
            headers.update({"Content-Type": "application/json", "Origin": origin,
                            "X-Review-Key": token})
        try:
            response = urlopen(Request(url, data=body, headers=headers), timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, response.headers, response.read().decode()

    def session(self, launch):
        status, headers, page = self.request(launch)
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        embedded = re.search(r'<script type="application/json" id="codex-review-session">(.*?)</script>', page)
        self.assertIsNotNone(embedded)
        return json.loads(embedded.group(1))

    def send(self, launch, packet, token, *, origin=None):
        base = launch.partition("/resume/")[0]
        status, _, body = self.request(base + "/send-review", packet=packet, token=token, origin=origin or base)
        return status, json.loads(body)

    def attempts(self):
        if not self.queue_log.exists():
            return []
        return [json.loads(line) for line in self.queue_log.read_text(encoding="utf-8").splitlines()]

    def packet(self):
        return {
            "schema": "diagram-annotator-review/v1", "packetId": "pkt-relay-1",
            "createdAt": datetime.now(timezone.utc).isoformat(), "action": "feedback", "route": None,
            "focusFrameId": "draft", "focusPinId": None, "document": self.doc,
            "annotations": [{"id": 1, "frameId": "draft", "x": 9, "y": 5, "pinX": 9, "pinY": 5,
                             "targetId": "clause", "targetLabel": "Clause", "status": "open",
                             "comment": "Move this note above the field.", "orphan": False, "orphanReason": ""}],
            "heldPinIds": [], "framePngs": [{"frameId": "draft", "pngDataUrl":
                "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a08sAAAAASUVORK5CYII="}],
        }

    def test_mount_bound_document_without_serving_private_files(self):
        with self.serve() as launch:
            session = self.session(launch)
            base = launch.partition("/resume/")[0]
            self.assertEqual(session["document"], self.doc)
            self.assertIsNone(session["packet"])
            self.assertTrue(session["token"])
            self.assertIsNone(session["delivery"])
            for path in ("/", "/resume", "/storyboard.json", "/review.json", "/%2e%2e/storyboard.json"):
                self.assertEqual(self.request(base + path)[0], 404, path)
            self.assertEqual(self.request(launch, host="unrelated.invalid")[0], 404)
            self.assertEqual(self.attempts(), [])

    def test_invalid_or_unbound_submissions_have_no_queue_attempt(self):
        with self.serve() as base:
            token = self.session(base)["token"]
            packet = self.packet()
            self.assertEqual(self.send(base, packet, "invalid")[0], 403)
            self.assertEqual(self.send(base, packet, token, origin="http://other.invalid")[0], 403)
            variants = {
                "empty": {**packet, "annotations": []},
                "wrong round": {**packet, "document": {**self.doc, "roundId": "other"}},
                "wrong revision": {**packet, "document": {**self.doc, "revision": 3}},
                "wrong source": {**packet, "document": {**self.doc, "sourceRevision": "b" * 40}},
                "wrong frame image": {**packet, "framePngs": [{**packet["framePngs"][0], "frameId": "other"}]},
                "non-feedback action": {**packet, "action": "export"},
            }
            for name, invalid in variants.items():
                with self.subTest(name=name):
                    self.assertGreaterEqual(self.send(base, invalid, token)[0], 400)
            self.assertIsNone(self.session(base)["packet"])
            self.assertEqual(self.attempts(), [])

    def test_duplicate_submissions_and_restart_return_the_saved_packet_once(self):
        packet = self.packet()
        with self.serve() as base:
            token = self.session(base)["token"]
            self.assertEqual(self.send(base, packet, token), (200, {"queued": True}))
            self.assertEqual(self.send(base, packet, token), (200, {"queued": True}))
        with self.serve() as base:
            session = self.session(base)
            self.assertNotEqual(session["token"], token)
            self.assertEqual(session["packet"], packet)
            self.assertEqual(session["delivery"], "queued")
            self.assertEqual(self.send(base, packet, session["token"]), (200, {"queued": True}))
        with self.serve(thread=self.other_thread) as base:
            self.assertIsNone(self.session(base)["packet"])
        for changed_doc in ({**self.doc, "revision": 3}, {**self.doc, "title": "A different storyboard"}):
            self.source.write_text(json.dumps(changed_doc), encoding="utf-8")
            with self.serve() as base:
                self.assertIsNone(self.session(base)["packet"])
        [call] = self.attempts()
        self.assertEqual(call[:4], ["queue", "--thread", self.thread, "--message"])
        self.assertEqual(call[5:], ["--resume"])
        self.assertNotIn(packet["annotations"][0]["comment"], call[4])
        packets = list(self.state.rglob("review.json"))
        self.assertEqual(len(packets), 1)
        self.assertTrue(packets[0].is_absolute())
        self.assertIn(str(packets[0]), call[4])
        self.assertEqual(json.loads(packets[0].read_text(encoding="utf-8")), packet)

    def test_unknown_queue_outcome_survives_restart_without_automatic_retry(self):
        packet = self.packet()
        with self.serve(unknown=True) as base:
            token = self.session(base)["token"]
            status, body = self.send(base, packet, token)
            self.assertGreaterEqual(status, 400)
            self.assertFalse(body.get("queued"))
        with self.serve() as base:
            session = self.session(base)
            self.assertEqual(session["packet"], packet)
            self.assertEqual(session["delivery"], "uncertain")
            status, body = self.send(base, packet, session["token"])
            self.assertGreaterEqual(status, 400)
            self.assertFalse(body.get("queued"))
        self.assertEqual(len(self.attempts()), 1)


class CodexSvgReviewTest(unittest.TestCase):
    def test_bound_storyboard_feedback_rejects_mismatches_and_deduplicates_cumulative_pins(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            thread_dir = directory / "visuals"
            thread_dir.mkdir()
            source = directory / "storyboard.json"
            source_revision = "a" * 40
            original = "Show the warning beside Publish.\nKeep the check."
            acceptance_case = "PUBLISH-01 / Warning precedes confirmation"
            storyboard = {
                "roundId": "release", "revision": 2, "sourceRevision": source_revision,
                "frames": [{
                    "id": "form", "label": "Form",
                    "svg": '<svg viewBox="0 0 100 50"><g id="warning" data-label="Warning"><rect width="20" height="10"/></g></svg>',
                    "promptTargets": [{"targetId": "warning", "original": original, "acceptanceCase": acceptance_case}],
                }],
            }
            source.write_text(json.dumps(storyboard), encoding="utf-8")
            render = [sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                      "--thread-dir", str(thread_dir)]
            validate = [sys.executable, "-B", str(SKILL_DIR / "scripts" / "validate_codex_feedback.py")]
            first = directory / "first.txt"
            second = directory / "second.txt"
            intro = (
                "Review these storyboard observations and prompt proposals. Assess them against the current plan. "
                "Each pin is feedback for review and conveys no approval to edit or execute.\n\n"
            )
            binding = directory / "binding.json"

            def run(cmd):
                return subprocess.run(cmd, capture_output=True, text=True, check=False)

            # A repeated frame label can expand past the reader limit while the
            # SVG and preview still fit. Never deliver that unusable review.
            large = directory / "large.json"
            nodes = "".join(f'<g id="t{i}" data-label="T"/>' for i in range(1500))
            large.write_text(json.dumps({**storyboard, "frames": [{
                "id": "large", "label": "A" * 600, "svg": f'<svg viewBox="0 0 20 20">{nodes}</svg>'
            }]}), encoding="utf-8")
            oversized = run([*render, "--name", "large", "--thread-id", "thread1",
                             "--binding-out", str(binding), str(large)])
            self.assertIn("split", oversized.stderr)
            self.assertFalse(binding.exists())
            self.assertFalse((thread_dir / "large.html").exists())

            bound = run([*render, "--name", "review", "--thread-id", "thread1", "--binding-out", str(binding), str(source)])
            self.assertEqual(bound.returncode, 0, bound.stderr)
            self.assertEqual(binding.stat().st_mode & 0o777, 0o600)
            self.assertNotIn("thread1", (thread_dir / "review.html").read_text(encoding="utf-8"))
            review = json.loads(binding.read_text(encoding="utf-8"))
            just_rerendered = directory / "another.json"
            result = run([*render, "--name", "again", "--thread-id", "thread1", "--binding-out", str(just_rerendered), str(source)])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotEqual(json.loads(just_rerendered.read_text())["reviewId"], review["reviewId"])
            payload = {key: review[key] for key in ("reviewId", "roundId", "revision", "sourceRevision")}
            pin = {"id": 1, "frameId": "form", "frameLabel": "Form", "targetId": "warning", "targetLabel": "Warning",
                   "comment": "Keep the permission check."}
            edit = {**pin, "id": 2, "comment": "", "proposal": {"original": original, "acceptanceCase": acceptance_case,
                    "replacement": "Show the warning above Publish.\nKeep the check."}}
            first.write_text(intro + json.dumps({**payload, "pins": [pin]}), encoding="utf-8")

            def result_after(*pins, fields=None, thread="thread1", revision=source_revision, active_binding=binding):
                second.write_text(intro + json.dumps({**payload, **(fields or {}), "pins": pins}), encoding="utf-8")
                return run([*validate, "--binding", str(active_binding), "--thread-id", thread, "--source", str(source),
                            "--source-revision", revision, str(first), str(second)])

            result = result_after(pin, edit)
            self.assertEqual(result.returncode, 0, result.stderr)
            accepted = json.loads(result.stdout)
            self.assertEqual([item["id"] for item in accepted["observations"]], [1])
            self.assertEqual(accepted["proposals"], [{"id": 2, "frameId": "form", "targetId": "warning", **edit["proposal"]}])

            stale_and_invalid = [
                {"fields": {"reviewId": "other"}}, {"fields": {"roundId": "other"}}, {"fields": {"revision": 3}},
                {"fields": {"sourceRevision": "b" * 40}}, {"fields": {"approved": True}}, {"thread": "thread2"},
                {"revision": "b" * 40}, {"active_binding": just_rerendered},
            ]
            for changes in stale_and_invalid:
                with self.subTest(changes=changes):
                    result = result_after(pin, edit, **changes)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
            bad_pins = [
                {**edit, "frameId": "wrong"}, {**edit, "targetId": "wrong"},
                {**edit, "proposal": {**edit["proposal"], "original": "wrong"}},
                {**edit, "proposal": {**edit["proposal"], "acceptanceCase": "wrong"}},
                {**edit, "proposal": {**edit["proposal"], "replacement": ""}},
                {**pin, "comment": "substitute a previously received observation"},
                {**edit, "proposal": {**edit["proposal"], "approved": True}},
            ]
            for changed in bad_pins:
                with self.subTest(pin=changed):
                    result = result_after(changed)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
            source.write_text(json.dumps(storyboard) + "\n", encoding="utf-8")
            self.assertNotEqual(result_after(pin, edit).returncode, 0)

            unbound = run([*render, "--name", "unbound", str(source)])
            self.assertIn("prompt targets require a bound review", unbound.stderr)
            storyboard["frames"][0]["promptTargets"][0]["targetId"] = "absent"
            source.write_text(json.dumps(storyboard), encoding="utf-8")
            invalid = run([*render, "--name", "invalid", "--thread-id", "thread1",
                           "--binding-out", str(directory / "invalid.json"), str(source)])
            self.assertIn("unique selectable SVG ID", invalid.stderr)
            self.assertFalse((directory / "invalid.json").exists())

    def test_narrative_storyboard_carries_plain_text_and_requests_wide_view(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "storyboard.json"
            source.write_text(json.dumps({
                "roundId": "release", "revision": 2, "title": "Release review", "goal": "Verify CI",
                "outcome": "Hold if blocked", "frames": [{
                    "id": "blocked", "label": "Blocked", "svg": '<svg viewBox="0 0 200 100" />',
                    "story": {"what": "Missing CI", "why": "Job failed", "consequence": "Block release",
                              "dissent": '<script>example()</script>'},
                }],
            }), encoding="utf-8")
            result = subprocess.run([
                sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                "--thread-dir", str(directory), "--name", "review", str(source),
            ], check=True, capture_output=True, text=True)
            reference = result.stdout.strip().removeprefix("visualize").removesuffix("")
            self.assertEqual(json.loads(reference)["mode"], "wide")
            fragment = (directory / "review.html").read_text(encoding="utf-8")
            self.assertIn('data-frame="blocked"', fragment)
            self.assertIn('data-consequence="Block release"', fragment)
            self.assertIn('data-dissent="&lt;script&gt;example()&lt;/script&gt;"', fragment)
            self.assertIn("Verify CI", fragment)
            self.assertIn("Hold if blocked", fragment)

    def test_fragment_preserves_source_targets_and_scopes_references_per_frame(self) -> None:
        svg = (
            '<svg viewBox="0 0 200 100" aria-labelledby="heading">'
            '<title id="heading">Gate</title><defs><marker id="tip" /></defs>'
            '<g id="gate" data-label="Gate" data-why="&lt;/script&gt;">'
            '<path d="M10 10 H100" marker-end="url(#tip)" /></g></svg>'
        )
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "source.json"
            source.write_text(json.dumps({
                "roundId": "release", "revision": 2,
                "frames": [{"id": "before", "svg": svg}, {"id": "after", "svg": svg}],
            }), encoding="utf-8")
            command = [
                sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                "--thread-dir", str(directory), "--name", "review", str(source),
            ]
            result = subprocess.run(command, check=True, capture_output=True, text=True)
            output = directory / "review.html"
            reference = result.stdout.strip().removeprefix("visualize").removesuffix("")
            self.assertEqual(json.loads(reference), {"path": str(output.resolve())})
            fragment = output.read_text(encoding="utf-8")
            self.assertEqual(fragment.count('data-target-id="gate"'), 2)
            self.assertEqual(fragment.count("</script>"), 1)
            self.assertRegex(fragment, r'data-round="release" data-revision="2"')
            self.assertRegex(fragment, r'aria-labelledby="(svg-review-[0-9a-f]+-0-0)"[^>]*><title id="\1"')
            self.assertRegex(fragment, r'aria-labelledby="(svg-review-[0-9a-f]+-1-0)"[^>]*><title id="\1"')
            self.assertNotIn('url(#tip)', fragment)
            rerun = subprocess.run(command, capture_output=True)
            self.assertNotEqual(rerun.returncode, 0)
            self.assertEqual(output.read_text(encoding="utf-8"), fragment)

    def test_codex_fragment_attaches_author_supplied_source_context_to_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "storyboard.json"
            source.write_text(json.dumps({
                "roundId": "release", "revision": 3,
                "frames": [{
                    "id": "gate", "label": "Gate",
                    "svg": '<svg viewBox="0 0 200 100"><g id="ask-first" data-label="Ask First (BEH-816)" /></svg>',
                    "sourceRefs": [{
                        "id": "beh-816-source", "label": "BEH-816", "nodeId": "ask-first",
                        "path": "docs/use-cases/BEH-816.md", "startLine": 12, "endLine": 14,
                        "excerpt": '<script>unsafe()</script>',
                        "relevance": "The node cannot continue without the exact question and OK click.",
                        "href": "https://example.invalid/beh-816#L12-L14",
                    }],
                }],
            }), encoding="utf-8")
            result = subprocess.run([
                sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                "--thread-dir", str(directory), "--name", "review", str(source),
            ], check=True, capture_output=True, text=True)
            fragment = (directory / "review.html").read_text(encoding="utf-8")
            self.assertIn('data-node-id="ask-first"', fragment)
            self.assertIn('data-label="BEH-816"', fragment)
            self.assertIn('data-excerpt="&lt;script&gt;unsafe()&lt;/script&gt;"', fragment)
            self.assertIn('data-relevance="The node cannot continue without the exact question and OK click."', fragment)
            self.assertIn('data-href="https://example.invalid/beh-816#L12-L14"', fragment)
            self.assertIn("Why this node matters", fragment)
            self.assertNotIn('<script>unsafe()</script>', fragment)
            self.assertEqual(json.loads(result.stdout.strip().removeprefix("visualize").removesuffix("")),
                             {"path": str((directory / "review.html").resolve())})

    def test_invalid_source_context_is_reported_without_breaking_legacy_svg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "storyboard.json"
            source.write_text(json.dumps({
                "roundId": "release", "revision": 3,
                "frames": [{
                    "id": "gate", "svg": '<svg viewBox="0 0 200 100"><g id="gate" data-label="Gate" /></svg>',
                    "sourceRefs": [{
                        "id": "bad", "label": "BEH-816", "nodeId": "missing",
                        "path": "docs/use-cases/BEH-816.md", "startLine": 0, "endLine": 2,
                        "excerpt": "Unverified context", "relevance": "Unverified reason.",
                        "href": "javascript:alert(1)",
                    }],
                }, {"id": "legacy", "svg": '<svg viewBox="0 0 200 100" />'}],
            }), encoding="utf-8")
            subprocess.run([
                sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                "--thread-dir", str(directory), "--name", "review", str(source),
            ], check=True, capture_output=True, text=True)
            fragment = (directory / "review.html").read_text(encoding="utf-8")
            self.assertIn('data-invalid-sources="true"', fragment)
            self.assertIn('data-frame="legacy"', fragment)
            self.assertIn("Some source references could not be opened", fragment)
            self.assertNotIn("javascript:alert", fragment)
            self.assertNotIn('data-node-id="missing"', fragment)

    def test_inline_refs_preserve_normalized_warnings_and_reject_ambiguous_links(self) -> None:
        svg = '<svg viewBox="0 0 200 100"><g id="gate" data-label="Gate" /></svg>'
        valid = {
            "id": "beh-816", "label": "BEH-816", "nodeId": "gate", "path": "docs/BEH-816.md",
            "startLine": 12, "endLine": 14, "excerpt": "Exact permission check.",
            "relevance": "This node requires the user to confirm.",
        }
        raw_refs = [
            {**valid}, {**valid},
            {**valid, "id": "bad-link", "href": "https://user:secret@example.invalid/BEH"},
            {**valid, "id": "bad-path", "path": "docs/../private.md"},
            {**valid, "id": "missing", "nodeId": "not-in-svg"},
            {**valid, "id": "good-link", "href": "https://example.invalid/BEH-816#L12-L14"},
            *[{**valid, "id": f"extra-{number}"} for number in range(20)],
        ]
        mod = _load_mod()
        normalized, warnings = mod._source_refs(raw_refs, svg, ["older:missing-node"])
        self.assertEqual([ref["id"] for ref in normalized], ["good-link", *[f"extra-{number}" for number in range(18)]])
        self.assertIn("beh-816:duplicate-id", warnings)
        self.assertIn("bad-link:invalid-link", warnings)
        self.assertIn("bad-path:invalid-fields", warnings)
        self.assertIn("missing:missing-node", warnings)
        self.assertIn("sourceRefs:too-many", warnings)
        self.assertIn("older:missing-node", warnings)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "normalized.json"
            source.write_text(json.dumps({
                "roundId": "release", "revision": 4,
                "frames": [{"id": "gate", "svg": svg, "sourceRefs": normalized, "sourceRefsWarnings": warnings}],
            }), encoding="utf-8")
            subprocess.run([
                sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                "--thread-dir", str(directory), "--name", "review", str(source),
            ], check=True, capture_output=True, text=True)
            fragment = (directory / "review.html").read_text(encoding="utf-8")
            self.assertEqual(fragment.count('data-node-id="gate"'), len(normalized))
            self.assertIn('data-id="good-link"', fragment)
            self.assertNotIn('data-id="beh-816"', fragment)
            self.assertNotIn('data-href="https://user:secret@example.invalid/BEH"', fragment)
            for warning in warnings:
                self.assertIn(f'<template data-source-warning>{html.escape(warning)}</template>', fragment)

    def test_unsupported_or_active_svg_never_produces_a_fragment(self) -> None:
        cases = (
            '<g onload="doThing()" />',
            '<script />',
            '<foreignObject />',
            '<a href="https://example.invalid/" />',
            '<rect fill="url(https://example.invalid/)" />',
            '<rect stroke="u&#114;l(https://example.invalid/)" />',
            '<rect style="fill:red" />',
            '<g xmlns="http://www.w3.org/1999/xhtml" />',
            '<g id="same" /><g id="same" />',
            '<g data-label="No ID" />',
        )
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / "source.svg"
            command = [
                sys.executable, "-B", str(SKILL_DIR / "scripts" / "render_codex_review.py"),
                "--thread-dir", str(directory), "--name", "review", str(source),
            ]
            for element in cases:
                with self.subTest(element=element):
                    source.write_text(f'<svg viewBox="0 0 200 100">{element}</svg>', encoding="utf-8")
                    result = subprocess.run(command, capture_output=True)
                    self.assertEqual(result.returncode, 1)
                    self.assertFalse((directory / "review.html").exists())


class StoryboardBridgeTest(unittest.TestCase):
    def _load_bridge(self):
        path = SKILL_DIR / "scripts" / "storyboard_bridge.py"
        spec = importlib.util.spec_from_file_location("storyboard_bridge", str(path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def _run_bridge(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(SKILL_DIR / "scripts" / "storyboard_bridge.py"), *args],
            capture_output=True,
            text=True,
        )

    def test_allowlists_match_annotator_html_exactly(self) -> None:
        bridge = self._load_bridge()
        html_text = (SKILL_DIR / "assets" / "annotator.html").read_text(encoding="utf-8")

        def extract_set(name: str) -> frozenset[str]:
            m = re.search(rf"const {name} = new Set\(\[(.*?)\]\);", html_text, flags=re.S)
            self.assertIsNotNone(m, f"missing {name} in annotator.html")
            return frozenset(re.findall(r'"([^"]+)"', m.group(1)))

        self.assertEqual(bridge.SVG_ALLOWED_TAGS, extract_set("SVG_ALLOWED_TAGS"))
        self.assertEqual(bridge.SVG_ALLOWED_ATTRS, extract_set("SVG_ALLOWED_ATTRS"))
        self.assertEqual(bridge.SVG_ALLOWED_STYLE_PROPS, extract_set("SVG_ALLOWED_STYLE_PROPS"))

    def test_check_svg_allowlist_and_strict_labels(self) -> None:
        bridge = self._load_bridge()
        good = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><title>Good</title><g id="n1" data-label="Node 1"><rect x="10" y="10" width="50" height="30" fill="#0176D3"/></g></svg>'
        res_good = bridge.check_svg_text(good, "good.svg")
        self.assertTrue(res_good["ok"], res_good)
        self.assertEqual(res_good["warnings"], [])
        self.assertEqual(res_good["title"], "Good")
        self.assertEqual(res_good["labeledNodes"], 1)

        bad_cases = {
            "style_tag": '<svg viewBox="0 0 100 100"><style>.x{fill:red}</style><rect id="a" data-label="A"/></svg>',
            "script_tag": '<svg viewBox="0 0 100 100"><script>alert(1)</script><rect id="a" data-label="A"/></svg>',
            "foreign_object": '<svg viewBox="0 0 100 100"><foreignObject/><rect id="a" data-label="A"/></svg>',
            "doctype": '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg viewBox="0 0 100 100"><rect id="a" data-label="A"/></svg>',
            "duplicate_id": '<svg viewBox="0 0 100 100"><rect id="dup" data-label="1"/><rect id="dup" data-label="2"/></svg>',
            "reserved_id": '<svg viewBox="0 0 100 100"><g id="__da_pins" data-label="Bad"/></svg>',
            "external_href": '<svg viewBox="0 0 100 100"><image href="https://example.invalid/x.png" id="i" data-label="I"/></svg>',
            "unsafe_style_url": '<svg viewBox="0 0 100 100"><rect style="fill:url(https://example.invalid/)" id="r" data-label="R"/></svg>',
            "missing_viewbox": '<svg width="100" height="50"><rect id="r" data-label="R"/></svg>',
            "bad_aspect": '<svg viewBox="0 0 10000 5"><rect id="r" data-label="R"/></svg>',
            "oversize_bytes": '<svg viewBox="0 0 100 100"><!-- ' + ("x" * 400_050) + ' --></svg>',
            "too_many_descendants": '<svg viewBox="0 0 100 100">' + ("<rect/>" * 6001) + '</svg>',
        }
        for name, svg in bad_cases.items():
            with self.subTest(case=name):
                res = bridge.check_svg_text(svg, f"{name}.svg")
                self.assertFalse(res["ok"], f"expected {name} to fail: {res}")

        warn_svg = '<svg viewBox="0 0 100 100"><rect fill="var(--brand)"/></svg>'
        res_warn = bridge.check_svg_text(warn_svg, "warn.svg", strict_labels=False)
        self.assertTrue(res_warn["ok"])
        self.assertEqual(len(res_warn["warnings"]), 2)
        res_strict = bridge.check_svg_text(warn_svg, "warn.svg", strict_labels=True)
        self.assertFalse(res_strict["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            real = tdir / "real.svg"
            real.write_text(good, encoding="utf-8")
            sym = tdir / "link.svg"
            sym.symlink_to(real)
            proc = self._run_bridge("check", str(sym))
            self.assertEqual(proc.returncode, 2)

    def test_publish_natural_sort_companion_html_and_reopen_round(self) -> None:
        mcp = _load_mod()
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            sb_dir = tdir / "sb"
            sb_dir.mkdir()
            data_dir = tdir / "plugin-data"
            data_dir.mkdir()
            for fname, title in (("10-third.svg", "Third"), ("2-second.svg", "Second"), ("1-first.svg", "First")):
                (sb_dir / fname).write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><title>{title}</title><g id="gate" data-label="Gate"/></svg>',
                    encoding="utf-8",
                )
            (sb_dir / "interactive.html").write_text("<html></html>", encoding="utf-8")
            manifest = sb_dir / "manifest.json"
            manifest.write_text(json.dumps({
                "frames": [
                    {
                        "file": "1-first.svg",
                        "id": "first",
                        "label": "First Frame",
                        "caption": "Opening step",
                        "story": {"what": "What", "why": "Why"},
                        "sourceRefs": [{
                            "id": "ref-1", "label": "Spec", "nodeId": "gate",
                            "path": "docs/spec.md", "startLine": 1, "endLine": 5,
                            "excerpt": "Excerpt.", "relevance": "Gate rule.",
                        }],
                    },
                    {"file": "2-second.svg", "id": "second"},
                    {"file": "10-third.svg", "id": "third"},
                ],
            }), encoding="utf-8")

            # Reject da-standby
            res_sb = self._run_bridge("publish", str(sb_dir), "--round-id", "da-standby", "--title", "Bad", "--dry-run")
            self.assertEqual(res_sb.returncode, 2)

            # Reject >8 frames
            many = tdir / "many"
            many.mkdir()
            for i in range(9):
                (many / f"{i}.svg").write_text('<svg viewBox="0 0 100 100"><g id="a" data-label="A"/></svg>', encoding="utf-8")
            res_many = self._run_bridge("publish", str(many), "--round-id", "too-many", "--title", "Many", "--dry-run")
            self.assertEqual(res_many.returncode, 2)

            # Refuse overwriting input SVG with --out
            res_ow = self._run_bridge("publish", str(sb_dir / "1-first.svg"), "--round-id", "ow", "--title", "OW", "--out", str(sb_dir / "1-first.svg"))
            self.assertEqual(res_ow.returncode, 2)

            # Natural sort dry-run without manifest
            res_nat = self._run_bridge("publish", str(sb_dir), "--round-id", "nat-sort", "--title", "Nat", "--dry-run", "--json")
            self.assertEqual(res_nat.returncode, 0, res_nat.stderr)
            nat_doc = json.loads(res_nat.stdout)
            self.assertEqual([f["id"] for f in nat_doc["frames"]], ["1-first", "2-second", "10-third"])
            self.assertEqual(len(nat_doc["companionHtml"]), 1)

            # Publish to temp --data-dir and reopen via DiagramAnnotatorServer
            res_pub = self._run_bridge(
                "publish", str(sb_dir),
                "--round-id", "bridge-e2e", "--title", "Bridge E2E",
                "--manifest", str(manifest),
                "--data-dir", str(data_dir), "--json",
            )
            self.assertEqual(res_pub.returncode, 0, res_pub.stderr)
            pub_doc = json.loads(res_pub.stdout)
            self.assertTrue(pub_doc["published"])
            self.assertEqual(pub_doc["revision"], 1)
            self.assertEqual(pub_doc["frames"][0]["sourceRefsCount"], 1)
            self.assertEqual(pub_doc["frames"][0]["sourceRefsWarnings"], [])
            server = mcp.DiagramAnnotatorServer(data_dir)
            reopened = server._reopen("bridge-e2e")["structuredContent"]
            self.assertEqual([f["id"] for f in reopened["frames"]], ["first", "second", "third"])
            self.assertNotIn("companionHtml", reopened)

    def test_hosted_hold_round_trip_and_same_revision_resolution(self):
        helper = DiagramAnnotatorMcpTest()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            data = base / "data"
            srv = _load_mod().DiagramAnnotatorServer(data)
            helper.present(srv)
            pins = [{"id": i, "frameId": "main", "x": 1, "y": 2, "comment": "Check"} for i in (7, 9)]
            helper.draft(srv, pins)
            args = dict(action="challenge_pin", focusPinId=7, focusFrameId="main", route="independent",
                        heldPinIds=[9], historicalEvidence=None, updateLatest=False, packetId="pkt-focus",
                        framePngs=[{"frameId": "main", "pngDataUrl": VALID_PNG}])
            for delta in ({"heldPinIds": []}, {"focusPinId": True}, {"framePngs": []}, {"route": None}):
                with self.assertRaises(ValueError):
                    helper.draft(srv, pins, **{**args, **delta})
            save = helper.draft(srv, pins, **args)
            dest = base / "out"
            result = self._run_bridge("unpack", save["jsonPath"], "--out-dir", str(dest))
            self.assertEqual(result.returncode, 0, result.stderr)
            feedback = json.loads((dest / "feedback.json").read_text())
            self.assertEqual(feedback["heldPinIds"], [9])
            self.assertFalse(feedback["frameInventoryUnknown"])
            self.assertEqual(feedback["unassessedFrames"], [])
            whole_args = dict(args, action="challenge_diagram", heldPinIds=[7, 9], packetId="pkt-whole")
            del whole_args["focusPinId"]
            whole = helper.draft(srv, pins, **whole_args)
            whole_path = Path(whole["jsonPath"])
            bridge = self._load_bridge()
            packet = bridge.normalize_hosted(json.loads(whole_path.read_text()), whole_path)
            self.assertIn("Re-challenge", bridge._format_brief(packet, whole_path, []))
            with self.assertRaisesRegex(ValueError, "held pin"):
                helper.present(srv, resolvePacketId="pkt-whole", resolvePins=[7])
            self.assertEqual(feedback["route"], "independent")
            self.assertTrue(feedback["annotations"][1]["held"])
            brief = (dest / "brief.md").read_text()
            self.assertIn("Held Observations", brief)
            self.assertNotIn("Actionable", brief)
            self.assertIn("--resolve-packet-id", brief)
            svg = base / "main.svg"
            svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40"><title>Review</title><rect width="10" height="20"/></svg>')
            publish = ("publish", str(svg), "--round-id", "test-round", "--title", "Edit", "--data-dir", str(data))
            pair = ("--resolve-packet-id", "pkt-focus", "--resolve-pin")
            self.assertNotEqual(self._run_bridge(*publish, *pair, "9").returncode, 0)
            self.assertNotEqual(self._run_bridge(*publish, "--resolve-pin", "7").returncode, 0)
            dry = self._run_bridge(*publish, *pair, "7", "--dry-run", "--json")
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("Dry run only", str(json.loads(dry.stdout)["warnings"]))
            success = self._run_bridge(*publish, *pair, "7")
            self.assertEqual(success.returncode, 0, success.stderr)
            current = helper.load(srv)
            self.assertEqual([p["status"] for p in current["annotations"]], ["resolved", "open"])
            self.assertEqual(current["revision"], 2)
            stale = self._run_bridge(*publish, *pair, "7")
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("different diagram revision", stale.stderr)
            self.assertEqual(helper.load(srv), current)

    def test_review_evidence_boundaries(self):
        bridge = self._load_bridge()
        marker = "x\n\n## Unrelated heading\n```"
        pin = dict(id=7, frameId="past", targetId=marker, targetLabel=marker, comment=marker,
                   orphan=True, orphanReason="missing-frame", kind="region",
                   region=dict(x=0, y=0, w=1, h=2, enclosedIds=[marker]))
        history = dict(packetId="pkt-old", roundId="test-round", frameId="past", revision=1)
        packet = dict(schema="diagram-annotator-review/v1", packetId="pkt-present", action="challenge_pin",
                      route="forked", focusPinId=7, focusFrameId="past", heldPinIds=[], historicalEvidence=history,
                      document=dict(roundId="test-round", revision=2, title=marker, frames=[{"id": "a"}, {"id": "b"}]),
                      annotations=[pin], framePngs=[dict(frameId=f, pngDataUrl=VALID_PNG) for f in ("a", "b")])
        norm = bridge.normalize_portable(packet)
        brief = bridge._format_brief(norm, Path("feedback.json"), [])
        self.assertEqual(norm["historicalEvidence"], history)
        self.assertIn("pkt-old", brief)
        self.assertNotIn("\n## Unrelated heading", brief)
        self.assertNotIn("```", brief)
        self.assertEqual(norm["annotations"][0]["comment"], marker)
        for change in ({"action": marker}, {"route": marker}, {"annotations": [pin, None]},
                       {"annotations": [pin, pin]}, {"historicalEvidence": dict(history, revision=2)},
                       {"framePngs": []}, {"framePngs": packet["framePngs"][:1]},
                       {"heldPinIds": [7]}, {"focusPinId": True}):
            with self.assertRaises(ValueError):
                bridge.normalize_portable({**packet, **change})
        legacy = dict(packetId="pkt-old", roundId="test-round", revision=1, annotations=[dict(id=9)])
        older = bridge.normalize_hosted(legacy, Path("packet.json"))
        self.assertEqual(older["holdState"], "unknown")
        self.assertTrue(older["annotations"][0]["held"])
        self.assertIn("Hold state unknown", bridge._format_brief(older, Path("feedback.json"), []))

    def test_unpack_portable_and_hosted_packets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # Portable packet with heldPinIds overlay + full geometry
            portable_path = tdir / "portable.json"
            portable_doc = {
                "schema": "diagram-annotator-review/v1",
                "packetId": "pkt-port-1",
                "action": "challenge_pin",
                "route": "independent",
                "focusFrameId": "f1",
                "focusPinId": 1,
                "heldPinIds": [2],
                "document": {"roundId": "port-round", "revision": 2, "title": "Portable Title", "frames": [{"id": "f1"}]},
                "annotations": [
                    {"id": 1, "kind": "pin", "status": "open", "frameId": "f1", "targetId": "n1", "targetLabel": "Node `1`", "x": 10, "y": 20, "origX": 5, "origY": 6, "comment": "Fix ```now```"},
                    {"id": 2, "kind": "region", "status": "reviewing", "frameId": "f1", "targetId": "canvas", "region": {"x": 1, "y": 2, "w": 30, "h": 40, "enclosedIds": ["n1"]}, "comment": "Held region"},
                    {"id": 3, "kind": "arrow", "status": "open", "orphan": True, "orphanReason": "missing-target", "frameId": "f1", "targetId": "gone", "arrow": {"x1": 1, "y1": 2, "x2": 3, "y2": 4, "fromId": "n1", "toId": "gone"}, "comment": "Orphan arrow"},
                    {"id": 4, "kind": "ink", "status": "resolved", "frameId": "f1", "targetId": "canvas", "points": [[1, 2], [9, 8]], "comment": "Done"},
                ],
                "framePngs": [{"frameId": "f1", "pngDataUrl": VALID_PNG}],
            }
            portable_path.write_text(json.dumps(portable_doc), encoding="utf-8")
            port_out = tdir / "port-out"
            res_p = self._run_bridge("unpack", str(portable_path), "--out-dir", str(port_out), "--json")
            self.assertEqual(res_p.returncode, 0, res_p.stderr)
            p_sum = json.loads(res_p.stdout)
            self.assertEqual(p_sum["provenance"], "portable")
            self.assertEqual(len(p_sum["extractedPngPaths"]), 1)
            self.assertTrue(Path(p_sum["extractedPngPaths"][0]).is_file())
            fb = json.loads(Path(p_sum["feedbackPath"]).read_text(encoding="utf-8"))
            self.assertEqual(fb["annotations"][1]["status"], "reviewing")
            self.assertTrue(fb["annotations"][1]["held"])
            self.assertTrue(fb["annotations"][2]["orphan"])
            self.assertEqual(fb["annotations"][2]["orphanReason"], "missing-target")
            self.assertEqual(fb["annotations"][3]["inkBounds"], {"minX": 1, "minY": 2, "maxX": 9, "maxY": 8})
            brief = Path(p_sum["briefPath"]).read_text(encoding="utf-8")
            self.assertIn("Focused Challenge Pin", brief)
            self.assertIn("Held Observations", brief)
            self.assertIn("Orphaned Annotations", brief)
            self.assertIn("orphanReason=missing-target", brief)
            self.assertIn("untrusted data", brief)
            self.assertNotIn("resolvePacketId", brief)

            # Duplicate frameId in framePngs rejected
            dup_path = tdir / "dup-pngs.json"
            dup_path.write_text(json.dumps({
                **portable_doc,
                "framePngs": [
                    {"frameId": "f1", "pngDataUrl": VALID_PNG},
                    {"frameId": "f1", "pngDataUrl": VALID_PNG},
                ],
            }), encoding="utf-8")
            res_dup = self._run_bridge("unpack", str(dup_path), "--out-dir", str(tdir / "dup-out"))
            self.assertEqual(res_dup.returncode, 2)

            # Hosted packet: valid + escaping PNG path rejected
            snap_dir = tdir / "packets" / "pkt-r2-abcd"
            snap_dir.mkdir(parents=True)
            png_file = snap_dir / "frame-f1.png"
            png_file.write_bytes(base64.b64decode(VALID_PNG.split(",", 1)[1]))
            hosted_path = snap_dir / "packet.json"
            hosted_path.write_text(json.dumps({
                "roundId": "hosted-round", "revision": 2, "packetId": "pkt-r2-abcd",
                "focusPinId": 7, "title": "Hosted",
                "annotations": [{"id": 7, "kind": "pin", "status": "open", "frameId": "f1", "targetId": "n1", "x": 1, "y": 2, "comment": "Fix"}],
                "pngPath": str(png_file),
                "framePngPaths": [{"frameId": "f1", "path": str(png_file)}],
            }), encoding="utf-8")
            host_out = tdir / "host-out"
            res_h = self._run_bridge("unpack", str(hosted_path), "--out-dir", str(host_out), "--json")
            self.assertEqual(res_h.returncode, 0, res_h.stderr)
            h_brief = Path(json.loads(res_h.stdout)["briefPath"]).read_text(encoding="utf-8")
            self.assertIn('resolvePacketId: "pkt-r2-abcd"', h_brief)
            self.assertIn("resolvePins: [7]", h_brief)

            # Escaping PNG path rejected
            escape_png = tdir / "outside.png"
            escape_png.write_bytes(base64.b64decode(VALID_PNG.split(",", 1)[1]))
            bad_hosted = snap_dir / "bad.json"
            bad_hosted.write_text(json.dumps({
                "roundId": "hosted-round", "revision": 2, "packetId": "pkt-r2-abcd",
                "annotations": [], "pngPath": str(escape_png),
            }), encoding="utf-8")
            res_bad = self._run_bridge("unpack", str(bad_hosted), "--out-dir", str(tdir / "bad-out"))
            self.assertEqual(res_bad.returncode, 2)

    def test_check_sanitizer_edge_fixes_symlinks_and_unpack_guards(self) -> None:
        bridge = self._load_bridge()
        # var() must NOT bypass url() or disallowed char checks
        self.assertFalse(bridge.check_svg_text('<svg viewBox="0 0 100 100"><rect fill="var(--x) url(https://evil.com/leak)" id="r" data-label="R"/></svg>')["ok"])
        self.assertFalse(bridge.check_svg_text('<svg viewBox="0 0 100 100"><rect fill="var(--brand_primary)" id="r" data-label="R"/></svg>')["ok"])
        safe_var = bridge.check_svg_text('<svg viewBox="0 0 100 100"><rect fill="var(--brand)" id="r" data-label="R"/></svg>')
        self.assertTrue(safe_var["ok"], safe_var)
        self.assertTrue(any("var(" in w for w in safe_var["warnings"]))

        # Lowercase viewbox rejected (case-sensitive in XML SVG)
        lc_vb = bridge.check_svg_text('<svg viewbox="0 0 100 100"><rect id="r" data-label="R"/></svg>')
        self.assertFalse(lc_vb["ok"])
        self.assertTrue(any("case-sensitive" in e for e in lc_vb["errors"]))

        # Literal xmlns text inside <text> must NOT false-fail
        lit_xmlns = bridge.check_svg_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text id="t" data-label="T">xmlns="http://soap.sforce.com/2006/04/metadata"</text></svg>')
        self.assertTrue(lit_xmlns["ok"], lit_xmlns)

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            good_svg = tdir / "a.svg"
            good_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><g id="g" data-label="G"/></svg>', encoding="utf-8")

            # Symlink manifest refused
            real_m = tdir / "m.json"
            real_m.write_text(json.dumps({"frames": [{"file": "a.svg"}]}), encoding="utf-8")
            sym_m = tdir / "sym-m.json"
            sym_m.symlink_to(real_m)
            self.assertEqual(self._run_bridge("publish", str(good_svg), "--round-id", "sym-t", "--title", "T", "--manifest", str(sym_m), "--dry-run").returncode, 2)

            # Symlink manifest SVG refused
            sym_svg = tdir / "sym.svg"
            sym_svg.symlink_to(good_svg)
            bad_m = tdir / "bad-m.json"
            bad_m.write_text(json.dumps({"frames": [{"file": "sym.svg"}]}), encoding="utf-8")
            self.assertEqual(self._run_bridge("publish", str(tdir), "--round-id", "sym-s", "--title", "T", "--manifest", str(bad_m), "--dry-run").returncode, 2)

            # Symlink --out refused without overwriting target
            victim = tdir / "victim.json"
            victim.write_text("KEEP", encoding="utf-8")
            sym_out = tdir / "out-link.json"
            sym_out.symlink_to(victim)
            self.assertEqual(self._run_bridge("publish", str(good_svg), "--round-id", "sym-o", "--title", "T", "--out", str(sym_out)).returncode, 2)
            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP")

            # Unsupported positional file refused
            txt = tdir / "notes.txt"
            txt.write_text("hi", encoding="utf-8")
            self.assertEqual(self._run_bridge("check", str(txt)).returncode, 2)

            # Hosted invalid packetId rejected & invalid --svg-dir does NOT create --out-dir
            snap_dir = tdir / "packets" / "pkt-inj"
            snap_dir.mkdir(parents=True)
            inj = snap_dir / "packet.json"
            inj.write_text(json.dumps({"roundId": "r1", "revision": 1, "packetId": 'pkt-1"\n## Injected', "annotations": []}), encoding="utf-8")
            self.assertEqual(self._run_bridge("unpack", str(inj), "--out-dir", str(tdir / "inj-out")).returncode, 2)

            port = tdir / "port.json"
            port.write_text(json.dumps({
                "schema": "diagram-annotator-review/v1",
                "packetId": "pkt-port-1",
                "action": "feedback",
                "route": None,
                "focusFrameId": "f1",
                "focusPinId": None,
                "heldPinIds": [],
                "document": {"roundId": "r1", "revision": 1, "frames": [{"id": "f1"}]},
                "annotations": [],
                "framePngs": [{"frameId": "f1", "pngDataUrl": VALID_PNG}],
            }), encoding="utf-8")
            dirty_out = tdir / "must-not-exist"
            res_dirty = self._run_bridge("unpack", str(port), "--out-dir", str(dirty_out), "--svg-dir", str(tdir / "missing-dir"))
            self.assertEqual(res_dirty.returncode, 2)
            self.assertFalse(dirty_out.exists())

    def test_bridge_canonical_tags_write_dotdot_symlink_and_css_style(self) -> None:
        bridge = self._load_bridge()

        # Uppercase root <SVG> rejected with case-sensitivity hint
        uc_root = bridge.check_svg_text('<SVG viewBox="0 0 100 100"><rect id="r" data-label="R"/></SVG>')
        self.assertFalse(uc_root["ok"])
        self.assertTrue(any("case-sensitive" in e and "<svg>" in e for e in uc_root["errors"]), uc_root)

        # Non-canonical descendant tag casing rejected; canonical camelCase accepted
        for bad_markup, hint in [
            ('<svg viewBox="0 0 100 100"><Rect id="r" data-label="R"/></svg>', "<rect>"),
            ('<svg viewBox="0 0 100 100"><defs><lineargradient id="g"/></defs><rect id="r" data-label="R"/></svg>', "<linearGradient>"),
            ('<svg viewBox="0 0 100 100"><defs><clippath id="c"/></defs><rect id="r" data-label="R"/></svg>', "<clipPath>"),
        ]:
            res = bridge.check_svg_text(bad_markup)
            self.assertFalse(res["ok"], bad_markup)
            self.assertTrue(any("case-sensitive" in e and hint in e for e in res["errors"]), res)

        canon = bridge.check_svg_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            '<defs><linearGradient id="g"/><radialGradient id="rg"/><clipPath id="c"/>'
            '<filter id="f"><feDropShadow/><feGaussianBlur/><feOffset/><feBlend/>'
            '<feColorMatrix/><feMerge><feMergeNode/></feMerge></filter></defs>'
            '<rect id="r" data-label="R" fill="url(#g)" clip-path="url(#c)" filter="url(#f)"/></svg>'
        )
        self.assertTrue(canon["ok"], canon)

        # Quote- and comment-aware inline style splitting (incl. strict-labels var() in comments/quotes)
        for ok_style in [
            "font-family: 'Foo;Bar', sans-serif; fill: #111",
            "/* card */ fill: #111; stroke: #222",
            "font-family: &quot;/*keep*/&quot;; fill: #111",
            "/* was var(--ink) */ fill: red",
            "font-family: 'var(--font)'; fill: #111",
        ]:
            res = bridge.check_svg_text(
                f'<svg viewBox="0 0 100 100"><text id="t" data-label="T" style="{ok_style}">Hi</text></svg>',
                strict_labels=True,
            )
            self.assertTrue(res["ok"], (ok_style, res))

        real_var = bridge.check_svg_text(
            '<svg viewBox="0 0 100 100"><text id="t" data-label="T" style="fill: var(--ink)">Hi</text></svg>',
            strict_labels=True,
        )
        self.assertFalse(real_var["ok"], real_var)
        self.assertTrue(any("var(" in e for e in real_var["errors"]), real_var)

        empty_val = bridge.check_svg_text(
            '<svg viewBox="0 0 100 100"><text id="t" data-label="T" style="fill: /* note; more */; stroke: red">Hi</text></svg>'
        )
        self.assertFalse(empty_val["ok"], empty_val)
        self.assertTrue(any("empty value" in e for e in empty_val["errors"]), empty_val)

        unclosed_q = bridge.check_svg_text("""<svg viewBox="0 0 100 100"><text id="t" data-label="T" style="font-family: 'Foo; fill: #111">Hi</text></svg>""")
        self.assertFalse(unclosed_q["ok"])
        self.assertTrue(any("unclosed quote" in e for e in unclosed_q["errors"]), unclosed_q)

        unclosed_c = bridge.check_svg_text('<svg viewBox="0 0 100 100"><text id="t" data-label="T" style="fill: #111 /* open">Hi</text></svg>')
        self.assertFalse(unclosed_c["ok"])
        self.assertTrue(any("unclosed CSS comment" in e for e in unclosed_c["errors"]), unclosed_c)

        unsafe_after_q = bridge.check_svg_text("""<svg viewBox="0 0 100 100"><text id="t" data-label="T" style="font-family: 'A;B'; fill: url(https://evil.example/x)">Hi</text></svg>""")
        self.assertFalse(unsafe_after_q["ok"])
        self.assertTrue(any("unsafe value" in e for e in unsafe_after_q["errors"]), unsafe_after_q)

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            good_svg = tdir / "a.svg"
            good_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><g id="g" data-label="G"/></svg>', encoding="utf-8")

            # Write-side link/../victim.json bypass blocked on publish --out and unpack --out-dir
            target_parent = tdir / "target"
            target_sub = target_parent / "sub"
            target_sub.mkdir(parents=True)
            victim = target_parent / "victim.json"
            victim.write_text("KEEP", encoding="utf-8")
            link = tdir / "link"
            link.symlink_to(target_sub)

            res_pub = self._run_bridge("publish", str(good_svg), "--round-id", "dd-out", "--title", "T", "--out", str(link / ".." / "victim.json"))
            self.assertEqual(res_pub.returncode, 2, res_pub.stderr)
            self.assertIn("refusing symlink component", res_pub.stderr)
            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP")

            # Positive control: normal non-symlink --out succeeds
            ok_out = target_parent / "ok-out.json"
            res_pub_ok = self._run_bridge("publish", str(good_svg), "--round-id", "dd-ok", "--title", "T", "--out", str(ok_out))
            self.assertEqual(res_pub_ok.returncode, 0, res_pub_ok.stderr)
            self.assertTrue(ok_out.is_file())

            port = tdir / "port.json"
            port.write_text(json.dumps({
                "schema": "diagram-annotator-review/v1",
                "packetId": "pkt-dd-1",
                "action": "feedback",
                "route": None,
                "focusFrameId": "f1",
                "focusPinId": None,
                "heldPinIds": [],
                "document": {"roundId": "r1", "revision": 1, "frames": [{"id": "f1"}]},
                "annotations": [],
                "framePngs": [{"frameId": "f1", "pngDataUrl": VALID_PNG}],
            }), encoding="utf-8")
            dotdot_out = link / ".." / "unpacked"
            res_unp = self._run_bridge("unpack", str(port), "--out-dir", str(dotdot_out))
            self.assertEqual(res_unp.returncode, 2, res_unp.stderr)
            self.assertIn("refusing symlink component", res_unp.stderr)
            self.assertFalse((target_parent / "unpacked").exists())

            # Escaping intermediate symlink inside hosted packet snap_dir is already rejected
            outside_dir = tdir / "outside"
            outside_dir.mkdir()
            png_bytes = base64.b64decode(VALID_PNG.split(",", 1)[1])
            (outside_dir / "outside.png").write_bytes(png_bytes)
            snap_dir = tdir / "packets" / "pkt-esc"
            snap_dir.mkdir(parents=True)
            (snap_dir / "sub").symlink_to(outside_dir)
            hosted = snap_dir / "packet.json"
            hosted.write_text(json.dumps({
                "roundId": "r1", "revision": 1, "packetId": "pkt-esc",
                "annotations": [], "pngPath": "sub/outside.png",
            }), encoding="utf-8")
            res_esc = self._run_bridge("unpack", str(hosted), "--out-dir", str(tdir / "esc-out"))
            self.assertEqual(res_esc.returncode, 2, res_esc.stderr)
            self.assertIn("escapes snapshot directory", res_esc.stderr)

            # Positive control: real file inside snap_dir unpacks cleanly
            (snap_dir / "local.png").write_bytes(png_bytes)
            hosted_ok = snap_dir / "packet-ok.json"
            hosted_ok.write_text(json.dumps({
                "roundId": "r1", "revision": 1, "packetId": "pkt-esc",
                "annotations": [], "pngPath": "local.png",
            }), encoding="utf-8")
            res_host_ok = self._run_bridge("unpack", str(hosted_ok), "--out-dir", str(tdir / "esc-ok"))
            self.assertEqual(res_host_ok.returncode, 0, res_host_ok.stderr)


if __name__ == "__main__":
    unittest.main()
