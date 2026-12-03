#!/usr/bin/env python3
"""Hermetic tests for reading executed-test counts and named IDs from runner output.

The outputs below are the summary lines each runner prints; the Jest
skipped-only case is the one a Battleship run recorded when ``-t <filter>``
matched no test name and ``npm test`` still exited 0.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/shiploop/scripts"))
import shiploop_test_counts as counts  # noqa: E402
import shiploop_test_layers as test_layers  # noqa: E402
import shiploop_test_loop as test_loop  # noqa: E402

JEST_SKIPPED = """\
> fleet@1.0.0 test
> sfdx-lwc-jest -- -t TC-9

Test Suites: 1 skipped, 0 of 1 total
Tests:       2 skipped, 2 total
Snapshots:   0 total
Time:        0.412 s
Ran all test suites with tests matching "TC-9".
"""
JEST_PASS = """\
 PASS  force-app/main/default/lwc/fleetCommand/__tests__/fleetCommand.test.js
  fleetCommand
    ✓ TC-9 places a fleet (12 ms)
    ✓ TC-10 rejects an overlapping ship (3 ms)
    ○ skipped TC-11 reload keeps the fleet

Test Suites: 1 passed, 1 total
Tests:       1 skipped, 2 passed, 3 total
"""
JEST_SUITE_ERROR = """\
 FAIL  force-app/main/default/lwc/fleetCommand/__tests__/fleetCommand.test.js
  ● Test suite failed to run
    SyntaxError: Unexpected token (4:10)

Test Suites: 1 failed, 1 total
Tests:       0 total
"""
JEST_RED = """\
 FAIL  force-app/main/default/lwc/fleetCommand/__tests__/fleetCommand.test.js
    ✕ TC-9 places a fleet (8 ms)

Tests:       1 failed, 1 total
"""
VITEST = " Test Files  1 passed (1)\n      Tests  1 failed | 3 passed | 2 skipped (6)\n"
PYTEST_DESELECTED = "============ 5 deselected in 0.02s ============\n"
PYTEST_PASS = "tests/test_board.py::test_tc_9 PASSED\n====== 3 passed, 1 skipped in 0.12s ======\n"
PYTEST_QUIET = "..F\n1 failed, 2 passed in 0.05s\n"
UNITTEST_SKIPPED = "ss\n----------------------------------------------------------------------\nRan 2 tests in 0.000s\n\nOK (skipped=2)\n"
UNITTEST_ZERO = "\n----------------------------------------------------------------------\nRan 0 tests in 0.000s\n\nNO TESTS RAN\n"
MOCHA = "  board\n    ✓ TC-1 places\n\n  3 passing (12ms)\n  1 failing\n"
# Real unittest output (Python 3.14, tracebacks trimmed, neutral module names): a test module that cannot be imported
# is reported as one synthetic test, ``unittest.loader._FailedTest``, that errored.  ``Ran`` and ``errors=`` count it
# as a test, but no test of the module ran.  The second form is the name Python 3.8 to 3.11 print.
UNITTEST_LOAD_FAILURE = """\
E
======================================================================
ERROR: test_widgets (unittest.loader._FailedTest.test_widgets)
----------------------------------------------------------------------
ImportError: Failed to import test module: test_widgets
Traceback (most recent call last):
  File "unittest/loader.py", line 141, in loadTestsFromName
    module = __import__(module_name)
  File "test_widgets.py", line 1, in <module>
    import widgets
ModuleNotFoundError: No module named 'widgets'


----------------------------------------------------------------------
Ran 1 test in 0.000s

