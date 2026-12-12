#!/usr/bin/env python3
"""Narrow checks on the vendored Until Loop: each one fails for exactly one kind of drift, and none pins a release.

1. Provenance: the manifest's hashes match the shipped files and its version matches the adapter card.
2. Marketplace entry: catalog/external-plugins.json follows the vendored repository's main branch, unpinned
   (owner, 2026-12-12: the until-loop plugin always uses the latest), while the vendored runtime keeps its own commit.
3. Packet contract: every key the runtime prints is a key ShipLoop accepts (and the reverse), so a runtime change
   that adds a packet field cannot silently break ShipLoop's terminal-packet checks.
4. No size cap: the runtime accepts a very long request, many exit checks and a very long report (owner, 2026-10-11).
5. Hook visibility: exit checks run only through the executor's own shell script, never inside the runtime.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "skills/improve/runtime/until-loop"
SCRIPT = RUNTIME_DIR / "scripts/until_loop_ephemeral.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "skills/shiploop/scripts"))
import shiploop_loops as loops  # noqa: E402
import shiploop_standalone_improve as standalone  # noqa: E402

spec = importlib.util.spec_from_file_location("until_loop_ephemeral_vendor", SCRIPT)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


def start(workspace: str, **overrides):
    contract = {"workspace": workspace, "work": "w", "exit_condition": "e", "repeat_condition": "r",
                "context": {"request": "q", "scope": "s", "authority": "a", "environment": "e", "resources": []},
                **overrides}
    return runtime.start(contract)


class ProvenanceTests(unittest.TestCase):
    manifest = json.loads((RUNTIME_DIR / "PROVENANCE.json").read_text())

    def test_every_listed_file_matches_its_hash(self):
        for entry in self.manifest["default_ephemeral_runtime"]:
            data = (RUNTIME_DIR / entry["bundled_path"]).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"], entry["bundled_path"])

    def test_the_adapter_card_declares_the_manifest_version(self):
        adapter = (RUNTIME_DIR / "ADAPTER.md").read_text()
        self.assertIn(f"version: {self.manifest['upstream']['version']}\n", adapter)
        self.assertIn("start --isolated", adapter)

    def test_the_session_and_recovery_helpers_are_vendored(self):
        entries = {entry["bundled_path"] for entry in self.manifest["default_ephemeral_runtime"]}
        self.assertTrue({
            "scripts/until_loop_session.py",
            "scripts/until_loop_recover.py",
        }.issubset(entries))

    def test_the_marketplace_entry_follows_the_vendored_repository_main(self):
        catalog = json.loads((ROOT / "catalog/external-plugins.json").read_text())
        entry = next(p for p in catalog["plugins"] if p["name"] == "until-loop")
        self.assertEqual(entry["source"]["url"], self.manifest["upstream"]["repository"])
        self.assertEqual(entry["source"]["ref"], "main")
        # No sha and no version: a pinned commit or a fixed catalog version would
        # hold hosts back from until-loop's later releases on main.
        self.assertNotIn("sha", entry["source"])
        self.assertNotIn("version", entry)


class PacketContractTests(unittest.TestCase):
    def test_runtime_packet_keys_are_exactly_the_keys_shiploop_accepts(self):
        with tempfile.TemporaryDirectory() as workspace:
            packet = start(workspace)
        self.assertEqual(set(packet), set(loops._PACKET_KEYS))
        self.assertEqual(set(loops._PACKET_KEYS), set(standalone._TERMINAL_PACKET_FIELDS))

    def test_terminal_packet_keys_match_too(self):
        with tempfile.TemporaryDirectory() as workspace:
            packet = start(workspace)
            report = {"classification": "non-trivial", "exit_assessment": "satisfied",
                      "continuation_assessment": "allowed", "evidence": "e", "handoff": "h"}
            terminal = runtime.done(packet["state_file"], packet["done_argv"][-1].split("=", 1)[1], report)
        self.assertEqual(terminal["status"], "complete")
        self.assertEqual(set(terminal), set(loops._PACKET_KEYS))


class NoSizeCapTests(unittest.TestCase):
    def test_a_huge_request_many_checks_and_a_huge_report_are_accepted(self):
        checks = [{"id": f"C{i}", "clause": "c" * 3000, "command": "true"} for i in range(80)]
        with tempfile.TemporaryDirectory() as workspace:
            packet = start(workspace, exit_checks=checks,
                           context={"request": "x" * 400_000, "scope": "s", "authority": "a",
                                    "environment": "e", "resources": []})
            self.assertEqual(packet["status"], "active")
            self.assertNotIn("MAX_STATE_BYTES", SCRIPT.read_text())

    def test_the_card_states_there_is_no_limit(self):
        self.assertIn("no size limit", (RUNTIME_DIR / "ADAPTER.md").read_text())


class HookVisibilityTests(unittest.TestCase):
    def test_the_runtime_never_executes_a_check(self):
        source = SCRIPT.read_text()
        self.assertNotIn("_run_checks", source)          # 0.8.0's runtime-run checks were removed for hooks
        self.assertNotIn('check["command"]], cwd', source)  # no subprocess is built from a check command

    def test_the_packet_hands_the_script_to_the_executor(self):
        with tempfile.TemporaryDirectory() as workspace:
            packet = start(workspace, exit_checks=[{"id": "A", "clause": "c", "command": "true"}])
        self.assertIn("record --state", packet["verify_script"])
        self.assertTrue(packet["verify_script"].startswith("/bin/sh <<'"))


class TtyAndInputTests(unittest.TestCase):
    def test_tty_stdin_fails_fast_without_blocking(self):
        import os
        import pty

        master_fd, slave_fd = pty.openpty()
        try:
            proc = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "start", "--isolated"],
                stdin=slave_fd, capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("TTY", proc.stdout + proc.stderr)

            rec = subprocess.run(
                [sys.executable, "-B", str(RUNTIME_DIR / "scripts/until_loop_recover.py"), "--host", "claude"],
                stdin=slave_fd, capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(rec.returncode, 0)
            payload = json.loads(rec.stdout)
            self.assertIn("TTY", payload.get("stopReason", ""))
        finally:
            os.close(slave_fd)
            os.close(master_fd)

    def test_input_flag_reads_regular_file_and_refuses_fifo(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            contract_file = tpath / "contract.json"
            contract = {
                "workspace": str(tpath), "work": "w", "exit_condition": "e", "repeat_condition": "r",
                "context": {"request": "q", "scope": "s", "authority": "a", "environment": "e", "resources": []},
            }
            contract_file.write_text(json.dumps(contract))
            res = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "start", "--isolated", "--input", str(contract_file)],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            fifo = tpath / "pipe.fifo"
            os.mkfifo(fifo)
            bad = subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "start", "--isolated", "--input", str(fifo)],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5,
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("regular file", bad.stdout + bad.stderr)

    def test_retired_terminal_packet_phrase_is_absent_from_runtime_scripts(self):
        for py in sorted((RUNTIME_DIR / "scripts").glob("*.py")):
            joined = "".join(py.read_text().splitlines())
            self.assertNotIn("terminal packet", joined.lower(), str(py))


class StdoutSpilloverTests(unittest.TestCase):
    def _cli(self, *args, payload=None):
        raw_in = None if payload is None else json.dumps(payload)
        res = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args],
            input=raw_in, text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        return res.stdout, json.loads(res.stdout)

    def test_small_packets_stay_byte_identical_to_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            state_dir = root / "state"
            receipt = root / "receipt.json"
            ws.mkdir()
            state_dir.mkdir()
            contract = {
                "workspace": str(ws), "work": "w", "exit_condition": "e", "repeat_condition": "r",
                "context": {"request": "q", "scope": "s", "authority": "a", "environment": "e", "resources": []},
            }
            out, pkt = self._cli("start", "--directory", str(state_dir), "--receipt", str(receipt), payload=contract)
            self.assertLessEqual(len(out.strip()), runtime.INLINE_STDOUT_BYTES)
            self.assertEqual(json.loads(receipt.read_text()), pkt)
            next_out, next_pkt = self._cli("next", "--state", pkt["state_file"])
            self.assertEqual(next_out, out)
            report = {"classification": "non-trivial", "exit_assessment": "satisfied",
                      "continuation_assessment": "allowed", "evidence": "e", "handoff": "h"}
            done_out, done_pkt = self._cli("done", "--state", pkt["state_file"],
                                           pkt["done_argv"][-1], payload=report)
            self.assertEqual(done_pkt["status"], "complete")
            self.assertEqual(json.loads(receipt.read_text()), done_pkt)
            self.assertEqual(done_out.strip(), receipt.read_text().strip())

    def test_large_receipt_backed_packets_spill_cold_fields_but_keep_active_conditions_and_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            state_dir = root / "state"
            receipt = root / "receipt.json"
            ws.mkdir()
            state_dir.mkdir()
            huge_request = "Immutable user request.\n" + ("R" * 12000)
            contract = {
                "workspace": str(ws),
                "work": "Active work obligation.",
                "exit_condition": "Active exit condition.",
                "repeat_condition": "Active repeat condition.",
                "context": {
                    "request": huge_request,
                    "scope": "S" * 1200,
                    "authority": "A" * 600,
                    "environment": "E" * 600,
                    "resources": [{"purpose": "doc", "locator": str(root / "doc.md")}],
                },
            }
            out, active = self._cli("start", "--directory", str(state_dir), "--receipt", str(receipt), payload=contract)
            self.assertLessEqual(len(out.strip()), runtime.INLINE_STDOUT_BYTES)
            self.assertEqual(set(active), set(loops._PACKET_KEYS))
            self.assertEqual(active["context"]["spilled_to"], str(receipt))
            self.assertIn(str(receipt), active["instruction"])
            self.assertEqual(active["work"], contract["work"])
            self.assertEqual(active["conditions"]["exit"], contract["exit_condition"])
            self.assertEqual(active["conditions"]["repeat"], contract["repeat_condition"])
            full_active = json.loads(receipt.read_text())
            self.assertEqual(full_active["context"]["request"], huge_request)

            report = {"classification": "trivial", "exit_assessment": "satisfied",
                      "continuation_assessment": "allowed", "evidence": "ev " * 1200,
                      "handoff": "handoff summary " + ("h" * 1200)}
            done_out, final = self._cli("done", "--state", active["state_file"],
                                        active["done_argv"][-1], payload=report)
            self.assertEqual(final["status"], "complete")
            self.assertLessEqual(len(done_out.strip()), runtime.INLINE_STDOUT_BYTES)
            self.assertEqual(set(final), set(loops._PACKET_KEYS))
            self.assertEqual(final["context"]["spilled_to"], str(receipt))
            full_final = json.loads(receipt.read_text())
            self.assertEqual(full_final["context"]["request"], huge_request)
            self.assertEqual(full_final["last_report"]["evidence"], report["evidence"])

    def test_large_isolated_run_without_receipt_stays_within_budget_and_leaves_dir_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            state_dir = root / "state"
            ws.mkdir()
            state_dir.mkdir()
            contract = {
                "workspace": str(ws), "work": "W", "exit_condition": "E", "repeat_condition": "R",
                "context": {"request": "Q" * 12000, "scope": "S" * 1000, "authority": "A",
                            "environment": "E", "resources": []},
            }
            start_out, active = self._cli("start", "--isolated", "--directory", str(state_dir), payload=contract)
            self.assertLessEqual(len(start_out.strip()), runtime.INLINE_STDOUT_BYTES)
            self.assertEqual(active["context"]["spilled_to"], active["state_file"])
            self.assertEqual(active["context"]["spilled_schema"], "state_file")
            done_out, final = self._cli("done", "--state", active["state_file"], active["done_argv"][-1],
                                        payload={"classification": "trivial", "exit_assessment": "satisfied",
                                                 "continuation_assessment": "allowed", "evidence": "e", "handoff": "h"})
            self.assertEqual(final["status"], "complete")
            self.assertLessEqual(len(done_out.strip()), runtime.INLINE_STDOUT_BYTES)
            self.assertTrue(final["context"].get("omitted_on_final_stdout"))
            self.assertEqual(list(state_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
