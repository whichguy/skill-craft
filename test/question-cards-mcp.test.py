#!/usr/bin/env python3
"""Hermetic unit & stdio integration tests for Question Cards routing and MCP App server."""
from __future__ import annotations

import base64
import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
MCP_SCRIPT = ROOT / "skills" / "question-cards" / "scripts" / "question_cards_mcp.py"
RENDER_PY = ROOT / "skills" / "question-cards" / "scripts" / "render.py"
REVIEW_PY = ROOT / "skills" / "question-cards" / "scripts" / "review.py"
BUILD_PACKAGES_PY = ROOT / "scripts" / "build-packages.py"


def sample_payload(*, auto_submit: bool = False, xss: bool = False) -> dict:
    title_suffix = ' <script>alert("x")</script> & "q\'s"' if xss else ""
    return {
        "brief": {
            "mode": "grill-with-docs",
            "autoSubmit": auto_submit,
            "goal": "Pick deployment mode" + title_suffix,
            "plan": "Compare inline vs pane",
            "term": "Host bridge",
            "definition": "Thin adapter between cards.html and the host.",
        },
        "questions": [
            [
                "Mode",
                "Which mode?" + title_suffix,
                [
                    ["Inline", "One chat column.", "Fast.", "Long.", "Stays inline.", "Simple.", "Dense."],
                    ["Side pane", "Own tab.", "Roomy.", "Context switch.", "Separate pane.", "Clean.", "Small."],
                ],
                {
                    "handling": "ask",
                    "basis": "Inline matches Codex.",
                    "weights": [70, 30],
                    "comparison": {
                        "strength": "Clear",
                        "priority": "Flow",
                        "confidence": "High",
                        "evidence": "Measured in spike.",
                        "options": [["Strong", "short rounds"], ["Moderate", "dense rounds"]],
                    },
                },
            ]
        ],
        "comparisons": [[1, "Choose side pane for dense rounds."]],
    }


def png_frame(option, shade, *, alt="Interface preview", caption="Proposed placement"):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes((0, shade))))
        + chunk(b"IEND", b"")
    )
    return {
        "option": option,
        "alt": alt,
        "caption": caption,
        "src": "data:image/png;base64," + base64.b64encode(png).decode("ascii"),
        "sha256": hashlib.sha256(png).hexdigest(),
    }


def visual_payload(*frames):
    payload = {"schemaVersion": 2, **sample_payload()}
    payload["questions"][0][3]["visual"] = {
        "id": "deployment-layout",
        "revision": "rev-1",
        "frames": list(frames or (png_frame(None, 0),)),
    }
    return payload


class VisualLiveRouteTests(unittest.TestCase):
    def test_counterargument_identifies_the_row_and_valid_alternative(self):
        payload = sample_payload()
        payload["schemaVersion"] = 2
        payload["questions"].append(sample_payload()["questions"][0])
        payload["comparisons"].append([0, "A is already the recommendation."])
        route = [sys.executable, "-B", str(RENDER_PY.with_name("route.py")), "--live-goal"]
        for index in (0, 2, True, 1):
            with self.subTest(index=index):
                payload["comparisons"][1][0] = index
                proc = subprocess.run(route, input=json.dumps(payload), capture_output=True, text=True)
                if type(index) is int and index == 1:
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(len(json.loads(proc.stdout)["bindings"]), 2)
                else:
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("question 2", proc.stderr)
                    self.assertIn("indices are 1.", proc.stderr)
                    self.assertFalse(proc.stdout)

    def test_visual_attachment_is_local_and_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "private.png"
            data = visual_payload()
            frame = data["questions"][0][3]["visual"]["frames"][0]
            original = frame.copy()
            path.write_bytes(base64.b64decode(frame.pop("src").split(",")[1]))
            del frame["sha256"]
            frame["path"] = str(path)

            def attach():
                return subprocess.run([sys.executable, "-B", str(RENDER_PY.with_name("attach.py"))],
                                      input=json.dumps(data), text=True, capture_output=True)

            result = attach()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(str(path), result.stdout)
            self.assertEqual(json.loads(result.stdout)["questions"][0][3]["visual"]["frames"][0], original)
            path.write_bytes(b"x" * (512 * 1024 + 1))
            self.assertIn("budget", attach().stderr)
            path.unlink()
            self.assertNotEqual(attach().returncode, 0)
            path.symlink_to(RENDER_PY)
            self.assertNotEqual(attach().returncode, 0)

    def test_live_gate_binds_shown_frames_and_decision(self):
        def run(payload, *args):
            return subprocess.run([sys.executable, "-B", str(RENDER_PY.with_name("route.py")),
                                   "--live-goal", *args], input=json.dumps(payload), text=True,
                                  capture_output=True, check=False)

        data = visual_payload()
        first = run(data)
        packet = json.loads(first.stdout)
        self.assertNotIn("request_user_input_async", packet)
        self.assertNotIn("data:image", first.stdout)
        shown = ["--shown", packet["visualFingerprint"]]
        ready = json.loads(run(data, *shown).stdout)
        self.assertEqual(ready["bindings"], packet["bindings"])
        self.assertEqual(set(ready["request_user_input_async"]["questions"][0]), {"title", "options"})
        self.assertNotIn("data:image", json.dumps(ready))
        for field in ("revision", "pixels", "option", "question", "removed"):
            altered = visual_payload()
            row = altered["questions"][0]
            if field == "revision":
                row[3]["visual"]["revision"] = "rev-2"
            elif field == "pixels":
                row[3]["visual"]["frames"] = [png_frame(None, 42)]
            elif field == "option":
                row[2].reverse()
            elif field == "question":
                row[1] += " Changed?"
            else:
                del row[3]["visual"]
            result = run(altered, *shown)
            self.assertNotEqual(result.returncode, 0, field)
            self.assertFalse(result.stdout, field)