FAILED (errors=1)
"""
UNITTEST_LOAD_FAILURE_OLD_NAME = UNITTEST_LOAD_FAILURE.replace("_FailedTest.test_widgets)", "_FailedTest)")
# One module loads and passes two tests, another cannot be imported: Ran 3, errors=1, but only 2 tests ran.
UNITTEST_ONE_MODULE_LOADS = UNITTEST_LOAD_FAILURE.replace("E\n=====", "..E\n=====", 1).replace("Ran 1 test", "Ran 3 tests")
# One module has a failing and a passing test, another cannot be imported: Ran 3, failures=1, errors=1.
UNITTEST_FAILING_AND_UNLOADABLE = (UNITTEST_LOAD_FAILURE.replace("E\n=====", "F.E\n=====", 1).replace("Ran 1 test", "Ran 3 tests")
                                   .replace("FAILED (errors=1)", "FAILED (failures=1, errors=1)"))
CARGO = ("running 2 tests\ntest a ... ok\ntest b ... ok\n\ntest result: ok. 2 passed; 0 failed; 0 ignored; "
         "0 measured; 3 filtered out; finished in 0.00s\n\nrunning 0 tests\n\ntest result: ok. 0 passed; 0 failed; "
         "0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n")
GO_NONE = "testing: warning: no tests to run\nPASS\nok  \texample.com/board\t0.002s [no tests to run]\n"
GO_NO_FILES = "?   \texample.com/board\t[no test files]\n"
GO_VERBOSE = "=== RUN   TestPlace\n--- PASS: TestPlace (0.00s)\n--- FAIL: TestSink (0.00s)\nFAIL\n"
DOTNET_NONE = "No test matches the given testcase filter `FullyQualifiedName~TC9` in /src/bin/Board.Tests.dll\n"
DOTNET = "Passed!  - Failed:     0, Passed:     3, Skipped:     1, Total:     4, Duration: 12 ms\n"
# Fixture: the results table a recorded `sf apex run test --result-format human` printed in a live run (class name made neutral):
# each test is named on its row and the outcome word comes after the name, which no runner mark of `outcomes` matches.
RESULTS_TABLE = """\
=== Test Results
TEST NAME               OUTCOME  MESSAGE  RUNTIME (MS)
──────────────────────  ───────  ───────  ────────────
WidgetTest.TC_1         Pass              91
WidgetTest.TC_2         Pass              27
"""


class CountTests(unittest.TestCase):
    def assertRan(self, output: str, ran: int, failed: int = 0, exit_code: int = 0) -> None:
        result = counts.count(output, exit_code)
        self.assertIsNotNone(result, output)
        self.assertEqual((result["ran"], result["failed"]), (ran, failed), output)

    def test_pytest_summary_errors_fail_without_certifying_tests_ran(self):
        for summary, ran, failed in (("1 passed, 1 error", 1, 1),
                                     ("1 failed, 2 passed, 2 errors", 3, 3),
                                     ("1 error", 0, 1), ("2 errors", 0, 2),
                                     ("1 passed, 2 skipped, 3 deselected, 1 warning", 1, 0)):
            for code in (0, 1):
                with self.subTest(summary=summary, code=code):
                    self.assertRan("==== " + summary + " in 0.01s ====\n", ran, failed, code)

    def test_zero_executed_runs_are_recognised(self):
        for output, code in ((JEST_SKIPPED, 0), ("No tests found, exiting with code 0\n", 0),
                             ("No test files found, exiting with code 1\n", 1), (PYTEST_DESELECTED, 5),
                             ("", 5), (UNITTEST_SKIPPED, 0), (UNITTEST_ZERO, 5), (GO_NONE, 0),
                             (GO_NO_FILES, 0), (DOTNET_NONE, 0)):
            with self.subTest(output=output[:40]):
                self.assertRan(output, 0, exit_code=code)

    def test_executed_and_failed_counts(self):
        self.assertRan(JEST_PASS, 2)
        self.assertRan(JEST_RED, 1, 1)
        self.assertRan(JEST_SUITE_ERROR, 0)
        self.assertRan(VITEST, 4, 1)
        self.assertRan(PYTEST_PASS, 3)
        self.assertRan(PYTEST_QUIET, 3, 1)
        self.assertRan(MOCHA, 4, 1)
        self.assertRan(CARGO, 2)
        self.assertRan(GO_VERBOSE, 2, 1)
        self.assertRan(DOTNET, 3)

    def test_a_unittest_module_that_cannot_be_imported_is_not_a_test_that_ran(self):
        """The loader's synthetic ``_FailedTest`` is counted by ``Ran`` and ``errors=``; no test of that module ran."""
        self.assertRan(UNITTEST_LOAD_FAILURE, 0, 0, exit_code=1)
        self.assertRan(UNITTEST_LOAD_FAILURE_OLD_NAME, 0, 0, exit_code=1)
        self.assertRan(UNITTEST_ONE_MODULE_LOADS, 2, 0, exit_code=1)
        self.assertRan(UNITTEST_FAILING_AND_UNLOADABLE, 2, 1, exit_code=1)
        # a real error inside a test is still a failure that ran
        self.assertRan("E.\n======\nERROR: test_a (test_a.A.test_a)\nRan 2 tests in 0.001s\n\nFAILED (errors=1)\n", 2, 1,
                       exit_code=1)

    def test_unrecognised_output_is_not_guessed(self):
        self.assertIsNone(counts.count("all good\n", 0))
        self.assertIsNone(counts.count("", 0))

    def test_ids_on_skip_lines_do_not_count_as_run(self):
        names = counts.named(JEST_PASS, ["TC-9", "TC-10", "TC-11", "TC-1"])
        self.assertEqual(names["shown"], ["TC-9", "TC-10"])
        self.assertEqual(names["missing"], ["TC-11", "TC-1"])

    def test_an_id_that_appears_only_inside_a_longer_token_is_reported_with_its_line(self):
        """A1: the match is a whole word, so `TC-4a` does not show `TC-4`.  The refusal needs the line that proves the
        ID is there, which is what separates this cause from an ID that never ran."""
        output = "✖ TC-4a initial position (0.6ms)\n✔ TC-5 one move (0.1ms)\n"
        names = counts.named(output, ["TC-4", "TC-5", "TC-6"])
        self.assertEqual((names["shown"], names["missing"]), (["TC-5"], ["TC-4", "TC-6"]))
        self.assertEqual(names["inside"], {"TC-4": "✖ TC-4a initial position (0.6ms)"})  # TC-6 is just absent

    def test_a_longer_token_that_is_another_id_is_not_the_listed_id_inside_it(self):
        """A1 audit: `inside` is a whole-token relation, not a substring.  An ID followed by more of its own kind of
        character (a digit after a digit, a letter after a letter) is a different ID, so `TC-1` is not inside `TC-10`;
        the common scheme TC-n would otherwise send the model to retitle tests when the real fault is a missing test."""
        output = "✔ TC-10 a (1ms)\n✔ TC-13 b (1ms)\n✔ TC-2 c (1ms)\n✔ TC-40 d (1ms)\n✔ TC-AB e (1ms)\n"
        names = counts.named(output, ["TC-1", "TC-3", "TC-4", "TC-A"])
        self.assertEqual(names["missing"], ["TC-1", "TC-3", "TC-4", "TC-A"])
        self.assertEqual(names["inside"], {})

    def test_an_id_followed_by_a_new_kind_of_character_is_inside_it(self):
        for line, test_id in (("✔ TC-4a x", "TC-4"), ("✔ TC-4_a x", "TC-4"), ("✔ TC-A1 x", "TC-A"),
                              ("✔ TC-A_x x", "TC-A"), ("✔ TC-12b x", "TC-12"), ("ok 3 - TC-7x # time=1ms", "TC-7")):
            with self.subTest(line=line):
                names = counts.named(line + "\n", [test_id])
                self.assertEqual((names["missing"], names["inside"]), ([test_id], {test_id: line}))

    def test_a_longer_token_that_is_itself_a_listed_id_does_not_hold_the_shorter_id_inside(self):
        """Review of A1: a line that shows `TC-4a` shows the listed ID `TC-4a`, so `TC-4` is simply absent when only that
        line prints it.  Calling it "inside" would send the model to retitle a test that is titled as listed, and drop
        the select-and-print remedy the missing `TC-4` needs (the same wrong remedy as `TC-1` against `TC-10`)."""
        for line, ids in (("✔ TC-4a x", ["TC-4", "TC-4a"]), ("✔ TC-4_a x", ["TC-4", "TC-4_a"]),
                          ("✔ TC-A1 x", ["TC-A", "TC-A1"])):
            with self.subTest(line=line):
                names = counts.named(line + "\n", ids)
                self.assertEqual((names["shown"], names["missing"], names["inside"]), ([ids[1]], [ids[0]], {}))

    def test_a_line_with_a_listed_longer_token_and_another_longer_token_still_holds_the_id_inside(self):
        line = "✔ TC-4a first, TC-4b second"
        names = counts.named(line + "\n", ["TC-4", "TC-4a"])
        self.assertEqual((names["shown"], names["missing"], names["inside"]), (["TC-4a"], ["TC-4"], {"TC-4": line}))

    def test_only_a_token_that_starts_with_the_id_holds_it_inside(self):
        """The left edge is the whole-word rule's own: an ID in the middle of a token (`XTC-4a`, `A-TC-4a`) is not
        printed as a title that starts with it, so the plain remedy applies."""
        for line in ("✔ XTC-4a x", "✔ A-TC-4a x"):
            with self.subTest(line=line):
                names = counts.named(line + "\n", ["TC-4"])
                self.assertEqual((names["missing"], names["inside"]), (["TC-4"], {}))

    def test_the_line_quoted_is_the_first_one_that_holds_the_id_inside_a_longer_token(self):
        output = "✔ TC-40 big (1ms)\n✔ TC-4b second (1ms)\n✔ TC-4a third (1ms)\n"
        self.assertEqual(counts.named(output, ["TC-4"])["inside"], {"TC-4": "✔ TC-4b second (1ms)"})

    def test_a_longer_token_on_a_skip_line_or_an_announcement_is_not_misreported(self):
        self.assertEqual(counts.named("  - TC-4a skipped\n", ["TC-4"])["inside"], {})
        self.assertEqual(counts.named("# Subtest: TC-4a\n", ["TC-4"])["inside"], {})

    def test_the_quoted_line_is_cut_for_display_only(self):
        long_line = "✖ TC-4a " + "x" * 300
        quoted = counts.named(long_line + "\n", ["TC-4"])["inside"]["TC-4"]
        self.assertEqual((len(quoted), quoted), (counts.INSIDE_CHARS, long_line[:counts.INSIDE_CHARS]))

    def test_an_id_shown_whole_is_never_also_reported_inside(self):
        names = counts.named("✔ TC-4a first (1ms)\n✔ TC-4 second (1ms)\n", ["TC-4"])
        self.assertEqual((names["shown"], names["missing"], names["inside"]), (["TC-4"], [], {}))


