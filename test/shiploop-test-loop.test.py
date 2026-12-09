#!/usr/bin/env python3
"""Hermetic tests for ShipLoop's script-enforced test runs at the test stage and the rerun stages (document and outer).

The run binds the repository's source Improve card, so each loop uses the real
bundled Until Loop runtime, and ShipLoop really runs the recorded commands
(``sh check.sh <file>``, which prints a unittest-style summary) before it accepts done.
"""
from __future__ import annotations

import contextlib
import errno
import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "skills/shiploop"
IMPROVE_CARD = ROOT / "skills/improve/SKILL.md"
sys.path.insert(0, str(PACKAGE / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shiploop_check  # noqa: E402
import shiploop_inner_fixture as inner  # noqa: E402
import shiploop_loop_support as support  # noqa: E402
import shiploop_knowledge_support as knowledge_support  # noqa: E402
import shiploop_loops as loops  # noqa: E402
import shiploop_mutation as mutation  # noqa: E402
import shiploop_navigator as nav  # noqa: E402
import shiploop_packet_view as packet_view  # noqa: E402
import shiploop_prompts as prompts  # noqa: E402
import shiploop_store as store  # noqa: E402
import shiploop_item_scope as item_scope  # noqa: E402
import shiploop_stage_spec as stage_spec  # noqa: E402
import shiploop_status_hook as status_hook  # noqa: E402
import shiploop_test_loop as test_loop  # noqa: E402
import shiploop_workspace as workspace  # noqa: E402

CORE = types.SimpleNamespace(PACKAGE_ROOT=PACKAGE, REF_DIR=PACKAGE / "references")
DONE = {"outcome": "done", "summary": "Synthetic declaration; no work executed."}
# What a blocked result waits on (run-insights plan N5: awaiting replaces blocked_by).  An outside service stands where
# blocked_by external stood; a person's action (present) where access stood.
SERVICE_WAIT = {"kind": "service", "service": "the Until Loop runtime", "check": "true",
                "no_default": "Nothing else in this stage can proceed until the service is back."}
PRESENT_WAIT = {"kind": "present", "steps": ["Grant the account access this stage needs."],
                "report": "That the access is granted.",
                "no_default": "The access only the person can grant; nothing else in this stage can proceed."}
TRIVIAL = {"classification": "trivial", "exit_assessment": "satisfied", "continuation_assessment": "allowed",
           "evidence": "Synthetic iteration: every command exited 0.", "handoff": "Synthetic; nothing remains."}
MATERIAL = dict(TRIVIAL, classification="non-trivial", exit_assessment="unsatisfied",
                evidence="Synthetic iteration: a command failed and the code was fixed.")
# A one-test runner: prints its test's ID and a unittest summary, fails while its file is missing.  It lists TC-1 because
# a focused command gives each executed criterion it names an ID of its own (step-plan review, 2026-11-01).
CHECK = ('if test -f "$1"; then echo "\u2714 TC-1 makes the fixed file"; echo "Ran 1 test in 0.001s"; echo OK; '
         'else echo "\u2716 TC-1 makes the fixed file"; echo "Ran 1 test in 0.001s"; echo "FAILED (failures=1)"; '
         'exit 1; fi\n')
def one_step(result: dict) -> dict:
    """The one implement step of a synthetic step plan, sized as the submit gate requires: it changes all of the
    item's paths and satisfies all of its criteria."""
    step = {"id": "S1", "task": "Make the planned change.", "paths": list(result.get("paths") or ["a.py"]), "proof": "true"}
    if result.get("criteria"):
        step["criteria"] = [row["id"] for row in result["criteria"]]
    return step


COMMANDS = [{"command": "sh check.sh fixed.txt", "suite": "focused", "ids": ["TC-1"]},
            {"command": "test -f retained.txt", "suite": "regression"}]
# A test file that loads something this item creates dies before any test runs while that file is missing.  LOADER is
# a neutral one-test runner that does so; NODE_LOAD_FAILURE and NODE_ONE_FAILING are real node:test outputs (v25, a
# neutral module name, paths trimmed): the whole file fails before a test runs, then one of two named tests fails.
LOADER = ('if test ! -f widgets.txt; then echo "Error: Cannot find module \'./widgets\'"; exit 1; fi\n'
          'echo "Ran 1 test in 0.001s"; echo OK\n')
UNITTEST_OK = "..\nRan 2 tests in 0.001s\n\nOK\n"
UNITTEST_FAIL = "F.\n======\nFAIL: test_a\nRan 2 tests in 0.001s\n\nFAILED (failures=1)\n"
UNITTEST_ZERO = "\nRan 0 tests in 0.000s\n\nOK\n"
# Real unittest output (Python 3.14, trimmed): a test module that cannot be imported is one synthetic test of
# ``unittest.loader._FailedTest`` that errored, and ``Ran`` and ``errors=`` count it, though no test of it ran.
UNITTEST_LOAD_FAILURE = (
    "E\n" + "=" * 70 + "\nERROR: test_widgets (unittest.loader._FailedTest.test_widgets)\n" + "-" * 70 + "\n"
    "ImportError: Failed to import test module: test_widgets\nTraceback (most recent call last):\n"
    "  File \"test_widgets.py\", line 1, in <module>\n    import widgets\n"
    "ModuleNotFoundError: No module named 'widgets'\n\n\n" + "-" * 70 + "\nRan 1 test in 0.000s\n\nFAILED (errors=1)\n")
UNITTEST_ONE_MODULE_LOADS = UNITTEST_LOAD_FAILURE.replace("E\n=", "..E\n=", 1).replace("Ran 1 test", "Ran 3 tests")
UNITTEST_FAILING_AND_UNLOADABLE = (UNITTEST_LOAD_FAILURE.replace("E\n=", "F.E\n=", 1).replace("Ran 1 test", "Ran 3 tests")
                                   .replace("FAILED (errors=1)", "FAILED (failures=1, errors=1)"))
NODE_LOAD_FAILURE = """node:internal/modules/cjs/loader:1478
  throw err;
  ^

Error: Cannot find module '../widgets.js'
Require stack:
- test/widgets.test.js
    at Module._resolveFilename (node:internal/modules/cjs/loader:1475:15)
    at Module.require (node:internal/modules/helpers:191:16)
    at Object.<anonymous> (test/widgets.test.js:3:17) {
  code: 'MODULE_NOT_FOUND',
  requireStack: [
    'test/widgets.test.js'
  ]
}

Node.js v25.9.0
\u2716 test/widgets.test.js (55.125209ms)
\u2139 tests 1
\u2139 suites 0
\u2139 pass 0
\u2139 fail 1
\u2139 cancelled 0
\u2139 skipped 0
\u2139 todo 0
\u2139 duration_ms 59.189125

\u2716 failing tests:

test at test/widgets.test.js:1:1
\u2716 test/widgets.test.js (55.125209ms)
  'test failed'
"""
NODE_ONE_FAILING = """\u2716 TC-01 makes a widget (1.238625ms)
\u2714 TC-02 counts widgets (0.092542ms)
\u2139 tests 2
\u2139 suites 0
\u2139 pass 1
\u2139 fail 1
\u2139 cancelled 0
\u2139 skipped 0
\u2139 todo 0
\u2139 duration_ms 61.397291

\u2716 failing tests:

test at test/widgets.test.js:4:1
\u2716 TC-01 makes a widget (1.238625ms)
  AssertionError [ERR_ASSERTION]: Expected values to be strictly equal:

  2 !== 1
"""


# What an in-place run (no workspace, so no plan-return) says about a changed file ShipLoop does not commit.
IN_PLACE_LEFT = ("ShipLoop commits no other changed file, and you commit nothing yourself: if the product needs one, "
                 "report send-back so the step plan declares it; otherwise delete it.")
NOT_APPLICABLE = "Not applicable to this item"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def remove_tree(path: Path, *, attempts: int = 5, pause: float = 0.2) -> None:
    """Remove a fixture tree, trying again when something is still being written into it.

    A teardown once failed with ``OSError: [Errno 39] Directory not empty: '.../repo/.git/objects'`` (CI run
    41318115086, attempt 1, job full / shiploop-3, in test_a_document_rerun_is_held_to_the_count_the_test_stage_accepted,
    Python 3.15.2): an entry appeared in a directory ``shutil.rmtree`` was emptying. No writer was found in this suite, and
    the test passed every time it was run alone, so the removal is repeated after a short pause; the last error is raised.
    """
    for attempt in range(1, attempts + 1):
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            if attempt == attempts:
                raise
            time.sleep(pause * attempt)


def fixture_directory(case: unittest.TestCase, prefix: str) -> Path:
    """A new temporary directory, removed with ``remove_tree`` when the test ends."""
    path = Path(tempfile.mkdtemp(prefix=prefix))
    case.addCleanup(remove_tree, path)
    return path


class TestLoopTests(unittest.TestCase):
    def setUp(self) -> None:
        # Real-git tests must not read the machine's Git configuration (a CI runner's global config carries git-lfs
        # filters), as ReleaseVerifyReturnedResultTests below and the workspace suite do.
        isolated = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        base = fixture_directory(self, "shiploop-test-loop-").resolve()
        self.repo = base / "repo"
        self.run_dir = base / "run"
        self.repo.mkdir()
        self.run_dir.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "loop@example.invalid")
        git(self.repo, "config", "user.name", "Loop Test")
        (self.repo / "a.py").write_text("x = 1\n")
        (self.repo / "check.sh").write_text(CHECK)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")

    # -- driving -----------------------------------------------------------------

    def start(self, improve_skill: str = str(IMPROVE_CARD), delegation: str = "inline") -> None:
        nav.save(self.run_dir, nav.new_state(str(self.repo), "Test loop fixture.", improve_skill=improve_skill,
                                             lint_option="off", delegation=delegation))

    def state(self) -> dict:
        return store.read_record(self.run_dir / "state.md")

    def action(self) -> str:
        return nav.current_action(self.state())["id"]

    def packet(self) -> str:
        return nav.render(CORE, self.run_dir, self.state())

    def complete(self, result: dict, *, loop: bool | None = None, fill: bool = True, check: bool = False) -> str:
        """Submit ``result`` through the real ``complete``.

        At an inner stage the result is filled with the fields its gates need (``inner_fixture.fill``) and, unless it
        already cites this action's receipt or ``loop`` is False, the stage's Until Loop is run through the real
        runtime first (done ends it satisfied, send-back stops it blocked).
        """
        state = self.state()
        action = nav.current_action(state)["id"]
        stage = nav.current_stage(state)
        if stage == "plan" and result.get("outcome") == "done" and "assumptions" not in result:
            result = dict(result, assumptions=[])
        if stage == "plan" and result.get("outcome") == "done" and "concerns" not in result:
            queue = result.get("work_items", state["work_items"])
            result = dict(result, concerns=inner.no_concerns_map(
                str(row.get("id")) for row in queue if isinstance(row, dict)))
        if stage == "plan":
            result = inner.fixture_follows(state, result)                   # F3: a work item for each primary one
        if stage == "product-acceptance" and result.get("outcome") == "done" and "unverified" not in result:
            result = dict(result, unverified=[])
        if stage == "intake":
            result = inner.fixture_intake(state, result)                    # IN1
        if stage == "discovery" and result.get("outcome") == "done":
            result = {**inner.fixture_discovery(), **result}                # shiploop_needed_inputs
        if stage == "spec" and result.get("outcome") == "done":
            result = {**inner.fixture_primary(state), **result}             # run-5 batch F6
        if stage == "test-strategy" and result.get("outcome") == "done":
            result = {**inner.fixture_test_layers(), **result}              # run-5 batch F1, F3
        if result.get("outcome") == "done":
            # The consumer contract's open items and lessons (2026-10-11): none here unless the test sets them.
            if stage in inner.assumptions.OPEN_ITEM_STAGES and "assumptions" not in result:
                result = dict(result, assumptions=[])
            if stage == "release-verify" and "lessons" not in result:
                result = dict(result, lessons=dict(inner.LESSONS))
        if loops.cursor(state) is not None:
            if fill:
                result = inner.fill(state, stage, result, self.run_dir)
            cited = str(loops.receipt_path(self.run_dir, action)) in [str(ref) for ref in result.get("evidence_refs", [])]
            if loop is None:
                loop = not cited
            if loop:
                result = inner.loop(self.run_dir, state, result)
        if stage in knowledge_support.knowledge.CLOSES:
            knowledge_support.write(state)
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        path.write_text(store.dumps(result, "result"))
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            nav.dispatch(CORE, self.run_dir, state,
                         types.SimpleNamespace(command="check" if check else "complete", action=action, result=str(path)))
        return buffer.getvalue()

    def finish_improve(self) -> None:
        state = self.state()
        action = state["active_improve"]["action_id"]
        updated = nav.finish_improve(state, action, {"summary": "Synthetic Improve.",
                                                     "review_refs": ["synthetic://r"],
                                                     "check_refs": ["synthetic://c"]})
        updated, writes, payload = nav._transition(CORE, self.run_dir, state, updated)
        nav.save(self.run_dir, updated, writes)
        nav._lint_finish(self.run_dir, payload)
        nav._skill_commit(self.run_dir, state, updated, action)  # as the CLI's Improve stage complete does after save

    def settle(self) -> dict:
        """The saved state with any pending Improve child finished."""
        while self.state().get("active_improve") is not None:
            self.finish_improve()
        return self.state()

    def drive_to(self, stage: str, *, step_plan: dict | None = None, each=None) -> dict:
        """Advance with synthetic results; the step plan records ``step_plan`` (default: COMMANDS).

        ``each`` is called with the state at every producer stage before it is completed.  The test stage is passed
        by ``pass_loop`` (both commands made to pass); every other inner stage's loop runs through the real runtime."""
        recorded = ({"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:]], "paths": ["a.py"],
                     "criteria": [{"id": "C1", "text": "The item's focused check passes."}]}
                    if step_plan is None else step_plan)
        if recorded.get("test_commands") and "criteria" not in recorded:
            # C1 goes on the first command that can confirm it: a focused command that lists no IDs cannot, as a
            # focused command gives each executed criterion it names an ID of its own (step-plan review, 2026-11-01).
            rows = list(recorded["test_commands"])
            at = next((index for index, row in enumerate(rows) if row.get("suite") != "focused" or row.get("ids")), 0)
            rows[at] = dict(rows[at], criteria=["C1"])
            recorded = dict(recorded, test_commands=rows,
                            criteria=[{"id": "C1", "text": "The item's focused check passes."}])
        recorded = {"steps": [one_step(recorded)], **recorded}
        for _ in range(200):
            state = self.state()
            if state.get("active_improve") is not None:
                self.finish_improve()
                continue
            current = nav.current_stage(state)
            if current == stage:
                return state
            if each is not None:
                each(state)
            if current in knowledge_support.knowledge.CLOSES:
                knowledge_support.write(state)
            if current == "step-plan":
                self.complete(dict(DONE, **recorded))
            elif current == "release-plan":
                self.complete(dict(DONE, consumer_entry={"how": "run python3 a.py", "sources": ["a.py"]},
                                   consumer_checks=[COMMANDS[1]]))
            elif current == "system-test-author":
                self.complete(dict(DONE, system_commands=[COMMANDS[1]]))
            elif current in test_loop.STAGES:
                self.pass_loop()
            else:
                self.complete(DONE)
        raise AssertionError("did not reach " + stage)

    # -- the bound Until Loop ------------------------------------------------------

    # The packet's Until Loop block (2026-10-16): the RUN line, which the literal start command follows, anchors it in the packet.
    START = loops.INVOKE_LINE

    def terminal(self) -> Path:
        return loops.receipt_path(self.run_dir, self.action())

    def run_loop(self, reports: list, *, contract_edit=None) -> dict:
        """Start the packet's printed command and submit ``reports`` in order.

        A callable entry runs between reports (the host's fix).  The runtime writes every packet to the receipt.
        """
        # The command is the one the packet prints.
        # A packet read after the start prints none (a second start resets the loop); a test that starts again on
        # purpose builds the same command the gate names.
        block = support.LoopBlock(self.packet())
        command = loops.start_command(loops.runtime(self.state()), Path(block.field("Receipt: ")),
                                      Path(block.field("Contract: ")))
        self.assertIn(block.command, (command, None))
        words = shlex.split(command)
        self.assertEqual(words[-2], "<")
        contract = json.loads(Path(words[-1]).read_text())
        if contract_edit is not None:
            contract_edit(contract)
        packet = json.loads(subprocess.run(words[:-2], input=json.dumps(contract), text=True,
                                           capture_output=True, check=True, timeout=30).stdout)
        for report in reports:
            if callable(report):
                report()
                continue
            self.assertEqual(packet["status"], "active")
            packet = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(report), text=True,
                                               capture_output=True, check=True, timeout=30).stdout)
        stored = json.loads(self.terminal().read_text())
        rt_spec = importlib.util.spec_from_file_location("until_loop_test_loop_rt", words[1])
        rt_mod = importlib.util.module_from_spec(rt_spec)
        rt_spec.loader.exec_module(rt_mod)
        self.assertEqual(rt_mod._stdout_packet(stored), packet)
        return stored

    def pass_loop(self) -> None:
        """Make both commands pass, run one satisfied iteration and submit done."""
        (self.repo / "fixed.txt").write_text("fixed\n")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])
        self.complete(dict(DONE, evidence_refs=[str(self.terminal())]))

    def assert_refused(self, result: dict, pattern: str, *, loop: bool = False, fill: bool = True) -> None:
        """``result`` is refused and nothing is saved; ``loop`` runs the stage's loop first, so a gate after the
        receipt check is reached."""
        before = (self.run_dir / "state.md").read_bytes()
        with self.assertRaisesRegex(nav.NavigatorError, pattern):
            self.complete(result, loop=loop, fill=fill)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)

    def test_a_none_run_started_with_its_card_binds_the_test_and_verify_loops(self):
        """GUARD (F1): every inner loop reads the run's recorded Improve card at every item, and under
        `--planning-review none` no planning child binds it, so a none run is started with the card and the loops
        are then enforced exactly as in a stage run: done without the loop is refused."""
        nav.save(self.run_dir, nav.new_state(str(self.repo), "Test loop fixture.", improve_skill=str(IMPROVE_CARD),
                                             lint_option="off", planning_review="none"))
        self.drive_to("test")
        packet = self.packet()
        self.assertIn(loops.INVOKE_LINE, packet)
        self.assertIn(" " + str(ROOT / "skills/improve/runtime/until-loop/scripts/until_loop_ephemeral.py") + " start ", packet)
        self.assert_refused(DONE, "the test loop has not run: no receipt exists")
        self.drive_with_change("document")
        self.assertIn(loops.INVOKE_LINE, self.packet())
        self.assert_refused(dict(DONE, evidence_refs=[]), "the document loop has not run: no receipt exists")

    def test_a_started_loop_packet_says_to_continue_from_its_receipt(self):
        """X10 (e9_loop_recovery.py): after context loss mid-loop the packet gave no way back but Start."""
        self.start()
        self.drive_to("test")
        self.assertNotIn("already started", self.packet())
        self.run_loop([])  # started; the receipt holds the active packet
        self.assertIn("The loop already started: do not start it again (a second start resets it). While the receipt's "
                      "status is active, run its next_argv once", self.packet())

    def test_step_plan_must_record_its_test_commands(self):
        self.start()
        self.drive_to("step-plan")
        self.assert_refused(DONE, "a done step-plan result must list test_commands", loop=True, fill=False)
        canonical = nav._canonical_result
        for bad, message in (
            ([{"command": "pytest", "suite": "unit"}], "suite must be focused, regression or check"),
            ([{"command": "pytest\nrm -rf x", "suite": "focused"}], "one nonblank line"),
            ([{"command": "pytest"}], "command and suite, and optionally ids, min_tests and criteria"),
            ([], "an empty test_commands list needs test_commands_na"),
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(nav.NavigatorError, message):
                canonical(dict(DONE, test_commands=bad), stage="step-plan")
        with self.assertRaisesRegex(nav.NavigatorError, "only for an empty test_commands list"):
            canonical(dict(DONE, test_commands=COMMANDS, test_commands_na="x"), stage="step-plan")
        with self.assertRaisesRegex(nav.NavigatorError, "only on a done step-plan result"):
            canonical(dict(DONE, test_commands=COMMANDS), stage="test")
        self.assertEqual(canonical(dict(DONE, test_commands=[], test_commands_na="Docs only."),
                                   stage="step-plan")["test_commands_na"], "Docs only.")
        # The step-plan Improve child's final result passes the same CLI gate.
        with self.assertRaisesRegex(nav.NavigatorError, "must list test_commands"):
            nav._check_submitted_test_commands("step-plan", DONE)

    def test_a_long_command_list_is_accepted_where_it_is_submitted_and_the_test_contract_lists_every_command(self):
        """The test stage's contract lists every recorded command; the Until Loop runtime has no size limit, so
        step-plan's gate refuses no list for its length."""
        def rows(count, ids):
            return [{"command": f"python3 -m unittest -v test_{n}", "suite": "focused",
                     "ids": [f"test_{n}_{i}_" + "a" * 70 for i in range(ids)]} for n in range(count)]

        def plan(commands):
            return dict(DONE, test_commands=commands, paths=["src/a.py"], criteria=[{"id": "C1", "text": "x"}],
                        steps=[{"id": "S1", "task": "x", "criteria": ["C1"], "proof": "true", "paths": ["src/a.py"]}])

        nav._check_submitted_test_commands("step-plan", plan(rows(2, 3)))
        nav._check_submitted_test_commands("step-plan", plan(rows(6, 15)))  # about 10 KB: over the old 9,216-byte budget
        nav._check_submitted_test_commands("step-plan", plan(rows(40, 40)))
        # the real gate takes it too, and the test stage's contract then carries every command
        long_rows = [dict(row, criteria=["C1"]) for row in rows(12, 15)]
        self.start()
        self.drive_to("test", step_plan={"test_commands": long_rows, "paths": ["a.py"],
                                         "criteria": [{"id": "C1", "text": "The item's focused check passes."}]})
        contract = json.loads((self.run_dir / loops.contract_path(self.action())).read_text())
        self.assertGreater(len(json.dumps(contract, separators=(",", ":"), sort_keys=True).encode()), 16_384)
        for row in long_rows:
            self.assertIn(loops.command_listing([row]).split(". ", 1)[1], contract["work"])

    def test_the_test_stage_loops_on_its_exact_commands(self):
        self.start()
        self.drive_to("test")
        contract = json.loads((self.run_dir / loops.contract_path(self.action())).read_text())
        self.assertIn("\n" + loops.COMMANDS_HEAD + "\n1. [focused] sh check.sh fixed.txt (must run: TC-1)\n"
                      "2. [regression] test -f retained.txt", contract["work"])
        self.assertEqual(contract["exit_condition"], loops.exit_condition("test"))
        self.assertEqual(contract["required_trivial_reviews"], 0)
        packet = self.packet()
        # The commands are part of the Work field, between the argument's marker lines.
        argument = support.LoopBlock(packet).argument
        self.assertEqual(argument[argument.index(loops.COMMANDS_HEAD) + 1:][:2],
                         ["1. [focused] sh check.sh fixed.txt (must run: TC-1)", "2. [regression] test -f retained.txt"])
        self.assertIn(loops.INVOKE_LINE, packet)
        self.pass_loop()
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_failing_tests_loop_until_fixed_then_the_script_accepts(self):
        self.start()
        self.drive_to("test")
        (self.repo / "retained.txt").write_text("retained\n")
        terminal = self.run_loop([MATERIAL, lambda: (self.repo / "fixed.txt").write_text("fixed\n"), TRIVIAL])
        self.assertEqual(terminal["status"], "complete")
        action = self.action()
        self.complete(dict(DONE, evidence_refs=[str(self.terminal())]))
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertTrue(record["passed"])
        self.assertEqual([(row["command"], row["exit"]) for row in record["runs"]],
                         [("sh check.sh fixed.txt", 0), ("test -f retained.txt", 0)])

    def test_script_rerun_refuses_a_loop_that_claimed_green(self):
        self.start()
        self.drive_to("test")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])  # claims every command passed; fixed.txt does not exist
        action = self.action()
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        self.assert_refused(done, r"(?s)test is not done.*\[focused\] sh check.sh fixed.txt -> exit 1")
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertFalse(record["passed"])
        (self.repo / "fixed.txt").write_text("fixed\n")
        # A complete packet never traps the step: it supports only done, but the loop can be started again (the
        # runtime replaces the receipt) and stopped blocked, which supports blocked.
        self.assert_refused(dict(DONE, outcome="blocked", awaiting=SERVICE_WAIT, evidence_refs=[str(self.terminal())]),
                            "a complete test loop reports outcome done")
        blocked = self.state()
        self.run_loop([dict(MATERIAL, continuation_assessment="blocked")])
        self.complete(dict(DONE, outcome="blocked", awaiting=SERVICE_WAIT, evidence_refs=[str(self.terminal())]))
        self.assertEqual(self.state()["status"], "blocked")
        nav.save(self.run_dir, blocked)
        self.run_loop([TRIVIAL])
        self.complete(done)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        self.assertTrue(store.read_record(self.run_dir / test_loop.verify_path(action, 2))["passed"])

    def test_results_the_terminal_packet_does_not_support_are_refused(self):
        self.start()
        self.drive_to("test")
        (self.repo / "fixed.txt").write_text("fixed\n")
        (self.repo / "retained.txt").write_text("retained\n")
        self.assert_refused(dict(DONE, outcome="repeat"), "test accepts only done, blocked, send-back")
        self.run_loop([TRIVIAL], contract_edit=lambda c: c.update(work="Run nothing."))
        self.assert_refused(dict(DONE, evidence_refs=[str(self.terminal())]),
                            "not from a run of this action's contract")
        self.run_loop([TRIVIAL])
        # ShipLoop lists the receipt itself (U10, X-15): a result that leaves it out passes the loop check, which returns it.
        self.assertEqual(loops.check_terminal(self.run_dir, self.state(), dict(DONE)), self.terminal())
        # No iteration limit: a long loop that ends complete is done.
        self.run_loop([MATERIAL] * 6 + [TRIVIAL])
        self.assert_refused(dict(DONE, outcome="send-back", evidence_refs=[str(self.terminal())]),
                            "a complete test loop reports outcome done")
        action, receipt = self.action(), str(self.terminal())
        self.complete(dict(DONE), loop=False)  # no evidence_refs of its own: the receipt is listed in what ShipLoop stores
        state = self.state()
        kept = (state["accepted"].get(action) or state["active_improve"]["seed_result"])["evidence_refs"]
        self.assertIn(receipt, [str(ref) for ref in kept])
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_stopped_loop_reports_blocked_and_runs_no_command(self):
        self.start()
        self.drive_to("test")
        stopped = self.run_loop([dict(MATERIAL, continuation_assessment="blocked")])
        self.assertEqual(stopped["status"], "stopped")
        with mock.patch.object(test_loop, "verify", side_effect=AssertionError("no command runs")), \
                mock.patch.object(test_loop, "base_check", side_effect=AssertionError("no base run")):
            self.assert_refused(dict(DONE, evidence_refs=[str(self.terminal())]),
                                "a test loop stopped as blocked reports outcome blocked")
            self.complete(dict(DONE, outcome="blocked", awaiting=SERVICE_WAIT, evidence_refs=[str(self.terminal())]))
        self.assertEqual(self.state()["status"], "blocked")

    def test_an_empty_command_list_runs_nothing_and_says_why(self):
        self.start()
        # The declared path is code, so the test stage still runs; it has no command to run.
        self.drive_to("test", step_plan={"test_commands": [], "test_commands_na": "Docs-only item.",
                                         "paths": ["a.py"]})
        action = self.action()
        self.assertIn("No command to run: Docs-only item. Report done with that reason", self.packet())
        self.complete(DONE)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        self.assertFalse((self.run_dir / test_loop.verify_path(action, 1)).exists())

    def document_then_commit(self, edit=None) -> str:
        """Drive to document (implement changes a.py, so document is issued), apply ``edit`` as document's own work,
        submit done and import the step's review: the commit stage runs in that import (design T §9.1 2b-4a, 2b-4c).
        Returns what the complete and the import printed."""
        self.drive_with_change("document")
        if edit is not None:
            edit()
        output = self.complete(DONE)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.settle()
        return output + out.getvalue() + err.getvalue()

    def test_the_commit_stage_commits_the_items_declared_changes_and_names_the_rest(self):
        """Committing is mechanical: ShipLoop's commit stage does it when the step's document stage and review are
        accepted (verify, which took over integrate's commit, is retired)."""
        self.start()
        before = git(self.repo, "rev-parse", "HEAD").strip()
        output = self.document_then_commit(lambda: ((self.repo / "a.py").write_text("x = 2\n"),
                                                    (self.repo / "server.log").write_text("listening 3000\n")))
        head = git(self.repo, "rev-parse", "HEAD").strip()
        self.assertNotEqual(head, before)
        self.assertIn("ShipLoop committed step W1/S1 as " + head[:12], output)
        self.assertIn("a.py", git(self.repo, "show", "--name-only", "--format=", "HEAD").split())
        undeclared = next(line for line in output.splitlines() if line.startswith("Not committed"))
        self.assertIn("server.log", undeclared)
        self.assertNotIn("a.py", undeclared)
        self.assertIn("?? server.log", git(self.repo, "status", "--porcelain"))
        self.assertNotIn(" M a.py", git(self.repo, "status", "--porcelain"))

    def test_the_commit_stage_commits_a_declared_file_and_a_document_whose_text_looks_like_a_credential(self):
        """Owner decision 2026-10-16: no credential-pattern skip. The commit takes a file by its path and class, never
        by what its text resembles, so nothing is left uncommitted for the return to carry."""
        self.start()
        output = self.document_then_commit(lambda: (
            (self.repo / "a.py").write_text("AUTH = 'Auth: sf login (alias de)'\nPASSWORD = os.environ['PASSWORD']\n"
                                            "TOKEN = 'ghp_" + "A" * 36 + "'\n"),
            (self.repo / "README.md").write_text("# Notes\n\nAuthorization: Bearer 0123456789abcdefghij\n")))
        self.assertEqual(sorted(git(self.repo, "show", "--name-only", "--format=", "HEAD").split()),
                         ["README.md", "a.py"])
        self.assertNotIn("look like they hold a credential", output)
        for line in output.splitlines():
            if line.startswith("Not committed"):  # the fixture's own undeclared files only
                self.assertNotIn("a.py", line)
                self.assertNotIn("README.md", line)
        status = git(self.repo, "status", "--porcelain")
        self.assertNotIn("a.py", status)
        self.assertNotIn("README.md", status)

    def test_the_commit_stage_also_commits_changed_documentation_the_step_plan_did_not_declare(self):
        """P-document-1: a README the document stage adds is committed by ShipLoop, so the model never commits it.

        Four hand commits of an undeclared README/AGENTS.md in 16 recorded runs broke SPEC S-4/S-5.  Documentation is
        the one undeclared class ShipLoop commits (the document stage's ``edits``); any other undeclared file stays
        for plan-return, which commits files left uncommitted at the return.
        """
        self.start()

        def edit():
            (self.repo / "a.py").write_text("x = 2\n")
            (self.repo / "README.md").write_text("# Notes\n")
            (self.repo / "docs").mkdir(exist_ok=True)
            (self.repo / "docs" / "guide.md").write_text("guide\n")
            (self.repo / "server.log").write_text("listening 3000\n")
        output = self.document_then_commit(edit)
        committed = git(self.repo, "show", "--name-only", "--format=", "HEAD").split()
        self.assertEqual(sorted(committed), ["README.md", "a.py", "docs/guide.md"])
        notice = next(line for line in output.splitlines() if line.startswith("Not committed"))
        self.assertIn("server.log", notice)
        self.assertNotIn("README.md", notice)
        self.assertNotIn("README.md", git(self.repo, "status", "--porcelain"))
        self.assertIn("?? server.log", git(self.repo, "status", "--porcelain"))

    def test_the_document_packet_names_what_the_commit_stage_will_leave_with_one_sentence(self):
        """P-integrate-1/-3: the list comes from the script; the undeclared-file sentence is the in-place one.  The
        commit stage follows document's review, so document's packet names any changed file it will leave."""
        self.start()
        self.drive_with_change("document")
        (self.repo / "README.md").write_text("# Notes\n")
        (self.repo / "server.log").write_text("listening 3000\n")
        packet = self.packet()
        lines = packet.splitlines()
        self.assertFalse(any(line.startswith("Changed, ShipLoop will commit: ") for line in lines))
        left = next(line for line in lines if line.startswith("Changed, ShipLoop will not commit: "))
        self.assertIn("server.log", left.split(": ", 1)[1].split(", "))  # the driver's own scratch files are listed too
        self.assertNotIn("README.md", left)
        self.assertIn("Step plan paths: a.py", packet)
        # One consistent sentence: the contradicting "commit the ones the product needs" is gone.  This run is in
        # place (no workspace, no plan-return), so the sentence is the in-place one (F1 of the 2026-10-10 review).
        self.assertNotIn("commit the ones the product needs", packet)
        self.assertIn(IN_PLACE_LEFT, " ".join(packet.split()))
        self.assertNotIn("plan-return", packet)
        self.assertNotIn("working branch", packet)

    # -- efficiency plan U16: document and reflect-and-revise (rows TD-8, VR-2, VR-3, VR-7) ----------------------------------

    def drive_with_change(self, stage: str) -> dict:
        """``drive_to`` with a code change made at implement, so the item's diff touches code and document is issued."""
        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")  # code, with no token a mutant could change
        return self.drive_to(stage, each=change)

    def test_the_document_packet_lists_the_script_derived_changed_paths_its_duty_names(self):
        """TD-8: the inventory document's duty 1 lists behaviours from exists at document, derived by the script."""
        self.start()
        self.drive_with_change("document")
        packet = self.packet()
        line = next(row for row in packet.splitlines() if row.startswith(nav.CHANGED_SINCE_BASE))
        self.assertIn("a.py", line[len(nav.CHANGED_SINCE_BASE):].split(", "))
        self.assertIn("1. **List** the changed public behaviours from the changed paths below,", packet)
        self.assertLess(packet.index("1. **List**"), packet.index(nav.CHANGED_SINCE_BASE))  # "below" holds
        with mock.patch.object(item_scope.lint, "read_base", return_value=None):
            self.assertIn(nav.CHANGED_SINCE_BASE + "not computed: " + item_scope.NO_BASE, self.packet())

    DOC_CHECK = {"command": "! grep -qs BROKEN README.md", "suite": "check"}

    def document_rerun(self, edit=None) -> tuple[str, dict]:
        """A fresh run on the base commit, driven to document with a code change made at implement and a docs check
        recorded; ``edit`` is document's own edit.  Returns (the document action, the done result citing its loop)."""
        root = git(self.repo, "rev-list", "--max-parents=0", "HEAD").split()[0]
        git(self.repo, "reset", "-q", "--hard", root)
        git(self.repo, "clean", "-fdq")
        self.restart()

        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")
        recorded = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:], self.DOC_CHECK],
                    "paths": ["a.py", "README.md"], "criteria": [{"id": "C1", "text": "The item's focused check passes."}]}
        self.drive_to("document", step_plan=recorded, each=change)
        action = self.action()
        if edit is not None:
            edit()
        self.run_loop([TRIVIAL])
        return action, dict(DONE, evidence_refs=[str(self.terminal())])

    def rerun_commands_of(self, action: str) -> list[str]:
        path = self.run_dir / test_loop.verify_path(action, 1)
        return [run["command"] for run in store.read_record(path)["runs"]] if path.is_file() else []

    SKILLED_PLAN = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:]], "paths": ["a.py"],
                    "criteria": [{"id": "C1", "text": "The item's focused check passes."}],
                    "steps": [{"id": "S1", "task": "Make the planned change.", "paths": ["a.py"], "proof": "true",
                               "criteria": ["C1"],
                               "skills": [{"name": "scaffolder", "why": "lay out the module"},
                                          {"name": "prober", "why": "drive the focused check",
                                           "stages": ["test", "improve"]},
                                          {"name": "writer", "why": "phrase the README section", "stages": ["document"]}]}]}

    def test_each_stage_of_a_step_lists_the_skills_the_step_plan_names_for_it(self):
        """Design T §8.2c, F9 (owner 2026-10-27: "make sure that we had the prompt template reference any skills that might
        exist that could help us execute in the build stage or test stage"): a step's skill names the stages that use it
        (`stages`: implement, test, document or improve; implement when absent), and each of those stages lists it."""
        self.start()
        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")
        self.drive_to("implement", step_plan=self.SKILLED_PLAN)
        implement = self.packet()
        self.assertIn("Skills (use each; the summary says whether you did): scaffolder", implement)
        self.assertNotIn("prober", implement)
        self.drive_to("test", step_plan=self.SKILLED_PLAN, each=change)
        test = self.packet()
        self.assertIn("Skills for this stage (use each; the summary says whether you did): prober (drive the focused "
                      "check)", test)
        self.assertNotIn("scaffolder", test)
        self.drive_to("document", step_plan=self.SKILLED_PLAN, each=change)
        document = self.packet()
        self.assertIn("Skills for this stage (use each; the summary says whether you did): writer (phrase the README "
                      "section)", document)
        self.assertNotIn("prober", document)
        self.run_loop([TRIVIAL])
        self.complete(dict(DONE, evidence_refs=[str(self.terminal())]))
        handoff = nav.improve_handoff_text(CORE, self.run_dir, self.state())
        self.assertIn("Skills for this review (use each; the summary says whether you did): prober (drive the focused "
                      "check)", handoff)

    FULL = {"command": "test -f check.sh", "suite": "regression"}
    GRADED_PLAN = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), dict(COMMANDS[1], minimum=True), FULL,
                                     {"command": "true", "suite": "check", "criteria": ["C2"]}],
                   "paths": ["a.py"],
                   "criteria": [{"id": "C1", "text": "The item's focused check passes."},
                                {"id": "C2", "text": "The item's last check passes."}],
                   "steps": [{"id": "S1", "task": "Make the first change.", "paths": ["a.py"], "proof": "true",
                              "criteria": ["C1"]},
                             {"id": "S2", "task": "Make the second change.", "paths": ["a.py"], "proof": "true",
                              "criteria": ["C2"], "deps": ["S1"]}]}

    def test_a_step_before_the_last_runs_the_minimum_regression_and_its_packet_asks_where_each_new_test_belongs(self):
        """Design T §9.1 2d (owner 2026-10-28: "a prompt that determines whether this is a new test suite, whether it
        enhances the minimum test suite, or whether it can always add tests to all of the suites as needed"; "We should
        not be afraid to use MCP servers, skills, or anything of that nature if needed to test the newly added code in
        detail"): S1's test stage runs its focused command and the minimum regression, names the full regression it
        leaves to the last step, and asks where each new test belongs."""
        self.start()
        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")
        state = self.drive_to("test", step_plan=self.GRADED_PLAN, each=change)
        self.assertEqual([row["command"] for row in test_loop.stage_commands(state, "test", "W1")[0]],
                         [COMMANDS[0]["command"], COMMANDS[1]["command"]])
        packet = self.packet()
        flat = " ".join(packet.split())
        self.assertIn(COMMANDS[1]["command"] + " (minimum regression: every step)", packet)
        self.assertIn("The full regression runs at the item's last step, S2: `" + self.FULL["command"] + "`", flat)
        self.assertIn("Decide where each new test belongs: a new suite (a recorded command must run it), the minimum "
                      "suite (it runs at every step) or the full suites", flat)
        self.assertIn("unit and mock tests first, then any MCP server or skill this host offers", flat)

    def test_a_step_skill_naming_an_unknown_stage_is_refused(self):
        self.start()
        self.drive_to("step-plan")
        plan = json.loads(json.dumps(self.SKILLED_PLAN))
        plan["steps"][0]["skills"][1]["stages"] = ["test", "verify"]
        self.assert_refused(dict(DONE, **plan), r"stages must list only implement, test, document or improve", loop=True)

    def test_document_reruns_what_its_own_edits_could_affect(self):
        """Design T §8.2 (2b-4b): verify's rerun of every recorded command moves to each step's document stage, which
        reruns what its own edits since it began could affect: nothing after no edit, the step's check commands after a
        documentation edit (its doc checks), and every command the test stage ran after a code or test edit."""
        action, done = self.document_rerun()
        self.complete(done)
        self.assertEqual(self.rerun_commands_of(action), [], "document changed nothing: nothing reruns")
        action, done = self.document_rerun(lambda: (self.repo / "README.md").write_text("# Notes\n\nBROKEN example.\n"))
        self.assert_refused(done, re.escape(self.DOC_CHECK["command"]))
        self.assertEqual(self.rerun_commands_of(action), [self.DOC_CHECK["command"]], "a docs edit reruns the doc checks")
        (self.repo / "README.md").write_text("# Notes\n\nA working example.\n")
        self.complete(done)
        action, done = self.document_rerun(lambda: (self.repo / "a.py").write_text("import os\nimport sys\n"))
        self.complete(done)
        self.assertEqual(self.rerun_commands_of(action), [row["command"] for row in [*COMMANDS, self.DOC_CHECK]],
                         "a code edit reruns every command the step's test stage ran")

    def test_commit_item_raises_when_the_items_changes_cannot_be_read(self):
        """VR-7: an unknown change is no 'nothing to commit'; the commit's notice names why."""
        self.start()
        state = self.drive_with_change("document")
        with mock.patch.object(item_scope.lint, "read_base", return_value=None):
            with self.assertRaisesRegex(item_scope.ItemScopeError, r"^the item's changes cannot be read "
                                        r"\(no base snapshot was captured when it started\)$"):
                item_scope.commit_item(self.run_dir, state, "W1", "feat: W1")
        with mock.patch.object(item_scope, "changed_since", return_value=None):
            with self.assertRaisesRegex(item_scope.ItemScopeError, item_scope.UNREADABLE):
                item_scope.commit_item(self.run_dir, state, "W1", "feat: W1")

    def test_commit_item_commits_untracked_declared_paths_captured_in_base_tree(self):
        """D-PREPARE-GITIGNORE-UNCOMMITTED (SPEC S-5): an untracked declared path already in W1's base tree
        snapshot is still committed by commit_item without dragging in undeclared untracked files."""
        (self.repo / "tool.cfg").write_text("strict = true\n")
        (self.repo / "scratch.tmp").write_text("temp\n")
        self.start()
        plan = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:]],
                "paths": ["a.py", "tool.cfg", "fixed.txt", "retained.txt"],
                "criteria": [{"id": "C1", "text": "The item's focused check passes."}]}

        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")

        state = self.drive_to("document", step_plan=plan, each=change)
        changed = item_scope.changed_paths(self.run_dir, "W1")
        self.assertIn("a.py", changed)
        self.assertNotIn("tool.cfg", changed)
        commit, undeclared = item_scope.commit_item(self.run_dir, state, "W1", "feat: W1 with untracked config")
        self.assertTrue(commit)
        self.assertEqual(undeclared, [])
        committed = set(git(self.repo, "show", "--name-only", "--format=", commit).split())
        self.assertTrue({"a.py", "tool.cfg", "fixed.txt", "retained.txt"}.issubset(committed))
        self.assertNotIn("scratch.tmp", committed)
        self.assertIn("?? scratch.tmp", git(self.repo, "status", "--porcelain"))

        # Even when changed_since is empty, an untracked declared file is committed.
        (self.repo / "only.cfg").write_text("only = true\n")
        state_only = dict(state, accepted={
            **state["accepted"],
            "sp-only": {"outcome": "done", "paths": ["only.cfg"]},
        }, history=[{"stage": "step-plan", "workitem": "W1", "action": "sp-only", "outcome": "done"}])
        base_tree = git(self.repo, "rev-parse", "HEAD^{tree}").strip()
        with mock.patch.object(item_scope, "changed_paths_or_reason", return_value=([], "")):
            commit_only, undeclared_only = item_scope.commit_item(self.run_dir, state_only, "W1", "feat: only cfg")
        self.assertTrue(commit_only, base_tree)
        self.assertEqual(undeclared_only, [])
        self.assertEqual(git(self.repo, "show", "--name-only", "--format=", commit_only).strip(), "only.cfg")

    def test_no_stage_lists_an_item_commit_since_every_route_commits_step_by_step(self):
        """VR-7 (the reflect-and-revise reference 'W1 verify item commit' printed even when nothing was committed) came from the
        ask-agent route's single ``feat: <item> <title>`` commit.  Design T §9.1 2c-1 retired it: every route commits
        each step under ``feat(<item>/<step>)``, which no document product names, and nothing builds the locator."""
        self.assertFalse(hasattr(nav, "_item_commit_product"))
        self.assertFalse(hasattr(nav, "_item_commit_stage"))
        self.assertNotIn("item commit", [name for name, _locator, _purpose in nav._PRODUCTS["document"]])
        self.start()
        self.drive_with_change("document")
        self.drive_to("reflect-and-revise")
        self.assertNotIn("item commit", self.packet())

    def test_a_one_step_one_item_reflect_and_revise_prints_the_short_queue_and_skill_duties(self):
        """VR-2: one step in one item and no pending item, proved from state: the short duties, the path-only queue
        line and a Work line without the trial clause (the short duty 3 names the trial file)."""
        self.start()
        state = self.drive_to("reflect-and-revise")
        self.assertEqual(loops.one_step_run(state), "W1")
        packet = self.packet()
        flat = " ".join(packet.split())
        self.assertIn("2. **Queue** (Reflect-and-revise mapping guidance). No item follows W1: omit `work_items`.", flat)
        self.assertIn("this run has 1 step in 1 item and no pending item, so no procedure repeated.", flat)
        self.assertIn("write the trial to RUN/notes/<action>-skill-trial.md.", flat)
        self.assertIn("(and a created or updated skill, item 3)", flat)
        for gone in ("Read every pending item's full title/context", "Omit work_items to retain the future queue",
                     "*Write it deterministic.*", "item 3.7"):
            self.assertNotIn(gone, flat)
        self.assertIn("Full ordered work queue: RUN/state.md; field work_items.", packet)
        work = loops.contract(self.run_dir, state, self.action())["work"]
        self.assertEqual(work, loops.WORK_ONE_STEP.replace("{items}", "1-4").replace("{run}", str(self.run_dir))
                         .replace("{action}", self.action()))

    def test_reflect_and_revise_names_the_passed_commands_environment_md_lacks_and_its_notice_never_refuses(self):
        """VR-3: the commands that passed at the item's test stage (its last step runs every command) and
        KNOWLEDGE/environment.md does not name, in the packet, and one counted notice when reflect-and-revise is accepted."""
        self.start()
        state = self.drive_to("reflect-and-revise")
        environment = self.repo / "docs/shiploop/environment.md"
        environment.parent.mkdir(parents=True, exist_ok=True)
        commands_block = "## Commands\n\n- `sh check.sh fixed.txt`\n"
        if environment.is_file():
            existing = environment.read_text(encoding="utf-8")
            if re.search(r"(?m)^## Commands\s*$", existing):
                updated = re.sub(r"(?ms)^## Commands\n.*?(?=^## |\Z)", commands_block + "\n", existing)
            else:
                updated = existing.rstrip() + "\n\n" + commands_block
            environment.write_text(updated, encoding="utf-8")
        else:
            environment.write_text("# Environment\n\n" + commands_block, encoding="utf-8")
        self.assertEqual(nav._passed_commands(self.run_dir, state, "W1"),
                         ["sh check.sh fixed.txt", "test -f retained.txt"])
        line = next(row for row in self.packet().splitlines() if row.startswith(nav.PASSED_UNNAMED))
        self.assertEqual(line, nav.PASSED_UNNAMED + "`test -f retained.txt`. Write each under ## Commands, or say in "
                               "the summary why one does not belong.")
        self.complete(DONE)
        after = self.settle()  # the reflect-and-revise row is recorded when its Improve child finishes
        self.assertNotEqual(nav.current_stage(after), "reflect-and-revise")  # accepted: a notice, not a refusal
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):  # what the CLI's Improve-stage complete prints after it saves
            nav._knowledge_close(state, after, self.run_dir)
        notices = [row for row in buffer.getvalue().splitlines()
                   if row.startswith(knowledge_support.knowledge.NOTICE_PREFIX)
                   and "passed at the test stage of its item" in row]
        self.assertEqual(len(notices), 1)
        self.assertTrue(notices[0].endswith("`test -f retained.txt`"))

    def test_the_reflect_and_revise_duty_is_unchanged_without_the_one_step_item(self):
        """VR-2: multi-step, multi-item and pending-item runs keep today's text byte for byte."""
        for route in prompts.DELEGATIONS:
            self.assertEqual(prompts.duty("reflect-and-revise", delegation=route),
                             prompts.duty("reflect-and-revise", delegation=route, one_step_item=None))
            self.assertIn("2. **Queue** (Reflect-and-revise mapping guidance). Read RUN/state.md `work_items`",
                          prompts.duty("reflect-and-revise", delegation=route))
            self.assertIn("item 3.7", prompts.duty("reflect-and-revise", delegation=route))

    def test_the_commit_lists_are_absent_when_the_changes_are_unknown_and_say_none_changed_when_none(self):
        self.start()
        self.drive_with_change("document")
        with mock.patch.object(item_scope, "changed_since", return_value=None):
            packet = self.packet()
        self.assertIn("Step plan paths: a.py", packet)
        self.assertIn(nav.CHANGED_SINCE_BASE + "not computed: " + item_scope.UNREADABLE, packet)
        self.assertNotIn("ShipLoop will not commit: ", packet)
        with mock.patch.object(item_scope, "changed_since", return_value=[]):
            packet = self.packet()
        self.assertIn(nav.CHANGED_SINCE_BASE + "none", packet)
        self.assertNotIn("ShipLoop will not commit: ", packet)

    def test_a_case_that_cannot_run_is_submitted_as_an_open_item_and_the_run_continues(self):
        """P-sta-2, SPEC S-14: the route the system-test-author packet names goes through the real complete gate.

        The summary names the case, the requirement left unverified and the due stage; the command that cannot pass
        stays out of system_commands, so ShipLoop's rerun at system-test has nothing it must fail on, and the next
        stage carries the open item.  Both Grok BLOCKED runs stopped here instead.
        """
        self.start()
        self.drive_to("system-test-author")
        duty = " ".join(self.packet().split())
        self.assertIn("Record it as an open item in `assumptions`", duty)
        # The person-only case does not block the result: the run continues with every runnable case, and blocked is
        # offered only when nothing else can proceed, never as the route for a case a person must run.
        self.assertIn("Continue with every runnable case. Report blocked only when nothing else can proceed", duty)
        self.complete(dict(DONE, system_commands=[COMMANDS[1]], summary=(
            "Open item TC-16 (needs a browser this host cannot reach): requirement R-4 stays unverified; a person "
            "runs the check by hand and reports what it shows; due handoff.")))
        self.drive_to("system-test")
        self.assertEqual(self.state()["status"], "active")
        self.assertIn("Run any open item system-test-author recorded", " ".join(self.packet().split()))

    def test_the_document_packet_prints_the_declared_paths_and_the_commit_rule(self):
        self.start()
        # document is issued when the item's diff touches code (owner decision 7), so the item changes a.py too.
        def edit(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("x = 2\n")
        self.drive_to("document", step_plan={**self.NO_TESTS, "paths": ["a.py", "docs/fleet.md", "docs/ops.md"]},
                      each=edit)
        packet = self.packet()
        self.assertIn("Step plan paths: a.py, docs/fleet.md, docs/ops.md", packet)
        self.assertIn("changed documentation files (for example README.md or files under docs/)", packet)
        self.assertIn(IN_PLACE_LEFT, " ".join(packet.split()))
        self.assertNotIn("plan-return", packet)

    def test_an_in_place_run_names_no_plan_return_and_leaves_an_undeclared_file_uncommitted(self):
        """F1/#3 of the 2026-10-10 review (repro_inplace.py): an in-place run has no workspace and no plan-return, yet
        the integrate packet and notice said plan-return commits the leftovers, and helper.py stayed untracked."""
        self.start()

        def edit():
            self.assertEqual(self.state()["execution_mode"], "navigator")
            (self.repo / "helper.py").write_text("y = \"helper\"\n")
            packet = self.packet()
            self.assertIn(IN_PLACE_LEFT, " ".join(packet.split()))
            self.assertNotIn("plan-return", packet)
        output = self.document_then_commit(edit)
        notice = next(line for line in output.splitlines() if line.startswith("Not committed"))
        self.assertIn("helper.py", notice)
        self.assertIn(IN_PLACE_LEFT, notice)
        self.assertNotIn("plan-return", output)
        self.assertIn("?? helper.py", git(self.repo, "status", "--porcelain"))

    def test_in_place_send_back_declares_the_file_and_the_next_commit_takes_it(self):
        """GUARD (green before and after): the in-place route the sentence names goes through the real gates: send-back
        at document is accepted, the redone step plan declares the file, and the step's next commit takes it."""
        self.start()
        self.drive_with_change("document")
        (self.repo / "helper.py").write_text("y = \"helper\"\n")
        self.complete(dict(DONE, outcome="send-back", summary="helper.py is product code the step plan did not declare."))
        self.assertEqual(nav.current_stage(self.state()), "step-plan")
        (self.repo / "fixed.txt").unlink()  # the redone item's test stage runs its base check again
        self.drive_to("document", step_plan={"test_commands": COMMANDS, "paths": ["a.py", "helper.py"]})
        self.complete(DONE)
        self.settle()
        self.assertIn("helper.py", git(self.repo, "show", "--name-only", "--format=", "HEAD").split())
        self.assertNotIn("helper.py", git(self.repo, "status", "--porcelain"))

    def test_a_case_an_inner_stage_cannot_run_goes_back_through_the_gate(self):
        """B2/#4: the test stage routes an unachievable case by send-back, the outcome its gate accepts (the loop stops
        blocked, which supports send-back)."""
        self.start()
        self.drive_to("test")
        self.assertIn("send-back", stage_spec.stage("test").outcomes)
        self.complete(dict(DONE, outcome="send-back", summary=(
            "TC-4 needs a device this host does not have; the step plan should observe R-2 another way.")))
        self.assertIn(nav.current_stage(self.settle()), ("step-plan", "test-spec"))

    def test_a_recorded_system_command_that_fails_at_system_test_is_refused_and_no_line_promises_done(self):
        """B1 of the 2026-10-10 review (probe_system_test.py): the packet said a route that fails when the case is run
        is an open item and the result is done, but the case's command is recorded, and the rerun refuses done."""
        self.start()
        (self.repo / "page.txt").write_text("ok\n")
        self.drive_to("system-test-author")
        self.complete(dict(DONE, system_commands=[{"command": "test -f page.txt", "suite": "check"}]))
        self.drive_to("system-test")
        (self.repo / "page.txt").unlink()  # the route fails at run time
        packet = " ".join(self.packet().split())
        self.assertNotIn("the route fails when the case is run", packet)
        self.assertIn("A recorded system command that fails here is no open item", packet)
        self.assert_refused(dict(DONE, summary=("Open item ST-1: the page never loads in this host; R-1 unverified; "
                                                "a person opens it and reports it renders; due handoff.")),
                            r"test -f page\.txt")

    NO_TESTS = {"test_commands": [], "test_commands_na": "Navigation metadata only.",
                "paths": ["force-app/main/default/tabs/Fleet_command.tab-meta.xml", "docs/fleet.md"]}

    def test_an_item_that_declares_only_non_code_paths_leaves_its_test_stage_out(self):
        self.start()
        self.drive_to("implement", step_plan=self.NO_TESTS)
        tab = self.repo / "force-app/main/default/tabs/Fleet_command.tab-meta.xml"
        tab.parent.mkdir(parents=True)
        tab.write_text("<CustomTab/>\n")
        self.complete(DONE)
        state = self.settle()
        self.assertNotIn(nav.current_stage(state), ("implement", "test"))
        rows = [row for row in state["history"] if row["stage"] in item_scope.TEST_STAGES]
        self.assertEqual([row["stage"] for row in rows], ["test"])
        self.assertIn(NOT_APPLICABLE, rows[0]["summary"])
        self.assertTrue((self.run_dir / "results" / (rows[0]["action"] + ".md")).is_file())
        step = next(row for row in state["history"] if row["stage"] == "step-plan")
        self.assertTrue((self.run_dir / "results" / (step["action"] + ".md")).is_file())

    # -- reflect-and-revise's skill decision (it replaced skill-assess and skill-validate, 2026-10-10) -------------------

    def skill_file(self, text: str = "---\nname: review\ndescription: Review a change.\n---\n") -> str:
        path = self.repo / ".claude" / "skills" / "review" / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return ".claude/skills/review/SKILL.md"

    def test_reflect_and_revise_needs_a_skill_decision_with_its_reason(self):
        self.start()
        self.drive_to("reflect-and-revise")
        refused = lambda result, message: self.assert_refused(result, message, loop=True, fill=False)  # noqa: E731
        refused(DONE, r"reflect-and-revise needs skill: \{\"decision\"")
        refused(dict(DONE, skill={"decision": "maybe", "reason": "x"}), "reflect-and-revise needs skill")
        refused(dict(DONE, skill={"decision": "none", "reason": " "}), "reflect-and-revise needs skill")
        self.complete(dict(DONE, skill={"decision": "reuse", "reason": "The review skill already covers it."}))
        self.assertNotEqual(nav.current_stage(self.settle()), "reflect-and-revise")

    def test_a_created_skill_must_exist_with_frontmatter_and_repeat_evidence(self):
        self.start()
        self.drive_to("plan")
        self.complete(dict(DONE, work_items=[
            {"id": "W1", "title": "First", "context": "First."},
            {"id": "W2", "title": "Follow-up", "context": "Follow-up."},
        ]))
        self.drive_to("reflect-and-revise")
        refused = lambda result, message: self.assert_refused(result, message, loop=True, fill=False)  # noqa: E731
        create = {"decision": "create", "reason": "The same review ran in two steps.", "path": ".claude/skills/review/SKILL.md",
                  "evidence": ["S1 and S2 ran the same review"]}
        refused(dict(DONE, skill=create), "names a SKILL.md that does not exist")
        self.skill_file("# no frontmatter\n")
        refused(dict(DONE, skill=create), "needs frontmatter with name and description")
        self.skill_file()
        refused(dict(DONE, skill=dict(create, evidence=[])), "a create skill decision lists its repeat evidence")
        refused(dict(DONE, skill=dict(create, path="README.md")), "names a SKILL.md that does not exist")
        before = git(self.repo, "rev-parse", "HEAD").strip()
        # W2 already pending and unchanged (alongside spec.md), so no mid-run or end Improve runs first.
        output = self.complete(dict(DONE, skill=create))
        self.assertEqual(nav.current_stage(self.state()), "step-plan")
        # ShipLoop commits the created skill; the model commits nothing.
        head = git(self.repo, "rev-parse", "HEAD").strip()
        self.assertNotEqual(head, before)
        self.assertIn("ShipLoop committed the review skill as " + head[:12], output)
        self.assertEqual(git(self.repo, "show", "--name-only", "--format=", "HEAD").split(),
                         [".claude/skills/review/SKILL.md"])
        self.assertNotIn("SKILL.md", git(self.repo, "status", "--porcelain"))

    def test_the_last_items_created_skill_is_committed_after_its_end_review(self):
        """The last item's reflect-and-revise is accepted when its end-of-work Improve child completes; the skill it created
        must be committed then, as it is when no child runs."""
        self.start()
        self.drive_to("reflect-and-revise")
        self.skill_file()
        before = git(self.repo, "rev-parse", "HEAD").strip()
        self.complete(dict(DONE, skill={"decision": "create", "reason": "The same review ran in two steps.",
                                        "path": ".claude/skills/review/SKILL.md", "evidence": ["S1 and S2"]}))
        self.assertEqual(self.state()["active_improve"]["stage"], "reflect-and-revise")
        self.settle()
        self.assertNotEqual(git(self.repo, "rev-parse", "HEAD").strip(), before,
                            "the skill was not committed after the end review accepted reflect-and-revise")
        self.assertNotIn("SKILL.md", git(self.repo, "status", "--porcelain"))

    def test_document_is_issued_when_the_changes_cannot_be_read(self):
        """Owner decision 7 (2026-10-10): document is left out only on proof that the item's diff touches no code or
        test path; an unreadable diff is no proof, so the stage is issued."""
        self.start()
        self.drive_to("test")
        (self.repo / "fixed.txt").write_text("fixed\n")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])
        with mock.patch.object(item_scope, "changed_paths", return_value=None):
            self.complete(dict(DONE, evidence_refs=[str(self.terminal())]))
        self.assertEqual(nav.current_stage(self.settle()), "document")

    def test_document_is_left_out_when_the_diff_touches_no_code_or_test_path(self):
        self.start()
        self.drive_to("implement", step_plan=self.NO_TESTS)
        (self.repo / "docs").mkdir(exist_ok=True)
        (self.repo / "docs" / "fleet.md").write_text("# Fleet\n")
        self.complete(DONE)
        state = self.settle()
        self.assertEqual(nav.current_stage(state), "reflect-and-revise")
        row = next(row for row in state["history"] if row["stage"] == "document")
        self.assertTrue(row["summary"].startswith(NOT_APPLICABLE), row["summary"])

    def test_implement_outside_the_declared_non_code_paths_is_refused(self):
        self.start()
        self.drive_to("implement", step_plan=self.NO_TESTS)
        (self.repo / "a.py").write_text("x = 2\n")
        self.assert_refused(DONE, r"(?s)declared only non-code paths.*- a.py \(code\).*report send-back", loop=True)
        (self.repo / "a.py").write_text("x = 1\n")
        (self.repo / "notes.txt").write_text("stray\n")
        self.assert_refused(DONE, r"- notes.txt \(code\)", loop=True)  # a path no rule matches counts as code
        (self.repo / "notes.txt").unlink()
        (self.repo / "NOTES.md").write_text("stray\n")
        self.assert_refused(DONE, r"- NOTES.md \(not declared\)", loop=True)
        (self.repo / "NOTES.md").unlink()
        self.complete(DONE)
        self.assertNotEqual(nav.current_stage(self.settle()), "implement")

    def test_a_release_plan_must_name_an_existing_consumer_entry(self):
        self.start()
        self.drive_to("release-plan")
        self.assert_refused(DONE, "must record consumer_entry")
        self.assert_refused(dict(DONE, consumer_entry={"how": "App Launcher: Fleet command",
                                                       "sources": ["force-app/main/default/tabs/Fleet.tab-meta.xml"]}),
                            "consumer_entry sources do not exist in the repository: force-app/main/default/tabs/")
        self.assert_refused(dict(DONE, consumer_entry={"how": "run the tool",
                                                       "sources": [str(self.repo / "missing.py")]}),
                            "must be repository-relative paths")  # refused by name, never globbed (pathlib raises)
        self.complete(dict(DONE, consumer_entry={"how": "run python3 a.py", "sources": ["a.py"]},
                           consumer_checks=[], consumer_checks_na="Synthetic fixture."))

    def test_outer_stages_after_a_non_code_add_work_are_scoped_to_the_delta(self):
        self.start()
        self.drive_to("release-verify")
        self.complete(dict(DONE, outcome="add-work", summary="No navigation entry.",
                           work_items=[{"id": "W2", "title": "Add the tab and app"}]))
        self.drive_to("system-test-author", step_plan=self.NO_TESTS)
        packet = self.packet()
        self.assertIn("Delta after the add-work at release-verify: the corrective item W2 changed only non-code "
                      "paths: docs/fleet.md, force-app/main/default/tabs/Fleet_command.tab-meta.xml.", packet)
        self.assertRegex(packet, r"This stage's result before the add-work: .*/results/nav-[0-9a-f]+\.md\. Keep its "
                                 r"evidence")

    def test_prepare_commits_the_repository_knowledge_home(self):
        self.start()
        self.drive_to("step-plan")
        log = git(self.repo, "log", "--format=%s", "-n", "3")
        self.assertIn("docs(shiploop): record", log)
        self.assertIn("knowledge at prepare", log)
        self.assertIn("docs/shiploop/spec.md", git(self.repo, "ls-files", "docs/shiploop"))

    def test_a_done_step_plan_must_declare_its_paths(self):
        self.start()
        self.drive_to("step-plan")
        refused = lambda result, message: self.assert_refused(result, message, loop=True, fill=False)  # noqa: E731
        refused(dict(DONE, test_commands=COMMANDS), "must list paths")
        refused(dict(DONE, test_commands=COMMANDS, paths=["a.py"]), "must list criteria")
        refused(dict(DONE, test_commands=COMMANDS, paths=["../x"]), "inside the repository")

    def test_without_a_resolvable_runtime_the_packet_says_unavailable_and_blocked_is_accepted(self):
        """Since 2026-10-10 a run with no selected card binds the bundled runtime; one whose card cannot be resolved
        has no loop, so the packet says so and names blocked, which the gate accepts without a receipt."""
        self.start()
        self.drive_to("test")
        state = self.state()
        state["improve_skill"] = str(self.repo / "missing" / "SKILL.md")
        nav.save(self.run_dir, state)
        packet = self.packet()
        self.assertIn("Unavailable: the Until Loop runtime cannot be resolved", packet)
        self.assertIn("Report outcome blocked with this reason.", packet)
        self.assert_refused(DONE, "Until Loop receipt is missing")   # done still needs the loop's receipt
        self.complete(dict(DONE, outcome="blocked", awaiting=SERVICE_WAIT, summary="No Until Loop runtime."))
        self.assertEqual(self.state()["status"], "blocked")

    def test_stages_that_edit_code_rerun_every_command_before_done(self):
        self.start()
        for stage in test_loop.RERUN_STAGES:
            with self.subTest(stage=stage):
                self.drive_to(stage)
                if stage == test_loop.STEP_RERUN_STAGE:
                    # Document reruns what its own edits could affect (design T §8.2, 2b-4b): a code edit, every command.
                    self.assertIn("Test rerun: on done, ShipLoop reruns what your edits since this stage began could "
                                  "affect", self.packet())
                    (self.repo / "a.py").write_text("x = 3\n")
                else:
                    self.assertIn("Test rerun: on done, ShipLoop runs every test command", self.packet())
                (self.repo / "retained.txt").unlink()  # this stage broke a regression test
                expected_tail = (r"Report add-work for a product defect or send-back to "
                                 if stage in test_loop.OUTER_SOURCES else r"Fix the code so every command passes")
                self.assert_refused(DONE, r"(?s)" + stage + r" is not done.*\[regression\] test -f retained.txt"
                                    r" -> exit 1.*" + expected_tail, loop=True)
                (self.repo / "retained.txt").write_text("retained\n")
                self.complete(DONE)
                self.assertNotEqual(nav.current_stage(self.settle()), stage)

    def test_a_done_system_test_with_a_person_only_open_item_advances_and_still_reruns_the_commands(self):
        """a13, S-14: a person-only case is recorded as an open item in the result and never blocks done.

        The script still reruns the recorded system commands (S-9): the open item
        replaces no script-run check, and the next stage's packet carries it.
        """
        self.start()
        self.drive_to("system-test")
        action = self.action()
        # The rendered packet names the route the result below takes.
        self.assertIn("does not block this result", " ".join(self.packet().split()))
        open_item = ("Open item SYS-RENDER-1 (required, person only; this host has no route): owner a person, "
                     "due handoff. Open the page in a signed-in browser, take one turn, report what shows. "
                     "Unverified.")
        (self.repo / "retained.txt").unlink()  # a recorded command fails: the open item cannot excuse it
        self.assert_refused(dict(DONE, summary=open_item),
                            r"(?s)system-test is not done.*\[regression\] test -f retained.txt -> exit 1")
        self.assertFalse(store.read_record(self.run_dir / test_loop.verify_path(action, 1))["passed"])
        (self.repo / "retained.txt").write_text("retained\n")
        self.complete(dict(DONE, summary=open_item))
        state = self.state()
        self.assertEqual(nav.current_stage(state), "product-acceptance")
        self.assertEqual(state["status"], "active")
        self.assertTrue(store.read_record(self.run_dir / test_loop.verify_path(action, 2))["passed"])
        self.assertIn("SYS-RENDER-1", self.packet())  # the last accepted summary reaches the next stage

    def test_twelve_refused_runs_still_judge_done_and_send_back_still_exits(self):
        """Owner 2026-10-24: no run caps.  Twelve refused runs (one more than the old cap of 11) still leave every exit
        working: ShipLoop still runs the commands on done and accepts a now-passing tree, and send-back (the remedy the
        tally names) is accepted through a stopped Until Loop."""
        self.start()
        self.drive_to("test")
        (self.repo / "fixed.txt").write_text("fixed\n")  # the candidate's regression command fails every run
        for attempt in range(1, 13):
            self.assert_refused(DONE, "Refused runs for this action so far: " + str(attempt) + r" \(base, candidate and mutation",
                                loop=True)
        saved = self.state()
        self.run_loop([dict(MATERIAL, continuation_assessment="blocked")])  # the loop stops: the plan is wrong
        self.complete(dict(DONE, outcome="send-back", summary="sh check.sh keeps failing.",
                           evidence_refs=[str(self.terminal())]), loop=False)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        nav.save(self.run_dir, saved)
        (self.repo / "retained.txt").write_text("retained\n")  # a now-passing tree
        self.run_loop([TRIVIAL])
        self.complete(dict(DONE, evidence_refs=[str(self.terminal())]), loop=False)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    TIMED_OUT = ("timeout", None, b"partial output\n", b"")

    def restart(self) -> None:
        """A fresh run in this test's own temporary repository (earlier subtests leave no files behind)."""
        for name in os.listdir(self.run_dir):
            path = self.run_dir / name
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        for name in ("fixed.txt", "retained.txt"):
            (self.repo / name).unlink(missing_ok=True)
        self.start()

    def refuse_unrunnable(self, done: dict, attempts: int = 1) -> None:
        """ShipLoop's own run of the recorded commands times out ``attempts`` times; each refuses done.

        At the test stage the first run to time out is the base run; at a rerun stage it is the candidate run."""
        action = self.action()
        for _number in range(1, attempts + 1):
            with mock.patch.object(test_loop.lint, "run_argv", return_value=self.TIMED_OUT):
                self.assert_refused(done, "timed out, so it reached no verdict", loop=True)
            self.assertTrue(test_loop.latest_attempt_could_not_run(self.run_dir, action))
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)  # a could-not-run attempt never counts

    def test_send_back_is_accepted_at_the_test_stage_after_a_could_not_run_attempt(self):
        self.start()
        self.drive_to("test")
        (self.repo / "fixed.txt").write_text("fixed\n")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        send_back = dict(done, outcome="send-back")
        # Before ShipLoop has any record, a complete loop supports only done.
        self.assert_refused(send_back, "a complete test loop reports outcome done")
        self.refuse_unrunnable(done, attempts=3)
        self.complete(send_back)  # the route the refusal names
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_a_failed_run_does_not_open_send_back_before_the_cap_and_a_complete_loop_still_needs_done(self):
        self.start()
        self.drive_to("test")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])  # complete, but fixed.txt is missing, so ShipLoop's own run fails
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        self.assert_refused(done, r"Refused runs for this action so far: 1 \(base, candidate and mutation")
        self.assertEqual(test_loop.refused_runs(self.run_dir, self.action()), 1)
        self.assert_refused(dict(done, outcome="send-back"), "a complete test loop reports outcome done")
        (self.repo / "fixed.txt").write_text("fixed\n")
        self.complete(done)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_a_later_failed_run_closes_the_could_not_run_route(self):
        """Only ShipLoop's latest record counts: a product failure after a hang is a product failure."""
        self.start()
        self.drive_to("test")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        self.refuse_unrunnable(done)
        self.assert_refused(done, r"Refused runs for this action so far: 1 \(base")  # fixed.txt missing: a real failure
        self.assert_refused(dict(done, outcome="send-back"), "a complete test loop reports outcome done")

    def test_send_back_and_blocked_are_accepted_at_document_after_a_could_not_run_attempt(self):
        """Document's rerun (design T §8.2, 2b-4b: verify's, moved into the step) names send-back in its refusal, so the
        gate must accept send-back (and blocked) once ShipLoop's latest run could not run, as verify's did."""
        for outcome in ("send-back", "blocked"):
            with self.subTest(outcome=outcome):
                self.restart()
                self.drive_to("document")
                (self.repo / "a.py").write_text("x = " + repr(outcome) + "\n")  # code: every command reruns
                self.run_loop([TRIVIAL])
                done = dict(DONE, evidence_refs=[str(self.terminal())])
                chosen = dict(done, outcome=outcome, **({"awaiting": SERVICE_WAIT} if outcome == "blocked" else {}))
                self.assert_refused(chosen, "a complete document loop reports outcome done")  # no record yet
                self.refuse_unrunnable(done, attempts=2)
                self.complete(chosen)
                if outcome == "send-back":
                    self.assertNotEqual(nav.current_stage(self.settle()), "document")
                else:
                    self.assertEqual(self.state()["status"], "blocked")

    def test_send_back_is_accepted_at_document_after_twelve_refused_runs(self):
        """No count of refused runs closes document's rerun gate (owner 2026-10-24): after twelve, done is still judged
        and send-back, the remedy the tally names, is accepted."""
        self.start()
        self.drive_to("document")
        (self.repo / "a.py").write_text("x = 3\n")  # document's own code edit: its rerun runs every command
        self.run_loop([TRIVIAL])
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        (self.repo / "retained.txt").unlink()  # a regression command fails on every run
        for attempt in range(1, 13):
            self.assert_refused(done, "Refused runs for this action so far: " + str(attempt) + r" \(base, candidate and mutation")
        self.assert_refused(done, r"Refused runs for this action so far: 13 \(base")  # still run, still judged
        self.complete(dict(done, outcome="send-back"))  # the route the tally names
        self.assertNotEqual(nav.current_stage(self.settle()), "document")

    def test_the_remedy_outcome_is_accepted_at_every_outer_stage_after_a_could_not_run_attempt(self):
        """Guard: the outer rerun stages have no loop packet; their remedy is add-work with work_items."""
        corrective = [{"id": "W2", "title": "Make the recorded command fit its budget"}]
        for stage in ("system-test", "release-verify"):
            with self.subTest(stage=stage):
                self.restart()
                self.drive_to(stage)
                self.refuse_unrunnable(DONE)
                self.complete(dict(DONE, outcome="add-work", work_items=corrective))
                self.assertIn("W2", [row["id"] for row in self.state()["work_items"]])

    def reach_could_not_run(self, stage: str) -> tuple:
        """A fresh run at ``stage`` whose latest ShipLoop run never reached a verdict: ``(the done result the gate refused,
        the refusal text)``.  An inner stage ends its Until Loop first; an outer one has none."""
        self.restart()
        self.drive_to(stage)
        if stage == test_loop.STEP_RERUN_STAGE:
            (self.repo / "a.py").write_text("x = 3\n")  # document's own code edit: its rerun runs every command
        done = DONE
        if loops.cursor(self.state()) is not None:
            self.run_loop([TRIVIAL])
            done = dict(DONE, evidence_refs=[str(self.terminal())])
        with mock.patch.object(test_loop.lint, "run_argv", return_value=self.TIMED_OUT):
            with self.assertRaises(nav.NavigatorError) as caught:
                self.complete(done, loop=True)
        self.assertTrue(test_loop.latest_attempt_could_not_run(self.run_dir, self.action()))
        return done, str(caught.exception)

    def checkpoint(self) -> Path:
        """Copies of the run directory and the repository as they stand, so one state can take several submissions."""
        base = Path(tempfile.mkdtemp(prefix="shiploop-checkpoint-", dir=self.run_dir.parent))
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        shutil.copytree(self.run_dir, base / "run")
        shutil.copytree(self.repo, base / "repo")
        return base

    def rollback(self, base: Path) -> None:
        for live, saved in ((self.run_dir, base / "run"), (self.repo, base / "repo")):
            shutil.rmtree(live)
            shutil.copytree(saved, live)

    def test_every_exit_a_could_not_run_refusal_names_is_accepted_by_the_gate_at_its_stage(self):
        """ROUTE test (memory test-the-route-not-the-wording; test-economy review, 2026-10-17, row 5): a refusal names the
        exits the model may take, and A1 shipped one the gate itself refused.  At every stage that reruns recorded
        commands, the real refusal text is read for the outcomes it tells the model to report, each is submitted through
        the real ``complete``, and each is accepted.  The tests above submit a hand-picked ``send-back`` or ``add-work``; this
        one takes the outcome from the text, so a refusal that names an exit its stage does not take fails here."""
        corrective = [{"id": "W2", "title": "Make the recorded command fit its budget"}]
        shape = {"blocked": {"awaiting": SERVICE_WAIT}, "add-work": {"work_items": corrective}}
        for stage in test_loop.VERIFY_STAGES:
            # A refused run at an OUTER stage shows the product failing, so its remedy is add-work even where the stage
            # also accepts send-back for a wrong plan (S1.5); an INNER stage's is send-back.
            remedy = "add-work" if stage_spec.STAGE_SPEC[stage].phase == "outer" else "send-back"
            with self.subTest(stage=stage):
                done, refusal = self.reach_could_not_run(stage)
                named = packet_view.named_outcomes(refusal)
                self.assertIn(remedy, named, "the refusal must name the remedy its stage takes: " + refusal)
                self.assertEqual(packet_view.unaccepted_outcomes(stage, refusal), [], refusal)
                saved = self.checkpoint()
                for outcome in named:
                    with self.subTest(stage=stage, outcome=outcome):
                        self.rollback(saved)
                        self.complete(dict(done, outcome=outcome, **shape.get(outcome, {})))
                        recorded = self.state()["history"][-1]
                        self.assertEqual((recorded["stage"], recorded["outcome"]), (stage, outcome))
                        self.assertEqual(self.state()["status"], "blocked" if outcome == "blocked" else "active")

    ID_CHECK = ('if test -f "$1"; then echo "\u2714 TC-1 makes a widget"; echo "Ran 1 test in 0.001s"; echo OK; '
                'else echo "\u2716 TC-1 makes a widget"; echo "Ran 1 test in 0.001s"; echo "FAILED (failures=1)"; '
                'exit 1; fi\n')

    def id_item(self, **row_extra) -> dict:
        (self.repo / "idcheck.sh").write_text(self.ID_CHECK)
        git(self.repo, "add", "idcheck.sh")
        git(self.repo, "commit", "-qm", "id check", "--allow-empty")
        row = dict({"command": "sh idcheck.sh fixed.txt", "suite": "focused", "ids": ["TC-1"]}, **row_extra)
        return {"test_commands": [row, COMMANDS[1]], "paths": ["a.py", "fixed.txt"]}

    def test_a_command_that_tests_a_deployed_target_is_not_run_on_the_base(self):
        """A live run (2026-10-20) took a send-back: the focused command deployed to and tested an org that already held
        the item's change, so the new tests passed on the base for no fault of their own, and the base run had deployed
        the base's files to the org.  A command a platform card lists under Remote tests is not run on the base; the
        record says why, nothing is refused, and the candidate runs still judge the tests."""
        self.start()

        def present_on_base(state):  # the same setup the passes-on-base refusal above uses
            if nav.current_stage(state) == "prepare":
                (self.repo / "fixed.txt").write_text("already\n")
        self.drive_to("test", step_plan=self.id_item(), each=present_on_base)
        action = self.action()
        with mock.patch.object(mutation, "remote_test_commands", return_value=[("example", "sh idcheck.sh")]):
            record, refusal = test_loop._base_run(self.run_dir, self.state(), self.item(), action, DONE)
        self.assertEqual(refusal, "")
        self.assertEqual([run["status"] for run in record["runs"]], ["remote", "counted"])
        self.assertIn("platforms/example.md lists `sh idcheck.sh` under Remote tests", record["runs"][0]["reason"])
        self.assertIsNone(record["runs"][0]["exit"])          # not run
        self.assertTrue(record["passed"])
        # Every command remote: the gate did nothing, and the record says skipped, as the mutation check does.
        with mock.patch.object(mutation, "remote_test_commands",
                               return_value=[("example", "sh idcheck.sh"), ("example", COMMANDS[1]["command"])]):
            record, refusal = test_loop._base_run(self.run_dir, self.state(), self.item(), action, DONE)
        self.assertEqual((refusal, record["disposition"]), ("", "skipped"))
        self.assertIn("tests a deployed target", record["skipped"])
        # The same item without the card entry is still refused (the rule holds for a command that runs on the checkout).
        record, refusal = test_loop._base_run(self.run_dir, self.state(), self.item(), action, DONE)
        self.assertIn("passed TC-1 on the item's base", refusal)

    def canned(self, base: tuple, candidate: tuple):
        """A ``run_argv`` stand-in: ``base`` for a run outside the checkout (the base worktree), else ``candidate``."""
        def run(argv, cwd, timeout, **_kw):
            return base if Path(cwd).resolve() != self.repo else candidate
        return run

    def test_the_base_run_refuses_a_new_test_that_passes_without_the_change(self):
        self.start()

        def present_on_base(state):  # the product file already exists when the item's base is taken
            if nav.current_stage(state) == "prepare":
                (self.repo / "fixed.txt").write_text("already\n")
        self.drive_to("test", step_plan=self.id_item(), each=present_on_base)
        self.assertIn(test_loop.BASE_RULE, " ".join(self.packet().split()))
        (self.repo / "retained.txt").write_text("retained\n")
        action = self.action()
        self.assert_refused(DONE, r"(?s)ShipLoop base run: test is not done.*passed TC-1 on the item's base, "
                                  r"without this item's change", loop=True)
        record = store.read_record(self.run_dir / test_loop.base_path(action, 1))
        self.assertFalse(record["passed"])
        self.assertEqual(record["runs"][0]["status"], "passes-on-base")
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 1)  # a refused base run counts
        # The named exit: a characterisation test goes in red_na, through the same gate.
        self.assert_refused(dict(DONE, red_na=[{"id": "TC-9", "reason": "x"}]), "red_na", loop=True)
        self.complete(dict(DONE, red_na=[{"id": "TC-1", "reason": "Characterises the widget that already exists."}]))
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        with self.assertRaisesRegex(nav.NavigatorError, "red_na"):
            nav._canonical_result(dict(DONE, red_na=[{"id": "TC-1", "reason": "x"}]), stage="document")

    def test_an_empty_red_na_or_retired_tests_list_is_the_field_left_out(self):
        """Stage-prompt review (2026-10-31): 17 test results in 16 runs were refused for `"red_na": []`, and the model
        then deleted the key; an empty list asserts nothing, so it is accepted as the field left out."""
        result = nav._canonical_result(dict(DONE, red_na=[], retired_tests=[]), stage="test")
        self.assertNotIn("red_na", result)
        self.assertNotIn("retired_tests", result)
        with self.assertRaisesRegex(nav.NavigatorError, r"red_na is a non-empty list of \{id, reason"):
            nav._canonical_result(dict(DONE, red_na={}), stage="test")

    # A case shown to fail on a deliberate break of the product (test duty 6, system-test-author duty 5).
    BREAK_CHECKS = [{"id": "ST-2 (a)", "break": "Removed the focus outline rule from app.css.",
                     "failure": "ST-2 (a) failed: the focused button showed no outline, expected a 2px ring."}]

    def test_break_checks_are_optional_evidence_at_test_and_system_test_author(self):
        """A well-shaped break_checks is kept whole at both stages; a result without it, or with an empty list, is
        accepted as before."""
        for stage in ("test", "system-test-author"):
            with self.subTest(stage=stage):
                self.assertEqual(nav._canonical_result(dict(DONE, break_checks=self.BREAK_CHECKS), stage=stage)
                                 ["break_checks"], self.BREAK_CHECKS)
                self.assertNotIn("break_checks", nav._canonical_result(DONE, stage=stage))
                self.assertNotIn("break_checks", nav._canonical_result(dict(DONE, break_checks=[]), stage=stage))

    def test_a_misshaped_break_checks_is_refused_naming_the_field(self):
        row = self.BREAK_CHECKS[0]
        for bad in (dict(row), "ST-2 (a) failed on its break", [{"id": row["id"], "break": row["break"]}],
                    [dict(row, failure="")], [dict(row, id="  ")]):
            for stage in ("test", "system-test-author"):
                with self.subTest(bad=bad, stage=stage), self.assertRaisesRegex(nav.NavigatorError, r"^break_checks "):
                    nav._canonical_result(dict(DONE, break_checks=bad), stage=stage)
        with self.assertRaisesRegex(nav.NavigatorError,
                                    "break_checks is allowed only on a done test or system-test-author result"):
            nav._canonical_result(dict(DONE, break_checks=self.BREAK_CHECKS), stage="document")
        with self.assertRaisesRegex(nav.NavigatorError, "a blocked result does not carry break_checks"):
            nav._canonical_result(dict(DONE, outcome="blocked", awaiting=SERVICE_WAIT, break_checks=self.BREAK_CHECKS),
                                  stage="test")

    def test_the_test_stage_stores_its_break_checks_in_the_result_file(self):
        self.start()
        self.drive_to("test")
        action = self.action()
        (self.repo / "fixed.txt").write_text("fixed\n")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])
        rows = [dict(self.BREAK_CHECKS[0], id="TC-1")]
        self.complete(dict(DONE, evidence_refs=[str(self.terminal())], break_checks=rows))
        self.assertNotEqual(nav.current_stage(self.state()), "test")
        self.assertEqual(store.read_record(self.run_dir / "results" / (action + ".md"))["result"]["break_checks"], rows)

    def test_system_test_author_notes_a_host_dependent_row_no_break_check_names(self):
        """A notice, never a refusal: a host-dependent row whose cases break_checks does not name is accepted, and the
        accepted result says its cases were not shown to fail; a row break_checks names, or a row that needs no host
        tool, gets none.  The result file keeps break_checks."""
        self.start()
        self.drive_to("system-test-author")
        action = self.action()
        browser = {"command": "sh check.sh fixed.txt", "suite": "focused", "ids": ["ST-1", "ST-2"],
                   "host_dependent": True}
        plain = {"command": "test -f retained.txt", "suite": "focused", "ids": ["ST-3"]}
        output = self.complete(dict(DONE, system_commands=[browser, plain]))
        notices = [line for line in output.splitlines() if line.startswith(test_loop.BREAK_NOTICE_PREFIX)]
        self.assertEqual(len(notices), 1, output)
        self.assertIn("sh check.sh fixed.txt", notices[0])
        self.assertIn("ST-1, ST-2", notices[0])
        self.assertIn("not shown to fail", notices[0])
        self.assertIn("this result is accepted", notices[0])
        self.assertNotIn("ST-3", notices[0])
        self.assertNotEqual(nav.current_action(self.settle())["id"], action)
        # One sub-case of the row named in break_checks is enough: no notice.
        self.assertEqual(test_loop.break_check_notices(dict(DONE, system_commands=[browser, plain],
                                                            break_checks=self.BREAK_CHECKS)), [])
        self.assertEqual(test_loop.break_check_notices(dict(DONE, system_commands=[plain])), [])

    def test_system_test_author_stores_its_break_checks_in_the_result_file(self):
        self.start()
        self.drive_to("system-test-author")
        action = self.action()
        browser = {"command": "sh check.sh fixed.txt", "suite": "focused", "ids": ["ST-2"], "host_dependent": True}
        output = self.complete(dict(DONE, system_commands=[browser], break_checks=self.BREAK_CHECKS))
        self.assertNotIn(test_loop.BREAK_NOTICE_PREFIX, output)
        self.settle()
        self.assertEqual(store.read_record(self.run_dir / "results" / (action + ".md"))["result"]["break_checks"],
                         self.BREAK_CHECKS)

    def test_a_new_test_that_fails_on_the_base_is_accepted_once_it_passes_on_the_candidate(self):
        self.start()
        self.drive_to("test", step_plan=self.id_item())
        (self.repo / "retained.txt").write_text("retained\n")
        action = self.action()
        self.assert_refused(DONE, r"(?s)test is not done.*sh idcheck.sh fixed.txt -> exit 1", loop=True)
        base = store.read_record(self.run_dir / test_loop.base_path(action, 1))
        self.assertTrue(base["passed"])
        self.assertEqual(base["runs"][0]["status"], "red")
        self.assertEqual(base["runs"][0]["id_outcomes"], {"TC-1": "failed"})
        (self.repo / "fixed.txt").write_text("fixed\n")
        self.complete(DONE)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_a_load_failure_is_red_on_the_base_only_when_it_names_a_file_the_item_adds(self):
        """The defect class test-author's probe guarded: tests load a file the item creates.  On the base that file
        is missing, so the test fails to load; owner decision 3 counts that as RED, and only that."""
        loader = ('if test ! -f widgets.txt; then echo "Error: Cannot find module \'./widgets\'"; exit 1; fi\n'
                  'echo "\u2714 TC-01 makes a widget"; echo "Ran 1 test in 0.001s"; echo OK\n')
        for adds, accepted in ((True, True), (False, False)):
            with self.subTest(adds_the_loaded_file=adds):
                self.restart()
                (self.repo / "run.sh").write_text(loader)
                if not adds:
                    (self.repo / "widgets.txt").write_text("on the base\n")
                self.drive_to("test", step_plan={"test_commands": [
                    {"command": "sh run.sh", "suite": "focused", "ids": ["TC-01"]}, COMMANDS[1]],
                    "paths": ["a.py", "widgets.txt", "run.sh"]})
                (self.repo / "retained.txt").write_text("retained\n")
                if not adds:
                    (self.repo / "widgets.txt").unlink()
                    with mock.patch.object(test_loop.lint, "run_argv", side_effect=self.canned(
                            ("failed", 1, b"Error: Cannot find module './gadgets'\n", b""),
                            ("passed", 0, "\u2714 TC-01 x\nRan 1 test in 0.001s\nOK\n".encode(), b""))):
                        self.assert_refused(DONE, r"did not run TC-01 on the base, and no load failure in its output "
                                                  r"names a file this item adds", loop=True)
                    continue
                (self.repo / "widgets.txt").write_text("created by the item\n")
                action = self.action()
                self.complete(DONE)
                record = store.read_record(self.run_dir / test_loop.base_path(action, 1))
                self.assertEqual(record["runs"][0]["status"], "red")
                self.assertEqual(record["runs"][0]["load_failure_names"], ["widgets.txt"])

    def test_the_base_run_never_gates_an_outcome_other_than_done(self):
        """GUARD: the host can always send back or block, so no command runs for them."""
        for outcome, extra in (("send-back", {}), ("blocked", {"awaiting": SERVICE_WAIT})):
            with self.subTest(outcome=outcome):
                self.restart()
                self.drive_to("test", step_plan=self.id_item())
                with mock.patch.object(test_loop, "verify", side_effect=AssertionError("no command runs")), \
                        mock.patch.object(test_loop, "base_check", side_effect=AssertionError("no base run")):
                    self.complete(dict(DONE, outcome=outcome, **extra))
                self.assertEqual(self.state()["status"], "active" if outcome == "send-back" else "blocked")

    def test_an_item_with_no_focused_command_has_no_new_test_to_hold_red(self):
        """GUARD: no command, no base command run; a regression command alone is only counted on the base."""
        for name, plan, based in (("test_commands_na", {"test_commands": [], "test_commands_na": "Docs-only item.",
                                                        "paths": ["a.py"]}, False),
                                  ("regression only", {"test_commands": [COMMANDS[1]], "paths": ["a.py"]}, True)):
            with self.subTest(name):
                self.restart()
                self.drive_to("test", step_plan=plan)
                (self.repo / "retained.txt").write_text("retained\n")
                action = self.action()
                self.complete(DONE)
                self.assertNotEqual(nav.current_stage(self.settle()), "test")
                path = self.run_dir / test_loop.base_path(action, 1)
                runs = store.read_record(path)["runs"] if path.exists() else []
                self.assertEqual([run["status"] for run in runs], ["counted"] if based else [])

    def test_a_printed_path_and_a_file_guard_are_not_a_load_failure(self):
        """A live run (2026-10-20): `printf '%s\\n' <new file> && test -f <new file> && ...` reran an earlier item's tests;
        on the base the guard failed, the output named the new file, and that read as RED.  A line that is only a path
        is no load failure, so the IDs read as not run; a loader's error line naming the file is still RED."""
        row = {"suite": "focused", "command": "x", "ids": ["TC_15"]}
        added = ["force-app/main/default/lwc/board/board.js"]
        faked = test_loop._judge_base(row, 1, "force-app/main/default/lwc/board/board.js\n", [], [], added)
        self.assertEqual(faked["status"], "not-run")
        self.assertNotIn("load_failure_names", faked)
        real = test_loop._judge_base(row, 1, "Error: Cannot find module 'force-app/main/default/lwc/board/board.js'\n",
                                     [], [], added)
        self.assertEqual((real["status"], real["load_failure_names"]), ("red", added))
        self.assertIn("a guard that only checks or prints a file's path is not that failure",
                      test_loop._explain_base(dict(faked, command="x", suite="focused")))

    def test_the_judge_reads_recorded_node_output_as_a_load_failure(self):
        """A file that fails to load is one synthetic failing test named by its path; no test of it ran, so it reads as
        zero tests at the candidate run, and on the base it is RED only when it names a file the item adds."""
        self.assertEqual(test_loop.counts.count(NODE_LOAD_FAILURE, 1)["ran"], 0)
        focused = {"suite": "focused", "command": "x"}
        listed = dict(focused, ids=["TC-01"])
        self.assertEqual(test_loop.judge(focused, 1, NODE_LOAD_FAILURE)["status"], "no-tests")
        self.assertEqual(test_loop.judge(listed, 1, NODE_LOAD_FAILURE)["status"], "no-tests")
        base = lambda row, out, added: test_loop._judge_base(row, 1, out, [], [], added)["status"]  # noqa: E731
        self.assertEqual(base(listed, NODE_LOAD_FAILURE, []), "not-run")
        self.assertEqual(base(listed, NODE_LOAD_FAILURE, ["widgets.js"]), "red")
        self.assertEqual(base(listed, NODE_ONE_FAILING, []), "red")
        self.assertEqual(base(dict(focused, ids=["TC-02"]), NODE_ONE_FAILING, []), "passes-on-base")

    def test_the_judge_reads_recorded_unittest_load_failure_as_no_test_ran(self):
        """The unittest counterpart of the Node characterisation above: no ID is listed, so only the count refuses it."""
        focused = {"suite": "focused", "command": "x"}
        self.assertEqual(test_loop.counts.count(UNITTEST_LOAD_FAILURE, 1)["ran"], 0)
        self.assertEqual(test_loop.judge(focused, 1, UNITTEST_LOAD_FAILURE)["status"], "no-tests")
        listed = dict(focused, ids=["test_tc_1"])
        self.assertEqual(test_loop._judge_base(listed, 1, UNITTEST_LOAD_FAILURE, [], [], ["widgets.py"])["status"],
                         "red")

    def test_the_base_rules_and_the_duty_sentences_name_no_technology(self):
        """S-8: the engine's prose speaks of a file or module and a test, never of a runner, a language or a product."""
        texts = [test_loop.BASE_RULE, test_loop.FLOOR_RULE, test_loop.RATCHET_RULE]
        for stage, first, last in (("test", "`red_na`: each new test passing on the item base without this change",
                                    "is refused)"),
                                   ("test-spec", "RED: how it fails on the item's base",
                                    "if it already passes.")):
            duty = " ".join(prompts.duty(stage).split())
            self.assertIn(first, duty)
            texts.append(duty[duty.index(first):duty.index(last) + len(last)])
        for text in texts:
            for word in ("node", "npm", "jest", "pytest", "python", "javascript", "java ", "game", "widget"):
                self.assertNotIn(word, text.lower(), word)

    def test_the_whole_word_rule_is_stated_on_the_refusal_and_the_title_fix_is_accepted(self):
        """A1 (a Checkers run, 2026-10-09): tests titled `TC-4a` while the step plan listed `TC-4`.  The refusal named
        `--verbose`, though the runner already printed the names, and the model read the engine source for the rule."""
        self.start()
        self.drive_to("test", step_plan=self.id_item(ids=["TC-4"]))
        (self.repo / "retained.txt").write_text("retained\n")
        action = self.action()
        red = ("failed", 1, "\u2716 TC-4 initial position\nRan 1 test in 0.001s\nFAILED (failures=1)\n".encode(), b"")
        titled = b"\xe2\x9c\x94 TC-4a initial position (0.6ms)\n..\nRan 2 tests in 0.001s\n\nOK\n"
        with mock.patch.object(test_loop.lint, "run_argv", side_effect=self.canned(red, ("passed", 0, titled, b""))):
            with self.assertRaises(nav.NavigatorError) as raised:
                self.complete(DONE)
        flat = " ".join(str(raised.exception).split())
        self.assertIn("did not show TC-4 as a whole word (unittest reported 2 run, 0 failed). A listed ID counts only "
                      "as its own word in a test's printed name", flat)
        self.assertIn("TC-4 appears only inside: \u2714 TC-4a initial position (0.6ms)", flat)
        self.assertIn("`TC-4 (a)`", flat)
        self.assertNotIn("--verbose", flat)
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertEqual(record["runs"][0]["ids_inside"], {"TC-4": "\u2714 TC-4a initial position (0.6ms)"})
        renamed = titled.replace(b"TC-4a", b"TC-4 (a)")
        with mock.patch.object(test_loop.lint, "run_argv", side_effect=self.canned(red, ("passed", 0, renamed, b""))):
            self.complete(DONE)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_an_id_that_starts_another_id_is_a_missing_test_not_a_title_to_fix(self):
        """GUARD (kills a raw substring match): `TC-1` listed, `TC-10` and `TC-13` printed.  The test is missing;
        "title each test so its ID stands alone" would send the model to retitle tests that are fine, so the
        select-and-print remedy stays."""
        self.start()
        self.drive_to("test", step_plan=self.id_item(ids=["TC-1", "TC-3"]))
        (self.repo / "retained.txt").write_text("retained\n")
        red = ("failed", 1, "\u2716 TC-1 a\n\u2716 TC-3 b\nRan 2 tests in 0.001s\nFAILED (failures=2)\n".encode(), b"")
        printed = (b"\xe2\x9c\x94 TC-10 a (1ms)\n\xe2\x9c\x94 TC-13 b (1ms)\n\xe2\x9c\x94 TC-2 c (1ms)\n"
                   b"...\nRan 3 tests in 0.001s\n\nOK\n")
        with mock.patch.object(test_loop.lint, "run_argv", side_effect=self.canned(red, ("passed", 0, printed, b""))):
            with self.assertRaises(nav.NavigatorError) as raised:
                self.complete(DONE)
        flat = " ".join(str(raised.exception).split())
        self.assertIn("did not show TC-1, TC-3 running (unittest reported 3 run, 0 failed). Make the command select "
                      "those cases and print test names (for example --verbose).", flat)
        self.assertNotIn("as a whole word", flat)
        self.assertNotIn("appears only inside", flat)

    def floor_item(self) -> dict:
        """A step plan whose focused command prints `Ran N tests`, failing while fixed.txt is missing.

        N is read from docs/count.txt in the directory the command runs in, else from n.txt beside the script: the base
        run (a worktree without docs/count.txt) counts ``ran``'s number, the candidate run ``ran_here``'s.  The tally
        lives under docs/ so the mutation check does not take the runner's own number for product code."""
        script = self.repo.parent / "counted.sh"
        script.write_text('n=$(cat docs/count.txt 2>/dev/null || cat "$(dirname "$0")/n.txt")\n'
                          'echo "Ran $n tests in 0.001s"\n'
                          'if test -f "$1"; then echo OK; else echo "FAILED (failures=1)"; exit 1; fi\n')
        command = "sh " + shlex.quote(str(script)) + " fixed.txt"
        return {"test_commands": [{"command": command, "suite": "focused"}, COMMANDS[1]], "paths": ["a.py"]}

    def ran(self, tests: int) -> None:
        (self.repo.parent / "n.txt").write_text(str(tests))

    def ran_here(self, tests: int) -> None:
        (self.repo / "docs").mkdir(exist_ok=True)
        (self.repo / "docs" / "count.txt").write_text(str(tests))

    def loop_done(self) -> dict:
        """The files both commands need, one trivial loop iteration, and the done that cites its terminal packet."""
        (self.repo / "fixed.txt").write_text("fixed\n")
        (self.repo / "retained.txt").write_text("retained\n")
        self.run_loop([TRIVIAL])
        return dict(DONE, evidence_refs=[str(self.terminal())])

    def test_a_test_run_of_fewer_tests_than_the_base_is_refused_and_restoring_them_is_accepted(self):
        """Owner decision 2 (2026-10-10): the floor is the larger of the base run's count and the most an earlier run of
        this action counted, so a test removed or skipped to get green is refused at the same stage."""
        self.start()
        self.ran(3)
        self.drive_to("test", step_plan=self.floor_item())
        self.assertIn(" ".join(test_loop.FLOOR_RULE.split()), " ".join(self.packet().split()))
        action = self.action()
        self.ran_here(2)
        done = self.loop_done()
        with self.assertRaises(nav.NavigatorError) as raised:
            self.complete(done)
        flat = " ".join(str(raised.exception).split())
        self.assertIn("ran fewer tests than its floor (at least 3: 3 on the base) (unittest reported 2 run, 0 failed). "
                      "Restore the tests that were removed or now skip.", flat)
        self.assertNotIn("report send-back", flat)  # send-back is not open yet at this loop stage
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertEqual(record["runs"][0]["status"], "too-few-tests")
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 1)  # a product failure: it counts toward the cap
        self.assert_refused(dict(done, outcome="send-back"), "a complete test loop reports outcome done")
        self.ran_here(3)
        self.complete(done)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_the_most_an_earlier_run_of_the_action_counted_is_also_the_floor(self):
        """A command that passed with 5 tests in a run another command failed may not run 4 in the next."""
        self.start()
        self.ran(2)
        self.drive_to("test", step_plan=self.floor_item())
        (self.repo / "fixed.txt").write_text("fixed\n")
        self.ran_here(5)
        self.run_loop([TRIVIAL])
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        self.assert_refused(done, r"\[regression\] test -f retained.txt -> exit 1")  # the focused command ran 5
        (self.repo / "retained.txt").write_text("retained\n")
        self.ran_here(4)
        self.assert_refused(done, r"ran fewer tests than its floor \(at least 5: the larger of 2 on the base and 5 in "
                                  r"an earlier run\)")
        self.ran_here(5)
        self.complete(done)

    def test_a_deliberate_retirement_lowers_the_floor_only_for_a_test_the_base_showed(self):
        self.start()
        self.ran(3)
        plan = self.floor_item()
        script = self.repo.parent / "counted.sh"
        script.write_text('n=$(cat docs/count.txt 2>/dev/null || cat "$(dirname "$0")/n.txt")\n'
                          'test -f docs/count.txt || echo "\u2716 OLD-1 legacy behaviour"\n'
                          'echo "Ran $n tests in 0.001s"\n'
                          'if test -f "$1"; then echo OK; else echo "FAILED (failures=1)"; exit 1; fi\n')
        self.drive_to("test", step_plan=plan)
        self.ran_here(2)
        done = self.loop_done()
        self.assert_refused(dict(done, retired_tests=[{"id": "NEVER-1", "reason": "x"}]),
                            "retired_tests names NEVER-1, which ShipLoop cannot see removed")
        self.assert_refused(dict(done, retired_tests=[{"id": "OLD-1"}]), "retired_tests")
        self.complete(dict(done, retired_tests=[{"id": "OLD-1", "reason": "R-2 replaced the legacy behaviour."}]))
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_a_document_rerun_is_held_to_the_count_the_test_stage_accepted(self):
        """The rerun stages hold the ratchet: no fewer tests than ShipLoop accepted for this item since its latest step
        plan; a revised step plan starts the count again."""
        self.start()
        self.ran(3)
        self.drive_to("test", step_plan=self.floor_item())
        self.ran_here(5)
        self.complete(self.loop_done())
        self.drive_to("document")
        self.assertIn(" ".join(test_loop.RATCHET_RULE.split()), " ".join(self.packet().split()))
        action = self.action()
        self.ran_here(4)
        (self.repo / "a.py").write_text("x = 4\n")  # document's own code edit: its rerun runs every command
        self.run_loop([TRIVIAL])
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        self.assert_refused(done, r"(?s)document is not done.*ran fewer tests than its floor \(at least 5: an earlier "
                                  r"run of this command that ShipLoop accepted for this item\)")
        self.assertEqual(store.read_record(self.run_dir / test_loop.verify_path(action, 1))["runs"][0]["accepted_ran"],
                         5)
        self.ran_here(5)
        self.complete(done)
        self.assertNotEqual(nav.current_stage(self.settle()), "document")

    def test_the_send_back_a_document_floor_refusal_names_is_accepted(self):
        """Document's rerun floor refusal says "report send-back naming what was removed and why"; that route must
        pass document's real gate (owner rule: test the route, not the wording)."""
        self.start()
        self.ran(3)
        self.drive_to("test", step_plan=self.floor_item())
        self.ran_here(5)
        self.complete(self.loop_done())
        self.drive_to("document")
        self.ran_here(4)
        (self.repo / "a.py").write_text("x = 4\n")  # document's own code edit: its rerun runs every command
        self.run_loop([TRIVIAL])
        done = dict(DONE, evidence_refs=[str(self.terminal())])
        self.assert_refused(done, "report send-back naming what was removed and why")
        self.complete(dict(done, outcome="send-back", summary="The plan changed: one case was removed with R-3."))
        self.assertNotEqual(nav.current_stage(self.settle()), "document")

    # -- the mutation check (owner decision 2026-10-11: tests after the build must catch something) ----------------

    CALC = "def add(a, b):\n    return a + b\n\n\ndef is_big(n):\n    return n > 10\n"
    EMPTY_TEST = ("import unittest\n\nimport calc  # noqa: F401\n\n\nclass CalcTests(unittest.TestCase):\n"
                  "    def test_tc1(self):\n        self.assertTrue(True)\n")
    REAL_TEST = ("import unittest\n\nimport calc\n\n\nclass CalcTests(unittest.TestCase):\n"
                 "    def test_tc1(self):\n        self.assertEqual(calc.add(2, 3), 5)\n"
                 "        self.assertTrue(calc.is_big(11))\n        self.assertFalse(calc.is_big(10))\n")

    def calc_item(self, test_text: str) -> None:
        """Drive to the test stage of an item that adds calc.py during implement, then write ``test_text`` as its focused test file.

        On the base calc.py is missing, so the test fails to load there: RED by the base rule, whatever it asserts."""
        isolated = mock.patch.dict(os.environ, {"PYTHONDONTWRITEBYTECODE": "1"})
        isolated.start()
        self.addCleanup(isolated.stop)
        self.start()

        def build(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "calc.py").write_text(self.CALC)

        self.drive_to("test", step_plan={"test_commands": [
            {"command": "python3 -m unittest -v test_calc", "suite": "focused", "ids": ["test_tc1"]}, COMMANDS[1]],
            "paths": ["a.py", "calc.py", "test_calc.py"]}, each=build)
        (self.repo / "test_calc.py").write_text(test_text)

    def item(self) -> str:
        return nav._active_cursor(self.state())[2] or ""

    def tree_bytes(self) -> dict:
        files = {str(path.relative_to(self.repo)): path.read_bytes() for path in self.repo.rglob("*")
                 if path.is_file() and ".git" not in path.relative_to(self.repo).parts}
        return {"files": files, "status": git(self.repo, "status", "--porcelain"),
                "worktrees": git(self.repo, "worktree", "list", "--porcelain")}

    def test_a_test_that_only_loads_the_new_module_is_refused_by_the_mutation_check(self):
        """The Checkers defect (88d412e9): every new test was RED on the base only because rules.js could not load.
        The base run still accepts that, and the mutation check refuses the test that asserts nothing."""
        self.calc_item(self.EMPTY_TEST)
        action = self.action()
        self.assertIn("mutates a sample of the changed product lines", " ".join(self.packet().split()))
        self.assert_refused(self.loop_done(), r"(?s)ShipLoop mutation check: test is not done.*"
                                              r"- calc.py:2: ' \+ ' -> ' - '.*the test spec's oracle states")
        base = store.read_record(self.run_dir / test_loop.base_path(action, 1))
        self.assertEqual(base["runs"][0]["status"], "red")  # the load failure of an added file is still RED
        record = store.read_record(self.run_dir / test_loop.mutation_path(action, 1))
        self.assertFalse(record["passed"])
        self.assertEqual(record["killed"], 0)
        self.assertEqual(record["survived"], len(record["mutants"]))
        self.assertGreater(record["survived"], 0)
        self.assertLessEqual(len(record["mutants"]), mutation.MUTANT_SAMPLE)
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 1)  # counts toward the cap

    def test_a_test_with_a_real_assertion_kills_a_mutant_and_is_accepted(self):
        self.calc_item(self.REAL_TEST)
        action = self.action()
        self.complete(self.loop_done())
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        record = store.read_record(self.run_dir / test_loop.mutation_path(action, 1))
        self.assertTrue(record["passed"])
        self.assertGreater(record["killed"], 0)
        self.assertEqual(record["unmutated"]["status"], "passed")
        self.assertEqual({row["file"] for row in record["mutants"]}, {"calc.py"})  # never the test file

    def test_a_docs_only_change_passes_with_no_mutants(self):
        self.start()
        self.drive_to("test")
        (self.repo / "docs").mkdir(exist_ok=True)
        (self.repo / "docs" / "guide.md").write_text("Set `limit = 10` when x == 1 is true.\n")
        (self.repo / "fixed.txt").write_text("fixed\n")
        lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertEqual(lines, ["mutation: skipped (no mutants: no changed product line matched an operator)"])
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertTrue(record["passed"])
        self.assertEqual(record["mutants"], [])

    def test_mutation_excludes_colocated_test_css_and_executed_test_scripts_not_app_code(self):
        """Neutral polyglot fixture: *Test.* classes, CSS assets, and executed test scripts stay out of product_files."""
        isolated = mock.patch.dict(os.environ, {"PYTHONDONTWRITEBYTECODE": "1"})
        isolated.start()
        self.addCleanup(isolated.stop)
        self.start()

        def build(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "scripts").mkdir(exist_ok=True)
                (self.repo / "Foo.py").write_text(self.CALC)
                (self.repo / "FooTest.py").write_text(
                    "import unittest\n\nclass FooTest(unittest.TestCase):\n    def test_eq(self):\n"
                    "        self.assertEqual(1 + 1, 2)\n"
                )
                (self.repo / "view.css").write_text(".badge { z-index: 10; opacity: 1; }\n")
                (self.repo / "app_entry.py").write_text(
                    "LIMIT = 10\ndef get_limit():\n    return LIMIT\n"
                )
                (self.repo / "scripts" / "check_foo.py").write_text(
                    "import sys\nsys.path.insert(0, '.')\nimport Foo\nimport app_entry\n"
                    "sys.exit(0 if Foo.add(2, 3) == 5 and Foo.is_big(11) and not Foo.is_big(10) and app_entry.get_limit() == 10 else 1)\n"
                )

        self.drive_to(
            "test",
            step_plan={
                "test_commands": [
                    {"command": "python3 scripts/check_foo.py && python3 app_entry.py", "suite": "focused", "ids": ["TC-1"]},
                    {"command": "python3 -m unittest test_foo", "suite": "regression", "min_tests": 1},
                ],
                "paths": ["a.py", "Foo.py", "FooTest.py", "view.css", "app_entry.py", "scripts/check_foo.py", "test_foo.py"],
            },
            each=build,
        )
        lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertTrue(lines and lines[0].startswith("mutation: "), lines)
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertEqual(sorted(record["product_files"]), ["Foo.py", "app_entry.py"])
        self.assertNotIn("FooTest.py", record["product_files"])
        self.assertNotIn("view.css", record["product_files"])
        self.assertNotIn("scripts/check_foo.py", record["product_files"])
        self.assertTrue(record["passed"])
        self.assertGreater(record["killed"], 0)

    def test_mutation_strips_wrappers_and_excludes_e2e_and_smoke_scripts_preserving_app_entry(self):
        """Executed e2e/ and smoke scripts behind env/timeout/nohup stay out of product_files; app_entry stays in."""
        self.assertEqual(mutation._command_test_scripts("node e2e/browser_e2e.mjs"), {"e2e/browser_e2e.mjs"})
        self.assertEqual(mutation._command_test_scripts("timeout 120 node smoke.mjs"), {"smoke.mjs"})
        self.assertEqual(
            mutation._command_test_scripts("timeout -s KILL 60 pytest run_suite.py"),
            {"run_suite.py"},
        )
        self.assertEqual(mutation._command_test_scripts("env FOO=1 node e2e/run.mjs"), {"e2e/run.mjs"})
        self.assertEqual(
            mutation._command_test_scripts("nohup node scripts/smoke_check.mjs"),
            {"scripts/smoke_check.mjs"},
        )
        self.assertEqual(mutation._command_test_scripts("python3 app_entry.py"), set())
        self.assertEqual(mutation._command_test_scripts("node src/server.mjs"), set())

        isolated = mock.patch.dict(os.environ, {"PYTHONDONTWRITEBYTECODE": "1"})
        isolated.start()
        self.addCleanup(isolated.stop)
        self.start()

        def build(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "e2e").mkdir(exist_ok=True)
                (self.repo / "Foo.py").write_text(self.CALC)
                (self.repo / "app_entry.py").write_text(
                    "LIMIT = 10\ndef get_limit():\n    return LIMIT\n"
                )
                (self.repo / "e2e" / "helper.py").write_text(
                    "BASE_OFFSET = 5\ndef off():\n    return BASE_OFFSET\n"
                )
                (self.repo / "e2e" / "browser_e2e.py").write_text(
                    "import sys\nsys.path.insert(0, '.')\nimport Foo\nimport app_entry\nfrom e2e import helper\n"
                    "sys.exit(0 if Foo.add(2, 3) == 5 and Foo.is_big(11) and not Foo.is_big(10) "
                    "and app_entry.get_limit() == 10 and helper.off() == 5 else 1)\n"
                )
                (self.repo / "smoke.py").write_text(
                    "import sys\nsys.path.insert(0, '.')\nimport app_entry\n"
                    "sys.exit(0 if app_entry.get_limit() == 10 else 1)\n"
                )

        self.drive_to(
            "test",
            step_plan={
                "test_commands": [
                    {"command": "env FOO=1 python3 e2e/browser_e2e.py && timeout 30 python3 smoke.py && python3 app_entry.py",
                     "suite": "focused", "ids": ["TC-1"]},
                    {"command": "python3 -m unittest test_foo", "suite": "regression", "min_tests": 1},
                ],
                "paths": ["a.py", "Foo.py", "app_entry.py", "e2e/helper.py", "e2e/browser_e2e.py", "smoke.py", "test_foo.py"],
            },
            each=build,
        )
        lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertTrue(lines and lines[0].startswith("mutation: "), lines)
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertEqual(sorted(record["product_files"]), ["Foo.py", "app_entry.py"])
        self.assertNotIn("e2e/browser_e2e.py", record["product_files"])
        self.assertNotIn("e2e/helper.py", record["product_files"])
        self.assertNotIn("smoke.py", record["product_files"])
        self.assertTrue(record["passed"])
        self.assertGreater(record["killed"], 0)

    def test_a_focused_command_that_tests_a_deployed_target_is_skipped_with_the_card_named(self):
        """A live run (2026-10-18) refused good tests: the focused commands ran Apex tests in the org, which the mutated
        copy never reached, so 0 of 8 mutants were killed. A command a platform card lists under Remote tests is
        skipped with the reason, and nothing is refused."""
        self.calc_item(self.EMPTY_TEST)  # refused by the check when it runs (the test above)
        with mock.patch.object(mutation, "remote_test_commands",
                               return_value=[("example", "python3 -m unittest")]):
            lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertEqual(len(lines), 1)
        self.assertIn("mutation: skipped (its focused commands test a deployed target (platforms/example.md lists "
                      "`python3 -m unittest` under Remote tests)", lines[0])
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertTrue(record["passed"])
        self.assertEqual(record["mutants"], [])

    def test_a_remote_focused_command_left_out_of_the_base_run_is_named_red_unobserved(self):
        """Run-5 batch I2: product-acceptance names each focused command whose RED no base run saw, because it tests a
        deployed target; nothing is printed when every focused command ran on the base.  (Verify printed its own item's
        too; it is retired, design T §9.1 2b-4c.)"""
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            state = {"history": [{"action": "t1", "stage": "test", "workitem": "W1"},
                                 {"action": "t2", "stage": "test", "workitem": "W2"}],
                     "work_items": [{"id": "W1"}, {"id": "W2"}]}
            store.write_record(run / test_loop.base_path("t1", 1), {"runs": [
                {"command": "sf apex run test --class-names A", "suite": "focused", "status": "remote"},
                {"command": "npx jest", "suite": "focused", "status": "red"}]}, "base")
            store.write_record(run / test_loop.base_path("t2", 1), {"runs": [
                {"command": "npx jest", "suite": "focused", "status": "red"}]}, "base")
            self.assertEqual(test_loop.red_unobserved(run, state, ["W1", "W2"]),
                             [("W1", "sf apex run test --class-names A")])
            lines = nav._red_unobserved_lines(run, state, "product-acceptance", None)
            self.assertTrue(lines[0].startswith("RED unobserved: the base run left these remote commands out"))
            self.assertEqual(lines[1:], ["- W1: `sf apex run test --class-names A`"])
            state["history"] = state["history"][1:]  # W2 alone: its focused command ran on the base
            state["work_items"] = state["work_items"][1:]
            self.assertEqual(nav._red_unobserved_lines(run, state, "product-acceptance", None), [])

    def test_the_salesforce_card_lists_its_remote_test_commands_and_a_local_one_still_runs(self):
        commands = mutation.remote_test_commands()
        self.assertIn(("salesforce", "sf apex run test"), commands)
        self.assertIn(("salesforce", "sf project deploy validate"), commands)
        self.assertIn(("salesforce", "sf project deploy start"), commands)
        self.assertEqual(mutation.remote_only_extensions().get("salesforce"), [".cls", ".trigger", ".xml"])
        self.assertIsNone(mutation._remote_reason([{"command": "npx sfdx-lwc-jest -- --verbose"}]))
        # Run-5 batch I2: beside a local command, a remote one is left out of the mutant runs and recorded.
        local, remote = mutation.split_remote([{"command": "npx sfdx-lwc-jest -- --verbose"},
                                               {"command": "sf apex run test --class-names A"}])
        self.assertEqual(([row["command"] for row in local], remote),
                         (["npx sfdx-lwc-jest -- --verbose"], ["sf apex run test --class-names A"]))
        self.assertIsNone(mutation._remote_reason([{"command": "sf apex run test --class-names A"},
                                                   {"command": "python3 -m pytest -v"}]))
        self.assertIn("platforms/salesforce.md", mutation._remote_reason(
            [{"command": "sf apex run test --target-org de --class-names SLTest --synchronous"}]))

    def test_mixed_local_and_remote_item_skips_remote_only_extensions_and_honors_recorded_not_refused(self):
        """Regression for D-MIXED-REMOTE-MUTATION-CONFLICT:
        1. Remote-only files (.cls) sorting ahead of local code files do not starve local code of mutant sampling.
        2. When remote_commands_skipped is nonempty and 0 mutants are killed on remaining files, 'recorded, not refused'
           passes without raising an undisposed TestLoopError."""
        isolated = mock.patch.dict(os.environ, {"PYTHONDONTWRITEBYTECODE": "1"})
        isolated.start()
        self.addCleanup(isolated.stop)
        self.start()

        remote_files = [f"classes/Alpha{i:02d}.cls" for i in range(10)]

        def build(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "classes").mkdir(exist_ok=True)
                for rel in remote_files:
                    (self.repo / rel).write_text(
                        "public class Alpha { public static Boolean ok(Integer x) { return x >= 10 && true; } }\n"
                    )
                (self.repo / "z_local.py").write_text(self.CALC)
                (self.repo / "test_z_local.py").write_text(
                    "import unittest\nimport z_local\n"
                    "class ZLocalTests(unittest.TestCase):\n"
                    "    def test_calc(self):\n"
                    "        self.assertEqual(z_local.add(2, 3), 5)\n"
                    "        self.assertTrue(z_local.is_big(11))\n"
                    "        self.assertFalse(z_local.is_big(10))\n"
                )

        self.drive_to(
            "test",
            step_plan={
                "test_commands": [
                    {"command": "python3 -m unittest -v test_z_local", "suite": "focused", "ids": ["test_calc"]},
                    {"command": "sf apex run test --target-org de --class-names AlphaTest --result-format tap",
                     "suite": "focused", "ids": ["AlphaTest.t1"]},
                    {"command": "python3 -m unittest -v test_z_local", "suite": "regression", "min_tests": 1},
                ],
                "paths": ["a.py", *remote_files, "z_local.py", "test_z_local.py"],
            },
            each=build,
        )
        lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertTrue(lines and lines[0].startswith("mutation: "), lines)
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertEqual(record["product_files"], ["z_local.py"])
        self.assertEqual(sorted(record["remote_files_skipped"]), sorted(remote_files))
        self.assertTrue(record["passed"])
        self.assertGreater(record["killed"], 0)
        self.assertTrue(all(m["file"] == "z_local.py" for m in record["mutants"]))

        # Also verify the zero-kill mixed advisory path (e.g., local test does not assert z_local while stateful/remote
        # command was skipped): recorded, not refused -> passes without undisposed TestLoopError.
        (self.repo / "test_z_local.py").write_text(
            "import unittest\nimport z_local\n"
            "class ZLocalTests(unittest.TestCase):\n"
            "    def test_calc(self):\n"
            "        self.assertIsNotNone(z_local)\n"
        )
        advisory_lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action(), count=False)
        self.assertTrue(advisory_lines and advisory_lines[0].startswith("mutation: 0 of "), advisory_lines)
        adv_record = store.read_record(self.run_dir / test_loop.mutation_check_path(self.action()))
        self.assertTrue(adv_record["passed"])
        self.assertEqual(adv_record["disposition"], "passed")
        self.assertNotIn("undisposed", adv_record)
        self.assertIn("recorded, not refused", adv_record["advisory"])

    def test_the_platform_cards_list_the_dependency_directories(self):
        """Outside review 2026-10-24, fix 3: the directories the base run links in come from the cards (owner rule:
        platform detail lives only in the cards), not from a constant in the engine."""
        self.assertEqual(mutation.dependency_directories(), ["node_modules", ".venv", "venv"])
        with tempfile.TemporaryDirectory() as temp:
            cards = Path(temp)
            (cards / "a.md").write_text("# A\n\n## Dependency directories\n\n- `vendor`\n- `.venv`\n\n## Other\n\n"
                                        "- `not-a-directory`\n")
            (cards / "b.md").write_text("# B\n\n## Dependency directories\n\n- `vendor`\n")
            (cards / "c.md").write_text("# C\n\nNo such section.\n")
            self.assertEqual(mutation.dependency_directories(cards), ["vendor", ".venv"])

    def test_the_base_run_links_a_dependency_directory_only_when_a_card_lists_it(self):
        """A runner installed in an ignored directory starts on the base only when a card lists the directory.
        Unlisted, the focused test cannot import it there and reads as not run; listed, it loads, and the module the
        item adds is missing, which is RED."""
        (self.repo / ".gitignore").write_text("vendor/\n")
        git(self.repo, "add", ".gitignore")
        git(self.repo, "commit", "-qm", "ignore vendor")
        (self.repo / "vendor").mkdir()
        (self.repo / "vendor" / "helper.py").write_text("ONE = 1\n")
        self.calc_item("import sys\nsys.path.insert(0, 'vendor')\nimport helper  # noqa: E402,F401\n" + self.REAL_TEST)
        with mock.patch.object(mutation, "dependency_directories", return_value=[]):
            ok, lines = test_loop.red_check(self.run_dir, self.state(), self.item(), self.action(), None)
        self.assertFalse(ok)
        self.assertIn("did not run test_tc1 on the base", "\n".join(lines))
        with mock.patch.object(mutation, "dependency_directories", return_value=["vendor"]):
            ok, lines = test_loop.red_check(self.run_dir, self.state(), self.item(), self.action(), None)
        self.assertTrue(ok, "\n".join(lines))

    def test_a_not_run_refusal_gives_the_exit_code_and_says_when_nothing_printed(self):
        """Outside review 2026-10-24, fix 4 (reduced): the refusal states the facts the record holds, the exit code and
        an empty output, and no diagnosis.  A live run's only not-run (2026-10-19) asserted ahead of its first print,
        so "it never started" would have been wrong there."""
        self.calc_item(self.REAL_TEST)
        silent = {"command": "python3 -c \"import sys; sys.exit(3)\"", "suite": "focused", "ids": ["test_tc1"]}
        with mock.patch.object(test_loop, "base_commands", return_value=[silent]):
            ok, lines = test_loop.red_check(self.run_dir, self.state(), self.item(), self.action(), None)
        self.assertFalse(ok)
        self.assertIn("-> exited 3 and printed nothing: it did not run test_tc1 on the base", "\n".join(lines))
        loud = test_loop._explain_base({"status": "not-run", "ids_unrun": ["TC-1"], "exit": 1, "stdout": "",
                                        "stderr": "AssertionError\n"})
        self.assertTrue(loud.startswith("exited 1: it did not run TC-1 on the base"), loud)
        self.assertTrue(test_loop._explain_base({"status": "not-run", "ids_unrun": ["TC-1"]}).startswith(
            "did not run TC-1 on the base"))

    def test_the_unread_refusal_points_at_the_platform_card_which_names_the_reporters(self):
        """Outside review 2026-10-24, fix 5: the refusal names no runner; the cards carry each stack's reporter."""
        text = test_loop._explain_base({"status": "unread", "ids_unread": ["TC-1"]})
        self.assertIn("the stack's platform card under references/platforms/ names a readable one", text)
        for runner in ("pytest", "unittest", "jest"):
            self.assertNotIn(runner, text.lower())
        cards = mutation.PLATFORM_CARDS
        self.assertIn("`pytest -v` and `python -m unittest -v`", (cards / "python.md").read_text())
        self.assertIn("Under Jest, add `--verbose`", (cards / "node-express.md").read_text())


    def test_the_unread_refusal_and_step_plan_name_the_tap_shape_the_readers_count(self):
        """hello-c1 (2026-12-08, LR-20261208-536277): a hand-written focused check printed `TC_3 FAIL` (read as unread:
        the item was sent back) and then `TC_3 ... ok` (read per ID, never counted: 4 focused runs with null counts).
        The refusal and step-plan duty 5 print one TAP shape; this proves that shape is what both readers take."""
        text = test_loop._explain_base({"status": "unread", "ids_unread": ["TC-1"]})
        self.assertIn("A hand-written check prints, on every exit, " + prompts.HAND_CHECK_TAP, text)
        self.assertIn(prompts.HAND_CHECK_TAP, prompts.duty("step-plan", delegation=prompts.DELEGATIONS[0]))
        for runner in ("pytest", "unittest", "jest"):
            self.assertNotIn(runner, text.lower())
        shaped = "1..2\nok 1 - TC-1\nnot ok 2 - TC-2 missing output\n"
        self.assertEqual(test_loop.counts.count(shaped, 1), {"ran": 2, "failed": 1, "runners": ["tap"]})
        self.assertEqual(test_loop.counts.outcomes(shaped, ["TC-1", "TC-2"]), {"TC-1": "passed", "TC-2": "failed"})
        # The shapes the guidance names as not counted: neither is counted, and `<ID> FAIL` is not even read per ID.
        self.assertIsNone(test_loop.counts.count("TC-1 FAIL\n", 1))
        self.assertEqual(test_loop.counts.outcomes("TC-1 FAIL\n", ["TC-1"]), {"TC-1": "shown"})
        self.assertIsNone(test_loop.counts.count("TC-1 ok\n", 0))
    def test_a_focused_and_a_regression_row_fold_only_with_one_target_and_keep_it(self):
        """Sol pass 2, finding 1: folding dropped target, so a remote command lost its remote rule."""
        rows = test_loop.normalise_commands([
            {"command": "./run-tests.sh", "suite": "focused", "ids": ["TC-1"], "target": "shared"},
            {"command": "./run-tests.sh", "suite": "regression", "ids": ["TC-1"], "target": "shared"}])
        self.assertEqual([(row["suite"], row.get("target")) for row in rows], [("focused", "shared")])
        apart = test_loop.normalise_commands([
            {"command": "./run-tests.sh", "suite": "focused", "ids": ["TC-1"], "target": "shared"},
            {"command": "./run-tests.sh", "suite": "regression", "ids": ["TC-1"]}])
        self.assertEqual(len(apart), 2)

    def test_minimum_marks_a_regression_command_and_survives_a_fold(self):
        """Design T §9.1 2d: a regression command marked ``minimum`` runs at every step (``iteration.active_commands``);
        the mark is true, on a regression command or on a focused row that is also the regression command, and a fold
        keeps it, so the one row still runs at every step."""
        smoke = {"command": "make smoke", "suite": "regression", "minimum": True}
        self.assertEqual(test_loop.normalise_commands([smoke]), [smoke])
        for bad in ({"command": "make smoke", "suite": "focused", "ids": ["TC-1"], "minimum": True},
                    {"command": "make lint", "suite": "check", "minimum": True},
                    {"command": "make smoke", "suite": "regression", "minimum": False},
                    {"command": "make smoke", "suite": "regression", "minimum": "yes"}):
            with self.subTest(row=bad), self.assertRaisesRegex(
                    test_loop.TestLoopError, "minimum is true, on a regression command"):
                test_loop.normalise_commands([bad])
        folded = test_loop.normalise_commands([{"command": "npm test", "suite": "focused", "ids": ["TC-1"]},
                                               {"command": "npm test", "suite": "regression", "minimum": True}])
        self.assertEqual(folded, [{"command": "npm test", "suite": "focused", "ids": ["TC-1"], "regression": True,
                                   "minimum": True}])
        self.assertEqual(test_loop.normalise_commands(folded), folded, "the folded row is canonical")
        self.assertEqual(test_loop.normalise_commands([{"command": "npm test", "suite": "regression"}, dict(smoke,
                                                       command="npm test")]),
                         [{"command": "npm test", "suite": "regression", "minimum": True}])
        self.assertIn("(minimum regression: every step)", test_loop._listing(smoke))

    def test_each_executed_criterion_a_focused_command_names_needs_an_id_of_its_own(self):
        """Step-plan review (2026-11-01): test-spec writes one case per focused ID and a case names one criterion, so a
        focused command naming more executed criteria than IDs leaves one with no case; 9 of the 24 saved plans that had
        one came back from test-spec.  The check matches criteria to the IDs of the focused rows that name them."""
        def criteria(*names, confirm="executed"):
            return [{"id": name, "text": name + " holds", "confirm": confirm} for name in names]
        focused = {"command": "node --test test/import.test.js", "suite": "focused"}
        cases = [
            ("one ID per criterion", [dict(focused, ids=["TC-1", "TC-2"], criteria=["C1", "C2"])], criteria("C1", "C2"),
             []),
            ("one ID for two criteria (ticket-import, 2026-10-31)",
             [dict(focused, ids=["TC_1"], criteria=["C1", "C2"])], criteria("C1", "C2"), ["C2"]),
            ("no IDs at all", [dict(focused, criteria=["C1", "C2"])], criteria("C1", "C2"), ["C1", "C2"]),
            ("five criteria, four IDs", [dict(focused, ids=["TC_1", "TC_2", "TC_3", "TC_4"],
                                             criteria=["C1", "C2", "C3", "C4", "C5"])],
             criteria("C1", "C2", "C3", "C4", "C5"), ["C5"]),
            ("a spare ID of another row serves", [dict(focused, ids=["TC-1"], criteria=["C1", "C2"]),
                                                   dict(focused, command="npm run e2e", ids=["TC-2"], criteria=["C2"])],
             criteria("C1", "C2"), []),
            ("an ID serves only a row that names the criterion",
             [dict(focused, ids=["TC-1"], criteria=["C1", "C2"]), dict(focused, command="npm run e2e", ids=["TC-2"],
                                                                       criteria=["C3"])],
             criteria("C1", "C2", "C3"), ["C2"]),
            ("searched and inspected criteria take no case", [dict(focused, ids=["TC-1"], criteria=["C1", "C2"])],
             criteria("C1") + criteria("C2", confirm="searched"), []),
            ("a regression or check row needs no ID", [{"command": "npm test", "suite": "regression", "criteria": ["C1"]},
                                                       {"command": "npm run lint", "suite": "check", "criteria": ["C1"]}],
             criteria("C1"), []),
            ("an ID listed twice counts once", [dict(focused, ids=["TC-1"], criteria=["C1"]),
                                                dict(focused, command="npm run e2e", ids=["TC-1"], criteria=["C2"])],
             criteria("C1", "C2"), ["C2"]),
        ]
        for label, commands, rows, missing in cases:
            with self.subTest(label):
                self.assertEqual(test_loop.criteria_without_ids(commands, rows), missing)
        self.assertEqual(test_loop.criteria_without_ids([{"suite": "focused", "ids": "TC-1", "criteria": None}, "x"],
                                                        [None, {"id": "C1"}]), [], "malformed rows are the shape gate's")

    def test_a_command_on_a_target_that_keeps_state_is_left_out_of_the_base_and_the_mutant_runs(self):
        """Run-5 batch F3: on any platform, a command naming a test-strategy target that keeps state is remote, so the
        base run does not read the target's already-changed state as the item's base."""
        org = {"the shared org": "a destructive deploy first"}
        row = {"command": "./run-tests.sh", "suite": "focused", "target": "the shared org"}
        base = test_loop._remote_base(row, org)
        self.assertEqual(base["status"], "remote")
        self.assertIn("runs on the shared org, which keeps state between runs", base["reason"])
        self.assertIn("base state: a destructive deploy first", base["reason"])
        self.assertIsNone(test_loop._remote_base(dict(row, target="the checkout"), org))
        self.assertIsNone(test_loop._remote_base({"command": "./run-tests.sh", "suite": "focused"}, org))
        local, remote = mutation.split_remote([row, {"command": "python3 -m pytest -v"}], org)
        self.assertEqual(([entry["command"] for entry in local], remote), (["python3 -m pytest -v"], ["./run-tests.sh"]))
        state = {"history": [{"action": "ts1", "stage": "test-strategy", "workitem": None, "outcome": "done"}],
                 "accepted": {"ts1": {"targets": [
                     {"target": "the shared org", "keeps_state": "yes", "base_state_route": "a destructive deploy first"},
                     {"target": "the checkout", "keeps_state": "no", "base_state_route": "n/a"}]}}}
        self.assertEqual(test_loop.stateful_targets(state), org)

    def test_a_mixed_item_whose_remote_commands_were_left_out_records_survivors_without_refusing(self):
        """Sol pass 2, finding 2 / a11571fccf22fe921624878144b54bff31989632: the mutants may sit in code only the left-out
        remote tests reach, so ``zero_kill_remote_exempt`` aligns ``undisposed`` gating to pass as ``'recorded, not
        refused'`` without raising ``TestLoopError``."""
        self.calc_item(self.EMPTY_TEST)  # kills nothing
        split = mock.patch.object(mutation, "split_remote",
                                  side_effect=lambda commands, stateful=(): (list(commands), ["sf apex run test -n A"]))
        with split:
            lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertTrue(lines)
        self.assertTrue(record["passed"])
        self.assertEqual(record["disposition"], "passed")
        self.assertEqual(record["killed"], 0)
        self.assertGreater(record["survived"], 0)
        self.assertNotIn("undisposed", record)
        self.assertIn("recorded, not refused", record["advisory"])

    PARTIAL_TEST = ("import unittest\n\nimport calc\n\n\nclass CalcTests(unittest.TestCase):\n"
                    "    def test_tc1(self):\n        self.assertEqual(calc.add(2, 3), 5)\n"
                    "        self.assertTrue(calc.is_big(20))\n")  # far above 10: the 10 -> 11 mutant survives

    def test_each_surviving_mutant_needs_a_disposition_and_a_resubmission_with_them_reuses_the_run(self):
        """Advisors panel 2026-10-25, P5: a partial survival passed silently (the gate refused only when none was killed),
        and run 3's survivor at the engine's bounds check (src >= 0 -> >= 1) was never looked at. Each survivor now gets
        a test that kills it or a disposition with evidence; resubmitting only dispositions runs no mutant again."""
        self.calc_item(self.PARTIAL_TEST)  # kills a + b -> a - b; no boundary assertion on is_big
        action = self.action()
        self.assert_refused(self.loop_done(), r"(?s)survived the focused tests, with no disposition:.*calc\.py:6:")
        first = store.read_record(self.run_dir / test_loop.mutation_path(action, 1))
        self.assertGreater(first["killed"], 0)
        self.assertFalse(first["passed"])
        survivors = first["undisposed"]
        self.assertTrue(survivors and all(ident.startswith("calc.py:6:") for ident in survivors), survivors)
        done = dict(self.loop_done(), mutant_dispositions=[
            {"mutant": ident, "disposition": "equivalent", "evidence": "R-2 states is_big only for n far above 10"}
            for ident in survivors])
        self.complete(done)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")
        second = store.read_record(self.run_dir / test_loop.mutation_path(action, 2))
        self.assertTrue(second["passed"])
        self.assertEqual(second["reused"]["path"], test_loop.mutation_path(action, 1))
        self.assertEqual(second["mutants"], first["mutants"])

    def test_external_undisposed_survivor_guidance_requires_fresh_checks(self):
        self.calc_item(self.PARTIAL_TEST)
        state = self.state()
        _plan, plan = test_loop._step_plan(state, self.item())
        plan["test_commands"][0]["host_dependent"] = True
        nav.save(self.run_dir, state)
        with self.assertRaises(test_loop.TestLoopError) as caught:
            mutation.mutation_check(self.run_dir, state, self.item(), self.action())
        message = str(caught.exception)
        self.assertIn("survived the focused tests, with no disposition", message)
        self.assertIn("eligible checkout-only runs are reused", message)
        self.assertIn("external checks rerun under the shared reuse eligibility rule", message)
        self.assertNotIn("this run is reused", message)
        record = store.read_record(self.run_dir / test_loop.mutation_path(self.action(), 1))
        self.assertGreater(record["killed"], 0)
        self.assertTrue(record["undisposed"])

    def test_a_malformed_disposition_is_refused_with_its_shape(self):
        for bad, message in (("all of them", "is a list of"),
                             ([{"mutant": "calc.py:6:13", "disposition": "fine", "evidence": "x"}], "is one of equivalent"),
                             ([{"mutant": "calc.py:6:13", "disposition": "equivalent", "evidence": "<why>"}],
                              "needs a real value")):
            with self.subTest(bad=bad), self.assertRaisesRegex(nav.NavigatorError, message):
                nav._canonical_result(dict(DONE, mutant_dispositions=bad), stage="test")

    def test_the_checkout_is_byte_identical_after_the_check(self):
        self.calc_item(self.REAL_TEST)
        before = self.tree_bytes()
        lines = test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertRegex(lines[0], r"^mutation: [1-9]\d* of \d+ mutants")
        self.assertEqual(self.tree_bytes(), before)
        with self.assertRaises(test_loop.TestLoopError):
            (self.repo / "test_calc.py").write_text(self.EMPTY_TEST)
            before = self.tree_bytes()
            test_loop.mutation_check(self.run_dir, self.state(), self.item(), self.action())
        self.assertEqual(self.tree_bytes(), before)

    def test_check_runs_the_mutation_check_without_counting(self):
        self.calc_item(self.EMPTY_TEST)
        action = self.action()
        done = self.loop_done()
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        path.write_text(store.dumps(inner.fill(self.state(), "test", done, self.run_dir), "result"))
        with self.assertRaisesRegex(nav.NavigatorError, r"(?s)mutation check: test is not done.*This check does not "
                                                        r"count toward the refused runs"):
            nav.dispatch(CORE, self.run_dir, self.state(), types.SimpleNamespace(
                command="check", action=action, result=str(path)))
        self.assertTrue((self.run_dir / test_loop.mutation_check_path(action)).is_file())
        self.assertFalse((self.run_dir / test_loop.mutation_path(action, 1)).exists())
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)

    def test_the_mutants_skip_comments_and_strings_and_spread_across_files(self):
        rows = mutation.candidates('x = "a == b"  # n > 1 is true\ny = 1 + 2 // 3 < 4\n', [1, 2])
        self.assertEqual([(row["line"], row["original"]) for row in rows], [(2, "1"), (2, " + "), (2, "2")])
        self.assertEqual(mutation.candidates('s = """\nn == 1\n"""\nm = true\n', [2, 4])[0]["replacement"], "false")
        picked = mutation.sample({"a.js": [{"line": i} for i in range(1, 21)], "b.py": [{"line": 1}]}, 8)
        self.assertEqual(len(picked), 8)
        self.assertEqual({row["file"] for row in picked}, {"a.js", "b.py"})
        self.assertEqual(picked, mutation.sample({"a.js": [{"line": i} for i in range(1, 21)], "b.py": [{"line": 1}]},
                                                 8))

    # -- the loop contract travels with the callback (packet review 2026-10-10, rows 3, 8 and 13) -------------------
    #
    # The loop stages were refused 3 times for a terminal packet path missing from evidence_refs (stated only at "Do step 3"),
    # and 3 more times for a loop that had not run, was still active or was not complete (the exit condition was
    # paraphrased as "until every command passes").  Each test renders the real head the CLI prints and submits what it
    # printed.

    def head(self) -> str:
        state = self.state()
        return nav.packet_head(CORE, self.run_dir, state, nav.packet_path(self.run_dir, state))

    @staticmethod
    def template_of(text: str) -> dict:
        return store.loads(text.split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])

    def assert_loop_contract_in_head(self, head: str, stage: str, receipt: Path) -> None:
        self.assertEqual(self.template_of(head)["evidence_refs"], [str(receipt)])  # prefilled: nothing to look up
        self.assertIn("receipt (in evidence_refs)",
                      next(row for row in head.splitlines() if row.startswith("Checked by: ")))
        lines = head.splitlines()
        self.assertIn(loops.INVOKE_LINE, lines)
        self.assertNotIn(loops.RECEIPT_REF_LINE, lines)  # the prefilled template and the Checked-by line carry it
        if stage in loops.ARGUMENT_STAGES:
            for condition in loops.exit_condition(stage).splitlines():  # the contract's words, not a paraphrase
                self.assertIn(condition, lines)
            self.assertIn(loops.REPEAT[stage], lines)
            self.assertIn("Receipt: " + str(receipt), lines)
        else:
            # Decision 20 (owner 2026-10-18): outside ARGUMENT_STAGES the head prints no argument; the exit and
            # repeat conditions live in the Contract file the loop's own packets state from, and the one combined
            # pointer line names the Contract and Receipt files instead of a bare "Receipt: " line.
            contract_file = self.run_dir / loops.contract_path(self.action())
            self.assertIn("Contract: " + str(contract_file) + " · Receipt: " + str(receipt), lines)
            contract = json.loads(contract_file.read_text())
            for condition in loops.exit_condition(stage).splitlines():
                self.assertIn(condition, contract["exit_condition"].splitlines())
            self.assertEqual(contract["repeat_condition"], loops.REPEAT[stage])

    def test_a_loop_head_prefills_the_receipt_prints_the_exit_and_accepts_its_template(self):
        self.start()
        for stage in ("test", "document"):
            with self.subTest(stage=stage):
                self.drive_to(stage)
                head = self.head()
                self.assert_loop_contract_in_head(head, stage, self.terminal())
                full = self.packet()
                self.assertEqual(full.count("\n" + self.START), 1)  # in the head, not repeated at the tail
                self.assertLess(full.index("\n" + self.START), full.index("Current stage guidance:"))
                # the Until Loop block follows the goal and precedes the progress block (the print order of the efficiency
                # plan, 6.1: the start command is in the first part of any print, whatever a cut keeps)
                self.assertGreater(full.index("\n" + self.START), full.index("\nChecked by: "))
                shown = status_hook.packet_progress(head)
                self.assertLess(full.index("\n" + self.START), full.index(shown))
                # a status hook reads only the first WINDOW bytes (16,000; 8000 before 2026-10-10)
                self.assertLess(head.index(shown) + len(shown), status_hook.WINDOW)
                (self.repo / "fixed.txt").write_text("fixed\n")
                (self.repo / "retained.txt").write_text("retained\n")
                self.run_loop([TRIVIAL])
                # The printed template, headline and summary written and the evidence_refs left as printed.
                # Re-cut: the template carries an example open item; "fill the template" means replacing it ([] = none).
                filled = dict(self.template_of(head), headline="The loop ran clean.", summary="Every command passed.")
                if "assumptions" in filled:
                    filled["assumptions"] = []
                if "knowledge" in filled:   # document's record of the living files (design T §9.1 2b-3)
                    filled["knowledge"] = dict(inner.KNOWLEDGE_NONE)
                self.complete(filled)
                self.assertNotEqual(nav.current_stage(self.settle()), stage)

    def test_a_blocked_result_before_the_loop_ran_may_keep_the_prefilled_receipt_and_done_may_not(self):
        """The template prefills evidence_refs with the loop receipt and the head says keep it; blocked before the
        loop ran must not be refused for citing that unwritten file.  Through the real complete gate, at the test stage
        and at document."""
        for stage in ("test", "document"):
            with self.subTest(stage=stage):
                self.restart()
                self.drive_to(stage)
                head = self.head()
                template = self.template_of(head)
                receipt = Path(template["evidence_refs"][0])
                self.assertTrue(receipt.name.endswith("-terminal.json"))
                self.assertFalse(receipt.exists())
                filled = dict(template, headline="The loop cannot start here.",
                              summary="The runner the loop needs is not installed in this environment.")
                # done without the receipt is still refused, by the loop's own check.
                self.assert_refused(filled, "terminal|receipt|loop")
                self.complete(dict({k: v for k, v in filled.items() if k not in ("assumptions", "knowledge")},  # done-only
                                   outcome="blocked", awaiting=PRESENT_WAIT))
                self.assertEqual(self.state()["status"], "blocked")
                self.assertEqual(nav.current_stage(self.state()), stage)
                # the template carries the receipt (kept when you report done) and the Checked-by line names the gate
                self.assertIn("receipt (in evidence_refs)", head)

    def test_a_loop_stage_without_a_resolvable_runtime_accepts_its_template_as_blocked(self):
        """No runtime, no loop: the packet names blocked, and the printed template submitted as blocked (its
        prefilled receipt kept, though no loop can write it) is accepted through the real gate."""
        self.start()
        self.drive_to("test")
        state = self.state()
        state["improve_skill"] = str(self.repo / "missing" / "SKILL.md")
        nav.save(self.run_dir, state)
        head = self.head()
        self.assertIn("Report outcome blocked with this reason.", head)
        template = self.template_of(head)
        self.assert_refused(dict(template, headline="x", summary="y"), "loop has not run|terminal")
        self.complete(dict(template, outcome="blocked", awaiting=SERVICE_WAIT, headline="No Until Loop runtime.",
                           summary="The bound Improve card cannot be resolved, so no loop can run."))
        self.assertEqual(self.state()["status"], "blocked")

    def test_every_head_keeps_its_progress_block_inside_the_hook_window(self):
        """A status hook reads only the first WINDOW bytes of a head.  The loop lines (conditions, Start, receipt and
        a command list that grows with the commands and the run-dir path) printed before the narrative once pushed the
        milestone's narrative END to byte 8430 while the head told the model the hook already showed it.  Walked with a
        long run directory and six commands, under the CLI entry point that hands the narrative to it."""
        import shiploop_status_hook as hook
        long_run = self.run_dir / ("long-run-directory-" * 6) / "run"
        long_run.mkdir(parents=True)
        self.run_dir = long_run
        commands = [{"command": "sh check.sh fixed.txt --case " + "x" * 40 + str(index), "suite": "focused"}
                    for index in range(5)] + [COMMANDS[1]]
        seen: dict[str, str] = {}

        def check(state: dict) -> None:
            if state.get("active_improve") is not None:
                return
            stage = nav.current_stage(state)
            head = nav.packet_head(CORE, self.run_dir, state, nav.packet_path(self.run_dir, state))
            with self.subTest(stage=stage):
                shown = hook.packet_progress(head)  # the narrative at a milestone, else the status line
                self.assertIsNotNone(shown)
                self.assertLess(head.index(shown) + len(shown), hook.WINDOW)
                if nav.narrative.BEGIN in head:
                    seen[stage] = head
                    self.assertLess(head.index(nav.narrative.END), hook.WINDOW)
                    self.assertIsNotNone(hook.narrative_text(head))

        with mock.patch.dict(os.environ, {"CLAUDE_CODE_ENTRYPOINT": "cli"}):
            self.start()
            self.drive_to("handoff", step_plan={"test_commands": commands, "paths": ["a.py"]}, each=check)
        loop_heads = [stage for stage in seen if stage in loops.STAGES]
        self.assertTrue(loop_heads, "no inner loop stage carried a milestone narrative")
        for stage in loop_heads:
            self.assertIn("\n" + self.START, seen[stage])

    def test_the_test_stage_done_when_claims_only_what_the_loop_and_the_runs_check(self):
        done = " ".join(stage_spec.stage("test").done_when)
        self.assertNotIn("nothing that passed at baseline fails now", done)
        self.assertIn("every recorded command", done)
        # Design T section 8: RED applies to the cases new at this step, on the step's base (its iteration's start).
        self.assertIn("no test ID new at this step passes on the step's base checkout, unless red_na names it", done)
        self.assertIn("every case quoted for this step is a test the focused command runs", done)

    # -- the test stage prints what the gate judges -------------------------------------------------------------------

    def test_the_test_packet_lists_the_commands_ids_rules_and_the_red_check_command(self):
        self.start()
        self.drive_to("test", step_plan=self.id_item(ids=["TC-1", "TC-2"], min_tests=2))
        packet = self.packet()
        flat = " ".join(packet.split())
        self.assertIn("1. [focused] sh idcheck.sh fixed.txt (must run: TC-1, TC-2) (at least 2 tests)", packet)
        self.assertIn("2. [regression] test -f retained.txt", packet)
        self.assertIn(" ".join(prompts.ID_WORD_RULE.split()), flat)
        for rule in (test_loop.COUNT_RULE, test_loop.FLOOR_RULE, test_loop.BASE_RULE):
            self.assertIn(" ".join(rule.split()), flat)
        # The loop's work says to run "the red-check command printed in the packet": the packet must print it.
        self.assertIn("run every recorded command, the red-check command", flat)
        red_check = next((line for line in packet.splitlines() if line.lstrip().startswith("red-check: ")), None)
        self.assertIsNotNone(red_check, "the test packet prints no red-check command")
        self.assertIn("--action=" + self.action(), red_check)

    def test_the_red_na_and_retired_tests_shapes_print_once_in_the_test_packet_and_the_rules_point_at_them(self):
        """The shapes of `red_na` and `retired_tests` live in the test duty's item 6 (efficiency plan U13, TD-7): the base
        and floor rules say "(shape: duty 6)" and the template has no "Optional at test" line that prints them again."""
        for route in ("inline", "ask-agent"):
            with self.subTest(route=route):
                header = next(line for line in prompts.prompt("test", delegation=route).splitlines() if line.startswith("6. "))
                self.assertTrue(header.startswith("6. **Result fields.** `red_na`:"), header)
                self.assertIn("`retired_tests`:", " ".join(prompts.duty("test", delegation=route).split()))
        for rule in (test_loop.BASE_RULE, test_loop.FLOOR_RULE):
            self.assertIn("(shape: duty 6)", rule)
            self.assertNotIn('{"id"', rule)
        self.start()
        self.drive_to("test", step_plan=self.id_item())
        packet = self.packet()
        self.assertNotIn("Optional at test:", packet)
        self.assertEqual(packet.count('`[{"id", "reason"}]`'), 1)             # red_na's shape, in duty 6
        self.assertEqual(packet.count('[{"id", "reason": "<the R-<n> or AD-<n> that retires'), 1)    # retired_tests', in duty 6
        self.assertEqual(sum(1 for line in packet.splitlines() if '"reason"' in line and "red_na" in line), 1)
        self.assertEqual(packet.count("(shape: duty 6)"), 2)

    def test_the_red_check_command_runs_the_base_check_without_counting(self):
        """`shiploop red-check` (the loop's own view of the base rule) through the real CLI."""
        self.start()
        self.drive_to("test", step_plan=self.id_item())
        action = self.action()
        cli = [sys.executable, str(PACKAGE / "scripts" / "shiploop"), "red-check", "--run-dir=" + str(self.run_dir),
               "--action=" + action]
        run = subprocess.run(cli, capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("not counted toward the refused runs", run.stdout)
        self.assertTrue((self.run_dir / test_loop.red_check_path(action)).is_file())
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)
        wrong = subprocess.run(cli[:-1] + ["--action=nav-" + "0" * 32], capture_output=True, text=True, timeout=60)
        self.assertEqual(wrong.returncode, 3)
        self.assertIn("red-check runs only for the current test action", wrong.stderr)

    @unittest.skipUnless(os.name == "posix" and hasattr(signal, "pthread_sigmask"),
                         "requires POSIX run symlinks and SIGINT mask control")
    def test_interrupted_red_check_recovers_to_the_original_run_through_an_alias(self):
        self.start()
        marker = b"red-check fixture output\n"
        fixture = self.run_dir.parent / "red-check-interrupt.py"
        fixture.write_text(
            "import os, signal\n"
            "runner = int(os.environ['SHIPLOOP_FIXTURE_RUNNER'])\n"
            "if runner != os.getppid(): raise SystemExit('not the fixture runner')\n"
            # A full pipe makes the runner read a prefix before the child sends SIGINT.
            f"with os.fdopen(1, 'wb') as out: out.write({marker!r} * 65536)\n"
            "os.kill(runner, signal.SIGINT)\n"
        )
        workload = shlex.join([sys.executable, "-B", str(fixture)])
        command = 'if test -n "${SHIPLOOP_FIXTURE_RUNNER-}"; then exec ' + workload + '; fi; sh idcheck.sh fixed.txt'
        self.drive_to("test", step_plan=self.id_item(command=command))
        alias = self.run_dir.parent / "run-alias"
        alias.symlink_to(self.run_dir, target_is_directory=True)
        action = self.action()
        cli = [sys.executable, "-B", str(PACKAGE / "scripts" / "shiploop"), "red-check",
               "--run-dir", str(alias), "--action", action]
        # Restore SIGINT for CLI launches from shells that ignore or block it.
        bootstrap = (
            "import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); "
            "signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT}); "
            "os.environ['SHIPLOOP_FIXTURE_RUNNER'] = str(os.getpid()); "
            "os.execv(sys.argv[1], sys.argv[1:])"
        )
        run = subprocess.run([sys.executable, "-B", "-c", bootstrap, *cli], capture_output=True)
        self.assertEqual(run.returncode, -signal.SIGINT, run.stdout + run.stderr)
        self.assertIn(b"KeyboardInterrupt", run.stderr)
        self.assertNotIn(marker, run.stdout + run.stderr)
        self.assertFalse((self.run_dir / test_loop.red_check_path(action)).exists())
        attempts = list((self.run_dir / "command-recovery").glob("*/metadata.json"))
        self.assertEqual(len(attempts), 1, "no complete recovery in the canonical run")
        metadata = json.loads(attempts[0].read_bytes())
        self.assertEqual((metadata["action"], metadata["operation"]), (action, "base"))
        prefix = attempts[0].with_name("stdout").read_bytes()
        self.assertTrue(prefix and (marker * 65536).startswith(prefix))

    def test_an_inner_stage_never_offers_add_work_and_an_outer_one_still_does(self):
        for name in stage_spec.INNER:
            with self.subTest(stage=name):
                row = stage_spec.stage(name)
                self.assertNotIn("add-work", row.outcomes)
        # The retired names are in no stage's outcomes: the four outcomes are done, blocked, send-back and add-work.
        for name, row in stage_spec.STAGE_SPEC.items():
            with self.subTest(retired_in=name):
                for retired in ("revise", "replan", "repeat"):
                    self.assertNotIn(retired, row.outcomes)
        for name in ("system-test-author", "system-test"):
            with self.subTest(stage=name):
                self.assertIn("add-work", stage_spec.stage(name).outcomes)
                self.assertIn("add-work", stage_spec.stage(name).test)

    def test_the_test_template_holds_neither_key_duty_6_offers_both_and_the_fill_rule_says_each_key_once(self):
        """The shapes are offered once, by the duty (efficiency plan U13, TD-7); the template's notes no longer repeat them."""
        self.start()
        self.drive_to("test")
        head = self.head()
        template = self.template_of(head)
        self.assertNotIn("red_na", template)  # a placeholder there would flip the stage's judgement
        self.assertNotIn("retired_tests", template)
        tail = head.split("\nAllowed outcomes:", 1)[1]
        self.assertNotIn("red_na", tail)
        self.assertNotIn("retired_tests", tail)
        flat = " ".join(head.split())
        self.assertIn('6. **Result fields.** `red_na`: each new test passing on the item base without this change, '
                      '`[{"id", "reason"}]`. `retired_tests`: each test this item deliberately retires, '
                      '`[{"id", "reason": "<the R-<n> or AD-<n> that retires it>"}]`', flat)
        self.assertIn("each key once", tail)
        self.assertIn("every placeholder", tail)

    def test_a_mismatched_expectation_issues_validate_existing_with_its_check_results(self):
        """validate-existing replaced baseline: ShipLoop runs every expectation's check on the unchanged checkout and
        issues the stage only when one does not match; the packet shows each result, and done is rechecked."""
        self.start()
        plan = {**self.NO_TESTS, "paths": ["a.py"], "test_commands": [], "test_commands_na": "Synthetic fixture.",
                "expectations": [{"id": "E1", "state": "works", "statement": "a.py defines y", "steps": ["S1"],
                                  "paths": ["a.py"], "check": "grep -q '^y = ' a.py"}]}
        self.drive_to("validate-existing", step_plan=plan)
        packet = self.packet()
        self.assertIn("E1", packet)
        self.assertIn("grep -q '^y = ' a.py", packet)
        record = store.read_record(self.run_dir / "expectations" / (self.action() + ".md"))
        self.assertEqual([(row["id"], row["matches"]) for row in record["results"]], [("E1", False)])
        self.assert_refused(DONE, "E1", loop=True)
        self.run_loop([dict(MATERIAL, continuation_assessment="blocked")])  # the loop stops: the plan is wrong
        self.complete(dict(DONE, outcome="send-back", evidence_refs=[str(self.terminal())], summary="a.py never defined y; the plan assumed it.",
                           failed_expectations=[{"id": "E1", "actual": "no y in a.py", "route": "steps"}]))
        self.assertEqual(nav.current_stage(self.settle()), "step-plan")


    # -- the gates' outcomes are printed (TD-3) and the refused-run tally shows no cap (TD-10) -------------------------

    def complete_output(self, result: dict, *, check: bool = False) -> str:
        """The stdout of the real ``complete`` (or ``check``) for the current action."""
        state = self.state()
        action = nav.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        path.write_text(store.dumps(inner.fill(state, "test", result, self.run_dir), "result"))
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            nav.dispatch(CORE, self.run_dir, state, types.SimpleNamespace(
                command="check" if check else "complete", action=action, result=str(path)))
        return buffer.getvalue()

    def status_display_reads(self, output: str) -> bool:
        """Whether the status display (a host hook) finds its progress in this print of the callback command."""
        action = self.action()
        command = " ".join(["python3", str(PACKAGE / "scripts" / "shiploop"), "complete", "--run-dir=" + str(self.run_dir),
                            "--action=" + action, "--result=" + str(self.run_dir / "inbox" / (action + ".md"))])
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "tool_response": {"stdout": output}}
        return status_hook.progress(payload) is not None

    def gate_lines_of(self, output: str) -> list[str]:
        return [line for line in output.splitlines() if line.startswith("Gates: ")]

    def test_a_gate_that_did_nothing_says_skipped_in_its_record_and_in_the_complete_output(self):
        """TD-3: with no focused or regression command the base run and the mutation check do nothing.  Their records
        said `disposition: passed` (the same word a proof files); they now say `skipped`, keep `passed` true, and
        `complete` prints a Gates line for each after the next packet."""
        self.start()
        self.drive_to("test", step_plan={"test_commands": [], "test_commands_na": "Docs-only item.", "paths": ["a.py"]})
        action = self.action()
        (self.repo / "retained.txt").write_text("retained\n")
        output = self.complete_output(self.loop_done())
        base = store.read_record(self.run_dir / test_loop.base_path(action, 1))
        mutation_record = store.read_record(self.run_dir / test_loop.mutation_path(action, 1))
        for record in (base, mutation_record):
            self.assertEqual(record["disposition"], "skipped")
            self.assertIs(record["passed"], True)
            self.assertTrue(record["skipped"])
        self.assertEqual(self.gate_lines_of(output),
                         ["Gates: base: skipped (no focused or regression command)",
                          "Gates: mutation: skipped (no focused command)"])
        # After the packet, never before it: the status display reads a print that starts at the packet's header.
        self.assertLess(output.index("ShipLoop navigator | "), output.index("Gates: "))
        self.assertTrue(output.rstrip().splitlines()[-1].startswith("Gates: mutation: skipped"))
        self.assertTrue(self.status_display_reads(output), "a Gates line before the header would hide the status display")
        # Every reader of passed/disposition behaves as before: the skipped record is not a refused run.
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)
        self.assertFalse(test_loop.latest_attempt_could_not_run(self.run_dir, action))
        self.assertIsNotNone(test_loop._latest_base(self.run_dir, action, passed=True))

    def test_a_run_whose_item_base_was_never_recorded_skips_two_gates_and_the_candidate_run_still_judges(self):
        """The seeded slices of 1.3.0 ran this way (no item base, so no base run and no mutants) and every record said
        passed.  The candidate run is the one gate left, and the output says so."""
        self.calc_item(self.REAL_TEST)
        action = self.action()
        base_file = self.run_dir / "lint" / "items" / (self.item() + ".md")
        self.assertTrue(base_file.is_file())
        base_file.unlink()
        output = self.complete_output(self.loop_done())
        reason = "no item base was recorded (not a Git checkout, or the base was not captured)"
        lines = self.gate_lines_of(output)
        self.assertEqual(lines[0], "Gates: base: skipped (" + reason + ")")
        self.assertRegex(lines[1], r"^Gates: candidate: \[focused\] python3 -m unittest -v test_calc -> passed")
        self.assertEqual(lines[-1], "Gates: mutation: skipped (" + reason + ")")
        for path in (test_loop.base_path(action, 1), test_loop.mutation_path(action, 1)):
            record = store.read_record(self.run_dir / path)
            self.assertEqual((record["disposition"], record["passed"], record["skipped"]), ("skipped", True, reason))
        self.assertEqual(store.read_record(self.run_dir / test_loop.verify_path(action, 1))["disposition"], "passed")

    def test_a_proof_prints_one_gates_line_per_run_and_the_record_stays_passed(self):
        self.calc_item(self.REAL_TEST)
        action = self.action()
        with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner:
            output = self.complete_output(self.loop_done())
        operations = set()
        for call in runner.call_args_list:
            recovery = call.kwargs["recovery"]
            operations.add(recovery.operation)
            self.assertEqual((recovery.run_dir, recovery.action), (self.run_dir, action))
            self.assertEqual(Path(call.args[1]) == self.repo, recovery.operation == "verify")
        self.assertEqual(operations, {"base", "verify", "mutation"})
        self.assertFalse((self.run_dir / "command-recovery").exists())
        lines = self.gate_lines_of(output)
        self.assertRegex(lines[0], r"^Gates: base: \[focused\] python3 -m unittest -v test_calc -> red \(\d+ ran\)$")
        self.assertEqual(lines[1], "Gates: base: [regression] test -f retained.txt -> counted")
        self.assertRegex(lines[2], r"^Gates: candidate: \[focused\] python3 -m unittest -v test_calc -> passed \(\d+ ran")
        self.assertEqual(lines[3], "Gates: candidate: [regression] test -f retained.txt -> passed-uncounted")
        self.assertRegex(lines[4], r"^Gates: mutation: [1-9]\d* of \d+ mutants of the changed product lines killed")
        self.assertEqual(len(lines), 5)
        self.assertTrue(self.status_display_reads(output))
        for record in (store.read_record(self.run_dir / test_loop.base_path(action, 1)),
                       store.read_record(self.run_dir / test_loop.mutation_path(action, 1))):
            self.assertEqual(record["disposition"], "passed")
            self.assertNotIn("skipped", record)

    def test_check_prints_the_gates_after_its_sentence_and_nothing_is_counted(self):
        self.calc_item(self.REAL_TEST)
        action = self.action()
        output = self.complete_output(self.loop_done(), check=True)
        lines = output.rstrip().splitlines()
        self.assertTrue(lines[0].startswith("ShipLoop check: the check says yes for test: every script gate accepts"))
        self.assertIn("the Until Loop receipt is checked by the callback, once the loop says complete or stopped",
                      lines[0])
        self.assertEqual([line.split(" ")[1] for line in lines[1:]], ["base:", "base:", "candidate:", "candidate:", "mutation:"])
        self.assertTrue(all(line.startswith("Gates: ") for line in lines[1:]))
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)
        self.assertFalse((self.run_dir / test_loop.base_path(action, 1)).exists())

    # -- one run per command (U9, packet review 2026-10-17 D-1, DX-2, D-11b; owner decision D5) ------------------------

    def counting_runner(self, calls: list):
        """``run_argv`` that runs each command and records the ones it runs in the checkout (the candidate run or a
        rerun; the base run and the mutation check run elsewhere)."""
        real = test_loop.lint.run_argv

        def run(argv, cwd, timeout, **kw):
            if Path(cwd).resolve() == self.repo:
                calls.append(argv[-1])
            return real(argv, cwd, timeout, **kw)
        return run

    def dispatch(self, result: dict, *, check: bool = False) -> str:
        """The stdout of the real ``complete`` (or ``check``) for ``result`` as it stands."""
        state = self.state()
        action = nav.current_action(state)["id"]
        path = self.run_dir / "inbox" / (action + ".md")
        path.parent.mkdir(exist_ok=True)
        path.write_text(store.dumps(result, "result"))
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            nav.dispatch(CORE, self.run_dir, state, types.SimpleNamespace(
                command="check" if check else "complete", action=action, result=str(path)))
        return buffer.getvalue()

    def document_checked(self) -> tuple:
        """At document, after its own code edit (so its rerun runs every command), the loop ended and a passing
        check: (action, done result, its output)."""
        self.start()
        self.drive_to("document")
        action = self.action()
        (self.repo / "a.py").write_text("x = 3\n")
        self.run_loop([TRIVIAL])
        done = inner.fill(self.state(), "document", dict(DONE, evidence_refs=[str(self.terminal())]), self.run_dir)
        output = self.dispatch(done, check=True)
        self.assertTrue((self.run_dir / test_loop.check_path(action)).is_file())
        return action, done, output

    @unittest.skipUnless(os.name == "posix", "private POSIX process groups and CLI")
    def test_interrupted_cli_verification_stops_only_the_owned_group_and_can_retry(self):
        self.assertEqual(Path(git(self.repo, "rev-parse", "--show-toplevel").strip()).resolve(), self.repo)
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(self.run_dir.parent), "SHIPLOOP_PROGRESS": "off"}
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": str(self.run_dir.parent)}):
            discovery = subprocess.run(["git", "-C", str(self.run_dir), "rev-parse", "--show-toplevel"],
                                       capture_output=True)
            self.assertNotEqual(discovery.returncode, 0)
            self.start()
            focused = dict(COMMANDS[0], command="exec " + COMMANDS[0]["command"])
            self.drive_to("document", step_plan={"test_commands": [focused, *COMMANDS[1:]], "paths": ["a.py"]})
            self.run_loop([TRIVIAL])
        action = self.action()
        fixture = self.run_dir.parent / "interrupt.py"
        fixture.write_text("""
import json, os, signal, socket, subprocess, sys
role, mode, port, token = sys.argv[1:]
with socket.create_connection(("127.0.0.1", int(port))) as peer:
    ignoring = role == "descendant" and mode == "ignore-term"
    if ignoring:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    if role != "control":
        for fd, stream in ((1, "stdout"), (2, "stderr")):
            os.write(fd, f"{role}-{stream} fixture ready\\n".encode())
            if role == "leader":
                # Filling each pipe before reporting readiness forces the CLI to consume
                # a prefix. It does not prove that it captured every byte written.
                marker = (b'{"token":"synthetic-json-secret"}\\n' if fd == 1 else
                          b'PASSWORD=synthetic-assignment-secret\\n')
                with os.fdopen(os.dup(fd), "wb") as output:
                    output.write(marker * 16384)
    if ignoring:
        os.close(1)
        os.close(2)
    child = (subprocess.Popen([sys.executable, "-B", __file__, "descendant", mode, port, token],
                              start_new_session=mode == "escape") if role == "leader" else None)
    try:
        pid = os.getpid()
        peer.sendall((json.dumps([token, role, pid, os.getppid(), os.getpgid(pid), os.getsid(pid)]) + "\\n").encode())
        while peer.recv(1):
            peer.sendall(b"p")
    finally:
        if child:
            child.wait()
""")
        fixture_cmd = [sys.executable, "-B", str(fixture)]
        (self.repo / "check.sh").write_text(
            'if test -n "${SHIPLOOP_FIXTURE_MODE-}"; then exec ' + shlex.join(fixture_cmd)
            + ' leader "$SHIPLOOP_FIXTURE_MODE" "$SHIPLOOP_FIXTURE_PORT" "$SHIPLOOP_FIXTURE_TOKEN"; fi\n' + CHECK)
        done = inner.fill(self.state(), "document", dict(DONE, evidence_refs=[str(self.terminal())]), self.run_dir)
        draft = self.run_dir / "inbox" / (action + ".md")
        draft.write_text(store.dumps(done, "result"))
        state_file = self.run_dir / "state.md"
        before = state_file.read_bytes()
        answer, check, counted = (self.run_dir / name for name in (
            shiploop_check.answer_path(action), test_loop.check_path(action), test_loop.verify_path(action, 1)))
        argv = [sys.executable, "-B", str(PACKAGE / "scripts/shiploop"), "check",
                "--run-dir", str(self.run_dir), "--action", action, "--result", str(draft)]
        # Normalize inherited SIGINT in the child before execing the real CLI.
        launch_argv = [sys.executable, "-B", "-c",
                       "import os, signal, sys; signal.signal(signal.SIGINT, signal.SIG_DFL); "
                       "signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT}); "
                       "os.execv(sys.argv[1], sys.argv[1:])", *argv]
        env.pop("SHIPLOOP_FIXTURE_MODE", None)
        recovery = self.run_dir / "command-recovery"
        seen = set()

        def authoritative_files():
            return {path: path.read_bytes() for folder in ("checks", "loops", "results", "tests")
                    for path in (self.run_dir / folder).rglob("*") if path.is_file()}

        records_before = authoritative_files()

        def stop_runner(cli):
            if cli.poll() is None:
                cli.kill()  # only this directly launched runner
            cli.wait(timeout=30)

        for number, mode in enumerate(("ordinary", "ignore-term", "escape"), 1):
            with self.subTest(mode=mode), socket.socket() as listener, contextlib.ExitStack() as cleanup:
                listener.bind(("127.0.0.1", 0))
                listener.listen()
                port = str(listener.getsockname()[1])
                token = os.urandom(16).hex()
                control = subprocess.Popen([*fixture_cmd, "control", mode, port, token], start_new_session=True)
                cleanup.callback(control.wait, timeout=30)  # control exits on socket shutdown
                cleanup.callback(listener.close)  # release queued connections too, if setup failed
                cli = cleanup.enter_context(subprocess.Popen(
                    launch_argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                    env={**env, "SHIPLOOP_FIXTURE_MODE": mode, "SHIPLOOP_FIXTURE_PORT": port,
                         "SHIPLOOP_FIXTURE_TOKEN": token}))
                cleanup.callback(stop_runner, cli)
                ready = {}
                deadline = time.monotonic() + 30  # fixture readiness guard
                while len(ready) < 3:
                    self.assertIsNone(cli.poll(), "runner exited before fixture readiness")
                    self.assertIsNone(control.poll(), "control exited before fixture readiness")
                    remaining = deadline - time.monotonic()
                    self.assertGreater(remaining, 0, "fixture did not become ready")
                    listener.settimeout(min(0.1, remaining))
                    try:
                        peer, _ = listener.accept()
                    except socket.timeout:
                        continue
                    cleanup.enter_context(peer)
                    peer.settimeout(remaining)
                    with peer.makefile("rb") as incoming:
                        raw = incoming.readline()
                    self.assertTrue(raw, "fixture closed its readiness socket")
                    nonce, role, pid, ppid, pgid, sid = json.loads(raw)
                    self.assertEqual(nonce, token)
                    self.assertIn(role, ("leader", "descendant", "control"))
                    self.assertNotIn(role, ready)
                    self.assertEqual((os.getpgid(pid), os.getsid(pid)), (pgid, sid))
                    peer.settimeout(30)
                    ready[role] = (peer, pid, ppid, pgid, sid)
                _, leader, parent, leader_group, leader_session = ready["leader"]
                _, descendant, descendant_parent, descendant_group, descendant_session = ready["descendant"]
                self.assertEqual((parent, leader_group, leader_session), (cli.pid, leader, leader))
                self.assertEqual((descendant_parent, descendant_group, descendant_session),
                                 (leader, descendant, descendant) if mode == "escape" else (leader, leader, leader))
                self.assertEqual(ready["control"][1], control.pid)
                self.assertEqual(ready["control"][3:], (control.pid, control.pid))
                self.assertEqual((os.getpgid(cli.pid), os.getsid(cli.pid)), (cli.pid, cli.pid))
                self.assertEqual(len({os.getpgrp(), cli.pid, control.pid, leader_group}), 4)
                cli.send_signal(signal.SIGINT)
                if mode == "ordinary":
                    # Leave CLI stderr unread through exit; the other cases actively drain it.
                    cli.wait(timeout=30)
                out, err = cli.communicate(timeout=120)
                self.assertEqual(cli.returncode, -signal.SIGINT, (out, err))
                self.assertIn(b"KeyboardInterrupt", err)
                for forbidden in (b"fixture ready", b"synthetic-json-secret",
                                  b"synthetic-assignment-secret", b"command-recovery"):
                    self.assertNotIn(forbidden, out + err)
                for role in ("control", "descendant") if mode == "escape" else ("control",):
                    peer = ready[role][0]
                    peer.sendall(b"p")
                    self.assertEqual(peer.recv(1), b"p")
                for role in ("leader",) if mode == "escape" else ("leader", "descendant"):
                    self.assertEqual(ready[role][0].recv(1), b"")
                self.assertEqual(state_file.read_bytes(), before)
                self.assertEqual(authoritative_files(), records_before)
                self.assertFalse(any(record.exists() for record in (answer, check, counted)))
                published = set(recovery.glob("*/metadata.json"))
                self.assertEqual(len(published), number)
                latest, = published - seen
                seen = published
                metadata = json.loads(latest.read_bytes())
                self.assertEqual((metadata["action"], metadata["operation"], metadata["publication"]),
                                 (action, "verify", "complete"))
                self.assertEqual(latest.parent.stat().st_mode & 0o777, 0o700)
                self.assertEqual(latest.stat().st_mode & 0o777, 0o600)
                for stream, secret in (("stdout", b'{"token":"synthetic-json-secret"}\n'),
                                       ("stderr", b"PASSWORD=synthetic-assignment-secret\n")):
                    path = latest.with_name(stream)
                    data = path.read_bytes()
                    expected = (f"leader-{stream} fixture ready\n".encode() + secret * 16384
                                + f"descendant-{stream} fixture ready\n".encode())
                    self.assertTrue(expected.startswith(data), f"wrong {stream} prefix")
                    self.assertIn(secret, data)
                    self.assertEqual(metadata["streams"][stream]["bytes"], len(data))
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)

        retry = subprocess.run(launch_argv, capture_output=True, env=env, timeout=120)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(state_file.read_bytes(), before)
        self.assertTrue(store.read_record(check)["passed"])
        self.assertTrue(answer.is_file())
        self.assertFalse(counted.exists())
        self.assertEqual(len(list(recovery.glob("*/metadata.json"))), 3)

    def test_check_replay_of_accepted_action_acknowledges_without_gates(self):
        self.start()
        self.drive_to("system-test")
        action = self.action()
        self.complete(DONE)
        self.assertIn(action, self.state()["accepted"])
        self.assert_check_without_gates(action, accepted=True)

    def test_check_of_paused_unaccepted_action_refuses_with_resume_without_gates(self):
        self.start()
        self.drive_to("system-test")
        action = self.action()
        self.complete(DONE, check=True)  # create the real draft while active
        with contextlib.redirect_stdout(io.StringIO()):
            nav.dispatch(CORE, self.run_dir, self.state(), types.SimpleNamespace(command="pause", reason="fixture pause"))
        self.assertEqual(self.state()["status"], "paused")
        self.assert_check_without_gates(action, accepted=False)

    def assert_check_without_gates(self, action: str, *, accepted: bool) -> None:
        state = self.state()
        before = (self.run_dir / "state.md").read_bytes()
        saved = store.dumps(state)
        records = {str(p.relative_to(self.run_dir)): p.read_bytes()
                   for folder in ("tests", "checks") for p in (self.run_dir / folder).glob("*.md")}
        output = io.StringIO()
        args = types.SimpleNamespace(command="check", action=action,
                                     result=str(self.run_dir / "inbox" / (action + ".md")))
        with mock.patch.object(test_loop.lint, "run_argv") as runner, \
                mock.patch.object(nav, "_evaluate") as evaluate, contextlib.redirect_stdout(output):
            if accepted:
                self.assertEqual(nav.dispatch(CORE, self.run_dir, state, args), 0)
                self.assertIn("already accepted", output.getvalue())
            else:
                with self.assertRaisesRegex(nav.NavigatorError, r"paused.*resume"):
                    nav.dispatch(CORE, self.run_dir, state, args)
            runner.assert_not_called()
            evaluate.assert_not_called()
        self.assertNotIn("every script gate accepts", output.getvalue())
        self.assertEqual(store.dumps(state), saved)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
        self.assertEqual({str(p.relative_to(self.run_dir)): p.read_bytes()
                          for folder in ("tests", "checks") for p in (self.run_dir / folder).glob("*.md")}, records)

    # R21: real sibling state changes without changing the action, draft or checkout.
    def external_state_command(self, *, authority: bool = False) -> tuple:
        external = self.repo.parent / "external-state.txt"
        external.write_text("allowed\n")
        quoted = shlex.quote(str(external))
        command = (f'if test "$(cat {quoted})" = allowed; then echo allowed; '
                   'else echo "permission denied"; exit 1; fi' if authority else
                   f'test "$(cat {quoted})" = allowed')
        self.assertNotIn(self.repo, external.parents)
        return external, command

    def declare_external(self, state: dict) -> None:
        strategy = next(row["action"] for row in reversed(state["history"])
                        if row["stage"] == "test-strategy")
        state["accepted"][strategy]["targets"] = [
            {"target": "fixture service", "keeps_state": "no", "base_state_route": "n/a"}]

    def assert_external_completion_refused(self, external: Path, action: str, done: dict,
                                           relative: str, *, prior: Path | None = None) -> None:
        before = (self.run_dir / "state.md").read_bytes()
        draft = self.run_dir / "inbox" / (action + ".md")
        draft_bytes = draft.read_bytes()
        tree = self.tree_bytes()
        commands = test_loop.stage_commands(self.state(), nav.current_stage(self.state()), self.item())[0]
        prior_bytes = prior.read_bytes() if prior else None
        external.write_text("permission denied\n")
        with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner:
            with self.assertRaises(nav.NavigatorError):
                self.complete(done, loop=False)
        self.assertGreater(runner.call_count, 0)
        self.assertEqual(self.action(), action)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
        self.assertEqual(draft.read_bytes(), draft_bytes)
        self.assertEqual(self.tree_bytes(), tree)
        self.assertEqual(test_loop.stage_commands(self.state(), nav.current_stage(self.state()), self.item())[0], commands)
        if prior:
            self.assertEqual(prior.read_bytes(), prior_bytes)
        fresh = store.read_record(self.run_dir / relative)
        self.assertFalse(fresh["passed"])
        self.assertNotIn("reused", fresh)
        self.assertEqual(fresh["schema"], test_loop.SCHEMA)

    def test_external_system_check_reruns_whole_and_lower_receipts(self):
        for whole in (True, False):
            with self.subTest(whole=whole):
                self.restart()
                self.drive_to("system-test")
                external, command = self.external_state_command()
                state = self.state()
                self.declare_external(state)
                producer = next(row["action"] for row in reversed(state["history"])
                                if row["stage"] == "system-test-author")
                state["accepted"][producer]["system_commands"] = [
                    {"command": command, "suite": "check", "target": "fixture service"}]
                nav.save(self.run_dir, state)
                action = self.action()
                output = self.complete(DONE, check=True)
                if not whole:
                    (self.run_dir / shiploop_check.answer_path(action)).unlink()
                self.assert_external_completion_refused(external, action, DONE, test_loop.verify_path(action, 1))
                self.assertIn("Completion will run the gates again", output)

    def test_external_authority_denial_reruns_stateless_named_target(self):
        self.start()
        self.drive_to("system-test")
        external, command = self.external_state_command(authority=True)
        state = self.state()
        self.declare_external(state)
        producer = next(row["action"] for row in reversed(state["history"])
                        if row["stage"] == "system-test-author")
        state["accepted"][producer]["system_commands"] = [
            {"command": command, "suite": "check", "target": "fixture service"}]
        nav.save(self.run_dir, state)
        action = self.action()
        self.complete(DONE, check=True)
        self.assert_external_completion_refused(external, action, DONE, test_loop.verify_path(action, 1))
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertIn("permission denied", record["runs"][0]["stdout"])
        self.assertTrue(external.exists(), "the target remains live; its answer now denies access")
        failed = self.run_dir / test_loop.verify_path(action, 1)
        failed_bytes = failed.read_bytes()
        draft = self.run_dir / "inbox" / (action + ".md")
        draft_bytes, tree = draft.read_bytes(), self.tree_bytes()
        commands = test_loop.stage_commands(self.state(), "system-test", self.item())[0]
        external.write_text("allowed\n")
        self.assertEqual(self.action(), action)
        self.assertEqual(draft.read_bytes(), draft_bytes)
        self.assertEqual(test_loop.stage_commands(self.state(), "system-test", self.item())[0], commands)
        with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner:
            self.complete(DONE, loop=False)
        self.assertGreater(runner.call_count, 0)
        self.assertIn(action, self.state()["accepted"])
        fresh = store.read_record(self.run_dir / test_loop.verify_path(action, 2))
        self.assertTrue(fresh["passed"])
        self.assertNotIn("reused", fresh)
        self.assertIn("allowed", fresh["runs"][0]["stdout"])
        self.assertEqual(fresh["runs"][0]["command"], command)
        self.assertEqual(failed.read_bytes(), failed_bytes)
        self.assertEqual(draft.read_bytes(), draft_bytes)
        self.assertEqual(self.tree_bytes(), tree)

    def test_release_check_reruns_whole_answer_on_unchanged_checkout(self):
        self.start()
        self.drive_to("release-verify")
        external, command = self.external_state_command(authority=True)
        state = self.state()
        producer = next(row["action"] for row in reversed(state["history"])
                        if row["stage"] == "release-plan")
        state["accepted"][producer]["consumer_checks"] = [{"command": command, "suite": "check"}]
        nav.save(self.run_dir, state)
        action = self.action()
        self.complete(DONE, check=True)
        self.assert_external_completion_refused(external, action, DONE, test_loop.verify_path(action, 1))

    def test_external_declarations_rerun_targetless_proof_check_and_numbered_receipts(self):
        for numbered in (False, True):
            with self.subTest(numbered=numbered):
                self.restart()
                external, command = self.external_state_command()
                self.drive_to("implement", step_plan=self.proof_plan(command))
                state = self.state()
                self.declare_external(state)
                nav.save(self.run_dir, state)
                action = self.action()
                # Fill and cite the same completed loop in both drafts.
                done = inner.loop(self.run_dir, self.state(), inner.fill(self.state(), "implement", DONE, self.run_dir))
                self.complete(done, loop=False, check=True)
                (self.run_dir / shiploop_check.answer_path(action)).unlink()
                prior = self.run_dir / test_loop.step_proof_check_path(action)
                if numbered:
                    with mock.patch.object(nav, "_step_spec_refusal", return_value="Later gate refused."):
                        with self.assertRaises(nav.NavigatorError):
                            self.complete(done, loop=False)
                    prior = self.run_dir / test_loop.step_proof_path(action, 1)
                self.assert_external_completion_refused(external, action, done,
                    test_loop.step_proof_path(action, 2 if numbered else 1), prior=prior)

    def test_external_mutation_rows_rerun_before_remote_filtering(self):
        for indication in ("host", "target", "mixed"):
            with self.subTest(indication=indication):
                self.restart()
                for name in ("calc.py", "test_calc.py"):
                    (self.repo / name).unlink(missing_ok=True)
                self.calc_item(self.REAL_TEST)
                external, _command = self.external_state_command()
                # Real tests read a sibling outside both the checkout and mutation copies.
                path = self.repo / "test_calc.py"
                path.write_text(self.REAL_TEST.replace('        self.assertEqual(calc.add',
                    f'        self.assertEqual(__import__("pathlib").Path({str(external)!r}).read_text().strip(), "allowed")\n'
                    '        self.assertEqual(calc.add'))
                state = self.state()
                action, item = self.action(), self.item()
                _plan, plan = test_loop._step_plan(state, item)
                if indication == "host":
                    plan["test_commands"][0]["host_dependent"] = True
                elif indication == "mixed":
                    plan["test_commands"].append({"command": "sf apex run test --class-names Fixture",
                                                  "suite": "focused"})
                commands = [row["command"] for row in mutation._focused(state, item)]
                mutation.mutation_check(self.run_dir, state, item, action, count=False)
                checked = self.run_dir / test_loop.mutation_check_path(action)
                original = checked.read_bytes()
                self.assertTrue(store.read_record(checked)["mutants"])
                if indication == "target":
                    plan["test_commands"][0]["target"] = "unknown target"
                # Only this subcase changes metadata; command strings and the checkout stay the same in all three.
                before = self.tree_bytes()
                saved_state = (self.run_dir / "state.md").read_bytes()
                external.write_text("denied\n")
                with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner:
                    mutation.mutation_check(self.run_dir, state, item, action)
                self.assertGreater(runner.call_count, 0)
                fresh = store.read_record(self.run_dir / test_loop.mutation_path(action, 1))
                self.assertNotIn("reused", fresh)
                self.assertEqual(fresh["unmutated"]["status"], "killed")
                self.assertIn("unmutated copy did not pass", fresh["skipped"])
                self.assertEqual(checked.read_bytes(), original)
                self.assertEqual(self.tree_bytes(), before)
                self.assertEqual((self.run_dir / "state.md").read_bytes(), saved_state)
                self.assertEqual(self.action(), action)
                self.assertEqual([row["command"] for row in mutation._focused(state, item)], commands)

    def test_reuse_eligibility_rule_table(self):
        self.start()
        self.drive_to("system-test")
        external, command = self.external_state_command()
        state = self.state()
        local = {"command": command, "suite": "check"}
        for label, rows in (("host", [dict(local, host_dependent=True)]),
                            ("unknown target", [dict(local, target="unknown")]),
                            ("named stateless", [dict(local, target="fixture service")]),
                            ("known remote", [{"command": "sf apex run test", "suite": "check"}]),
                            ("mixed", [local, dict(local, target="unknown")])):
            with self.subTest(label=label):
                self.declare_external(state)
                self.assertFalse(test_loop.reuse_eligible(state, "system-test", self.item(), rows))
        self.assertTrue(test_loop.reuse_eligible(state, "system-test", self.item(), [local]))
        self.assertFalse(test_loop.reuse_eligible(state, "release-verify", self.item(), [local]))
        plan = self.proof_plan("true")
        state["history"].append({"stage": "step-plan", "workitem": "W1", "action": "unsafe-plan"})
        state["accepted"]["unsafe-plan"] = dict(DONE, **plan)
        strategy = next(row["action"] for row in state["history"] if row["stage"] == "test-strategy")
        state["accepted"][strategy]["targets"] = []
        for metadata in ({"host_dependent": True}, {"target": "unknown"}, {"command": "sf apex run test"}):
            plan["test_commands"][0] = dict(COMMANDS[0], **metadata)
            self.assertFalse(test_loop.reuse_eligible(state, "implement", "W1", [{"command": "true"}]))
        self.assertFalse(test_loop.reuse_eligible(state, "implement", "", [{"command": "sf apex run test"}]))

    def test_actual_external_command_override_reruns(self):
        self.start()
        self.drive_to("system-test")
        external, command = self.external_state_command()
        state, action = self.state(), self.action()
        local = {"command": command, "suite": "check"}
        # The declarations remain local; only the explicit command override carries host metadata.
        rows = [dict(local, host_dependent=True)]
        writes, refusal = test_loop.verify(self.run_dir, state, "", action, "system-test", commands=rows, count=False)
        self.assertFalse(refusal)
        test_loop._write(self.run_dir, writes)
        checked = (self.run_dir / test_loop.check_path(action)).read_bytes()
        before = self.tree_bytes()
        external.write_text("denied\n")
        with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner:
            writes, refusal = test_loop.verify(self.run_dir, state, "", action, "system-test", commands=rows)
        self.assertTrue(refusal)
        runner.assert_called_once()
        test_loop._write(self.run_dir, writes)
        self.assertNotIn("reused", store.read_record(self.run_dir / test_loop.verify_path(action, 1)))
        self.assertEqual((self.run_dir / test_loop.check_path(action)).read_bytes(), checked)
        self.assertEqual(self.tree_bytes(), before)
        self.assertEqual(self.action(), action)
        self.assertEqual(rows, [dict(local, host_dependent=True)])

    def test_a_command_recorded_twice_is_one_row_and_runs_once_per_run(self):
        """D-1: the chess step plan copied the Focused and Full-suite fences, so rows 7-9 were rows 1-3 again and every
        run deployed and ran them twice.  A regression row that repeats a focused row folds into it, and document's
        rerun runs it once."""
        twice = [{"command": "sh check.sh fixed.txt", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]},
                 {"command": "test -f retained.txt", "suite": "regression"},
                 {"command": "sh check.sh fixed.txt", "suite": "regression"}]
        self.start()
        self.drive_to("document", step_plan={"test_commands": twice, "paths": ["a.py"],
                                             "criteria": [{"id": "C1", "text": "The item's focused check passes."}]})
        self.assertEqual(test_loop.stage_commands(self.state(), "document", self.item())[0],
                         [{"command": "sh check.sh fixed.txt", "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"],
                           "regression": True},
                          {"command": "test -f retained.txt", "suite": "regression"}])
        self.assertIn("1. [focused] sh check.sh fixed.txt (must run: TC-1) (also recorded as regression)", self.packet())
        calls: list = []
        (self.repo / "a.py").write_text("x = 3\n")  # document's own code edit: its rerun runs every command
        self.run_loop([TRIVIAL])
        with mock.patch.object(test_loop.lint, "run_argv", side_effect=self.counting_runner(calls)):
            self.complete(dict(DONE, evidence_refs=[str(self.terminal())]))
        self.assertEqual(calls, ["sh check.sh fixed.txt", "test -f retained.txt"])

    def test_complete_after_a_passing_check_on_an_unchanged_tree_takes_that_run_and_says_so(self):
        """D5 (D-11b): after a passing check-only the real complete reran all ten org commands (about 104 s) on a tree
        that had not changed.  It now takes the check's yes, and its counted record names the check record."""
        action, done, output = self.document_checked()
        self.assertIn("The callback takes this answer (" + str(self.run_dir / shiploop_check.answer_path(action))
                      + ") instead of running the gates again", " ".join(output.split()))
        checked = store.read_record(self.run_dir / test_loop.check_path(action))
        with mock.patch.object(test_loop.lint, "run_argv") as runner:
            self.complete(done, loop=False)
            runner.assert_not_called()
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertEqual((record["passed"], record["disposition"]), (True, "passed"))
        self.assertEqual(record["reused"]["path"], test_loop.check_path(action))
        self.assertEqual(record["reused"]["created_at"], checked["created_at"])
        self.assertEqual(record["reused"]["answer"], shiploop_check.answer_path(action))
        self.assertEqual([run["command"] for run in record["runs"]], [run["command"] for run in checked["runs"]])
        self.assertNotEqual(nav.current_stage(self.settle()), "document")

    PYTEST_ERROR = b"test_values.py::test_value[TC-1] PASSED\n1 passed, 1 error in 0.01s\n"

    @staticmethod
    def old_schema(record: dict, marker) -> None:
        if marker is None:
            record.pop("schema", None)
        else:
            record["schema"] = marker

    def test_stale_candidate_schema_reruns_on_the_same_tree(self):
        for marker in (None, "shiploop-test-loop/v1"):
            with self.subTest(marker=marker):
                self.restart()
                (self.repo / "a.py").write_text("x = 1\n")
                action, done, _ = self.document_checked()
                path = self.run_dir / test_loop.check_path(action)
                record = store.read_record(path)
                self.old_schema(record, marker)
                path.write_text(store.dumps(record, "Legacy candidate check"))
                original = path.read_bytes()
                # Remove only the whole-answer shortcut, to isolate lower-level reuse.
                (self.run_dir / shiploop_check.answer_path(action)).unlink()
                before = (self.run_dir / "state.md").read_bytes()
                with mock.patch.object(test_loop.lint, "run_argv", return_value=(
                        "ok", 0, self.PYTEST_ERROR, b"")) as runner:
                    with self.assertRaises(nav.NavigatorError) as caught:
                        self.dispatch(done)
                self.assertIn("reported 1 run, 1 failed", str(caught.exception))
                self.assertEqual(runner.call_count, 2)
                self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
                self.assertEqual(path.read_bytes(), original)
                fresh = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
                self.assertFalse(fresh["passed"])
                self.assertEqual(fresh["schema"], "shiploop-test-loop/v2")
                self.assertNotIn("reused", fresh)

    def test_current_candidate_schema_reuses_without_whole_answer(self):
        action, done, _ = self.document_checked()
        (self.run_dir / shiploop_check.answer_path(action)).unlink()
        with mock.patch.object(test_loop.lint, "run_argv") as runner:
            self.dispatch(done)
        runner.assert_not_called()
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertEqual(record["reused"]["path"], test_loop.check_path(action))
        self.assertEqual(record["schema"], "shiploop-test-loop/v2")

    def test_stale_whole_answer_schema_reruns_stale_subordinate_receipts(self):
        for marker in (None, "shiploop-test-loop/v1"):
            with self.subTest(marker=marker):
                self.restart()
                (self.repo / "a.py").write_text("x = 1\n")
                self.start()
                self.drive_to("document")
                action = self.action()
                (self.repo / "a.py").write_text("x = 3\n")
                self.run_loop([TRIVIAL])
                done = inner.fill(self.state(), "document", dict(
                    DONE, evidence_refs=[str(self.terminal())]), self.run_dir)
                # Generate a genuine pre-fix yes with the same failing output, tree,
                # draft, state and package version; restore real judging at completion.
                with mock.patch.object(test_loop.counts, "count", return_value={
                        "ran": 1, "failed": 0, "runners": ["pytest"]}), \
                     mock.patch.object(test_loop.lint, "run_argv", return_value=(
                         "ok", 0, self.PYTEST_ERROR, b"")):
                    self.dispatch(done, check=True)
                answer_path = self.run_dir / shiploop_check.answer_path(action)
                answer = store.read_record(answer_path)
                self.assertEqual(answer["answer"], "yes")
                self.assertEqual(answer["key"].get("test_schema"), "shiploop-test-loop/v2")
                if marker is None:
                    answer["key"].pop("test_schema")
                else:
                    answer["key"]["test_schema"] = marker
                answer_path.write_text(store.dumps(answer, "Legacy whole answer"))
                path = self.run_dir / test_loop.check_path(action)
                record = store.read_record(path)
                self.old_schema(record, marker)
                path.write_text(store.dumps(record, "Legacy candidate check"))
                before = (self.run_dir / "state.md").read_bytes()
                answer_key = shiploop_check.answer_key

                def checked_key(*args, bound_answer_key=answer_key, bound_answer=answer, **kwargs):
                    current = bound_answer_key(*args, **kwargs)
                    self.assertEqual({k: v for k, v in current.items() if k != "test_schema"},
                                     {k: v for k, v in bound_answer["key"].items() if k != "test_schema"})
                    self.assertEqual(current["test_schema"], "shiploop-test-loop/v2")
                    return current

                with mock.patch.object(shiploop_check, "answer_key", side_effect=checked_key), \
                     mock.patch.object(test_loop.lint, "run_argv", return_value=(
                        "ok", 0, self.PYTEST_ERROR, b"")) as runner:
                    with self.assertRaises(nav.NavigatorError) as caught:
                        self.dispatch(done)
                self.assertIn("reported 1 run, 1 failed", str(caught.exception))
                self.assertEqual(runner.call_count, 2)
                self.assertEqual((self.run_dir / "state.md").read_bytes(), before)

    def test_a_one_byte_edit_after_the_check_runs_the_commands_again(self):
        """The rerun stage's side of the key: a one-byte edit since the check's yes runs every command again (the test
        stage's side, with the draft, counted runs and revision: test_each_change_to_what_the_gates_read_...)."""
        for change in ("tree",):
            with self.subTest(change=change):
                self.restart()
                action, done, _output = self.document_checked()
                (self.repo / "a.py").write_text("x = 2\n")  # one byte
                calls: list = []
                with mock.patch.object(test_loop.lint, "run_argv", side_effect=self.counting_runner(calls)):
                    self.complete(done, loop=False)
                self.assertEqual(calls, ["sh check.sh fixed.txt", "test -f retained.txt"])
                self.assertNotIn("reused", store.read_record(self.run_dir / test_loop.verify_path(action, 1)))

    def test_complete_takes_the_checks_matching_yes_and_runs_nothing_again(self):
        """Phase B: the check's candidate run is held to the floor its own base run sets; complete then takes the yes
        whole (no base run, candidate run or mutation check runs again) and writes each check record as the next counted
        one, naming the check record and the answer."""
        self.start()
        self.ran(3)
        self.drive_to("test", step_plan=self.floor_item())
        action = self.action()
        self.ran_here(3)
        done = self.loop_done()
        self.complete_output(done, check=True)
        checked = store.read_record(self.run_dir / test_loop.check_path(action))
        self.assertEqual((checked["runs"][0]["accepted_ran"], checked["runs"][0]["floor_from"]), (3, "3 on the base"))
        answer = store.read_record(self.run_dir / shiploop_check.answer_path(action))
        self.assertEqual(answer["answer"], "yes")
        self.assertEqual(answer["records"], [test_loop.base_check_path(action), test_loop.check_path(action),
                                             test_loop.mutation_check_path(action)])
        with mock.patch.object(test_loop.lint, "run_argv") as runner, \
                mock.patch.object(test_loop, "_base_run") as base_run:
            output = self.complete_output(done)
            runner.assert_not_called()
            base_run.assert_not_called()
        lines = self.gate_lines_of(output)
        self.assertTrue(lines[0].startswith("Gates: taken from the check of "), lines)
        self.assertEqual(lines[1:], answer["gate_lines"])
        for counted, check in ((test_loop.base_path(action, 1), test_loop.base_check_path(action)),
                               (test_loop.verify_path(action, 1), test_loop.check_path(action)),
                               (test_loop.mutation_path(action, 1), test_loop.mutation_check_path(action))):
            record = store.read_record(self.run_dir / counted)
            self.assertEqual(record["reused"]["path"], check, counted)
            self.assertEqual(record["reused"]["answer"], shiploop_check.answer_path(action))
            self.assertNotIn("counted", record)
        self.assertEqual(test_loop.floors(self.run_dir, self.state(), self.item(), action, None)
                         .get(self.floor_item()["test_commands"][0]["command"]), 3)
        self.assertNotEqual(nav.current_stage(self.settle()), "test")

    def test_each_change_to_what_the_gates_read_makes_complete_run_them_again(self):
        """A yes is taken only while its key holds: an edit to the files, the draft, the run's counted runs or its
        state makes complete run every gate again on the current files."""
        for change in ("tree", "draft", "counted run", "revision"):
            with self.subTest(change=change):
                self.restart()
                self.start()
                self.ran(3)
                self.drive_to("test", step_plan=self.floor_item())
                action = self.action()
                self.ran_here(3)
                done = self.loop_done()
                self.complete_output(done, check=True)
                if change == "tree":
                    (self.repo / "a.py").write_text("x = 2\n")
                elif change == "draft":
                    done = dict(done, summary=done["summary"] + " Edited after the check.")
                elif change == "counted run":
                    path = self.run_dir / test_loop.verify_path(action, 1)
                    path.parent.mkdir(exist_ok=True)
                    command = self.floor_item()["test_commands"][0]["command"]
                    run = {"command": command, "status": "passed", "counts": {"ran": 4}}
                    path.write_text(store.dumps({"action": action, "stage": "test", "passed": False, "runs": [run]},
                                                "ShipLoop test-loop verification"))  # an earlier run raised a floor
                else:
                    answer = self.run_dir / shiploop_check.answer_path(action)
                    record = store.read_record(answer)
                    record["key"]["revision"] -= 1
                    answer.write_text(store.dumps(record, "ShipLoop check answer"))
                with mock.patch.object(test_loop, "_base_run", wraps=test_loop._base_run) as base_run:
                    try:
                        self.complete_output(done)
                    except nav.NavigatorError:
                        pass  # the gates ran again; whether they accept the change is not this test's question
                    base_run.assert_called_once()

    def test_the_check_and_complete_agree_on_the_floor_the_base_run_sets(self):
        """F15 (owed-outcome journal): the check held its candidate run of 2 tests to no floor, because its base run set
        none, and said yes; complete's base run then counted 3 and refused.  The check's floor now comes from its own base
        run, so both say no, and the check counts nothing."""
        self.start()
        self.ran(3)
        self.drive_to("test", step_plan=self.floor_item())
        action = self.action()
        self.ran_here(2)
        done = self.loop_done()
        floor = r"ran fewer tests than its floor \(at least 3: 3 on the base\)"
        with self.assertRaisesRegex(nav.NavigatorError, floor):
            self.complete_output(done, check=True)
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)
        self.assertFalse((self.run_dir / test_loop.base_path(action, 1)).exists())
        with self.assertRaisesRegex(nav.NavigatorError, floor):
            self.complete(done, loop=False)

    def test_the_check_refuses_an_outcome_the_stage_does_not_allow(self):
        """P9 (phases B and C plan): in arm B owed 1 a dry run passed at test-spec and complete refused 15 s later with
        "test-spec accepts only done, blocked, send-back", a rule the receipt check held and the dry run skipped."""
        self.start()
        self.drive_to("test-spec")
        corrective = [{"id": "W2", "title": "Another item"}]
        with self.assertRaisesRegex(nav.NavigatorError, r"test-spec accepts only done, blocked, send-back"):
            self.dispatch(dict(DONE, outcome="add-work", work_items=corrective), check=True)

    def test_the_check_refuses_a_result_shape_complete_refuses(self):
        """Stage-prompt review (2026-10-31): 14 step-plan drafts got a yes from the check, then complete refused "a test
        command's criteria must be a nonempty list"; complete takes a matching yes whole, so only apply's shape check ran."""
        self.start()
        self.drive_to("step-plan")
        recorded = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]),
                                      {"command": "true", "suite": "check", "criteria": []}, *COMMANDS[1:]],
                    "paths": ["a.py"],
                    "criteria": [{"id": "C1", "text": "The item's focused check passes.", "confirm": "executed"}]}
        with self.assertRaisesRegex(nav.NavigatorError, r"a test command's criteria must be a nonempty list"):
            self.complete(dict(DONE, steps=[one_step(recorded)], **recorded), check=True, loop=False)

    def test_the_test_packet_prints_the_refused_runs_only_above_zero(self):
        self.start()
        self.drive_to("test", step_plan=self.id_item())
        packet = self.packet()
        self.assertNotIn("Refused runs", packet)
        (self.repo / "retained.txt").write_text("retained\n")
        self.assert_refused(DONE, r"Refused runs for this action so far: 1 \(base, candidate and mutation", loop=True)
        packet = " ".join(self.packet().split())
        self.assertIn("Refused runs for this action so far: 1 (base, candidate and mutation runs together); if they keep "
                      "coming, the item goes back to its step plan (send-back). A run that times out or cannot start "
                      "refuses without counting.", packet)
        self.assertNotIn("no longer accepted", packet)

    def test_the_test_result_template_asks_the_summary_for_what_no_record_holds(self):
        self.start()
        self.drive_to("test")
        summary = self.template_of(self.head())["summary"]
        self.assertEqual(summary, nav.TEST_SUMMARY_PLACEHOLDER)
        for need in ("tests added by ID and what each asserts", "test decisions retained, refined or superseded and why",
                     "any test changed to pass a run and its independent reason", "ShipLoop's records hold the counts"):
            self.assertIn(need, summary)
        self.restart()
        self.drive_to("test-spec")  # another looped stage has its own placeholder (U25)
        self.assertEqual(self.template_of(self.head())["summary"], prompts.summary_placeholder("test-spec"))
        self.assertNotEqual(prompts.summary_placeholder("test-spec"), prompts.SUMMARY_PLACEHOLDER)

    # -- the step Proof (implement-step fix plan section 4.1, unit W2-A) -------------------------------------------

    PROOF = "sh check.sh proof.txt"   # one unittest-style test: fails while proof.txt is missing

    @staticmethod
    def proof_plan(check: str, *, delegation_steps: int = 1) -> dict:
        """A step plan whose step records ``check`` as its Proof (the item's own commands stay COMMANDS)."""
        steps = [{"id": "S" + str(n), "task": "Make planned change " + str(n) + ".", "criteria": ["C1"],
                  "proof": check, "paths": ["a.py"], **({"deps": ["S" + str(n - 1)]} if n > 1 else {})}
                 for n in range(1, delegation_steps + 1)]
        return {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:]], "paths": ["a.py"],
                "criteria": [{"id": "C1", "text": "The item's focused check passes."}], "steps": steps}

    def restart_loop(self, refusal: str) -> None:
        """Start the Until Loop again with the command the refusal names and run one satisfied iteration."""
        start = re.search(r"Start the Until Loop again with: (.+?)  \(it replaces the receipt\)", refusal).group(1)
        words = shlex.split(start)
        packet = json.loads(subprocess.run(words[:-2], input=Path(words[-1]).read_text(), text=True,
                                           capture_output=True, check=True, timeout=30).stdout)
        packet = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(TRIVIAL), text=True,
                                           capture_output=True, check=True, timeout=30).stdout)
        self.assertEqual(packet["status"], "complete")

    def test_implement_done_is_refused_while_the_step_proof_fails_and_accepted_once_it_passes(self):
        """T6: complete runs the step's Proof (the real CLI path) and refuses while it fails, quoting its exit and tail;
        following the refusal's route (fix, run the loop again, report done) is accepted; each run leaves its record."""
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))
        action = self.action()
        self.assertEqual(test_loop.stage_commands(self.state(), "implement", "W1")[0],
                         [{"command": self.PROOF, "suite": "check"}])
        before = (self.run_dir / "state.md").read_bytes()
        with self.assertRaises(nav.NavigatorError) as caught:
            self.complete(DONE)
        refusal = str(caught.exception)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
        self.assertIn("step S1's Proof did not pass", refusal)
        self.assertIn(self.PROOF + " -> exit 1", refusal)
        self.assertIn("    | FAILED (failures=1)", refusal)
        self.assertIn(test_loop.REPEAT_LINE, refusal, "the refusal says what a repeat failure means (A2a)")
        first = store.read_record(self.run_dir / test_loop.step_proof_path(action, 1))
        self.assertEqual((first["passed"], first["action"], first["step"], first["command"], first["stage"]),
                         (False, action, "S1", self.PROOF, "implement"))
        (self.repo / "proof.txt").write_text("proved\n")
        self.restart_loop(refusal)
        out = self.complete(DONE)
        self.assertIn("Gates: step-proof: [check] " + self.PROOF + " -> passed", out)
        second = store.read_record(self.run_dir / test_loop.step_proof_path(action, 2))
        self.assertTrue(second["passed"])
        self.assertIn(test_loop._tree(self.run_dir, self.repo), second["trees"])   # bound to the accepted candidate
        self.assertIsNone(self.state()["active_improve"])         # the step's review follows its document stage
        self.assertEqual(nav.current_stage(self.state()), "test")

    def test_mixed_pytest_error_refuses_actual_step_proof(self):
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))
        before = (self.run_dir / "state.md").read_bytes()
        with mock.patch.object(test_loop.lint, "run_argv", return_value=(
                "ok", 0, self.PYTEST_ERROR, b"")) as runner:
            with self.assertRaises(nav.NavigatorError) as caught:
                self.complete(DONE)
        self.assertIn("step S1's Proof did not pass", str(caught.exception))
        self.assertIn("reported 1 run, 1 failed", str(caught.exception))
        runner.assert_called_once()
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)

    def test_stale_proof_schema_reruns_check_and_numbered_receipts(self):
        for numbered in (False, True):
            for marker in (None, "shiploop-test-loop/v1"):
                with self.subTest(numbered=numbered, marker=marker):
                    self.restart()
                    self.start()
                    self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))
                    action = self.action()
                    (self.repo / "proof.txt").write_text("proved\n")
                    self.complete(DONE, check=True)
                    (self.run_dir / shiploop_check.answer_path(action)).unlink()
                    check_path = self.run_dir / test_loop.step_proof_check_path(action)
                    record = store.read_record(check_path)
                    self.old_schema(record, marker)
                    path = self.run_dir / (test_loop.step_proof_path(action, 1) if numbered
                                           else test_loop.step_proof_check_path(action))
                    if numbered:
                        check_path.unlink()
                        record.pop("counted", None)
                    path.write_text(store.dumps(record, "Legacy Proof"))
                    original = path.read_bytes()
                    before = (self.run_dir / "state.md").read_bytes()
                    with mock.patch.object(test_loop.lint, "run_argv", return_value=(
                            "ok", 0, self.PYTEST_ERROR, b"")) as runner:
                        with self.assertRaises(nav.NavigatorError) as caught:
                            self.complete(DONE, loop=False)
                    self.assertIn("step S1's Proof did not pass", str(caught.exception))
                    runner.assert_called_once()
                    self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
                    self.assertEqual(path.read_bytes(), original)
                    fresh = store.read_record(self.run_dir / test_loop.step_proof_path(
                        action, 2 if numbered else 1))
                    self.assertFalse(fresh["passed"])
                    self.assertEqual(fresh["schema"], "shiploop-test-loop/v2")
                    self.assertNotIn("reused", fresh)

    def test_current_proof_schema_reuses_check_then_numbered_receipt(self):
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))
        action = self.action()
        (self.repo / "proof.txt").write_text("proved\n")
        self.complete(DONE, check=True)
        (self.run_dir / shiploop_check.answer_path(action)).unlink()
        # A later gate refuses after Proof, leaving the same action available to
        # demonstrate reuse of the numbered receipt on a second completion.
        with mock.patch.object(test_loop.lint, "run_argv") as runner, \
             mock.patch.object(nav, "_step_spec_refusal", return_value="Later gate refused."):
            for number in (1, 2):
                with self.assertRaises(nav.NavigatorError):
                    self.complete(DONE, loop=False)
                record = store.read_record(self.run_dir / test_loop.step_proof_path(action, number))
                self.assertEqual(record["schema"], "shiploop-test-loop/v2")
                self.assertEqual(record["reused"]["path"], test_loop.step_proof_check_path(action)
                                 if number == 1 else test_loop.step_proof_path(action, 1))
        runner.assert_not_called()

    def test_a_proof_that_runs_no_test_is_refused(self):
        """T27 (skipped assertions): a Proof that exits 0 having run no test proves nothing and is refused."""
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan("printf 'Ran 0 tests in 0.000s\\n\\nOK\\n'"))
        action = self.action()
        with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner, \
             self.assertRaises(nav.NavigatorError) as caught:
            self.complete(DONE)
        self.assertIn("ran no tests", str(caught.exception))
        runner.assert_called_once()
        self.assertEqual(runner.call_args.kwargs["recovery"],
                         test_loop.lint.capture_io.Recovery(self.run_dir, action, "step-proof"))

    def test_complete_takes_a_passed_check_proof_only_while_the_candidate_is_unchanged(self):
        """T27 (candidate binding): a passed check Proof is taken at complete on the same tree; after an edit the
        Proof runs again, on the final candidate, and its record says which tree it judged."""
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))
        action = self.action()
        (self.repo / "proof.txt").write_text("proved\n")
        printed = self.complete(DONE, check=True)
        self.assertIn("step-proof: [check] " + self.PROOF + " -> passed", printed)
        self.assertTrue(store.read_record(self.run_dir / test_loop.step_proof_check_path(action))["passed"])
        (self.repo / "proof.txt").unlink()          # the candidate changes after the check-only run
        with self.assertRaises(nav.NavigatorError) as caught:
            self.complete(DONE)
        self.assertIn("step S1's Proof did not pass", str(caught.exception))
        self.assertNotIn("reused", store.read_record(self.run_dir / test_loop.step_proof_path(action, 1)))
        (self.repo / "proof.txt").write_text("proved\n")   # the tree the check-only run judged, byte for byte
        self.restart_loop(str(caught.exception))
        out = self.complete(DONE)
        record = store.read_record(self.run_dir / test_loop.step_proof_path(action, 2))
        self.assertEqual(record["reused"]["path"], test_loop.step_proof_check_path(action))
        self.assertIn("Gates: taken from the check of ", out)   # the check's yes holds again on this same tree

    # -- a refused check is answered inside the stage's running loop; a refused complete, after it ended ---------------
    # An inner stage asks `check` before its loop's done, so the loop is still active when the check refuses, and the
    # Until Loop runtime refuses a new start over an active receipt.  A refused check says to fix and check again; a
    # refused complete comes after the loop ended, so its restart stays exactly as it was.

    def refused_check(self) -> str:
        """The refusal of a real ``check`` asked from inside the stage's started, still active loop."""
        self.assertEqual(self.run_loop([])["status"], "active")
        before = (self.run_dir / "state.md").read_bytes()
        with self.assertRaises(nav.NavigatorError) as caught:
            self.complete(DONE, check=True, loop=False)
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
        reply = str(caught.exception)
        self.assertNotIn("the Until Loop again", reply)       # Start or start: no restart of the running loop
        return reply

    def refused_complete(self) -> str:
        """The refusal of a real ``complete`` after the stage's loop has ended satisfied."""
        with self.assertRaises(nav.NavigatorError) as caught:
            self.complete(DONE)
        return str(caught.exception)

    def candidate_fails(self) -> str:
        """At the test stage, a candidate whose focused command fails (fixed.txt stays missing); returns the action."""
        self.start()
        self.drive_to("test")
        (self.repo / "retained.txt").write_text("retained\n")
        return self.action()

    def test_a_refused_check_of_the_candidate_run_says_fix_and_check_again(self):
        action = self.candidate_fails()
        reply = self.refused_check()
        self.assertIn("ShipLoop test run: test is not done.", reply)
        self.assertIn("\nFix the code (or a test, for an independent reason you record) and check again. This check does "
                      "not count toward the refused runs. Full output: "
                      + str(self.run_dir / test_loop.check_path(action)) + ".", reply)
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)

    def test_a_refused_complete_of_the_candidate_run_still_restarts_the_loop(self):
        action = self.candidate_fails()
        self.assertIn("\nFix the code (or a test, for an independent reason you record), start the Until Loop again with "
                      "the packet's start command (its receipt is replaced), then submit done again. "
                      + test_loop.refused_note(1, "test") + " Full output: "
                      + str(self.run_dir / test_loop.verify_path(action, 1)) + ".", self.refused_complete())

    def mutants_survive(self) -> str:
        """At the test stage, a focused test that only loads the new module: every mutant survives; returns the action."""
        self.calc_item(self.EMPTY_TEST)
        (self.repo / "retained.txt").write_text("retained\n")
        return self.action()

    def test_a_refused_mutation_check_says_check_again(self):
        action = self.mutants_survive()
        reply = self.refused_check()
        self.assertIn("ShipLoop mutation check: test is not done.", reply)
        self.assertIn("\nAdd or strengthen assertions that check the behaviour the test spec's oracle states, so a change "
                      "like these makes a focused test fail (a test that only loads the code asserts nothing), and check "
                      "again. This check does not count toward the refused runs. Full output: "
                      + str(self.run_dir / test_loop.mutation_check_path(action)) + ".", reply)
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 0)

    def test_a_refused_mutation_complete_still_restarts_the_loop(self):
        action = self.mutants_survive()
        self.assertIn("\nAdd or strengthen assertions that check the behaviour the test spec's oracle states, so a change "
                      "like these makes a focused test fail (a test that only loads the code asserts nothing), start the "
                      "Until Loop again, then submit done again. " + test_loop.refused_note(1, "test")
                      + " Full output: " + str(self.run_dir / test_loop.mutation_path(action, 1)) + ".",
                      self.refused_complete())

    # The routes a refused Proof names, after its start (complete) or its in-loop opening (check).
    PROOF_ROUTES = ("fix the work until the Proof passes (never the Proof or what it expects) and report done, or, for "
                    "a Proof that needs a later step, a test the test stage has not written, or a tool that is absent, "
                    "stop the loop blocked and report send-back naming the Proof; for access or authority that is "
                    "absent, report blocked awaiting the person who grants it.")

    def test_a_refused_check_of_the_step_proof_names_no_start(self):
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))     # proof.txt is missing: the Proof fails
        reply = self.refused_check()
        self.assertIn("step S1's Proof did not pass", reply)
        self.assertIn("\nIn the stage's Until Loop, either " + self.PROOF_ROUTES, reply)

    def test_a_refused_complete_of_the_step_proof_still_restarts_the_loop(self):
        self.start()
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF))
        action = self.action()
        reply = self.refused_complete()
        start = loops.start_command(loops.runtime(self.state()), loops.receipt_path(self.run_dir, action),
                                    self.run_dir / loops.contract_path(action))
        self.assertIn("\nStart the Until Loop again with: " + start + "  (it replaces the receipt), then either "
                      + self.PROOF_ROUTES, reply)

    def test_a_review_that_breaks_the_steps_tests_is_refused_at_import_and_an_unchanged_candidate_runs_nothing(self):
        """T33, per step (design T section 8.2): the step's review follows its document stage.  When the review changed
        the candidate, its import reruns every command the step's test stage ran and refuses a failure; an unchanged
        candidate runs nothing.  The review leaves its edits uncommitted (the step's one commit takes them), and its
        hand-off names the step's change since the step began."""
        self.start()
        self.drive_to("document")
        self.complete(DONE)
        state = self.state()
        child = state["active_improve"]
        action = child["action_id"]
        self.assertEqual(child["stage"], "document")
        self.assertIn("Review base (the step's change since it began", nav.improve_handoff_text(CORE, self.run_dir, state))
        receipt = {"no_commit": nav.STEP_REVIEW_NO_COMMIT}
        calls = []
        real = test_loop._run_command

        def counting(*args, **kwargs):
            calls.append(args[1])
            return real(*args, **kwargs)

        with mock.patch.object(test_loop, "_run_command", counting):
            nav._improve_change_gate(CORE, self.run_dir, state, action, child, receipt)
        self.assertEqual(calls, [])                                       # unchanged: no extra run
        (self.repo / "fixed.txt").unlink()                               # the review breaks the step's focused test
        with self.assertRaises(nav.NavigatorError) as caught:
            nav._improve_change_gate(CORE, self.run_dir, state, action, child, receipt)
        self.assertIn("sh check.sh fixed.txt", str(caught.exception))
        self.assertIn("Fix it within the review's scope", str(caught.exception))
        (self.repo / "fixed.txt").write_text("fixed again\n")           # the route: fix it, complete again
        nav._improve_change_gate(CORE, self.run_dir, state, action, child, receipt)

    REGISTERED = "sh check.sh fixed.txt; cat names.txt 2>/dev/null; true"

    def test_a_test_the_step_review_adds_is_registered_by_id_and_every_later_rerun_must_show_it(self):
        """Design T §9.1 step 3 (Astra's §9 row 4: "Register review-added test identities too: `_test_rerun_gate` cannot
        detect a new test excluded by an old filter"): the step review names each test it adds in its final result's
        `added_tests`, and from its own import on every rerun of that command must show it.  A registered test is no
        new case, so the RED rule never asks it to fail on a base."""
        self.start()
        # The focused command lists no IDs until the review registers one, so C1 rests on the regression command (a
        # focused command gives each executed criterion it names an ID of its own, step-plan review 2026-11-01).
        plan = {"test_commands": [{"command": self.REGISTERED, "suite": "focused"}, dict(COMMANDS[1], criteria=["C1"])],
                "paths": ["a.py"], "criteria": [{"id": "C1", "text": "The item's retained file stays."}]}
        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")
        self.drive_to("document", step_plan=plan, each=change)
        self.complete(DONE)
        state = self.state()
        child = state["active_improve"]
        action = child["action_id"]
        final = dict(child["seed_result"], added_tests=[{"id": "TC-1 (a)", "command": self.REGISTERED}])
        receipt = {"no_commit": nav.STEP_REVIEW_NO_COMMIT, "final_result": final}
        (self.repo / "a.py").write_text("import os\nimport sys\n")       # the review's fix; its test is not run yet
        with self.assertRaises(nav.NavigatorError) as caught:
            nav._improve_change_gate(CORE, self.run_dir, state, action, child, receipt)
        self.assertIn("TC-1 (a)", str(caught.exception))
        (self.repo / "names.txt").write_text("ok - TC-1 (a) rejects an empty name\n")
        nav._improve_change_gate(CORE, self.run_dir, state, action, child, receipt)
        after = nav.finish_improve(state, action, {"summary": "Synthetic Improve.", "review_refs": ["synthetic://r"],
                                                   "check_refs": ["synthetic://c"]}, final_result=final)
        row = next(row for row in test_loop.stage_commands(after, "test", "W1")[0] if row["command"] == self.REGISTERED)
        self.assertEqual(row["ids"], ["TC-1 (a)"])
        self.assertNotIn("TC-1 (a)", test_loop.new_ids(after, "W1"))
        with self.assertRaisesRegex(nav.NavigatorError, "added_tests is allowed only on a done test or document result"):
            nav._canonical_result(dict(DONE, added_tests=final["added_tests"]), stage="implement")
        with self.assertRaisesRegex(nav.NavigatorError, 'added_tests entries each need id, command'):
            nav._canonical_result(dict(DONE, added_tests=[{"id": "TC-1 (a)"}]), stage="document")
        with self.assertRaisesRegex(nav.NavigatorError, "added_tests names `make test`, which is not a focused or "
                                    "regression command this item's step plan recorded"):
            nav._check_added_tests(state, "document", dict(DONE, added_tests=[{"id": "TC-1 (a)", "command": "make test"}]))

    # One test per tests/<ID>.case file, which names the product file its case needs; unittest-style lines and summary.
    CASES = ('n=0; f=0; for t in tests/*.case; do [ -f "$t" ] || continue; id=$(basename "$t" .case); n=$((n+1)); '
             'if [ -f "$(cat "$t")" ]; then echo "$id ... ok"; else echo "$id ... FAIL"; f=$((f+1)); fi; done; '
             'echo "Ran $n tests in 0.001s"; if [ "$f" = 0 ]; then echo OK; else echo "FAILED (failures=$f)"; exit 1; fi\n')
    CASE_PLAN = {"test_commands": [{"command": "sh cases.sh", "suite": "focused", "ids": ["TC-1", "TC-2"],
                                    "criteria": ["C1", "C2"]}],
                 "minimum_na": "The focused suite is the item's only suite.",
                 "paths": ["one.txt", "two.txt", "tests/*.case"],
                 "criteria": [{"id": "C1", "text": "one.txt exists."}, {"id": "C2", "text": "two.txt exists."}],
                 "steps": [{"id": "S1", "task": "Add one.txt.", "paths": ["one.txt"], "proof": "test -f one.txt",
                            "criteria": ["C1"]},
                           {"id": "S2", "task": "Add two.txt.", "paths": ["two.txt"], "proof": "test -f two.txt",
                            "criteria": ["C2"], "deps": ["S1"]}]}

    def test_a_later_steps_base_run_holds_only_its_new_cases_to_red(self):
        """Design T §9.1 step 3 (Astra's §9 row 4: "S2's base check would reject already-green S1 cases"): S2's base is S1's
        commit, where S1's case already passes.  The base run judged every ID a command lists as new, and red_na may name
        only a new ID, so S2's test stage could not be accepted at all; only the IDs due at this step must fail there."""
        (self.repo / "cases.sh").write_text(self.CASES)
        (self.repo / "tests").mkdir()
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "the case runner")
        self.start()
        self.drive_to("test-spec", step_plan=self.CASE_PLAN)
        self.complete(dict(DONE, test_cases=[
            {"id": "TC-1", "criterion": "C1", "requirement": "R-1", "oracle": "one.txt exists", "red": "it is missing",
             "green": "it exists"},
            {"id": "TC-2", "criterion": "C2", "requirement": "R-1", "oracle": "two.txt exists", "red": "it is missing",
             "green": "it exists"}]))
        def build(state):
            if nav.current_stage(state) == "implement":
                name = "two.txt" if (self.repo / "one.txt").exists() else "one.txt"
                (self.repo / name).write_text(name + "\n")
        self.drive_to("test", step_plan=self.CASE_PLAN, each=build)
        (self.repo / "tests" / "TC-1.case").write_text("one.txt")
        self.pass_loop()
        state = self.drive_to("test", step_plan=self.CASE_PLAN, each=build)
        self.assertEqual(test_loop.step_number(state, "W1"), 2)
        self.assertEqual(test_loop.new_ids(state, "W1"), ["TC-2"])
        (self.repo / "tests" / "TC-2.case").write_text("two.txt")
        self.pass_loop()                                    # refused before: TC-1 passes on S2's base
        record = store.read_record(self.run_dir / test_loop.base_path(self.action_of("test", 2), 1))
        self.assertTrue(record["passed"], record)
        self.assertEqual(record["runs"][0]["id_outcomes"], {"TC-2": "failed"})

    def action_of(self, stage: str, number: int) -> str:
        """The ``number``-th accepted ``stage`` action of W1, from 1."""
        return [row["action"] for row in self.state()["history"]
                if row["stage"] == stage and row["workitem"] == "W1" and row["outcome"] == "done"][number - 1]

    def test_red_at_a_later_step_holds_when_the_item_has_a_preparatory_commit(self):
        """Design T §9.1 step 3, shared baselines (the main session's item 3): validate-existing's preparatory fix moved
        the base of every step's base run to its commit, which predates S1.  At S2 a test that already passes on S2's
        base, where S1's work is, then looked RED there (the S1 work is missing from the older tree) and was accepted
        without red_na.  Only S1's base moves to the fix; S2's base is the commit S1 made."""
        self.red_holds_at_a_later_step_with_a_preparatory_commit("inline")

    def test_red_at_a_later_step_holds_with_a_preparatory_commit_on_the_ask_agent_route_too(self):
        """Design T §9.1 2c-0 part 2 (Astra's finding 3), checked on the route 2c-1 gave steps: the same lifecycle, so the
        same bases."""
        self.red_holds_at_a_later_step_with_a_preparatory_commit("ask-agent")

    def red_holds_at_a_later_step_with_a_preparatory_commit(self, delegation):
        (self.repo / "cases.sh").write_text(self.CASES)
        (self.repo / "tests").mkdir()
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "the case runner")
        plan = dict(self.CASE_PLAN, paths=[*self.CASE_PLAN["paths"], "prep.txt"])
        self.start(delegation=delegation)
        self.drive_to("test-spec", step_plan=plan)
        # validate-existing's preparatory fix, committed and recorded as ShipLoop does, after the item's base was
        # captured and before S1's iteration starts (which takes HEAD as its base).
        (self.repo / "prep.txt").write_text("prepared\n")
        git(self.repo, "add", "prep.txt")
        git(self.repo, "commit", "-qm", "fix: preparatory fix for W1")
        fix = [git(self.repo, "rev-parse", "HEAD").strip()]
        record = self.run_dir / "expectations" / "W1-preparatory-commit.txt"
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(fix[0] + "\n")
        self.complete(dict(DONE, test_cases=[
            {"id": "TC-1", "criterion": "C1", "requirement": "R-1", "oracle": "one.txt exists", "red": "it is missing",
             "green": "it exists"},
            {"id": "TC-2", "criterion": "C2", "requirement": "R-1", "oracle": "two.txt exists", "red": "it is missing",
             "green": "it exists"}]))

        def build(state):
            if nav.current_stage(state) == "implement":
                name = "two.txt" if (self.repo / "one.txt").exists() else "one.txt"
                (self.repo / name).write_text(name + "\n")
        self.drive_to("test", step_plan=plan, each=build)
        (self.repo / "tests" / "TC-1.case").write_text("one.txt")
        self.pass_loop()
        first = store.read_record(self.run_dir / test_loop.base_path(self.action_of("test", 1), 1))
        self.assertEqual(first["base_commit"], fix[0], "S1's base run starts from the preparatory fix")
        self.drive_to("test", step_plan=plan, each=build)
        self.assertEqual(test_loop.step_number(self.state(), "W1"), 2)
        first_commit = git(self.repo, "rev-parse", "HEAD").strip()   # S1's commit; S2's build is uncommitted
        (self.repo / "tests" / "TC-2.case").write_text("one.txt")   # already true on S2's base: S1 built one.txt
        self.run_loop([TRIVIAL])
        self.assert_refused(dict(DONE, evidence_refs=[str(self.terminal())]),
                            r"passed TC-2 on the item's base, without this item's change")
        (self.repo / "tests" / "TC-2.case").write_text("two.txt")   # S2's own behaviour: missing on its base
        self.run_loop([TRIVIAL])
        self.complete(dict(DONE, evidence_refs=[str(self.terminal())]))
        last = store.read_record(self.run_dir / test_loop.base_path(self.action_of("test", 2), 1))
        self.assertEqual((last["base_head"], last["base_commit"]), (first_commit, None),
                         "S2's base run starts from the commit S1 made, not from the preparatory fix")

    def test_an_ask_agent_implement_action_runs_its_steps_proof_as_the_inline_one_does(self):
        """Design T §9.1 2c-1 (T31 before it): the ask-agent route issues one implement action per step, so complete runs
        the step's Proof there too, and refuses while it fails (a failing check is run)."""
        nav.save(self.run_dir, nav.new_state(str(self.repo), "Test loop fixture.", improve_skill=str(IMPROVE_CARD),
                                             lint_option="off", delegation="ask-agent"))
        self.drive_to("implement", step_plan=self.proof_plan(self.PROOF, delegation_steps=2))
        self.assertEqual(test_loop.stage_commands(self.state(), "implement", "W1")[0],
                         [{"command": self.PROOF, "suite": "check"}])    # the step's Proof, not the item's commands
        before = (self.run_dir / "state.md").read_bytes()
        with self.assertRaises(nav.NavigatorError) as caught:
            self.complete(DONE)
        self.assertIn("step S1's Proof did not pass", str(caught.exception))
        self.assertEqual((self.run_dir / "state.md").read_bytes(), before)
        (self.repo / "proof.txt").write_text("proved\n")
        self.restart_loop(str(caught.exception))
        self.assertIn("Gates: step-proof: [check] " + self.PROOF + " -> passed", self.complete(DONE))
        self.assertEqual(nav.current_stage(self.state()), "test")


class ItemScopePathClassTests(unittest.TestCase):
    def test_a_skill_file_is_classified_by_its_path_class(self):
        """GUARD: the skill-stage N/A machinery is gone (reflect-and-revise's skill decision replaced it); a skill's card is
        documentation and its script is code, so document runs for a script change and not for a card change alone."""
        self.assertEqual(item_scope.classify("skills/x/scripts/run.py"), "code")
        self.assertEqual(item_scope.classify("skills/x/SKILL.md"), "docs")
        self.assertEqual(item_scope.classify("force-app/main/default/classes/CloudyBotRuntimeTest.cls"), "test")
        self.assertEqual(item_scope.classify("src/UserTests.swift"), "test")
        self.assertEqual(item_scope.classify("force-app/main/default/classes/CloudyBotService.cls"), "code")
        self.assertEqual(item_scope.classify("src/latest.js"), "code")
        self.assertFalse(item_scope.behavioural(["skills/x/SKILL.md"]))
        self.assertTrue(item_scope.behavioural(["skills/x/scripts/run.py"]))
        catalog = json.loads(item_scope.CATALOG.read_text(encoding="utf-8"))
        self.assertEqual(catalog["order"], ["test", "metadata-nav", "docs", "config"])
        self.assertEqual(catalog["non_behavioural"], ["metadata-nav", "docs", "config"])
        self.assertEqual(sorted(catalog["classes"]), ["config", "docs", "metadata-nav", "test"])


class SharedBaseTests(unittest.TestCase):
    """Design T §9.1 step 3 (Astra's §9 row 4: "Baseline callers still use the item/preparatory base"): the base run, the
    mutation check and red-check read the item's lint base, which each step after the first recaptures from its own
    base commit (``navigator._iteration_base``).  validate-existing's preparatory fix moved that base to its commit at
    every step, so from S2 on those three ran on the tree before S1."""

    def setUp(self) -> None:
        isolated = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        temp = fixture_directory(self, "shiploop-shared-base-")
        self.repo, self.run_dir = temp / "repo", temp / "run"
        self.repo.mkdir()
        self.run_dir.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "T")
        self.commit("status.txt", "fail\n")

    def commit(self, name: str, text: str) -> str:
        (self.repo / name).write_text(text)
        git(self.repo, "add", name)
        git(self.repo, "commit", "-qm", name)
        return git(self.repo, "rev-parse", "HEAD").strip()

    def capture(self) -> None:
        import shiploop_lint as lint
        for relative, text in lint.capture_base(self.run_dir, self.repo, "W1").items():
            store.atomic_write_text(self.run_dir / relative, text)

    def test_the_preparatory_fix_moves_the_first_steps_base_and_no_later_ones(self):
        import shiploop_expectations as expectations
        self.capture()                                    # the item's base, captured before validate-existing's fix
        fix = self.commit("status.txt", "ok\n")
        record = self.run_dir / expectations.PREPARATORY_COMMIT.format(item="W1")
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(fix + "\n")
        self.assertEqual(nav.test_base_commit(self.run_dir, "W1"), fix)
        self.commit("a.py", "import os\n")              # S1's commit
        self.capture()                                    # S2's base: _iteration_base recaptures it after S1's commit
        self.assertIsNone(nav.test_base_commit(self.run_dir, "W1"), "S2's base already holds the fix")
        self.assertEqual(nav.preparatory_base(self.run_dir, "W1"), fix, "the commit itself is still the item's record")


class ReleaseVerifyReturnedResultTests(unittest.TestCase):
    """Batch 1008, B3 through the real gate: ``complete`` at release-verify in an isolated run that has returned.

    The test-loop driver of ``TestLoopTests`` needs only ``self.repo``, ``self.run_dir`` and its own helpers, so it is
    borrowed; the run here is a real workspace (a worktree beside a source checkout) driven by real ``dispatch`` calls,
    the real Until Loop, the real knowledge gate and a real return.  Only the model's results are synthetic.
    """

    state = TestLoopTests.state
    action = TestLoopTests.action
    packet = TestLoopTests.packet
    complete = TestLoopTests.complete
    finish_improve = TestLoopTests.finish_improve
    drive_to = TestLoopTests.drive_to
    terminal = TestLoopTests.terminal
    run_loop = TestLoopTests.run_loop
    pass_loop = TestLoopTests.pass_loop
    assert_refused = TestLoopTests.assert_refused
    settle = TestLoopTests.settle
    START = TestLoopTests.START

    def setUp(self) -> None:
        # The workspace refuses a repository with custom Git filters; a CI runner's global config carries git-lfs
        # filters, so these real-git tests must not read the machine's Git configuration (as the workspace suite does).
        isolated = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        base = fixture_directory(self, "shiploop-release-verify-").resolve()
        self.source = base / "source"
        self.source.mkdir()
        git(self.source, "init", "-q")
        git(self.source, "branch", "-M", "main")
        git(self.source, "config", "user.email", "loop@example.invalid")
        git(self.source, "config", "user.name", "Loop Test")
        git(self.source, "config", "commit.gpgsign", "false")
        git(self.source, "config", "core.hooksPath", os.devnull)
        (self.source / "a.py").write_text("x = 1\n")
        (self.source / "check.sh").write_text(CHECK)
        git(self.source, "add", "-A")
        git(self.source, "commit", "-qm", "base")
        self.root = base / "workspace"
        record = workspace.prepare(self.source, self.root)
        self.repo = Path(record["worktree"])
        self.run_dir = Path(record["run_dir"])
        nav.save(self.run_dir, nav.new_state(str(self.repo), "Release-verify fixture.", worktree=True,
                                             improve_skill=str(IMPROVE_CARD), lint_option="off"))

    def return_result(self, exclude: tuple = ()) -> dict:
        """What the host does at release: commit leftovers, review every path in the plan, return."""
        workspace.commit_leftovers(self.root)
        workspace.plan_return(self.root)
        plan = store.read_record(self.root / "return-plan.md")
        for row in plan["paths"]:
            row["disposition"] = "exclude" if row["path"] in exclude or row["disposition"] == "exclude" else "keep"
        store.write_record(self.root / "return-plan.md", plan, "ShipLoop workspace return plan")
        return workspace.execute_return(self.root)

    item = TestLoopTests.item
    tree_bytes = TestLoopTests.tree_bytes
    external_state_command = TestLoopTests.external_state_command
    assert_external_completion_refused = TestLoopTests.assert_external_completion_refused

    def test_release_check_reruns_whole_answer_on_returned_result(self):
        self.drive_to("release")
        self.return_result()
        self.drive_to("release-verify")
        external, command = self.external_state_command(authority=True)
        state = self.state()
        producer = next(row["action"] for row in reversed(state["history"])
                        if row["stage"] == "release-plan")
        state["accepted"][producer]["consumer_checks"] = [{"command": command, "suite": "check"}]
        nav.save(self.run_dir, state)
        action = self.action()
        self.complete(DONE, check=True)
        self.assertEqual(store.read_record(self.run_dir / test_loop.check_path(action))["observed"]["where"],
                         "returned-result")
        source_before = {str(path.relative_to(self.source)): path.read_bytes() for path in self.source.rglob("*")
                         if path.is_file() and ".git" not in path.relative_to(self.source).parts}
        self.assert_external_completion_refused(external, action, DONE, test_loop.verify_path(action, 1))
        self.assertEqual({str(path.relative_to(self.source)): path.read_bytes() for path in self.source.rglob("*")
                          if path.is_file() and ".git" not in path.relative_to(self.source).parts}, source_before)

    def test_a_check_that_passes_only_in_the_work_area_is_refused_and_add_work_is_the_accepted_exit(self):
        self.drive_to("release")
        self.assertEqual(self.return_result(exclude=("retained.txt",))["kind"], "working-tree-return")
        self.drive_to("release-verify")
        self.assertTrue((self.repo / "retained.txt").exists(), "control: the work area holds the excluded file")
        self.assertFalse((self.source / "retained.txt").exists())
        packet = self.packet()
        self.assertIn("recorded from a clean copy of the result returned to " + str(self.source), packet)
        knowledge_support.write(self.state())  # the knowledge gate runs before the test rerun
        action = self.action()
        before = {path: path.read_bytes() for path in self.source.rglob("*")
                  if path.is_file() and ".git" not in path.parts}

        self.assert_refused(DONE, r"(?s)release-verify is not done.*result returned to.*test -f retained\.txt.*add-work")

        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertEqual(record["observed"]["where"], "returned-result")
        self.assertFalse(record["passed"])
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 1)
        self.assertEqual({path: path.read_bytes() for path in self.source.rglob("*")
                          if path.is_file() and ".git" not in path.parts}, before, "the user's checkout is untouched")
        # The exit the refusal names is accepted through the same gate, and the corrective item is queued.
        self.complete(dict(DONE, outcome="add-work", work_items=[{"id": "W2", "title": "Return retained.txt"}]))
        self.assertIn("W2", [row["id"] for row in self.state()["work_items"]])

    def test_a_suite_that_fails_in_the_returned_copy_is_refused_and_the_corrective_item_replaces_it(self):
        """The added command through the real gate, and the whole way out (second outside review, round 15).  The
        regression command passes in the work area and fails where there is no repository (a test reads the
        history); the consumer check is another, narrower command that passes anywhere.  ShipLoop adds the regression
        command, runs it in the returned copy and refuses.  add-work is accepted; the corrective item's step plan
        records a replacement that passes anywhere; release returns again; release-verify adds the replacement and
        passes.  The first command still fails in a copy: it is retired, not repaired."""
        suite = {"command": "sh suite.sh", "suite": "regression"}
        portable = {"command": "sh portable.sh", "suite": "regression"}

        def write(_state) -> None:
            (self.repo / "suite.sh").write_text('if test -e .git; then echo "Ran 4 tests in 0.001s"; echo OK; else '
                                                'echo "fatal: not a git repository"; echo "Ran 4 tests in 0.001s"; '
                                                'echo "FAILED (failures=1)"; exit 1; fi\n')
            # The corrective item's own focused runner (its test ID must be new); tracked from the first return on.
            (self.repo / "check2.sh").write_text(CHECK.replace("TC-1", "TC-2"))

        self.drive_to("release", step_plan={"test_commands": [COMMANDS[0], suite], "paths": ["a.py"]}, each=write)
        self.return_result()
        self.drive_to("release-verify")
        state = self.state()
        producer = next(row["action"] for row in reversed(state["history"]) if row["stage"] == "release-plan")
        self.assertEqual(state["accepted"][producer]["consumer_checks"], [COMMANDS[1]],
                         "control: the consumer check is not the regression command")
        packet = self.packet()
        self.assertIn(test_loop.COPY_RULE, packet)
        self.assertIn("2. [regression] sh suite.sh (the step plan's regression command, added by ShipLoop)\n", packet)
        knowledge_support.write(self.state())  # the knowledge gate runs before the test rerun
        action = self.action()

        self.assert_refused(DONE, r"(?s)release-verify is not done.*result returned to.*\[regression\] sh suite\.sh "
                                  r"\(the step plan's regression command, added by ShipLoop\) -> exit 1.*fatal: not a "
                                  r"git repository.*report outcome send-back.*report outcome add-work.*decides what "
                                  r"is added next")

        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        check, added = record["runs"]
        self.assertEqual((check["command"], check["status"]), (COMMANDS[1]["command"], "passed-uncounted"))
        self.assertEqual((record["observed"]["where"], added["from_step_plan"], added["status"], added["exit"]),
                         ("returned-result", True, "failed", 1))
        self.assertEqual(test_loop.refused_runs(self.run_dir, action), 1)
        # The exit the refusal names for a delivery that must change is accepted, and the corrective item is queued.
        self.complete(dict(DONE, outcome="add-work", work_items=[{"id": "W2", "title": "Run every test in a clean copy"}]))
        self.assertIn("W2", [row["id"] for row in self.state()["work_items"]])

        def fix(_state) -> None:
            (self.repo / "portable.sh").write_text('echo "Ran 4 tests in 0.001s"; echo OK\n')
            (self.repo / "fixed2.txt").write_text("fixed\n")

        focused = {"command": "sh check2.sh fixed2.txt", "suite": "focused", "ids": ["TC-2"]}
        self.drive_to("release", step_plan={"test_commands": [focused, portable], "paths": ["a.py"]}, each=fix)
        self.return_result()
        self.drive_to("release-verify")
        knowledge_support.write(self.state())
        again = self.action()
        self.assertNotEqual(again, action)
        self.complete(DONE)
        second = store.read_record(self.run_dir / test_loop.verify_path(again, 1))
        self.assertTrue(second["passed"])
        self.assertNotEqual(second["observed"]["head"], record["observed"]["head"], "the corrected tree was returned")
        self.assertEqual([(run["command"], run.get("from_step_plan"), run["status"]) for run in second["runs"]],
                         [(COMMANDS[1]["command"], None, "passed-uncounted"), ("sh portable.sh", True, "passed")])
        old = subprocess.run(["sh", "suite.sh"], cwd=second["observed"]["copy"], capture_output=True, text=True)
        self.assertEqual(old.returncode, 1, "the first command still fails in a copy: retired, not repaired")

    def test_a_suite_that_needs_a_step_the_release_plan_did_not_record_is_refused_and_send_back_records_it(self):
        """The other exit through the real gate.  The suite needs a dependency a consumer installs (an ignored
        directory, so the returned tree does not hold it), and the release plan recorded no step that brings it.
        ShipLoop adds the suite and it fails in the copy; send-back is accepted; release-plan records the install
        step; and on the same returned tree release-verify runs that step, adds the suite after it and passes."""
        suite = {"command": "sh suite.sh", "suite": "regression"}
        install = {"command": "sh install.sh", "suite": "check"}

        def write(_state) -> None:
            (self.repo / ".gitignore").write_text("node_modules/\n")
            (self.repo / "install.sh").write_text("mkdir -p node_modules/deps && echo installed > node_modules/deps/index.txt\n")
            (self.repo / "node_modules" / "deps").mkdir(parents=True, exist_ok=True)
            (self.repo / "node_modules" / "deps" / "index.txt").write_text("installed\n")
            (self.repo / "suite.sh").write_text('test -f node_modules/deps/index.txt || '
                                                '{ echo "Error: Cannot find module deps"; exit 1; }; '
                                                'echo "Ran 4 tests in 0.001s"; echo OK\n')

        self.drive_to("release", step_plan={"test_commands": [COMMANDS[0], suite], "paths": ["a.py"]}, each=write)
        self.return_result()
        self.assertFalse((self.source / "node_modules").exists(), "control: the ignored directory is not returned")
        self.drive_to("release-verify")
        knowledge_support.write(self.state())
        action = self.action()
        self.assert_refused(DONE, r"(?s)release-verify is not done.*\[regression\] sh suite\.sh \(the step plan's "
                                  r"regression command, added by ShipLoop\) -> exit 1.*Cannot find module deps.*"
                                  r"report outcome send-back: release-plan records it")
        self.complete(dict(DONE, outcome="send-back",
                           summary="The release plan records no step that installs the dependency before the suite."))
        self.assertEqual(nav.current_stage(self.settle()), "release-plan")
        knowledge_support.write(self.state())
        self.complete(dict(DONE, consumer_entry={"how": "run python3 a.py", "sources": ["a.py"]},
                           consumer_checks=[install, COMMANDS[1]]))
        self.settle()
        self.drive_to("release")
        self.return_result()
        self.drive_to("release-verify")
        knowledge_support.write(self.state())
        again = self.action()
        self.assertNotEqual(again, action)
        self.complete(DONE)
        second = store.read_record(self.run_dir / test_loop.verify_path(again, 1))
        self.assertTrue(second["passed"])
        self.assertEqual([(run["command"], run.get("from_step_plan")) for run in second["runs"]],
                         [("sh install.sh", None), (COMMANDS[1]["command"], None), ("sh suite.sh", True)])

    def test_the_added_command_runs_only_in_the_clean_copy_and_leaves_the_work_area_and_the_return_alone(self):
        """A suite that writes a fresh file on every run would, run in the work area after the return, change the
        candidate the return recorded, and a later return could deliver a file release-verify never saw (third
        outside review, round 15, of a count that was measured there).  The added command runs in the copy alone."""
        suite = {"command": "sh suite.sh", "suite": "regression"}

        def write(_state) -> None:
            (self.repo / "suite.sh").write_text('echo written > "report-$$.txt"; echo "Ran 4 tests in 0.001s"; echo OK\n')

        self.drive_to("release", step_plan={"test_commands": [COMMANDS[0], suite], "paths": ["a.py"]}, each=write)
        self.return_result()
        self.drive_to("release-verify")
        knowledge_support.write(self.state())

        def status() -> str:
            return git(self.repo, "status", "--porcelain", "--untracked-files=all")

        def delivered() -> list:
            return sorted(str(path.relative_to(self.source)) for path in self.source.rglob("*")
                          if path.is_file() and ".git" not in path.relative_to(self.source).parts)

        work_area, source = status(), delivered()
        action = self.action()
        self.complete(DONE, check=True)
        self.assertEqual(status(), work_area, "the check left the work area as it was")
        self.assertIsNotNone(workspace.completed_receipt_snapshot(self.root, self.repo), "the return is still current")
        self.complete(DONE)
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertTrue(record["passed"])
        self.assertEqual([(run["command"], run.get("from_step_plan"), run["status"]) for run in record["runs"]],
                         [(COMMANDS[1]["command"], None, "passed-uncounted"), ("sh suite.sh", True, "passed")])
        self.assertTrue(record["cwd"].endswith("consumer-check"), record["cwd"])
        self.assertEqual(status(), work_area, "done left the work area as it was")
        self.assertEqual(delivered(), source, "nothing reached the user's checkout")

    def test_a_suite_that_passes_in_the_returned_copy_is_accepted_with_the_added_command_recorded(self):
        """GUARD for the ordinary delivery: the suite does not lean on the work area, so the added command passes and
        release-verify is accepted with it in the record."""
        suite = {"command": "sh suite.sh", "suite": "regression"}

        def write(_state) -> None:
            (self.repo / "suite.sh").write_text('echo "Ran 4 tests in 0.001s"; echo OK\n')

        self.drive_to("release", step_plan={"test_commands": [COMMANDS[0], suite], "paths": ["a.py"]}, each=write)
        self.return_result()
        self.drive_to("release-verify")
        knowledge_support.write(self.state())
        action = self.action()
        self.complete(DONE)
        record = store.read_record(self.run_dir / test_loop.verify_path(action, 1))
        self.assertTrue(record["passed"])
        self.assertEqual([(run["command"], run.get("from_step_plan"), run["status"]) for run in record["runs"]],
                         [(COMMANDS[1]["command"], None, "passed-uncounted"), ("sh suite.sh", True, "passed")])

    def test_the_handoff_packet_names_the_returned_copy_after_a_passing_release_verify(self):
        self.drive_to("release")
        self.return_result()
        self.drive_to("handoff")
        line = next(row for row in self.packet().splitlines() if row.startswith("Consumer checks (release-verify)"))
        self.assertIn("ran in a clean copy of the result returned to " + str(self.source), line)
        self.assertIn("fast-forward-merge at ", line)
        self.assertNotIn("did not observe", line)

    def test_the_handoff_packet_says_the_checks_did_not_observe_the_checkout_when_nothing_was_returned(self):
        self.drive_to("handoff")  # release-verify passed in the work area: no return was recorded before it
        line = next(row for row in self.packet().splitlines() if row.startswith("Consumer checks (release-verify)"))
        self.assertIn("ran in the work area " + str(self.repo), line)
        self.assertIn("did not observe the user's checkout", line)

    def test_the_handoff_packet_says_no_consumer_check_ran_when_release_plan_recorded_none(self):
        """No consumer check means no test record, and the handoff duty still points at this line, so it is printed."""
        self.drive_to("release-plan")
        self.complete(dict(DONE, consumer_entry={"how": "run python3 a.py", "sources": ["a.py"]},
                           consumer_checks=[], consumer_checks_na="A script with nothing to observe."))
        self.drive_to("handoff")
        line = next(row for row in self.packet().splitlines() if row.startswith("Consumer checks (release-verify)"))
        self.assertIn("did not run: release-plan recorded no consumer check (A script with nothing to observe)", line)

    def test_the_release_verify_packet_before_any_return_says_the_stage_cannot_return_once(self):
        """One statement per packet: the duty says an isolated run's release-verify cannot return; the rerun block must not."""
        self.drive_to("release-verify")
        text = " ".join(self.packet().split())
        self.assertIn("recorded from the work area WORKTREE", text)   # WORKTREE: the References block (2026-10-16)
        self.assertEqual(text.count("cannot return"), 1, text)


class WorktreeItemCommitTests(unittest.TestCase):
    """What a worktree run says and does about the files the commit stage leaves (F1, F2 and #5 of the 2026-10-10
    review; the commit moved from integrate to verify on 2026-10-10, and to each step's commit stage after its document
    stage and review when verify retired, design T §9.1 2b-4c).

    The run is a real workspace prepared with ``--exclude notes.md`` (a transient file the caller declared), driven by
    real ``dispatch`` calls; the driver is borrowed from ``TestLoopTests``.
    """

    state = TestLoopTests.state
    action = TestLoopTests.action
    packet = TestLoopTests.packet
    complete = TestLoopTests.complete
    finish_improve = TestLoopTests.finish_improve
    drive_to = TestLoopTests.drive_to
    terminal = TestLoopTests.terminal
    run_loop = TestLoopTests.run_loop
    pass_loop = TestLoopTests.pass_loop
    assert_refused = TestLoopTests.assert_refused
    settle = TestLoopTests.settle
    START = TestLoopTests.START

    def setUp(self) -> None:
        isolated = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        base = fixture_directory(self, "shiploop-item-commit-").resolve()
        self.source = base / "source"
        self.source.mkdir()
        git(self.source, "init", "-q")
        git(self.source, "branch", "-M", "main")
        git(self.source, "config", "user.email", "loop@example.invalid")
        git(self.source, "config", "user.name", "Loop Test")
        git(self.source, "config", "commit.gpgsign", "false")
        git(self.source, "config", "core.hooksPath", os.devnull)
        (self.source / "a.py").write_text("x = 1\n")
        (self.source / "check.sh").write_text(CHECK)
        git(self.source, "add", "-A")
        git(self.source, "commit", "-qm", "base")
        self.root = base / "workspace"
        record = workspace.prepare(self.source, self.root, exclude=["notes.md"])
        self.repo = Path(record["worktree"])
        self.run_dir = Path(record["run_dir"])
        nav.save(self.run_dir, nav.new_state(str(self.repo), "Item-commit fixture.", worktree=True,
                                             improve_skill=str(IMPROVE_CARD), lint_option="off"))

    def committed_output(self) -> str:
        """Submit document's done and import the step's review, where the commit stage runs: what both printed."""
        output = self.complete(DONE)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.settle()
        return output + out.getvalue() + err.getvalue()

    def test_the_document_packet_and_notice_print_plan_returns_rule_from_the_return_routes_one_constant(self):
        """F2 (S-12): the item sentence and the Return route line describe the same commit_leftovers with one text."""
        self.drive_to("document")
        self.assertEqual(self.state()["execution_mode"], "navigator-worktree")
        (self.repo / "server.log").write_text("listening 3000\n")
        packet = self.packet()
        # The "Considerations" list (with its Develop line) is gone from packets; the rule prints once, in the packet.
        self.assertEqual(" ".join(packet.split()).count(" ".join(stage_spec.RETURN_LEFTOVERS.split())), 1)
        self.assertIn(stage_spec.RETURN_LEFTOVERS, workspace.route_sentence(self.root))
        output = self.committed_output()
        notice = next(line for line in output.splitlines() if line.startswith("Not committed"))
        self.assertIn("server.log", notice)
        self.assertIn(stage_spec.RETURN_LEFTOVERS, notice)

    def test_the_item_commit_never_commits_a_path_the_workspace_excludes(self):
        """#5: commit_leftovers honours the caller's --exclude and the protected paths; the item commit did not, so a
        transient notes.md (documentation class) was committed at integrate and reached the return."""
        self.drive_to("document")
        (self.repo / "a.py").write_text("x = 2\n")
        (self.repo / "README.md").write_text("# Notes\n")
        (self.repo / "notes.md").write_text("scratch\n")
        left = next(line for line in self.packet().splitlines() if line.startswith("Changed, ShipLoop will not commit: "))
        self.assertIn("notes.md", left.split(": ", 1)[1].split(", "))
        self.committed_output()
        committed = git(self.repo, "show", "--name-only", "--format=", "HEAD").split()
        self.assertIn("README.md", committed)
        self.assertIn("a.py", committed)
        self.assertNotIn("notes.md", committed)
        self.assertIn("?? notes.md", git(self.repo, "status", "--porcelain"))

    def test_the_commit_stage_commits_untracked_declared_paths_already_in_base_tree_and_leaves_no_leftovers(self):
        """D-PREPARE-GITIGNORE-UNCOMMITTED (SPEC S-5): untracked declared paths captured in W1's base tree are
        committed by _commit_stage (respecting workspace exclusions) so plan-return does not sweep them as leftovers."""
        (self.repo / "tool.cfg").write_text("mode = strict\n")
        (self.repo / "notes.md").write_text("excluded\n")
        plan = {"test_commands": [dict(COMMANDS[0], criteria=["C1"]), *COMMANDS[1:]],
                "paths": ["a.py", "tool.cfg", "notes.md", "fixed.txt", "retained.txt"],
                "criteria": [{"id": "C1", "text": "The item's focused check passes."}]}

        def change(state):
            if nav.current_stage(state) == "implement":
                (self.repo / "a.py").write_text("import os\n")

        self.drive_to("document", step_plan=plan, each=change)
        changed = item_scope.changed_paths(self.run_dir, "W1")
        self.assertIn("a.py", changed)
        self.assertNotIn("tool.cfg", changed)
        self.committed_output()
        committed = git(self.repo, "show", "--name-only", "--format=", "HEAD").split()
        self.assertIn("a.py", committed)
        self.assertIn("tool.cfg", committed)
        self.assertNotIn("notes.md", committed)
        self.assertIn("?? notes.md", git(self.repo, "status", "--porcelain"))
        self.assertEqual(workspace.commit_leftovers(self.root).commit, "")


class VerifyLimitTests(unittest.TestCase):
    def state(self, repo: Path, command: str) -> dict:
        return {"repo": str(repo), "history": [{"stage": "step-plan", "workitem": "W1", "action": "S1"}],
                "accepted": {"S1": dict(DONE, test_commands=[{"command": command, "suite": "focused"}])}}

    def test_a_command_past_its_timeout_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            writes, refusal = test_loop.verify(root, self.state(root, "sleep 5"), "W1", "A1", "test",
                                               command_timeout=0.5)
        self.assertIn("[focused] sleep 5 -> timed out", refusal)
        self.assertIn("tests/A1-verify1.md", writes)

    def test_a_zero_test_run_is_refused_with_the_ids_to_show(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = self.state(root, "echo 'Tests:       2 skipped, 2 total'")
            state["accepted"]["S1"]["test_commands"][0]["ids"] = ["TC-9", "TC-10"]
            writes, refusal = test_loop.verify(root, state, "W1", "A1", "test")
            record = store.loads(writes["tests/A1-verify1.md"])
        self.assertEqual(record["runs"][0]["status"], "no-tests")
        self.assertRegex(refusal, r"ran no tests \(jest reported 0 run, 0 failed\).*so the output names TC-9, TC-10")
        self.assertIn("running the whole suite instead does not satisfy this", refusal)
        # On the base a skipped-only run did not run the new tests either: not RED, whatever red_na exempts.
        row = {"command": "x", "suite": "focused", "ids": ["TC-9", "TC-10"]}
        skipped = "Tests:       2 skipped, 2 total\n"
        self.assertEqual(test_loop._judge_base(row, 0, skipped, [], [], [])["status"], "not-run")
        self.assertEqual(test_loop._judge_base(row, 0, skipped, ["TC-9"], [], [])["status"], "not-run")

    def test_no_test_run_takes_a_stage_budget(self):
        # Owner 2026-10-24: no run caps.  Each command keeps its hang guard; no run has a total time budget.
        import inspect
        self.assertFalse(hasattr(test_loop, "STAGE_BUDGET_SECONDS") or hasattr(mutation, "MUTATION_BUDGET_SECONDS"))
        for function in (test_loop.verify, test_loop.step_proof, test_loop._base_run, mutation.mutation_check):
            self.assertNotIn("budget", inspect.signature(function).parameters, function.__name__)
        self.assertNotIn("skipped", test_loop.UNAVAILABLE)


class WholeWordIdTests(unittest.TestCase):
    """A1: what the ids-missing refusal says when a listed ID appears only inside a longer token."""

    PRINT = "printf '%s\\n' '\u2714 TC-4a initial (1ms)' '\u2714 TC-7 move (1ms)' 'Ran 2 tests in 0.001s' '' OK"

    def verify(self, command: str, ids: list, stage: str = "test"):
        state = {"repo": "/", "history": [{"stage": "step-plan", "workitem": "W1", "action": "S1"}],
                 "accepted": {"S1": dict(DONE, test_commands=[{"command": command, "suite": "focused", "ids": ids}])}}
        with tempfile.TemporaryDirectory() as temp:
            writes, refusal = test_loop.verify(Path(temp), state, "W1", "A1", stage)
        return store.loads(writes["tests/A1-verify1.md"])["runs"][0], " ".join(refusal.split())

    def test_an_id_inside_a_longer_token_is_refused_with_the_rule_the_line_and_no_verbose_hint(self):
        run, flat = self.verify(self.PRINT, ["TC-4", "TC-7"])
        self.assertEqual(run["status"], "ids-missing")
        self.assertEqual(run["ids_inside"], {"TC-4": "\u2714 TC-4a initial (1ms)"})
        self.assertIn("did not show TC-4 as a whole word (unittest reported 2 run, 0 failed). "
                      "A listed ID counts only as its own word", flat)
        self.assertIn("TC-4 appears only inside: \u2714 TC-4a initial (1ms)", flat)
        self.assertIn("title it `TC-4 (a)`", flat)
        self.assertNotIn("--verbose", flat)

    def test_an_id_that_never_appears_keeps_the_select_and_print_names_remedy(self):
        """GUARD (passes on the unchanged tree): an ID no line holds keeps the remedy it always had."""
        run, flat = self.verify(self.PRINT, ["TC-9"])
        self.assertNotIn("ids_inside", run)
        self.assertIn("did not show TC-9 running (unittest reported 2 run, 0 failed). Make the command select those "
                      "cases and print test names (for example --verbose).", flat)
        self.assertNotIn("its own word", flat.split("Full output")[0])

    def test_one_refusal_names_both_causes_when_the_ids_differ(self):
        _run, flat = self.verify(self.PRINT, ["TC-4", "TC-9"])
        self.assertIn("did not show TC-4 as a whole word", flat)
        self.assertIn("Also did not show TC-9 running. Make the command select those cases", flat)

    def test_an_id_that_starts_another_id_is_not_reported_inside_it(self):
        """The judge's verdict carries `ids_inside` only for a real whole-token relation (TC-4a), never for TC-10 vs TC-1."""
        row = {"command": "x", "suite": "focused", "ids": ["TC-1", "TC-4"]}
        output = "\u2714 TC-10 a (1ms)\n\u2714 TC-4a b (1ms)\nRan 2 tests in 0.001s\n\nOK\n"
        verdict = test_loop.judge(row, 0, output)
        self.assertEqual((verdict["status"], verdict["ids_missing"]), ("ids-missing", ["TC-1", "TC-4"]))
        self.assertEqual(verdict["ids_inside"], {"TC-4": "\u2714 TC-4a b (1ms)"})
        self.assertNotIn("ids_inside", test_loop.judge(dict(row, ids=["TC-1"]), 0, output))
        run, flat = self.verify("printf '%s\\n' '\u2714 TC-10 a (1ms)' 'Ran 1 test in 0.001s' '' OK", ["TC-1"])
        self.assertNotIn("as a whole word", flat)

    def test_a_longer_token_that_is_itself_a_listed_id_leaves_the_shorter_one_a_missing_test(self):
        """Review of A1: `TC-4` and `TC-4a` are both listed and only `TC-4a` is printed.  `TC-4a` is shown, as listed;
        `TC-4` is a test that is missing, so the select-and-print remedy stays and no title is called wrong."""
        row = {"command": "x", "suite": "focused", "ids": ["TC-4", "TC-4a"]}
        verdict = test_loop.judge(row, 0, "✔ TC-4a b (1ms)\nRan 1 test in 0.001s\n\nOK\n")
        self.assertEqual((verdict["status"], verdict["ids_missing"]), ("ids-missing", ["TC-4"]))
        self.assertNotIn("ids_inside", verdict)
        run, flat = self.verify("printf '%s\\n' '✔ TC-4a b (1ms)' 'Ran 1 test in 0.001s' '' OK", ["TC-4", "TC-4a"])
        self.assertNotIn("ids_inside", run)
        self.assertIn("did not show TC-4 running (unittest reported 1 run, 0 failed). Make the command select those "
                      "cases and print test names (for example --verbose).", flat)
        self.assertNotIn("as a whole word", flat)
        self.assertNotIn("appears only inside", flat)

    def test_the_refusal_quotes_the_first_listed_id_that_is_inside_a_longer_token(self):
        """Several IDs can be inside longer tokens; the one line quoted belongs to the first of them in the step plan's order."""
        command = "printf '%s\\n' '✔ TC-5b five (1ms)' '✔ TC-4a four (1ms)' 'Ran 2 tests in 0.001s' '' OK"
        run, flat = self.verify(command, ["TC-4", "TC-5"])
        self.assertEqual(list(run["ids_inside"]), ["TC-4", "TC-5"])
        self.assertIn("did not show TC-4, TC-5 as a whole word", flat)
        self.assertIn("TC-4 appears only inside: ✔ TC-4a four (1ms)", flat)
        self.assertNotIn("TC-5 appears only inside", flat)

    def test_every_packet_that_says_a_listed_id_is_shown_says_how_it_is_matched(self):
        rule = " ".join(test_loop.guidance.ID_WORD_RULE.split())
        state = {"repo": "/", "history": [{"stage": "step-plan", "workitem": "W1", "action": "S1", "outcome": "done"}],
                 "accepted": {"S1": dict(DONE, test_commands=[{"command": "x", "suite": "focused", "ids": ["TC-4"]},
                                                              {"command": "y", "suite": "regression"}])}}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            parts = {
                "step-plan duty": test_loop.guidance.duty("step-plan"),
                # The head carries loop_lines and the full packet's tail rule_lines.
                "test commands and rules": "\n".join(test_loop.loop_lines(root, state, "W1", "A1", "test")
                                                     + test_loop.rule_lines(state, "W1", "test")),
                "document rerun": "\n".join(test_loop.rerun_lines(root, state, "W1", "document")),
            }
        for name, text in parts.items():
            with self.subTest(part=name):
                self.assertEqual(" ".join(text.split()).count(rule), 1)  # each part states it once
        # The test packet prints the rule once, in its command rules; its duty no longer repeats it (2026-10-11).
        self.assertNotIn(rule, " ".join(test_loop.guidance.duty("test").split()))


class CountFloorTests(unittest.TestCase):
    """A5: a run may not run fewer tests than the most an accepted run of the same command ran for the item."""

    COMMAND = 'echo "Ran $(cat n.txt) tests in 0.001s"; echo OK'

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="shiploop-count-floor-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = {"repo": str(self.root), "accepted": {"P1": dict(
            DONE, test_commands=[{"command": self.COMMAND, "suite": "focused"}])},
            "history": [{"stage": "step-plan", "workitem": "W1", "action": "P1", "outcome": "done"}]}

    def run_stage(self, action: str, stage: str, ran: int, item: str = "W1", commands=None, accept: bool = True) -> str:
        """ShipLoop's own run of the command at ``stage`` when it prints ``ran`` tests; returns the refusal.  The action
        enters the history (is accepted) unless the refusal says otherwise or ``accept`` is false."""
        (self.root / "n.txt").write_text(str(ran))
        writes, refusal = test_loop.verify(self.root, self.state, item, action, stage, commands=commands)
        for relative, text in writes.items():
            store.atomic_write_text(self.root / relative, text)
        if not refusal and item and accept:
            self.state["history"].append({"stage": stage, "workitem": item, "action": action, "outcome": "done"})
        return " ".join(refusal.split())

    def record(self, action: str, number: int = 1) -> dict:
        return store.read_record(self.root / test_loop.verify_path(action, number))

    def test_the_highest_accepted_count_is_the_floor_and_both_numbers_are_in_the_refusal(self):
        self.assertEqual(self.run_stage("A1", "test", 5), "")
        self.assertEqual(self.run_stage("A2", "document", 7), "")  # growth raises the floor
        refusal = self.run_stage("A3", "document", 6)
        self.assertIn("ran fewer tests than its floor (at least 7: an earlier run of this command that ShipLoop "
                      "accepted for this item) (unittest reported 6 run, 0 failed).", refusal)
        run = self.record("A3")["runs"][0]
        self.assertEqual((run["status"], run["accepted_ran"], run["counts"]["ran"]), ("too-few-tests", 7, 6))
        self.assertEqual(test_loop.refused_runs(self.root, "A3"), 1)
        self.assertEqual(self.run_stage("A3", "document", 7), "")  # the same action, restored
        self.assertEqual(self.record("A3", 2)["runs"][0]["accepted_ran"], 7)  # a floor that held is recorded too

    NAMED = 'echo "Ran $(cat n.txt) tests in 0.001s"; cat names.txt; echo OK'

    def two_steps(self) -> None:
        """An inline item of two steps whose one focused command runs TC-1 (due at S1) and TC-2 (due at S2), with S1
        built."""
        self.state = {"repo": str(self.root), "delegation": "inline", "accepted": {
            "P1": dict(DONE, test_commands=[{"command": self.NAMED, "suite": "focused", "ids": ["TC-1", "TC-2"]}],
                       steps=[{"id": "S1", "criteria": ["C1"]}, {"id": "S2", "criteria": ["C2"]}]),
            "T1": dict(DONE, test_cases=[{"id": "TC-1", "criterion": "C1"}, {"id": "TC-2", "criterion": "C2"}]),
            "I1": dict(DONE), "I2": dict(DONE)},
            "history": [{"stage": "step-plan", "workitem": "W1", "action": "P1", "outcome": "done"},
                        {"stage": "test-spec", "workitem": "W1", "action": "T1", "outcome": "done"},
                        {"stage": "implement", "workitem": "W1", "action": "I1", "outcome": "done"}]}

    def named(self, *names: str) -> None:
        (self.root / "names.txt").write_text("".join("ok - " + name + " works\n" for name in names))

    def test_a_later_step_owes_the_earlier_steps_count_plus_its_own_new_cases(self):
        """Design T §9.1 step 3 (cumulative floors): S1 accepted TC-1 and two unnamed tests.  S2 may not drop those two and
        land on the same count with its new TC-2: its floor is S1's 3 plus TC-2, the one ID newly due at S2."""
        self.two_steps()
        self.named("TC-1", "TC-1 (a)", "TC-1 (b)")
        self.assertEqual(self.run_stage("A1", "test", 3), "")
        self.state["history"].append({"stage": "implement", "workitem": "W1", "action": "I2", "outcome": "done"})
        self.named("TC-1", "TC-2", "TC-2 (a)")
        refusal = self.run_stage("A2", "test", 3)
        self.assertIn("at least 4: 3 in an earlier run plus this step's 1 new ID (TC-2)", refusal)
        self.named("TC-1", "TC-1 (a)", "TC-1 (b)", "TC-2")
        self.assertEqual(self.run_stage("A2", "test", 4), "")
        # A new ID in red_na passes on the step's base, so its test may already be in S1's count: it is not added.
        detail = test_loop.floor_detail(self.root, self.state, "W1", "A3",
                                        {"red_na": [{"id": "TC-2", "reason": "characterises the old behaviour"}]})
        self.assertEqual(detail[self.NAMED]["floor"], 4, "A2's own accepted 4, with nothing added on top")
        self.state["history"] = [row for row in self.state["history"] if row["action"] != "A2"]
        detail = test_loop.floor_detail(self.root, self.state, "W1", "A3",
                                        {"red_na": [{"id": "TC-2", "reason": "characterises the old behaviour"}]})
        self.assertEqual((detail[self.NAMED]["floor"], detail[self.NAMED]["from"]), (3, "3 in an earlier run"))

    def test_the_equal_count_is_accepted(self):
        """GUARD (passes on the unchanged tree; kills a floor that also refuses the count it is)."""
        self.assertEqual(self.run_stage("A1", "test", 5), "")
        self.assertEqual(self.run_stage("A2", "document", 5), "")

    def test_a_redone_step_plan_starts_the_count_again_and_another_item_has_its_own(self):
        self.assertEqual(self.run_stage("A1", "test", 5), "")
        self.assertIn("at least 5", self.run_stage("A2", "document", 3))
        self.state["history"] += [{"stage": "document", "workitem": "W1", "action": "A2", "outcome": "send-back"},
                                  {"stage": "step-plan", "workitem": "W1", "action": "P2", "outcome": "done"}]
        self.state["accepted"]["P2"] = dict(DONE, test_commands=self.state["accepted"]["P1"]["test_commands"])
        self.assertEqual(self.run_stage("A4", "test", 3), "")  # the 5 is before W1's latest step plan
        self.state["accepted"]["Q1"] = self.state["accepted"]["P2"]
        self.state["history"].append({"stage": "step-plan", "workitem": "W2", "action": "Q1", "outcome": "done"})
        self.assertEqual(self.run_stage("B1", "test", 1, item="W2"), "")  # W1's records do not floor W2

    def test_only_a_run_ShipLoop_accepted_sets_the_floor(self):
        """GUARD (passes on the unchanged tree): a refused record's counts are not accepted evidence, because a record
        passes only when every command did."""
        both = [{"command": self.COMMAND, "suite": "focused"}, {"command": "test -f ok.txt", "suite": "regression"}]
        self.state["accepted"]["P1"] = dict(DONE, test_commands=both)
        self.assertIn("test -f ok.txt -> exit 1", self.run_stage("A1", "document", 9))
        self.assertFalse(self.record("A1")["passed"])
        (self.root / "ok.txt").write_text("ok\n")
        self.assertEqual(self.run_stage("A1", "document", 4), "")  # the retry: the 9 sat in a refused record
        self.assertEqual(self.run_stage("A2", "document", 4), "")  # and A1, now accepted, still leaves the floor at 4

    def test_a_pass_whose_action_ShipLoop_has_not_accepted_sets_no_floor(self):
        """GUARD (passes on the unchanged tree): the record passed, but a later gate refused the same done, so the action
        is not in the history; the floor is read from accepted actions only (the rule the module states)."""
        self.assertEqual(self.run_stage("A1", "test", 9, accept=False), "")
        self.assertTrue(self.record("A1")["passed"])
        self.assertEqual(self.run_stage("A2", "test", 7), "")  # another action: A1's 9 was never accepted
        # Within one test action every earlier run counts (owner decision 2, 2026-10-10), accepted or not.
        self.assertIn("(at least 9: 9 in an earlier run)", self.run_stage("A1", "test", 7))

    def test_another_items_records_are_not_this_items_floor(self):
        """GUARD (passes on the unchanged tree): each item is held to its own count."""
        self.assertEqual(self.run_stage("A1", "test", 2), "")
        self.state["accepted"]["Q1"] = self.state["accepted"]["P1"]
        self.state["history"] += [{"stage": "step-plan", "workitem": "W2", "action": "Q1", "outcome": "done"}]
        self.assertEqual(self.run_stage("B1", "test", 9, item="W2"), "")
        self.assertEqual(self.run_stage("A2", "document", 2), "")  # W1 is held to its own 2, not to W2's 9

    def test_a_run_refused_for_another_reason_keeps_that_reason(self):
        """GUARD (passes on the unchanged tree): a run no accepted run precedes has no floor, so its own refusal stands."""
        self.state["accepted"]["P1"]["test_commands"][0]["min_tests"] = 8
        self.state["accepted"]["P1"]["test_commands"][0]["ids"] = ["TC-9"]
        refusal = self.run_stage("A1", "test", 10)  # the ID never shows: refused for that, not for a floor
        self.assertEqual(self.record("A1")["runs"][0]["status"], "ids-missing")
        self.assertNotIn("accepted_ran", self.record("A1")["runs"][0])  # nothing accepted yet: no floor
        self.assertIn("did not show TC-9", refusal)

    def test_the_plans_own_minimum_keeps_its_wording_and_an_accepted_run_is_never_below_it(self):
        self.state["accepted"]["P1"]["test_commands"][0]["min_tests"] = 8
        refusal = self.run_stage("A1", "test", 7)  # nothing accepted yet: the step plan's guess decides
        self.assertIn("ran fewer tests than the step plan requires (at least 8)", refusal)
        self.assertNotIn("earlier run of this command", refusal)
        self.assertNotIn("accepted_ran", self.record("A1")["runs"][0])
        self.assertEqual(self.run_stage("A1", "test", 9), "")  # accepted at 9 against a minimum of 8
        refusal = self.run_stage("A2", "document", 8)  # now the accepted 9 is the floor, above the plan's 8
        self.assertIn("(at least 9: an earlier run of this command", refusal)

    def test_the_outer_stages_and_the_end_of_work_review_are_not_held_to_a_floor(self):
        """GUARD (passes on the unchanged tree): they rerun commands another stage recorded and have no send-back to lower
        a floor, so a floor there could be a dead end; the known limit is written in the module docstring."""
        self.assertEqual(self.run_stage("A1", "test", 9), "")
        rows = [{"command": self.COMMAND, "suite": "focused"}]
        self.assertEqual(self.run_stage("E1", "end-of-work review", 3, item="", commands=rows), "")
        self.state["history"].append({"stage": "system-test-author", "workitem": None, "action": "S2", "outcome": "done"})
        self.state["accepted"]["S2"] = dict(DONE, system_commands=rows)
        self.assertEqual(self.run_stage("Y1", "system-test", 2, item=""), "")
        # The navigator passes no work item at an outer stage; the stage itself is what exempts it, so a caller that did
        # pass the item whose step plan lists the same command would still not be held to that item's count.
        self.assertEqual(self.run_stage("Y2", "system-test", 2, accept=False), "")

    def test_a_count_the_runner_does_not_print_is_never_a_floor(self):
        """An uncounted regression pass, and a focused pass whose IDs all appear though its count cannot be read, have no
        number to hold a rerun to."""
        self.state["accepted"]["P1"]["test_commands"] = [
            {"command": "echo ok", "suite": "regression"},
            {"command": 'echo "TC-1 ok"', "suite": "focused", "ids": ["TC-1"]}]
        self.assertEqual(self.run_stage("A1", "document", 0), "")  # every command runs here
        self.assertEqual([run["status"] for run in self.record("A1")["runs"]], ["passed-uncounted", "passed"])
        self.assertIsNone(self.record("A1")["runs"][1]["counts"])
        self.assertEqual(test_loop.accepted_counts(self.root, self.state, "W1"), {})

    def test_an_uncounted_pass_after_a_counted_one_is_accepted_and_records_the_floor_it_was_not_held_to(self):
        """Known limit, pinned: a focused command whose IDs all show passes with no readable count, so a floor has no
        number to hold it to (a reporter the counter does not read).  ``accepted_ran`` still says what it was not held to."""
        command = 'if test -f quiet.txt; then echo "TC-1 ok"; else echo "Ran 5 tests in 0.001s"; echo "TC-1 ok"; fi'
        self.state["accepted"]["P1"]["test_commands"] = [{"command": command, "suite": "focused", "ids": ["TC-1"]}]
        self.assertEqual(self.run_stage("A1", "test", 0), "")
        self.assertEqual(self.record("A1")["runs"][0]["counts"]["ran"], 5)
        (self.root / "quiet.txt").write_text("")
        self.assertEqual(self.run_stage("A2", "document", 0), "")
        run = self.record("A2")["runs"][0]
        self.assertEqual((run["status"], run["counts"], run["accepted_ran"]), ("passed", None, 5))

    def test_the_refusal_names_the_exit_each_stage_really_has(self):
        run = {"status": "too-few-tests", "accepted_ran": 5, "min_tests": 2,
               "counts": {"runners": ["unittest"], "ran": 4, "failed": 0}}
        flat = " ".join(test_loop._explain(run, "test").split())
        self.assertIn("Restore the tests that were removed or now skip.", flat)
        self.assertNotIn("report send-back", flat)  # the test stage's exit for a deliberate removal is retired_tests
        self.assertIn("goes in the result's retired_tests with its reason", flat)
        flat = " ".join(test_loop._explain(run, "document").split())
        self.assertIn("Restore the tests that were removed or now skip.", flat)
        self.assertIn("report send-back naming what was removed and why, and the redone step plan starts the "
                      "count again", flat)

    def test_the_item_stage_packets_state_the_floor_and_the_rest_do_not(self):
        self.assertIn(test_loop.RATCHET_RULE, test_loop.rerun_lines(self.root, self.state, "W1", "document"))
        self.state["accepted"]["S2"] = dict(DONE, system_commands=[{"command": "true", "suite": "regression"}])
        self.state["history"].append({"stage": "system-test-author", "workitem": None, "action": "S2", "outcome": "done"})
        outer = test_loop.rerun_lines(self.root, self.state, "", "system-test")
        self.assertIn(test_loop.COUNT_RULE, outer)
        self.assertNotIn(test_loop.RATCHET_RULE, outer)
        self.assertNotIn(test_loop.FLOOR_RULE, outer)
        rules = test_loop.rule_lines(self.state, "W1", "test")  # the counting rules the test packet prints
        self.assertEqual(rules, [test_loop.COUNT_RULE, test_loop.FLOOR_RULE, test_loop.BASE_RULE])
        self.assertNotIn("send-back", test_loop.RATCHET_RULE.replace("is a send-back", ""))  # it defers; the refusal names the exit

    def test_the_test_duty_says_what_a_drop_below_the_floor_needs(self):
        duty = " ".join(test_loop.guidance.duty("test").split())
        self.assertIn("`retired_tests`: each test this item deliberately retires", duty)
        self.assertIn("any other drop below a command's floor is refused", duty)


class ReturnedCopyRegressionTests(unittest.TestCase):
    """In a clean copy of the returned result, release-verify also runs the last work item's regression commands,
    and each must pass there.

    Motive: two live deliveries of twenty-four had a suite that could not pass where a consumer gets it (their tests
    read the repository's history) and passed the stage, one with the suite behind a setting that made nine tests
    skip themselves, one with three test files in place of the suite (docs/shiploop-sdlc-structure-journal.md,
    rounds 14 and 15).  The place is simulated here: ``self.root`` is the work area, ``self.copy`` the returned copy."""

    SUITE = 'echo "Ran $(( $(cat n.txt) - ${SKIP_SLOW:-0} )) tests in 0.001s"; echo OK\n'
    COMMAND = "sh suite.sh"

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="shiploop-returned-copy-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "work"
        self.copy = Path(temp.name) / "copy"
        for folder in (self.root, self.copy):
            folder.mkdir()
            (folder / "suite.sh").write_text(self.SUITE)
        self.state = {"repo": str(self.root), "work_items": [{"id": "W1"}], "accepted": {"P1": dict(
            DONE, test_commands=[{"command": self.COMMAND, "suite": "regression"}])},
            "history": [{"stage": "step-plan", "workitem": "W1", "action": "P1", "outcome": "done"}]}

    run_stage = CountFloorTests.run_stage
    record = CountFloorTests.record

    def release_plan(self, *commands: str, na: str = "") -> None:
        """release-plan's accepted result, recording ``commands`` as its consumer checks."""
        result = dict(DONE, consumer_checks=[{"command": command, "suite": "check"} for command in commands])
        if na:
            result["consumer_checks_na"] = na
        self.state["accepted"]["R1"] = result
        self.state["history"] = ([row for row in self.state["history"] if row["action"] != "R1"]
                                 + [{"stage": "release-plan", "workitem": None, "action": "R1", "outcome": "done"}])

    def in_the_copy(self, ran: int, action: str = "V1") -> str:
        """ShipLoop's run of release-verify when the returned copy's suite runs ``ran`` tests; returns the refusal."""
        (self.copy / "n.txt").write_text(str(ran))
        place = {"where": "returned-result", "source": "/source", "kind": "fast-forward", "head": "0" * 40,
                 "receipt": "return-receipt.md", "copy": str(self.copy), "plan": "return-plan.md"}
        with mock.patch.object(test_loop, "observation", return_value=dict(place)), \
                mock.patch.object(test_loop.workspace, "export_returned_result",
                                  return_value={**place, "path": str(self.copy)}):
            writes, refusal = test_loop.verify(self.root, self.state, "", action, "release-verify")
            self.lines = test_loop.rerun_lines(self.root, self.state, "", "release-verify")
        for relative, text in writes.items():
            store.atomic_write_text(self.root / relative, text)
        return " ".join(refusal.split())

    ADDED = "- [regression] sh suite.sh (the step plan's regression command, added by ShipLoop) -> "

    def assert_both_exits(self, refusal: str, *, added: bool) -> None:
        """The reply in the returned copy names the two exits by what is wrong, and says what decides the command
        ShipLoop adds next only when one it added is among those that did not pass."""
        self.assertIn("The copy at " + str(self.copy) + " started as exactly the returned tree", refusal)
        self.assertIn("the repository's history, which the copy does not hold", refusal)
        self.assertIn("report outcome send-back: release-plan records it", refusal)
        self.assertIn("report outcome add-work with one corrective work item", refusal)
        self.assertEqual("decides what is added next" in refusal, added)
        self.assertNotIn("Restore the tests", refusal)          # the item stages' reply; this stage cannot restore one
        self.assertNotIn("belongs in suite `check`", refusal)   # the reply to a command that is no test runner

    def fail_in_the_copy(self) -> None:
        """The delivery's suite cannot pass where a consumer gets it: its tests read the repository's history."""
        (self.copy / "suite.sh").write_text('echo "fatal: not a git repository"; echo "Ran 9 tests in 0.001s"; '
                                            'echo "FAILED (failures=3)"; exit 1\n')

    def test_a_check_that_runs_less_does_not_stand_in_for_the_suite(self):
        """Both live forms: the suite behind a setting, and a narrower command.  Each passes in the copy; the suite
        ShipLoop adds does not."""
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("SKIP_SLOW=3 " + self.COMMAND, "true")
        self.fail_in_the_copy()
        (self.copy / "suite.sh").write_text('test -n "$SKIP_SLOW" && { echo "Ran 6 tests in 0.001s"; echo OK; exit 0; }\n'
                                            + (self.copy / "suite.sh").read_text())
        refusal = self.in_the_copy(9)
        self.assertIn("ShipLoop ran the 3 listed commands", refusal)
        self.assertIn(self.ADDED + "exit 1", refusal)
        self.assert_both_exits(refusal, added=True)
        self.assertEqual([(run["command"], run["status"], run.get("from_step_plan")) for run in self.record("V1")["runs"]],
                         [("SKIP_SLOW=3 sh suite.sh", "passed", None), ("true", "passed", None),
                          (self.COMMAND, "failed", True)])

    def test_a_suite_that_passes_in_the_copy_is_accepted_whatever_the_checks_are(self):
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("true", "SKIP_SLOW=3 " + self.COMMAND, self.COMMAND + " --smoke")
        self.assertEqual(self.in_the_copy(9), "")
        runs = self.record("V1")["runs"]
        self.assertEqual([(run["command"], run.get("from_step_plan"), run["status"]) for run in runs],
                         [("true", None, "passed"), ("SKIP_SLOW=3 sh suite.sh", None, "passed"),
                          ("sh suite.sh --smoke", None, "passed"), (self.COMMAND, True, "passed")])

    def test_no_test_count_is_compared_so_a_suite_that_passes_with_fewer_tests_is_accepted(self):
        """The owner's decision of 2026-11-21, pinned as a known limit.  A count was built three ways and dropped:
        read from the run's records it refused a sound delivery whose tree had changed (148 tests against an earlier
        152), and no version caught a fault the exit code missed.  A suite whose tests skip themselves in the copy
        is therefore accepted."""
        self.assertEqual(self.run_stage("A1", "document", 152), "")
        self.release_plan(self.COMMAND)
        self.assertEqual(self.in_the_copy(148), "")
        self.release_plan("true")
        self.assertEqual(self.in_the_copy(7, "V2"), "")
        for action in ("V1", "V2"):
            record = self.record(action)
            self.assertNotIn("reference", record)
            self.assertTrue(all("accepted_ran" not in run for run in record["runs"]))
        self.assertNotIn("floor", " ".join(self.lines).lower())

    def test_an_added_command_that_fails_in_the_copy_gets_the_returned_copy_reply_and_both_exits(self):
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("true")
        self.fail_in_the_copy()
        refusal = self.in_the_copy(9)
        self.assertIn("ShipLoop ran the 2 listed commands", refusal)
        self.assertIn(self.ADDED + "exit 1", refusal)
        self.assert_both_exits(refusal, added=True)
        self.assertEqual(self.record("V1")["runs"][1]["status"], "failed")

    def test_a_failing_check_of_the_models_own_gets_the_same_two_exits_and_no_word_on_added_commands(self):
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("sh own.sh", self.COMMAND)
        (self.copy / "own.sh").write_text("echo missing; exit 1\n")
        refusal = self.in_the_copy(9)
        self.assertIn("- [check] sh own.sh -> exit 1", refusal)
        self.assert_both_exits(refusal, added=False)
        self.assertEqual([(run["status"], run.get("from_step_plan")) for run in self.record("V1")["runs"]],
                         [("failed", None), ("passed", None)])

    def test_a_check_that_is_the_regression_command_is_run_once_and_nothing_is_added(self):
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan(self.COMMAND)
        self.assertEqual(self.in_the_copy(9), "")
        self.assertEqual([(run["command"], run["suite"], run.get("from_step_plan")) for run in self.record("V1")["runs"]],
                         [(self.COMMAND, "check", None)])
        self.assertNotIn("added by ShipLoop)", " ".join(line for line in self.lines if line.startswith("  ")))

    def test_a_check_is_the_command_only_when_its_text_is_the_same(self):
        """Shell words were tried and dropped (second outside review, round 15): a spelling with other spacing is
        the model's own check, and the regression command is added.  The cost is a second run."""
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("sh   suite.sh")
        self.assertEqual(self.in_the_copy(9), "")
        self.assertEqual([(run["command"], run.get("from_step_plan")) for run in self.record("V1")["runs"]],
                         [("sh   suite.sh", None), (self.COMMAND, True)])

    def test_a_command_the_shell_runs_and_shlex_cannot_split_is_still_added(self):
        """An apostrophe in a comment is valid shell; reading commands as shell words lost this command."""
        command = "sh suite.sh # the maintainer's regression"
        self.state["accepted"]["P1"] = dict(DONE, test_commands=[{"command": command, "suite": "regression"}])
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("true")
        self.fail_in_the_copy()
        self.assertIn("-> exit 1", self.in_the_copy(9))
        added = self.record("V1")["runs"][1]
        self.assertEqual((added["command"], added["from_step_plan"], added["status"]), (command, True, "failed"))

    def test_only_the_last_work_item_that_records_a_regression_command_has_it_added(self):
        """An earlier item's command can name what a later item moved, and no stage can retire it.  The corrective item
        add-work queues is the last one, so its step plan says what is added and the exit can always be taken."""
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        early = "sh early.sh"   # W1's command now: the file it names is not in the returned tree
        self.state["accepted"]["P1"] = dict(DONE, test_commands=[{"command": early, "suite": "regression"}])
        self.state["work_items"] += [{"id": "W2"}, {"id": "W3"}]
        self.state["accepted"]["P2"] = dict(DONE, test_commands=[{"command": self.COMMAND, "suite": "regression"}])
        self.state["accepted"]["P3"] = dict(DONE, test_commands_na="a documentation item: nothing to run")
        self.state["history"] += [{"stage": "step-plan", "workitem": "W2", "action": "P2", "outcome": "done"},
                                  {"stage": "step-plan", "workitem": "W3", "action": "P3", "outcome": "done"}]
        self.assertEqual([row["command"] for row in test_loop.regression_commands(self.state)], [early, self.COMMAND])
        self.assertEqual([row["command"] for row in test_loop.regression_commands(self.state, last_item=True)],
                         [self.COMMAND])   # W3 records none, so W2's stand
        self.release_plan("true")
        self.assertEqual(self.in_the_copy(9), "")
        self.assertEqual([run["command"] for run in self.record("V1")["runs"]], ["true", self.COMMAND])
        self.assertNotIn(early, " ".join(self.lines))

    def test_a_later_item_whose_only_regression_command_is_hosted_leaves_the_earlier_local_one_added(self):
        """The last work item with a command that runs on the checkout, not the last with any: choosing first and
        leaving the hosted command out afterwards added nothing (second outside review, round 15)."""
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.state["work_items"].append({"id": "W2"})
        self.state["accepted"]["P2"] = dict(DONE, test_commands=[{"command": "sh remote.sh", "suite": "regression",
                                                                  "target": "staging"}])
        self.state["accepted"]["T1"] = dict(DONE, targets=[{"target": "staging", "keeps_state": "yes",
                                                             "base_state_route": "reset script"}])
        self.state["history"] += [{"stage": "step-plan", "workitem": "W2", "action": "P2", "outcome": "done"},
                                  {"stage": "test-strategy", "workitem": None, "action": "T1", "outcome": "done"}]
        self.assertEqual([row["command"] for row in test_loop.regression_commands(self.state, last_item=True)],
                         [self.COMMAND])
        self.release_plan("true")
        self.assertEqual(self.in_the_copy(9), "")
        self.assertEqual([run["command"] for run in self.record("V1")["runs"]], ["true", self.COMMAND])

    def test_an_added_command_is_judged_as_the_step_plan_recorded_it_and_never_sent_to_release_plan(self):
        """The step plan's minimum goes with the added command.  One that prints no count is refused, and the reply is
        the copy's: "record it as suite check in consumer_checks" would leave it added."""
        self.state["accepted"]["P1"] = dict(DONE, test_commands=[{"command": self.COMMAND, "suite": "regression",
                                                                  "min_tests": 2}])
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("true")
        self.assertEqual(self.in_the_copy(9), "")
        self.assertEqual(self.record("V1")["runs"][1]["min_tests"], 2)
        (self.copy / "suite.sh").write_text("echo quiet; echo OK\n")
        refusal = self.in_the_copy(9, "V2")
        self.assertIn(self.ADDED + "exited 0, but ShipLoop could not read how many tests it ran here, and the step "
                      "plan recorded it with test IDs or a minimum.", refusal)
        self.assert_both_exits(refusal, added=True)
        self.assertNotIn("record it as suite check", refusal)

    def test_a_suite_no_one_can_count_is_added_and_judged_by_its_exit_code(self):
        for folder in (self.root, self.copy):
            (folder / "suite.sh").write_text("echo quiet; echo OK\n")
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("true")
        self.assertEqual(self.in_the_copy(9), "")
        added = self.record("V1")["runs"][1]
        self.assertEqual((added["from_step_plan"], added["status"]), (True, "passed-uncounted"))

    def test_no_consumer_check_nothing_added_and_nothing_added_outside_a_clean_copy(self):
        """Known limits, pinned: a release-plan that recorded no check runs nothing, as before; and where the checks
        run in the work area or in place there is no clean copy to add a command in."""
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan(na="Nothing a consumer runs.")
        self.assertEqual(self.in_the_copy(1), "")
        self.assertEqual(self.lines, [])
        self.assertFalse((self.root / test_loop.verify_path("V1", 1)).exists())
        self.release_plan("SKIP_SLOW=5 " + self.COMMAND)
        self.assertEqual(self.run_stage("V2", "release-verify", 9, item=""), "")   # in place: the checkout itself
        self.assertEqual(len(self.record("V2")["runs"]), 1)                        # the regression command is not added
        lines = test_loop.rerun_lines(self.root, self.state, "", "release-verify")
        self.assertNotIn(test_loop.COPY_RULE, lines)
        self.assertEqual([line for line in lines if line.startswith("  ")], ["  1. [check] SKIP_SLOW=5 sh suite.sh"])

    def test_a_regression_command_that_tests_a_hosted_runtime_is_not_added(self):
        """Such a command tests a deployed target and not the returned tree; running it again would also need
        authority the release never had (``_remote_base``, the rule the base run and the drift check already use)."""
        self.state["accepted"]["P1"]["test_commands"] = [
            {"command": self.COMMAND, "suite": "regression", "target": "staging"},
            {"command": "sh other.sh", "suite": "focused", "ids": ["TC-1"], "regression": True}]
        self.state["accepted"]["T1"] = dict(DONE, targets=[{"target": "staging", "keeps_state": "yes",
                                                             "base_state_route": "reset script"}])
        self.state["history"].append({"stage": "test-strategy", "workitem": None, "action": "T1", "outcome": "done"})
        self.assertEqual([row["command"] for row in test_loop.regression_commands(self.state)], ["sh other.sh"])
        self.release_plan("true")
        (self.copy / "other.sh").write_text('echo "TC-1 ok"; echo "Ran 1 test in 0.001s"; echo OK\n')
        self.assertEqual(self.in_the_copy(9), "")
        added = self.record("V1")["runs"][1]
        self.assertEqual((added["command"], added["suite"], added["ids"], added["from_step_plan"]),
                         ("sh other.sh", "focused", ["TC-1"], True))

    def test_the_packet_names_the_added_command_before_the_stage_refuses(self):
        self.assertEqual(self.run_stage("A1", "document", 9), "")
        self.release_plan("true", self.COMMAND + " --smoke")
        self.in_the_copy(9)
        self.assertEqual([line for line in self.lines if line.startswith("  ")],
                         ["  1. [check] true", "  2. [check] sh suite.sh --smoke",
                          "  3. [regression] sh suite.sh (the step plan's regression command, added by ShipLoop)"])
        self.assertIn(test_loop.COPY_RULE, self.lines)
        self.assertNotIn(test_loop.RATCHET_RULE, self.lines)
        self.assertIn("a check that runs less cannot stand in for the suite", test_loop.COPY_RULE)
        self.assertTrue(test_loop.COPY_RULE.startswith("Added by ShipLoop: "))   # the list's own marker


class TapCountRouteTests(unittest.TestCase):
    """Plain TAP through ShipLoop's own gate (``test_loop.verify``, ``step_proof``), the route the 2026-11-14 Grok chat
    trial's check took: its regression row printed ``1..9`` and nine native points and was refused as uncounted.  Each test
    submits a real command (`cat tap.txt`) to the gate rather than asserting the reader's words."""

    COMMAND = "cat tap.txt"
    TAP = ROOT / "test/fixtures/shiploop-tap"

    def setUp(self) -> None:
        isolated = mock.patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        base = fixture_directory(self, "shiploop-tap-route-").resolve()
        self.repo, self.root = base / "repo", base / "run"
        self.repo.mkdir()
        self.root.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "loop@example.invalid")
        git(self.repo, "config", "user.name", "Loop Test")
        (self.repo / "a.py").write_text("x = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "base")
        self.use([{"command": self.COMMAND, "suite": "regression", "min_tests": 3}])

    def use(self, rows: list) -> None:
        self.state = {"repo": str(self.repo), "accepted": {"P1": dict(DONE, test_commands=rows)},
                      "history": [{"stage": "step-plan", "workitem": "W1", "action": "P1", "outcome": "done"}]}

    def points(self, number: int, failing: int = 0) -> None:
        lines = ["1.." + str(number)] + [("not ok " if n > number - failing else "ok ") + str(n) + " WidgetTest.case" + str(n)
                                         for n in range(1, number + 1)]
        (self.repo / "tap.txt").write_text("\n".join(lines) + "\n")

    def run_stage(self, action: str, stage: str, *, count: bool = True) -> str:
        writes, refusal = test_loop.verify(self.root, self.state, "W1", action, stage, count=count)
        for relative, text in writes.items():
            store.atomic_write_text(self.root / relative, text)
        if not refusal and count:
            self.state["history"].append({"stage": stage, "workitem": "W1", "action": action, "outcome": "done"})
        return " ".join(refusal.split())

    def recorded(self, action: str, number: int = 1) -> dict:
        return store.read_record(self.root / test_loop.verify_path(action, number))["runs"][0]

    def test_the_trials_native_output_is_counted_where_it_was_refused_as_uncounted(self):
        shutil.copy(self.TAP / "apex-pass-9.tap", self.repo / "tap.txt")
        self.assertEqual(self.run_stage("A1", "test"), "")
        self.assertEqual(self.recorded("A1")["counts"], {"ran": 9, "failed": 0, "runners": ["tap"]})
        # Output no reader can read keeps the uncounted refusal: the reader adds TAP, it guesses nothing.
        (self.repo / "tap.txt").write_text("all good\n")
        self.assertIn("could not read how many tests it ran", self.run_stage("A2", "test"))

    def test_the_accepted_count_becomes_the_floor_and_eight_is_refused_by_the_floor_alone(self):
        """``min_tests`` is 3, so only the floor the first counted run set can refuse a rerun of 8 points."""
        self.points(9)
        self.assertEqual(self.run_stage("A1", "test"), "")
        self.points(8)
        refusal = self.run_stage("A2", "document")
        self.assertIn("ran fewer tests than its floor (at least 9: an earlier run of this command that ShipLoop accepted "
                      "for this item) (tap reported 8 run, 0 failed).", refusal)
        self.assertEqual((self.recorded("A2")["status"], self.recorded("A2")["accepted_ran"]), ("too-few-tests", 9))
        self.points(9)
        self.assertEqual(self.run_stage("A2", "document"), "")  # restored

    def test_a_base_run_count_seeds_the_floor(self):
        store.write_record(self.root / test_loop.base_path("A1", 1), {"passed": True, "runs": [
            {"command": self.COMMAND, "suite": "regression", "status": "counted",
             "counts": {"ran": 9, "failed": 0, "runners": ["tap"]}}]})
        self.points(8)
        self.assertIn("ran fewer tests than its floor (at least 9: 9 on the base)", self.run_stage("A1", "test"))

    def test_a_stream_longer_than_the_kept_tail_is_counted_whole(self):
        self.points(300)
        self.assertEqual(self.run_stage("A1", "test"), "")
        run = self.recorded("A1")
        self.assertEqual(run["counts"]["ran"], 300)
        self.assertTrue(run["stdout"].startswith("[... "), "the record keeps only the tail; the judge read it all")

    def test_failures_and_an_empty_plan_are_refused_at_exit_zero(self):
        self.points(9, failing=2)
        self.run_stage("A1", "test")
        self.assertEqual((self.recorded("A1")["status"], self.recorded("A1")["counts"]["failed"]), ("failed", 2))
        (self.repo / "tap.txt").write_text("1..0\n")
        self.run_stage("A2", "test")
        self.assertEqual(self.recorded("A2")["status"], "no-tests")

    def test_a_check_judges_the_stream_as_a_counted_run_does(self):
        self.points(9)
        self.assertEqual(self.run_stage("A1", "document", count=False), "")
        checked = store.read_record(self.root / test_loop.check_path("A1"))["runs"][0]
        self.assertEqual(self.run_stage("B1", "document"), "")
        self.assertEqual((checked["status"], checked["counts"]), (self.recorded("B1")["status"], self.recorded("B1")["counts"]))

    def test_complete_after_a_passing_check_takes_the_checks_counted_run(self):
        self.points(9)
        self.assertEqual(self.run_stage("A1", "document", count=False), "")
        with mock.patch.object(test_loop.lint, "run_argv") as runner:
            self.assertEqual(self.run_stage("A1", "document"), "")
            runner.assert_not_called()
        record = store.read_record(self.root / test_loop.verify_path("A1", 1))
        self.assertEqual(record["reused"]["path"], test_loop.check_path("A1"))
        self.assertEqual(record["runs"][0]["counts"], {"ran": 9, "failed": 0, "runners": ["tap"]})

    def test_a_v1_check_reruns_and_is_refused_by_the_current_tap_count(self):
        """A v1 pass on the same tree reruns under v2; nine fresh TAP points cannot satisfy min_tests=40.
        The stored old-reader receipt is preserved rather than rejudged from its output tail."""
        rows = [{"command": self.COMMAND, "suite": "focused", "ids": ["WidgetTest.case1"], "min_tests": 40}]
        self.use(rows)
        self.points(9)
        path = self.root / test_loop.check_path("A1")
        store.write_record(path, {
            "schema": "shiploop-test-loop/v1", "action": "A1", "stage": "document", "work_item": "W1", "passed": True,
            "disposition": "passed", "counted": False, "commands": rows,
            "trees": [test_loop._tree(self.root, self.repo)],
            "runs": [{**rows[0], "exit": 0, "status": "passed", "counts": None, "ids_missing": [], "stdout": "", "stderr": ""}]})
        original = path.read_bytes()
        with mock.patch.object(test_loop.lint, "run_argv", wraps=test_loop.lint.run_argv) as runner:
            self.assertIn("ran fewer tests than the step plan requires (at least 40)", self.run_stage("A1", "document"))
            runner.assert_called_once()
        record = store.read_record(self.root / test_loop.verify_path("A1", 1))
        self.assertEqual(record["schema"], "shiploop-test-loop/v2")
        self.assertFalse(record["passed"])
        self.assertEqual(record["runs"][0]["status"], "too-few-tests")
        self.assertEqual(record["runs"][0]["counts"], {"ran": 9, "failed": 0, "runners": ["tap"]})
        self.assertNotIn("reused", record)
        self.assertEqual(path.read_bytes(), original)

    def test_a_step_proof_is_judged_from_its_stream(self):
        proof = ({"id": "S1"}, {"command": self.COMMAND, "suite": "check"})
        with mock.patch.object(test_loop, "step_command", return_value=proof):
            (self.repo / "tap.txt").write_text("1..0\n")
            writes, refusal, _summary = test_loop.step_proof(self.root, self.state, "W1", "I1")
            self.assertTrue(refusal)
            self.assertEqual(store.loads(next(iter(writes.values())))["runs"][0]["status"], "no-tests")
            self.points(9)
            writes, refusal, _summary = test_loop.step_proof(self.root, self.state, "W1", "I2")
            self.assertEqual(refusal, "")
            self.assertEqual(store.loads(next(iter(writes.values())))["runs"][0]["counts"]["runners"], ["tap"])


class UnavailableExecutionTests(unittest.TestCase):
    """A command that never reached a verdict refuses its stage without blaming the product.

    Each case writes its own record through the real ``verify``, so the recorded
    disposition and the refusal text are checked together.
    """

    def state(self, repo: Path, *commands: str) -> dict:
        """A state whose INNER step plan and both OUTER sources record the same commands.

        The outer verify stages take their commands from ``system-test-author``
        and ``release-plan``, not from the step plan, so every VERIFY_STAGES
        case needs all three seeded.
        """
        rows = [{"command": command, "suite": "focused"} for command in commands]
        regression = [dict(row, suite="regression") for row in rows]
        return {"repo": str(repo),
                "history": [{"stage": "step-plan", "workitem": "W1", "action": "S1", "outcome": "done"},
                            {"stage": "system-test-author", "workitem": None, "action": "S2",
                             "outcome": "done"},
                            {"stage": "release-plan", "workitem": None, "action": "S3", "outcome": "done"}],
                "accepted": {"S1": dict(DONE, test_commands=rows),
                             "S2": dict(DONE, system_commands=regression),
                             "S3": dict(DONE, consumer_checks=regression)}}

    def record(self, writes: dict, number: int = 1) -> dict:
        return store.loads(writes["tests/A1-verify" + str(number) + ".md"])

    def test_a_command_that_cannot_start_is_recorded_as_error_not_as_a_test_failure(self):
        def explode(*_args, **_kwargs):
            raise OSError("no such interpreter")

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            writes, refusal = test_loop.verify(root, self.state(root, "pytest -q"), "W1", "A1", "test",
                                               runner=explode)
            record = self.record(writes)
            for relative, text in writes.items():
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                (root / relative).write_text(text)
            self.assertEqual(test_loop.refused_runs(root, "A1"), 0)
        self.assertEqual(record["runs"][0]["status"], "error")
        self.assertEqual(record["disposition"], "could-not-run")
        self.assertFalse(record["passed"])
        self.assertIn("could not start", refusal)
        self.assertIn("says nothing about the product", refusal)

    def assert_unavailable(self, root: Path, stage: str, **kwargs) -> str:
        """Run one attempt that cannot reach a verdict; return its refusal text."""
        writes, refusal = test_loop.verify(root, self.state(root, "sleep 5"), "W1", "A1", stage, **kwargs)
        record = self.record(writes, test_loop._verify_count(root, "A1") + 1)
        self.assertEqual(record["disposition"], "could-not-run")
        for relative, text in writes.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_text(text)
        return refusal

    def test_unavailable_attempts_never_count_as_refused_runs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for _attempt in range(14):
                refusal = self.assert_unavailable(root, "test", command_timeout=0.2)
                self.assertIn("does not count as a refused run", refusal)
                self.assertEqual(test_loop.refused_runs(root, "A1"), 0)
            # No gate closes, so ShipLoop still runs the commands.
            self.assertNotIn("no longer accepted", refusal)

    def test_an_always_unavailable_command_is_given_routes_out_not_a_dead_end(self):
        """The gate cannot fire on could-not-run attempts, so the packet must name the exits.

        Otherwise a command that always hangs loops forever: it can never pass,
        its own hang is run-fixable so `blocked` would be illegal, and the
        refusal cap it would need to reach the stage's remedy never advances.
        """
        for stage, remedy in (("test", "send-back"), ("system-test", "add-work")):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                _writes, refusal = test_loop.verify(root, self.state(root, "sleep 5"), "W1", "A1", stage,
                                                    command_timeout=0.2)
                self.assertIn("is yours to fix here and is not a blocker", refusal)
                self.assertIn("report " + remedy + " rather than retrying it", refusal)
                self.assertIn("blocked only for what the user, an access grant or an outside dependency",
                              refusal)
                self.assertNotIn("step plan's command", refusal)  # outer stages have no step plan

    def test_a_real_failure_beside_a_timeout_is_still_a_product_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            writes, refusal = test_loop.verify(root, self.state(root, "false", "sleep 5"), "W1", "A1",
                                               "test", command_timeout=0.2)
            record = self.record(writes)
            for relative, text in writes.items():
                (root / relative).parent.mkdir(parents=True, exist_ok=True)
                (root / relative).write_text(text)
            self.assertEqual(test_loop.refused_runs(root, "A1"), 1)
        self.assertEqual(record["disposition"], "failed")
        self.assertIn("Refused runs for this action so far: 1 (base, candidate and mutation runs together)", refusal)
        self.assertNotIn("does not count as a refused run", refusal)

    def test_twelve_refused_runs_still_run_the_commands_and_name_the_remedy_its_stage_allows(self):
        """No count of refused runs stops a stage (owner 2026-10-24): after twelve (one more than the old cap of 11) a
        passing tree is accepted, and a failing one is still judged and names the stage's own remedy."""
        for stage in test_loop.VERIFY_STAGES:
            expected = "add-work" if stage_spec.STAGE_SPEC[stage].phase == "outer" else "send-back"  # S1.5
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "tests").mkdir()
                for number in range(1, 13):
                    store.write_record(root / test_loop.verify_path("A1", number),
                                       {"schema": test_loop.SCHEMA, "passed": False, "disposition": "failed",
                                        "runs": [{"status": "failed"}]})
                writes, refusal = test_loop.verify(root, self.state(root, "printf 'Ran 1 test in 0.001s\\n\\nOK\\n'"), "W1", "A1", stage)
                self.assertTrue(writes)  # the commands ran
                self.assertEqual(refusal, "")
                writes, refusal = test_loop.verify(root, self.state(root, "false"), "W1", "A1", stage)
                self.assertTrue(writes)
                self.assertIn("Refused runs for this action so far: 13", refusal)
                self.assertIn("(" + expected + ")", refusal)
                self.assertNotIn("no longer accepted", refusal)
                self.assertIn(expected, stage_spec.STAGE_SPEC[stage].outcomes)

    def test_a_label_that_is_not_a_graph_stage_has_no_remedy_and_does_not_raise(self):
        """`verify` is also called with the navigator's `end-of-work review` gate label.

        It is not in STAGE_SPEC, so looking its outcomes up by subscript raised
        KeyError and broke the gate (caught by shiploop-improve-changes, not by
        this file's own stages).
        """
        self.assertEqual(test_loop._remedy("end-of-work review"), "")
        self.assertEqual(test_loop._remedy_sentence("end-of-work review"),
                         "keep fixing until every command passes (no count of refused runs stops this action)")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            commands = [{"command": "false", "suite": "regression"}]
            writes, refusal = test_loop.verify(root, self.state(root, "false"), "", "A1",
                                               "end-of-work review", commands=commands)
            self.assertIn("tests/A1-verify1.md", writes)
            self.assertIn("end-of-work review is not done", refusal)
            # A failing run is fixable, so the text never offers blocked as where a failure ends.
            self.assertNotIn("reports blocked", refusal)
            self.assertIn("Refused runs for this action so far: 1 (base, candidate and mutation runs together); if they "
                          "keep coming, keep fixing until every command passes", refusal)
            # No remedy outcome is named for something that is not a graph stage.
            self.assertNotIn("send-back", refusal)
            self.assertNotIn("add-work", refusal)

    def test_an_uncounted_command_names_the_exit_its_stage_has(self):
        """The outer stages cannot edit a recorded command: they are told send-back and suite check, naming the recorder."""
        pipeline = [{"command": "echo ok | grep -q ok", "suite": "focused"}]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for stage, source, field in (("system-test", "system-test-author", "system_commands"),
                                         ("release-verify", "release-plan", "consumer_checks")):
                with self.subTest(stage=stage):
                    _writes, refusal = test_loop.verify(root, self.state(root, "true"), "", "A-" + stage, stage,
                                                        commands=pipeline)
                    self.assertIn(source + " recorded this command and " + stage + " cannot edit it", refusal)
                    self.assertIn("belongs in suite `check`, judged by its exit code", refusal)
                    self.assertIn("Report outcome send-back now, naming this command so " + source
                                  + " fixes it or records it as suite check in " + field + ".", refusal)
                    self.assertNotIn("Give the command ids", refusal)
                    self.assertNotIn("Fix the code so every command passes", refusal)
                    self.assertIn("Report send-back as named above, not done", refusal)
            # A stage that does not take commands from an outer recorder keeps the ids-and-flag reply, plus check.
            for stage in ("test", "document", "end-of-work review"):
                with self.subTest(stage=stage):
                    _writes, refusal = test_loop.verify(root, self.state(root, "true"), "", "A-" + stage, stage,
                                                        commands=pipeline)
                    self.assertIn("Give the command ids and a runner flag that prints test names", refusal)
                    self.assertIn("for a command that is not a test runner, record it as suite `check`", refusal)
                    self.assertNotIn("Report outcome add-work now", refusal)
                    self.assertNotIn("Report outcome send-back now", refusal)
            # One counted failure beside an uncounted command at system-test: outer stage never edits product code.
            both = [*pipeline, {"command": "echo '=== 1 failed in 0.01s ==='; exit 1", "suite": "focused"}]
            _writes, refusal = test_loop.verify(root, self.state(root, "true"), "", "A-both", "system-test",
                                                commands=both)
            self.assertIn("Report outcome send-back now", refusal)
            self.assertIn("Report add-work for a product defect or send-back to system-test-author", refusal)
            self.assertNotIn("Fix the code so every command passes", refusal)
            self.assertNotIn("Report send-back as named above, not done", refusal)

    def test_the_rerun_packet_names_its_own_stage_remedy(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = self.state(root, "true")
            self.assertIn("the item goes back to its step plan (send-back)",
                          "\n".join(test_loop.rerun_lines(root, state, "W1", "document")))
            outer = "\n".join(test_loop.rerun_lines(root, state, "W1", "system-test"))
            self.assertIn("the outer loop takes corrective work items (add-work)", outer)
            self.assertNotIn("step plan (send-back)", outer)

    def test_the_rerun_packet_names_where_its_commands_were_recorded(self):
        """The outer stages have no step plan: their commands come from system-test-author and release-plan."""
        with tempfile.TemporaryDirectory() as temp:
            state = self.state(Path(temp), "true")
            for stage, source in (("system-test", "system-test-author"), ("release-verify", "release-plan")):
                with self.subTest(stage=stage):
                    packet = "\n".join(test_loop.rerun_lines(Path(temp), state, "W1", stage))
                    self.assertIn("runs every test command " + source + " recorded from", packet)
            # Document reruns what its own edits could affect, out of the commands its step's test stage ran (2b-4b).
            packet = "\n".join(test_loop.rerun_lines(Path(temp), state, "W1", "document"))
            self.assertIn("reruns what your edits since this stage began could affect, out of the commands its step's "
                          "test stage ran", packet)
            self.assertNotIn("the step plan recorded",
                             "\n".join(test_loop.rerun_lines(Path(temp), state, "W1", "system-test")))

    def test_the_release_verify_packet_names_where_its_commands_run(self):
        """Batch 1008, B3: the packet says where the recorded consumer checks run, computed afresh at each render."""
        returned = {"kind": "fast-forward-merge", "tree": "a" * 40, "head": "b" * 40, "ahead": False,
                    "source": "/src/repo", "receipt": "/ws/return-receipt.md", "plan": "/ws/return-plan.md",
                    "copy": "/ws/consumer-check"}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "run"
            state = dict(self.state(Path(temp), "true"), execution_mode="navigator-worktree")
            with mock.patch.object(test_loop.workspace, "returned_result", return_value=returned):
                packet = "\n".join(test_loop.rerun_lines(root, state, "", "release-verify"))
            self.assertIn("runs every test command release-plan recorded from a clean copy of the result returned to "
                          "/src/repo (fast-forward-merge at " + "b" * 12 + "; receipt /ws/return-receipt.md), made "
                          "fresh at /ws/consumer-check on each done and refuses unless each passes", packet)
            self.assertIn("the copy holds exactly the returned tree", packet)
            with mock.patch.object(test_loop.workspace, "returned_result", return_value=None):
                packet = "\n".join(test_loop.rerun_lines(root, state, "", "release-verify"))
            self.assertIn("recorded from the work area " + temp, packet)
            self.assertIn("do not observe the user's checkout", packet)
            self.assertNotIn("cannot return", packet, "the release-verify duty says it; one statement per packet")
            with mock.patch.object(test_loop.workspace, "returned_result",
                                   side_effect=test_loop.workspace.WorkspaceError("receipt unreadable")):
                packet = "\n".join(test_loop.rerun_lines(root, state, "", "release-verify"))  # never raises
            self.assertIn("not currently known", packet)
            self.assertIn("receipt unreadable", packet)
            # an in-place run, and every stage but release-verify, keep the text they always had
            inplace = self.state(Path(temp), "true")
            self.assertIn("recorded from " + temp + " and refuses", "\n".join(
                test_loop.rerun_lines(root, inplace, "", "release-verify")))
            for stage in ("system-test", "document"):
                with mock.patch.object(test_loop.workspace, "returned_result", return_value=returned) as read:
                    text = "\n".join(test_loop.rerun_lines(root, dict(state, execution_mode="navigator-worktree"),
                                                              "W1", stage))
                self.assertIn(" from " + temp + " and refuses", text)
                read.assert_not_called()

    def test_release_verify_in_place_run_still_runs_in_the_checkout_and_records_it(self):
        """GUARD (the cwd half passes on the unchanged tree): an in-place run never touches a workspace."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "marker.txt").write_text("here\n")
            state = self.state(root, "test -f marker.txt")
            with mock.patch.object(test_loop.workspace, "returned_result",
                                   side_effect=AssertionError("an in-place run reads no workspace")):
                writes, refusal = test_loop.verify(root, state, "", "A-rv", "release-verify")
            record = store.loads(writes["tests/A-rv-verify1.md"])
        self.assertEqual(refusal, "")
        self.assertEqual(record["cwd"], str(root))
        self.assertEqual(record["observed"], {"where": "in-place"})

    def test_the_handoff_packet_carries_where_release_verify_ran(self):
        """A cleared handoff model cannot read a record nothing points to, so the script renders the line."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = self.state(root, "true")
            self.assertEqual(test_loop.observed_lines(root, state), [])  # release-verify not accepted yet: nothing to report
            state["history"].append({"stage": "release-verify", "workitem": None, "action": "A-rv", "outcome": "done"})
            (root / "tests").mkdir()
            record = {"schema": test_loop.SCHEMA, "passed": True, "runs": [], "disposition": "passed"}
            for observed, expected in (
                    ({"where": "work-area", "reason": "no completed return is recorded"},
                     "ran in the work area " + temp + ". No completed return was recorded then, so they did not "
                     "observe the user's checkout: list that as a limit."),
                    ({"where": "returned-result", "kind": "fast-forward-merge", "head": "c" * 40, "source": "/src/repo",
                      "receipt": "/ws/return-receipt.md", "copy": "/ws/consumer-check"},
                     "ran in a clean copy of the result returned to /src/repo (fast-forward-merge at " + "c" * 12),
                    ({"where": "in-place"}, "ran in " + temp + ".")):
                with self.subTest(where=observed["where"]):
                    (root / "tests" / "A-rv-verify1.md").write_text(store.dumps(dict(record, observed=observed), "t"))
                    lines = test_loop.observed_lines(root, state)
                    self.assertEqual(len(lines), 1)
                    self.assertIn("Consumer checks (release-verify) " + expected, lines[0])
                    self.assertIn("Record: " + str(root / "tests" / "A-rv-verify1.md"), lines[0])

    def test_the_handoff_line_says_none_ran_when_release_plan_recorded_no_consumer_check(self):
        """No consumer check means no test record, so the line comes from the plan's own reason, not from a record."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = self.state(root, "true")
            state["accepted"]["S3"] = dict(DONE, consumer_checks=[], consumer_checks_na="A static page; nothing to run.")
            state["history"].append({"stage": "release-verify", "workitem": None, "action": "A-rv", "outcome": "done"})
            self.assertEqual(test_loop.observed_lines(root, state),
                             ["Consumer checks (release-verify) did not run: release-plan recorded no consumer check "
                              "(A static page; nothing to run)."])

    # -- slow commands with no stage budget, and records written before the disposition field ---

    class Clock:
        """A fake clock the runner advances, so a run can take a long time in no real time."""

        now = 0.0

        def __call__(self) -> float:
            return self.now

    def test_slow_commands_all_run_with_no_stage_budget(self):
        """Five commands that each pass in 500 s (2500 s, over the old 1800 s budget): every one runs and passes."""
        clock = self.Clock()

        def passes_slowly(*_args, **_kwargs):
            clock.now += 500.0
            return "passed", 0, b"Ran 1 test in 0.001s\nOK\n", b""

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = self.state(root, *("true " + str(number) for number in range(5)))
            writes, refusal = test_loop.verify(root, state, "W1", "A1", "test", runner=passes_slowly, clock=clock)
            record = self.record(writes)
        self.assertEqual(refusal, "")
        self.assertEqual([run["status"] for run in record["runs"]], ["passed"] * 5)
        self.assertEqual(record["disposition"], "passed")

    def test_a_timeout_text_at_the_test_stage_names_the_items_own_code_test_or_fixture(self):
        """test-red, which fixed only the tests, is gone; the test stage may fix the product, so a hang there is the
        item's own code, test or fixture to fix."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            _writes, refusal = test_loop.verify(root, self.state(root, "sleep 5"), "W1", "A2", "test",
                                                command_timeout=0.2)
        self.assertIn("because of this item's own code, test or fixture is yours to fix", refusal)
        self.assertNotIn("(not the product code)", refusal)

    def test_a_record_written_before_the_disposition_field_counts_as_a_failure(self):
        """Old records meant a failed run; reading one as could-not-run would open the remedy for old runs."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            legacy = {"schema": test_loop.SCHEMA, "passed": False, "runs": [{"status": "timeout"}]}
            for number in range(1, 13):
                store.write_record(root / test_loop.verify_path("A1", number), dict(legacy))
                self.assertEqual(test_loop.refused_runs(root, "A1"), number)
                self.assertFalse(test_loop.latest_attempt_could_not_run(root, "A1"))
            self.assertFalse(test_loop.remedy_open(root, "A1"))  # no count of failures opens the remedy (no run caps)

    def test_a_skipped_gate_record_is_neither_a_refused_run_nor_a_could_not_run_attempt(self):
        """TD-3: a gate that did nothing says `disposition: skipped` and keeps `passed: true`, so every reader behaves as it
        did when the same record said `passed`: it is not a refused run, it is not an attempt that could not run, it does
        not open the remedy, and a passed base record with no runs is still the base the floor reads."""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            skipped = {"passed": True, "disposition": "skipped", "skipped": "no item base was recorded", "runs": []}
            store.write_record(root / test_loop.base_path("A1", 1), dict(skipped, schema=test_loop.BASE_SCHEMA, attempt=1))
            store.write_record(root / test_loop.mutation_path("A1", 1), dict(skipped, schema=mutation.SCHEMA, attempt=2))
            self.assertEqual(test_loop.refused_runs(root, "A1"), 0)
            self.assertFalse(test_loop.latest_attempt_could_not_run(root, "A1"))
            self.assertFalse(test_loop.remedy_open(root, "A1"))
            self.assertEqual(test_loop._latest_base(root, "A1", passed=True)["disposition"], "skipped")
            # A refused candidate counts once, and a skipped record after it neither undoes the count nor opens the remedy.
            store.write_record(root / test_loop.verify_path("A1", 1),
                               {"schema": test_loop.SCHEMA, "passed": False, "disposition": "failed", "attempt": 3,
                                "runs": [{"status": "failed"}]})
            store.write_record(root / test_loop.mutation_path("A1", 2), dict(skipped, schema=mutation.SCHEMA, attempt=4))
            self.assertEqual(test_loop.refused_runs(root, "A1"), 1)
            self.assertFalse(test_loop.latest_attempt_could_not_run(root, "A1"))
            self.assertFalse(test_loop.remedy_open(root, "A1"))

    def test_only_the_latest_record_decides_whether_the_run_could_not_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            self.assertFalse(test_loop.latest_attempt_could_not_run(root, "A1"))
            self.assertFalse(test_loop.remedy_open(root, "A1"))
            for number, (passed, disposition) in enumerate(
                    ((False, "could-not-run"), (False, "failed"), (False, "could-not-run")), 1):
                store.write_record(root / test_loop.verify_path("A1", number),
                                   {"schema": test_loop.SCHEMA, "passed": passed, "disposition": disposition,
                                    "runs": []})
                expected = disposition == "could-not-run"
                self.assertEqual(test_loop.latest_attempt_could_not_run(root, "A1"), expected, number)
                self.assertEqual(test_loop.remedy_open(root, "A1"), expected, number)
            self.assertEqual(test_loop.refused_runs(root, "A1"), 1)  # only the failed one counts


class MaskedZeroExitFailureTests(unittest.TestCase):
    """R08/T37: a wrapper that reports exit zero must not let the judge call a reporter-recognised failure
    ``passed``.  Reproduces the committed-source probe at
    docs/shiploop-implement-prompt-audit-evidence/probe-judge-zero-exit.py."""

    OUTPUT = "test_config.py::test_value[CASE-1] FAILED\n================ 1 failed in 0.01s ================\n"

    def test_a_focused_command_reporting_a_failed_id_is_failed_even_at_exit_zero(self):
        row = {"command": "wrapped-test", "suite": "focused", "ids": ["CASE-1"]}
        verdict = test_loop.judge(row, 0, self.OUTPUT)
        self.assertEqual(verdict["status"], "failed")
        self.assertEqual(verdict["counts"], {"ran": 1, "failed": 1, "runners": ["pytest"]})
        self.assertEqual(verdict["ids_missing"], [])  # the ID is shown, just not passing

    def test_a_check_command_reporting_a_failed_tally_is_failed_even_at_exit_zero(self):
        row = {"command": "wrapped-test", "suite": "check"}
        verdict = test_loop.judge(row, 0, self.OUTPUT)
        self.assertEqual(verdict["status"], "failed")

    def test_a_nonzero_exit_with_the_same_output_was_already_failed(self):
        """GUARD: the masked-failure path only ever changes an exit-zero verdict."""
        row = {"command": "wrapped-test", "suite": "focused", "ids": ["CASE-1"]}
        self.assertEqual(test_loop.judge(row, 1, self.OUTPUT)["status"], "failed")

    def test_a_passing_test_whose_own_id_contains_the_word_failed_still_passes(self):
        """A crude text search for FAILED would misjudge this; the fix reads the reporter's own pass/fail marks."""
        output = "test_config.py::test_verify_FAILED_status PASSED\n1 passed in 0.01s\n"
        row = {"command": "wrapped-test", "suite": "focused", "ids": ["test_verify_FAILED_status"]}
        verdict = test_loop.judge(row, 0, output)
        self.assertEqual(verdict["status"], "passed")
        self.assertEqual(verdict["counts"], {"ran": 1, "failed": 0, "runners": ["pytest"]})

    def test_a_missing_id_still_reports_ids_missing_over_a_masked_failure_elsewhere(self):
        """A truly missing ID keeps its own, more specific refusal; it is not swallowed by the new failed status."""
        row = {"command": "wrapped-test", "suite": "focused", "ids": ["CASE-1", "CASE-9"]}
        self.assertEqual(test_loop.judge(row, 0, self.OUTPUT)["status"], "ids-missing")

    def test_a_base_run_with_no_ids_reporting_a_failed_tally_is_red_even_at_exit_zero(self):
        """Review finding: _judge_base's no-ids path had the identical masking bug as judge()'s, in the sibling
        function that judges a command on the item's base.  A masked failure there must still be ``red`` (the
        base correctly failed), not ``passes-on-base`` (which would wrongly say the test does not detect the
        change)."""
        row = {"command": "wrapped-test", "suite": "focused"}
        verdict = test_loop._judge_base(row, 0, self.OUTPUT, [], [], [])
        self.assertEqual(verdict["status"], "red")

    def test_a_base_run_with_no_ids_and_a_clean_pass_is_still_passes_on_base(self):
        """GUARD: the masked-failure path only ever changes an exit-zero verdict with a real failure in the tally."""
        row = {"command": "wrapped-test", "suite": "focused"}
        clean = "test_config.py::test_value[CASE-1] PASSED\n================ 1 passed in 0.01s ================\n"
        self.assertEqual(test_loop._judge_base(row, 0, clean, [], [], [])["status"], "passes-on-base")
        self.assertEqual(test_loop._judge_base(row, 1, self.OUTPUT, [], [], [])["status"], "red")

    def test_the_refusal_for_a_masked_failure_names_the_tally_instead_of_the_contradictory_exit_0(self):
        """Review finding: _explain() had no branch for a failed/exit-0 run and fell through to the bare
        ``exit 0``, which reads as success and drops the runner's own tally."""
        row = {"command": "wrapped-test", "suite": "check", "exit": 0}
        run = dict(row, **test_loop.judge(row, 0, self.OUTPUT))
        flat = " ".join(test_loop._explain(run, "test").split())
        self.assertNotEqual(flat, "exit 0")
        self.assertIn("exited 0", flat)
        self.assertIn("(pytest reported 1 run, 1 failed)", flat)
        self.assertIn("swallowed", flat)

    def test_a_nonzero_exit_failure_still_gets_the_bare_exit_code_fallback(self):
        """GUARD: the new _explain() branch is scoped to exit 0; the pinned ``-> exit 1`` wording elsewhere in this
        file for a genuinely nonzero exit must not change."""
        row = {"command": "wrapped-test", "suite": "focused", "ids": ["CASE-1"], "exit": 1}
        run = dict(row, **test_loop.judge(row, 1, self.OUTPUT))
        self.assertEqual(test_loop._explain(run, "test"), "exit 1")


class RefusedRunTallyTests(unittest.TestCase):
    """TD-10 (owner rule 7, plan decision N3), amended 2026-10-24 (no run caps): no text the model reads promises a
    refused-run stop, and the count shows only above zero.  CAP is a tally far above any old cap: a run refused that
    often still runs its commands."""

    CAP = 4242
    REFUSED = range(0, 13)
    TALLY = "Refused runs for this action so far: {n} (base, candidate and mutation runs together)"

    @staticmethod
    def state(repo: Path, *commands: str) -> dict:
        return UnavailableExecutionTests.state(None, repo, *commands)

    @staticmethod
    def seed(root: Path, refused: int, action: str = "A1") -> None:
        """``refused`` candidate records the product failed, as earlier refused submissions left them."""
        (root / "tests").mkdir(parents=True, exist_ok=True)
        for number in range(1, refused + 1):
            store.write_record(root / test_loop.verify_path(action, number),
                               {"schema": test_loop.SCHEMA, "passed": False, "disposition": "failed",
                                "runs": [{"status": "failed"}]})

    def refusal_texts(self, root: Path, refused: int) -> dict:
        """Every refusal that carries the tally, for a run already refused ``refused`` times."""
        texts: dict[str, str] = {}
        for action in ("A1", "A2", "A3", "A4", "A5"):  # one action per refusal, each already refused ``refused`` times
            self.seed(root, refused, action)
        failing = self.state(root, "false")
        # verify, the product-failure tail (an inner stage) and the uncounted-command tail (an outer stage).
        _writes, texts["verify: product failure"] = test_loop.verify(root, failing, "W1", "A1", "test")
        pipeline = [{"command": "echo ok | grep -q ok", "suite": "focused"}]
        _writes, texts["verify: uncounted outer command"] = test_loop.verify(
            root, self.state(root, "true"), "", "A2", "system-test", commands=pipeline)
        # base_check, both tails: the base run itself is stubbed, since only the tail is under test.
        record = {"disposition": "failed", "passed": False, "runs": [{"status": "passes-on-base"}]}
        with mock.patch.object(test_loop, "check_result_fields"), \
                mock.patch.object(test_loop, "_base_run", return_value=(record, "ShipLoop base run: refused")):
            with self.assertRaises(test_loop.TestLoopError) as caught:
                test_loop.base_check(root, failing, "W1", "A5", None)
        texts["base_check: product failure"] = str(caught.exception)
        unrun = dict(record, disposition="could-not-run", runs=[{"status": "timeout"}])
        with mock.patch.object(test_loop, "check_result_fields"), \
                mock.patch.object(test_loop, "_base_run", return_value=(unrun, "ShipLoop base run: refused")):
            with self.assertRaises(test_loop.TestLoopError) as caught:
                test_loop.base_check(root, failing, "W1", "A3", None)
        texts["base_check: could not run"] = str(caught.exception)
        # The two sentences verify also builds from, called directly with the tally they were given.
        texts["_place_reply"] = test_loop._place_reply("test", refused)
        texts["_unavailable_sentence"] = test_loop._unavailable_sentence("test", refused, 600.0)
        # The mutation check refuses a test that kills nothing: its tail is the third tally.
        survivor = {"file": "calc.py", "line": 2, "column": 11, "operator": "arith", "original": " + ",
                    "replacement": " - ", "status": "survived", "seconds": 0.0}
        mutated = {"schema": mutation.SCHEMA, "stage": "test", "work_item": "W1", "mutants": [survivor], "killed": 0,
                   "survived": 1, "not_run": 0}
        with mock.patch.object(mutation, "_check", return_value=mutated):
            with self.assertRaises(test_loop.TestLoopError) as caught:
                mutation.mutation_check(root, failing, "W1", "A4")
        texts["mutation_check"] = str(caught.exception)
        return texts

    def test_no_refusal_and_no_packet_line_promises_a_stop_at_any_count_from_zero_to_twelve(self):
        for refused in self.REFUSED:
            with self.subTest(refused=refused), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                self.seed(root, refused)
                state = self.state(root, "true")
                packet = "\n".join(test_loop.loop_lines(root, state, "W1", "A1", "test", cli="shiploop"))
                reruns = "\n".join(test_loop.rerun_lines(root, state, "W1", "document")
                                   + test_loop.rerun_lines(root, state, "", "system-test"))
                texts = {"test packet": packet, "rerun list": reruns, **self.refusal_texts(root, refused)}
                for name, text in texts.items():
                    self.assertTrue(text.strip(), name)
                    self.assertNotIn("no longer accepted", text, name + " promises a refused-run stop")

    def test_the_test_packet_prints_no_refused_runs_line_at_zero_and_the_count_above_zero(self):
        for refused in self.REFUSED:
            with self.subTest(refused=refused), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                self.seed(root, refused)
                lines = test_loop.loop_lines(root, self.state(root, "true"), "W1", "A1", "test", cli="shiploop")
                tallies = [line for line in lines if line.startswith("Refused runs")]
                if refused == 0:
                    self.assertEqual(tallies, [])
                    self.assertNotIn("times out", "\n".join(lines))
                else:
                    self.assertEqual(len(tallies), 1)
                    self.assertTrue(tallies[0].startswith(self.TALLY.format(n=refused) + "; if they keep coming, "))
                    self.assertIn("A run that times out or cannot start refuses without counting.", tallies[0])

    def test_every_refusal_names_the_count_so_far_and_counts_the_refusal_it_is(self):
        for refused in (0, 1, 5, 12):
            with self.subTest(refused=refused), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                self.seed(root, refused)
                texts = self.refusal_texts(root, refused)
                for name in ("verify: product failure", "base_check: product failure", "mutation_check"):
                    self.assertIn(self.TALLY.format(n=refused + 1) + "; if they keep coming, the item goes back to its "
                                  "step plan (send-back).", texts[name], name)
                self.assertIn(self.TALLY.format(n=refused + 1) + "; send-back does not wait for them.",
                              texts["verify: uncounted outer command"])
                for name in ("_place_reply", "_unavailable_sentence", "base_check: could not run"):
                    clause = "does not count as a refused run" + (" (refused so far: " + str(refused) + ")" if refused else "")
                    self.assertIn(clause, texts[name], name)

    def test_the_route_out_is_kept_without_a_number_and_no_count_stops_the_action(self):
        self.assertEqual(test_loop.refused_note(3, "test"), self.TALLY.format(n=3)
                         + "; if they keep coming, the item goes back to its step plan (send-back).")
        self.assertEqual(test_loop.refused_note(3, "system-test"), self.TALLY.format(n=3)
                         + "; if they keep coming, the outer loop takes corrective work items (add-work).")
        self.assertIn("if they keep coming, keep fixing until every command passes (no count of refused runs stops "
                      "this action).", test_loop.refused_note(1, "end-of-work review"))
        # No stop exists (owner 2026-10-24): a run refused CAP times still runs its commands and accepts a pass.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.seed(root, self.CAP)
            writes, refusal = test_loop.verify(root, self.state(root, "printf 'Ran 1 test in 0.001s\\n\\nOK\\n'"), "W1", "A1", "test")
            self.assertTrue(writes)
            self.assertEqual(refusal, "")



class InlineStyleAndManifestMutationTests(unittest.TestCase):
    """D-MUTATION-INLINE-STYLE-AND-MANIFESTS: markup <style> CSS blocks and declarative package manifests stay out of
    mutation sampling while inline <script> logic and path-classes.json test gating remain active."""

    def test_candidates_masks_markup_style_blocks_and_preserves_inline_scripts_and_positions(self) -> None:
        html = (
            "<!doctype html>\n"
            "<html>\n"
            "<head>\n"
            "  <style type=\"text/css\">\n"
            "    body { margin: 0 auto; font-weight: 700; opacity: 1; }\n"
            "    .flag { z-index: 10; }\n"
            "  </style>\n"
            "</head>\n"
            "<body>\n"
            "  <!-- <style> body { margin: 0; } </style> -->\n"
            "  <script>\n"
            "    const tag = \"<style> margin: 0; </style>\";\n"
            "    function add(a, b) { return a + b; }\n"
            "    const ok = true;\n"
            "  </script>\n"
            "  <style>p{padding:0}</style><script>const total = 1 + 2;</script>\n"
            "</body>\n"
            "</html>\n"
        )
        all_lines = list(range(1, len(html.splitlines()) + 1))
        for ext in (".html", ".htm", ".xhtml", ".svg", ".vue", ".svelte"):
            with self.subTest(ext=ext):
                found = mutation.candidates(html, all_lines, path="ui/view" + ext)
                self.assertEqual([(row["line"], row["original"]) for row in found],
                                 [(13, " + "), (14, "true"), (16, "1"), (16, " + "), (16, "2")])
                for row in found:
                    raw_line = html.splitlines()[row["line"] - 1]
                    start = row["column"] - 1
                    self.assertEqual(raw_line[start:start + len(row["original"])], row["original"])
                    self.assertEqual(row["mutated"],
                                     raw_line[:start] + row["replacement"] + raw_line[start + len(row["original"]):])
        # Same-line <style> before <script> keeps <style> intact in the mutated line.
        same_line = [row for row in mutation.candidates(html, [16], path="ui/view.html") if row["line"] == 16]
        self.assertTrue(all(row["mutated"].startswith("  <style>p{padding:0}</style><script>") for row in same_line))
        # Non-markup files keep backward-compatible scanning without path or with .js/.py path.
        js = "const html = '<style>margin: 0;</style>';\nconst n = 1 + 2;\n"
        self.assertEqual([(row["line"], row["original"]) for row in mutation.candidates(js, [1, 2], path="app.js")],
                         [(2, "1"), (2, " + "), (2, "2")])
        self.assertEqual([(row["line"], row["original"]) for row in mutation.candidates(js, [1, 2])],
                         [(2, "1"), (2, " + "), (2, "2")])

    def test_embedded_executable_scripts_inside_code_strings_are_mutated_safely(self) -> None:
        server_js = (
            "const re = /<script\\b[^>]*>/i;\n"
            "function page(title, limit) {\n"
            "  return `<title>${title || `Game ${limit}`}</title>\n"
            "  <script type=\"application/json\">{\"count\": 1, \"ok\": true}</script>\n"
            "  <script src=\"/app.js\">const skip = 1 + 2;</script>\n"
            "  <script type=\"text/template\">x == 1</script>\n"
            "  <script>\n"
            "    board.innerHTML = \\`<div>\\${limit}</div>\\`;\n"
            "    const ok = a === b;\n"
            "    if (score > 0 && true) { return score + 1; }\n"
            "  </script>`;\n"
            "}\n"
        )
        all_lines = list(range(1, len(server_js.splitlines()) + 1))
        found = mutation.candidates(server_js, all_lines, path="server.js")
        self.assertEqual(
            mutation._embedded_script_candidates(server_js, server_js.splitlines(), {1, 4, 5, 6}),
            [],
        )
        self.assertEqual(
            [(r["line"], r["original"]) for r in found],
            [(9, "==="), (10, ">"), (10, "0"), (10, "true"), (10, " + "), (10, "1")],
        )
        # Escaped inner string literals, non-JS script blocks, regexes, and nested template interpolations stay untouched.
        for r in found:
            raw_line = server_js.splitlines()[r["line"] - 1]
            start = r["column"] - 1
            self.assertEqual(r["mutated"], raw_line[:start] + r["replacement"] + raw_line[start + len(r["original"]):])

        py_src = (
            "def render(limit):\n"
            "    return f\"\"\"<script>\n"
            "const cap = {limit};\n"
            "function ok(x) {{ return x <= cap; }}\n"
            "</script>\"\"\"\n"
        )
        py_found = mutation.candidates(py_src, [1, 2, 3, 4, 5], path="app.py")
        self.assertEqual([(r["line"], r["original"]) for r in py_found], [(4, "<=")])

    def test_mutation_check_excludes_package_manifests_and_inline_styles_while_keeping_test_gating(self) -> None:
        self.assertEqual(item_scope.classify("package.json"), "code")
        self.assertEqual(item_scope.classify("pyproject.toml"), "code")
        self.assertTrue(item_scope.behavioural(["package.json"]))
        self.assertTrue(item_scope.behavioural(["pyproject.toml"]))

        isolated = mock.patch.dict(os.environ, {"PYTHONDONTWRITEBYTECODE": "1",
                                                "GIT_CONFIG_NOSYSTEM": "1",
                                                "GIT_CONFIG_GLOBAL": os.devnull})
        isolated.start()
        self.addCleanup(isolated.stop)
        base = fixture_directory(self, "shiploop-manifest-style-mutation-").resolve()
        repo, run_dir = base / "repo", base / "run"
        repo.mkdir()
        run_dir.mkdir()
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "mut@example.invalid")
        git(repo, "config", "user.name", "Mutation Test")
        (repo / "README.md").write_text("# Demo\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")

        # Capture item base at prepare/W1.
        import shiploop_lint as lint
        for relative, text in lint.capture_base(run_dir, repo, "W1").items():
            store.atomic_write_text(run_dir / relative, text)

        (repo / "package.json").write_text('{\n  "name": "demo",\n  "private": true,\n  "version": "1.0.0"\n}\n')
        (repo / "pyproject.toml").write_text('[project]\nname = "demo"\nrequires-python = ">=3.11"\n')
        (repo / "config.json").write_text('{\n  "enabled": true,\n  "retries": 2\n}\n')
        (repo / "page.html").write_text(
            "<html>\n<style>\n  body { margin: 0 auto; font-weight: 700; }\n</style>\n"
            "<script>\n  function sum(a, b) { return a + b; }\n</script>\n</html>\n"
        )
        (repo / "test_app.py").write_text(
            "import json, pathlib, unittest\n\n"
            "class AppTests(unittest.TestCase):\n"
            "    def test_behavior(self):\n"
            "        cfg = json.loads(pathlib.Path('config.json').read_text())\n"
            "        self.assertTrue(cfg['enabled'])\n"
            "        self.assertEqual(cfg['retries'], 2)\n"
            "        html = pathlib.Path('page.html').read_text()\n"
            "        self.assertIn('a + b', html)\n"
        )
        state = {
            "repo": str(repo),
            "history": [{"stage": "step-plan", "workitem": "W1", "action": "P1", "outcome": "done"}],
            "accepted": {"P1": dict(DONE, test_commands=[
                {"command": "python3 -m unittest -v test_app", "suite": "focused", "ids": ["test_behavior"]},
            ])},
        }
        lines = test_loop.mutation_check(run_dir, state, "W1", "T1")
        self.assertTrue(lines and lines[0].startswith("mutation: "), lines)
        record = store.read_record(run_dir / test_loop.mutation_path("T1", 1))
        self.assertEqual(sorted(record["product_files"]), ["config.json", "page.html"])
        self.assertNotIn("package.json", record["product_files"])
        self.assertNotIn("pyproject.toml", record["product_files"])
        self.assertTrue(record["passed"])
        self.assertGreater(record["killed"], 0)
        page_mutants = [m for m in record["mutants"] if m["file"] == "page.html"]
        self.assertTrue(page_mutants)
        self.assertTrue(all(m["line"] == 6 for m in page_mutants), page_mutants)

        # Manifest + inline-<style>-only item skips mutation cleanly rather than sampling CSS/manifest declarations.
        (repo / "config.json").unlink()
        (repo / "page.html").write_text("<html>\n<style>\n  body { margin: 0 auto; font-weight: 700; }\n</style>\n</html>\n")
        (repo / "test_app.py").write_text(
            "import unittest\n\nclass AppTests(unittest.TestCase):\n"
            "    def test_behavior(self):\n        self.assertTrue(True)\n"
        )
        skip_lines = test_loop.mutation_check(run_dir, state, "W1", "T2")
        self.assertEqual(skip_lines, ["mutation: skipped (no mutants: no changed product line matched an operator)"])
        skip_record = store.read_record(run_dir / test_loop.mutation_path("T2", 1))
        self.assertEqual(skip_record["disposition"], "skipped")
        self.assertTrue(skip_record["passed"])


class FixtureCleanupTests(unittest.TestCase):
    """The fixture teardown that CI once failed on (``remove_tree``)."""

    def test_a_directory_that_gains_an_entry_during_removal_is_removed_on_the_next_attempt(self) -> None:
        base = Path(tempfile.mkdtemp(prefix="shiploop-cleanup-test-"))
        self.addCleanup(shutil.rmtree, base, True)
        (base / "objects").mkdir()
        real, calls = shutil.rmtree, []

        def fails_once(path, *args, **kwargs):
            calls.append(path)
            if len(calls) == 1:
                raise OSError(errno.ENOTEMPTY, "Directory not empty", str(path))
            return real(path, *args, **kwargs)

        with mock.patch.object(shutil, "rmtree", fails_once), mock.patch.object(time, "sleep") as slept:
            remove_tree(base)
        self.assertEqual(len(calls), 2)
        self.assertFalse(base.exists())
        slept.assert_called_once()

    def test_a_directory_that_keeps_failing_raises_the_last_error_after_the_attempts(self) -> None:
        failure = OSError(errno.ENOTEMPTY, "Directory not empty")
        with mock.patch.object(shutil, "rmtree", side_effect=failure) as rmtree, mock.patch.object(time, "sleep"):
            with self.assertRaises(OSError) as raised:
                remove_tree(Path("/nonexistent/fixture"), attempts=3)
        self.assertEqual(rmtree.call_count, 3)
        self.assertEqual(raised.exception.errno, errno.ENOTEMPTY)

    def test_a_directory_that_is_already_gone_is_not_an_error(self) -> None:
        remove_tree(Path(tempfile.gettempdir()) / "shiploop-cleanup-never-made")

    def test_a_fixture_directory_is_removed_when_its_test_ends(self) -> None:
        class Probe(unittest.TestCase):
            def runTest(self) -> None:
                self.made = fixture_directory(self, "shiploop-cleanup-probe-")
                (self.made / "file").write_text("x\n")

        probe, result = Probe(), unittest.TestResult()
        probe.run(result)
        self.assertTrue(result.wasSuccessful(), result.errors)
        self.assertFalse(probe.made.exists())


if __name__ == "__main__":
    unittest.main()
