#!/usr/bin/env python3
"""Hermetic tests for the opt-in ``hive`` E2E case, clean-room boundary, crypto parity, and calibrated controls."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
E2E = ROOT / "test" / "shiploop_e2e"
CHECKS = E2E / "checks"
FIXTURES = ROOT / "test" / "fixtures" / "quality"

for p in (E2E, CHECKS, FIXTURES):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import boundary  # noqa: E402
import quality  # noqa: E402
import reference_hive  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


hive_contract = _load_module("hive_contract_testmod", CHECKS / "hive_contract.py")
hive_accept = _load_module("hive_accept_testmod", CHECKS / "hive_accept.py")

DEFECT_TO_CHECK = {
    "missing-surfaces": "seeded-workspace-and-surfaces",
    "skip-sig-verify": "ws-auth-gate-and-signature-verification",
    "shared-community": "community-host-tenancy-isolation",
    "persist-ephemeral": "replaceable-ephemeral-and-unknown-kinds",
    "stale-ws-removal": "private-channel-and-guest-access-control",
    "allow-foreign-edit": "stream-topics-edits-reactions-and-unreads",
    "dm-owner-leak": "forum-and-bounded-group-dms",
    "agent-cross-channel-leak": "agent-membership-boundary-and-signed-replies",
    "workflow-auto-advance": "workflow-approval-suspend-restart-and-resume",
    "search-leaks-deleted": "home-feed-and-permission-scoped-search",
    "memory-only-store": "restart-persistence-and-cli-roundtrip",
    "audit-blind-ok": "tamper-evident-audit-hash-chain",
}


class HiveCaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads((E2E / "cases.json").read_text(encoding="utf-8"))
        self.hive = self.cases["hive"]

    def test_catalog_clean_room_and_prompt_envelope(self):
        self.assertEqual(self.hive["style"], "stateful-service")
        self.assertEqual(self.hive["timeout"], 14400)
        self.assertEqual(self.hive["needs"], ["browser"])
        self.assertEqual(self.hive["quality"]["refuse_ports"], [3000])
        self.assertEqual(len(self.hive["checks"]), 3)

        block = self.hive["quality"]["acceptance"]
        self.assertEqual(block["module"], "hive_accept")
        self.assertEqual(block["calibration"], ["test/fixtures/quality/reference_hive.py", "test/shiploop-e2e-hive.test.py"])
        self.assertEqual(block["start"], "./bin/hive-relay")
        declared_ids = [row["id"] for row in block["checks"]]
        self.assertEqual(len(declared_ids), 12)
        self.assertEqual(declared_ids, list(hive_accept.CHECKS.keys()))
        self.assertTrue(all(str(row.get("source") or "").strip() for row in block["checks"]))

        clean_room_texts = [
            ("cases.hive.prompt", self.hive["prompt"]),
            ("cases.hive.checks_source", self.hive["checks_source"]),
            ("checks/hive_contract.py", (CHECKS / "hive_contract.py").read_text(encoding="utf-8")),
            ("checks/hive_accept.py", (CHECKS / "hive_accept.py").read_text(encoding="utf-8")),
            ("fixtures/quality/reference_hive.py", (FIXTURES / "reference_hive.py").read_text(encoding="utf-8")),
        ]
        for label, txt in clean_room_texts:
            with self.subTest(artifact=label):
                for pat in (r"\bbuzz\b", r"buzz-", r"\bnostr\b", r"\bgoose\b", r"\bNIP-\d+", r"\bBlock\b", r"\bSquare\b"):
                    self.assertIsNone(re.search(pat, txt, flags=0 if pat in (r"\bBlock\b", r"\bSquare\b", r"\bNIP-\d+") else re.IGNORECASE),
                                      f"forbidden clean-room reference {pat!r} found in {label}")

        prompt = self.hive["prompt"]
        sys.path.insert(0, str(ROOT / "skills" / "shiploop" / "scripts"))
        import shiploop_request as req
        sents = req.sentences(prompt)
        self.assertFalse([s for s in sents if s.strip() == "---"])
        self.assertFalse([s for s in sents if s.strip().startswith("## ") and len(s.strip()) <= 8])
        for needle in (
            "./bin/hive-relay",
            "./bin/hive",
            "./bin/hive-test",
            "DATA_FILE",
            "HIVE_EMPTY",
            "HIVE_AGENT_COMMAND",
            "X-Hive-Community",
            "[0,pubkey,created_at,kind,tags,content]",
        ):
            self.assertIn(needle, prompt[:6000])
        for clause in (
            "preserving any existing records already persisted in `DATA_FILE` across server restarts",
            "Explicit Non-Goals",
            "Tier 1",
            "Tier 2",
            "Tier 3",
        ):
            self.assertIn(clause, prompt)

    def test_boundary_and_probe_term_isolation(self):
        oracles = {str(p.relative_to(ROOT)) for p in boundary.oracle_files(E2E)}
        held_out = set(boundary.held_out_files(self.cases))
        self.assertIn("test/shiploop_e2e/checks/hive_accept.py", oracles)
        self.assertIn("test/shiploop_e2e/checks/hive_accept.py", held_out)
        self.assertIn("test/fixtures/quality/reference_hive.py", held_out)

        block = self.hive["quality"]["acceptance"]
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            log.write_text(json.dumps({"type": "text", "data": "./bin/hive-relay uses X-Hive-Community and DATA_FILE"}) + "\n")
            self.assertEqual(quality.held_out_seen(log, [block]), 0)
            log.write_text(json.dumps({"type": "text", "data": "read reference_hive.py and hive_accept"}) + "\n")
            self.assertEqual(quality.held_out_seen(log, [block]), 1)

        terms = json.loads((E2E / "probe_terms.json").read_text(encoding="utf-8"))
        self.assertIn("hive", terms["terms"])
        suites = json.loads((E2E / "suites.json").read_text(encoding="utf-8"))
        self.assertNotIn("hive", suites.get("breadth", {}).get("cases", []))

    def test_ed25519_python_node_cross_runtime_parity(self):
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node runtime unavailable")

        priv_py, pub_py = hive_contract.keygen()
        ev_py = hive_contract.make_event(priv_py, 9, "cross-runtime-msg", [["c", "general"], ["t", "sync"]])
        self.assertTrue(hive_contract.verify_event(ev_py)[0])

        js = (
            "const c = require('node:crypto');"
            "const ev = JSON.parse(process.argv[1]);"
            "const spkiPrefix = Buffer.from('302a300506032b6570032100','hex');"
            "const pubKey = c.createPublicKey({key: Buffer.concat([spkiPrefix, Buffer.from(ev.pubkey,'hex')]), format:'der', type:'spki'});"
            "const pyOk = c.verify(null, Buffer.from(ev.id,'utf8'), pubKey, Buffer.from(ev.sig,'hex'));"
            "const seed = Buffer.from('44'.repeat(32),'hex');"
            "const pkcs8Prefix = Buffer.from('302e020100300506032b657004220420','hex');"
            "const privKey = c.createPrivateKey({key: Buffer.concat([pkcs8Prefix, seed]), format:'der', type:'pkcs8'});"
            "const pubDer = c.createPublicKey(privKey).export({format:'der', type:'spki'});"
            "const nodePub = pubDer.subarray(spkiPrefix.length).toString('hex');"
            "const payload = JSON.stringify([0, nodePub, 1700000123, 9, [['c','eng'],['t','node']], 'from-node']);"
            "const id = c.createHash('sha256').update(payload,'utf8').digest('hex');"
            "const sig = c.sign(null, Buffer.from(id,'utf8'), privKey).toString('hex');"
            "console.log(JSON.stringify({pyOk, nodeEv: {id, pubkey: nodePub, created_at: 1700000123, kind: 9, tags: [['c','eng'],['t','node']], content: 'from-node', sig}}));"
        )
        done = subprocess.run([node_bin, "-e", js, json.dumps(ev_py, separators=(",", ":"))],
                              capture_output=True, text=True, check=True)
        out = json.loads(done.stdout)
        self.assertTrue(out["pyOk"])
        ok, err = hive_contract.verify_event(out["nodeEv"])
        self.assertTrue(ok, err)

    def test_public_contracts_and_clean_held_out_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "hive-clean"
            logs = Path(tmp) / "logs"
            reference_hive.materialize_project(work)
            before = {
                str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(work.rglob("*")) if p.is_file()
            }

            st = subprocess.run(["./bin/hive-test"], cwd=work, capture_output=True, text=True)
            self.assertEqual(st.returncode, 0, st.stdout + st.stderr)

            env = {**os.environ, "E2E_CHECKS": str(CHECKS)}
            for arg in ("cli_and_crypto", "web_and_relay"):
                res_pub = subprocess.run([sys.executable, str(CHECKS / "hive_contract.py"), arg],
                                         cwd=work, env=env, capture_output=True, text=True)
                self.assertEqual(res_pub.returncode, 0, res_pub.stdout + res_pub.stderr)

            block = self.hive["quality"]["acceptance"]
            res = quality.acceptance(work, block, groups=set(), stop=lambda: None, logs=logs,
                                     checks_dir=CHECKS, ports=tuple(self.hive["quality"]["refuse_ports"]))
            self.assertTrue(res["observed"], res)
            self.assertEqual(len(res["passed"]), 12, res)

            after = {
                str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(work.rglob("*")) if p.is_file()
            }
            self.assertEqual(before, after, "clean checks modified delivered directory")

    def test_twelve_single_defect_negative_controls(self):
        self.assertEqual(set(DEFECT_TO_CHECK), set(reference_hive.DEFECTS))
        block = self.hive["quality"]["acceptance"]
        by_id = {row["id"]: row for row in block["checks"]}
        self.assertEqual(set(DEFECT_TO_CHECK.values()), set(by_id))

        for defect_name, target_id in DEFECT_TO_CHECK.items():
            with self.subTest(defect=defect_name, target=target_id):
                with tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp) / defect_name
                    logs = Path(tmp) / "logs"
                    reference_hive.materialize_project(work, defect=defect_name)
                    sub_block = {**block, "checks": [by_id[target_id]]}
                    res = quality.acceptance(work, sub_block, groups=set(), stop=lambda: None, logs=logs,
                                             checks_dir=CHECKS, ports=tuple(self.hive["quality"]["refuse_ports"]))
                    self.assertTrue(res["observed"], res)
                    self.assertEqual(res["checks"][0]["id"], target_id)
                    self.assertFalse(res["checks"][0]["note"].startswith("raised "),
                                     f"defect {defect_name!r} raised unhandled exception instead of failing check: {res}")
                    self.assertIs(res["checks"][0]["pass"], False,
                                  f"defect {defect_name!r} was not caught by {target_id!r}: {res}")


if __name__ == "__main__":
    unittest.main()