class JudgeTests(unittest.TestCase):
    FOCUSED = {"command": "npm test -- -t TC-9", "suite": "focused", "ids": ["TC-9", "TC-10"]}

    def status(self, row: dict, code: int, output: str) -> str:
        return test_loop.judge(row, code, output)["status"]

    def test_pytest_error_judgement_preserves_gate_precedence(self):
        output = "test_values.py::test_FAILED_title PASSED\n1 passed, 1 error in 0.01s\n"
        for suite in ("focused", "regression", "check"):
            with self.subTest(suite=suite):
                row = {"command": "wrapped-test", "suite": suite}
                if suite == "focused":
                    row["ids"] = ["test_FAILED_title"]
                self.assertEqual(self.status(row, 0, output), "failed")
                self.assertEqual(self.status(row, 0, output.replace(", 1 error", "")), "passed")
                self.assertEqual(self.status(row, 0, "1 error in 0.01s\n"), "no-tests")
                if suite != "check":
                    self.assertEqual(self.status(dict(row, min_tests=2), 0, output), "too-few-tests")
        row = {"command": "wrapped-test", "suite": "focused"}
        mixed = test_loop._judge_base(row, 0, output, [], [], [])
        clean = test_loop._judge_base(row, 0, output.replace(", 1 error", ""), [], [], [])
        self.assertEqual((mixed["status"], mixed["counts"]["ran"], mixed["counts"]["failed"]), ("red", 1, 1))
        self.assertEqual((clean["status"], clean["counts"]["ran"], clean["counts"]["failed"]),
                         ("passes-on-base", 1, 0))
        for base_row, earlier in ((dict(row, suite="regression"), False), (row, True)):
            verdict = test_loop._judge_base(base_row, 0, output, [], [], [], earlier_step=earlier)
            self.assertEqual((verdict["status"], verdict["counts"]["ran"], verdict["counts"]["failed"]),
                             ("counted", 1, 1))
        row = {"command": "wrapped-test", "suite": "focused", "ids": ["missing"]}
        self.assertEqual(self.status(row, 0, output), "ids-missing")

    def test_the_battleship_filter_that_matched_nothing_is_refused(self):
        self.assertEqual(self.status(self.FOCUSED, 0, JEST_SKIPPED), "no-tests")

    def test_pass_needs_count_and_every_listed_id(self):
        self.assertEqual(self.status(self.FOCUSED, 0, JEST_PASS), "passed")
        row = dict(self.FOCUSED, ids=["TC-9", "TC-11"])
        self.assertEqual(self.status(row, 0, JEST_PASS), "ids-missing")
        self.assertEqual(self.status(dict(self.FOCUSED, min_tests=3), 0, JEST_PASS), "too-few-tests")
        self.assertEqual(self.status(self.FOCUSED, 1, JEST_RED), "failed")

    def test_uncounted_output(self):
        focused = {"command": "./run", "suite": "focused"}
        regression = {"command": "./run-all", "suite": "regression"}
        self.assertEqual(self.status(focused, 0, "ok\n"), "uncounted")
        self.assertEqual(self.status(dict(focused, ids=["TC-9"]), 0, "TC-9 ok\n"), "passed")
        self.assertEqual(self.status(regression, 0, "ok\n"), "passed-uncounted")
        self.assertEqual(self.status(dict(regression, min_tests=1), 0, "ok\n"), "uncounted")

    def base(self, row: dict, code: int, output: str, *, exempt=(), added=()) -> dict:
        """The base run's judgement (the test stage's RED check): new IDs must fail on the item's base."""
        return test_loop._judge_base(row, code, output, list(exempt), [], list(added))

    def test_an_unread_base_outcome_points_at_the_platform_cards(self):
        """A reporter the reader cannot read is refused with a pointer to the cards that name each platform's reporter."""
        row = {"command": "./org-tests", "suite": "focused", "ids": ["TC_1", "TC_2"]}
        verdict = self.base(row, 0, RESULTS_TABLE)
        self.assertEqual((verdict["status"], verdict["ids_unread"]), ("unread", ["TC_1", "TC_2"]))
        text = test_loop._explain_base(dict(row, **verdict))
        self.assertIn("named TC_1, TC_2 on the base, but no output line says whether it passed or failed", text)
        self.assertIn("platform card under references/platforms/", text)
        self.assertTrue(sorted((ROOT / "skills/shiploop/references/platforms").glob("*.md")), "the directory the text names holds cards")

    def test_red_on_the_base_needs_each_new_id_to_fail_not_a_setup_error(self):
        """The red check moved from a test-red stage to the test stage's base run (2026-10-10): each new ID is read
        from its own line, so a suite that never ran the test is not taken for a failing one."""
        row = {"command": "npm test -- -t TC-9", "suite": "focused", "ids": ["TC-9"]}
        self.assertEqual(self.base(row, 1, JEST_RED)["status"], "red")
        not_run = self.base(row, 1, JEST_SUITE_ERROR)
        self.assertEqual((not_run["status"], not_run["ids_unrun"]), ("not-run", ["TC-9"]))
        green = self.base(row, 0, JEST_PASS)
        self.assertEqual((green["status"], green["ids_passing"]), ("passes-on-base", ["TC-9"]))
        self.assertEqual(self.base(row, 1, "Ran 1 test in 0.01s\nOK\n")["status"], "not-run")
        # red_na exempts a characterisation test; with every ID exempt nothing is left to be red.
        self.assertEqual(self.base(row, 0, JEST_PASS, exempt=["TC-9"])["status"], "red")
        # a focused command without ids is judged by its exit code alone
        self.assertEqual(self.base({"command": "./t", "suite": "focused"}, 1, "boom\n")["status"], "red")
        self.assertEqual(self.base({"command": "./t", "suite": "focused"}, 0, "ok\n")["status"], "passes-on-base")
        # a regression command is only counted on the base
        self.assertEqual(self.base({"command": "npm test", "suite": "regression"}, 0, JEST_PASS)["status"], "counted")

    def test_a_load_failure_is_red_only_when_it_names_a_file_the_item_adds(self):
        """Owner decision 3 (2026-10-10): a new test that fails to load because a file the item adds is missing on the
        base counts as RED; a load failure that names no added file did not run the test."""
        row = {"command": "python3 -m unittest -v test_widgets", "suite": "focused", "ids": ["test_tc_1"]}
        self.assertEqual(self.base(row, 1, UNITTEST_LOAD_FAILURE)["status"], "not-run")
        red = self.base(row, 1, UNITTEST_LOAD_FAILURE, added=["widgets.py"])
        self.assertEqual((red["status"], red["load_failure_names"]), ("red", ["widgets.py"]))
        # a passing run is never red, whatever file it names
        self.assertEqual(self.base(row, 0, "test_tc_1 (test_widgets.T.test_tc_1) ... ok\nRan 1 test\nOK\n",
                                   added=["test_widgets.py"])["status"], "passes-on-base")

    def test_an_unloadable_unittest_module_reads_as_no_test_ran(self):
        """The W1 defect class for the most common Python runner: no listed ID, so only the count can refuse it."""
        row = {"command": "python3 -m unittest test_widgets", "suite": "focused"}
        self.assertEqual(self.status(row, 1, UNITTEST_LOAD_FAILURE), "no-tests")
        self.assertEqual(self.status(row, 1, UNITTEST_ONE_MODULE_LOADS), "failed")
        self.assertEqual(self.status(row, 1, UNITTEST_FAILING_AND_UNLOADABLE), "failed")


class OutcomesTests(unittest.TestCase):
    """``counts.outcomes``: per declared ID, the runner's own pass or fail mark on the line that names it."""

    def test_spec_and_tap_marks_are_read_per_id(self):
        ids = ["TC-1", "TC-2", "TC-3", "TC-4", "TC-5", "TC-7", "TC-8", "TC-99"]
        expected = {"TC-1": "passed", "TC-2": "passed", "TC-3": "missing", "TC-4": "missing", "TC-5": "failed",
                    "TC-7": "failed", "TC-8": "passed", "TC-99": "missing"}
        for name in ("fail-spec.txt", "fail-tap.txt", "fail-spec-color.txt"):
            with self.subTest(name):
                self.assertEqual(counts.outcomes(node(name), ids), expected)

    def test_each_runner_mark(self):
        cases = {
            JEST_PASS: {"TC-9": "passed", "TC-10": "passed", "TC-11": "missing"},
            JEST_RED: {"TC-9": "failed"},
            PYTEST_PASS: {"test_tc_9": "passed"},
            GO_VERBOSE: {"TestPlace": "passed", "TestSink": "failed"},
            MOCHA: {"TC-1": "passed"},
            "test_a (m.T.test_a) ... ok\ntest_b (m.T.test_b) ... FAIL\n": {"test_a": "passed", "test_b": "failed"},
            "test tc_1 ... ok\ntest tc_2 ... FAILED\n": {"tc_1": "passed", "tc_2": "failed"},
        }
        for output, expected in cases.items():
            with self.subTest(output=output[:40]):
                self.assertEqual(counts.outcomes(output, list(expected)), expected)

    def test_a_failure_mark_wins_over_a_pass_mark_for_the_same_id(self):
        self.assertEqual(counts.outcomes("✔ TC-1 first\n✖ TC-1 again\n", ["TC-1"]), {"TC-1": "failed"})

    def test_unittest_without_verbose_marks_the_failure_on_the_header_line_before_the_docstring(self):
        output = "F\n======\nFAIL: test_x (m.T.test_x)\nTC-3 rejects a bad cell\n------\nRan 1 test\n"
        self.assertEqual(counts.outcomes(output, ["TC-3"]), {"TC-3": "failed"})

    def test_a_name_without_an_outcome_mark_is_shown_not_passed(self):
        self.assertEqual(counts.outcomes("running TC-1\n", ["TC-1"]), {"TC-1": "shown"})

    def test_skip_lines_and_announcements_do_not_name_a_test(self):
        self.assertEqual(counts.outcomes("# Subtest: TC-1\nok 1 - TC-1 # SKIP\n", ["TC-1"]), {"TC-1": "missing"})

    def test_an_id_inside_a_longer_token_is_not_that_id(self):
        self.assertEqual(counts.outcomes("✔ TC-10 x\n", ["TC-1"]), {"TC-1": "missing"})

    def test_a_tap_line_naming_class_dot_method_is_read_and_a_results_table_row_is_only_shown(self):
        """The platform card for an org-run test tells the model to record the command with the tap reporter: its lines carry
        the mark first, while the default table (recorded in RESULTS_TABLE) names the test with the word after it."""
        tap = "1..2\nok 1 WidgetTest.TC_1\nnot ok 2 WidgetTest.TC_2\n"
        self.assertEqual(counts.outcomes(tap, ["TC_1", "TC_2"]), {"TC_1": "passed", "TC_2": "failed"})
        self.assertEqual(counts.outcomes(RESULTS_TABLE, ["TC_1", "TC_2"]), {"TC_1": "shown", "TC_2": "shown"})


TAP = ROOT / "test/fixtures/shiploop-tap"


def tap(name: str) -> str:
    return (TAP / name).read_text(encoding="utf-8")


def stream(points: int, *, failing: int = 0, plan_last: bool = False) -> str:
    """A flat TAP stream of ``points`` numbered points, the last ``failing`` of them ``not ok``."""
    lines = [("not ok " if number > points - failing else "ok ") + str(number) + " WidgetTest.case" + str(number)
             for number in range(1, points + 1)]
    plan = "1.." + str(points)
    return "\n".join(lines + [plan] if plan_last else [plan] + lines) + "\n"


