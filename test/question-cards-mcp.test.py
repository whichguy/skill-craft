#!/usr/bin/env python3
"""Hermetic unit & stdio integration tests for Question Cards MCP App server."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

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
                self.assertIn("inline", res["content"][0]["text"])
                self.assertIn("one short line", res["content"][0]["text"])
                self.assertNotIn("empty text", res["content"][0]["text"])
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

                # Review return mints fresh roundId with escaped findings & afterReview
                rev_res = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": {
                            "round": rid,
                            "version": sc["version"],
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
                self.assertNotEqual(rev_sc["roundId"], rid)
                self.assertEqual(rev_sc["review"]["afterReview"], 1)
                self.assertEqual(rev_sc["review"]["findings"][0], "Risk &lt;b&gt;one&lt;/b&gt;")
                self.assertEqual(rev_sc["review"]["custom"][0], "&lt;script&gt; &amp; &quot;quotes&quot;")

                # Non-bool "docs" in review return yields isError (L2)
                bad_docs = client.call("tools/call", {
                    "name": "present_question_cards",
                    "arguments": {
                        "request": {
                            "round": rid,
                            "version": sc["version"],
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
            self.assertEqual(mcp_cfg, {"mcpServers": {"cards": expected_cards}})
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

            # Verify vendored bridge matches its meta sha256.
            bridge = ROOT / "skills" / "question-cards" / "assets" / "question-cards-ext-apps-bridge.min.js"
            meta = json.loads((ROOT / "skills" / "question-cards" / "assets" / "question-cards-ext-apps-bridge.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(hashlib.sha256(bridge.read_bytes()).hexdigest(), meta["sha256"])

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


if __name__ == "__main__":
    unittest.main()