class StdioClient:
    def __init__(self, script: Path, data_dir: Path):
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-B", str(script), f"--data-dir={data_dir}"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self._id = 0

    def notify(self, method: str, params: dict | None = None) -> None:
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def call(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        msg = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise AssertionError(f"EOF from server (stderr={self.proc.stderr.read()})")
        return json.loads(line)

    def close(self) -> str:
        if self.proc.stdin:
            self.proc.stdin.close()
        self.proc.wait(timeout=5)
        err = self.proc.stderr.read() if self.proc.stderr else ""
        if self.proc.stdout:
            self.proc.stdout.close()
        if self.proc.stderr:
            self.proc.stderr.close()
        return err


def remove_chrome_profile(profile):
    # A final Chrome write can race rmdir even after the launcher exits.
    for attempt in range(5):
        try:
            shutil.rmtree(profile)
            return
        except OSError as error:
            if error.errno != errno.ENOTEMPTY or attempt == 4:
                raise
            time.sleep(0.05 * (2 ** attempt))


class QuestionCardsMcpTests(unittest.TestCase):
    def test_stdio_protocol_assets_escaping_and_state_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            client = StdioClient(MCP_SCRIPT, Path(tmp) / "data")
            try:
                init = client.call("initialize", {"protocolVersion": "2025-11-25"})
                self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")
                self.assertIn("tools", init["result"]["capabilities"])
                self.assertIn("resources", init["result"]["capabilities"])

                # Notifications produce no response.
                client.notify("notifications/initialized")
                ping = client.call("ping")
                self.assertEqual(ping["result"], {})

                rlist = client.call("resources/list")["result"]["resources"]
                self.assertEqual(rlist[0]["uri"], "ui://question-cards/app.html")
                self.assertEqual(rlist[0]["mimeType"], "text/html;profile=mcp-app")
                self.assertIs(rlist[0]["_meta"]["com.google.antigravity/ui"]["scrollable"], False)

                rtpls = client.call("resources/templates/list")["result"]["resourceTemplates"]
                self.assertEqual(rtpls, [])

                item = client.call("resources/read", {"uri": "ui://question-cards/app.html"})["result"]["contents"][0]
                self.assertIs(item["_meta"]["com.google.antigravity/ui"]["scrollable"], False)
                html_doc = item["text"]
                self.assertIn("<!DOCTYPE html>", html_doc)
                self.assertIn("window.__qcHostBridge", html_doc)
                self.assertIn("const version='" + "0" * 64 + "';", html_doc)
                self.assertIn('const binding="";', html_doc)
                # Classic bridge script must precede cards.html script.
                bridge_pos = html_doc.index("window.__qcHostBridge")
                cards_pos = html_doc.index("const questions=[];")
                self.assertLess(bridge_pos, cards_pos)
                self.assertNotIn("type=\"module\"", html_doc)

                tools = client.call("tools/list")["result"]["tools"]
                by_name = {t["name"]: t for t in tools}
                self.assertEqual(
                    set(by_name),
                    {"present_question_cards", "open_question_cards_pane", "save_card_state", "load_card_state", "reset_card_state"},
                )
                self.assertEqual(
                    by_name["open_question_cards_pane"]["_meta"]["com.google.antigravity/ui"]["entrypoints"][0]["type"],
                    "aux_pane",
                )
                self.assertIs(
                    by_name["open_question_cards_pane"]["_meta"]["com.google.antigravity/ui"]["entrypoints"][0]["hideFloatingComposer"],
                    True,
                )
                for app_tool in ("save_card_state", "load_card_state", "reset_card_state"):
                    self.assertEqual(by_name[app_tool]["_meta"]["ui"]["visibility"], ["app"])
                self.assertIn("unlockToken", by_name["save_card_state"]["inputSchema"]["properties"])

                # Unknown method -> -32601
                err_resp = client.call("no/such-method")
                self.assertEqual(err_resp["error"]["code"], -32601)

                # Invalid payload returns isError without killing the server
                bad = client.call("tools/call", {"name": "present_question_cards", "arguments": {"questions": [["bad"]]}})["result"]
                self.assertIs(bad.get("isError"), True)

                # Standby brief when no rounds exist (must not carry demo: true)
                standby = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {}})["result"]["structuredContent"]
                self.assertEqual(standby["questions"], [])
                self.assertFalse(standby["brief"].get("demo", False))
                self.assertTrue(standby["brief"]["goal"])
                self.assertTrue(standby["brief"]["plan"])

                # XSS escaping on structuredContent, plain-text content, no dataDir, accurate inline text
                res = client.call("tools/call", {"name": "present_question_cards", "arguments": sample_payload(xss=True)})["result"]
                self.assertNotIn("isError", res)
                # The host gets the round and its questions in structuredContent.
                # The accompanying text identifies the round without repeating the decision.
                self.assertEqual(len(res["content"]), 1)
                self.assertEqual(res["content"][0]["type"], "text")
                notice = res["content"][0]["text"]
                self.assertIn("inline", notice)
                # Gemini rejects an empty post-tool reply. Keep the reminder to
                # give a brief pointer to the card, allowing equivalent wording.
                self.assertNotIn("empty text", notice.lower())
                self.assertRegex(notice.lower(), r"\b(?:short|brief(?:ly)?|concise(?:ly)?)\b[^.!?]*\b(?:card|round|above)\b")
                self.assertIn(res["structuredContent"]["roundId"], notice)
                self.assertNotIn("Which mode?", notice)
                self.assertNotIn("Choose side pane for dense rounds.", notice)
                sc = res["structuredContent"]
                rid = sc["roundId"]
                self.assertRegex(rid, r"^qc-[0-9a-f]{12}$")
                self.assertNotIn("dataDir", sc)
                self.assertIn("&lt;script&gt;", sc["questions"][0][1])
                self.assertNotIn("<script>", sc["questions"][0][1])
                self.assertIn("&lt;script&gt;", sc["brief"]["goal"])

                # P1-2: open_question_cards_pane({}) returns standby even when unlocked rounds exist (no cross-chat scan)
                empty_pane = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {}})["result"]["structuredContent"]
                self.assertEqual(empty_pane["roundId"], "qc-standby")

                # P1-2: side-pane creation returns side-pane text (never 'inline')
                pane_created = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": sample_payload()})["result"]
                self.assertNotIn("isError", pane_created)
                self.assertIn("in the side pane", pane_created["content"][0]["text"])
                self.assertNotIn("inline", pane_created["content"][0]["text"])
                pane_rid = pane_created["structuredContent"]["roundId"]

                # P1-2: explicit roundId reopen works for unlocked round and qc-standby; fails closed on invalid/missing/mixed
                reopened_unlocked = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": rid}})["result"]
                self.assertNotIn("isError", reopened_unlocked)
                self.assertEqual(reopened_unlocked["structuredContent"]["roundId"], rid)
                self.assertIn("Reopened", reopened_unlocked["content"][0]["text"])
                reopened_standby = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": "qc-standby"}})["result"]
                self.assertEqual(reopened_standby["structuredContent"]["roundId"], "qc-standby")
                self.assertIs(client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": "qc-missing00000"}})["result"].get("isError"), True)
                self.assertIs(client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": rid, "showComparison": True}})["result"].get("isError"), True)

                # P1-2: immutable create rejects existing roundId, reserved qc-standby, and dangling symlinks
                dup_inline = client.call("tools/call", {"name": "present_question_cards", "arguments": {**sample_payload(), "roundId": rid}})["result"]
                self.assertIs(dup_inline.get("isError"), True)
                dup_pane = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {**sample_payload(), "roundId": pane_rid}})["result"]
                self.assertIs(dup_pane.get("isError"), True)
                res_standby = client.call("tools/call", {"name": "present_question_cards", "arguments": {**sample_payload(), "roundId": "qc-standby"}})["result"]
                self.assertIs(res_standby.get("isError"), True)
                dangling_path = Path(tmp) / "data" / "question-cards" / "rounds" / "qc-dangling0001.json"
                dangling_path.symlink_to(Path(tmp) / "nonexistent-target.json")
                self.assertIs(client.call("tools/call", {"name": "present_question_cards", "arguments": {**sample_payload(), "roundId": "qc-dangling0001"}})["result"].get("isError"), True)
                self.assertIs(client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": "qc-dangling0001"}})["result"].get("isError"), True)
                dangling_path.unlink()

                # State version mismatch rejected
                bad_ver = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {"roundId": rid, "state": {"privateContent": {"round": rid, "version": "0" * 64, "revision": 1}}},
                })["result"]
                self.assertIs(bad_ver.get("isError"), True)

                # Path traversal rejected
                trav = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": "../x", "state": {}}})["result"]
                self.assertIs(trav.get("isError"), True)

                # Unknown roundId rejected
                unk = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": "qc-deadbeef0000", "state": {}}})["result"]
                self.assertIs(unk.get("isError"), True)

                # Unescaped draft round-trip
                tricky = '<script> & "quotes"'
                saved = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {
                            "privateContent": {
                                "round": rid,
                                "version": sc["version"],
                                "revision": 2,
                                "locked": False,
                                "answers": [0],
                                "picked": [False],
                                "custom": [""],
                                "view": {"preview": [-1], "drafts": [tricky], "skipped": [False], "docsOpen": False, "writing": True},
                            }
                        },
                    },
                })["result"]["structuredContent"]
                self.assertIs(saved["ok"], True)

                loaded = client.call("tools/call", {"name": "load_card_state", "arguments": {"roundId": rid}})["result"]["structuredContent"]
                self.assertIs(loaded["found"], True)
                self.assertEqual(loaded["state"]["privateContent"]["view"]["drafts"][0], tricky)

                # Stale revision rejected
                stale_rev = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 1, "locked": False}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(stale_rev["ok"], False)
                self.assertIs(stale_rev["stale"], True)

                # Lock round and verify unlocked overwrite is rejected & aux_pane {} does not reopen it
                client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 3, "locked": True}},
                    },
                })
                stale_unlock = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 4, "locked": False}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(stale_unlock["ok"], False)
                self.assertIs(stale_unlock["stale"], True)

                # Wrong unlockFromRevision or non-advancing revision still rejected
                bad_unlock_rev = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": 2,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 4, "locked": False}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(bad_unlock_rev["ok"], False)
                self.assertIs(bad_unlock_rev["stale"], True)

                non_adv_unlock = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": 3,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 3, "locked": False}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(non_adv_unlock["ok"], False)
                self.assertIs(non_adv_unlock["stale"], True)

                # Invalid unlockFromRevision type (bool or negative) returns isError
                bad_unlock_type = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": True,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 4, "locked": False}},
                    },
                })["result"]
                self.assertIs(bad_unlock_type.get("isError"), True)

                # Matching unlockFromRevision with advancing revision unlocks and allows subsequent edits
                unlocked_ok = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": 3,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 4, "locked": False, "answers": [0]}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(unlocked_ok["ok"], True)

                after_unlock_edit = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 5, "locked": False, "answers": [1]}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(after_unlock_edit["ok"], True)
                reloaded_unlocked = client.call("tools/call", {"name": "load_card_state", "arguments": {"roundId": rid}})["result"]["structuredContent"]
                self.assertIs(reloaded_unlocked["state"]["privateContent"]["locked"], False)
                self.assertEqual(reloaded_unlocked["state"]["privateContent"]["answers"], [1])

                # Re-lock at revision 6 with lockToken; verify wrong/missing unlockToken is rejected and matching token unlocks cleanly
                tok = "attempt-tok-6"
                locked6 = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 6, "locked": True, "lockToken": tok}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(locked6["ok"], True)

                # Wrong or omitted unlockToken must be rejected even at matching unlockFromRevision
                wrong_tok = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": 6,
                        "unlockToken": "other-tab-tok",
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 7, "locked": False}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(wrong_tok["ok"], False)
                self.assertIs(wrong_tok["stale"], True)

                missing_tok = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": 6,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 7, "locked": False}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(missing_tok["ok"], False)
                self.assertIs(missing_tok["stale"], True)

                # B1 regression: second locked write at a higher revision must be rejected as stale (no lock steal / double send)
                lock_steal = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 11, "locked": True, "lockToken": "tab-a-steal", "answers": [1]}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(lock_steal["ok"], False)
                self.assertIs(lock_steal["stale"], True)
                self.assertEqual(lock_steal["state"]["privateContent"]["lockToken"], tok)

                # Matching unlockToken unlocks and strips lockToken
                good_tok = client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "unlockFromRevision": 6,
                        "unlockToken": tok,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 7, "locked": False, "lockToken": tok}},
                    },
                })["result"]["structuredContent"]
                self.assertIs(good_tok["ok"], True)
                after_tok_unlock = client.call("tools/call", {"name": "load_card_state", "arguments": {"roundId": rid}})["result"]["structuredContent"]
                self.assertNotIn("lockToken", after_tok_unlock["state"]["privateContent"])

                # Re-lock at revision 8 so explicit reopen of a locked round and standby checks work
                client.call("tools/call", {
                    "name": "save_card_state",
                    "arguments": {
                        "roundId": rid,
                        "state": {"privateContent": {"round": rid, "version": sc["version"], "revision": 8, "locked": True}},
                    },
                })
                reopened_locked = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": rid}})["result"]
                self.assertNotIn("isError", reopened_locked)
                self.assertEqual(reopened_locked["structuredContent"]["roundId"], rid)

                # A 0-question proposal-only round can be reopened explicitly and empty {} still returns standby
                proposal = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"brief": {"goal": "Memo", "plan": "FYI only"}, "questions": []},
                })["result"]["structuredContent"]
                self.assertEqual(proposal["questions"], [])
                reopened_prop = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": proposal["roundId"]}})["result"]
                self.assertNotIn("isError", reopened_prop)
                self.assertEqual(reopened_prop["structuredContent"]["questions"], [])

                reopened = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {}})["result"]["structuredContent"]
                self.assertEqual(reopened["roundId"], "qc-standby")

                # Review return mints fresh roundId with escaped findings & afterReview on an unlocked round
                rev_origin = client.call("tools/call", {"name": "present_question_cards", "arguments": sample_payload()})["result"]["structuredContent"]
                rev_orig_id = rev_origin["roundId"]
                rev_orig_ver = rev_origin["version"]
                rev_res = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": {
                            "round": rev_orig_id,
                            "version": rev_orig_ver,
                            "index": 0,
                            "answers": [0],
                            "picked": [True],
                            "scope": "answer",
                            "mode": "forked",
                            "custom": [tricky],
                        },
                        "findings": ["Risk <b>one</b>", "Use pane", "Worth checking"],
                        "afterReview": 1,
                    },
                })["result"]
                self.assertNotIn("isError", rev_res)
                rev_sc = rev_res["structuredContent"]
                self.assertNotEqual(rev_sc["roundId"], rev_orig_id)
                self.assertEqual(rev_sc["review"]["afterReview"], 1)
                self.assertEqual(rev_sc["review"]["findings"][0], "Risk &lt;b&gt;one&lt;/b&gt;")
                self.assertEqual(rev_sc["review"]["custom"][0], "&lt;script&gt; &amp; &quot;quotes&quot;")

                # Non-bool "docs" in review return yields isError (L2)
                bad_docs = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": {
                            "round": rev_orig_id,
                            "version": rev_orig_ver,
                            "index": 0,
                            "answers": [0],
                            "picked": [True],
                            "scope": "answer",
                            "mode": "forked",
                            "docs": "yes",
                        },
                        "findings": ["Risk", "Alt", "Assess"],
                    },
                })["result"]
                self.assertIs(bad_docs.get("isError"), True)

                # Non-dict arguments to state tools return isError, not -32603 (L2)
                for app_tool in ("save_card_state", "load_card_state", "reset_card_state"):
                    for bad_args in (["not-a-dict"], "not-a-dict"):
                        resp = client.call("tools/call", {"name": app_tool, "arguments": bad_args})
                        self.assertIn("result", resp, f"{app_tool} {bad_args!r} must not return JSON-RPC error")
                        self.assertIs(resp["result"].get("isError"), True)

                # Non-dict state.privateContent returns isError on both existing-state and fresh rounds (Carbon Low-1)
                fresh_sc = client.call("tools/call", {"name": "present_question_cards", "arguments": sample_payload()})["result"]["structuredContent"]
                for target_rid, target_ver, locked_flag in ((rid, sc["version"], True), (fresh_sc["roundId"], fresh_sc["version"], False)):
                    for bad_pc in ([], "bad"):
                        resp = client.call("tools/call", {
                            "name": "save_card_state",
                            "arguments": {"roundId": target_rid, "state": {"privateContent": bad_pc}},
                        })
                        self.assertIn("result", resp, f"privateContent {bad_pc!r} must not return JSON-RPC error")
                        self.assertIs(resp["result"].get("isError"), True)
                    # Verify the round was not bricked: unlocked round accepts valid save, locked round rejects lock overwrite as stale.
                    ok_save = client.call("tools/call", {
                        "name": "save_card_state",
                        "arguments": {"roundId": target_rid, "state": {"privateContent": {"round": target_rid, "version": target_ver, "revision": 9, "locked": locked_flag}}},
                    })["result"]
                    self.assertNotIn("isError", ok_save)
                    if locked_flag:
                        self.assertIs(ok_save["structuredContent"]["ok"], False)
                        self.assertIs(ok_save["structuredContent"]["stale"], True)
                    else:
                        self.assertIs(ok_save["structuredContent"]["ok"], True)

                # Partial or mixed review-return arguments must fail closed instead of dropping fields
                partial_req = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": {
                            "round": rid, "version": sc["version"], "index": 0,
                            "answers": [0], "picked": [True], "scope": "answer", "mode": "forked",
                        }
                    },
                })["result"]
                self.assertIs(partial_req.get("isError"), True)
                self.assertIn("Expected objection, alternative and assessment", partial_req["content"][0]["text"])
                partial_findings = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {**sample_payload(), "findings": ["Obj", "Alt", "Assess"]},
                })["result"]
                self.assertIs(partial_findings.get("isError"), True)
                # Review return accepts fresh caller roundId; rejects brief/questions, standby, duplicate, or same roundId.
                mixed_review = client.call("tools/call", {
                    "name": "open_question_cards_pane",
                    "arguments": {
                        "roundId": "qc-extra0000001",
                        "request": {
                            "round": rid, "version": sc["version"], "index": 0,
                            "answers": [0], "picked": [True], "scope": "answer", "mode": "forked",
                        },
                        "findings": ["Obj", "Alt", "Assess"],
                    },
                })["result"]
                self.assertIs(mixed_review.get("isError"), True)
                self.assertIn("already submitted (locked)", mixed_review["content"][0]["text"])
                mix_brief = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "brief": sample_payload()["brief"],
                        "request": {
                            "round": rid, "version": sc["version"], "index": 0,
                            "answers": [0], "picked": [True], "scope": "answer", "mode": "forked",
                        },
                        "findings": ["Obj", "Alt", "Assess"],
                    },
                })["result"]
                self.assertIs(mix_brief.get("isError"), True)
                same_rid = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "roundId": rid,
                        "request": {
                            "round": rid, "version": sc["version"], "index": 0,
                            "answers": [0], "picked": [True], "scope": "answer", "mode": "forked",
                        },
                        "findings": ["Obj", "Alt", "Assess"],
                    },
                })["result"]
                self.assertIs(same_rid.get("isError"), True)
                standby_rid = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "roundId": "qc-standby",
                        "request": {
                            "round": rid, "version": sc["version"], "index": 0,
                            "answers": [0], "picked": [True], "scope": "answer", "mode": "forked",
                        },
                        "findings": ["Obj", "Alt", "Assess"],
                    },
                })["result"]
                self.assertIs(standby_rid.get("isError"), True)

                # Reset removes state cleanly while keeping lockfile intact
                rst = client.call("tools/call", {"name": "reset_card_state", "arguments": {"roundId": rid}})["result"]["structuredContent"]
                self.assertIs(rst["ok"], True)
                self.assertTrue((Path(tmp) / "data" / "question-cards" / "state" / f"{rid}.lock").is_file())
                after = client.call("tools/call", {"name": "load_card_state", "arguments": {"roundId": rid}})["result"]["structuredContent"]
                self.assertIs(after["found"], False)
            finally:
                stderr = client.close()
            self.assertEqual(stderr, "")

    def test_packaged_runtime_and_codex_render_review_compatibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            built_root = Path(tmp) / "built"
            subprocess.run([sys.executable, "-B", str(BUILD_PACKAGES_PY), str(built_root)], check=True, stdout=subprocess.DEVNULL)
            sc_pkg = built_root / "plugins" / "skill-craft"
            mcp_cfg = json.loads((sc_pkg / "mcp_config.json").read_text(encoding="utf-8"))
            host_mcp = json.loads((ROOT / "skills" / "question-cards" / "host-mcp.json").read_text(encoding="utf-8"))
            expected_cards = {k: v for k, v in host_mcp["mcpServers"]["cards"].items() if k != "hosts"}
            self.assertEqual(mcp_cfg["mcpServers"]["cards"], expected_cards)
            self.assertFalse((built_root / "plugins" / "shiploop" / "mcp_config.json").exists())
            self.assertFalse((built_root / "plugins" / "question-cards-ui").exists())

            mcp_bin = sc_pkg / "skills" / "question-cards" / "scripts" / "question_cards_mcp.py"
            self.assertTrue(os.access(mcp_bin, os.X_OK))
            self.assertTrue((sc_pkg / "skills" / "question-cards" / "hosts.md").is_file())

            client = StdioClient(mcp_bin, Path(tmp) / "data")
            try:
                resp = client.call("tools/call", {"name": "present_question_cards", "arguments": sample_payload()})["result"]
                self.assertNotIn("isError", resp)
                rid = resp["structuredContent"]["roundId"]
                self.assertTrue((Path(tmp) / "data" / "question-cards" / "rounds" / f"{rid}.json").is_file())
            finally:
                self.assertEqual(client.close(), "")

            # Verify Codex render.py + review.py SHA-256 contract remains intact.
            frag = Path(tmp) / "codex-round.html"
            res = subprocess.run(
                [sys.executable, "-B", str(RENDER_PY), "--skill", "skill-craft:question-cards", str(frag)],
                input=json.dumps(sample_payload()),
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("visualize", res.stdout)
            text = frag.read_text(encoding="utf-8")
            rid = re.search(r'<div id="(qc-[0-9a-f]{12})">', text)[1]
            ver = re.search(r"^const version='([a-f0-9]{64})';$", text, re.M)[1]
            req = {"round": rid, "version": ver, "index": 0, "answers": [0], "picked": [True], "scope": "answer", "mode": "forked"}
            rev = subprocess.run([sys.executable, "-B", str(REVIEW_PY), str(frag)], input=json.dumps(req), text=True, capture_output=True, check=True)
            self.assertEqual(json.loads(rev.stdout)[0]["selection"], "Inline")

            # Verify vendored bridge matches its meta sha256 and collapses whitespace cleanly.
            bridge = ROOT / "skills" / "question-cards" / "assets" / "question-cards-ext-apps-bridge.min.js"
            meta = json.loads((ROOT / "skills" / "question-cards" / "assets" / "question-cards-ext-apps-bridge.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(hashlib.sha256(bridge.read_bytes()).hexdigest(), meta["sha256"])
            bridge_text = bridge.read_text(encoding="utf-8")
            self.assertIn(r'replace(/\s+/g," ")', bridge_text)
            self.assertNotIn('replace(/s+/g," ")', bridge_text)

            # Neon Low-3: empty --data-dir= falls back to $HOME plugin_data instead of CWD.
            fake_home = Path(tmp) / "fake_home"
            fake_cwd = Path(tmp) / "fake_cwd"
            fake_home.mkdir()
            fake_cwd.mkdir()
            proc = subprocess.Popen(
                [sys.executable, "-I", "-B", str(MCP_SCRIPT), "--data-dir="],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                cwd=str(fake_cwd),
                env={**os.environ, "HOME": str(fake_home)},
            )
            try:
                assert proc.stdin is not None and proc.stdout is not None
                proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "present_question_cards", "arguments": sample_payload()}}) + "\n")
                proc.stdin.flush()
                out = json.loads(proc.stdout.readline())
                self.assertNotIn("isError", out["result"])
                self.assertFalse((fake_cwd / "question-cards").exists())
                fallback_rounds = fake_home / ".gemini" / "antigravity" / "plugin_data" / "skill-craft" / "question-cards" / "rounds"
                self.assertTrue(any(fallback_rounds.glob("*.json")))
            finally:
                if proc.stdin:
                    proc.stdin.close()
                proc.wait(timeout=5)
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()

    def test_phase3_review_provenance_lineage_and_origin_modified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            client = StdioClient(MCP_SCRIPT, data_dir)
            try:
                base = sample_payload()
                base["showComparison"] = True
                created = client.call("tools/call", {"name": "present_question_cards", "arguments": base})["result"]["structuredContent"]
                orig_id = created["roundId"]
                orig_ver = created["version"]

                # Save non-decision bump (pendingReview) at revision 2 over snapshot revision 1 -> originModified must NOT trigger.
                state_v2 = {
                    "privateContent": {
                        "round": orig_id,
                        "version": orig_ver,
                        "revision": 2,
                        "answers": [0],
                        "picked": [True],
                        "custom": [""],
                        "q": 0,
                        "returnTo": 0,
                        "done": False,
                        "editing": False,
                        "mode": "forked",
                        "pendingReview": {
                            "status": "started",
                            "mode": "forked",
                            "scope": "answer",
                            "index": 0,
                            "snapshotRevision": 1,
                        },
                        "view": {"preview": [0], "drafts": [""], "skipped": [False], "docsOpen": False, "writing": False},
                    }
                }
                s2 = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": orig_id, "state": state_v2}})["result"]
                self.assertIs(s2["structuredContent"]["ok"], True)

                req_base = {
                    "round": orig_id,
                    "version": orig_ver,
                    "index": 0,
                    "answers": [0],
                    "picked": [True],
                    "custom": [""],
                    "scope": "answer",
                    "mode": "forked",
                    "view": {"preview": [0], "drafts": [""], "skipped": [False], "docsOpen": False, "writing": False},
                    "resume": {
                        "revision": 1, "editing": False, "returnTo": 0, "returnDone": False,
                        "returnDeep": False, "expanded": False, "separate": False, "compare": False, "done": False,
                    },
                }
                rev1 = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "roundId": "qc-rev000000001",
                        "request": req_base,
                        "findings": ["Obj 1", "Alt 1", "Assess 1"],
                        "actualRoute": "same-chat",
                        "reviewerRef": "conv:abc_123-xyz",
                        "comparisons": [[1, "Updated counterargument."]],
                    },
                })["result"]
                self.assertNotIn("isError", rev1)
                sc1 = rev1["structuredContent"]
                self.assertEqual(sc1["roundId"], "qc-rev000000001")
                self.assertIs(sc1["showComparison"], True)
                self.assertEqual(sc1["comparisons"], [[1, "Updated counterargument."]])
                self.assertEqual(sc1["review"]["originRoundId"], orig_id)
                self.assertEqual(sc1["review"]["originVersion"], orig_ver)
                self.assertEqual(sc1["review"]["actualRoute"], "same-chat")
                self.assertEqual(sc1["review"]["reviewerRef"], "conv:abc_123-xyz")
                self.assertNotIn("docs", sc1["review"])
                self.assertNotIn("originModified", sc1["review"])

                # Duplicate caller roundId must fail closed.
                dup = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"roundId": "qc-rev000000001", "request": req_base, "findings": ["O", "A", "S"]},
                })["result"]
                self.assertIs(dup.get("isError"), True)

                # Invalid actualRoute, reviewerRef, deep, showComparison must fail closed.
                for bad_extra in (
                    {"actualRoute": "bogus"},
                    {"reviewerRef": "<script>alert(1)</script>"},
                    {"showComparison": "yes"},
                ):
                    bad = client.call("tools/call", {
                        "name": "present_question_cards",
                        "arguments": {"request": req_base, "findings": ["O", "A", "S"], **bad_extra},
                    })["result"]
                    self.assertIs(bad.get("isError"), True, bad_extra)
                bad_deep = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"request": {**req_base, "deep": "true"}, "findings": ["O", "A", "S"]},
                })["result"]
                self.assertIs(bad_deep.get("isError"), True)

                # Semantic decision edit on orig -> originModified: True + originStateRevision: 3.
                state_v3 = {
                    "privateContent": {
                        **state_v2["privateContent"],
                        "revision": 3,
                        "answers": [1],
                    }
                }
                client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": orig_id, "state": state_v3}})
                rev2 = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "roundId": "qc-rev000000002",
                        "request": req_base,
                        "findings": ["Obj 2", "Alt 2", "Assess 2"],
                        "actualRoute": "subagent",
                    },
                })["result"]
                self.assertNotIn("isError", rev2)
                self.assertIs(rev2["structuredContent"]["review"]["originModified"], True)
                self.assertEqual(rev2["structuredContent"]["review"]["originStateRevision"], 3)

                # F6: Type confusion ([True] vs [0]) or malformed answers shape triggers originModified: True.
                state_v4 = {
                    "privateContent": {
                        **state_v2["privateContent"],
                        "revision": 4,
                        "answers": [False],
                    }
                }
                client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": orig_id, "state": state_v4}})
                rev3 = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "roundId": "qc-rev000000003",
                        "request": req_base,
                        "findings": ["Obj 3", "Alt 3", "Assess 3"],
                    },
                })["result"]
                self.assertNotIn("isError", rev3)
                self.assertIs(rev3["structuredContent"]["review"]["originModified"], True)

                # Corrupt JSON, non-dict privateContent, and symlink origin state fail closed as isError (never -32603).
                state_file = data_dir / "question-cards" / "state" / f"{orig_id}.json"
                state_file.write_text("{corrupt", encoding="utf-8")
                corrupt_res = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"request": req_base, "findings": ["O", "A", "S"]},
                })
                self.assertIn("result", corrupt_res)
                self.assertIs(corrupt_res["result"].get("isError"), True)

                state_file.write_text(json.dumps({"privateContent": []}), encoding="utf-8")
                nondict_res = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"request": req_base, "findings": ["O", "A", "S"]},
                })
                self.assertIn("result", nondict_res)
                self.assertIs(nondict_res["result"].get("isError"), True)

                decoy = Path(tmp) / "decoy.json"
                decoy.write_text("{}", encoding="utf-8")
                state_file.unlink()
                state_file.symlink_to(decoy)
                sym_res = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"request": req_base, "findings": ["O", "A", "S"]},
                })
                self.assertIn("result", sym_res)
                self.assertIs(sym_res["result"].get("isError"), True)
            finally:
                stderr = client.close()
            self.assertEqual(stderr, "")

    def test_real_browser_chrome_e2e(self) -> None:
        """Real-browser headless Chrome CDP E2E for layout, contrast, keyboard focus, and Antigravity bridge flows."""
        require_e2e = os.environ.get("REQUIRE_BROWSER_E2E") == "1"

        chrome_candidates = [
            os.environ.get("CHROME_EXECUTABLE_PATH"),
            os.environ.get("BROWSER_EXECUTABLE_PATH"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
        ]
        chrome_bin = next((c for c in chrome_candidates if c and Path(c).is_file() and os.access(c, os.X_OK)), None)
        if not chrome_bin:
            if require_e2e:
                self.fail("REQUIRE_BROWSER_E2E=1 set, but no Chrome/Chromium executable was found")
            self.skipTest("Chrome/Chromium executable not installed")

        node_bin = shutil.which("node")
        if not node_bin:
            if require_e2e:
                self.fail("REQUIRE_BROWSER_E2E=1 set, but node executable was not found")
            self.skipTest("node executable not installed")

        ws_probe = subprocess.run(
            [node_bin, "-e", "process.exit(typeof WebSocket === 'function' ? 0 : 1)"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if ws_probe.returncode != 0:
            if require_e2e:
                self.fail("REQUIRE_BROWSER_E2E=1 set, but Node runtime lacks built-in WebSocket")
            self.skipTest("Node runtime lacks built-in WebSocket")

        spec = importlib.util.spec_from_file_location("qc_mcp_mod", str(MCP_SCRIPT))
        assert spec is not None and spec.loader is not None
        qc_mcp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(qc_mcp)
        cards_html = (ROOT / "skills" / "question-cards" / "assets" / "cards.html").read_text(encoding="utf-8")

        codex_payload = {
            "brief": {
                "mode": "grill-with-docs",
                "goal": "Align visual hierarchy and keyboard focus across Question Cards",
                "plan": "Surface assumptions and evidence above the action dock while preserving keyboard focus across rerenders.",
                "term": "Focus preservation",
                "definition": "Restoring semantic focus and draft caret across full card rerenders.",
            },
            "questions": [
                [
                    "Rollout",
                    "How should we roll out the card layout update?",
                    [
                        [
                            "Ship together with focus preservation",
                            "Users get the clearer layout and stable keyboard focus in one release.",
                            "Single cohesive release with real-browser E2E.",
                            "Slightly larger diff to review.",
                            "Both improvements land together in v0.7.1.",
                            "Real-browser tests catch both layout and focus regressions.",
                            "A host issue blocks focus testing.",
                        ],
                        [
                            "Ship layout alone first",
                            "Smaller first patch, defer focus preservation to a second release.",
                            "Narrower initial diff.",
                            "Leaves keyboard focus drops unfixed for another cycle.",
                            "Requires two releases and two review passes.",
                            "Splitting adds release overhead without reducing risk.",
                            "Focus preservation needs a major refactor.",
                        ],
                    ],
                    {
                        "handling": "ask",
                        "basis": "Bundling both changes into one real-browser-tested release eliminates duplicate review cycles.",
                        "weights": [85, 15],
                        "source": "Phase 5 blind UI comparison",
                        "destination": "skills/question-cards/assets/cards.html",
                        "comparison": {
                            "strength": "Clear",
                            "priority": "Fastest path to accessible, scannable cards",
                            "confidence": "High",
                            "evidence": "Blind judge picked Draft A at both 720px and 360px.",
                            "options": [
                                ["Strong", "you want layout and keyboard focus verified together"],
                                ["Moderate", "you prefer two separate releases"],
                            ],
                        },
                    },
                ],
                [
                    "Verification",
                    "How strict should the browser E2E gate be?",
                    [
                        [
                            "Run headless Chrome E2E on every PR",
                            "Catches overflow, contrast, and focus regressions automatically.",
                            "Real browser coverage with zero external dependencies.",
                            "Adds ~3 seconds to the MCP test suite.",
                            "Every change runs against real Chrome layout and DOM focus.",
                            "Mock DOM tests missed real focus drops and CSS width bugs.",
                            "CI runners drop headless Chrome.",
                        ],
                        [
                            "Manual browser checks only",
                            "Keep automated tests strictly on Node vm mocks.",
                            "Zero browser launch time.",
                            "Layout and focus regressions can ship undetected.",
                            "Relies on manual visual inspection before each release.",
                            "Fast locally but weak regression protection.",
                            "Browser startup exceeds CI limits.",
                        ],
                    ],
                    {
                        "handling": "ask",
                        "basis": "A single shared headless Chrome process keeps E2E under a few seconds.",
                        "weights": [100, 0],
                        "comparison": {
                            "strength": "Clear",
                            "priority": "Catch real layout and focus regressions",
                            "confidence": "High",
                            "evidence": "Zero-dependency CDP reuse keeps runtime low.",
                            "options": [
                                ["Strong", "you want deterministic automated regression coverage"],
                                ["Conditional", "headless Chrome is unavailable in your environment"],
                            ],
                        },
                    },
                ],
                [
                    "Telemetry",
                    "Should Question Cards keep zero telemetry?",
                    [
                        [
                            "Zero telemetry (local only)",
                            "No external beacons or analytics.",
                            "Privacy-preserving by default.",
                            "No aggregate usage metrics.",
                            "All card state stays on the user's machine.",
                            "Matches repository security rules.",
                            "Explicit opt-in telemetry is ever requested.",
                        ],
                        [
                            "Opt-in anonymous metrics",
                            "Collect opt-in interaction counts.",
                            "Shows which controls users click.",
                            "Adds network and privacy surface.",
                            "Requires consent and endpoint management.",
                            "Unnecessary for a local skill.",
                            "Product requires hosted analytics.",
                        ],
                    ],
                    {
                        "handling": "disclose",
                        "basis": "Assumed local-only state with zero outbound calls.",
                        "weights": [90, 10],
                        "comparison": {
                            "strength": "Clear",
                            "priority": "Keep state local and private",
                            "confidence": "High",
                            "evidence": "Repository policy forbids outbound telemetry.",
                            "options": [
                                ["Strong", "all interaction data stays local"],
                                ["Conditional", "explicit opt-in metrics are requested"],
                            ],
                        },
                    },
                ],
                [
                    "Storage format",
                    "Keep JSON round storage format?",
                    [
                        [
                            "JSON files in plugin data",
                            "Human-readable and zero-dependency.",
                            "Works with Python standard library.",
                            "No SQL query layer.",
                            "Existing saved rounds stay compatible.",
                            "Simplest durable storage.",
                            "Rounds exceed megabytes.",
                        ],
                        [
                            "SQLite database",
                            "Single database file for all rounds.",
                            "Indexed lookups.",
                            "Migration overhead for existing files.",
                            "Requires schema migration code.",
                            "Overkill for small per-round JSON blobs.",
                            "Thousands of concurrent rounds.",
                        ],
                    ],
                    {
                        "handling": "decide",
                        "basis": "Preserves existing round and state file compatibility.",
                        "weights": [95, 5],
                        "comparison": {
                            "strength": "Clear",
                            "priority": "Preserve zero-dependency compatibility",
                            "confidence": "High",
                            "evidence": "Existing rounds use atomic JSON files.",
                            "options": [
                                ["Strong", "existing saved rounds must stay readable"],
                                ["Conditional", "thousands of concurrent rounds need indexing"],
                            ],
                        },
                    },
                ],
            ],
            "comparisons": [
                [1, "Splitting into two patches makes each individual diff slightly smaller."],
                [1, "Skipping Chrome shaves a few seconds off local runs."],
                [1, "Opt-in metrics would expose UI drop-off rates."],
                [1, "SQLite supports richer cross-round queries."],
            ],
        }

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            frag_path = tmp_path / "codex-frag.html"
            subprocess.run(
                [sys.executable, "-B", str(RENDER_PY), "--skill", "skill-craft:question-cards", str(frag_path)],
                input=json.dumps(codex_payload),
                text=True,
                capture_output=True,
                check=True,
            )
            codex_frag = frag_path.read_text(encoding="utf-8")
            codex_rid = re.search(r'<div id="(qc-[0-9a-f]{12})">', codex_frag)[1]
            codex_ver = re.search(r"^const version='([a-f0-9]{64})';$", codex_frag, re.M)[1]

            codex_html_path = tmp_path / "codex-page.html"
            codex_html_path.write_text(
                "<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
                "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
                "<style>:root{color-scheme:light dark}html,body{margin:0;padding:8px;background:light-dark(#fff,#141717)}</style>"
                "<script>"
                "window.__sent=[];window.__savedStates=[];"
                "window.openai={"
                "sendFollowUpMessage:async(m)=>{window.__sent.push(m);return true;},"
                "setWidgetState:async(s)=>{window.__savedStates.push(s);return true;}"
                "};"
                "</script></head><body>"
                "<input id=\"ext\" aria-label=\"External composer\" value=\"keep focus\">"
                + codex_frag
                + "</body></html>\n",
                encoding="utf-8",
            )

            mock_bridge_js = r"""
(() => {
  const listeners = { round: [], error: [] };
  window.__bridge = {
    sent: [],
    saved: [],
    attached: [],
    nextSaveResult: null,
    nextSendResult: null,
    loadResult: { found: false },
    emitRound(p) { listeners.round.forEach(fn => fn(p)); },
    emitError(m) { listeners.error.forEach(fn => fn(m)); },
  };
  window.__qcHostBridge = {
    canSend: () => true,
    canContext: () => true,
    onRound: fn => { listeners.round.push(fn); },
    onError: fn => { listeners.error.push(fn); },
    loadState: async () => window.__bridge.loadResult,
    saveState: async (rid, st, opts) => {
      window.__bridge.saved.push({ rid, st, opts });
      if (window.__bridge.nextSaveResult) {
        const res = window.__bridge.nextSaveResult;
        window.__bridge.nextSaveResult = null;
        return typeof res === 'function' ? res(rid, st, opts) : res;
      }
      return { ok: true };
    },
    sendMessage: async (msg) => {
      window.__bridge.sent.push(msg);
      if (window.__bridge.nextSendResult !== null) {
        const res = window.__bridge.nextSendResult;
        window.__bridge.nextSendResult = null;
        return typeof res === 'function' ? res(msg) : res;
      }
      return { ok: true };
    },
    attachContext: async (ctx) => { window.__bridge.attached.push(ctx); return { ok: true }; },
  };
})();
"""
            ag_html_path = tmp_path / "ag-app.html"
            ag_doc = qc_mcp._build_app_html(cards_html, mock_bridge_js)
            ag_doc = ag_doc.replace(
                "<body>\n",
                '<body>\n<input id="ext" aria-label="External composer" value="keep focus">\n',
                1,
            )
            ag_html_path.write_text(ag_doc, encoding="utf-8")

            runner_path = tmp_path / "chrome_e2e.mjs"
            runner_path.write_text(
                r"""
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const cfg = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));

function fail(msg) {
  throw new Error(msg);
}
function assert(cond, msg) {
  if (!cond) fail("ASSERT FAILED: " + msg);
}

async function waitForWs(proc) {
  return await new Promise((resolve, reject) => {
    let buf = "";
    const timer = setTimeout(() => reject(new Error("Chrome CDP startup timeout: " + buf)), 15000);
    proc.stderr.on("data", chunk => {
      buf += chunk.toString("utf8");
      const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) {
        clearTimeout(timer);
        resolve(m[1]);
      }
    });
    proc.on("exit", code => {
      clearTimeout(timer);
      reject(new Error(`Chrome exited ${code}: ${buf}`));
    });
  });
}

class CDP {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    this.errors = [];
    ws.addEventListener("message", ev => {
      const msg = JSON.parse(ev.data);
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(msg.error.message));
        else resolve(msg.result);
      } else if (msg.method === "Runtime.exceptionThrown") {
        const d = msg.params?.exceptionDetails;
        this.errors.push("Exception: " + (d?.exception?.description || d?.text || "unknown"));
      } else if (msg.method === "Runtime.consoleAPICalled" && msg.params?.type === "error") {
        const txt = (msg.params.args || []).map(a => a.value ?? a.description ?? "").join(" ");
        this.errors.push("ConsoleError: " + txt);
      }
    });
  }
  send(method, params = {}, sessionId = undefined) {
    const id = ++this.id;
    const payload = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error("CDP timeout on " + method));
        }
      }, 15000);
      this.pending.set(id, {
        resolve: v => { clearTimeout(timer); resolve(v); },
        reject: e => { clearTimeout(timer); reject(e); },
      });
      this.ws.send(JSON.stringify(payload));
    });
  }
}

async function openTab(cdp, url, width = 720, height = 900) {
  const { targetId } = await cdp.send("Target.createTarget", { url: "about:blank" });
  const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });
  await cdp.send("Page.enable", {}, sessionId);
  await cdp.send("Runtime.enable", {}, sessionId);
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width, height, deviceScaleFactor: 2, mobile: width <= 420
  }, sessionId);
  await cdp.send("Page.navigate", { url }, sessionId);
  await new Promise(r => setTimeout(r, 250));
  return { targetId, sessionId };
}

async function evalJson(cdp, sessionId, expr) {
  const res = await cdp.send("Runtime.evaluate", {
    expression: `Promise.resolve((${expr})()).then(v => JSON.stringify(v))`,
    awaitPromise: true,
    returnByValue: true,
    userGesture: true,
  }, sessionId);
  if (res.exceptionDetails) {
    throw new Error("Eval exception: " + (res.exceptionDetails.exception?.description || res.exceptionDetails.text));
  }
  return res.result?.value !== undefined ? JSON.parse(res.result.value) : null;
}

async function pressKey(cdp, sessionId, key, code, keyCode) {
  const params = { type: "keyDown", key, code, windowsVirtualKeyCode: keyCode, nativeVirtualKeyCode: keyCode };
  if (key === "Enter") params.text = "\r";
  await cdp.send("Input.dispatchKeyEvent", params, sessionId);
  await cdp.send("Input.dispatchKeyEvent", { type: "keyUp", key, code, windowsVirtualKeyCode: keyCode, nativeVirtualKeyCode: keyCode }, sessionId);
  await new Promise(r => setTimeout(r, 30));
}

const chromeArgs = [
  "--headless=new",
  "--disable-gpu",
  "--no-first-run",
  "--no-default-browser-check",
  "--disable-background-networking",
  "--disable-sync",
  "--disable-extensions",
  "--remote-debugging-port=0",
  `--user-data-dir=${cfg.profileDir}`,
];
if (process.platform === "linux") chromeArgs.push("--no-sandbox", "--disable-dev-shm-usage");
chromeArgs.push("about:blank");

const proc = spawn(cfg.chromeBin, chromeArgs, {
  detached: true,
  stdio: ["ignore", "ignore", "pipe"],
  env: {
    ...process.env,
    HOME: cfg.xdgHome,
    XDG_CONFIG_HOME: path.join(cfg.xdgHome, "config"),
    XDG_CACHE_HOME: path.join(cfg.xdgHome, "cache"),
    XDG_STATE_HOME: path.join(cfg.xdgHome, "state"),
  },
});

let chromeKilled = false;
function killChromeGroup() {
  if (chromeKilled) return;
  chromeKilled = true;
  try { process.kill(-proc.pid, "SIGKILL"); } catch { try { proc.kill("SIGKILL"); } catch {} }
}
for (const sig of ["SIGTERM", "SIGINT"]) {
  process.on(sig, () => {
    killChromeGroup();
    process.exit(128 + (sig === "SIGINT" ? 2 : 15));
  });
}
const deadlineTimer = setTimeout(() => {
  killChromeGroup();
  console.error("chrome_e2e.mjs internal deadline (95s) exceeded");
  process.exit(124);
}, 95000);
deadlineTimer.unref?.();

const exitPromise = new Promise(resolve => proc.once("exit", resolve));
let ws = null;
try {
  const wsUrl = await waitForWs(proc);
  ws = new WebSocket(wsUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve, { once: true });
    ws.addEventListener("error", reject, { once: true });
  });
  const cdp = new CDP(ws);

  // =========================================================================
  // 1. Codex Fragment: Responsive Layout, Hierarchy, Contrast & Coarse Pointer
  // =========================================================================
  const codexUrl = pathToFileURL(cfg.codexHtml).href;
  const tab1 = await openTab(cdp, codexUrl, 720, 1200);

  const codexRootSel = "#" + cfg.codexRid;
  for (const width of [720, 591, 360, 320]) {
    await cdp.send("Emulation.setDeviceMetricsOverride", {
      width, height: 1200, deviceScaleFactor: 2, mobile: width <= 420
    }, tab1.sessionId);
    await new Promise(r => setTimeout(r, 80));

    const m = await evalJson(cdp, tab1.sessionId, (() => {
      const root = document.getElementById("__CODEX_RID__");
      const scrollW = Math.ceil(Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
      const slips = [...root.querySelectorAll(".stack .slip")].map(el => {
        const r = el.getBoundingClientRect();
        const openSlip = el.querySelector(".openSlip");
        const osRect = openSlip.getBoundingClientRect();
        const small = el.querySelector(".slipInfo small");
        const smRect = small.getBoundingClientRect();
        return {
          top: r.top,
          width: r.width,
          openText: openSlip.textContent.trim(),
          openW: osRect.width,
          openH: osRect.height,
          openFont: parseFloat(getComputedStyle(openSlip).fontSize),
          smallText: small.textContent.trim(),
          smallH: smRect.height,
        };
      });
      const rectOf = sel => {
        const el = root.querySelector(sel);
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, width: r.width, height: r.height };
      };
      const drawers = [...root.querySelectorAll("details")];
      const drawerInfo = drawers.map(d => ({
        isMeta: d.classList.contains("metaDrawer"),
        open: d.open,
        text: d.textContent.trim(),
        hasRationale: /\b(Pro|Con|Outcome|Insight|Reconsider if)\b/.test(d.textContent),
        hasRecord: Boolean(d.querySelector(".record")),
      }));
      return {
        innerWidth: window.innerWidth,
        scrollW,
        analysisExpanded: root.querySelector(".analysisToggle").getAttribute("aria-expanded"),
        detailsCount: drawers.length,
        drawerInfo,
        barCount: root.querySelectorAll(".barTrack, .barFill").length,
        pointsTexts: [...root.querySelectorAll(".points")].map(el => el.textContent.trim()),
        evidence: rectOf(".evidence"),
        options: rectOf(".options"),
        against: rectOf(".against"),
        deck: rectOf(".deck"),
        commitDock: rectOf(".commitDock"),
        analysisToggle: rectOf(".analysisToggle"),
        analysis: rectOf(".analysis"),
        metaDrawer: rectOf("details.metaDrawer"),
        reviews: rectOf(".reviews"),
        slips,
      };
    }).toString().replaceAll("__CODEX_RID__", cfg.codexRid));

    assert(m.scrollW <= m.innerWidth, `Horizontal overflow at ${width}px: scrollW=${m.scrollW} innerWidth=${m.innerWidth}`);
    assert(m.analysisExpanded === "false" && !m.analysis, `Analysis should start collapsed at ${width}px`);
    assert(m.detailsCount === 1, `Expected 1 metadata-only <details> at ${width}px, got ${m.detailsCount}`);
    assert(m.drawerInfo[0].isMeta && !m.drawerInfo[0].open && !m.drawerInfo[0].hasRationale && !m.drawerInfo[0].hasRecord,
      `Metadata drawer violated metadata-only invariant at ${width}px: ${JSON.stringify(m.drawerInfo[0])}`);
    assert(m.barCount === 0, `Expected 0 .barTrack/.barFill at ${width}px, got ${m.barCount}`);
    assert(m.pointsTexts.includes("85/100"), `Expected 85/100 in .points at ${width}px, got ${JSON.stringify(m.pointsTexts)}`);
    assert(m.evidence.top < m.options.top, `Evidence must appear above options at ${width}px`);
    assert(m.options.bottom <= m.against.top + 1, `Options must appear above case-for-B at ${width}px`);
    assert(m.against.bottom <= m.deck.top + 1, `Case-for-B must appear above deck at ${width}px`);
    assert(m.deck.bottom <= m.commitDock.top + 1, `Deck must appear above commitDock at ${width}px`);
    assert(m.commitDock.bottom <= m.analysisToggle.top + 1, `CommitDock must appear above analysisToggle at ${width}px`);
    assert(m.analysisToggle.bottom <= m.metaDrawer.top + 1, `AnalysisToggle must appear above metaDrawer at ${width}px`);
    assert(m.metaDrawer.bottom <= m.reviews.top + 1, `MetaDrawer must appear above reviews at ${width}px`);
    const disclosureWorks = await evalJson(cdp, tab1.sessionId, () => {
      const toggle = () => document.querySelector(".analysisToggle");
      toggle().click();
      const revealed = document.querySelectorAll(".analysis .analysisRow").length === document.querySelectorAll(".option").length;
      const expandedScrollW = Math.ceil(Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
      toggle().click();
      const collapsed = !document.querySelector(".analysis");
      document.dispatchEvent(new KeyboardEvent("keydown", {key:"d", bubbles:true}));
      const shortcutOpened = toggle().getAttribute("aria-expanded") === "true" && !!document.querySelector(".analysis .analysisRow");
      toggle().click();
      return revealed && expandedScrollW <= window.innerWidth && collapsed && shortcutOpened;
    });
    assert(disclosureWorks, `Click and D should disclose compact .analysisRow cards without overflow at ${width}px`);
    assert(m.slips.length === 2, `Expected 2 slips at ${width}px`);
    for (const s of m.slips) {
      assert(s.openText.includes("Edit"), `Edit label missing at ${width}px: ${s.openText}`);
      assert(s.openW > 20 && s.openFont >= 11, `Edit button hidden/collapsed at ${width}px: w=${s.openW} font=${s.openFont}`);
    }
    if (width >= 591) {
      assert(Math.abs(m.slips[0].top - m.slips[1].top) <= 2, `Desktop slips must be side-by-side at ${width}px`);
      assert(Math.abs(m.slips[0].width - m.slips[1].width) <= 1, `Desktop slips must split 50/50 at ${width}px: ${m.slips[0].width} vs ${m.slips[1].width}`);
      for (const s of m.slips) {
        assert(s.openH <= 24, `Edit › wrapped to 2 lines at ${width}px: h=${s.openH}`);
      }
      if (width >= 720) {
        const agentSlip = m.slips.find(s => s.smallText.includes("Storage format"));
        assert(agentSlip && agentSlip.smallH <= 20, `Storage format · Agent choice wrapped at ${width}px: h=${agentSlip?.smallH}`);
      }
    }
  }

  // Worst-case 320px badge packing: pick Recommended option A so Recommended + ✓ Your choice + 85/100 all show
  await evalJson(cdp, tab1.sessionId, () => {
    document.querySelector('[data-act="pick0"]').click();
    return true;
  });
  const packed320 = await evalJson(cdp, tab1.sessionId, () => {
    const btn = document.querySelector('[data-act="pick0"]');
    const meta = btn.querySelector(".optionMeta");
    const br = btn.getBoundingClientRect();
    const mr = meta.getBoundingClientRect();
    const scrollW = Math.ceil(Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
    return {
      innerWidth: window.innerWidth,
      scrollW,
      metaText: meta.textContent.trim(),
      metaRight: mr.right,
      btnRight: br.right,
    };
  });
  assert(packed320.metaText.includes("Recommended") && packed320.metaText.includes("Your choice") && packed320.metaText.includes("85/100"),
    `Worst-case badges missing at 320px: ${packed320.metaText}`);
  assert(packed320.scrollW <= packed320.innerWidth, `Worst-case 320px badges caused horizontal overflow: ${packed320.scrollW} > ${packed320.innerWidth}`);
  assert(packed320.metaRight <= packed320.btnRight + 1, `optionMeta overflowed button at 320px: ${packed320.metaRight} > ${packed320.btnRight}`);

  // Coarse pointer specificity check: @media (pointer: coarse) rule for #bb-interview .stack .slip sets min-height: 44px
  await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: true }, tab1.sessionId);
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 360, height: 1200, deviceScaleFactor: 2, mobile: true }, tab1.sessionId);
  await new Promise(r => setTimeout(r, 60));
  const coarseCheck = await evalJson(cdp, tab1.sessionId, (() => {
    const rid = "__CODEX_RID__";
    const expectedSel = "#" + rid + " .stack .slip";
    let foundRule = false;
    let ruleMinH = "";
    for (const sheet of document.styleSheets) {
      for (const rule of sheet.cssRules) {
        if (rule.type === CSSRule.MEDIA_RULE && /pointer\s*:\s*coarse/i.test(rule.conditionText || rule.media?.mediaText || "")) {
          for (const sub of rule.cssRules) {
            if (sub.selectorText && sub.selectorText.includes(expectedSel)) {
              foundRule = true;
              ruleMinH = sub.style.minHeight;
            }
          }
        }
      }
    }
    const matchesCoarse = window.matchMedia("(pointer: coarse)").matches;
    const slipMinH = getComputedStyle(document.querySelector(expectedSel)).minHeight;
    const sumEl = document.querySelector("#" + rid + " .metaDrawer > summary");
    const sumStyle = sumEl ? getComputedStyle(sumEl) : null;
    return { foundRule, ruleMinH, matchesCoarse, slipMinH, sumMinH: sumStyle?.minHeight, sumDisplay: sumStyle?.display };
  }).toString().replaceAll("__CODEX_RID__", cfg.codexRid));
  assert(coarseCheck.foundRule && coarseCheck.ruleMinH === "44px", `Coarse pointer rule missing or wrong: ${JSON.stringify(coarseCheck)}`);
  if (coarseCheck.matchesCoarse) {
    assert(coarseCheck.slipMinH === "44px", `Coarse pointer specificity lost on .stack .slip: computed minHeight=${coarseCheck.slipMinH}`);
    assert(coarseCheck.sumMinH === "44px", `Coarse pointer 44px lost on .metaDrawer > summary: ${JSON.stringify(coarseCheck)}`);
    assert(coarseCheck.sumDisplay === "list-item", `Disclosure marker erased on .metaDrawer > summary: ${JSON.stringify(coarseCheck)}`);
  }
  await cdp.send("Emulation.setTouchEmulationEnabled", { enabled: false }, tab1.sessionId);

  // Light and dark mode WCAG >= 4.5:1 contrast check (expand analysis so .analysisRow elements are tested too)
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 720, height: 1200, deviceScaleFactor: 2, mobile: false }, tab1.sessionId);
  await evalJson(cdp, tab1.sessionId, () => {
    const t = document.querySelector(".analysisToggle");
    if (t && t.getAttribute("aria-expanded") !== "true") t.click();
    return true;
  });
  for (const scheme of ["light", "dark"]) {
    await cdp.send("Emulation.setEmulatedMedia", {
      features: [{ name: "prefers-color-scheme", value: scheme }],
    }, tab1.sessionId);
    await new Promise(r => setTimeout(r, 60));
    const contrasts = await evalJson(cdp, tab1.sessionId, (() => {
      const rootSel = "#__CODEX_RID__";
      const cvs = document.createElement("canvas");
      cvs.width = 1; cvs.height = 1;
      const ctx = cvs.getContext("2d", { willReadFrequently: true });
      function effectiveBg(el) {
        const chain = [];
        for (let cur = el; cur && cur.nodeType === 1; cur = cur.parentElement) chain.push(cur);
        chain.reverse();
        ctx.clearRect(0, 0, 1, 1);
        ctx.fillStyle = getComputedStyle(document.body).backgroundColor || "#ffffff";
        ctx.fillRect(0, 0, 1, 1);
        for (const node of chain) {
          const bg = getComputedStyle(node).backgroundColor;
          if (bg && bg !== "rgba(0, 0, 0, 0)" && bg !== "transparent") {
            ctx.fillStyle = bg;
            ctx.fillRect(0, 0, 1, 1);
          }
        }
        return [...ctx.getImageData(0, 0, 1, 1).data];
      }
      function effectiveFg(el, bgRgb) {
        ctx.clearRect(0, 0, 1, 1);
        ctx.fillStyle = `rgb(${bgRgb[0]},${bgRgb[1]},${bgRgb[2]})`;
        ctx.fillRect(0, 0, 1, 1);
        ctx.fillStyle = getComputedStyle(el).color;
        ctx.fillRect(0, 0, 1, 1);
        return [...ctx.getImageData(0, 0, 1, 1).data];
      }
      function relLum([r, g, b]) {
        const f = v => {
          const s = v / 255;
          return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
        };
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
      }
      function ratio(el) {
        const bg = effectiveBg(el);
        const fg = effectiveFg(el, bg);
        const l1 = relLum(fg), l2 = relLum(bg);
        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      }
      const sels = [
        rootSel + " .basis",
        rootSel + " .answerStatus strong",
        rootSel + " .weightKey",
        rootSel + " .slip.isProvisional .slipInfo small",
        rootSel + " .slip.isProvisional small.slipNote",
        rootSel + " .against b",
        rootSel + " .progressPill",
        rootSel + " .metaDrawer > summary",
        rootSel + " .analysisToggle",
        rootSel + " .analysisRow h2",
        rootSel + " .analysisRow b",
      ];
      return Object.fromEntries(sels.map(s => {
        const el = document.querySelector(s);
        return [s, el ? Number(ratio(el).toFixed(2)) : null];
      }));
    }).toString().replaceAll("__CODEX_RID__", cfg.codexRid));
    for (const [sel, val] of Object.entries(contrasts)) {
      assert(typeof val === "number" && val >= 4.5, `WCAG contrast failed in ${scheme} mode for ${sel}: ${val}`);
    }
  }

  // =========================================================================
  // 2. Codex Keyboard Focus Preservation, Caret Retention, Slip Re-sort, Countdown
  // =========================================================================
  await cdp.send("Page.navigate", { url: codexUrl }, tab1.sessionId);
  await new Promise(r => setTimeout(r, 200));

  // 2a. ArrowDown from pick0 -> pick1
  await evalJson(cdp, tab1.sessionId, () => {
    document.querySelector('[data-act="pick0"]').focus();
    return document.activeElement.dataset.act;
  });
  await pressKey(cdp, tab1.sessionId, "ArrowDown", "ArrowDown", 40);
  const afterArrow = await evalJson(cdp, tab1.sessionId, () => document.activeElement?.dataset?.act || null);
  assert(afterArrow === "pick1", `ArrowDown should focus pick1, got ${afterArrow}`);

  // 2b. Edit provisional slip (index 2: Telemetry), pick option B (re-sorts .stack), Confirm & return -> returns focus to change2
  await evalJson(cdp, tab1.sessionId, () => {
    const slip = document.querySelector('[data-act="change2"]');
    slip.focus();
    slip.click();
    return true;
  });
  const editH1 = await evalJson(cdp, tab1.sessionId, () => document.activeElement?.tagName || null);
  assert(editH1 === "H1", `Entering slip edit should focus H1, got ${editH1}`);
  await evalJson(cdp, tab1.sessionId, () => {
    document.querySelector('[data-act="pick1"]').click();
    document.querySelector('[data-act="return"]').click();
    return true;
  });
  const afterSlipReturn = await evalJson(cdp, tab1.sessionId, () => document.activeElement?.dataset?.act || null);
  assert(afterSlipReturn === "change2", `Returning from re-sorted slip should focus change2, got ${afterSlipReturn}`);

  // 2c. Draft with leading newline + caret preservation across openai:set_globals restore()
  const draftState = await evalJson(cdp, tab1.sessionId, async () => {
    const ta = document.querySelector(".draft");
    ta.focus();
    ta.value = "\nhello";
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    ta.setSelectionRange(3, 3);
    await new Promise(r => setTimeout(r, 25));
    const latest = window.__savedStates.at(-1);
    const next = structuredClone(latest);
    next.privateContent.revision += 5;
    window.dispatchEvent(new CustomEvent("openai:set_globals", { detail: { globals: { widgetState: next } } }));
    const ta2 = document.querySelector(".draft");
    return {
      savedDraft: latest?.privateContent?.view?.drafts?.[0] ?? null,
      val: ta2.value,
      focused: document.activeElement === ta2,
      start: ta2.selectionStart,
      end: ta2.selectionEnd,
    };
  });
  assert(draftState.savedDraft === "\nhello", `Expected savedDraft to hold leading newline, got ${JSON.stringify(draftState)}`);
  assert(draftState.val === "\nhello", `Leading newline lost on restore: ${JSON.stringify(draftState.val)}`);
  assert(draftState.focused && draftState.start === 3 && draftState.end === 3, `Draft focus/caret lost on restore: ${JSON.stringify(draftState)}`);

  // 2d. Back button disappearing on Q0 lands focus on H1 (not document.body)
  await evalJson(cdp, tab1.sessionId, () => {
    const ta = document.querySelector(".draft");
    ta.value = "";
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    document.querySelector('[data-act="pick0"]').click();
    document.querySelector('[data-act="next"]').click();
    const back = document.querySelector('[data-act="go0"]');
    back.focus();
    back.click();
    return true;
  });
  const afterBack = await evalJson(cdp, tab1.sessionId, () => ({
    tag: document.activeElement?.tagName,
    inApp: document.getElementById("app").contains(document.activeElement),
  }));
  assert(afterBack.tag === "H1" && afterBack.inApp, `Back to Q0 must focus H1 inside #app, got ${JSON.stringify(afterBack)}`);

  // 2e. Summary countdown outerHTML swap (continue -> cancel) and Escape restores continue with 0 sends
  await evalJson(cdp, tab1.sessionId, () => {
    document.querySelector('[data-act="next"]').click();
    document.querySelector('[data-act="summary"]').click();
    const cont = document.querySelector('[data-act="continue"]');
    cont.focus();
    return cont.dataset.act;
  });
  await pressKey(cdp, tab1.sessionId, "Enter", "Enter", 13);
  const duringCountdown = await evalJson(cdp, tab1.sessionId, () => ({
    active: document.activeElement?.dataset?.act || null,
    hasCancel: !!document.querySelector('[data-act="cancel"]'),
  }));
  assert(duringCountdown.hasCancel && duringCountdown.active === "cancel",
    `Countdown outerHTML swap must transfer focus to cancel, got ${JSON.stringify(duringCountdown)}`);
  await pressKey(cdp, tab1.sessionId, "Escape", "Escape", 27);
  const afterCancel = await evalJson(cdp, tab1.sessionId, () => ({
    active: document.activeElement?.dataset?.act || null,
    sentCount: window.__sent.length,
  }));
  assert(afterCancel.active === "continue" && afterCancel.sentCount === 0,
    `Escape on summary countdown must restore continue with 0 sends, got ${JSON.stringify(afterCancel)}`);

  // 2f. External input outside #bb-interview keeps focus across passive restore()
  const extFocus = await evalJson(cdp, tab1.sessionId, () => {
    const ext = document.getElementById("ext");
    ext.focus();
    const latest = window.__savedStates.at(-1);
    const next = structuredClone(latest);
    next.privateContent.revision += 5;
    window.dispatchEvent(new CustomEvent("openai:set_globals", { detail: { globals: { widgetState: next } } }));
    return document.activeElement?.id || null;
  });
  assert(extFocus === "ext", `Passive restore stole focus from external input: active=${extFocus}`);

  await cdp.send("Target.closeTarget", { targetId: tab1.targetId });

  // =========================================================================
  // 3. Antigravity MCP App: autoSubmit sendNow Escape, Lock Conflict, Bridge Error
  // =========================================================================
  const agUrl = pathToFileURL(cfg.agHtml).href;

  // 3a. Sanitized bridge error UI before onRound
  const tabErr = await openTab(cdp, agUrl, 720, 900);
  const errUi = await evalJson(cdp, tabErr.sessionId, () => {
    window.__bridge.emitError('<img src=x onerror="window.__xss=1"> host error');
    return {
      xss: window.__xss ?? null,
      imgCount: document.querySelectorAll("img").length,
      text: document.getElementById("bb-interview").textContent,
    };
  });
  assert(errUi.xss === null && errUi.imgCount === 0, `XSS/HTML injection in renderBridgeError: ${JSON.stringify(errUi)}`);
  assert(errUi.text.includes("Could not load Question Cards") && errUi.text.includes("host error"),
    `Missing bridge error message: ${errUi.text}`);
  await cdp.send("Target.closeTarget", { targetId: tabErr.targetId });

  // 3b. autoSubmit: true -> click pick0 -> focus sendNow -> press Escape -> focus moves to next (Finish), 0 sends
  const tabAg = await openTab(cdp, agUrl, 720, 900);
  const agRound = {
    roundId: "qc-111111111111",
    version: "a".repeat(64),
    brief: { mode: "standard", autoSubmit: true, goal: "Test autoSubmit", plan: "Check sendNow Escape" },
    questions: [
      [
        "Deploy",
        "Deploy now?",
        [
          ["Yes", "Deploy now.", "Fast.", "Risk.", "Live.", "Direct.", "Later."],
          ["No", "Hold deploy.", "Safe.", "Wait.", "Staged.", "Cautious.", "Urgent."],
        ],
        {
          handling: "ask",
          basis: "Simple toggle.",
          weights: [60, 40],
          comparison: {
            strength: "Clear",
            priority: "Ship safely",
            confidence: "High",
            evidence: "Smoke test ready.",
            options: [["Strong", "tests are green"], ["Moderate", "waiting on verification"]],
          },
        },
      ],
    ],
    comparisons: [[1, "Holding avoids immediate risk."]],
    showComparison: false,
  };
  const beforeEsc = await evalJson(cdp, tabAg.sessionId, (() => {
    window.__bridge.emitRound(JSON.parse(decodeURIComponent("__AG_ROUND__")));
    return new Promise(resolve => setTimeout(() => {
      document.querySelector('[data-act="pick0"]').click();
      const sendNow = document.querySelector('[data-act="sendNow"]');
      sendNow.focus();
      resolve({ active: document.activeElement?.dataset?.act || null });
    }, 50));
  }).toString().replace("__AG_ROUND__", encodeURIComponent(JSON.stringify(agRound))));
  assert(beforeEsc.active === "sendNow", `Expected focus on sendNow before Escape, got ${JSON.stringify(beforeEsc)}`);

  await pressKey(cdp, tabAg.sessionId, "Escape", "Escape", 27);
  const afterAgEsc = await evalJson(cdp, tabAg.sessionId, () => ({
    hasSendNow: !!document.querySelector('[data-act="sendNow"]'),
    active: document.activeElement?.dataset?.act || null,
    sentCount: window.__bridge.sent.length,
  }));
  assert(!afterAgEsc.hasSendNow && afterAgEsc.active === "next" && afterAgEsc.sentCount === 0,
    `Escape while sendNow focused must remove sendNow and move focus to next with 0 sends: ${JSON.stringify(afterAgEsc)}`);

  // 3c. Concurrent lock conflicts (unlocked peer update -> locked peer receipt) with pre-inert focus capture
  const unlockedConflict = await evalJson(cdp, tabAg.sessionId, () => {
    window.__bridge.nextSaveResult = {
      ok: false,
      stale: true,
      state: {
        privateContent: {
          round: "qc-111111111111",
          version: "a".repeat(64),
          revision: 50,
          locked: false,
          answers: [1],
          picked: [true],
          custom: [""],
          q: 0,
          returnTo: 0,
          done: false,
          editing: false,
          mode: "forked",
          view: { preview: [1], drafts: [""], skipped: [false], docsOpen: false, writing: false },
        },
      },
    };
    const nextBtn = document.querySelector('[data-act="next"]');
    nextBtn.focus();
    nextBtn.click();
    return new Promise(resolve => setTimeout(() => resolve({
      sentCount: window.__bridge.sent.length,
      inert: document.getElementById("app").inert,
      hint: document.getElementById("hints").textContent,
      inApp: document.getElementById("app").contains(document.activeElement),
      activeAct: document.activeElement?.dataset?.act || document.activeElement?.tagName || null,
      chosen1: document.querySelector('[data-act="pick1"]')?.classList.contains("chosen") || false,
    }), 80));
  });
  assert(unlockedConflict.sentCount === 0 && !unlockedConflict.inert && unlockedConflict.chosen1 && unlockedConflict.inApp && unlockedConflict.activeAct === "next",
    `Unlocked conflict failed: ${JSON.stringify(unlockedConflict)}`);
  assert(unlockedConflict.hint.includes("Another view updated these choices"), `Missing conflict hint: ${unlockedConflict.hint}`);

  // 3c-ext. Async external-focus non-stealing: if user focuses #ext while followUp() saveState is pending (app.inert=true), settling must NOT steal focus from #ext
  const asyncExtFocus = await evalJson(cdp, tabAg.sessionId, async () => {
    window.__bridge.nextSaveResult = () => new Promise(resolve => {
      setTimeout(() => resolve({
        ok: false,
        stale: true,
        state: {
          privateContent: {
            round: "qc-111111111111",
            version: "a".repeat(64),
            revision: 51,
            locked: false,
            answers: [0],
            picked: [true],
            custom: [""],
            q: 0,
            returnTo: 0,
            done: false,
            editing: false,
            mode: "forked",
            view: { preview: [0], drafts: [""], skipped: [false], docsOpen: false, writing: false },
          },
        },
      }), 40);
    });
    const nextBtn = document.querySelector('[data-act="next"]');
    nextBtn.focus();
    nextBtn.click();
    await new Promise(r => setTimeout(r, 10));
    const ext = document.getElementById("ext");
    ext.focus();
    await new Promise(r => setTimeout(r, 80));
    return {
      sentCount: window.__bridge.sent.length,
      inert: document.getElementById("app").inert,
      activeId: document.activeElement?.id || null,
    };
  });
  assert(asyncExtFocus.sentCount === 0 && !asyncExtFocus.inert && asyncExtFocus.activeId === "ext",
    `Async followUp settle stole focus from external input: ${JSON.stringify(asyncExtFocus)}`);

  const lockedConflict = await evalJson(cdp, tabAg.sessionId, () => {
    window.__bridge.nextSaveResult = {
      ok: false,
      stale: true,
      state: {
        privateContent: {
          round: "qc-111111111111",
          version: "a".repeat(64),
          revision: 52,
          locked: true,
          answers: [1],
          picked: [true],
          custom: [""],
          q: 0,
          returnTo: 0,
          done: true,
          editing: false,
          mode: "forked",
        },
      },
    };
    const nextBtn = document.querySelector('[data-act="next"]');
    nextBtn.focus();
    nextBtn.click();
    return new Promise(resolve => setTimeout(() => resolve({
      sentCount: window.__bridge.sent.length,
      receiptH1: document.querySelector("section.receipt h1")?.textContent || null,
      activeTag: document.activeElement?.tagName || null,
      inReceipt: !!document.activeElement?.closest("section.receipt"),
    }), 80));
  });
  assert(lockedConflict.sentCount === 0 && lockedConflict.receiptH1 === "Answers · Read only" &&
    lockedConflict.activeTag === "H1" && lockedConflict.inReceipt,
    `Locked conflict receipt focus failed: ${JSON.stringify(lockedConflict)}`);

  // Phase 3 E2E: R2 stale unlocked conflict during challenge() refreshes DOM (zero fallback textarea).
  const challengeStale = await evalJson(cdp, tabAg.sessionId, async () => {
    window.__bridge.emitRound({
      roundId: "qc-222222222222",
      version: "b".repeat(64),
      brief: { mode: "standard", autoSubmit: false, goal: "Goal", plan: "Plan" },
      questions: [
        ["Mode", "Pick mode?", [
          ["Alpha", "T", "P", "C", "E", "I", "R"],
          ["Beta", "T", "P", "C", "E", "I", "R"],
        ], { handling: "ask", basis: "Alpha is simple." }],
      ],
      comparisons: [[1, "Beta works better for large teams."]],
      showComparison: false,
      review: null,
      binding: "",
    });
    await new Promise(r => setTimeout(r, 30));
    window.__bridge.nextSaveResult = {
      ok: false,
      stale: true,
      state: {
        privateContent: {
          round: "qc-222222222222",
          version: "b".repeat(64),
          revision: 9,
          locked: false,
          answers: [1],
          picked: [true],
          custom: [""],
          q: 0,
          returnTo: 0,
          done: false,
          editing: false,
          mode: "forked",
          view: { preview: [1], drafts: [""], skipped: [false], docsOpen: false, writing: false },
        },
      },
    };
    const btn = document.querySelector('[data-act="answer"]');
    btn.focus();
    btn.click();
    await new Promise(r => setTimeout(r, 60));
    return {
      inert: document.getElementById("app").inert,
      activeBeta: document.querySelector('[data-act="pick1"]')?.classList.contains("chosen") || false,
      hasFallbackBox: !!document.querySelector('textarea[aria-label="Review request"]'),
      notice: document.querySelector(".reviews .notice")?.textContent || "",
    };
  });
  assert(!challengeStale.inert && challengeStale.activeBeta && !challengeStale.hasFallbackBox &&
    challengeStale.notice.includes("Another update arrived"),
    `Challenge stale refresh failed: ${JSON.stringify(challengeStale)}`);

  // Phase 3 E2E: F1.2 cancelled independent send shapes never claim started; successful send persists pendingReview.
  const indepShapes = await evalJson(cdp, tabAg.sessionId, async () => {
    window.__bridge.nextSaveResult = { ok: true };
    document.querySelector(".fresh").checked = true;
    document.querySelector(".fresh").dispatchEvent(new Event("change", { bubbles: true }));
    await new Promise(r => setTimeout(r, 30));
    const notices = [];
    for (const resp of [false, { cancelled: true }, { sent: false }]) {
      window.__bridge.nextSendResult = resp;
      document.querySelector('[data-act="answer"]').click();
      await new Promise(r => setTimeout(r, 40));
      notices.push(document.querySelector(".reviews .notice")?.textContent || "");
    }
    window.__bridge.nextSendResult = { _meta: { "com.google.antigravity/message": { conversationId: "rev-conv-99" } } };
    document.querySelector('[data-act="answer"]').click();
    await new Promise(r => setTimeout(r, 40));
    const startedNotice = document.querySelector(".reviews .notice")?.textContent || "";
    const lastSaved = window.__bridge.saved.at(-1)?.st?.privateContent?.pendingReview || null;
    // Trigger re-render (view0) and verify pendingReview notice survives.
    document.querySelector('[data-act="pick0"]').click();
    await new Promise(r => setTimeout(r, 30));
    const afterEditNotice = document.querySelector(".reviews .notice")?.textContent || "";
    return { notices, startedNotice, lastSaved, afterEditNotice };
  });
  assert(indepShapes.notices.every(n => !n.includes("Started fresh background review") && n.includes("Cancelled")),
    `Independent non-send shape misreported: ${JSON.stringify(indepShapes)}`);
  assert(indepShapes.startedNotice.includes("rev-conv-99") &&
    indepShapes.lastSaved?.reviewerConversationId === "rev-conv-99" &&
    indepShapes.afterEditNotice.includes("Choices changed"),
    `pendingReview persistence/stale notice failed: ${JSON.stringify(indepShapes)}`);

  // Phase 3 E2E: F1.3 actualRoute mismatch + reviewerRef + originModified banner + unanswered perQuestion in Summary.
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 320, height: 800, deviceScaleFactor: 1, mobile: false }, tabAg.sessionId);
  const phase3Ui = await evalJson(cdp, tabAg.sessionId, async () => {
    window.__bridge.emitRound({
      roundId: "qc-333333333333",
      version: "c".repeat(64),
      brief: { mode: "standard", autoSubmit: false, goal: "Goal", plan: "Plan" },
      questions: [
        ["First", "Q1?", [
          ["Opt A", "T", "P", "C", "E", "I", "R"],
          ["Opt B", "T", "P", "C", "E", "I", "R"],
        ], { handling: "ask", basis: "A fits." }],
        ["Second", "Q2?", [
          ["One", "T", "P", "C", "E", "I", "R"],
          ["Two", "T", "P", "C", "E", "I", "R"],
        ], { handling: "ask", basis: "One fits." }],
      ],
      comparisons: [[1, "Alt 1"], [1, "Alt 2"]],
      showComparison: false,
      review: {
        index: 0,
        answers: [0, 0],
        picked: [false, true],
        custom: ["   ", "I&#x27;d pick &lt;a&gt; &amp; &quot;b&quot;"],
        scope: "round",
        mode: "forked",
        actualRoute: "same-chat",
        reviewerRef: "conv:safe-1",
        originModified: true,
        deep: false,
        findings: ["Obj", "Alt", "Assess"],
        perQuestion: ["Note for unanswered Q1", "Note for picked Q2"],
      },
      binding: "",
    });
    await new Promise(r => setTimeout(r, 30));
    const originWarn = document.querySelector(".originWarn")?.textContent || "";
    const findingLabel = document.querySelector(".finding .label")?.textContent || "";
    const priorText = document.querySelector(".prior b")?.textContent || "";
    const overflow320 = document.documentElement.scrollWidth > document.documentElement.clientWidth;
    // F5: typing in draft must NOT duplicate .originWarn banners.
    const draft = document.querySelector(".draft");
    draft.value = "Changed draft";
    draft.dispatchEvent(new Event("input", { bubbles: true }));
    await new Promise(r => setTimeout(r, 20));
    const warnCountAfterInput = document.querySelectorAll(".originWarn").length;
    document.querySelector('[data-act="go1"]').click();
    await new Promise(r => setTimeout(r, 20));
    const q2Prior = document.querySelector(".prior b")?.textContent || "";
    const q2InjectedLinks = document.querySelectorAll(".prior a").length;
    document.querySelector('[data-act="next"]').click();
    await new Promise(r => setTimeout(r, 20));
    const summaryReviews = [...document.querySelectorAll(".summaryReview")].map(el => el.textContent);
    const summaryQ2Label = document.querySelectorAll(".summaryReview b")[1]?.textContent || "";
    const warnEl = document.querySelector(".originWarn");
    const warnStyle = warnEl ? getComputedStyle(warnEl) : null;
    return {
      originWarn, findingLabel, priorText, overflow320, warnCountAfterInput,
      q2Prior, q2InjectedLinks, summaryReviews, summaryQ2Label,
      warnColor: warnStyle?.color || "", warnBg: warnStyle?.backgroundColor || "",
    };
  });
  assert(phase3Ui.originWarn.includes("Original card was edited"), `Missing originWarn: ${JSON.stringify(phase3Ui)}`);
  assert(phase3Ui.findingLabel.includes("Same-chat (requested forked)") && phase3Ui.findingLabel.includes("conv:safe-1"),
    `Route mismatch label wrong: ${JSON.stringify(phase3Ui)}`);
  assert(phase3Ui.priorText.includes("unanswered question") && !phase3Ui.priorText.includes("Opt A"),
    `Unanswered perQuestion wrongly attributed: ${JSON.stringify(phase3Ui)}`);
  assert(phase3Ui.warnCountAfterInput === 1, `Duplicate originWarn after input: ${JSON.stringify(phase3Ui)}`);
  assert(phase3Ui.q2Prior.includes(`I'd pick <a> & "b"`) && !phase3Ui.q2Prior.includes("&#x27;") && phase3Ui.q2InjectedLinks === 0,
    `F1 double-escape or XSS in .prior: ${JSON.stringify(phase3Ui)}`);
  assert(phase3Ui.summaryQ2Label.includes(`I'd pick <a> & "b"`) && !phase3Ui.summaryQ2Label.includes("&#x27;"),
    `F1 double-escape in .summaryReview: ${JSON.stringify(phase3Ui)}`);
  assert(phase3Ui.summaryReviews.length === 2 && phase3Ui.summaryReviews[0].includes("Note for unanswered Q1"),
    `Summary perQuestion missing: ${JSON.stringify(phase3Ui)}`);
  assert(!phase3Ui.overflow320, `320px overflow on Phase 3 review UI: ${JSON.stringify(phase3Ui)}`);

  await cdp.send("Target.closeTarget", { targetId: tabAg.targetId });

  // The same manual choice is available after every frame decodes, and blocked after a real image failure.
  const tabVisual = await openTab(cdp, agUrl, 360, 900);
  const visualState = await evalJson(cdp, tabVisual.sessionId, (async () => {
    const good = JSON.parse(decodeURIComponent("__VISUAL_ROUND__"));
    const bad = JSON.parse(decodeURIComponent("__BROKEN_VISUAL_ROUND__"));
    const button = action => document.querySelector(`[data-act="${action}"]`);
    const waitFor = async test => {
      for (let n = 0; n < 50; n++) {
        if (test()) return;
        await new Promise(resolve => setTimeout(resolve, 20));
      }
      throw new Error(`Visual card did not settle: ${document.querySelector(".visualStatus")?.textContent}`);
    };
    window.__bridge.emitRound(good);
    await waitFor(() => button("pick0") && !button("pick0").disabled
      && [...document.querySelectorAll(".visualFrame img")].every(img => img.naturalWidth > 0));
    const initialFinishDisabled = button("next").disabled;
    document.body.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true, cancelable: true}));
    await new Promise(resolve => setTimeout(resolve, 0));
    const noDefaultChoice = !window.__bridge.sent.length && button("next")?.disabled
      && ["pick0", "pick1"].every(action => button(action)?.getAttribute("aria-pressed") === "false");
    if (!initialFinishDisabled || !noDefaultChoice) {
      throw new Error(`Visual card confirmed an implicit choice: ${JSON.stringify({initialFinishDisabled, noDefaultChoice})}`);
    }
    const frames = [...document.querySelectorAll(".visualFrame img")].map(img => img.alt);
    const tradeoffs = document.querySelector(".visualTradeoffs")?.textContent;
    button("inspect0").click();
    const dialog = document.querySelector(".visualDialog");
    const inspected = dialog?.open && dialog.querySelector("img")?.alt;
    dialog.querySelector("button").click();
    const earlier = document.querySelector("textarea.draft");
    earlier.value = "Hold for later";
    earlier.dispatchEvent(new Event("input", {bubbles:true}));
    button("pick0").click();
    button("pick1").click();
    if (button("pick0").getAttribute("aria-pressed") !== "false" ||
        button("pick1").getAttribute("aria-pressed") !== "true") throw new Error("Expected one active visual choice");
    button("clearChoice").click();
    document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key:"Enter", bubbles:true, cancelable:true}));
    await new Promise(resolve => setTimeout(resolve, 0));
    if (window.__bridge.sent.length || !button("type") || document.querySelector("textarea.draft")?.value !== "Hold for later")
      throw new Error("Clear submitted or lost the earlier draft");
    if (!button("next").disabled || !button("summary")) throw new Error("Clear did not restore unanswered state");
    button("pick0").click();
    const noAutoSend = !button("sendNow") && !window.__bridge.sent.length;
    if (button("next").disabled) throw new Error("Visual Finish remained disabled after explicit selection");
    button("next").click();
    await waitFor(() => window.__bridge.sent.length === 1);

    window.__bridge.emitRound(bad);
    await waitFor(() => button("pick0")?.disabled && document.querySelector(".visualStatus")?.textContent.includes("fresh card")
      && [...document.querySelectorAll(".visualFrame img")].some(img => img.complete && img.naturalWidth === 0));
    button("pick0").click();
    button("next")?.click();
    const blocked = ["pick0", "pick1", "next", "question", "answer"].every(action => button(action)?.disabled);
    const draft = document.querySelector(".draft");
    draft.value = "Keep this draft";
    draft.dispatchEvent(new Event("input", { bubbles: true }));
    const editable = !draft.disabled && document.querySelector(".draft").value === "Keep this draft";
    return {frames, tradeoffs, inspected, noAutoSend, blocked, editable,
      sent: window.__bridge.sent.length};
  }).toString().replace("__VISUAL_ROUND__", encodeURIComponent(JSON.stringify(cfg.visualRound)))
    .replace("__BROKEN_VISUAL_ROUND__", encodeURIComponent(JSON.stringify(cfg.brokenVisualRound))));
  assert(JSON.stringify(visualState.frames) === JSON.stringify(["Shared layout", "Inline layout", "Side pane layout"]),
    `Missing visual frames or accessible image descriptions: ${JSON.stringify(visualState)}`);
  assert(visualState.inspected && visualState.tradeoffs && visualState.noAutoSend && visualState.blocked
    && visualState.editable && visualState.sent === 1, `Visual interaction or failure guard failed: ${JSON.stringify(visualState)}`);
  await cdp.send("Target.closeTarget", { targetId: tabVisual.targetId });
  assert(cdp.errors.length === 0, `Browser console/page errors occurred: ${JSON.stringify(cdp.errors)}`);
  console.log(JSON.stringify({ ok: true }));
} finally {
  clearTimeout(deadlineTimer);
  try { ws?.close(); } catch {}
  killChromeGroup();
  await Promise.race([exitPromise, new Promise(r => setTimeout(r, 3000))]);
}
""",
                encoding="utf-8",
            )

            cfg_path = tmp_path / "e2e_cfg.json"
            profile_dir = tmp_path / "chrome-profile"
            xdg_home = tmp_path / "xdg-home"
            profile_dir.mkdir()
            xdg_home.mkdir()
            common_frame = png_frame(None, 127, alt="Shared layout")
            inline_frame = png_frame(0, 0, alt="Inline layout")
            pane_frame = png_frame(1, 255, alt="Side pane layout")
            broken_bytes = b"\x89PNG\r\n\x1a\n"
            broken_frame = {**pane_frame, "src": "data:image/png;base64," + base64.b64encode(broken_bytes).decode("ascii"),
                            "sha256": hashlib.sha256(broken_bytes).hexdigest()}
            cfg_path.write_text(
                json.dumps({
                    "chromeBin": chrome_bin,
                    "codexHtml": str(codex_html_path),
                    "agHtml": str(ag_html_path),
                    "codexRid": codex_rid,
                    "codexVer": codex_ver,
                    "visualRound": {"roundId": "qc-visual-good", "version": "a" * 64,
                                    **visual_payload(common_frame, inline_frame, pane_frame)},
                    "brokenVisualRound": {"roundId": "qc-visual-bad", "version": "b" * 64,
                                          **visual_payload(common_frame, inline_frame, broken_frame)},
                    "profileDir": str(profile_dir),
                    "xdgHome": str(xdg_home),
                }),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [node_bin, str(runner_path), str(cfg_path)],
                capture_output=True,
                text=True,
                timeout=120,
                env={
                    **os.environ,
                    "HOME": str(xdg_home),
                    "XDG_CONFIG_HOME": str(xdg_home / "config"),
                    "XDG_CACHE_HOME": str(xdg_home / "cache"),
                    "XDG_STATE_HOME": str(xdg_home / "state"),
                },
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Headless Chrome E2E failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertEqual(proc.stderr, "")
            self.assertEqual(json.loads(proc.stdout.strip()), {"ok": True})

    def test_short_answer_mcp_lifecycle_and_browser_e2e(self) -> None:
        """Antigravity MCP App shortAnswer parity: stdio validation, reopen, state lock/unlock, and Chrome E2E."""
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            client = StdioClient(MCP_SCRIPT, data_dir)
            try:
                init = client.call("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
                self.assertIn("result", init)
                client.notify("notifications/initialized")
                tools = {t["name"]: t for t in client.call("tools/list")["result"]["tools"]}
                for name in ("present_question_cards", "open_question_cards_pane"):
                    props = tools[name]["inputSchema"]["properties"]
                    self.assertIn("shortAnswer", props)
                    self.assertIn("evidence", props)
                    self.assertIn("impact", props)

                # Missing required evidence/impact fails closed
                for bad in (
                    {"shortAnswer": "Which alias?"},
                    {"shortAnswer": "Which alias?", "evidence": "Checked index."},
                    {"shortAnswer": "Which alias?", "evidence": "Checked.", "impact": "Unblocks.", "brief": {"goal": "g", "plan": "p"}},
                    {"shortAnswer": "Which alias?", "evidence": "Checked.", "impact": "Unblocks.", "schemaVersion": 2},
                    {"shortAnswer": "Which alias?", "evidence": "Checked.", "impact": "Unblocks.", "roundId": "qc-standby"},
                    {"shortAnswer": "Which alias?", "evidence": "Checked.", "impact": "Unblocks.", "extra": "nope"},
                ):
                    err = client.call("tools/call", {"name": "present_question_cards", "arguments": bad})["result"]
                    self.assertTrue(err.get("isError"), f"expected error for {bad}")

                # Create with HTML/XSS characters and verify escaping + roundId immutability + reopen
                xss_q = 'Which alias? <script>alert("x")</script> & "q"'
                created = client.call(
                    "tools/call",
                    {
                        "name": "present_question_cards",
                        "arguments": {
                            "roundId": "qc-fact-1",
                            "shortAnswer": xss_q,
                            "evidence": "Checked <b>config</b> & env.",
                            "impact": "Needed to target the <i>right</i> org.",
                        },
                    },
                )["result"]
                self.assertFalse(created.get("isError", False), created)
                self.assertIn("qc-fact-1", created["content"][0]["text"])
                sc = created["structuredContent"]
                self.assertEqual(sc["kind"], "short-answer")
                self.assertEqual(sc["roundId"], "qc-fact-1")
                self.assertEqual(sc["questions"], [])
                self.assertNotIn("<script>", sc["shortAnswer"])
                self.assertNotIn("<b>", sc["evidence"])
                self.assertNotIn("<i>", sc["impact"])

                # Duplicate roundId fails closed
                dup = client.call(
                    "tools/call",
                    {
                        "name": "present_question_cards",
                        "arguments": {
                            "roundId": "qc-fact-1",
                            "shortAnswer": "Other?",
                            "evidence": "Checked.",
                            "impact": "Unblocks.",
                        },
                    },
                )["result"]
                self.assertTrue(dup.get("isError"))

                # Reopen via open_question_cards_pane({roundId}) returns the short-answer payload
                reopened = client.call(
                    "tools/call",
                    {"name": "open_question_cards_pane", "arguments": {"roundId": "qc-fact-1"}},
                )["result"]
                self.assertFalse(reopened.get("isError", False), reopened)
                self.assertEqual(reopened["structuredContent"]["kind"], "short-answer")
                self.assertEqual(reopened["structuredContent"]["version"], sc["version"])

                # Contrarian review return against a short-answer round is rejected
                rev = client.call(
                    "tools/call",
                    {
                        "name": "present_question_cards",
                        "arguments": {
                            "request": {
                                "round": "qc-fact-1",
                                "version": sc["version"],
                                "index": 0,
                                "answers": [0],
                                "mode": "forked",
                                "scope": "question",
                            },
                            "findings": ["o", "a", "s"],
                        },
                    },
                )["result"]
                self.assertTrue(rev.get("isError"))
                self.assertIn("Short-answer", rev["content"][0]["text"])

                # State save -> lock -> stale reject -> unlock with token -> reload
                base_pc = {"round": "qc-fact-1", "version": sc["version"], "kind": "short-answer"}
                s1 = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": "qc-fact-1", "state": {"modelContent": None, "privateContent": {**base_pc, "revision": 1, "answer": "sb", "locked": False}}}})["result"]
                self.assertTrue(s1["structuredContent"]["ok"])
                s2 = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": "qc-fact-1", "state": {"modelContent": None, "privateContent": {**base_pc, "revision": 2, "answer": "sb12", "locked": True, "lockToken": "tok-1"}}}})["result"]
                self.assertTrue(s2["structuredContent"]["ok"])
                stale = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": "qc-fact-1", "state": {"modelContent": None, "privateContent": {**base_pc, "revision": 3, "answer": "sb99", "locked": False}}}})["result"]
                self.assertFalse(stale["structuredContent"]["ok"])
                self.assertTrue(stale["structuredContent"]["stale"])
                unlocked = client.call("tools/call", {"name": "save_card_state", "arguments": {"roundId": "qc-fact-1", "unlockFromRevision": 2, "unlockToken": "tok-1", "state": {"modelContent": None, "privateContent": {**base_pc, "revision": 3, "answer": "sb12", "locked": False}}}})["result"]
                self.assertTrue(unlocked["structuredContent"]["ok"])
                loaded = client.call("tools/call", {"name": "load_card_state", "arguments": {"roundId": "qc-fact-1"}})["result"]
                self.assertTrue(loaded["structuredContent"]["found"])
                self.assertEqual(loaded["structuredContent"]["state"]["privateContent"]["answer"], "sb12")
                self.assertFalse(loaded["structuredContent"]["state"]["privateContent"]["locked"])
            finally:
                stderr = client.close()
            self.assertEqual(stderr, "")

        # Real-browser headless Chrome check for shortAnswer rendering, escaping, draft, lock-before-send, cancel-unlock, and locked receipt.
        chrome_candidates = [
            os.environ.get("CHROME_EXECUTABLE_PATH"),
            os.environ.get("BROWSER_EXECUTABLE_PATH"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
        ]
        chrome_bin = next((c for c in chrome_candidates if c and Path(c).is_file() and os.access(c, os.X_OK)), None)
        node_bin = shutil.which("node")
        if not chrome_bin or not node_bin:
            self.skipTest("Chrome or node unavailable for shortAnswer browser E2E")
        ws_probe = subprocess.run([node_bin, "-e", "process.exit(typeof WebSocket === 'function' ? 0 : 1)"], capture_output=True, text=True, timeout=10)
        if ws_probe.returncode != 0:
            self.skipTest("Node lacks built-in WebSocket")

        spec = importlib.util.spec_from_file_location("qc_mcp_sa", str(MCP_SCRIPT))
        assert spec is not None and spec.loader is not None
        qc_mcp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(qc_mcp)
        cards_html = (ROOT / "skills" / "question-cards" / "assets" / "cards.html").read_text(encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mock_bridge_js = r"""
(() => {
  const listeners = { round: [], error: [] };
  window.__bridge = {
    sent: [], saved: [], nextSaveResult: null, nextSendResult: null, loadResult: { found: false },
    emitRound(p) { listeners.round.forEach(fn => fn(p)); },
  };
  window.__qcHostBridge = {
    canSend: () => true,
    canContext: () => true,
    onRound: fn => listeners.round.push(fn),
    onError: fn => listeners.error.push(fn),
    loadState: async () => window.__bridge.loadResult,
    saveState: async (rid, st, opts) => {
      window.__bridge.saved.push({ rid, st, opts });
      if (window.__bridge.nextSaveResult) {
        const r = window.__bridge.nextSaveResult; window.__bridge.nextSaveResult = null;
        return typeof r === 'function' ? r(rid, st, opts) : r;
      }
      return { ok: true };
    },
    sendMessage: async (msg) => {
      window.__bridge.sent.push(msg);
      if (window.__bridge.nextSendResult !== null) {
        const r = window.__bridge.nextSendResult; window.__bridge.nextSendResult = null;
        return typeof r === 'function' ? r(msg) : r;
      }
      return { ok: true };
    },
    attachContext: async () => ({ ok: true }),
  };
})();
"""
            html_path = tmp_path / "sa.html"
            html_path.write_text(qc_mcp._build_app_html(cards_html, mock_bridge_js), encoding="utf-8")
            runner = tmp_path / "sa_e2e.mjs"
            runner.write_text(
                r"""
import { spawn } from "node:child_process";
import fs from "node:fs";
import { pathToFileURL } from "node:url";

const cfg = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const assert = (c, m) => { if (!c) throw new Error("ASSERT FAILED: " + m); };
const sleep = ms => new Promise(r => setTimeout(r, ms));

const proc = spawn(cfg.chromeBin, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--remote-debugging-port=0", `--user-data-dir=${cfg.profileDir}`, "about:blank",
], { stdio: ["ignore", "ignore", "pipe"] });

let ws;
try {
  const wsUrl = await new Promise((resolve, reject) => {
    let buf = "";
    const t = setTimeout(() => reject(new Error("timeout " + buf)), 15000);
    proc.stderr.on("data", d => {
      buf += d.toString("utf8");
      const m = buf.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) { clearTimeout(t); resolve(m[1]); }
    });
    proc.on("exit", code => { clearTimeout(t); reject(new Error("exit " + code + " " + buf)); });
  });
  ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let nextId = 0; const pending = new Map(); const errors = [];
  ws.onmessage = ev => {
    const m = JSON.parse(String(ev.data));
    if (m.id && pending.has(m.id)) {
      const { res, rej } = pending.get(m.id); pending.delete(m.id);
      if (m.error) rej(new Error(JSON.stringify(m.error))); else res(m.result);
    } else if (m.method === "Runtime.exceptionThrown") errors.push(m.params);
  };
  const send = (method, params = {}, sessionId) => new Promise((res, rej) => {
    const id = ++nextId; pending.set(id, { res, rej });
    ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
  });
  const { targetId } = await send("Target.createTarget", { url: pathToFileURL(cfg.htmlPath).href });
  const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
  await send("Runtime.enable", {}, sessionId);
  const evalJs = async expr => {
    const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }, sessionId);
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
    return r.result?.value;
  };
  for (let i = 0; i < 40; i++) {
    if (await evalJs("Boolean(window.__bridge)")) break;
    await sleep(50);
  }
  await evalJs(`window.__bridge.emitRound(${JSON.stringify(cfg.payload)})`);
  await sleep(150);

  // Verify escaping, labels, disabled Finish on empty, and zero options/timer
  const initState = await evalJs(`({
    hasScript: Boolean(document.querySelector('script[data-xss]')),
    h1: document.querySelector('h1')?.textContent,
    evidence: document.querySelector('.evidence')?.textContent,
    finishDisabled: document.querySelector('[data-act=finish]')?.disabled,
    optionCount: document.querySelectorAll('.option').length,
    tag: document.querySelector('.tag')?.textContent,
  })`);
  assert(!initState.hasScript, "XSS script injected");
  assert(initState.h1 === cfg.payload.plainQ, "escaped question not decoded in textContent: " + initState.h1);
  assert(initState.evidence.includes("What I checked") && initState.evidence.includes("Why I need your input"), "missing evidence/impact labels");
  assert(initState.finishDisabled === true, "Finish must start disabled when empty");
  assert(initState.optionCount === 0, "shortAnswer must render no option buttons");
  assert(initState.tag === "Factual answer", "unexpected tag: " + initState.tag);

  // Over 2,000 chars disables Finish and shows warning
  await evalJs(`(() => { const el = document.querySelector('.draft'); el.value = 'a'.repeat(2001); el.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  const over = await evalJs(`({ disabled: document.querySelector('[data-act=finish]')?.disabled, cue: document.querySelector('.cue')?.textContent })`);
  assert(over.disabled === true && over.cue.includes("2,000"), "2000-char guard failed: " + JSON.stringify(over));

  // Enter valid answer -> debounced draft save -> cancel send unlocks -> Finish sends exact format
  await evalJs(`(() => { const el = document.querySelector('.draft'); el.value = '  sb14  '; el.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  await sleep(250);
  const draftSaves = await evalJs(`window.__bridge.saved.length`);
  assert(draftSaves >= 1, "expected debounced draft save");

  await evalJs(`window.__bridge.nextSendResult = { cancelled: true }`);
  await evalJs(`document.querySelector('[data-act=finish]').click()`);
  await sleep(150);
  const afterCancel = await evalJs(`({
    savedCount: window.__bridge.saved.length,
    lastSaveLocked: window.__bridge.saved.at(-1)?.st?.privateContent?.locked,
    lastUnlockToken: window.__bridge.saved.at(-1)?.opts?.unlockToken,
    hasFinish: Boolean(document.querySelector('[data-act=finish]')),
    hint: document.querySelector('#hints')?.textContent,
  })`);
  assert(afterCancel.lastSaveLocked === false && Boolean(afterCancel.lastUnlockToken), "cancel must unlock with token: " + JSON.stringify(afterCancel));
  assert(afterCancel.hasFinish && afterCancel.hint.includes("Not sent"), "cancel must restore editable form: " + JSON.stringify(afterCancel));

  await evalJs(`window.__bridge.nextSendResult = { ok: true }`);
  await evalJs(`document.querySelector('[data-act=finish]').click()`);
  await sleep(150);
  const afterSend = await evalJs(`({
    sent: window.__bridge.sent.map(x => x.text),
    h1: document.querySelector('h1')?.textContent,
    lockSavedBeforeSend: window.__bridge.saved.some(s => s.st?.privateContent?.locked === true),
    hasFinish: Boolean(document.querySelector('[data-act=finish]')),
  })`);
  assert(afterSend.lockSavedBeforeSend, "must lock before send");
  assert(!afterSend.hasFinish && afterSend.h1 === "Answer · Read only", "must show read-only receipt after send");
  const expected = 'Question Cards · ' + cfg.payload.roundId + '\n1. ' + cfg.payload.plainQ + '\nFactual answer — "sb14"';
  assert(afterSend.sent.at(-1) === expected, `unexpected reply: ${JSON.stringify(afterSend.sent.at(-1))} vs ${JSON.stringify(expected)}`);

  // Reopen locked state restores read-only receipt immediately
  await evalJs(`window.__bridge.loadResult = { found: true, state: { modelContent: null, privateContent: { round: ${JSON.stringify(cfg.payload.roundId)}, version: ${JSON.stringify(cfg.payload.version)}, kind: 'short-answer', revision: 9, answer: 'sb14', locked: true } } }`);
  await evalJs(`window.__bridge.emitRound(${JSON.stringify(cfg.payload)})`);
  await sleep(150);
  const reopened = await evalJs(`document.querySelector('h1')?.textContent`);
  assert(reopened === "Answer · Read only", "locked reopen must render receipt: " + reopened);

  assert(errors.length === 0, "console/page errors: " + JSON.stringify(errors));
  console.log(JSON.stringify({ ok: true }));
} finally {
  try { ws?.close(); } catch {}
  try { proc.kill("SIGKILL"); } catch {}
}
""",
                encoding="utf-8",
            )
            profile_dir = tmp_path / "chrome-profile"
            profile_dir.mkdir()
            plain_q = 'Which alias? <script data-xss="1">alert(1)</script> & "q"'
            payload = {
                "roundId": "qc-fact-e2e",
                "kind": "short-answer",
                "schemaVersion": 2,
                "version": "v" * 64,
                "shortAnswer": __import__("html").escape(plain_q),
                "evidence": __import__("html").escape("Checked index & env."),
                "impact": __import__("html").escape("Needed for next step."),
                "brief": None,
                "questions": [],
                "comparisons": [],
                "showComparison": False,
                "review": None,
                "binding": "",
                "plainQ": plain_q,
            }
            cfg_path = tmp_path / "cfg.json"
            cfg_path.write_text(json.dumps({"chromeBin": chrome_bin, "htmlPath": str(html_path), "profileDir": str(profile_dir), "payload": payload}), encoding="utf-8")
            try:
                proc = subprocess.run([node_bin, str(runner), str(cfg_path)], capture_output=True, text=True, timeout=60)
                self.assertEqual(proc.returncode, 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
                self.assertEqual(json.loads(proc.stdout.strip()), {"ok": True})
            finally:
                remove_chrome_profile(profile_dir)

    def test_schema_version_and_structured_mcp_input_schema(self) -> None:
        """Verify Astra #9 strict schemaVersion 2 vs legacy v1 compat, pre-v2 persisted round reopen/review-return, and structured MCP inputSchema."""
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            client = StdioClient(MCP_SCRIPT, data_dir)
            try:
                # 1. Structured Draft-07/2020-12-safe inputSchema check
                tools = {t["name"]: t for t in client.call("tools/list")["result"]["tools"]}
                for name in ("present_question_cards", "open_question_cards_pane"):
                    schema = tools[name]["inputSchema"]
                    self.assertNotIn("required", schema)
                    props = schema["properties"]
                    self.assertEqual(props["schemaVersion"]["enum"], [1, 2])
                    self.assertEqual(props["brief"]["required"], ["goal", "plan"])
                    self.assertEqual(props["questions"]["items"]["minItems"], 3)
                    self.assertEqual(props["questions"]["items"]["maxItems"], 4)
                    self.assertEqual(props["comparisons"]["items"]["minItems"], 2)
                    self.assertEqual(props["comparisons"]["items"]["maxItems"], 2)
                    self.assertIn("compare", props["request"]["properties"])
                    self.assertIn("view", props["request"]["properties"])
                    self.assertIn("resume", props["request"]["properties"])
                    self.assertEqual(props["findings"]["minItems"], 3)
                    self.assertEqual(props["findings"]["maxItems"], 3)
                    self.assertIn("actualRoute", props)
                    self.assertIn("reviewerRef", props)

                # 2. Valid schemaVersion 2 (default on MCP) & 0-question proposal-only round
                res_v2 = client.call("tools/call", {"name": "present_question_cards", "arguments": sample_payload()})["result"]
                self.assertNotIn("isError", res_v2)
                sc_v2 = res_v2["structuredContent"]
                self.assertEqual(sc_v2["schemaVersion"], 2)
                standby = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {}})["result"]["structuredContent"]
                self.assertEqual(standby["schemaVersion"], 2)
                prop = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {"brief": {"goal": "Memo", "plan": "FYI"}, "questions": []},
                })["result"]
                self.assertNotIn("isError", prop)
                self.assertEqual(prop["structuredContent"]["schemaVersion"], 2)

                # 3. Strict v2 rejections on newly authored MCP rounds
                three_field = sample_payload()
                three_field["questions"][0] = three_field["questions"][0][:3]
                no_handling = sample_payload()
                del no_handling["questions"][0][3]["handling"]
                no_weights = sample_payload()
                del no_weights["questions"][0][3]["weights"]
                no_comp = sample_payload()
                del no_comp["questions"][0][3]["comparison"]
                del no_comp["questions"][0][3]["weights"]
                no_comparisons = sample_payload()
                del no_comparisons["comparisons"]
                no_brief = sample_payload()
                del no_brief["brief"]
                with_routine = sample_payload()
                del with_routine["questions"][0][3]["handling"]
                with_routine["questions"][0][3]["routine"] = True
                bad_sv_bool = {**sample_payload(), "schemaVersion": True}
                bad_sv_num = {**sample_payload(), "schemaVersion": 3}
                for label, bad_arg in (
                    ("3-field", three_field),
                    ("missing-handling", no_handling),
                    ("missing-weights", no_weights),
                    ("missing-comparison", no_comp),
                    ("missing-comparisons", no_comparisons),
                    ("missing-brief", no_brief),
                    ("deprecated-routine", with_routine),
                    ("bool-schemaVersion", bad_sv_bool),
                    ("unsupported-schemaVersion", bad_sv_num),
                ):
                    with self.subTest(case=label):
                        r = client.call("tools/call", {"name": "present_question_cards", "arguments": bad_arg})["result"]
                        self.assertIs(r.get("isError"), True, f"{label} must fail under default schemaVersion 2")

                # Mixed schemaVersion + reopen or review-return fails closed
                self.assertIs(client.call("tools/call", {
                    "name": "open_question_cards_pane",
                    "arguments": {"roundId": sc_v2["roundId"], "schemaVersion": 2},
                })["result"].get("isError"), True)
                self.assertIs(client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "schemaVersion": 2,
                        "request": {"round": sc_v2["roundId"], "version": sc_v2["version"], "index": 0, "answers": [0], "picked": [True], "scope": "answer", "mode": "forked"},
                        "findings": ["Obj", "Alt", "Assess"],
                    },
                })["result"].get("isError"), True)

                # 4. Explicit legacy schemaVersion 1 accepts 3-field rows
                legacy_create = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {**three_field, "schemaVersion": 1},
                })["result"]
                self.assertNotIn("isError", legacy_create)
                self.assertEqual(legacy_create["structuredContent"]["schemaVersion"], 1)

                # 5. Pre-v2 persisted round JSON (missing schemaVersion key, 3-field row) reopens & review-returns cleanly with unchanged SHA-256 version
                pre_rid = "qc-legacy000001"
                pre_path = data_dir / "question-cards" / "rounds" / f"{pre_rid}.json"
                pre_q = [[
                    "Mode", "Legacy?", [
                        ["A", "t", "p", "c", "e", "i", "r"],
                        ["B", "t", "p", "c", "e", "i", "r"],
                    ]
                ]]
                pre_brief = {"mode": "standard", "goal": "Old goal", "plan": "Old plan"}
                pre_ver = hashlib.sha256((json.dumps(pre_q) + json.dumps(pre_brief)).encode()).hexdigest()
                pre_path.write_text(json.dumps({
                    "roundId": pre_rid,
                    "version": pre_ver,
                    "brief": pre_brief,
                    "questions": pre_q,
                    "comparisons": [],
                    "showComparison": False,
                    "review": None,
                    "binding": "",
                }), encoding="utf-8")
                reopened_pre = client.call("tools/call", {"name": "open_question_cards_pane", "arguments": {"roundId": pre_rid}})["result"]
                self.assertNotIn("isError", reopened_pre)
                self.assertEqual(reopened_pre["structuredContent"]["schemaVersion"], 1)
                self.assertEqual(reopened_pre["structuredContent"]["version"], pre_ver)
                ret_pre = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": {"round": pre_rid, "version": pre_ver, "index": 0, "answers": [0], "picked": [True], "scope": "answer", "mode": "forked"},
                        "findings": ["Obj", "Alt", "Assess"],
                        "actualRoute": "same-chat",
                    },
                })["result"]
                self.assertNotIn("isError", ret_pre)
                self.assertEqual(ret_pre["structuredContent"]["schemaVersion"], 1)
                self.assertEqual(ret_pre["structuredContent"]["review"]["actualRoute"], "same-chat")
            finally:
                stderr = client.close()
            self.assertEqual(stderr, "")

    def test_visual_manifest_validation_and_codex_review_binding(self):
        def render(payload, path):
            return subprocess.run([sys.executable, "-B", str(RENDER_PY), str(path)],
                                  input=json.dumps(payload), capture_output=True, text=True)

        with tempfile.TemporaryDirectory() as tmp:
            frag = Path(tmp) / "visual-card.html"
            frame = png_frame(None, 0, caption="Preview <b>A & B</b>")
            raw = visual_payload(frame)
            result = render(raw, frag)
            self.assertEqual(result.returncode, 0, result.stderr)
            rendered = frag.read_text(encoding="utf-8")
            rid = re.search(r'<div id="(qc-[0-9a-f]{12})">', rendered)[1]
            version = re.search(r"^const version='([a-f0-9]{64})';$", rendered, re.M)[1]
            self.assertIn(frame["src"], rendered)
            self.assertNotIn(frame["caption"], rendered)
            request = {"round": rid, "version": version, "index": 0, "answers": [0],
                       "picked": [True], "scope": "answer", "mode": "forked"}

            def review():
                return subprocess.run([sys.executable, "-B", str(REVIEW_PY), str(frag)],
                                      input=json.dumps(request), capture_output=True, text=True)

            original_review = review()
            self.assertEqual(original_review.returncode, 0, original_review.stderr)
            self.assertEqual(json.loads(original_review.stdout)[0]["selection"], "Inline")
            self.assertNotIn(frame["src"], original_review.stdout)
            self.assertNotIn(frame["sha256"], original_review.stdout)

            replacement = png_frame(None, 255, caption=frame["caption"])
            frag.write_text(rendered.replace(frame["src"], replacement["src"])
                            .replace(frame["sha256"], replacement["sha256"]), encoding="utf-8")
            self.assertNotEqual(review().returncode, 0)
            # A replacement is a distinct immutable card. Never overwrite a presented source.
            frag = Path(tmp) / "replacement.html"
            changed = render(visual_payload(replacement), frag)
            self.assertEqual(changed.returncode, 0, changed.stderr)
            self.assertNotIn(f"const version='{version}';", frag.read_text(encoding="utf-8"))

            invalid = Path(tmp) / "invalid.html"
            svg = b'<svg xmlns="http://www.w3.org/2000/svg"/>'
            svg_b64 = base64.b64encode(svg).decode("ascii")
            svg_hash = hashlib.sha256(svg).hexdigest()
            for label, payload in (
                ("incorrect digest", visual_payload({**frame, "sha256": "0" * 64})),
                ("network source", visual_payload({**frame, "src": "https://example.invalid/preview.png"})),
                ("active source", visual_payload({**frame, "src": "data:image/svg+xml;base64," + svg_b64,
                                                   "sha256": svg_hash})),
                ("mismatched MIME", visual_payload({**frame, "src": "data:image/png;base64," + svg_b64,
                                                    "sha256": svg_hash})),
                ("noncanonical source", visual_payload({**frame, "src": frame["src"] + "\n"})),
                ("partial option coverage", visual_payload(frame, png_frame(0, 127))),
                ("boolean option index", visual_payload(png_frame(False, 20), png_frame(1, 40))),
                ("legacy schema", {**raw, "schemaVersion": 1}),
                ("automatic submit", {**raw, "brief": {**raw["brief"], "autoSubmit": True}}),
                ("implicit manual submit", {**raw, "brief": {"goal": "Compare", "plan": "Review"}}),
                ("provisional decision", {**raw, "questions": [[*raw["questions"][0][:3],
                     {**raw["questions"][0][3], "handling": "decide"}]]}),
            ):
                with self.subTest(case=label):
                    error = render(payload, invalid)
                    self.assertNotEqual(error.returncode, 0)
                    self.assertFalse(invalid.exists())

    def test_visual_mcp_round_trip_and_stale_visual_source(self):
        frames = (png_frame(None, 127), png_frame(0, 0), png_frame(1, 255))
        payload = visual_payload(*frames)
        visual = payload["questions"][0][3]["visual"]
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            client = StdioClient(MCP_SCRIPT, data_dir)

            def call(tool, args):
                return client.call("tools/call", {"name": tool, "arguments": args})["result"]

            try:
                created = call("present_question_cards", payload)
                self.assertNotIn("isError", created)
                fields = created["structuredContent"]
                self.assertEqual(fields["questions"][0][3]["visual"], visual)
                self.assertIs(fields["brief"]["autoSubmit"], False)
                rid, version = fields["roundId"], fields["version"]
                reopened = call("open_question_cards_pane", {"roundId": rid})
                self.assertEqual(reopened["structuredContent"], fields)

                pc = {"round": rid, "version": version, "revision": 1, "answers": [1], "picked": [True]}
                state = {"roundId": rid, "state": {"privateContent": pc}}
                saved = call("save_card_state", state)
                self.assertIs(saved["structuredContent"]["ok"], True)
                loaded = call("load_card_state", {"roundId": rid})["structuredContent"]
                self.assertEqual(loaded["state"]["privateContent"], pc)

                request = {"round": rid, "version": version, "index": 0, "answers": [1],
                           "picked": [True], "scope": "answer", "mode": "forked"}
                review = {"request": request, "findings": ["Objection", "Alternative", "Assessment"]}
                returned = call("present_question_cards", review)["structuredContent"]
                self.assertEqual(returned["questions"][0][3]["visual"], visual)
                self.assertEqual(returned["review"]["originVersion"], version)
                self.assertEqual(returned["version"], version)

                # An on-disk pixel substitution with its own valid digest must not inherit the bound version.
                stored = data_dir / "question-cards" / "rounds" / f"{rid}.json"
                document = json.loads(stored.read_text(encoding="utf-8"))
                document["questions"][0][3]["visual"]["frames"][1] = png_frame(0, 1)
                stored.write_text(json.dumps(document), encoding="utf-8")
                pc["revision"] += 1
                for tool, args in (("open_question_cards_pane", {"roundId": rid}),
                                   ("load_card_state", {"roundId": rid}),
                                   ("present_question_cards", review), ("save_card_state", state)):
                    with self.subTest(tool=tool):
                        self.assertIs(call(tool, args).get("isError"), True)
            finally:
                self.assertEqual(client.close(), "")

    def test_four_option_abcd_ties_neutral_brief_and_drawer_semantics(self):
        """OV-1 & OV-2: 2-4 options (ABCD), 4-option ties, neutral brief leak guard, compact 'D', and metadata-only drawer."""
        def make_4opt_payload(*, weights=None, strength="Narrow", mode="standard", auto_submit=False):
            return {
                "schemaVersion": 2,
                "brief": {
                    "mode": mode,
                    "goal": "Pick the rollout plan",
                    "plan": "Execute one verified plan",
                    "autoSubmit": auto_submit,
                },
                "questions": [[
                    "Rollout",
                    "Which complete plan should we run?",
                    [
                        ["Run X then Y", "Clears both in order.", "Zero leftovers", "Longer single goal", "Ships both cleanly", "Order matters for risk", "You want a checkpoint after X"],
                        ["Run X only", "Fast single slice.", "Low blast radius", "Defers Y", "Ships X today", "Clears urgent fix", "Y blocks another team today"],
                        ["Run Y only", "Skips X.", "Immediate Y value", "Leaves X open", "Ships Y today", "Focuses on Y", "X risk cannot wait"],
                        ["Defer both", "No changes now.", "Zero risk", "No progress", "Keeps current state", "Gives testing time", "Either item is urgent"],
                    ],
                    {
                        "handling": "ask",
                        "basis": "Sequencing X before Y delivers both safely.",
                        "source": "docs/plan.md#rollout",
                        "destination": "docs/decisions.md",
                        "weights": weights or [45, 30, 15, 10],
                        "comparison": {
                            "strength": strength,
                            "priority": "Safety before breadth",
                            "confidence": "High",
                            "evidence": "Direct code review confirmed both paths.",
                            "options": [
                                ["Strong", "you want both shipped in one pass"],
                                ["Strong", "you prefer a short checkpoint after X"],
                                ["Moderate", "Y is urgent today"],
                                ["Conditional", "you want to pause before editing"],
                            ],
                        },
                    },
                ]],
                "comparisons": [[3, "Deferring both avoids churn if you want to validate current state first."]],
            }

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            # 1. render.py validation for 4-option payloads, ties, and 5-option rejection
            valid_cases = (
                ("normal-4opt", [45, 30, 15, 10], "Narrow"),
                ("tie-4way", [25, 25, 25, 25], "Tie"),
                ("tie-3way-of-4", [30, 30, 30, 10], "Tie"),
                ("tie-3way-rounded-of-4", [34, 33, 33, 0], "Tie"),
                ("tie-3way-rounded-of-4-mid-zero", [34, 33, 0, 33], "Tie"),
            )
            for label, w, s in valid_cases:
                with self.subTest(valid=label):
                    out_html = Path(tmp) / f"{label}.html"
                    proc = subprocess.run(
                        [sys.executable, "-B", str(RENDER_PY), "--strict", str(out_html)],
                        input=json.dumps(make_4opt_payload(weights=w, strength=s)),
                        text=True, capture_output=True, check=False,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    frag = out_html.read_text(encoding="utf-8")
                    self.assertIn("const letters='ABCD';", frag)

            # Reject [50, 49, 1] as Tie (not a real tie) and reject 5 options
            bad_tie = make_4opt_payload(weights=[50, 49, 1, 0], strength="Tie")
            proc_bad_tie = subprocess.run(
                [sys.executable, "-B", str(RENDER_PY), "--strict", str(Path(tmp) / "bad-tie.html")],
                input=json.dumps(bad_tie), text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(proc_bad_tie.returncode, 0)

            five_opt = make_4opt_payload()
            five_opt["questions"][0][2].append(["Option E", "t", "p", "c", "e", "i", "r"])
            five_opt["questions"][0][3]["weights"] = [40, 20, 15, 15, 10]
            five_opt["questions"][0][3]["comparison"]["options"].append(["Conditional", "extra"])
            proc_five = subprocess.run(
                [sys.executable, "-B", str(RENDER_PY), "--strict", str(Path(tmp) / "five-opt.html")],
                input=json.dumps(five_opt), text=True, capture_output=True, check=False,
            )
            self.assertNotEqual(proc_five.returncode, 0)
            self.assertIn("2–4 options", proc_five.stderr)

            # 2. MCP server 4-option round + review return on option D (index 3) + neutral brief leak check
            client = StdioClient(MCP_SCRIPT, data_dir)
            try:
                client.call("initialize", {"protocolVersion": "2025-11-25"})
                client.notify("notifications/initialized")
                created = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": make_4opt_payload(),
                })["result"]
                self.assertNotIn("isError", created)
                sc = created["structuredContent"]
                rid = sc["roundId"]
                ver = sc["version"]
                round_file = data_dir / "question-cards" / "rounds" / f"{rid}.json"

                req_snap = {
                    "round": rid, "version": ver, "index": 0, "answers": [3],
                    "picked": [True], "scope": "answer", "mode": "independent",
                    "view": {"preview": [3], "drafts": [""], "skipped": [False], "docsOpen": False, "writing": False},
                }
                brief_proc = subprocess.run(
                    [sys.executable, "-B", str(REVIEW_PY), str(round_file)],
                    input=json.dumps(req_snap), text=True, capture_output=True, check=True,
                )
                brief_items = json.loads(brief_proc.stdout)
                self.assertEqual(len(brief_items), 1)
                self.assertEqual(brief_items[0]["selection"], "Defer both")
                self.assertEqual(len(brief_items[0]["alternatives"]), 4)
                for forbidden in ("weights", "basis", "comparison", "comparisons", "plan", "destination"):
                    self.assertNotIn(forbidden, brief_items[0])

                # Return review recommending option D (afterReview: 3)
                ret = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": req_snap,
                        "findings": ["Objection D", "Alternative D", "Assessment D"],
                        "afterReview": 3,
                        "actualRoute": "independent",
                    },
                })["result"]
                self.assertNotIn("isError", ret)
                self.assertEqual(ret["structuredContent"]["review"]["afterReview"], 3)
                self.assertNotIn("originModified", ret["structuredContent"]["review"])

                # 3. Chrome CDP behavioral verification for 4-option ABCD, compact 'D', drawer toggle/countdown/lock, Grill with Docs .record, and 0-question finish
                require_e2e = os.environ.get("REQUIRE_BROWSER_E2E") == "1"
                chrome_candidates = [
                    os.environ.get("CHROME_EXECUTABLE_PATH"),
                    os.environ.get("BROWSER_EXECUTABLE_PATH"),
                    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                    shutil.which("google-chrome"),
                    shutil.which("chromium"),
                    shutil.which("chromium-browser"),
                ]
                chrome = next((c for c in chrome_candidates if c and Path(c).is_file() and os.access(c, os.X_OK)), None)
                if not chrome:
                    if require_e2e:
                        self.fail("REQUIRE_BROWSER_E2E=1 set, but no Chrome/Chromium executable was found")
                    self.skipTest("Chrome/Chromium executable not installed")

                html_4 = Path(tmp) / "four-opt-live.html"
                subprocess.run(
                    [sys.executable, "-B", str(RENDER_PY), "--strict", str(html_4)],
                    input=json.dumps(make_4opt_payload(mode="grill-with-docs", auto_submit=True)),
                    text=True, capture_output=True, check=True,
                )
                frag_4 = html_4.read_text(encoding="utf-8")
                rid_m = re.search(r'<div id="(qc-[0-9a-f]+)">', frag_4)
                self.assertIsNotNone(rid_m)
                frag_rid = rid_m.group(1)
                page_html = Path(tmp) / "four-opt-page.html"
                page_html.write_text(
                    "<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'></head>"
                    "<body style='margin:0;padding:12px'>" + frag_4 + "</body></html>",
                    encoding="utf-8",
                )

                # 41-question 4-option round to force compact() reply encoding (tests letters='ABCD' vs silent 'D' drop)
                q41_payload = make_4opt_payload()
                base_q = q41_payload["questions"][0]
                q41_payload["questions"] = [
                    [f"Q{k+1}", f"Decision {k+1}?", base_q[2], base_q[3]] for k in range(41)
                ]
                q41_payload["comparisons"] = [[3, f"Case for D on Q{k+1}."] for k in range(41)]
                html_41 = Path(tmp) / "four-opt-41.html"
                subprocess.run(
                    [sys.executable, "-B", str(RENDER_PY), "--strict", str(html_41)],
                    input=json.dumps(q41_payload),
                    text=True, capture_output=True, check=True,
                )
                page_41 = Path(tmp) / "four-opt-41-page.html"
                page_41.write_text(
                    "<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'></head>"
                    "<body style='margin:0;padding:12px'>" + html_41.read_text(encoding="utf-8") + "</body></html>",
                    encoding="utf-8",
                )

                # 0-question proposal-only round (legacy v1 supports count === 0 finish() brief unwrapped)
                html_0 = Path(tmp) / "zero-q.html"
                subprocess.run(
                    [sys.executable, "-B", str(RENDER_PY), str(html_0)],
                    input=json.dumps({"brief": {"mode": "standard", "goal": "No open questions", "plan": "Proceed directly"}, "questions": []}),
                    text=True, capture_output=True, check=True,
                )
                page_0 = Path(tmp) / "zero-q-page.html"
                page_0.write_text(
                    "<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'></head>"
                    "<body style='margin:0;padding:12px'>" + html_0.read_text(encoding="utf-8") + "</body></html>",
                    encoding="utf-8",
                )

                # Antigravity host-bridge page to verify delayed toggle during pending/forceLock and <details open> hydration
                spec = importlib.util.spec_from_file_location("qc_mcp_mod_4opt", str(MCP_SCRIPT))
                assert spec is not None and spec.loader is not None
                qc_mcp_4 = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(qc_mcp_4)
                cards_html_src = (ROOT / "skills" / "question-cards" / "assets" / "cards.html").read_text(encoding="utf-8")
                ag_bridge_js = r"""
(() => {
  const listeners = { round: [], error: [] };
  window.__ag = { saves: [], sent: [], loadResult: { found: false }, saveGate: null, emitRound(p) { listeners.round.forEach(f => f(p)); } };
  window.__qcHostBridge = {
    canSend: () => true, canContext: () => true,
    onRound: fn => listeners.round.push(fn), onError: fn => listeners.error.push(fn),
    loadState: async () => window.__ag.loadResult,
    saveState: async (rid, st, opts) => {
      window.__ag.saves.push({ rid, st: structuredClone(st), opts });
      if (window.__ag.saveGate) { const p = window.__ag.saveGate; window.__ag.saveGate = null; await p; }
      return { ok: true };
    },
    sendMessage: async (m) => { window.__ag.sent.push(m); return { ok: true }; },
    attachContext: async () => ({ ok: true }),
  };
})();
"""
                page_ag = Path(tmp) / "four-opt-ag.html"
                page_ag.write_text(qc_mcp_4._build_app_html(cards_html_src, ag_bridge_js), encoding="utf-8")

                driver = Path(tmp) / "abcd_driver.mjs"
                driver.write_text(r"""
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const cfg = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
class CDP {
  constructor(ws) { this.ws = ws; this.id = 0; this.pending = new Map();
    ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && this.pending.has(m.id)) { const p = this.pending.get(m.id); this.pending.delete(m.id); m.error ? p.reject(new Error(m.error.message)) : p.resolve(m.result); } };
  }
  send(method, params = {}, sessionId = undefined) {
    return new Promise((resolve, reject) => {
      const id = ++this.id; this.pending.set(id, { resolve, reject });
      const msg = { id, method, params }; if (sessionId) msg.sessionId = sessionId;
      this.ws.send(JSON.stringify(msg));
    });
  }
}
async function evalJson(cdp, sid, fn) {
  const r = await cdp.send('Runtime.evaluate', { expression: `(${fn})()`, returnByValue: true, awaitPromise: true, userGesture: true }, sid);
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.text || JSON.stringify(r.exceptionDetails));
  return r.result.value;
}
const ver = await (await fetch(`http://127.0.0.1:${cfg.port}/json/version`)).json();
const ws = new WebSocket(ver.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
const cdp = new CDP(ws);
const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
const { sessionId: sid } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
await cdp.send('Page.enable', {}, sid);
await cdp.send('Runtime.enable', {}, sid);
await cdp.send('Page.addScriptToEvaluateOnNewDocument', {
  source: `
    window.__saves = [];
    window.__sent = [];
    window.openai = {
      setWidgetState(st) { window.__saves.push(structuredClone(st)); return true; },
      async sendFollowUpMessage(m) { window.__sent.push(m); return true; },
    };
  `
}, sid);
await cdp.send('Page.navigate', { url: pathToFileURL(cfg.pageHtml).href }, sid);
await new Promise(r => setTimeout(r, 250));

// 1. Check 4-option layout at 720, 591, 360, 320 (no overflow, Case for D, .record outside <details>)
for (const w of [720, 591, 360, 320]) {
  await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: 1400, deviceScaleFactor: 2, mobile: w <= 590 }, sid);
  await new Promise(r => setTimeout(r, 50));
  const check = await evalJson(cdp, sid, () => {
    const root = document.querySelector('[id^="qc-"]');
    const scrollW = Math.ceil(Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
    const opts = [...root.querySelectorAll('.options button')];
    const letters = opts.map(b => b.querySelector('i').textContent.trim());
    const againstText = root.querySelector('.against')?.textContent || '';
    const drawer = root.querySelector('details.metaDrawer');
    const record = root.querySelector('.record');
    const toggle = root.querySelector('.analysisToggle');
    const collapsedInitial = toggle?.getAttribute('aria-expanded') === 'false' && !root.querySelector('.analysis');
    toggle.click();
    const expandedRows = root.querySelectorAll('.analysisRow').length;
    const expandedScrollW = Math.ceil(Math.max(document.documentElement.scrollWidth, document.body.scrollWidth));
    root.querySelector('.analysisToggle').click();
    return {
      innerWidth: window.innerWidth, scrollW, expandedScrollW, letters, againstText,
      drawerOpen: drawer?.open, drawerHasRecord: Boolean(drawer?.querySelector('.record')),
      recordOutside: Boolean(record && !drawer?.contains(record)),
      collapsedInitial, expandedRows,
    };
  });
  assert.ok(check.scrollW <= check.innerWidth, `4-opt overflow at ${w}px: ${check.scrollW} > ${check.innerWidth}`);
  assert.ok(check.expandedScrollW <= check.innerWidth, `4-opt expanded analysis overflow at ${w}px: ${check.expandedScrollW} > ${check.innerWidth}`);
  assert.deepEqual(check.letters, ['A', 'B', 'C', 'D']);
  assert.ok(check.againstText.includes('Case for D'), `Missing Case for D: ${check.againstText}`);
  assert.equal(check.drawerOpen, false);
  assert.equal(check.drawerHasRecord, false);
  assert.equal(check.recordOutside, true);
  assert.equal(check.collapsedInitial, true);
  assert.equal(check.expandedRows, 4);
}

// Recommendation, local selection and the pending confirmation are independent.
const selectionStates = await evalJson(cdp, sid, () => {
  const root = document.querySelector('[id^="qc-"]');
  const read = () => ({
    status: root.querySelector('.answerStatus > span').textContent,
    pressed: [...root.querySelectorAll('.option[aria-pressed="true"]')].map(b => b.dataset.act),
    confirm: root.querySelector('[data-act="next"]').textContent,
  });
  const initial = read();
  root.querySelector('[data-act="pick3"]').click();
  document.dispatchEvent(new KeyboardEvent('keydown', {key:'ArrowDown', bubbles:true}));
  const previewA = read();
  document.dispatchEvent(new KeyboardEvent('keydown', {key:'ArrowDown', bubbles:true}));
  const previewB = read();
  return {initial, previewA, previewB};
});
assert.deepEqual(selectionStates.initial.pressed, []);
assert.match(selectionStates.initial.status, /None selected/);
assert.match(selectionStates.initial.confirm, /with A$/);
for (const [state, letter] of [[selectionStates.previewA, 'A'], [selectionStates.previewB, 'B']]) {
  assert.deepEqual(state.pressed, ['pick3']);
  assert.match(state.status, /Selected D/);
  assert.ok(state.confirm.endsWith('with ' + letter));
}

// 2. Live .record update on draft input + selecting D
await cdp.send('Emulation.setDeviceMetricsOverride', { width: 720, height: 1400, deviceScaleFactor: 2, mobile: false }, sid);
const liveCheck = await evalJson(cdp, sid, () => {
  const root = document.querySelector('[id^="qc-"]');
  root.querySelector('[data-act="pick3"]').click();
  const pickedD = root.querySelector('[data-act="pick3"]').classList.contains('chosen');
  document.dispatchEvent(new KeyboardEvent('keydown', {key:'ArrowDown', bubbles:true}));
  document.dispatchEvent(new KeyboardEvent('keydown', {key:'ArrowDown', bubbles:true}));
  const say = root.querySelector('#say');
  const previewAnnouncement = say.textContent;
  const draft = root.querySelector('.draft');
  const type = value => {
    draft.value = value;
    draft.dispatchEvent(new Event('input', { bubbles:true }));
  };
  type('Custom D refinement');
  const recAfterDraft = root.querySelector('.record').textContent;
  const pressedAfterDraft = root.querySelector('[data-act="pick3"]').getAttribute('aria-pressed');
  const draftAction = root.querySelector('[data-act="next"]').textContent;
  const draftAnnouncement = say.textContent;
  const observer = new MutationObserver(() => {});
  observer.observe(say, {childList:true, subtree:true, characterData:true});
  type('Custom D refinement!');
  const repeatedAnnouncements = observer.takeRecords().length;
  observer.disconnect();
  type('');
  root.querySelector('[data-act="next"]').click();
  const refused = say.textContent;
  const visiblyRefused = root.querySelector('.cue').textContent;
  const stillPressed = root.querySelector('[data-act="pick3"]').getAttribute('aria-pressed');
  type('Replacement');
  const recovered = say.textContent;
  const visibleRecovery = root.querySelector('.cue').textContent;
  root.querySelector('[data-act="next"]').click();
  const customSelected = root.querySelector('.answerStatus').textContent;
  root.querySelector('[data-act="cancel"]').click();
  const sent = window.__sent.length;
  root.querySelector('[data-act="pick3"]').click();
  return {pickedD, recAfterDraft, pressedAfterDraft, draftAction, previewAnnouncement,
    draftAnnouncement, repeatedAnnouncements, refused, visiblyRefused, stillPressed,
    recovered, visibleRecovery, customSelected, sent};
});
assert.equal(liveCheck.pickedD, true);
assert.equal(liveCheck.pressedAfterDraft, 'true', 'Typing must preserve the confirmed option');
assert.match(liveCheck.draftAction, /with draft$/);
assert.match(liveCheck.previewAnnouncement, /Selected D.*Previewing B/);
assert.match(liveCheck.draftAnnouncement, /Selected D.*Finish uses your draft/);
assert.equal(liveCheck.repeatedAnnouncements, 0);
assert.match(liveCheck.refused, /Selected D.*No answer confirmed/);
assert.match(liveCheck.visiblyRefused, /No answer confirmed/);
assert.equal(liveCheck.stillPressed, 'true');
assert.match(liveCheck.recovered, /Selected D.*Finish uses your draft/);
assert.match(liveCheck.visibleRecovery, /Finish uses your draft/);
assert.match(liveCheck.customSelected, /Selected Custom/);
assert.equal(liveCheck.sent, 0);
assert.ok(liveCheck.recAfterDraft.includes('Your draft'), `Live .record did not update: ${liveCheck.recAfterDraft}`);

// 3. Toggle drawer persists docsOpen=true across rerender without duplicate save
const drawerCheck = await evalJson(cdp, sid, async () => {
  const root = document.querySelector('[id^="qc-"]');
  const savesBefore = window.__saves.length;
  const drawer = root.querySelector('details.metaDrawer');
  drawer.querySelector('summary').focus();
  drawer.open = true;
  drawer.dispatchEvent(new Event('toggle'));
  await new Promise(r => setTimeout(r, 30));
  const savesAfterOpen = window.__saves.length;
  const docsOpenSaved = window.__saves.at(-1)?.privateContent?.view?.docsOpen;
  root.querySelector('[data-act="pick3"]').click();
  await new Promise(r => setTimeout(r, 30));
  const stillOpenAfterRerender = root.querySelector('details.metaDrawer').open;
  return { savesDelta: savesAfterOpen - savesBefore, docsOpenSaved, stillOpenAfterRerender };
});
assert.equal(drawerCheck.savesDelta, 1, `Expected single save on drawer toggle, got ${drawerCheck.savesDelta}`);
assert.equal(drawerCheck.docsOpenSaved, true);
assert.equal(drawerCheck.stillOpenAfterRerender, true);

// 4. Countdown cancels on Enter on summary, and receipt has zero <details>
const finishCheck = await evalJson(cdp, sid, async () => {
  const root = document.querySelector('[id^="qc-"]');
  const drawer = root.querySelector('details.metaDrawer');
  drawer.open = false;
  drawer.dispatchEvent(new Event('toggle'));
  await new Promise(r => setTimeout(r, 20));
  root.querySelector('[data-act="next"]').click(); // starts 2.25s countdown on Codex
  const timerStarted = Boolean(root.querySelector('.timer'));
  const sum = root.querySelector('details.metaDrawer > summary');
  sum.focus();
  sum.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
  const timerCanceledOnEnter = !root.querySelector('.timer');
  root.querySelector('[data-act="next"]').click();
  await new Promise(r => setTimeout(r, 2500));
  const receiptHtml = root.querySelector('#app').innerHTML;
  return {
    timerStarted, timerCanceledOnEnter,
    sentCount: window.__sent.length,
    sentPrompt: window.__sent[0]?.prompt || '',
    receiptHasDetails: /<details|<summary/i.test(receiptHtml),
  };
});
assert.equal(finishCheck.timerStarted, true);
assert.equal(finishCheck.timerCanceledOnEnter, true);
assert.equal(finishCheck.sentCount, 1);
assert.ok(finishCheck.sentPrompt.includes('Defer both'), `Prompt missing option D label: ${finishCheck.sentPrompt}`);
assert.equal(finishCheck.receiptHasDetails, false, 'Receipt must not contain <details> or <summary>');

// 5. 41-question compact() encoding proves index 3 -> 'D' (catches letters='ABC' silent drop) AND count>0 finish() wraps metadata in .metaDrawer
await cdp.send('Page.navigate', { url: pathToFileURL(cfg.page41).href }, sid);
await new Promise(r => setTimeout(r, 250));
const compactCheck = await evalJson(cdp, sid, async () => {
  const root = document.querySelector('[id^="qc-"]');
  root.querySelector('[data-act="pick3"]').click(); // Q1 = D (index 3)
  root.querySelector('[data-act="next"]').click();  // advance to Q2
  root.querySelector('[data-act="pick0"]').click(); // Q2 = A (index 0)
  const sel = root.querySelector('select');
  sel.value = '40';
  sel.dispatchEvent(new Event('change', { bubbles: true })); // jump to Q41 (last question)
  root.querySelector('[data-act="summary"]').click();
  await new Promise(r => setTimeout(r, 30));
  const lastState = window.__saves.at(-1);
  return {
    summaryHasDrawer: Boolean(root.querySelector('details.metaDrawer')),
    summaryDrawerOpen: root.querySelector('details.metaDrawer')?.open ?? null,
    answerLetters: lastState?.modelContent?.answerLetters || null,
  };
});
assert.equal(compactCheck.summaryHasDrawer, true, 'count>0 summary finish() must wrap context in .metaDrawer');
assert.equal(compactCheck.summaryDrawerOpen, false, 'summary .metaDrawer must start closed');
assert.equal(typeof compactCheck.answerLetters, 'string', `Expected compact() answerLetters on 41-question round: ${JSON.stringify(compactCheck)}`);
assert.equal(compactCheck.answerLetters.length, 41, `Expected 41 answerLetters, got ${compactCheck.answerLetters.length}`);
assert.equal(compactCheck.answerLetters.slice(0, 2), 'DA', `Expected Q1=D Q2=A, got ${compactCheck.answerLetters.slice(0, 4)}`);

// 6. 0-question finish() keeps brief.goal and brief.plan visible outside <details>
await cdp.send('Page.navigate', { url: pathToFileURL(cfg.page0).href }, sid);
await new Promise(r => setTimeout(r, 200));
const zeroCheck = await evalJson(cdp, sid, () => {
  const root = document.querySelector('[id^="qc-"]');
  return {
    detailsCount: root.querySelectorAll('details').length,
    text: root.querySelector('#app').textContent,
  };
});
assert.equal(zeroCheck.detailsCount, 0, '0-question proposal-only finish() must not collapse brief into <details>');
assert.ok(zeroCheck.text.includes('No open questions') && zeroCheck.text.includes('Proceed directly'));

// 7. Antigravity host bridge: <details open> hydration fires 0 spurious saves, and delayed toggle during pending forceLock does not queue a second save or abort send
await cdp.send('Page.navigate', { url: pathToFileURL(cfg.pageAg).href }, sid);
await new Promise(r => setTimeout(r, 200));
const agCheck = await evalJson(cdp, sid, async () => {
  const round = {
    roundId: 'qc-4optlock0001', version: 'b'.repeat(64),
    brief: { mode: 'standard', goal: 'Test lock guard', plan: 'Verify delayed toggle' },
    questions: [[
      'Choice', 'Pick one?',
      [
        ['Opt A', 't', 'p', 'c', 'e', 'i', 'r'],
        ['Opt B', 't', 'p', 'c', 'e', 'i', 'r'],
        ['Opt C', 't', 'p', 'c', 'e', 'i', 'r'],
        ['Opt D', 't', 'p', 'c', 'e', 'i', 'r'],
      ],
      {
        handling: 'ask', basis: 'Basis', weights: [40, 30, 20, 10],
        comparison: { strength: 'Narrow', priority: 'P', confidence: 'High', evidence: 'E', options: [['Strong', 'a'], ['Moderate', 'b'], ['Moderate', 'c'], ['Conditional', 'd']] },
      },
    ]],
    comparisons: [[3, 'Case for D']], showComparison: false,
  };
  window.__ag.loadResult = {
    found: true,
    state: {
      privateContent: {
        round: 'qc-4optlock0001', version: 'b'.repeat(64), revision: 2,
        docs: false, expanded: false, separate: false, returnDeep: false,
        custom: [''], editing: false, returnTo: 0, returnDone: false,
        picked: [true], answers: [3], q: 0, mode: 'forked', compare: false, manual: true, deep: false, done: false,
        view: { preview: [3], drafts: [''], skipped: [false], docsOpen: true, writing: false },
      },
    },
  };
  window.__ag.emitRound(round);
  await new Promise(r => setTimeout(r, 80));
  const savesAfterHydrate = window.__ag.saves.length;
  const hydratedOpen = document.querySelector('details.metaDrawer')?.open;

  // Hold forceLock save open while firing a delayed toggle on .metaDrawer
  let releaseLock;
  window.__ag.saveGate = new Promise(res => { releaseLock = res; });
  document.querySelector('[data-act="next"]').click(); // Antigravity Finish -> forceLock save
  await new Promise(r => setTimeout(r, 20));
  const drawer = document.querySelector('details.metaDrawer');
  drawer.open = false;
  drawer.dispatchEvent(new Event('toggle'));
  await new Promise(r => setTimeout(r, 20));
  const savesMidLock = window.__ag.saves.length;
  releaseLock();
  await new Promise(r => setTimeout(r, 80));
  return {
    savesAfterHydrate, hydratedOpen, savesMidLock,
    savesAfterLock: window.__ag.saves.length,
    sentCount: window.__ag.sent.length,
    sentText: window.__ag.sent[0]?.text || '',
  };
});
assert.equal(agCheck.hydratedOpen, true, 'Restored docsOpen:true should open .metaDrawer');
assert.equal(agCheck.savesAfterHydrate, 0, `Hydrating <details open> must not trigger spurious saveState, got ${agCheck.savesAfterHydrate}`);
assert.equal(agCheck.savesMidLock, 1, `Delayed toggle during pending forceLock must not enqueue extra saveState, got ${agCheck.savesMidLock}`);
assert.equal(agCheck.savesAfterLock, 1, `Expected only the single forceLock save, got ${agCheck.savesAfterLock}`);
assert.equal(agCheck.sentCount, 1, 'forceLock send must complete cleanly');
assert.ok(agCheck.sentText.includes('Opt D'), `Expected Opt D in Antigravity reply: ${agCheck.sentText}`);

ws.close();
console.log('ABCD_DRAWER_E2E_OK');
""", encoding="utf-8")
                profile = Path(tmp) / "chrome-prof"
                xdg = Path(tmp) / "xdg"
                profile.mkdir(); xdg.mkdir()
                proc_chrome = subprocess.Popen(
                    [chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
                     "--remote-debugging-port=0", f"--user-data-dir={profile}", "about:blank"],
                    stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True,
                    env={**os.environ, "XDG_CONFIG_HOME": str(xdg), "XDG_CACHE_HOME": str(xdg), "XDG_DATA_HOME": str(xdg)},
                )
                try:
                    port = None
                    deadline = time.monotonic() + 15
                    while time.monotonic() < deadline:
                        line = proc_chrome.stderr.readline()
                        if not line:
                            break
                        pm = re.search(r"ws://127\.0\.0\.1:(\d+)/", line)
                        if pm:
                            port = int(pm.group(1))
                            break
                    self.assertIsNotNone(port, "Chrome debugging port did not appear")
                    cfg_path = Path(tmp) / "cfg.json"
                    cfg_path.write_text(json.dumps({
                        "port": port,
                        "pageHtml": str(page_html),
                        "page41": str(page_41),
                        "page0": str(page_0),
                        "pageAg": str(page_ag),
                        "rid": frag_rid,
                    }), encoding="utf-8")
                    run_d = subprocess.run(["node", str(driver), str(cfg_path)], capture_output=True, text=True, timeout=45, check=False)
                    self.assertEqual(run_d.returncode, 0, run_d.stdout + run_d.stderr)
                    self.assertIn("ABCD_DRAWER_E2E_OK", run_d.stdout)
                finally:
                    if proc_chrome.stderr:
                        proc_chrome.stderr.close()
                    proc_chrome.terminate()
                    try:
                        proc_chrome.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc_chrome.kill()
                        proc_chrome.wait(timeout=5)
                    remove_chrome_profile(profile)
            finally:
                stderr = client.close()
            self.assertEqual(stderr, "")