class TapStreamTests(unittest.TestCase):
    """Plain TAP (``sf apex run test --result-format tap``, mocha's tap reporter): one flat stream whose ``1..N`` plan,
    first or last, declares exactly the points it prints, numbered 1..N in order.  The 2026-11-14 Grok chat trial's
    regression row printed ``1..9`` and nine ``ok N Class.method`` points and was refused as uncounted; its builder spent
    the visit on a wrapper that re-printed ``# tests N`` (docs/experiments/grok-chat-full-run-review-20261114)."""

    def assertRead(self, output: str, ran: int, failed: int = 0, exit_code: int = 0, runners=("tap",)) -> None:
        result = counts.count(output, exit_code)
        self.assertIsNotNone(result, output[:200])
        self.assertEqual((result["ran"], result["failed"], result["runners"]), (ran, failed, list(runners)), output[:200])

    def test_the_trials_native_output_is_counted_and_the_wrapper_output_is_read_once(self):
        self.assertRead(tap("apex-pass-9.tap"), 9)
        self.assertRead(tap("apex-pass-36.tap"), 36)
        self.assertRead(tap("apex-fail-19.tap"), 19, 3, exit_code=1)
        # The wrapper printed the native points and node-style totals: the node reader counts it, TAP is not read again.
        self.assertRead(tap("wrapped-38.tap"), 38, 2, exit_code=1, runners=("node",))

    def test_go_reads_no_native_point_as_a_package_line(self):
        """c38f6887: TAP once double counted through the Go reader; its package line must not take ``ok N name``."""
        for name in ("apex-pass-9.tap", "apex-pass-36.tap", "apex-fail-19.tap"):
            with self.subTest(name):
                self.assertIsNone(counts._go(tap(name)))

    def test_a_stream_with_its_runners_own_totals_stays_with_that_runner(self):
        mocha = stream(2) + "# tests 2\n# pass 2\n# fail 0\n"  # mocha's tap reporter: no `# cancelled`, so not node's
        self.assertRead(mocha, 2)
        node_tap = node("pass-tap.txt")
        self.assertEqual(counts.count(node_tap, 0)["runners"], ["node"])

    def test_the_plan_may_come_first_or_last_but_not_between_the_points(self):
        self.assertRead(stream(3), 3)
        self.assertRead(stream(3, plan_last=True), 3)
        self.assertIsNone(counts.count("ok 1 a\n1..2\nok 2 b\n", 0))

    def test_a_stream_whose_plan_and_points_disagree_is_not_read(self):
        cases = {
            "no plan": "ok 1 a\nok 2 b\n",
            "a truncated stream": "\n".join(stream(9).splitlines()[:6]) + "\n",
            "an extra point": stream(2) + "ok 3 extra\n",
            "two plans": "1..1\nok 1 a\n1..1\nok 1 b\n",
            "a repeated number": "1..2\nok 1 a\nok 1 b\n",
            "numbers out of order": "1..2\nok 2 a\nok 1 b\n",
            "a point with no number": "1..1\nok - a\n",
            "a bail out": "1..3\nok 1 a\nBail out! the database is down\n",
            "a nested subtest": "1..1\n    1..2\n    ok 1 x\n    ok 2 y\nok 1 group\n",
            "points indented two spaces": "1..1\n  ok 1 x\n  ok 2 y\n  1..2\nok 1 group\n",
            "a tab-indented point": "1..1\n\tok 1 x\nok 1 group\n",
        }
        for case, output in cases.items():
            with self.subTest(case):
                self.assertIsNone(counts.count(output, 0))

    def test_bail_out_words_in_a_comment_or_a_title_change_nothing(self):
        self.assertRead("1..1\n# Bail out! is only a phrase here\nok 1 says Bail out! and passes\n", 1)

    def test_an_empty_plan_reads_as_zero_tests(self):
        self.assertRead("1..0 # skip the org is not configured\n", 0)

    def test_comments_blank_lines_versions_crlf_and_yaml_blocks_are_not_points(self):
        output = ("TAP version 14\r\n1..2\r\n# a comment\r\n\r\nok 1 a\r\nnot ok 2 b\r\n  ---\r\n  message: boom\r\n"
                  "    ok 9 TC-9\r\n  1..3\r\n  ...\r\n")
        self.assertRead(output, 2, 1, exit_code=1)
        # Inside a block every line is skipped up to its `...`, a column-0 plan or bail out included: the block decides.
        quoted = "1..1\nnot ok 1 a\n  ---\n1..3\nBail out! quoted from a log\nok 2 also quoted\n  ...\n"
        self.assertRead(quoted, 1, 1, exit_code=1)

    def test_skip_and_todo_directives_follow_tap_14(self):
        """TAP 14: the directive starts at the first unescaped `#` after whitespace, SKIP or TODO with any suffix, in any
        case.  A SKIP or TODO point did not run, so its `not ok` is no failure; an escaped `\\#` is the description's."""
        output = ("1..6\nok 1 runs\nok 2 skipped one # SKIP no org\nok 3 later # skipped\nnot ok 4 known # TODO fix\n"
                  "not ok 5 counts \\# TODO in its title and fails\nok 6 handles # of items # SKIP not first\n")
        self.assertRead(output, 3, 1, exit_code=1)

    def test_named_and_outcomes_agree_with_the_count_on_tap_points(self):
        output = ("1..4\nok 1 TC-1\nok 2 TC-2 # todoLater\nnot ok 3 TC-3 \\# SKIP is part of the title\n"
                  "ok 4 TC-4 # Skipped\n")
        ids = ["TC-1", "TC-2", "TC-3", "TC-4"]
        names = counts.named(output, ids)
        self.assertEqual((names["shown"], names["missing"]), (["TC-1", "TC-3"], ["TC-2", "TC-4"]))
        self.assertEqual(counts.outcomes(output, ids),
                         {"TC-1": "passed", "TC-2": "missing", "TC-3": "failed", "TC-4": "missing"})
        self.assertRead(output, 2, 1, exit_code=1)
        # Other runners' lines keep their own marks: a `#todo` word in a jest title is no directive.
        self.assertEqual(counts.named("✓ TC-5 renders #todoList (3 ms)\n", ["TC-5"])["shown"], ["TC-5"])
        # The first `#` after whitespace decides: a title `#` that starts no directive hides no later `# SKIP` from the
        # count either, and `named` agrees (before the shared rule it hid TC-6 on the word after the second `#`).
        first = "1..1\nok 1 TC-6 handles # of items # SKIP\n"
        self.assertRead(first, 1)
        self.assertEqual(counts.named(first, ["TC-6"])["shown"], ["TC-6"])

    def test_an_indented_tap_point_is_judged_by_the_same_directive_rule(self):
        """`_skip_line` reads an indented point (a node subtest) by the TAP 14 rule too, where the plan named only
        column-0 points: node's own totals honour its subtests' directives, so `named` should.  Pinned on purpose; no
        retained output changes (2,789 retained (output, ids) rows read the same, review round 1)."""
        self.assertEqual(counts.named("    ok 2 - TC-2 # todoLater\n", ["TC-2"])["missing"], ["TC-2"])
        self.assertEqual(counts.named("    ok 3 - TC-3 \\# SKIP is its title\n", ["TC-3"])["shown"], ["TC-3"])

    def test_a_yaml_block_does_not_change_the_count_and_its_text_still_names_ids(self):
        """Pinned: `named` reads every non-skip line, a YAML diagnostic included, as it reads any runner's failure text."""
        output = "1..1\nnot ok 1 TC-1\n  ---\n  message: TC-9 was expected to pass first\n  ...\n"
        self.assertRead(output, 1, 1, exit_code=1)
        self.assertEqual(counts.named(output, ["TC-9"])["shown"], ["TC-9"])

    def test_exit_status_5_with_a_tap_stream_reads_the_stream(self):
        """pytest's exit-5 guess comes last: a declared plan checked against its points is evidence, a status is not.  The
        one registered difference from the earlier reader (it read 0 runs here)."""
        self.assertRead("1..1\nok 1 worked\n", 1, exit_code=5)
        self.assertEqual(counts.count("", 5), {"ran": 0, "failed": 0, "runners": ["pytest"]})
        # pytest's own zero-test line is its evidence, whatever the status.
        self.assertEqual(counts.count("============ no tests ran in 0.01s ============\n", 0)["runners"], ["pytest"])

    def test_known_limits_are_pinned(self):
        # A point whose title starts with a duration reads as a Go package line: Go's reader matches, so TAP never runs.
        self.assertEqual(counts.count("1..2\nok 1 0.12s worked\nnot ok 2 failed case\n", 0),
                         {"ran": 1, "failed": 0, "runners": ["go"]})
        self.assertEqual(counts.count("1..2\nok 1 0.12s worked\nnot ok 2 failed case\n# tests 2\n# pass 1\n# fail 1\n"
                                      "# cancelled 0\n", 1)["runners"], ["go", "node"])
        # The judge reads stdout and stderr together, as jest's summary on stderr needs: a stream there is read too.
        self.assertEqual(counts.count("\n" + stream(2), 0)["runners"], ["tap"])

    def test_the_runner_list_names_tap(self):
        self.assertTrue(counts.RUNNERS.endswith("pytest, tap"), counts.RUNNERS)


