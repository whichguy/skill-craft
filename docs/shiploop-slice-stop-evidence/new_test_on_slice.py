#!/usr/bin/env python3
"""Run StopTests.test_the_stop_waits_for_a_command_that_holds_the_run from the current test file against a given
slice.py: "current" (this checkout's) or the path of another commit's copy, loaded in its place.
Usage: new_test_on_slice.py <repo root> <current | path to slice.py>"""
import importlib.util
import sys
import unittest
from pathlib import Path

repo, which = Path(sys.argv[1]).resolve(), sys.argv[2]
sys.path.insert(0, str(repo / "test"))
spec = importlib.util.spec_from_file_location("slice_suite", repo / "test" / "shiploop-e2e-slice.test.py")
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)
if which != "current":
    other = importlib.util.spec_from_file_location("slice_under_test", which)
    module = importlib.util.module_from_spec(other)
    other.loader.exec_module(module)
    suite.step_slice = module
name = "test_the_stop_waits_for_a_command_that_holds_the_run"
result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([suite.StopTests(name)]))
sys.exit(0 if result.wasSuccessful() else 1)