ROUTE = ROOT / "skills/question-cards/scripts/route.py"
sys.path.insert(0, str(ROUTE.parent))
spec = importlib.util.spec_from_file_location("question_cards_route", ROUTE)
route = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(route)


def decision(index, state, name):
    return {"id": name, "plan": "docs/plan.md#" + name, "revision": "rev-7",
            "scope": "synthetic walkthrough", "actor": "administrator", "target": "test workspace",
            "effects": "discard one synthetic draft", "authority": "current", "state": state, "index": index}


def row(title):
    options = [["Proceed", "Do scoped action.", "Keeps moving.", "One synthetic effect.", "Proceed.", "Fast.", "If intended."],
               ["Keep", "Preserve draft.", "Avoids discard.", "Pause.", "Keep.", "Safe.", "If preservation matters."]]
    meta = {"handling": "ask", "basis": "Plan leaves this open.", "weights": [60, 40],
            "comparison": {"strength": "Narrow", "priority": "walkthrough", "confidence": "Medium",
                           "evidence": "Synthetic only.", "options": [["Strong", "planned path"], ["Moderate", "preservation"]]}}
    return [title, title + "?", options, meta]


def round_payload(*titles):
    return {"schemaVersion": 2, "brief": {"goal": "Resume walkthrough", "plan": "Check current plan",
            "mode": "grill-with-docs", "autoSubmit": False}, "questions": [row(t) for t in titles],
            "comparisons": [[1, "Preserve the draft if authority is not current."] for _ in titles]}