class TapJudgeTests(unittest.TestCase):
    """What the newly readable count lets the judge hold a TAP command to."""

    REGRESSION = {"command": "sf apex run test --class-names WidgetSecurityTest --result-format tap",
                  "suite": "regression", "min_tests": 3}

    def status(self, row: dict, code: int, output: str) -> str:
        return test_loop.judge(row, code, output)["status"]

    def test_the_trials_regression_row_passes_and_its_floor_holds(self):
        self.assertEqual(self.status(self.REGRESSION, 0, tap("apex-pass-9.tap")), "passed")  # was `uncounted`
        self.assertEqual(self.status(dict(self.REGRESSION, min_tests=10), 0, tap("apex-pass-9.tap")), "too-few-tests")

    def test_a_focused_row_with_ids_is_now_held_to_its_minimum(self):
        row = {"command": "sf apex run test --class-names WidgetControllerTest --result-format tap", "suite": "focused",
               "ids": ["setupMissingAndSave", "toolRoundTrip", "confirmationLifecycle"], "min_tests": 8}
        verdict = test_loop.judge(row, 0, tap("apex-pass-36.tap"))
        self.assertEqual((verdict["status"], verdict["counts"]["ran"]), ("passed", 36))
        self.assertEqual(self.status(dict(row, min_tests=40), 0, tap("apex-pass-36.tap")), "too-few-tests")

    def test_failures_an_empty_plan_and_a_check_row_are_judged_from_the_stream(self):
        self.assertEqual(self.status(self.REGRESSION, 0, tap("apex-fail-19.tap")), "failed")  # exit 0, `not ok` points
        self.assertEqual(self.status(self.REGRESSION, 0, "1..0\n"), "no-tests")
        check = {"command": "./proof", "suite": "check"}
        self.assertEqual(self.status(check, 0, "1..0\n"), "no-tests")
        self.assertEqual(self.status(check, 0, stream(3, failing=1)), "failed")
        self.assertEqual(self.status(check, 0, stream(3)), "passed")

    def test_an_unread_stream_keeps_the_old_policy(self):
        """`None` is not a refusal: a focused row whose ids all show, and a check, still pass on output not read."""
        focused = {"command": "./run", "suite": "focused", "ids": ["TC-1"]}
        self.assertEqual(self.status(focused, 0, "1..2\nok 1 TC-1\n"), "passed")  # a truncated stream: not read
        self.assertEqual(self.status({"command": "./c", "suite": "check"}, 0, "1..2\nok 1 a\n"), "passed")
        self.assertEqual(self.status(self.REGRESSION, 0, "1..2\nok 1 a\n"), "uncounted")

    def test_harness_evidence_may_be_a_tap_stream(self):
        run = {"code": "U1", "layer": "unit", "command": "sf apex run test --result-format tap", "evidence": "/tmp/x.tap"}
        test_layers.check_harness_output(run, tap("apex-pass-9.tap"))  # accepted: it ran nine tests
        with self.assertRaisesRegex(test_layers.LayerError, "ran no test"):
            test_layers.check_harness_output(run, "1..0\n")


NODE = ROOT / "test/fixtures/shiploop-node-test"


def node(name: str) -> str:
    return (NODE / name).read_text(encoding="utf-8")


class NodeTestRunnerTests(unittest.TestCase):
    """``node --test`` output as Node 25 prints it (see the fixtures README): spec, TAP, ANSI-coloured, a load failure.

    A skipped or todo test is not a test that ran; a title that merely contains ``pending``, ``skip`` or ``todo`` is."""

    def assertRan(self, name: str, ran: int, failed: int, code: int = 0) -> None:
        result = counts.count(node(name), code)
        self.assertIsNotNone(result, name)
        self.assertEqual((result["ran"], result["failed"]), (ran, failed), name)
        self.assertEqual(result["runners"], ["node"], name)

    def test_the_spec_and_tap_reporters_are_counted(self):
        self.assertRan("pass-spec.txt", 2, 0)
        self.assertRan("pass-tap.txt", 2, 0)
        self.assertRan("fail-spec.txt", 5, 1, code=1)
        self.assertRan("fail-tap.txt", 5, 1, code=1)

    def test_colour_codes_do_not_change_the_count_or_the_names(self):
        self.assertRan("fail-spec-color.txt", 5, 1, code=1)
        shown = counts.named(node("fail-spec-color.txt"), ["TC-2", "TC-3", "TC-7"])
        self.assertEqual((shown["shown"], shown["missing"]), (["TC-2", "TC-7"], ["TC-3"]))

    def test_a_file_that_cannot_be_loaded_is_not_a_test_that_ran(self):
        self.assertRan("load-spec.txt", 0, 0, code=1)
        self.assertRan("load-tap.txt", 0, 0, code=1)

    def test_reporters_without_a_summary_are_not_guessed(self):
        self.assertIsNone(counts.count(node("pass-dot.txt"), 0))
        self.assertIsNone(counts.count(node("fail-junit.txt"), 1))

    def test_a_skip_is_read_from_the_runner_syntax_not_from_a_word_in_the_title(self):
        ids = ["TC-1", "TC-2", "TC-3", "TC-4"]
        for name in ("pass-spec.txt", "pass-tap.txt"):
            with self.subTest(name):
                names = counts.named(node(name), ids)
                self.assertEqual(names["shown"], ["TC-1", "TC-2"])  # TC-2 says "pending" in its title and ran
                self.assertEqual(names["missing"], ["TC-3", "TC-4"])  # skipped and todo tests did not run

    def test_existing_runners_keep_their_skip_lines(self):
        for line in ("test_a.py::TC-5 SKIPPED (reason)", "test_x (m.C.TC-5) ... skipped 'why'", "--- SKIP: TC-5",
                     "  - TC-5", "  \u2193 TC-5 [skipped]", "ok 5 - TC-5 # SKIP"):
            with self.subTest(line=line):
                self.assertEqual(counts.named(line + "\n", ["TC-5"])["missing"], ["TC-5"])
        self.assertEqual(counts.named("--- PASS: TC-5 (0.00s)\n", ["TC-5"])["shown"], ["TC-5"])
        self.assertEqual(counts.named("    \u2713 TC-5 pending cell\n", ["TC-5"])["shown"], ["TC-5"])

    def test_a_test_runner_recorded_as_suite_check_is_still_refused_when_it_ran_nothing(self):
        """Live finding (Sonnet 2026-10-07, release-verify): `node --test` was recorded as suite `check`, judged by exit
        code alone with counts null; zero tests would have passed. Output that shows a runner summary is counted."""
        check = {"command": "node --test", "suite": "check"}
        zero = "ℹ tests 0\nℹ suites 0\nℹ pass 0\nℹ fail 0\nℹ cancelled 0\nℹ skipped 0\nℹ todo 0\n"
        self.assertEqual(test_loop.judge(check, 0, zero)["status"], "no-tests")
        ran = test_loop.judge(check, 0, node("pass-spec.txt"))
        self.assertEqual((ran["status"], ran["counts"]["ran"]), ("passed", 2))
        self.assertEqual(test_loop.judge(check, 1, node("fail-spec.txt"))["status"], "failed")
        # a command that is not a test runner is still judged by its exit code
        self.assertEqual(test_loop.judge(check, 0, "")["status"], "passed")
        self.assertEqual(test_loop.judge(check, 1, "")["status"], "failed")

    def test_the_judge_refuses_a_node_load_failure_and_accepts_the_real_runs(self):
        focused = {"command": "node --test", "suite": "focused"}
        status = lambda row, code, name: test_loop.judge(row, code, node(name))["status"]  # noqa: E731
        self.assertEqual(status(focused, 1, "load-spec.txt"), "no-tests")
        self.assertEqual(status(focused, 0, "pass-spec.txt"), "passed")
        self.assertEqual(status(dict(focused, min_tests=3), 0, "pass-spec.txt"), "too-few-tests")
        self.assertEqual(status(dict(focused, ids=["TC-3"]), 0, "pass-tap.txt"), "ids-missing")
        self.assertEqual(status(focused, 1, "fail-spec.txt"), "failed")
        base = lambda name, code, added: test_loop._judge_base(  # noqa: E731
            dict(focused, ids=["TC-7"]), code, node(name), [], [], added)["status"]
        self.assertEqual(base("fail-spec.txt", 1, []), "red")
        self.assertEqual(base("load-spec.txt", 1, []), "not-run")
        self.assertEqual(base("load-spec.txt", 1, ["missing.js"]), "red")
        self.assertEqual(status(focused, 0, "pass-dot.txt"), "uncounted")


