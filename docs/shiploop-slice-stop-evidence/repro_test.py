#!/usr/bin/env python3
"""Run StopTests.test_the_archive_and_report_cover_every_packet_the_fake_was_sent itself, unchanged, with the fake host
variant of diag.py's held-journal mode (its transaction that ends the inner loop keeps the journal 5 s after state.md is
written), so the slice poll's stop lands inside that transaction. Usage: repro_test.py <repo root> [held|plain]"""
import importlib.util
import sys
import unittest
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
variant = sys.argv[2] if len(sys.argv) > 2 else "held"
sys.path.insert(0, str(repo / "test"))
spec = importlib.util.spec_from_file_location("slice_suite", repo / "test" / "shiploop-e2e-slice.test.py")
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)

HELD = '''_remove_journal = store._remove_journal
def _held_remove_journal(root):
    saved = store.read_record(Path(root) / "state.md")
    if saved["status"] != "active" or saved["work_index"] > 0 or nav.current_stage(saved) in spec.OUTER:
        time.sleep(5)
    _remove_journal(root)
store._remove_journal = _held_remove_journal
'''
IMPORTS = "import shiploop_navigator as nav, shiploop_stage_spec as spec, shiploop_store as store\n"
if variant == "held":
    assert suite.FAKE_HOST.count(IMPORTS) == 1
    suite.FAKE_HOST = suite.FAKE_HOST.replace(IMPORTS, IMPORTS + HELD)

name = "test_the_archive_and_report_cover_every_packet_the_fake_was_sent"
result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([suite.StopTests(name)]))
sys.exit(0 if result.wasSuccessful() else 1)