class RouteTests(unittest.TestCase):
    def test_live_goal_first_interface(self):
        data = round_payload("Same", "Pending", "Assume", "Same", "Done", "Unknown", "Old")
        data["questions"][2][3]["handling"] = "disclose"
        states = ["new", "pending", "new", "new", "confirmed", "uncertain", "superseded"]
        payload = self.payload(data, *(decision(i, state, f"D{i}") for i, state in enumerate(states)))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unused.html"
            def first(value, *flags, ok=True):
                result = subprocess.run([sys.executable, "-B", str(ROUTE), "--live-goal", *flags, str(path)],
                                        input=value if isinstance(value, str) else json.dumps(value),
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, ok, result.stderr)
                self.assertFalse(path.exists())
                return result.stdout

            packet = json.loads(first(payload))
            self.assertEqual([(b["id"], b["sourceIndex"], b["questionIndex"]) for b in packet["bindings"]],
                             [("D0", 0, 0), ("D3", 3, 1)])
            native = packet["request_user_input_async"]
            self.assertEqual(set(native), {"questions"})
            a, b = native["questions"]
            self.assertEqual(set(b), {"title", "options"})
            self.assertNotEqual(a["title"], b["title"])
            for key in ("revision", "actor", "target", "scope", "effects", "authority"):
                self.assertIn(payload["decisions"][3][key], b["title"])
            self.assertEqual(b["options"], ["A. Proceed — Proceed.", "B. Keep — Keep."])
            self.assertIn("Use chat", first(payload, "--text"))
            payload["decisions"][3]["state"] = "confirmed"
            payload["decisions"][0]["state"] = "uncertain"
            self.assertNotIn("request_user_input_async", json.loads(first(payload)))
            fact = {"shortAnswer": "Which provider?", "evidence": "Checked plan.", "impact": "Live trial."}
            item, = json.loads(first(fact, "--unavailable"))["request_user_input_async"]["questions"]
            self.assertEqual(set(item), {"title"})
            self.assertIn("Live trial.", item["title"])
            self.assertNotIn("request_user_input_async", first(fact, "--state", "pending"))
            bad = round_payload("Bad")
            first(dict(bad, confirmed=[]), ok=False)
            bad["brief"]["autoSubmit"] = True
            first(bad, ok=False)
            first('{"shortAnswer":"one","shortAnswer":"two","evidence":"x","impact":"y"}', ok=False)

    def setUp(self):
        self.calls = []

    def present(self, payload):
        self.calls.append(payload)
        return "VISUALIZE"

    def payload(self, round_, *states):
        rows, comparisons = round_.pop("questions"), round_.pop("comparisons")
        for item in states:
            index = item.pop("index")
            item.update(question=rows[index], comparison=comparisons[index])
        return {"round": round_, "decisions": list(states)}

    def test_pending_destructive_approval_is_not_resent_after_resume(self):
        payload = self.payload(round_payload("Discard synthetic draft"), decision(0, "pending", "D-discard"))
        result = route.dispatch(payload, self.present)
        self.assertIn("No new decision", result)
        self.assertEqual(self.calls, [])

    def test_new_permission_decision_uses_cards_as_first_interface(self):
        payload = self.payload(round_payload("May administrator continue the walkthrough"),
                               decision(0, "new", "D-walkthrough"))
        self.assertEqual(route.dispatch(payload, self.present), "VISUALIZE")
        self.assertEqual(len(self.calls), 1)

    def test_auto_submit_round_with_decision_records_fails_closed(self):
        round_ = round_payload("Discard synthetic draft")
        round_["brief"]["autoSubmit"] = True
        payload = self.payload(round_, decision(0, "new", "D-discard"))
        with self.assertRaisesRegex(ValueError, "manual-submit round"):
            route.dispatch(payload, self.present)
        self.assertEqual(self.calls, [])

    def test_mixed_partial_round_keeps_unrelated_new_question_and_requires_manual_submit(self):
        payload = self.payload(round_payload("Previously confirmed discard", "Administrator walkthrough"),
                               decision(0, "confirmed", "D-discard"), decision(1, "new", "D-walkthrough"))
        self.assertEqual(route.dispatch(payload, self.present), "VISUALIZE")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual([r[0] for r in self.calls[0]["questions"]], ["Administrator walkthrough"])
        self.assertEqual(len(self.calls[0]["comparisons"]), 1)
        self.assertFalse(self.calls[0]["brief"]["autoSubmit"])

    def test_superseded_and_uncertain_items_are_not_replayed(self):
        payload = self.payload(round_payload("Old authority", "Uncertain send"),
                               decision(0, "superseded", "D-old"), decision(1, "uncertain", "D-send"))
        result = route.dispatch(payload, self.present)
        self.assertIn("No new decision", result)
        self.assertEqual(self.calls, [])

    def test_legacy_answer_flag_is_rejected_with_per_row_records(self):
        payload = self.payload(round_payload("Pending"), decision(0, "pending", "D-pending"))
        with self.assertRaisesRegex(ValueError, "per-question decision states"):
            route.dispatch(payload, self.present, answered=True)
        self.assertEqual(self.calls, [])

    def test_cli_state_cannot_override_per_row_state(self):
        payload = self.payload(round_payload("Pending"), decision(0, "pending", "D-pending"))
        with self.assertRaisesRegex(ValueError, "per-question decision states"):
            route.dispatch(payload, self.present, state="confirmed")
        self.assertEqual(self.calls, [])

    def test_duplicate_decision_ids_and_saved_answer_arrays_fail_closed(self):
        payload = self.payload(round_payload("First", "Second"), decision(0, "new", "D-same"),
                               decision(1, "new", "D-same"))
        with self.assertRaisesRegex(ValueError, "Decision IDs must be unique"):
            route.dispatch(payload, self.present)
        payload = self.payload(round_payload("First", "Second"), decision(0, "confirmed", "D-1"),
                               decision(1, "new", "D-2"))
        payload["round"]["confirmed"] = [0]
        with self.assertRaisesRegex(ValueError, "saved answer arrays"):
            route.dispatch(payload, self.present)
        self.assertEqual(self.calls, [])

    def test_whole_question_flags_cannot_suppress_a_mixed_round(self):
        for flags in ({"answered": True}, {"state": "pending"}, {"state": "confirmed"}):
            with self.assertRaisesRegex(ValueError, "mixed round"):
                route.dispatch(round_payload("First", "Second"), self.present, **flags)
        self.assertEqual(self.calls, [])

    def test_reorder_keeps_the_decision_with_its_question_and_comparison(self):
        payload = self.payload(round_payload("Discard", "Inspect"), decision(0, "pending", "D-1"),
                               decision(1, "new", "D-2"))
        payload["decisions"].reverse()
        route.dispatch(payload, self.present)
        self.assertEqual([r[0] for r in self.calls[0]["questions"]], ["Inspect"])
        self.assertNotIn("decisions", self.calls[0])
        payload["round"]["questions"] = [row("Discard")]
        with self.assertRaisesRegex(ValueError, "self-contained"):
            route.dispatch(payload, self.present)

    def test_cli_rejects_duplicate_and_conflicting_flags(self):
        payload = self.payload(round_payload("Discard"), decision(0, "pending", "D-1"))
        single = round_payload("Discard")
        for body, flags in ((single, ["--state", "pending", "--state", "new"]),
                            (single, ["--answered", "--state", "pending"]),
                            (payload, ["--state", "unresolved"])):
            result = subprocess.run([sys.executable, "-B", str(ROUTE), *flags, "unused.html"],
                                    input=json.dumps(body), capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--state", result.stderr)

    def test_research_resolution_text_opt_out_and_fallback_are_kept(self):
        settled = {"resolution": "settled", "basis": "Safe read-only lookup answered the provider fact"}
        self.assertIn("Continue without asking", route.dispatch(settled, self.present))
        self.assertEqual(route.dispatch(round_payload("Permission choice"), self.present, text=True), "Use chat as requested.")
        self.assertIn("unavailable", route.dispatch(round_payload("Permission choice"), self.present, unavailable=True))
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