class HostDependentDriftTests(unittest.TestCase):
    """B2: a system case that needs a host tool (a browser) must not run in the project's default suite.

    The delivered Battleship repo's plain `node --test` ran two Chrome cases and needed macOS Chrome, and every gate passed
    it.  A system row marks `host_dependent`; at system-test ShipLoop also runs the accepted regression commands and
    refuses when a marked id is shown (run, pass or fail) in their output."""

    SYSTEM = {"command": "node --test test/system.test.js", "suite": "focused", "ids": ["TC-4", "TC-15"],
              "host_dependent": True}
    REGRESSION = {"command": "node --test", "suite": "regression", "min_tests": 2}

    def state(self, repo: Path) -> dict:
        return {
            "repo": str(repo), "work_items": [{"id": "W1"}],
            "history": [
                {"action": "a-sys", "stage": "system-test-author", "workitem": None, "outcome": "done"},
                {"action": "a-plan", "stage": "step-plan", "workitem": "W1", "outcome": "done"}],
            "accepted": {
                "a-sys": {"outcome": "done", "system_commands": [self.SYSTEM]},
                "a-plan": {"outcome": "done", "test_commands": [self.REGRESSION]}}}

    def run_system_test(self, default_suite_output: str):
        import tempfile
        calls = []

        def runner(argv, cwd, timeout, input_bytes=b"", env=None):
            command = argv[-1]
            calls.append(command)
            if command == self.SYSTEM["command"]:
                return "ok", 0, node("pass-spec.txt").replace("TC-1 ", "TC-4 ").replace("TC-2 ", "TC-15 ").encode(), b""
            return "ok", 0, default_suite_output.encode(), b""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            writes, refusal = test_loop.verify(root, self.state(root), "", "a-run", "system-test", runner=runner)
        return calls, writes, refusal

    def test_a_marked_id_shown_by_the_default_suite_is_refused_with_the_remedy(self) -> None:
        shows = "✔ TC-4 opens the page in Chrome (30ms)\n✔ TC-9 rules (1ms)\nℹ tests 2\nℹ pass 2\nℹ fail 0\nℹ cancelled 0\n"
        calls, writes, refusal = self.run_system_test(shows)
        self.assertEqual(calls, [self.SYSTEM["command"], self.REGRESSION["command"]])
        self.assertIn("TC-4", refusal)
        self.assertIn("host-dependent", refusal)
        self.assertIn("opt-in", refusal)
        record = next(iter(writes.values()))
        self.assertIn("host-dependent-in-default-suite", record)

    def test_the_default_suite_that_skips_or_omits_the_marked_ids_passes(self) -> None:
        for name, output in (
                ("omitted", "✔ TC-9 rules (1ms)\n✔ TC-10 rules (1ms)\nℹ tests 2\nℹ pass 2\nℹ fail 0\nℹ cancelled 0\n"),
                ("skipped", "﹣ TC-4 needs Chrome (0.1ms) # set BROWSER=1\n✔ TC-9 rules (1ms)\n✔ TC-10 (1ms)\n"
                            "ℹ tests 3\nℹ pass 2\nℹ fail 0\nℹ cancelled 0\nℹ skipped 1\n")):
            with self.subTest(name):
                _calls, _writes, refusal = self.run_system_test(output)
                self.assertEqual(refusal, "")

    def test_without_a_marked_row_the_default_suite_is_not_run_at_system_test(self) -> None:
        import tempfile
        state_calls = []

        def runner(argv, cwd, timeout, input_bytes=b"", env=None):
            state_calls.append(argv[-1])
            return "ok", 0, node("pass-spec.txt").encode(), b""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            state = self.state(root)
            state["accepted"]["a-sys"]["system_commands"] = [dict(self.SYSTEM)]
            del state["accepted"]["a-sys"]["system_commands"][0]["host_dependent"]
            _writes, refusal = test_loop.verify(root, state, "", "a-run", "system-test", runner=runner)
        self.assertEqual(state_calls, [self.SYSTEM["command"]])

    def test_a_regression_command_folded_into_a_focused_row_is_still_run_as_the_default_suite(self) -> None:
        """U9: a regression row that repeats a focused row's command folds into it (``regression: true``); the drift
        check must still run that command as the default suite."""
        import tempfile
        calls = []

        def runner(argv, cwd, timeout, input_bytes=b"", env=None):
            calls.append(argv[-1])
            if argv[-1] == self.SYSTEM["command"]:
                return "ok", 0, node("pass-spec.txt").replace("TC-1 ", "TC-4 ").replace("TC-2 ", "TC-15 ").encode(), b""
            return "ok", 0, "✔ TC-4 opens the page in Chrome (30ms)\nℹ tests 1\nℹ pass 1\nℹ fail 0\n".encode(), b""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            state = self.state(root)
            focused = {"command": "node --test", "suite": "focused", "ids": ["TC-9"]}
            state["accepted"]["a-plan"]["test_commands"] = test_loop.normalise_commands(
                [focused, dict(self.REGRESSION, ids=["TC-9"])])
            self.assertEqual(state["accepted"]["a-plan"]["test_commands"],
                             [dict(focused, min_tests=2, regression=True)])
            _writes, refusal = test_loop.verify(root, state, "", "a-run", "system-test", runner=runner)
        self.assertEqual(calls, [self.SYSTEM["command"], "node --test"])
        self.assertIn("host-dependent", refusal)

    # A hosted runtime: the test-strategy target that keeps state (no platform knowledge needed), and the command a platform
    # card lists under Remote tests (the Salesforce card lists `sf apex run test`).
    HOSTED = {"command": "hosted-runner --suite all", "suite": "regression", "min_tests": 1, "target": "hosted-runtime"}
    PLATFORM = "sf apex run test --target-org de --class-names GymTest --synchronous"
    SHOWS_MARKED = "✔ TC-4 runs on the hosted runtime (30ms)\nℹ tests 1\nℹ pass 1\nℹ fail 0\nℹ cancelled 0\n"

    def hosted_state(self, repo: Path, regression: list, system: dict | None = None) -> dict:
        state = self.state(repo)
        state["history"].insert(0, {"action": "a-ts", "stage": "test-strategy", "workitem": None, "outcome": "done"})
        state["accepted"]["a-ts"] = {"outcome": "done", "targets": [
            {"target": "hosted-runtime", "keeps_state": "yes", "base_state_route": "redeploy the base"}]}
        state["accepted"]["a-plan"]["test_commands"] = regression
        if system is not None:
            state["accepted"]["a-sys"]["system_commands"] = [system]
        return state

    def system_verify(self, make_state, outputs: dict):
        """(commands run, refusal) for a system-test verify whose runner answers ``outputs[command]``."""
        import tempfile
        calls = []

        def runner(argv, cwd, timeout, input_bytes=b"", env=None):
            calls.append(argv[-1])
            return "ok", 0, outputs[argv[-1]].encode(), b""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            _writes, refusal = test_loop.verify(root, make_state(root), "", "a-run", "system-test", runner=runner)
        return calls, refusal

    def system_output(self) -> str:
        return node("pass-spec.txt").replace("TC-1 ", "TC-4 ").replace("TC-2 ", "TC-15 ")

    def test_a_regression_command_on_a_target_that_keeps_state_is_not_default_suite_drift(self) -> None:
        """Stage-prompt review (2026-10-31): in 3 of 3 Salesforce runs the project's own platform test command was both a
        recorded regression command and a marked system row, so every run took a send-back and then dropped the mark or
        demoted the suite.  A command that tests a hosted runtime is the project's default runtime, not an optional tool
        the default suite could do without: it is neither run nor read as drift, and the mark stays true."""
        system = dict(self.SYSTEM, command=self.HOSTED["command"])
        calls, refusal = self.system_verify(
            lambda root: self.hosted_state(root, [dict(self.HOSTED)], system),
            {self.HOSTED["command"]: self.system_output()})
        self.assertEqual(calls, [self.HOSTED["command"]])  # once, as the system row; never again as the default suite
        self.assertEqual(refusal, "")

    def test_a_platform_cards_remote_test_command_is_not_default_suite_drift(self) -> None:
        """The six archived refusals (chess, gym, development, battleship candidate) were all `sf apex run test`: a command
        the Salesforce card lists under Remote tests, which ShipLoop already refuses to run on a base."""
        system = dict(self.SYSTEM, command=self.PLATFORM)
        regression = {"command": self.PLATFORM, "suite": "regression", "min_tests": 1}
        calls, refusal = self.system_verify(
            lambda root: self.hosted_state(root, [regression], system), {self.PLATFORM: self.system_output()})
        self.assertEqual(calls, [self.PLATFORM])
        self.assertEqual(refusal, "")

    def test_a_local_default_suite_beside_a_hosted_one_is_still_checked_for_the_marked_ids(self) -> None:
        """The isolation the gate exists for stays: a browser case in a plain local suite is refused even when the project
        also has a hosted regression command."""
        outputs = {self.SYSTEM["command"]: self.system_output(), self.REGRESSION["command"]: self.SHOWS_MARKED,
                   self.HOSTED["command"]: self.SHOWS_MARKED}
        calls, refusal = self.system_verify(
            lambda root: self.hosted_state(root, [dict(self.HOSTED), dict(self.REGRESSION)]), outputs)
        self.assertEqual(calls, [self.SYSTEM["command"], self.REGRESSION["command"]])  # the hosted one is not run
        self.assertIn("host-dependent", refusal)
        self.assertIn("TC-4", refusal)

    def test_host_dependent_is_a_boolean_true_and_nothing_else(self) -> None:
        row = {"command": "x", "suite": "focused", "ids": ["TC-1"], "host_dependent": True}
        self.assertTrue(test_loop.normalise_commands([row])[0]["host_dependent"])
        for bad in (False, "yes", 1):
            with self.subTest(bad=bad), self.assertRaises(test_loop.TestLoopError):
                test_loop.normalise_commands([dict(row, host_dependent=bad)])

    def test_default_suite_drift_records_parsed_counts_and_measured_seconds(self) -> None:
        import json
        import tempfile
        tap_output = "TAP version 13\n1..1\nok 1 - smoke\n"
        now = 0.0

        def fake_clock() -> float:
            nonlocal now
            now += 0.25
            return now

        def runner(argv, cwd, timeout, input_bytes=b"", env=None):
            if argv[-1] == self.SYSTEM["command"]:
                return "ok", 0, self.system_output().encode(), b""
            return "ok", 0, tap_output.encode(), b""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            writes, refusal = test_loop.verify(
                root, self.state(root), "", "a-run", "system-test", runner=runner, clock=fake_clock
            )
        self.assertEqual(refusal, "")
        record = json.loads(next(iter(writes.values())).split("```shiploop-state\n", 1)[1].rsplit("\n```", 1)[0])
        drift_row = next(row for row in record["runs"] if row["command"] == self.REGRESSION["command"])
        self.assertEqual(drift_row["seconds"], 0.25)
        self.assertIsInstance(drift_row.get("counts"), dict)
        self.assertEqual(drift_row["counts"]["ran"], 1)
        self.assertEqual(drift_row["counts"]["failed"], 0)


class InnerHostDependentDriftTests(unittest.TestCase):
    """Inner stages inspect already-executed local regression runs for ``host_dependent`` IDs in place."""

    FOCUSED = {"command": "HOST_E2E=1 node --test scripts/e2e.mjs", "suite": "focused",
               "ids": ["TC-4", "TC-5"], "host_dependent": True}
    REGRESSION = {"command": "node --test", "suite": "regression", "min_tests": 2}
    FOCUSED_OUT = "✔ TC-4 host check A (10ms)\n✔ TC-5 host check B (10ms)\nℹ tests 2\nℹ pass 2\nℹ fail 0\nℹ cancelled 0\n"
    LEAK_PASS_OUT = ("✔ TC-4 host check A (10ms)\n✔ TC-1 unit A (1ms)\n✔ TC-2 unit B (1ms)\n"
                     "ℹ tests 3\nℹ pass 3\nℹ fail 0\nℹ cancelled 0\n")
    LEAK_FAIL_OUT = ("✖ TC-4 host check A (10ms)\n✔ TC-1 unit A (1ms)\n✔ TC-2 unit B (1ms)\n"
                     "ℹ tests 3\nℹ pass 2\nℹ fail 1\nℹ cancelled 0\n")
    CLEAN_OUT = ("﹣ TC-4 host check A (0.1ms) # skipped\n✔ TC-1 unit A (1ms)\n✔ TC-2 unit B (1ms)\n"
                 "ℹ tests 3\nℹ pass 2\nℹ fail 0\nℹ cancelled 0\nℹ skipped 1\n")
    OMITTED_OUT = "✔ TC-1 unit A (1ms)\n✔ TC-2 unit B (1ms)\nℹ tests 2\nℹ pass 2\nℹ fail 0\nℹ cancelled 0\n"

    def state(self, repo: Path, commands: list | None = None, *, extra_steps: bool = False) -> dict:
        plan_commands = [dict(self.FOCUSED), dict(self.REGRESSION)] if commands is None else commands
        history = [{"action": "a-plan", "stage": "step-plan", "workitem": "W1", "outcome": "done"}]
        accepted: dict = {"a-plan": {"outcome": "done", "test_commands": plan_commands}}
        if extra_steps:
            history.insert(0, {"action": "a-spec", "stage": "test-spec", "workitem": "W1", "outcome": "done"})
            history.append({"action": "a-impl-1", "stage": "implement", "workitem": "W1", "outcome": "done"})
            accepted["a-spec"] = {"outcome": "done", "test_cases": [
                {"id": "TC-1", "criterion": "C1"}, {"id": "TC-4", "criterion": "C2"}]}
            accepted["a-impl-1"] = {"outcome": "done"}
            accepted["a-plan"]["steps"] = [{"id": "S1", "criteria": ["C1"]}, {"id": "S2", "criteria": ["C2"]}]
        return {"repo": str(repo), "work_items": [{"id": "W1"}], "history": history, "accepted": accepted}

    def run_stage(self, stage: str, outputs: dict, *, commands: list | None = None,
                  make_state=None, count: bool = True, action: str = "a-test"):
        import tempfile
        calls = []

        def runner(argv, cwd, timeout, input_bytes=b"", env=None):
            command = argv[-1]
            calls.append(command)
            spec = outputs[command]
            if isinstance(spec, tuple):
                return spec[0], spec[1], spec[2].encode(), spec[3].encode() if len(spec) > 3 else b""
            return "ok", 0, spec.encode(), b""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            st = self.state(root, commands) if make_state is None else make_state(root)
            writes, refusal = test_loop.verify(root, st, "W1", action, stage, runner=runner, count=count)
            for rel, text in writes.items():
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(text, encoding="utf-8")
            counts_after = test_loop.action_counts(root, action)
        return calls, writes, refusal, counts_after

    def test_inner_test_and_document_refuse_leaked_host_dependent_id_in_place_without_extra_runs(self) -> None:
        for stage, count in (("test", True), ("test", False), ("document", True)):
            with self.subTest(stage=stage, count=count):
                calls, writes, refusal, counts_after = self.run_stage(
                    stage, {self.FOCUSED["command"]: self.FOCUSED_OUT, self.REGRESSION["command"]: self.LEAK_PASS_OUT},
                    count=count)
                self.assertEqual(calls, [self.FOCUSED["command"], self.REGRESSION["command"]])  # zero extra runs
                self.assertIn("TC-4", refusal)
                self.assertIn("the step plan marks as needing a host tool", refusal)
                self.assertNotIn("the system tests mark", refusal)
                self.assertIn("send-back", refusal)
                self.assertNotIn(self.REGRESSION["command"], counts_after)  # drifted regression run did not poison floor
                record_text = next(iter(writes.values()))
                self.assertIn(test_loop.DRIFT_STATUS, record_text)
                if not count:
                    self.assertIn(test_loop.check_path("a-test"), writes)

    def test_leaked_regression_failure_uncounted_and_truncated_output_still_trigger_drift(self) -> None:
        uncounted_out = "ok - TC-4 host leaked\n"
        long_pad = "\n".join(f"✔ ok line {i} (1ms)" for i in range(400))  # > 6000 chars pushed after TC-4
        truncated_out = f"✔ TC-4 early host test (5ms)\n{long_pad}\n✔ TC-1 (1ms)\n✔ TC-2 (1ms)\nℹ tests 3\nℹ pass 3\nℹ fail 0\n"
        cases = (
            ("failed-exit", ("ok", 1, self.LEAK_FAIL_OUT)),
            ("passed-uncounted", ("ok", 0, uncounted_out)),
            ("beyond-tail-chars", ("ok", 0, truncated_out)),
        )
        for name, spec in cases:
            with self.subTest(name=name):
                cmds = [dict(self.FOCUSED), {"command": "node --test", "suite": "regression"}]
                calls, _writes, refusal, counts_after = self.run_stage(
                    "test", {self.FOCUSED["command"]: self.FOCUSED_OUT, "node --test": spec}, commands=cmds)
                self.assertEqual(len(calls), 2)
                self.assertIn("TC-4", refusal)
                self.assertNotIn("node --test", counts_after)

    def test_fix_after_drift_retry_does_not_suffer_floor_poisoning(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "tests").mkdir()
            st = self.state(root)
            calls = []

            def run_once(reg_output: str, count: bool = True):
                def runner(argv, cwd, timeout, input_bytes=b"", env=None):
                    cmd = argv[-1]
                    calls.append(cmd)
                    out = self.FOCUSED_OUT if cmd == self.FOCUSED["command"] else reg_output
                    return "ok", 0, out.encode(), b""
                writes, refusal = test_loop.verify(root, st, "W1", "a-test", "test", runner=runner, count=count)
                for rel, text in writes.items():
                    (root / rel).parent.mkdir(parents=True, exist_ok=True)
                    (root / rel).write_text(text, encoding="utf-8")
                return refusal

            first_refusal = run_once(self.LEAK_PASS_OUT, count=True)  # leaked 3 tests including TC-4
            self.assertIn("TC-4", first_refusal)
            self.assertNotIn(self.REGRESSION["command"], test_loop.action_counts(root, "a-test"))
            # Model excludes TC-4 so regression now runs 2 tests instead of 3: check & complete must both pass.
            self.assertEqual(run_once(self.OMITTED_OUT, count=False), "")
            self.assertEqual(run_once(self.CLEAN_OUT, count=True), "")
            self.assertEqual(test_loop.action_counts(root, "a-test")[self.REGRESSION["command"]], 2)
            self.assertEqual(len(calls), 6)

    def test_folded_focused_regression_is_checked_while_host_dependent_and_hosted_rows_are_skipped(self) -> None:
        folded = {"command": "node --test test/unit.test.js", "suite": "focused",
                  "ids": ["TC-1", "TC-2"], "min_tests": 2, "regression": True}
        hosted_target = {"command": "hosted-runner --suite all", "suite": "regression",
                         "min_tests": 1, "target": "hosted-runtime"}
        platform_remote = {"command": "sf apex run test --target-org de --synchronous",
                           "suite": "regression", "min_tests": 1}

        def make_hosted_state(root: Path) -> dict:
            st = self.state(root, commands=[dict(self.FOCUSED), hosted_target, platform_remote])
            st["history"].insert(0, {"action": "a-ts", "stage": "test-strategy", "workitem": None, "outcome": "done"})
            st["accepted"]["a-ts"] = {"outcome": "done", "targets": [
                {"target": "hosted-runtime", "keeps_state": "yes", "base_state_route": "redeploy"}]}
            return st

        # Hosted/remote regression commands printing TC-4 are NOT refused as drift, even if they run.
        calls, _writes, refusal, _ = self.run_stage(
            "test",
            {self.FOCUSED["command"]: self.FOCUSED_OUT,
             hosted_target["command"]: self.LEAK_PASS_OUT,
             platform_remote["command"]: self.LEAK_PASS_OUT},
            make_state=make_hosted_state)
        self.assertEqual(refusal, "")
        self.assertEqual(len(calls), 3)

        # Sibling local folded focused+regression printing TC-4 IS refused as drift.
        calls, _writes, refusal, _ = self.run_stage(
            "test",
            {self.FOCUSED["command"]: self.FOCUSED_OUT,
             folded["command"]: self.LEAK_PASS_OUT,
             hosted_target["command"]: self.OMITTED_OUT},
            commands=[dict(self.FOCUSED), folded, hosted_target])
        self.assertIn("TC-4", refusal)
        self.assertEqual(len(calls), 3)

        # If a command is both regression and host_dependent, it is not flagged against itself.
        self_marked = {"command": "HOST_E2E=1 node --test", "suite": "focused",
                       "ids": ["TC-4"], "host_dependent": True, "regression": True}
        _calls, _writes, refusal, _ = self.run_stage(
            "test", {self_marked["command"]: self.FOCUSED_OUT}, commands=[self_marked])
        self.assertEqual(refusal, "")

    def test_timeout_not_overwritten_and_multistep_held_back_regression_not_executed(self) -> None:
        calls, writes, refusal, _ = self.run_stage(
            "test",
            {self.FOCUSED["command"]: self.FOCUSED_OUT,
             self.REGRESSION["command"]: ("timeout", None, "✔ TC-4 started before hang\n", "")})
        self.assertEqual(len(calls), 2)
        self.assertNotIn("host-dependent", refusal)
        self.assertNotIn(test_loop.DRIFT_STATUS, next(iter(writes.values())))

        unit_focused = {"command": "node --test test/unit.test.js", "suite": "focused", "ids": ["TC-1"]}
        full_reg = {"command": "node --test", "suite": "regression", "min_tests": 2}
        calls, _writes, refusal, _ = self.run_stage(
            "test",
            {unit_focused["command"]: self.OMITTED_OUT},
            make_state=lambda root: self.state(root, commands=[unit_focused, dict(self.FOCUSED), full_reg], extra_steps=True))
        self.assertEqual(refusal, "")
        self.assertEqual(calls, [unit_focused["command"]])  # neither TC-4 nor held-back full_reg ran at S1


class CommandSchemaTests(unittest.TestCase):
    def test_ids_and_min_tests_are_validated(self):
        rows = test_loop.normalise_commands([
            {"command": " npm test ", "suite": "focused", "ids": ["TC-9"], "min_tests": 2},
            {"command": "npm run all", "suite": "regression"},
        ])
        self.assertEqual(rows, [{"command": "npm test", "suite": "focused", "ids": ["TC-9"], "min_tests": 2},
                                {"command": "npm run all", "suite": "regression"}])
        for bad in ({"ids": []}, {"ids": ["TC 9"]}, {"ids": ["A", "A"]}, {"min_tests": 0},
                    {"min_tests": True}, {"other": 1}):
            with self.subTest(bad=bad), self.assertRaises(test_loop.TestLoopError):
                test_loop.normalise_commands([dict({"command": "x", "suite": "focused"}, **bad)])

    def test_byte_identical_commands_fold_into_one_row_that_checks_what_both_did(self):
        """U9 (packet review 2026-10-17, D-1): the step plan copied two fences of the same command, so rows 7-9 repeated
        rows 1-3 and every run ran them twice.  Rows with the same command fold into the first: the union of ids and
        criteria, the larger min_tests; a regression row folded into a focused one leaves regression: true."""
        rows = test_loop.normalise_commands([
            {"command": "run unit", "suite": "focused", "ids": ["T1", "T2"], "min_tests": 2, "criteria": ["C1"]},
            {"command": "run all", "suite": "regression"},
            {"command": "run unit", "suite": "regression", "ids": ["T2"], "min_tests": 3},
            {"command": "lint", "suite": "check", "criteria": ["C1"]},
            {"command": "lint", "suite": "check", "criteria": ["C2"]},
            {"command": "run all", "suite": "regression", "ids": ["OLD-1"]},
        ])
        self.assertEqual(rows, [
            {"command": "run unit", "suite": "focused", "ids": ["T1", "T2"], "min_tests": 3, "criteria": ["C1"],
             "regression": True},
            {"command": "run all", "suite": "regression", "ids": ["OLD-1"]},
            {"command": "lint", "suite": "check", "criteria": ["C1", "C2"]},
        ])
        self.assertEqual(test_loop.normalise_commands(rows), rows)
        self.assertEqual(test_loop._listing(rows[0]), "[focused] run unit (must run: T1, T2) (at least 3 tests) "
                                                      "(also recorded as regression)")

    def test_rows_that_one_row_cannot_check_stay_apart_and_folding_is_canonical(self):
        """A check is judged by its exit code alone, a regression ID must not come under the base run's rule for a
        focused one, and host_dependent marks cases no default suite may run: such pairs keep both rows.  Folding
        repeats until nothing folds, so normalising the result again changes nothing (``validate`` requires it)."""
        apart = [
            [{"command": "x", "suite": "focused", "ids": ["T1"]}, {"command": "x", "suite": "check"}],
            [{"command": "x", "suite": "focused", "ids": ["T1"]}, {"command": "x", "suite": "regression", "ids": ["T9"]}],
            [{"command": "x", "suite": "focused", "ids": ["T1"]},
             {"command": "x", "suite": "focused", "ids": ["T2"], "host_dependent": True}],
        ]
        for pair in apart:
            with self.subTest(pair=pair):
                self.assertEqual(len(test_loop.normalise_commands(pair)), 2)
        chained = test_loop.normalise_commands([
            {"command": "x", "suite": "regression", "ids": ["A", "B"]},
            {"command": "x", "suite": "focused", "ids": ["A"]},
            {"command": "x", "suite": "focused", "ids": ["B"]},
        ])
        self.assertEqual(chained, [{"command": "x", "suite": "focused", "ids": ["A", "B"], "regression": True}])
        self.assertEqual(test_loop.normalise_commands(chained), chained)
        for bad in ({"suite": "regression", "regression": True}, {"suite": "focused", "regression": False}):
            with self.subTest(bad=bad), self.assertRaises(test_loop.TestLoopError):
                test_loop.normalise_commands([dict({"command": "x"}, **bad)])


if __name__ == "__main__":
    unittest.main()
