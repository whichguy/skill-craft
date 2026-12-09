#!/usr/bin/env python3
"""A refusal names the exact way out, and the way out it names is accepted by the same gate.

Every test drives the real ShipLoop CLI.  A run is started with ``init`` and, where a test needs a later stage,
positioned there with the pure navigator and saved, so the CLI under test reads an ordinary run directory.
Nothing here asserts that a sentence exists on its own: each test submits what the packet or the refusal
printed, follows the correction the refusal names (derived from the refusal's own text, not from the test's
knowledge of it), submits the same command again and requires the gate to accept it.
"""

from __future__ import annotations

import concurrent.futures
import itertools
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import state_home

state_home.isolate()

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "shiploop" / "scripts"
CLI = SCRIPTS / "shiploop"
CARD = ROOT / "skills" / "improve" / "SKILL.md"
sys.path.insert(0, str(SCRIPTS))

import shiploop_item_scope as scope  # noqa: E402
import shiploop_knowledge_home as knowledge  # noqa: E402
import shiploop_loops as loops  # noqa: E402
import shiploop_navigator as nav  # noqa: E402
import shiploop_prompts as prompts  # noqa: E402
import shiploop_reference as reference  # noqa: E402
import shiploop_standalone_improve as standalone  # noqa: E402
import shiploop_status_hook as status_hook  # noqa: E402
import shiploop_store as store  # noqa: E402
import shiploop_test_loop as test_loop  # noqa: E402

sys.path.insert(0, str(ROOT / "test"))
from shiploop_loop_support import LoopBlock, finish_loop, with_receipt  # noqa: E402
from shiploop_packet_view import callback_argv, callback_line, callback_result_path, check_command  # noqa: E402
import shiploop_inner_fixture as inner_fixture  # noqa: E402
import shiploop_knowledge_support as knowledge_support  # noqa: E402

# Cites S1, the fixture prompts' one sentence: a done intake must (IN1).
DONE = {"outcome": "done", "summary": "Synthetic declaration for S1; no work executed."}
TRIVIAL = {"classification": "trivial", "exit_assessment": "satisfied", "continuation_assessment": "allowed",
           "evidence": "Nothing to change.", "handoff": "Nothing is open."}
BLOCKED_REPORT = {"classification": "unresolved", "exit_assessment": "unknown", "continuation_assessment": "blocked",
                  "evidence": "The item's goal cannot be reached as planned.", "handoff": "See the evidence."}
# The public graph, declared here and not read from the navigator, so a changed graph updates this test deliberately.
EXPECTED_STAGES = (
    "intake", "discovery", "research", "spec", "test-strategy", "plan", "prepare",
    "step-plan", "test-spec", "validate-existing", "implement", "test", "document", "reflect-and-revise",
    "system-test-author", "system-test", "product-acceptance", "release-plan", "release-check", "release",
    "release-verify", "operations", "handoff",
)
# What the accepted plans record, so the stages after them have real commands to run.  The focused command fails
# until implement has created built.txt, which is the red-then-green the test stage expects (ShipLoop's base run sees
# TC-1 fail, the candidate run sees it pass).  It prints a verbose-unittest listing so ShipLoop reads TC-1's outcome.
# A test program, not a file guard (run-5 batch F2 refuses a focused command that starts with one): it checks the file
# itself and prints a unittest-style result line for TC-1.
FOCUSED = ("python3 -c \"import os, sys; ok = os.path.exists('built.txt'); "
           "print('test_built (TC-1) ... ' + ('ok' if ok else 'FAIL')); print(); print('Ran 1 test in 0.001s'); print(); "
           "print('OK' if ok else 'FAILED (failures=1)'); sys.exit(0 if ok else 1)\"")
STEP_PLAN = {"paths": ["built.txt"], "steps": [{"id": "S1", "task": "Create built.txt", "deps": [],
                                               "criteria": ["C1"], "proof": "test -f built.txt", "skills": []}],
             "criteria": [{"id": "C1", "text": "built.txt exists", "confirm": "executed"}],
             "test_commands": [{"command": FOCUSED, "suite": "focused", "ids": ["TC-1"], "criteria": ["C1"]},
                               {"command": "test -f built.txt", "suite": "regression"},
                               {"command": "true", "suite": "check"}],
             "expectations": [{"id": "E1", "state": "absent", "statement": "built.txt does not exist yet.",
                               "steps": ["S1"], "paths": ["built.txt"], "check": "test ! -e built.txt"}]}
SKILL_NONE = {"decision": "none", "reason": "Synthetic fixture: no procedure repeated."}
# The consumer contract's hand-off fields (2026-10-11): TC-1's case (its requirement R-1 has an entry in the living spec
# the fixture writes, LIVING_SPEC), the open-item lists, and release-verify's lessons.
TEST_CASES = [{"id": "TC-1", "criterion": "C1", "requirement": "R-1", "oracle": "the focused command lists TC-1 ok",
               "red": "built.txt is missing on the base", "green": "built.txt exists after the change"}]
LESSONS = {"learned": "Synthetic fixture: nothing learned.", "considerations": "none", "open_next": "none"}
LIVING_SPEC = "# Spec\n\n## Requirements\n\n- R-1: built.txt exists.\n"
RESULTS = {
    # The test layers (run-5 batch F1, F3): one part of the code, tested at the unit layer on the checkout.
    "test-strategy": {"test_layers": [{"code": "built.txt writer", "layer": "unit", "harness": "sh",
                                       "status": "available", "reason": "the repository runs shell checks"}],
                      "targets": []},
    "step-plan": dict(STEP_PLAN, follows=[]),
    "test-spec": {"test_cases": TEST_CASES, "assumptions": []},
    # An inline step's notes (build plan S3.2): ShipLoop writes them into the step's commit.
    "implement": {"learned": ["none"], "decisions": ["none"]},
    # A step's reflection (design T §9.1 2b-3): what it changed in each living file, and the open items it found.
    "document": {"knowledge": {"spec": "none: no clause changed", "architecture": "none: no decision",
                               "environment": "none: no new command"}, "assumptions": []},
    "reflect-and-revise": {"skill": SKILL_NONE, "assumptions": []},
    "system-test-author": {"system_commands": [{"command": "true", "suite": "check"}], "assumptions": []},
    "system-test": {"assumptions": []},
    "release-plan": {"consumer_checks": [{"command": "true", "suite": "check"}],
                     "consumer_entry": {"how": "open built.txt", "sources": ["built.txt"]}, "assumptions": []},
    "release-verify": {"assumptions": [], "lessons": LESSONS},
}
# The hand-off fields an inner loop stage's template leaves to its result-shape block (navigator.HANDOFF_SHAPES).
HANDOFF_KEYS = ("follows", "test_cases", "not_covered", "assumptions", "lessons")

# Request outcomes no executed check observed, as product-acceptance lists them: one reported at the handoff, one at the
# stage whose external effect it gates.  Their requirement, R-1, is not primary in these runs (the spec result the
# positioning accepts lists none), so a stated reason stands in for a passed test (run-5 batch F6).
UNVERIFIED_ENTRY = {"outcome": "the exported file opens in the customer's reader", "requirement": "R-1",
                    "reason": "this host has no copy of that reader",
                    "lower_layer_check": "no unit or component test can open the reader; TC-1 checks the file exists",
                    "settle": "open the exported file in the reader and report what shows",
                    "owner": "the user", "due_stage": "handoff"}
UNVERIFIED_EARLY = dict(UNVERIFIED_ENTRY, outcome="the deployed page loads for a signed-in user",
                        reason="no sign-in is available to this run", due_stage="release-check")
# A choice the spec made that the request does not settle (shiploop_defaults), stated by the fixture's R-1.
DEFAULT_ENTRY = {"requirement": "R-1", "question": "Which file does the build write?", "default": "built.txt.",
                 "alternative": "A name the caller passes, which every caller would then have to give.",
                 "why": "The repository's check reads built.txt."}
OPEN_ASSUMPTION = {"id": "A1", "assumption": "the export is checked by file tests only", "disposition": "open",
                   "settle": "open the export in the reader", "reason": "no reader here", "due_item": "W1"}


def write_block(path: Path, value: object, *, loop: bool = True) -> None:
    """Write a result file: Markdown whose one shiploop-state fence holds the JSON.

    At an INNER stage a done or send-back result first runs the stage's Until Loop through the real runtime (done ends
    it satisfied, send-back stops it blocked) and cites the receipt, as the printed template does; ``loop=False`` writes
    the value as given, for the tests of the loop refusal itself.
    """
    if loop and isinstance(value, dict) and value.get("outcome") in ("done", "send-back") and path.parent.name == "inbox":
        run = path.parent.parent
        if (run / "state.md").is_file() and loops.cursor(store.read_record(run / "state.md")) is not None:
            receipt = finish_loop(run, outcome="done" if value["outcome"] == "done" else "blocked")
            value = with_receipt(value, receipt)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# ShipLoop navigator result\n\n```shiploop-state\n" + json.dumps(value, indent=2) + "\n```\n",
                    encoding="utf-8")


def read_block(path: Path) -> object:
    text = path.read_text(encoding="utf-8")
    return json.loads(text.split("```shiploop-state\n", 1)[1].split("\n```", 1)[0])


def printed_callback(head: str) -> tuple[str, Path, str]:
    """The first callback line of a producer head, the result path its label names, and the action id.

    The command has no ``--result`` (``complete`` reads ``RUN/inbox/<action>.md`` by default); the label names that path.
    """
    line = callback_line(head)
    command = line[line.index("): python3 ") + 3:]
    argv = callback_argv(head)
    assert not any(a.startswith("--result") for a in argv), argv
    action = next(a for a in argv if a.startswith("--action=")).split("=", 1)[1]
    return command, callback_result_path(head), action


def full_packet_text(head: str) -> str:
    """The whole packet: what ``emit`` printed, or the file a head's "Full packet:" line points at (over ENVELOPE_LIMIT)."""
    line = next((row for row in head.splitlines() if row.startswith("Full packet: ")), None)
    if line is None:
        return head
    return Path(line.removeprefix("Full packet: ").split(" - ", 1)[0]).read_text(encoding="utf-8")


class RealCliCase(unittest.TestCase):
    """A temporary repository, run directories and the real CLI."""

    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp(prefix="shiploop-callback-contract-")).resolve()
        self.addCleanup(self.remove_tree, self.base)
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1")
        self.evidence = self.base / "evidence.txt"
        self.evidence.write_text("a note this stage wrote\n")
        # Prepare's harness run (run-5 follow-up): the runner's own summary of one test, and beside it a page that shows
        # none, as run 5a's browser probe did.
        self.harness_output = self.base / "harness-run.txt"
        self.harness_output.write_text("test_writes_built_txt ... ok\n\nRan 1 test in 0.001s\n\nOK\n")
        (self.base / "probe.html").write_text("<p>PROBE_OK</p><p>This is not the code under test.</p>\n")
        self.counter = itertools.count(1)
        self.repo = self.make_repo()

    @staticmethod
    def remove_tree(path: Path) -> None:
        """Remove a run tree that ShipLoop's background progress observer may still be writing into.

        A command returns before that observer finishes (it writes progress.html and progress-observer.json into the
        run directory), so a plain removal can meet "Directory not empty"; retry until the tree is gone.
        """
        for _ in range(25):
            shutil.rmtree(path, ignore_errors=True)
            if not path.exists():
                return
            time.sleep(0.2)

    def make_repo(self) -> Path:
        """A one-commit repository of its own; every run gets one, so a stage's files never leak into another."""
        repo = self.base / f"repo{next(self.counter)}"
        repo.mkdir()
        for argv in (["init", "-q"], ["add", "."]):
            if argv[0] == "add":
                (repo / "a.txt").write_text("x\n")
            subprocess.run(["git", *argv], cwd=repo, env=self.env, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "init"],
                       cwd=repo, env=self.env, check=True, capture_output=True)
        return repo

    def run_argv(self, argv: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(argv, cwd=self.base, env=self.env, capture_output=True, text=True)

    def cli(self, *argv: str) -> subprocess.CompletedProcess:
        return self.run_argv([sys.executable, "-B", str(CLI), *argv])

    def run_printed(self, command: str) -> subprocess.CompletedProcess:
        """Run a command line exactly as a packet printed it."""
        return self.run_argv(shlex.split(command))

    @staticmethod
    def full_packet(head: str) -> str:
        """The whole packet, whitespace-flattened."""
        return " ".join(full_packet_text(head).split())

    def new_run(self, stage: str = "intake", *, entered: bool = False, flags: tuple[str, ...] = (),
                results: dict | None = None, **init: str) -> tuple[Path, str]:
        """A run positioned at ``stage``; returns its directory and the head the CLI prints there.

        ``entered`` positions the run one stage earlier and completes that stage through the CLI, so the files a
        transition writes (a loop's contract) exist, as they do in a real run.  ``flags`` are bare ``init`` flags
        (``--delivery-contract``); ``results`` adds fields, by stage, to the results the positioning accepts.
        """
        if entered:
            earlier = EXPECTED_STAGES[EXPECTED_STAGES.index(stage) - 1]
            run, head = self.new_run(earlier, flags=flags, results=results, **init)
            command, path, _ = printed_callback(head)
            if earlier == "implement":
                (self.repo_of(run) / "built.txt").write_text("hello\n")  # the work implement's step did
            write_block(path, self.fill_done(head))
            head = self.accepted(command)
            state = self.state(run)
            if state.get("active_improve") is not None:
                # implement's per-step Improve child (2026-10-10): its review is not under test here, so finish it with
                # the pure API and write the next action's loop contract with the function the CLI's transition uses.
                action = state["active_improve"]["action_id"]
                state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
                nav.save(run, state)
                for relative, text in loops.contract_writes(run, state).items():
                    (run / relative).parent.mkdir(parents=True, exist_ok=True)
                    (run / relative).write_text(text, encoding="utf-8")
                head = self.cli("next", "--run-dir", str(run)).stdout
            return run, head
        repo = self.repo = self.make_repo()
        run = self.base / ("run" + repo.name.removeprefix("repo"))
        started = self.cli("init", "--repo", str(repo), "--run-dir", str(run), "--prompt=add hello",
                           "--improve-skill", str(CARD), *flags, *(f"--{k}={v}" for k, v in init.items()))
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
        state = store.read_record(run / "state.md")
        if stage == "intake":
            return run, started.stdout
        while nav.current_stage(state) != stage:
            action, here = nav.current_action(state)["id"], nav.current_stage(state)
            if here == "implement":
                (repo / "built.txt").write_text("hello\n")  # the work the stage's step did
            if here == "release-verify":
                # The gate's own test record, which a real run has by handoff and the handoff packet reads.
                writes, _refusal = test_loop.verify(run, state, "", action, "release-verify")
                for relative, text in writes.items():
                    (run / relative).parent.mkdir(parents=True, exist_ok=True)
                    (run / relative).write_text(text, encoding="utf-8")
            state = nav.apply(state, action, {**DONE, **RESULTS.get(here, {}), **(results or {}).get(here, {})})
            if state.get("active_improve") is not None:
                state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
        nav.save(run, state)
        head = self.cli("next", "--run-dir", str(run))
        self.assertEqual(head.returncode, 0, head.stdout + head.stderr)
        return run, head.stdout

    def repo_of(self, run: Path) -> Path:
        """The repository a run from ``new_run`` works on (each run has its own)."""
        return self.base / ("repo" + run.name.removeprefix("run"))

    def field_values(self) -> dict:
        """The minimum real value of every stage-specific field a done template can print."""
        return {
            "work_items": [{"id": "W1", "title": "Build it", "follows": ["R-1"], "context": "All of it."}],
            "assumptions": [{"id": "A1", "assumption": "x holds", "disposition": "evidenced",
                             "evidence": [str(self.evidence)]}],
            "unverified": [],
            "settled": [],
            "follow_on": [],
            "break_checks": [],   # system-test-author's break proofs: this fixture's one system command is a plain check
            "primary": ["R-1"],   # the spec's primary requirements (run-5 batch F6); fill_done writes R-1's entry
            "defaults": [],       # the answers the spec chose for the requester: none in this fixture
            "needed_inputs": [],  # what discovery found the request depends on and the run cannot make: none here
            # Intake's key-question ledger (duty 9): every catalog category once, and one routed question.
            "question_categories": [{"id": f"K{n}", "applies": "no", "reason": "Synthetic fixture."} for n in range(1, 13)],
            "questions": [{"id": "Q1", "category": "K3", "question": "Which file name does the build write?",
                           "changes": "R-1's acceptance line", "route": "default", "default": "built.txt",
                           "blocks": "nothing: the default proceeds"}],
            "concerns": inner_fixture.no_concerns_map(["W1"]),
            "harness_runs": [{"code": "built.txt writer", "layer": "unit", "command": "sh test.sh",
                              "evidence": str(self.harness_output)}],
            **{key: value for result in RESULTS.values() for key, value in result.items()
               if key not in ("outcome", "summary", "assumptions")},
        }

    def fill_done(self, head: str) -> dict:
        """The printed done template with each placeholder replaced by real content, field by field."""
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        values, block = self.field_values(), {}
        for key in template:
            if key == "outcome":
                block[key] = "done"
            elif key == "headline":
                block[key] = "A step finished."
            elif key == "summary":
                block[key] = "What this stage established (S1)."   # a done intake cites the request's sentences (IN1)
            elif key == "evidence_refs":
                block[key] = [str(self.evidence)]
            else:
                self.assertIn(key, values, f"the template prints {key}: add its minimum real value to this test")
                block[key] = values[key]
        # Two templates omit a field their gate requires (reported; pinned by
        # test_each_inner_template_prints_every_field_its_gate_requires), so add the fixture's own value.
        if "steps" in block and "expectations" not in block:
            block["expectations"] = STEP_PLAN["expectations"]
        if "ShipLoop navigator | reflect-and-revise | " in head and "skill" not in block:
            block["skill"] = SKILL_NONE
        found = re.search(r"ShipLoop navigator \| ([a-z-]+) \| ", head)
        stage = found.group(1) if found else ""
        for key, value in RESULTS.get(stage, {}).items():
            if key in HANDOFF_KEYS and key not in block:
                block[key] = value
        focused: list = []
        if stage == "test-spec":
            # One case per focused ID of this run's step plan, naming R-1, which the living spec gets as an entry.
            path = printed_callback(head)[1]
            state = store.read_record(path.parent.parent / "state.md")
            _action, plan = test_loop._step_plan(state, state["work_items"][state["work_index"]]["id"])
            focused = [ident for row in plan.get("test_commands") or () if row.get("suite") == "focused"
                       for ident in row.get("ids") or ()]
            block["test_cases"] = [dict(TEST_CASES[0], id=ident) for ident in focused]
        if focused or stage in ("spec", "plan", "product-acceptance"):
            # The spec's primary list and an unverified row name R-1, so the living spec holds its entry (F6).
            state = store.read_record(printed_callback(head)[1].parent.parent / "state.md")
            living = Path(state["repo"]) / knowledge.HOME / "spec.md"
            if knowledge.entry_text(Path(state["repo"]), "R-1") is None:
                living.parent.mkdir(parents=True, exist_ok=True)
                living.write_text((living.read_text(encoding="utf-8") if living.is_file() else "") + LIVING_SPEC,
                                  encoding="utf-8")
        return block

    def state(self, run: Path) -> dict:
        return store.read_record(run / "state.md")

    def recorded(self, run: Path, action: str) -> dict:
        """The result the run holds for an action: accepted, or the seed of the Improve child it started."""
        state = self.state(run)
        return state["accepted"].get(action) or state["active_improve"]["seed_result"]

    def refused(self, command: str, run: Path) -> str:
        """Run a command that must be refused; the run's state file must not change."""
        before = (run / "state.md").read_bytes()
        result = self.run_printed(command)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual((run / "state.md").read_bytes(), before)
        return result.stdout + result.stderr

    def accepted(self, command: str) -> str:
        result = self.run_printed(command)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    @staticmethod
    def handoff_of(out: str) -> str:
        """The handoff file an Improve packet's first instruction names (the improve skill reads it)."""
        named = re.search(r"(?m)^ {7}" + re.escape(nav.IMPROVE_ARGUMENT_PREFIX) + r"(\S+)", out)
        assert named is not None, out
        return Path(named.group(1)).read_text(encoding="utf-8")

    def started_child(self, run: Path) -> tuple[Path, Path]:
        """The opening ShipLoop wrote and the receipt of the Improve child it started at the transition.

        Since 2026-10-11 the Improve stage is set up by the script: the producer's complete leaves a bound child with its
        opening, frozen contract and an active receipt, and the model neither writes the opening nor starts the child.
        """
        child = self.state(run)["active_improve"]
        return nav.improve_opening_path(child), standalone.receipt_path(child)

    def done_fields(self) -> dict:
        return {"outcome": "done", "summary": "What this step established (S1).", "headline": "A step was established.",
                "evidence_refs": [str(self.evidence)]}


class RefusalRouteTests(RealCliCase):
    """Each refusal names a correction; submitting it through the same command is accepted."""

    def test_a_wrapped_result_is_refused_with_the_unwrap_and_the_unwrapped_result_is_accepted(self) -> None:
        run, head = self.new_run()
        command, path, action = printed_callback(head)
        wrapped = {"action": action, "navigator_protocol_version": 4, "result": self.done_fields()}
        write_block(path, wrapped)
        reply = self.refused(command, run)
        self.assertIn("stored-record wrapper", reply)
        self.assertIn("run the same callback again", reply)
        # The correction is read from the reply: the keys it says to delete, and that "result" moves up.
        named = re.search(r"delete the keys ([^;]+);", reply).group(1).split(", ")
        self.assertEqual(sorted(named), sorted(wrapped))
        block = read_block(path)
        write_block(path, {**{k: v for k, v in block.items() if k not in named}, **block["result"]})
        self.assertIn("| discovery |", self.accepted(command))
        self.assertIn(action, self.state(run)["accepted"])

    def test_a_result_missing_summary_or_outcome_is_told_which_and_what_to_add(self) -> None:
        for missing, add in (("summary", '"summary": "<what this step established>"'),
                             ("outcome", '"outcome": "done"')):
            with self.subTest(missing=missing):
                run, head = self.new_run()
                command, path, _ = printed_callback(head)
                block = self.done_fields()
                del block[missing]
                write_block(path, block)
                reply = self.refused(command, run)
                self.assertIn(f'the result is missing "{missing}"', reply)
                self.assertNotIn(f'"{"outcome" if missing == "summary" else "summary"}" and', reply)
                self.assertIn("add " + add, reply)
                self.assertIn("run the same callback again", reply)
                block[missing] = "done" if missing == "outcome" else "What this step established (S1)."
                write_block(path, block)
                self.accepted(command)

    def test_a_result_file_that_does_not_parse_is_a_rejected_request_and_the_fixed_file_is_accepted(self) -> None:
        # A model-written file that is not a result block is a fault in the file, not lost state: the reply names
        # the file, the parser's reason and the same command to run again, and never the lost-state recovery text.
        try:
            json.loads('{"outcome": "done", "summary": "x",}')
        except ValueError as exc:
            comma_reason = exc.msg  # the parser's own wording differs by Python version; the reply quotes it
        bad = {
            "no fence": ('{"outcome": "done", "summary": "x"}\n', "found 0"),
            "trailing comma": ('```shiploop-state\n{"outcome": "done", "summary": "x",}\n```\n', comma_reason),
            "unterminated fence": ('```shiploop-state\n{"outcome": "done", "summary": "x"}\n',
                                   "unterminated shiploop-state fence"),
            "duplicate key": ('```shiploop-state\n{"outcome": "done", "summary": "x", "summary": "y"}\n```\n',
                              "duplicate JSON key"),
        }
        for label, (text, reason) in bad.items():
            with self.subTest(label):
                run, head = self.new_run()
                command, path, action = printed_callback(head)
                path.write_text(text, encoding="utf-8")
                reply = self.refused(command, run)
                self.assertIn(str(path), reply)
                self.assertIn(reason, reply)
                self.assertIn("fix the result file and run the same command again", reply)
                self.assertIn("the rejected request did not advance the graph", reply)
                self.assertNotIn("Request failure: no in-memory result", reply)
                self.assertNotIn("Durable cursor recovery", reply)
                write_block(path, self.done_fields())
                self.accepted(command)
                self.assertIn(action, self.state(run)["accepted"])

    def test_each_result_fault_the_checked_line_names_is_refused_and_the_corrected_result_is_accepted(self) -> None:
        # Guard, green before and after the Checked-by wording: every fault the line of a stage without a script-run
        # check names is a real refusal at that stage, and the corrected result is accepted by the same command. If a
        # gate is removed or renamed, the line would over-promise and this fails.
        cases = [
            ("an absolute evidence_refs path that does not exist", "intake",
             lambda block: {**block, "evidence_refs": [str(self.base / "no-such-note.md")]},
             "evidence_refs cite files that do not exist"),
            # The intake line names IN1 since 2026-10-31 (question-driven planning F11): it refused, unnamed, before.
            ("a summary that leaves a sentence of the request uncited", "intake",
             lambda block: {**block, "summary": "What this stage established."},
             "intake's summary cites no S1"),
            ("a key-question ledger that keeps a template placeholder", "intake",
             lambda block: {**block, "questions": [dict(nav.QUESTION_ROW)]},
             "still holds a template placeholder"),
            ("a step whose Proof runs a test file the item base lacks", "step-plan",
             lambda block: {**block, "steps": [dict(block["steps"][0], proof="node --test test/built.test.js")]},
             "which the item base does not have and no earlier step declares"),
            # Rule C (2026-11-01): the same line's "a Proof needing an unwritten test" covers a plain suite Proof whose
            # criterion only an unwritten test confirms.
            ("a plain suite Proof for a criterion an unwritten test confirms", "step-plan",
             lambda block: {**block, "criteria": [dict(block["criteria"][0], text="built.txt exists. Confirm by: node "
                                                       "--test test/built.test.js; pass when TC-1 passes")],
                            "steps": [dict(block["steps"][0], proof="npm test")]},
             "so this Proof cannot confirm C1"),
            ("an open assumption whose due_item is not in the plan", "plan",
             lambda block: {**block, "assumptions": [{"id": "A2", "assumption": "y holds", "disposition": "open",
                                                      "settle": "run y", "reason": "later", "due_item": "W9"}]},
             "is not a work item in this plan"),
            ("a criterion no test command names", "step-plan",
             lambda block: {**block, "criteria": [*block["criteria"], {"id": "C2", "text": "an unnamed criterion", "confirm": "executed"}],
                            "steps": [dict(block["steps"][0], criteria=["C1", "C2"])]},
             "every criterion needs a test command that confirms it"),
            ("an executed criterion whose only commands search text", "step-plan",
             lambda block: {**block, "test_commands": [
                 dict(row, command="grep -q TC-1 built.txt") if row.get("criteria") else row
                 for row in block["test_commands"]]},
             "every command naming them only searches text"),
            ("a focused command guarded by a file check", "step-plan",
             lambda block: {**block, "test_commands": [
                 dict(row, command="test -f built.txt && " + row["command"]) if row.get("suite") == "focused" else row
                 for row in block["test_commands"]]},
             "checks for a file or prints a path before its tests run"),
            ("an inspected criterion naming no unverified Test layers row", "step-plan",
             lambda block: {**block, "criteria": [dict(row, confirm="inspected", code="built.txt writer",
                                                       layer="unit") for row in block["criteria"]]},
             "are inspected, but name no test_layers row"),
            ("code with no unit or component row", "test-strategy",
             lambda block: {**block, "test_layers": [dict(row, layer="e2e") for row in block["test_layers"]]},
             "no unit or component row"),
            ("both test_layers and test_layers_na", "test-strategy",
             lambda block: {**block, "test_layers_na": "The run writes no code."},
             "never both"),
            ("a step whose dependency is a later step", "step-plan",
             lambda block: {**block, "steps": [{"id": "S1", "task": "first", "deps": ["S2"], "criteria": ["C1"],
                                                "proof": "test -f built.txt", "paths": ["built.txt"], "skills": []},
                                               {"id": "S2", "task": "second", "deps": [], "criteria": ["C1"],
                                                "proof": "test -f built.txt", "paths": ["built.txt"], "skills": []}],
                            "minimum_na": "The fixture's one regression command is its whole suite."},
             "step deps must name earlier steps"),
            ("no system_commands list", "system-test-author",
             lambda block: {k: v for k, v in block.items() if k != "system_commands"},
             "a done system-test-author result must list system_commands"),
            ("no consumer_checks list", "release-plan",
             lambda block: {k: v for k, v in block.items() if k != "consumer_checks"},
             "a done release-plan result must list consumer_checks"),
            ("a consumer_entry source that is not in the repository", "release-plan",
             lambda block: {**block, "consumer_entry": {"how": "open it", "sources": ["nowhere/missing.py"]}},
             "consumer_entry sources do not exist in the repository"),
            ("no defaults list", "spec",
             lambda block: {k: v for k, v in block.items() if k != "defaults"},
             "a done spec result lists defaults"),
            ("a default that keeps one template text", "spec",
             lambda block: {**block, "defaults": [dict(DEFAULT_ENTRY, why=nav.defaults.TEMPLATE_ROW["why"])]},
             "defaults[0].why still holds the template placeholder"),
            # Discovery's needed_inputs gate (shiploop_needed_inputs): the request "add hello" has one sentence, S1.
            ("no needed_inputs list", "discovery",
             lambda block: {k: v for k, v in block.items() if k != "needed_inputs"},
             "a done discovery result lists needed_inputs"),
            ("a needed_inputs row that is incomplete", "discovery",
             lambda block: {**block, "needed_inputs": [{"input": "An API key", "needed_by": ["S1"]}]},
             'needed_inputs row "An API key" lacks found'),
            ("a needed_inputs row that still holds a template placeholder", "discovery",
             lambda block: {**block, "needed_inputs": [dict(nav.needed_inputs.TEMPLATE_ROW)]},
             "needed_inputs[0]: input still holds the template placeholder"),
            ("a needed_by that names no sentence of RUN/request.md", "discovery",
             lambda block: {**block, "needed_inputs": [{"input": "An API key", "needed_by": ["S2"],
                                                        "found": "the environment variable named API_KEY"}]},
             "needed_by 'S2' is not a sentence of the request (S1..S1, RUN/request.md)"),
            ("a request_says that names no sentence of RUN/request.md", "discovery",
             lambda block: {**block, "needed_inputs": [{"input": "An API key", "needed_by": ["S1"], "found": "none",
                                                        "looked": "environment variable names", "without": "the "
                                                        "live check", "request_says": "S4"}]},
             "request_says 'S4' is not a sentence of the request (S1..S1, RUN/request.md)"),
            ("an input found nowhere that neither the request nor the user's reply settles", "discovery",
             lambda block: {**block, "needed_inputs": [{"input": "An API key", "needed_by": ["S1"], "found": "none",
                                                        "looked": "environment variable names",
                                                        "without": "the live check"}]},
             "Ask the user now for An API key: the request depends on it"),
            ("a default whose requirement has no entry in the living spec", "spec",
             lambda block: {**block, "defaults": [dict(DEFAULT_ENTRY, requirement="R-9")]},
             "defaults[0].requirement R-9 has no current entry in"),
            ("no unverified list", "product-acceptance",
             lambda block: {k: v for k, v in block.items() if k != "unverified"},
             "a done product-acceptance result must list unverified"),
            ("an unverified entry without an owner", "product-acceptance",
             lambda block: {**block, "unverified": [{key: value for key, value in UNVERIFIED_ENTRY.items()
                                                      if key != "owner"}]},
             "unverified[0] needs exactly outcome, requirement, reason, lower_layer_check, settle, owner, due_stage"),
            ("an unverified requirement that is not one R-<n>", "product-acceptance",
             lambda block: {**block, "unverified": [dict(UNVERIFIED_ENTRY, requirement="R-1 and R-2")]},
             "is not one requirement ID"),
            ("an unverified requirement with no entry in the living spec", "product-acceptance",
             lambda block: {**block, "unverified": [dict(UNVERIFIED_ENTRY, requirement="R-9")]},
             "unverified[0].requirement R-9 has no current entry in"),
            ("no primary list", "spec",
             lambda block: {k: v for k, v in block.items() if k != "primary"},
             "a done spec result lists primary"),
            ("a primary ID with no entry in the living spec", "spec",
             lambda block: {**block, "primary": ["R-1", "R-9"]},
             "primary names R-9, with no current entry in"),
            ("the primary template entry copied unchanged", "spec",
             lambda block: {**block, "primary": [nav.primary.PLACEHOLDER]},
             "primary still holds the template placeholder"),
            ("an unverified entry that keeps one template placeholder", "product-acceptance",
             lambda block: {**block, "unverified": [dict(UNVERIFIED_ENTRY, settle="<what the owner does and reports>")]},
             "unverified[0].settle is still a template placeholder"),
            ("an unverified entry whose field holds two placeholders", "product-acceptance",
             lambda block: {**block, "unverified": [dict(UNVERIFIED_ENTRY, owner="<who> or <who else>")]},
             "unverified[0].owner is still a template placeholder"),
            ("an unverified due stage that is not a later stage", "product-acceptance",
             lambda block: {**block, "unverified": [dict(UNVERIFIED_ENTRY, due_stage="system-test")]},
             "is not a later stage"),
        ]
        for label, stage, break_it, fragment in cases:
            with self.subTest(label):
                run, head = self.new_run(stage)
                command, path, action = printed_callback(head)
                good = self.fill_done(head)
                write_block(path, break_it(good))
                self.assertIn(fragment, self.refused(command, run))
                write_block(path, good)
                self.accept_after_the_knowledge_files(command, run)
                self.assertEqual(self.recorded(run, action)["outcome"], "done")
        with self.subTest("the unverified template row copied unchanged"):
            run, head = self.new_run("product-acceptance")
            command, path, action = printed_callback(head)
            template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
            self.assertEqual(len(template["unverified"]), 1)  # the head prints one example row to replace or delete
            write_block(path, dict(self.fill_done(head), unverified=template["unverified"]))
            self.assertIn("still a template placeholder", self.refused(command, run))
            write_block(path, dict(self.fill_done(head), unverified=[UNVERIFIED_ENTRY]))
            self.accepted(command)
            self.assertEqual(self.recorded(run, action)["unverified"], [UNVERIFIED_ENTRY])
        with self.subTest("the docs/shiploop files a close requires"):
            run, head = self.new_run("prepare")   # test-spec is no close since consumer contract 4b
            command, path, action = printed_callback(head)
            write_block(path, self.fill_done(head))
            reply = self.refused(command, run)
            self.assertIn("keeps this run's planning knowledge in the repository", reply)
            self.accept_after_the_knowledge_files(command, run)
            self.assertEqual(self.recorded(run, action)["outcome"], "done")

    def test_a_check_row_with_ids_is_refused_with_the_rule_the_packet_prints_and_the_row_without_them_is_accepted(self) -> None:
        # Packet review 2026-10-10, row 2: the refusal came 4+ times because only the template's focused row showed ids.
        rows = {"system-test-author": "system_commands", "release-plan": "consumer_checks"}
        for stage, field in rows.items():
            with self.subTest(stage):
                run, head = self.new_run(stage)
                command, path, action = printed_callback(head)
                self.assertIn("no ids or min_tests", self.full_packet(head))  # both duties say a check row has none
                good = self.fill_done(head)
                write_block(path, {**good, field: [{"command": "true", "suite": "check", "ids": ["TC-1"]}]})
                first = self.run_printed(command)  # a close asks for its knowledge files before it reads the result
                for named in re.findall(r"^- (/\S+)$", first.stdout + first.stderr, re.M):
                    Path(named).parent.mkdir(parents=True, exist_ok=True)
                    Path(named).write_text("What this file records.\n", encoding="utf-8")
                self.assertIn("a check command is judged by its exit code and takes no ids or min_tests",
                              self.refused(command, run))
                write_block(path, {**good, field: [{"command": "true", "suite": "check"}]})
                self.accept_after_the_knowledge_files(command, run)
                self.assertEqual(self.recorded(run, action)["outcome"], "done")

    def test_an_assumption_with_an_extra_key_is_refused_as_the_plan_packet_says_and_the_exact_fields_are_accepted(self) -> None:
        # Packet review 2026-10-10, row 11a: r2-checkers-sonnet was refused twice for a key the template does not print.
        run, head = self.new_run("plan")
        command, path, action = printed_callback(head)
        self.assertIn("with exactly the template's fields per disposition", self.full_packet(head))
        good = self.fill_done(head)
        row = good["assumptions"][0]
        self.assertEqual(row["disposition"], "evidenced")
        write_block(path, {**good, "assumptions": [{**row, "consumer": "W1"}]})
        self.assertIn("needs exactly evidence", self.refused(command, run))
        write_block(path, good)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")

    def accept_after_the_knowledge_files(self, command: str, run: Path) -> None:
        """Run ``command``; at a stage that closes the knowledge home, first write the files its refusal names."""
        result = self.run_printed(command)
        if result.returncode != 0:
            reply = result.stdout + result.stderr
            self.assertIn("keeps this run's planning knowledge in the repository", reply)
            for named in re.findall(r"^- (/\S+)$", reply, re.M):  # the files the refusal names, and nothing else
                Path(named).parent.mkdir(parents=True, exist_ok=True)
                Path(named).write_text("What this file records.\n", encoding="utf-8")
            self.accepted(command)

    def test_release_verify_names_its_knowledge_files_before_the_refusal_and_the_named_files_are_accepted(self) -> None:
        # release-verify runs the consumer checks and closes the knowledge home.  Its Checked-by line named only the
        # run, so its files were met first as a refusal in 4 runs (packet review 2026-10-10, P-rv-1).  The packet now says
        # it first; writing what it says is accepted in one go.  Since consumer contract 4c the close needs environment.md
        # alone: the lessons are a result field.
        run, head = self.new_run("release-verify")
        command, path, action = printed_callback(head)
        full = full_packet_text(head)
        checked = next(row for row in full.splitlines() if row.startswith("Checked by: "))
        self.assertIn("a KNOWLEDGE file this stage must have written, missing or empty", checked)
        # the run the line used to name alone, by its list and count (packet review 2026-10-17, F-14)
        self.assertIn("reruns the 1 command in release-plan's consumer_checks", checked)
        done = full[full.index("Done when"):full.index("Checked by: ")]
        for word in ("environment.md", "lessons"):
            self.assertIn(word, done)
        self.assertNotIn("outcome.md", full)
        write_block(path, self.fill_done(head))
        reply = self.refused(command, run)
        named = re.findall(r"^- (/\S+)$", reply, re.M)
        self.assertEqual(sorted(Path(file).name for file in named), ["environment.md"])
        for file in named:
            self.assertIn(Path(file).name, done)  # every file the refusal names was named before it
            Path(file).parent.mkdir(parents=True, exist_ok=True)
            Path(file).write_text("What this file records.\n", encoding="utf-8")
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")

    def git(self, repo: Path, *argv: str) -> str:
        return subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@example.invalid", "-c", "user.name=t", *argv],
                              env=self.env, check=True, capture_output=True, text=True).stdout

    def test_a_repository_whose_home_has_no_architecture_is_refused_at_prepare_and_the_file_it_names_is_accepted(self) -> None:
        # A home an earlier version committed has every file but architecture.md.  The next run meets one refusal, at
        # prepare, that names that file alone and says what it holds; writing exactly it is accepted by the same command.
        run, head = self.new_run("prepare")
        command, path, action = printed_callback(head)
        repo = self.repo_of(run)
        write_block(path, self.fill_done(head))
        listed = re.findall(r"^- (/\S+)$", self.refused(command, run), re.M)
        architecture = [named for named in listed if named.endswith("/docs/shiploop/architecture.md")]
        self.assertEqual(len(architecture), 1, listed)  # a first prepare asks for it with the rest
        for named in listed:
            if named not in architecture:
                Path(named).parent.mkdir(parents=True, exist_ok=True)
                Path(named).write_text("What this file records.\n", encoding="utf-8")
        self.git(repo, "add", "docs/shiploop")
        self.git(repo, "commit", "-qm", "an earlier run's home")
        reply = self.refused(command, run)
        self.assertEqual(reply.splitlines()[0], "ShipLoop navigator: Before prepare is done, write: " + architecture[0])
        self.assertEqual(re.findall(r"^- (/\S+)$", reply, re.M), architecture)
        self.assertIn("\narchitecture.md holds the stack (language, frameworks, dependencies and why)", reply)
        Path(architecture[0]).write_text("What this file records.\n", encoding="utf-8")  # exactly the file the refusal names
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")
        self.assertTrue(self.git(repo, "log", "-1", "--format=%s").strip().endswith("knowledge at prepare"))
        # The file the refusal named: nothing else rides in the commit (no feature list since consumer contract 4c).
        self.assertEqual(sorted(self.git(repo, "show", "--name-only", "--format=", "HEAD").split()),
                         ["docs/shiploop/architecture.md"])

    def accept_a_prepare_with_files(self, sectioned: bool) -> tuple:
        """A run at prepare whose refusal's files are written (with every named section, or as prose), then accepted.

        Returns the run, the accepted command's CLI result, and the action id.
        """
        run, head = self.new_run("prepare")
        command, path, action = printed_callback(head)
        repo = self.repo_of(run)
        write_block(path, self.fill_done(head))
        for named in re.findall(r"^- (/\S+)$", self.refused(command, run), re.M):
            file = Path(named)
            file.parent.mkdir(parents=True, exist_ok=True)
            living = file.parent == repo / knowledge.HOME and file.name in knowledge.SECTIONS
            file.write_text(knowledge_support.sections(file.name) if sectioned and living else "What this file records.\n",
                            encoding="utf-8")
        result = self.run_printed(command)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return run, result, action

    @staticmethod
    def named_in(line: str) -> list:
        """The headings a printed notice line names: the quoted words between the prefix and the first semicolon."""
        return re.findall(r"'([^']+)'", line[len(knowledge.NOTICE_PREFIX):].split(";", 1)[0])

    def test_a_close_whose_files_have_no_named_sections_is_accepted_and_prints_one_counted_line_per_file(self) -> None:
        # The notice is not a refusal: prose files that the refusal asked for are accepted by the same command, and the
        # lines are on stdout, each starting with the fixed prefix, the file's absolute path first.
        run, result, action = self.accept_a_prepare_with_files(sectioned=False)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")
        found = [row for row in result.stdout.splitlines() if row.startswith(knowledge.NOTICE_PREFIX)]
        self.assertEqual(len(found), len(knowledge.SECTIONS))
        self.assertEqual(found, knowledge.section_notices(self.state(run), "prepare"))
        self.assertEqual([row.split(" ")[3] for row in found],
                         [str(self.repo_of(run) / knowledge.HOME / name) for name in knowledge.SECTIONS])
        self.assertEqual([heading for row in found for heading in self.named_in(row)],
                         [heading for headings in knowledge.SECTIONS.values() for heading in headings])
        self.assertEqual("".join(row for row in result.stdout.splitlines(True) if row.startswith(knowledge.NOTICE_PREFIX)),
                         "".join(row + "\n" for row in found))
        self.assertEqual(result.stdout.count(knowledge.ARCHITECTURE_HOLDS), 1)
        self.assertNotIn(knowledge.NOTICE_PREFIX, result.stderr)
        self.assertTrue(self.git(self.repo_of(run), "log", "-1", "--format=%s").strip().endswith("knowledge at prepare"))

    def test_the_fix_a_notice_names_applied_to_its_file_silences_that_heading_and_only_that_heading(self) -> None:
        # The notice is no gate, so the way out is read from the printed line itself: the headings it names, the '## ' it says.
        run, result, action = self.accept_a_prepare_with_files(sectioned=False)
        printed = [row for row in result.stdout.splitlines() if row.startswith(knowledge.NOTICE_PREFIX)]
        line = next(row for row in printed if " " + str(self.repo_of(run) / knowledge.HOME / "environment.md") + " has " in row)
        self.assertIn("'Commands'", line.split(";", 1)[0])
        self.assertIn("add the heading if missing", line)
        file = Path(line.split(" ")[3])
        file.write_text(file.read_text(encoding="utf-8") + "\n## Commands\n\nnpm test\n", encoding="utf-8")
        again = knowledge.section_notices(self.state(run), "prepare")
        self.assertEqual(len(again), len(printed))
        self.assertEqual([row for row in again if row != again[printed.index(line)]], [row for row in printed if row != line])
        expected = [heading for heading in self.named_in(line) if heading != "Commands"]
        self.assertEqual(self.named_in(again[printed.index(line)]), expected)
        self.assertNotIn("'Commands'", again[printed.index(line)].split(";", 1)[0])

    def test_a_close_whose_environment_file_gained_a_stray_heading_is_accepted_and_prints_one_placement_line_once(self) -> None:
        # The placement notice (multipass plan D2) is no gate either: the same printed command accepts the close, commits the home
        # with the heading in it and prints one counted line after the commit, read against HEAD before it.
        run, head = self.new_run("prepare")
        command, path, action = printed_callback(head)
        repo = self.repo_of(run)
        write_block(path, self.fill_done(head))
        for named in re.findall(r"^- (/\S+)$", self.refused(command, run), re.M):
            file = Path(named)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(knowledge_support.sections(file.name) if file.name in knowledge.SECTIONS else "What this file records.\n",
                            encoding="utf-8")
        environment = repo / knowledge.HOME / "environment.md"
        environment.write_text(environment.read_text(encoding="utf-8") + "\n## Preparation\n\nPrepared on 2026-10-31.\n",
                               encoding="utf-8")
        result = self.run_printed(command)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")
        found = [row for row in result.stdout.splitlines() if row.startswith(knowledge.PLACEMENT_PREFIX)]
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith(knowledge.PLACEMENT_PREFIX + str(environment) + " gained new headings 'Preparation' "
                                            "that match no named section or repeat one (this stage is accepted); "), found[0])
        self.assertNotIn(knowledge.NOTICE_PREFIX, result.stdout)      # every named section is there: the section notice is silent
        self.assertNotIn(knowledge.PLACEMENT_PREFIX, result.stderr)
        self.assertIn("## Preparation", self.git(repo, "show", "HEAD:docs/shiploop/environment.md"))
        self.assertEqual(knowledge.placement_notices(self.state(run)), [])   # said once: HEAD holds the edit now

    def test_a_close_whose_files_have_every_named_section_is_accepted_and_prints_no_notice(self) -> None:
        run, result, action = self.accept_a_prepare_with_files(sectioned=True)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")
        self.assertNotIn(knowledge.NOTICE_PREFIX, result.stdout + result.stderr)

    def test_test_spec_with_validate_existing_recorded_after_it_is_no_close_and_prints_no_notice(self) -> None:
        # The common route: test-spec is accepted and, in the same call, the script records validate-existing (every
        # expectation matches).  test-spec is no close since consumer contract 4b (its cases are in state): it requires no
        # feature file, and a home of prose files prints no section notice.
        run, head = self.new_run("test-spec", **{"planning-review": "none"})
        command, path, action = printed_callback(head)
        repo, state = self.repo_of(run), self.state(run)
        home = repo / knowledge.HOME
        for name in knowledge.SECTIONS:
            (home / name).parent.mkdir(parents=True, exist_ok=True)
            (home / name).write_text("What this file records.\n", encoding="utf-8")
        write_block(path, self.fill_done(head))
        before = len(state["history"])
        result = self.run_printed(command)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = [(row["stage"], row["outcome"]) for row in self.state(run)["history"][before:]]
        self.assertEqual(rows, [("test-spec", "done"), ("validate-existing", "done")], "the route under test")
        self.assertNotIn(knowledge.NOTICE_PREFIX, result.stdout + result.stderr)

    def test_a_stage_that_is_no_close_prints_no_notice_although_a_file_lacks_its_sections(self) -> None:
        run, head = self.new_run("intake")
        command, path, action = printed_callback(head)
        home = self.repo_of(run) / knowledge.HOME
        home.mkdir(parents=True, exist_ok=True)
        (home / "environment.md").write_text("# Environment\n\nNode 22.\n", encoding="utf-8")
        write_block(path, self.fill_done(head))
        result = self.run_printed(command)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn(knowledge.NOTICE_PREFIX, result.stdout + result.stderr)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")

    def test_a_dropped_decision_id_is_refused_with_its_exit_on_line_1_and_the_exit_is_accepted(self) -> None:
        # A later run's prepare, on a repository whose home an earlier run committed with two decisions.  Line 1 is the
        # fix, the file and the command, with no ID list; the IDs follow on line 2.  The heading to use is read from the
        # refusal, not known by the test.
        run, head = self.new_run("prepare")
        command, path, action = printed_callback(head)
        repo = self.repo_of(run)
        write_block(path, self.fill_done(head))
        for named in re.findall(r"^- (/\S+)$", self.refused(command, run), re.M):
            Path(named).parent.mkdir(parents=True, exist_ok=True)
            Path(named).write_text("What this file records.\n", encoding="utf-8")
        architecture = repo / "docs/shiploop/architecture.md"
        architecture.write_text("# Architecture\n\nAD-1 In-memory board.\nAD-2 One module per concern.\n", encoding="utf-8")
        self.git(repo, "add", "docs/shiploop")
        self.git(repo, "commit", "-qm", "an earlier run's home")
        architecture.write_text("# Architecture\n\nAD-1 In-memory board.\n", encoding="utf-8")  # this run's version loses AD-2
        reply = self.refused(command, run)
        first = reply.splitlines()[0]
        # The template, not a column: where `cut -c1-250` falls depends on how long this machine's temporary directory is
        # (the knowledge suite tests the cut at the lengths of the real checkouts).
        self.assertEqual(first.replace(str(architecture), "<file>"),
                         "ShipLoop navigator: Restore the lost AD-<n> in <file> or move it under 'Superseded', "
                         "then run the same callback again.")
        self.assertNotIn("AD-2", first)
        self.assertIn("The architecture no longer mentions AD-2.", reply.splitlines()[1])
        heading = re.search(r"move it under '([^']+)'", first).group(1)
        architecture.write_text(architecture.read_text(encoding="utf-8") + "\n## " + heading + "\n\nAD-2: split by layer instead.\n",
                                encoding="utf-8")
        self.accepted(command)  # the same printed command
        self.assertEqual(self.recorded(run, action)["outcome"], "done")
        self.assertIn("## " + heading, self.git(repo, "show", "HEAD:docs/shiploop/architecture.md"))

    def test_an_architecture_line_that_looks_like_a_credential_is_accepted_and_committed(self) -> None:
        # Owner decision 2026-10-16: no credential-pattern refusal. architecture.md records auth shapes
        # ("Password: bcrypt, cost 12", "SECRET_KEY = os.environ[...]"); the close takes them as written and commits them.
        run, head = self.new_run("prepare")
        command, path, action = printed_callback(head)
        repo = self.repo_of(run)
        write_block(path, self.fill_done(head))
        for named in re.findall(r"^- (/\S+)$", self.refused(command, run), re.M):
            Path(named).parent.mkdir(parents=True, exist_ok=True)
            Path(named).write_text("What this file records.\n", encoding="utf-8")
        architecture = repo / "docs/shiploop/architecture.md"
        written = "# Architecture\n\nPassword: bcrypt, cost 12\nSECRET_KEY = os.environ['SECRET_KEY']\nAuth: sf login (alias de)\n"
        architecture.write_text(written, encoding="utf-8")
        reply = self.accepted(command)  # the same printed command, no rewording asked for
        self.assertNotIn("Reword", reply)
        self.assertNotIn("look like credentials", reply)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")
        self.assertEqual(self.git(repo, "show", "HEAD:docs/shiploop/architecture.md"), written)

    def test_a_result_with_credential_looking_text_is_accepted_by_the_same_command(self) -> None:
        # Owner decision 2026-10-16: documentation lines such as these were refused by the retired screen (`auth`,
        # `token` and `signature` followed by `:` and a word); the result is accepted as written.
        token = "ghp_" + "Ab1" * 8  # a made-up string of the shape the retired screen refused
        run, head = self.new_run("intake")
        command, path, action = printed_callback(head)
        summary = ("S1: Auth: sf login (alias de); access token: not printed; signature: static; Bearer " + token
                   + "; password=hunter2")
        write_block(path, {**self.fill_done(head), "summary": summary})
        reply = self.accepted(command)
        self.assertNotIn("appears to contain a credential", reply)
        self.assertEqual(self.recorded(run, action)["summary"], summary)
        packet = self.full_packet(head)
        self.assertNotIn("credential pattern", packet)
        self.assertNotIn("looks like a credential", packet)

    def test_a_blocked_result_with_done_fields_is_refused_once_with_every_field_named(self) -> None:
        run, head = self.new_run("plan")
        command, path, action = printed_callback(head)
        blocked = {"outcome": "blocked",
                   "awaiting": {"kind": "service", "service": "A deploy credential service.",
                                "check": "curl -fsS https://deploy.example.test/health",
                                "no_default": "Only the service coming back can unblock this."},
                   "summary": "A service this run needs is down.",
                   "headline": "Waiting on a service.", "evidence_refs": [str(self.evidence)],
                   "work_items": [{"id": "W1", "title": "Build it", "context": "Everything."}],
                   "assumptions": [{"id": "A1", "assumption": "The service returns.", "disposition": "evidenced",
                                    "evidence": [str(self.evidence)]}]}
        write_block(path, blocked)
        reply = self.refused(command, run)
        self.assertIn("a blocked result does not carry work_items, assumptions", reply)
        self.assertIn("run the same callback again", reply)
        # Follow it: delete exactly the fields it names, then submit the same command.
        named = re.search(r"does not carry ([^:]+):", reply).group(1).split(", ")
        write_block(path, {k: v for k, v in blocked.items() if k not in named})
        self.accepted(command)
        # A blocked result is not reviewed (N5): it is recorded straight to state.accepted, not an Improve seed.
        recorded = self.recorded(run, action)
        self.assertEqual((recorded["outcome"], recorded["awaiting"]["kind"]), ("blocked", "service"))

    def test_a_wait_without_no_default_is_told_where_it_goes(self) -> None:
        wait = {"kind": "present", "steps": ["Open the app and play one game."], "report": "Whether it played."}
        base = {"outcome": "blocked", "summary": "A person must try the app."}
        for label, block, expected in (
                ("beside", {**base, "awaiting": wait, "no_default": "Only a person can play it."},
                 "The result has no_default beside awaiting: move it inside awaiting."),
                ("absent", {**base, "awaiting": wait}, "add no_default inside awaiting")):
            with self.subTest(case=label):
                run, head = self.new_run()
                command, path, _ = printed_callback(head)
                write_block(path, block)
                reply = self.refused(command, run)
                self.assertIn("ShipLoop runs unattended: take a stated default", reply)
                self.assertIn(expected, reply)
                self.assertIn(nav.AWAITING_SHAPE, reply)
                fixed = {k: v for k, v in block.items() if k != "no_default"}
                fixed["awaiting"] = {**wait, "no_default": block.get("no_default", "Only a person can play it.")}
                write_block(path, fixed)
                self.accepted(command)
                self.assertEqual(self.state(run)["status"], "blocked")

    def test_unsupported_fields_are_named_and_deleting_them_is_accepted(self) -> None:
        run, head = self.new_run()
        command, path, _ = printed_callback(head)
        block = {**self.done_fields(), "next": "release", "run_id": "nav-x"}
        write_block(path, block)
        reply = self.refused(command, run)
        self.assertIn("result has unsupported fields: next, run_id", reply)
        named = re.search(r"unsupported fields: ([^.]+)\.", reply).group(1).split(", ")
        write_block(path, {k: v for k, v in block.items() if k not in named})
        self.accepted(command)

    def test_shiploop_writes_the_opening_with_the_four_exact_headings_and_a_renamed_one_is_told_the_heading(self) -> None:
        run, head = self.new_run("spec")
        command, path, _ = printed_callback(head)
        write_block(path, dict(self.done_fields(), primary=self.fill_done(head)["primary"], defaults=[]))  # F6: and R-1's entry
        out = self.accepted(command)
        opening, _receipt = self.started_child(run)
        text = opening.read_text(encoding="utf-8")
        found = nav._opening_sections(text)  # the gate ShipLoop's own opening passes at the transition
        self.assertEqual(tuple(found), nav.OPENING_SECTIONS)
        self.assertTrue(all(body and body != "..." for body in found.values()))
        self.assertNotIn("write the opening file", out + self.handoff_of(out))
        # The section gate still names the heading it expected and the one it found.
        with self.assertRaises(nav.NavigatorError) as caught:
            nav._opening_sections(text.replace("## Environment", "## Environment and validation"))
        self.assertIn('no line reading exactly "## Environment"', str(caught.exception))
        self.assertIn("## Environment and validation", str(caught.exception))  # the heading it found, to rename

    def test_shiploop_writes_the_opening_and_starts_the_child_at_the_transition(self) -> None:
        """The printed packet asks the model to do neither: ShipLoop wrote the opening, froze the contract and started the child.

        Batch 1010 A3 (the missing opening directory) is subsumed: ShipLoop makes the directory and the file itself.
        """
        for stage in ("spec", "test-strategy"):
            with self.subTest(stage=stage):
                run, head = self.new_run(stage)
                command, path, _ = printed_callback(head)
                write_block(path, self.fill_done(head))
                out = self.accepted(command)
                opening, receipt = self.started_child(run)
                self.assertTrue(opening.is_file())
                self.assertTrue(opening.with_name("start.json").is_file())
                self.assertTrue(opening.with_name("parent-return.md").is_file())
                self.assertEqual(json.loads(receipt.read_text(encoding="utf-8"))["status"], "active")
                handoff = self.handoff_of(out)
                for text in (out, handoff):
                    self.assertNotIn("write the opening file", text)
                    self.assertNotIn("--opening", text)
                self.assertNotIn("improve-start", out)
                self.assertTrue(out.splitlines()[0].startswith("ShipLoop navigator | improve | revision "))

    def test_a_directory_that_cannot_be_made_does_not_stop_the_transition_or_its_packet(self) -> None:
        """Batch 1010 A3 review: the Improve directory is a courtesy, so its failure must not take the transition down.

        REPORTED SOURCE DEFECT (2026-10-11, improve-stage port): a regular file where ``.shiploop-improve`` belongs
        makes ``_start_improve``'s ``opening.parent.mkdir`` raise NotADirectoryError, and ``_improve_stage_start``
        catches only NavigatorError, so the producer's complete exits 2 ("ShipLoop blocked") instead of leaving the
        Improve stage pending with the packet naming ``improve-start --restart-stopped``.  Remove this decorator when
        the source catches OSError there.
        """
        run, head = self.new_run("spec")
        command, path, _ = printed_callback(head)
        write_block(path, self.fill_done(head))
        (self.repo_of(run) / ".shiploop-improve").write_text("a file, not a directory\n", encoding="utf-8")
        out = self.accepted(command)
        self.assertTrue(out.splitlines()[0].startswith("ShipLoop navigator | improve | revision "))
        self.assertIn("--restart-stopped", out)

    def test_an_empty_opening_section_is_refused_naming_it(self) -> None:
        """The section gate ShipLoop's own opening passes still names an empty section (the model no longer writes one)."""
        text = ("## Current context and desired improvements\nHello.\n\n## Scope\na.txt\n\n"
                "## Authority\nLocal edits only.\n\n## Environment\n...\n")
        with self.assertRaises(nav.NavigatorError) as caught:
            nav._opening_sections(text)
        self.assertIn("opening needs non-empty sections: ## Environment", str(caught.exception))
        self.assertEqual(tuple(nav._opening_sections(text.replace("...", "Python 3."))), nav.OPENING_SECTIONS)

    def test_a_condition_no_command_can_confirm_leaves_criteria_by_the_exit_the_refusal_names(self) -> None:
        """Batch 1009 S1: the step plan used to tell the model to mark such a criterion `Confirm by: unconfirmable here`
        in `criteria`, which the gate refuses (a passing command ShipLoop runs is the only confirmation).  The packet
        and the refusal now name the same exit: the condition is not a criterion, it is an open item in the summary."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        packet = " ".join(full_packet_text(head).split())
        # the duty says it in two sentences (re-cut 2026-10-11): the condition is not a criterion; list it as an open item
        exit_sentence = re.search(r"[^.]*no command can confirm[^.]*\.[^.]*\.", packet)
        self.assertIsNotNone(exit_sentence, "the step plan packet says what to do with a condition no command can confirm")
        self.assertIn("open item", exit_sentence.group(0))
        good = self.fill_done(head)
        person_only = {"id": "C2", "text": "A person signs off the layout. Confirm by: unconfirmable here - needs a person.",
                       "confirm": "executed"}
        # The step names C2 too, so the plan is sized and the refusal is the one for a criterion no command confirms.
        write_block(path, {**good, "criteria": [*good["criteria"], person_only],
                           "steps": [dict(good["steps"][0], criteria=["C1", "C2"])]})
        reply = self.refused(command, run)
        self.assertIn("uncovered: C2", reply)
        self.assertIn("open item", reply)
        # The correction is read from the reply: the ids it lists as uncovered leave `criteria`, and the condition
        # is recorded as an open item in the summary instead.
        uncovered = re.search(r"uncovered: ([^\n;]+?)(?:[.;]|$)", reply, re.MULTILINE).group(1).split(", ")
        kept = [row for row in good["criteria"] + [person_only] if row["id"] not in uncovered]
        write_block(path, {**good, "criteria": kept,
                           "summary": good["summary"] + " Open item: a person signs off the layout and reports back."})
        self.accepted(command)
        self.assertEqual([row["id"] for row in self.recorded(run, action)["criteria"]], ["C1"])

    def test_test_strategy_done_when_surfaces_discovery_probe_and_route_diagnosis(self) -> None:
        """The CLI packet carries the current obligation; its automatic evidence check only verifies that a cited file exists.

        A failed route is not proof that the capability is absent. The contract now separates
        tool discovery, a stand-in probe, runtime readiness, session readiness and target access. This form test does
        not establish that the probe happened or that its evidence proves a rendered interaction; those are semantic
        and live-environment questions outside this gate.
        """
        run, head = self.new_run("test-strategy")
        command, path, _ = printed_callback(head)
        full = full_packet_text(head)
        done_when = " ".join(full.split("Done when", 1)[1].split("Checked by:", 1)[0].split())
        for part in ("each case that needs a host tool (a browser, a device, an account, a service)",
                     "testing tools are discovered through the host and repository, preferring repeatable executable "
                     "test scripts for automated checks and available, suitable Chrome DevTools for interactive browser "
                     "inspection or when no direct script runner is suitable",
                     "names its route and cites a current probe covering the needed capability and setup, against a "
                     "stand-in while the product does not exist",
                     "a failed route is diagnosed before declaring the capability unavailable",
                     "separating repairable setup from session or target access and naming the requirement left unobserved",
                     "an existing UI is attempted before auth work",
                     "needed sign-in uses the least sufficient authorized route before retrying the same UI check"):
            self.assertIn(part, done_when)
        self.assertEqual(done_when.count("current probe"), 1)  # an existing route probe can cover shared cases
        # The check claims no script validation of discovery, interaction, or semantics: the model confirms the condition,
        # while the CLI verifies only that the cited path exists.
        checked = full.split("Checked by:", 1)[1].split("\n", 1)[0]
        self.assertIn("you confirm each condition", checked)
        self.assertNotIn("probe", checked)
        output = self.base / "probe-output.txt"
        write_block(path, {**self.fill_done(head), "evidence_refs": [str(output)]})
        self.assertIn("evidence_refs cite files that do not exist", self.refused(command, run))
        output.write_text("This file is present; this callback test does not inspect its semantic proof.\n")
        self.accepted(command)

    def test_the_implement_packet_does_not_ask_for_a_field_the_accepted_plan_does_not_hold(self) -> None:
        """Batch 1009 S1: an item that records no test command has no `criteria` and no `Confirm by` text, yet the
        implement Done-when told the model to confirm each criterion by its `Confirm by`.  The row names no field
        and no route (a recorded command exists only for an item that has tests); the accepted plan decides how."""
        run, head = self.new_run("step-plan", **{"planning-review": "none"})
        command, path, _ = printed_callback(head)
        good = self.fill_done(head)
        write_block(path, {**{key: value for key, value in good.items() if key not in ("criteria", "test_commands")},
                           "paths": ["README.md"], "test_commands": [], "test_commands_na": "documentation only",
                           "steps": [{"id": "S1", "task": "Document the change.", "paths": ["README.md"],
                                      "proof": "test -f README.md", "skills": []}],
                           "expectations": [{"id": "E1", "state": "absent", "statement": "README.md does not exist yet.",
                                             "steps": ["S1"], "paths": ["README.md"],
                                             "check": "test ! -e README.md"}]})
        spec_head = self.accepted(command)
        # test-spec is issued for every item now; a documentation-only item's spec lists no cases.
        self.assertIn("ShipLoop navigator | test-spec | ", spec_head)
        spec_command, spec_path, _ = printed_callback(spec_head)
        write_block(spec_path, self.fill_done(spec_head))
        refused = self.run_printed(spec_command)
        if refused.returncode != 0:  # the knowledge files test-spec closes: write the ones the refusal names
            for named in re.findall(r"(/\S+\.md)", refused.stdout + refused.stderr):
                if not Path(named).exists():
                    Path(named).parent.mkdir(parents=True, exist_ok=True)
                    Path(named).write_text("What this file records.\n", encoding="utf-8")
        implement = self.accepted(spec_command)
        # Every expectation matches, so ShipLoop records validate-existing and issues implement.
        self.assertIn("ShipLoop navigator | implement | ", implement)
        # Decision 20 (owner 2026-10-18): implement is outside loops.ARGUMENT_STAGES, so its packet file points at
        # the loop's own packets for the exit conditions instead of printing them between argument markers; the one
        # Done-when list is the Contract file's exit_condition, which the loop's packets state each time.
        self.assertIn(nav.DONE_WHEN_LOOP_PACKETS, full_packet_text(implement))
        state = self.state(run)
        action_id = loops.cursor(state)[1]
        contract = json.loads((run / loops.contract_path(action_id)).read_text())
        done_when = " ".join(contract["exit_condition"].split())
        # The implement row confirms the step by the criteria assigned to it (R2, 2026-10-24: a step's C<n> is a
        # criterion, never a requirement), its Proof and the lint gate: it names no field of the result, and the step's
        # own criterion IDs follow only a step that lists them.
        self.assertIn("each criterion assigned to this step", done_when)
        self.assertNotIn("`criteria`", done_when)
        self.assertNotIn("Confirm by", done_when)
        self.assertIn("after the last edit", done_when)


def printed_shapes(head: str) -> dict[str, str]:
    """The line the head prints for each outcome other than done: {"blocked": '... {"outcome": ...} ...', ...}.

    ``blocked``'s line carries a parenthetical ("only a person or an outside service can unblock it") between the
    keyword and the colon; ``send-back`` and ``add-work`` have none.
    """
    shapes = {}
    for line in full_packet_text(head).splitlines():
        found = re.match(r"(blocked|send-back|add-work)\b[^:]*: (\{.*)$", line)
        if found:
            shapes[found.group(1)] = found.group(2)
    return shapes


def first_object(text: str) -> dict:
    """The JSON object a printed shape starts with (anything after it is prose)."""
    value, _ = json.JSONDecoder().raw_decode(text)
    return value


def allowed_outcomes(head: str) -> list[str]:
    line = next(row for row in full_packet_text(head).splitlines() if row.startswith("Allowed outcomes: "))
    return [part.strip().split(" ", 1)[0].rstrip(".") for part in line.removeprefix("Allowed outcomes: ").split(" | ")]


class PersonObservationRouteTests(RealCliCase):
    """A check only a person can make, asked once as a fill-in list; a partial reply lets the stage continue.

    Packet review 2026-10-17, F X-1 and F-18 (the chess run, steps 37-38): release-verify asked seven prose steps; the
    person replied "It loads and I can play it", left the itemized cases unconfirmed, and the resumed stage blocked again
    on the same ask, so operations and handoff never ran.  The resumed print now carries the reply and what it settles;
    the route it names (the unanswered cases recorded not-run as open items for handoff, then done) is submitted through
    the real gate here and reaches the handoff packet.
    """

    WAIT = {"kind": "present",
            "steps": ["Open the app's board at the path /app/board. If it is missing or says the page does not exist, "
                      "answer '1. missing' and stop there."],
            "report": "1. the board opens: yes/no; 2. after one move, the other side is to move: yes/no; "
                      "3. after a finished game, the result shows and a further click changes nothing: yes/no",
            "no_default": "Only a signed-in person can play the released board; this host has no session."}
    REPLY = "1. yes. It loads and I can play it. I did not go through lines 2 and 3; record those as not confirmed."

    def open_item(self, ident: str, line: str) -> dict:
        return {"id": ident, "assumption": "Board line " + line + " holds in the released board.", "disposition": "open",
                "settle": "the person plays line " + line + " on /app/board and reports yes or no",
                "reason": "not-run: the reply left it unanswered: " + json.dumps(self.REPLY),
                "due_stage": "handoff", "owner": "the user"}

    def test_a_partial_reply_completes_release_verify_with_the_unanswered_cases_open_for_handoff(self) -> None:
        run, head = self.new_run("release-verify")
        command, path, blocked = printed_callback(head)
        guidance = self.full_packet(head)
        for words in ("step 1 reaches the consumer entry", "one yes/no line per case",
                      "The run's exclusions bind the run, not the person", "an unanswered case is not-run"):
            self.assertIn(words, guidance)  # the ask's shape and the partial-reply rule, before the person is asked
        write_block(path, {"outcome": "blocked", "headline": "A person must play the board.",
                           "summary": "Every other case passed; the board needs a signed-in person.",
                           "evidence_refs": [str(self.evidence)], "awaiting": self.WAIT})
        self.accepted(command)
        self.assertEqual(self.state(run)["status"], "blocked")
        resumed = self.cli("resume", "--run-dir", str(run), "--observed", self.REPLY)
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        printed = resumed.stdout  # compact stdout envelope when the packet passes ENVELOPE_LIMIT
        full_resumed = full_packet_text(printed)
        # The reply and what it settles live in the packet file (and in full stdout when <= ENVELOPE_LIMIT).
        self.assertIn("  Reply: " + self.REPLY, full_resumed)
        rule = next(row for row in full_resumed.splitlines() if row.startswith("Cases the reply leaves unanswered: "))
        self.assertIn("an open item in `assumptions` (due_stage handoff, the reply quoted in its reason)", rule)
        self.assertIn("block again only if the reply answers none of the asked cases", rule)
        self.assertNotIn("delivery obligation", rule)  # this run has no delivery contract
        self.assertLess(full_resumed.index(rule), full_resumed.index("Result template:"))
        command, path, action = printed_callback(printed)
        self.assertNotEqual(action, blocked)
        # Follow the rule: line 1 passed on the reply, lines 2 and 3 not-run, then done (no second ask).
        home = self.repo_of(run) / knowledge.HOME
        home.mkdir(parents=True, exist_ok=True)
        (home / "environment.md").write_text("# Environment\n\nThe board's entry is /app/board.\n", encoding="utf-8")
        done = {**self.fill_done(printed),
                "summary": "Case 1 passed on the person's reply (decision record); cases 2 and 3 are not-run, open for "
                           "handoff with the reply quoted; no requirement they cover is claimed met.",
                "evidence_refs": [str(run / nav.decision_path(blocked))],
                "assumptions": [self.open_item("CASE-2", "2"), self.open_item("CASE-3", "3")]}
        write_block(path, done)
        out = self.accepted(command)
        state = self.state(run)
        self.assertEqual((state["status"], nav.current_stage(state)), ("active", "operations"))
        self.assertEqual([row["id"] for row in self.recorded(run, action)["assumptions"]], ["CASE-2", "CASE-3"])
        command, path, _ = printed_callback(out)
        write_block(path, self.fill_done(out))
        handoff = " ".join(full_packet_text(self.accepted(command)).split())
        self.assertIn("ShipLoop navigator | handoff | ", handoff)
        for ident in ("CASE-2", "CASE-3"):
            self.assertIn(ident, handoff)  # carried to handoff as open items, not dropped
        self.assertIn("not-run: the reply left it unanswered", handoff)


class StepSizingRouteTests(RealCliCase):
    """The step-sizing gate (owner, 2026-10-10): each refusal names its fault, and the sized plan is accepted.

    Every step records its proof (its Proof, implement-step fix plan 4.1) and, when the result lists criteria, the
    criteria it satisfies; every criterion is satisfied by some step; a step's optional paths come from the item's; and a
    step that only changes test files is refused unless the whole item is tests.
    """

    def test_each_unsized_step_plan_is_refused_by_name_and_the_sized_plan_is_accepted(self) -> None:
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        step = good["steps"][0]
        self.assertEqual((step["proof"], step["criteria"]), ("test -f built.txt", ["C1"]))
        bare = {key: value for key, value in step.items() if key not in ("proof", "criteria")}
        test_file = "tests/test_built.py"
        cases = [
            ("a step without its proof", {**good, "steps": [dict(bare, criteria=["C1"])]},
             "step S1 must record its proof: the one command"),
            ("a step without criteria while the result lists criteria", {**good, "steps": [dict(bare, proof=step["proof"])]},
             "step S1 must list criteria: the IDs of the criteria it satisfies (C1)"),
            ("a step naming a criterion the result does not list", {**good, "steps": [dict(step, criteria=["C1", "C9"])]},
             "step S1 names criteria the result does not list: C9"),
            ("a step path the item does not declare", {**good, "steps": [dict(step, paths=["built.txt", "other.txt"])]},
             "step S1 changes paths the item does not declare: other.txt"),
            ("a criterion no step satisfies",
             {**good, "criteria": [*good["criteria"], {"id": "C2", "text": "built.txt is committed", "confirm": "executed"}],
              "test_commands": [*good["test_commands"], {"command": "true", "suite": "check", "criteria": ["C2"]}]},
             "no step satisfies C2"),
            ("a step that only changes test files",
             {**good, "paths": ["built.txt", test_file],
              "steps": [dict(step, id="S1", paths=[test_file]), dict(step, id="S2", deps=["S1"])]},
             "step S1 only changes test files. Tests are not a step"),
        ]
        for label, block, fragment in cases:
            with self.subTest(label):
                write_block(path, block)
                refusal = self.refused(command, run)
                self.assertIn(fragment, refusal)
                # No stage by that name exists any more; the refusal names the one that writes the tests.
                self.assertNotIn("test-author", refusal)
        write_block(path, good)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["proof"], "test -f built.txt")

    def test_a_proof_needing_a_test_or_a_later_step_is_refused_and_one_the_base_or_an_earlier_step_provides_is_accepted(
            self) -> None:
        """SDLC gates D6 (owner 2026-10-30, after SG1's replay; evidence docs/experiments/question-record-20261031): a
        step's Proof runs at its implement's done, before its test stage writes its tests, and implement writes no tests.
        In the saved runs 9 of 12 implement send-backs were a Proof that needed one, found only after a whole implement
        Until Loop.  Refused at step-plan now: a test file the base lacks that no earlier step declares (rule A), and a
        file the base lacks that only a later step declares (rule B).  Accepted: a test the base has, one an earlier step
        declares (its test stage has written it), and an item that is all tests."""
        new_test = "test/built.test.js"
        two_steps = {"minimum_na": "The fixture's one regression command is its whole suite."}

        def steps(*rows: dict) -> list[dict]:
            return [{"id": f"S{n}", "task": "Build part " + str(n), "deps": [f"S{m}" for m in range(1, n)],
                     "criteria": ["C1"], "proof": "test -f built.txt", "skills": [], **row}
                    for n, row in enumerate(rows, 1)]

        def absent(path: str, step: str) -> dict:
            return {"id": "E2", "state": "absent", "statement": path + " does not exist yet.", "steps": [step],
                    "paths": [path], "check": "test ! -e " + path}

        refused_cases = [
            ("rule A: the step's own Proof runs a test it declares", {
                "paths": ["built.txt", new_test],
                "steps": steps({"paths": ["built.txt", new_test], "proof": "node --test " + new_test}),
                "expectations": [*STEP_PLAN["expectations"], absent(new_test, "S1")],
            }, "step S1's Proof runs test/built.test.js, which the item base does not have and no earlier step declares"),
            ("rule B: a Proof that reads a file only a later step declares", {
                **two_steps, "paths": ["built.txt", "src/later.txt"],
                "steps": steps({"paths": ["built.txt"], "proof": "cat src/later.txt"}, {"paths": ["src/later.txt"]}),
                "expectations": [*STEP_PLAN["expectations"], absent("src/later.txt", "S2")],
            }, "step S1's Proof reads src/later.txt, which the item base does not have and only a later step (S2) "
               "declares"),
        ]
        for label, change, fragment in refused_cases:
            with self.subTest(label):
                run, head = self.new_run("step-plan")
                command, path, _ = printed_callback(head)
                write_block(path, {**self.fill_done(head), **change})
                refusal = self.refused(command, run)
                self.assertIn(fragment, refusal)
                self.assertIn("then run the same callback again", refusal)
        accepted_cases = [
            ("a test file an earlier step declares", {
                **two_steps, "paths": ["built.txt", new_test],
                "steps": steps({"paths": ["built.txt", new_test]}, {"paths": ["built.txt"],
                                                                    "proof": "node --test " + new_test}),
                "expectations": [*STEP_PLAN["expectations"], absent(new_test, "S1")],
            }, None),
            ("a test file the item base already has", {
                "steps": steps({"paths": ["built.txt"], "proof": "node --test " + new_test}),
            }, new_test),
        ]
        for label, change, existing in accepted_cases:
            with self.subTest(label):
                run, head = self.new_run("step-plan")
                command, path, action = printed_callback(head)
                if existing:
                    (self.repo_of(run) / existing).parent.mkdir(parents=True, exist_ok=True)
                    (self.repo_of(run) / existing).write_text("// an existing test\n", encoding="utf-8")
                write_block(path, {**self.fill_done(head), **change})
                self.accepted(command)
                self.assertEqual([step["id"] for step in self.recorded(run, action)["steps"]],
                                 [step["id"] for step in change["steps"]])

    def test_a_proof_whose_inline_code_runs_an_unwritten_test_is_refused_then_a_direct_one_accepted(self) -> None:
        """Rule A reads the test paths inside a Proof's inline code too (step-plan round 2, the owner's "Reopen the class",
        2026-11-01; evidence docs/experiments/step-plan-round2-20261101, A1's replay). R3's A-shared-expenses-s1 proved S1
        with `node -e` code that ran `node --test` on test/service.test.js, which the test stage writes after S1's
        implement; `command_paths` skips inline code, so no rule saw the path and implement sent the plan back.

        The route: refused with rule A's words, then the same callback accepts a direct Proof. Inline code that runs a test
        file an earlier step declares is accepted, as rule A accepts that path in a Proof's own words."""
        new_test = "test/built.test.js"
        wrapper = ("node -e 'require(\"node:child_process\").execFileSync(process.execPath,[\"--test\",\""
                   + new_test + "\"],{stdio:\"inherit\"})'")
        direct = "node -e \"require('fs').statSync('built.txt')\""
        absent = {"id": "E2", "state": "absent", "statement": new_test + " does not exist yet.", "steps": ["S1"],
                  "paths": [new_test], "check": "test ! -e " + new_test}

        def plan(*proofs: str) -> dict:
            return {"paths": ["built.txt", new_test],
                    "minimum_na": "The fixture's one regression command is its whole suite.",
                    "steps": [{"id": f"S{n}", "task": "Build part " + str(n), "deps": [f"S{m}" for m in range(1, n)],
                               "criteria": ["C1"], "proof": proof, "skills": [],
                               "paths": ["built.txt", new_test] if n == 1 else ["built.txt"]}
                              for n, proof in enumerate(proofs, 1)],
                    "expectations": [*STEP_PLAN["expectations"], absent]}

        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        write_block(path, {**self.fill_done(head), **plan(wrapper)})
        refusal = self.refused(command, run)
        self.assertIn("step S1's Proof runs test/built.test.js, which the item base does not have and no earlier step "
                      "declares", refusal)
        self.assertIn("then run the same callback again", refusal)
        write_block(path, {**self.fill_done(head), **plan(direct)})      # the refusal's own exit, same callback
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["proof"], direct)

        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        write_block(path, {**self.fill_done(head), **plan(direct, wrapper)})   # S1 declares the test: S2 may run it
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][1]["proof"], wrapper)

    def test_inline_code_paths_reads_the_relative_files_inside_inline_code(self) -> None:
        """The reader A1 adds: relative file paths inside the word after -e, -c, --eval or -p, and nothing else. An
        absolute path (a run's scratch script) and a path that leaves the repository are not repository files; a path in
        the command's own words is command_paths', not this reader's."""
        cases = [
            ("node -e 'c.execFileSync(n,[\"--test\",\"test/service.test.js\"])'", ["test/service.test.js"]),
            ("python3 -c \"import runpy; runpy.run_path('tests/test_report.py')\"", ["tests/test_report.py"]),
            ("node --eval \"require('./src/a.js'); require('./test/a.test.js')\"", ["src/a.js", "test/a.test.js"]),
            ("python3 -c \"open('/tmp/run/scratch/test/x.test.js')\"", []),
            ("node -e \"require('../run/scratch/check.js')\"", []),
            ("node --test test/a.test.js", []),
            ("node -e \"process.exit(0)\" && node --test test/b.test.js", []),
            # A quoted absolute path or URL is not a repository path, whatever it holds (round 2's review: a space in the
            # path, or the colon before a port, made its tail read as one, and rule A refused a Proof that ran an
            # existing test or fetched a local server).
            ("node -e \"require('child_process').execFileSync(process.execPath,['--test','/Users/me/My Projects/app/"
             "test/existing.test.js'])\"", []),
            ("python3 -c \"import runpy; runpy.run_path('/Users/me/My Projects/app/tests/test_existing.py')\"", []),
            ("node -e \"fetch('http://127.0.0.1:3000/spec/openapi.json').then(r=>process.exit(r.ok?0:1))\"", []),
            ("python3 -c \"import urllib.request as u; u.urlopen('http://localhost:8000/tests/1.json')\"", []),
            ("node -e \"require(`~/work/test/helper.test.js`)\"", []),
            # The second review: a quoted command string that starts with an absolute program path is a command, not a
            # path, so the relative test file it runs is still read; a URL is removed wherever it stands, quoted or not;
            # a quoted path ends at its own closing quote, and an escaped space does not end an absolute path.
            ("node -e \"require('child_process').execSync('/usr/local/bin/node --test test/new.test.js',"
             "{stdio:'inherit'})\"", ["test/new.test.js"]),
            ("python3 -c \"import subprocess; subprocess.run('/usr/bin/env python3 -m pytest tests/test_new.py', "
             "shell=True, check=True)\"", ["tests/test_new.py"]),
            ("node -e \"require('child_process').execSync('curl -sf http://localhost:3000/spec/openapi.json')\"", []),
            ("sh -c \"curl -sf http://127.0.0.1:8080/api/v1/items.json | grep -q id\"", []),
            ("sh -c \"curl -sf localhost:8080/api/v1/items.json\"", []),
            ("python3 -c \"import runpy; runpy.run_path(\\\"/Users/me/Jim's Files/app/tests/test_existing.py\\\")\"", []),
            ("sh -c \"node --test /Users/me/My\\\\ Projects/app/test/existing.test.js\"", []),
            ("python3 -c \"import runpy; runpy.run_path('C:/Users/me/My Projects/app/tests/test_existing.py')\"", []),
        ]
        for command, paths in cases:
            with self.subTest(command):
                self.assertEqual(scope.inline_code_paths(command), paths)

    def test_a_plain_suite_proof_for_a_criterion_an_unwritten_test_confirms_is_refused_then_a_direct_one_accepted(
            self) -> None:
        """Rule C of the proof-order refusal (2026-11-01; owner: "Do we need to do the second proof check? Propose and
        implement a plan"; evidence docs/experiments/proof-coverage-replay-20261101). A step whose Proof is a generic
        suite command (`npm test`) cannot confirm a criterion whose Confirm by runs a test the base lacks. In the saved runs
        such plans were sent back (bf-codex-r1-user-listing, FX F s1), or passed with nothing proved about the criterion
        (A-ticket-assignment-s1).

        The route: refused, then the same callback accepts the plan with a Proof that runs the behaviour directly. A plain
        suite Proof is accepted when the criterion's test is one the base already has."""
        confirm = "built.txt exists. Confirm by: node --test test/built.test.js; pass when TC-1 passes"
        direct = "node -e \"require('fs').statSync('built.txt')\""

        def plan(proof: str) -> dict:
            return {"criteria": [{"id": "C1", "text": confirm, "confirm": "executed"}],
                    "steps": [{"id": "S1", "task": "Create built.txt", "deps": [], "criteria": ["C1"], "proof": proof,
                               "skills": [], "paths": ["built.txt"]}]}

        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        write_block(path, {**self.fill_done(head), **plan("npm test")})
        refusal = self.refused(command, run)
        self.assertIn("step S1's Proof `npm test` runs only the tests the item base has, but C1 is confirmed by "
                      "test/built.test.js", refusal)
        self.assertIn("then run the same callback again", refusal)
        write_block(path, {**self.fill_done(head), **plan(direct)})      # the refusal's own exit, same callback
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["proof"], direct)

        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        (self.repo_of(run) / "test").mkdir(parents=True, exist_ok=True)
        (self.repo_of(run) / "test" / "built.test.js").write_text("// an existing test\n", encoding="utf-8")
        write_block(path, {**self.fill_done(head), **plan("npm test")})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["proof"], "npm test")

    def test_generic_command_and_confirm_by_command_read_what_rule_c_needs(self) -> None:
        """Rule C's two readers (shiploop_item_scope).
        - generic_command: a suite command is generic; a script path in any form (absolute, ../, relative) or inline
          code is a direct proof. An empty command_paths is not enough, as the replay's 5 false refusals showed.
        - confirm_by_command: reads the command after "Confirm by:"."""
        for command in ("npm test", "pytest -q", "python3 -m unittest -v", "npm test -- --grep TC_1", "make test"):
            self.assertTrue(scope.generic_command(command), command)
        for command in ("node /tmp/run/scratch/w1-s1-proof.js", "node --test ../run/scratch/proofs/W1-S1.test.js",
                        "node -e \"const a=require('node:assert');a.ok(1)\"", "node --test test/built.test.js",
                        "python3 -c 'print(1)'", "node ../run/scratch/probe.js && npm test", ""):
            self.assertFalse(scope.generic_command(command), command)
        self.assertEqual(scope.confirm_by_command("x holds. Confirm by: node --test test/a.test.js; pass when it passes."),
                         "node --test test/a.test.js")
        self.assertEqual(scope.confirm_by_command("x holds. confirm by: npm test"), "npm test")
        self.assertEqual(scope.confirm_by_command("no clause here"), "")

    def test_the_key_question_ledger_is_kept_when_given_refused_when_malformed_and_optional(self) -> None:
        """Intake duty 9 (2026-10-31, X1-T on Codex Terra 6.1 high: recall 0.49 without the ledger, 0.91 with it).  The
        stored intake result keeps the ledger (a first build dropped it, and the first live run's 11 categories and 3
        questions were lost); a malformed one is refused, as is one at another stage; an intake without it is accepted,
        as the template, not a gate, asks for it."""
        run, head = self.new_run("intake")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        self.assertEqual(template["questions"], [nav.QUESTION_ROW])          # the template prints the ledger's shape
        self.assertIn("9. Key questions.", full_packet_text(head))          # and the duty that asks for it
        self.assertIn("K12 Terms and references", full_packet_text(head))   # with the terms category (2026-11-01, QB5)
        self.assertIn("settle each by looking", full_packet_text(head))     # and the order it is settled in
        broken = [
            ("a category named twice and one missing",
             {"question_categories": [*good["question_categories"][:11], dict(good["question_categories"][0])]},
             "question_categories names each of K1"),
            ("a ledger that stops at K11 and leaves the terms category out",
             {"question_categories": good["question_categories"][:11]},
             "K12 exactly once (found: K1, K2, K3, K4, K5, K6, K7, K8, K9, K10, K11)"),
            ("a category that does not apply without a reason",
             {"question_categories": [dict(row, reason="") for row in good["question_categories"]]},
             "does not apply: give its reason"),
            ("a route outside the five", {"questions": [dict(good["questions"][0], route="ask the user")]},
             "route is one of inspect, research, experiment, default, person"),
            ("two questions with one id", {"questions": [good["questions"][0], dict(good["questions"][0])]},
             "each question has a unique id"),
        ]
        for label, change, fragment in broken:
            with self.subTest(label):
                write_block(path, {**good, **change})
                self.assertIn(fragment, self.refused(command, run))
        write_block(path, good)
        self.accepted(command)
        kept = self.recorded(run, action)
        self.assertEqual((len(kept["question_categories"]), kept["questions"]), (12, good["questions"]))
        with self.subTest("an intake without the ledger"):
            run, head = self.new_run("intake")
            command, path, _ = printed_callback(head)
            write_block(path, {key: value for key, value in self.fill_done(head).items()
                               if key not in ("questions", "question_categories")})
            self.accepted(command)
        with self.subTest("the ledger at another stage"):
            run, head = self.new_run("discovery")
            command, path, _ = printed_callback(head)
            write_block(path, {**self.fill_done(head), "questions": good["questions"]})
            self.assertIn("belong to intake's result", self.refused(command, run))

    def test_an_open_item_due_here_is_settled_by_an_executed_criterion_or_an_expectation(self) -> None:
        """Experiment-route study (2026-10-31): of the 15 runs the expectation-only rule refused, 10 of 11 open items about
        what the item builds were met with a check that settled nothing on the unchanged base (an org that answers, a
        file that is absent) and 1 run stopped.  An open item due here is now settled by an executed criterion whose
        `from` names it (its test runs after the build) or, for a fact about what exists, by an expectation with `from`;
        the template offers the criterion, and the focused command names it."""
        run, head = self.new_run("step-plan", results={"plan": {"assumptions": [OPEN_ASSUMPTION]}})
        command, path, action = printed_callback(head)
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        self.assertEqual(template["criteria"][-1], {"id": "C3", "text": "<what this item's test shows for A1>",
                                                    "confirm": "executed", "from": "A1"})
        self.assertIn("C3", template["test_commands"][0]["criteria"])
        # One ID per criterion the focused row names (step-plan review, 2026-11-01): the row showed three and two.
        self.assertEqual(template["test_commands"][0]["ids"], ["TC-1", "TC-2", "TC-3"])
        self.assertFalse([row for row in template["expectations"] if "from" in row])
        good = self.fill_done(head)
        settles = {"id": "C2", "text": "the export opens: its file test reads it back", "confirm": "executed", "from": "A1"}
        by_criterion = {**good, "criteria": [*good["criteria"], settles],
                        "steps": [dict(good["steps"][0], criteria=["C1", "C2"]), *good["steps"][1:]],
                        "test_commands": [dict(good["test_commands"][0], criteria=["C1", "C2"], ids=["TC-1", "TC-2"]),
                                          *good["test_commands"][1:]]}
        broken = [
            ("no row settles A1", good, "settle each here: an executed criterion"),
            ("a criterion naming no open item",
             {**by_criterion, "criteria": [*good["criteria"], dict(settles, **{"from": "A9"})]},
             "criteria cite from A9, which is not an open plan assumption"),
            ("a criterion that is not executed",
             {**by_criterion, "criteria": [*good["criteria"], dict(settles, confirm="searched")]},
             "the criterion is executed"),
        ]
        for label, block, fragment in broken:
            with self.subTest(label):
                write_block(path, block)
                self.assertIn(fragment, self.refused(command, run))
        write_block(path, by_criterion)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["criteria"][-1], settles)
        with self.subTest("an expectation still settles a fact about what exists"):
            run, head = self.new_run("step-plan", results={"plan": {"assumptions": [OPEN_ASSUMPTION]}})
            command, path, _ = printed_callback(head)
            done = self.fill_done(head)
            fact = {"id": "E2", "state": "works", "statement": "a.txt holds the exported line", "steps": ["S1"],
                    "paths": ["a.txt"], "check": "grep -q x a.txt", "from": "A1"}
            write_block(path, {**done, "expectations": [*done["expectations"], fact]})
            self.accepted(command)

    def test_each_executed_criterion_a_focused_command_names_has_an_id_of_its_own(self) -> None:
        """Step-plan review (2026-11-01): test-spec writes one case per focused ID and a case names one criterion, so a
        focused command naming more executed criteria than it lists IDs left a criterion with no case.  In the saved
        runs 24 of 175 step plans did; 9 came back from test-spec ("Focused test identifiers need to cover both
        criteria") and 15 folded a criterion into another's case.  `check` and `complete` refuse it now, naming the
        criteria and the IDs listed, and the plan with an ID for each is accepted through the same callback."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        self.assertIn("starts with a file guard, or lacks an ID per criterion", full_packet_text(head))   # the Checked-by line lists the gate
        good = self.fill_done(head)
        second = {"id": "C2", "text": "a bad row changes nothing: its rejection test reads the file back",
                  "confirm": "executed"}
        short = {**good, "criteria": [*good["criteria"], second],
                 "steps": [dict(good["steps"][0], criteria=["C1", "C2"]), *good["steps"][1:]],
                 "test_commands": [dict(good["test_commands"][0], criteria=["C1", "C2"]), *good["test_commands"][1:]]}
        write_block(path, short)
        check = self.run_printed(command.replace(" complete ", " check ", 1))
        self.assertEqual(check.returncode, 2, check.stdout + check.stderr)
        refusal = self.refused(command, run)
        self.assertIn("Criterion C2 has no focused test ID of its own (the focused commands list IDs TC-1 for C1, C2)",
                      refusal)
        self.assertIn("Add an ID for each", refusal)
        fixed = {**short, "test_commands": [dict(short["test_commands"][0], ids=["TC-1", "TC-2"]),
                                            *short["test_commands"][1:]]}
        write_block(path, fixed)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["test_commands"][0]["ids"], ["TC-1", "TC-2"])
        with self.subTest("a criterion only existing tests confirm needs no focused ID"):
            run, head = self.new_run("step-plan")
            command, path, _ = printed_callback(head)
            kept = {"id": "C2", "text": "the old report still prints: the existing suite passes", "confirm": "executed"}
            done = self.fill_done(head)
            write_block(path, {**done, "criteria": [*done["criteria"], kept],
                               "steps": [dict(done["steps"][0], criteria=["C1", "C2"]), *done["steps"][1:]],
                               "test_commands": [done["test_commands"][0],
                                                 *(dict(row, criteria=["C2"]) if row["suite"] == "regression" else row
                                                   for row in done["test_commands"][1:])]})
            self.accepted(command)

    def test_a_step_plan_field_of_any_length_is_accepted_and_stored_whole(self) -> None:
        """Plan F2 (owner, 2026-10-28): the step plan's task, Proof and per-step criteria were refused past 700, 600 and
        1,200 characters, and each refusal cost the model a rewrite (3-5 per D7 run).  ShipLoop accepts any length and
        keeps the field whole; a packet prints what fits its budget and names the file that holds the rest."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        step = good["steps"][0]
        task, proof, text = "x" * 701, "test -f built.txt" + " && true" * 90, "y" * 1_201
        write_block(path, {**good, "steps": [dict(step, task=task, proof=proof)],
                           "criteria": [dict(good["criteria"][0], text=text)]})
        self.accepted(command)
        kept = self.recorded(run, action)
        self.assertEqual((kept["steps"][0]["task"], kept["steps"][0]["proof"], kept["criteria"][0]["text"]),
                         (task, proof, text))

    def test_a_step_field_past_its_print_budget_prints_cut_and_names_the_file_that_holds_it_whole(self) -> None:
        """Plan F2: the implement packet prints a step's task and Proof by value while they fit their print budget (700 and
        600 characters); a longer one prints its first line cut and names RUN/fields/<step plan action>-S1-<field>.md,
        which the CLI wrote before it printed and which holds the field as written."""
        step = dict(RESULTS["step-plan"]["steps"][0], task="Build it. " + "x" * 800, proof="test -f built.txt" + " && true" * 90)
        run, head = self.new_run("implement", results={"step-plan": {"steps": [step]}})
        packet = full_packet_text(head)
        for field, text in (("task", step["task"]), ("proof", step["proof"])):
            found = re.search(r"RUN/(fields/\S+-S1-" + field + r"\.md) holds all ([\d,]+) characters", packet)
            self.assertIsNotNone(found, field + " is printed cut and names its file:\n" + packet)
            self.assertEqual(found.group(2), f"{len(text):,}")
            self.assertEqual((run / found.group(1)).read_text(encoding="utf-8"), text + "\n")
            self.assertNotIn(text, packet)
        self.assertEqual(sorted(path for path in nav.field_files(self.state(run))),
                         sorted(path for path in (p.relative_to(run).as_posix() for p in (run / "fields").iterdir())))

    def test_the_context_command_writes_the_field_file_its_packet_names(self) -> None:
        """Review of plan F2: `context` printed the packet without writing RUN/fields, so after a restore it could name a
        file that was not there.  Like `next`, it writes what the packet names before it prints."""
        import shutil
        step = dict(RESULTS["step-plan"]["steps"][0], task="Build it. " + "x" * 800)
        run, head = self.new_run("implement", results={"step-plan": {"steps": [step]}})
        shutil.rmtree(run / "fields")
        printed = self.cli("context", "--run-dir", str(run)).stdout
        found = re.search(r"RUN/(fields/\S+\.md) holds all ([\d,]+) characters", printed)
        self.assertIsNotNone(found, printed[-400:])
        self.assertEqual((run / found.group(1)).read_text(encoding="utf-8"), step["task"] + "\n")

    def test_a_step_id_that_is_a_path_or_very_long_names_a_field_file_inside_the_run_and_nothing_else(self) -> None:
        """Review of plan F2: a step ID was only checked for whitespace and became part of RUN/fields/<action>-<id>-task.md,
        so `x/../../../outside` wrote outside the run and a 230-character ID made every later `next` fail.  The name is now
        one safe component, and the packet names the file that was written."""
        for label, step_id in (("a path", "x/../../../../outside"), ("a long ID", "S" * 230), ("a NUL", "S1\0x")):
            with self.subTest(label):
                step = dict(RESULTS["step-plan"]["steps"][0], id=step_id, task="Build it. " + "x" * 800)
                run, head = self.new_run("implement", results={"step-plan": {"steps": [step]}})
                packet = full_packet_text(head)
                found = re.search(r"RUN/(fields/\S+\.md) holds all ([\d,]+) characters", packet)
                self.assertIsNotNone(found, packet[-600:])
                written = (run / found.group(1)).resolve()
                self.assertEqual(written.parent, (run / "fields").resolve())
                self.assertEqual(written.read_text(encoding="utf-8"), step["task"] + "\n")
                strays = [str(p) for folder in (run, run.parent, run.parent.parent) for p in folder.glob("*")
                          if p.is_file() and ("outside" in p.name or p.name.endswith("-task.md"))]
                self.assertEqual(strays, [])

    def test_a_step_without_its_proof_is_refused_by_name_and_the_step_with_it_is_accepted(self) -> None:
        """Implement-step fix plan T1 (section 4.1): every step records `proof`, the exact command that proves its criteria
        using that step and accepted earlier steps; ShipLoop runs it when the step reports done."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        self.assertIn("proof", printed_template(head)["steps"][0])     # the template asks for it
        bare = {key: value for key, value in good["steps"][0].items() if key != "proof"}
        write_block(path, {**good, "steps": [bare]})
        refusal = self.refused(command, run)
        self.assertIn("step S1 must record its proof", refusal)
        write_block(path, good)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["proof"], good["steps"][0]["proof"])

    def test_a_step_plan_without_per_step_paths_is_accepted(self) -> None:
        """T5 (the fix plan's D3): a step's paths are optional (the ask-agent chain uses them); the item's paths stay
        required, and the expectations then cover the item's paths."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        self.assertNotIn("paths", printed_template(head)["steps"][0])  # the inline template asks for none
        steps = [{key: value for key, value in step.items() if key != "paths"} for step in good["steps"]]
        write_block(path, {**good, "steps": steps, "expectations": []})
        refusal = self.refused(command, run)
        self.assertIn("built.txt (item paths, needs absent)", refusal)  # the item's paths still need their expectation
        write_block(path, {**good, "steps": steps})
        self.accepted(command)
        self.assertNotIn("paths", self.recorded(run, action)["steps"][0])
        self.assertEqual(self.recorded(run, action)["paths"], ["built.txt"])

    def test_a_check_may_be_a_recorded_command_and_one_that_needs_a_later_step_fails_its_proof(self) -> None:
        """T2: a step's check may equal a recorded focused or regression command (reuse is no defect); a check that needs
        what a later step builds fails the Proof ShipLoop runs at implement, and the refusal's send-back route is accepted.
        An existence-guarded check passes the script (no script reads a command's meaning), so the step-plan Improve
        focus names it for the reviewer (T25 keeps that false positive for semantic review)."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        reused = [dict(good["steps"][0], proof="test -f built.txt")]          # the recorded regression command
        write_block(path, {**good, "steps": reused})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["proof"], "test -f built.txt")
        guarded = "test ! -e later.txt || grep -q hello later.txt"
        focus = " ".join(nav.guidance.PLANNING_REVIEW_FOCUS.split())
        self.assertIn("a check that needs a later step's work or passes by skipping a missing artifact", focus)
        for check, accepted in (("test -f later.txt", False), (guarded, True)):
            with self.subTest(check=check):
                plan = dict(STEP_PLAN, paths=["built.txt", "later.txt"],
                            criteria=[{"id": "C1", "text": "built.txt exists", "confirm": "executed"},
                                      {"id": "C2", "text": "later.txt holds hello", "confirm": "searched"}],
                            steps=[{"id": "S1", "task": "Create built.txt", "deps": [], "criteria": ["C1"],
                                    "proof": check, "skills": []},
                                   {"id": "S2", "task": "Create later.txt", "deps": ["S1"], "criteria": ["C2"],
                                    "proof": "grep -q hello later.txt", "skills": []}],
                            expectations=[*STEP_PLAN["expectations"],
                                          {"id": "E2", "state": "absent", "statement": "later.txt does not exist yet.",
                                           "steps": ["S2"], "paths": ["later.txt"], "check": "test ! -e later.txt"}])
                plan["test_commands"] = [*STEP_PLAN["test_commands"],
                                         {"command": "grep -q hello later.txt", "suite": "check", "criteria": ["C2"]}]
                run, head = self.new_run("implement", entered=True, results={"step-plan": plan})
                self.assertIn("Proof (ShipLoop runs it", full_packet_text(head))
                step_command, step_path, step_action = printed_callback(head)
                (self.repo_of(run) / "built.txt").write_text("hello\n")   # S1's work; later.txt is S2's
                write_block(step_path, self.fill_done(head))
                if accepted:
                    self.accepted(step_command)
                    self.assertTrue(store.read_record(run / test_loop.step_proof_path(step_action, 1))["passed"])
                    continue
                refusal = self.refused(step_command, run)
                self.assertIn("step S1's Proof did not pass", refusal)
                self.assertIn("test -f later.txt -> exit 1", refusal)
                self.assertIn("a Proof that needs a later step", refusal)
                # The route the refusal names: start the loop again with its literal command, stop it blocked, send-back.
                start = re.search(r"Start the Until Loop again with: (.+?)  \(it replaces the receipt\)", refusal).group(1)
                words = shlex.split(start)
                self.assertEqual(words[-2], "<")
                subprocess.run(words[:-2], input=Path(words[-1]).read_text(), text=True, capture_output=True,
                               check=True, timeout=60)
                write_block(step_path, {"outcome": "send-back", "headline": "S1's Proof needs S2.",
                                        "summary": "S1's check reads later.txt, which only S2 creates.",
                                        "evidence_refs": [str(self.evidence)]})
                self.accepted(step_command)
                self.assertEqual(nav.current_stage(self.state(run)), "step-plan")

    def test_a_refusal_names_the_first_fault_only_so_check_is_repeated_until_it_accepts(self) -> None:
        """The Checked-by line says the check prints the first refusal and to repeat it (U11, SPEC-7): a
        gate raises at the first fault, so a result with two faults is refused twice, one fault per run."""
        run, head = self.new_run("step-plan")
        command, path, _ = printed_callback(head)
        good = self.fill_done(head)
        step = good["steps"][0]
        bare = {key: value for key, value in step.items() if key not in ("proof", "criteria")}
        two_faults = {**good, "steps": [dict(bare, criteria=["C1", "C9"])]}   # no proof, and a criterion nobody lists
        write_block(path, two_faults)
        first = self.refused(check_command(command), run)
        self.assertIn("step S1 must record its proof", first)
        self.assertNotIn("C9", first)                       # the second fault is not reported yet
        write_block(path, {**good, "steps": [dict(bare, proof=step["proof"], criteria=["C1", "C9"])]})
        second = self.refused(check_command(command), run)
        self.assertIn("step S1 names criteria the result does not list: C9", second)
        self.assertNotIn("must record its proof", second)
        write_block(path, good)
        self.assertIn("ShipLoop check: the check says yes for step-plan: every script gate accepts this result",
                      self.accepted(check_command(command)))

    def test_a_long_list_of_test_ids_is_not_refused_for_its_size(self) -> None:
        """The step-plan duty once said "a list too large for the loop contract is refused: shorten IDs, drop duplicates
        or split the item".  No gate refuses a size (the loop contract grows with its content; shiploop-loops pins
        1000 cases through the runtime), so the sentence is gone and a long list is accepted (U11, rev 4 Step 8.1)."""
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        ids = ["TC-" + str(number) for number in range(1, 601)]
        rows = [dict(row, ids=ids) if row.get("suite") == "focused" else row for row in good["test_commands"]]
        write_block(path, {**good, "test_commands": rows})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["test_commands"][0]["ids"], ids)
        for route in ("inline", "ask-agent"):
            self.assertNotIn("too large for the loop contract",
                             " ".join(nav.guidance.duty("step-plan", delegation=route).split()))

    def test_an_item_that_is_only_tests_may_have_a_test_only_step(self) -> None:
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        tests = ["tests/test_built.py"]
        expectation = {"id": "E1", "state": "absent", "statement": "The test file does not exist yet.", "steps": ["S1"],
                       "paths": tests, "check": "test ! -e " + tests[0]}
        write_block(path, {**good, "paths": tests, "steps": [dict(good["steps"][0], paths=tests)],
                           "expectations": [expectation]})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["paths"], tests)

    def test_the_printed_template_steps_are_accepted_as_written_once_placeholders_are_filled(self) -> None:
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])

        def fill(value, key=""):
            """Replace each placeholder; every structural field (ids, deps, criteria, suites) stays as printed."""
            if isinstance(value, dict):
                return {k: fill(v, k) for k, v in value.items()}
            if isinstance(value, list):
                return [fill(v, key) for v in value]
            if not isinstance(value, str) or not (value == "..." or value.startswith("<")):
                return value
            return {"paths": "built.txt", "command": "true", "check": "test -f built.txt", "proof": "test -f built.txt",
                    "evidence_refs": str(self.evidence)}.get(key, "What this field records.")

        block = fill(template)
        block["follows"] = []   # the follows placeholder names IDs; this repository's living spec has none to follow
        # An expectation's placeholders name a real fact: the works one the repository's existing file, the absent
        # one the file the steps add, each with a read-only check of it (ids, states and steps stay as printed).
        for row in block["expectations"]:
            target = "a.txt" if row["state"] == "works" else "built.txt"
            row["paths"] = [target]
            row["check"] = ("test -f " if row["state"] == "works" else "test ! -e ") + target
        self.assertEqual([(row["id"], row["deps"], row["criteria"]) for row in block["steps"]],
                         [("S1", [], ["C1"]), ("S2", ["S1"], ["C2"])])
        write_block(path, block)
        self.accepted(command)
        # The inline template asks each step for its check and no paths (implement-step fix plan D3).
        self.assertEqual([(row["proof"], "paths" in row) for row in self.recorded(run, action)["steps"]],
                         [("test -f built.txt", False), ("test -f built.txt", False)])


class UnverifiedRouteTests(RealCliCase):
    """What the run leaves unverified is listed at product-acceptance and reaches the stage that reports it, which
    restates the list (E2E release-gate trio on 2.13.2, 2026-10-26: hello's release-verify settled R-1 in prose only)."""

    FIELDS = ("outcome", "requirement", "reason", "lower_layer_check", "settle", "owner", "due_stage")

    def full_packet(self, head: str) -> str:
        return full_packet_text(head)

    def at(self, stage: str, **accepted: dict) -> tuple[Path, str]:
        """A run positioned at ``stage`` whose earlier stages were accepted with these extra result fields."""
        with mock.patch.dict(RESULTS, accepted):
            return self.new_run(stage)

    def test_product_acceptance_prints_the_assumptions_recorded_open_and_records_the_list_it_accepts(self) -> None:
        run, head = self.at("product-acceptance", plan={"assumptions": [OPEN_ASSUMPTION]})
        packet = self.full_packet(head)
        self.assertIn("Plan assumptions recorded open at planning", packet)
        self.assertIn("A1 (due W1): the export is checked by file tests only", packet)
        self.assertIn("to settle: open the export in the reader", packet)
        # The ledger never updates a disposition, so the line states what was recorded, not that it is still true.
        self.assertIn("the ledger does not update dispositions", packet)
        command, path, action = printed_callback(head)
        write_block(path, dict(self.fill_done(head), unverified=[UNVERIFIED_ENTRY, UNVERIFIED_EARLY]))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["unverified"], [UNVERIFIED_ENTRY, UNVERIFIED_EARLY])

    def test_the_stage_an_entry_is_due_at_prints_the_list_and_the_handoff_prints_every_entry(self) -> None:
        listed = {"product-acceptance": {"unverified": [UNVERIFIED_ENTRY, UNVERIFIED_EARLY]}}
        _, head = self.at("release-plan", **listed)
        self.assertNotIn(UNVERIFIED_EARLY["outcome"], self.full_packet(head))  # not due yet
        _, head = self.at("release-check", **listed)
        due = self.full_packet(head)
        for entry in (UNVERIFIED_EARLY, UNVERIFIED_ENTRY):  # the whole list, which the result restates
            for field in self.FIELDS:
                self.assertIn(entry[field], due)
        self.assertIn("Restate the list in your result's unverified: drop an entry due: release-check", due)
        # The rule is in the packet file (and in stdout when <= ENVELOPE_LIMIT).
        self.assertIn("Restate `unverified` from product-acceptance", self.full_packet(head))
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        self.assertEqual(template["unverified"], [UNVERIFIED_ENTRY, UNVERIFIED_EARLY])
        _, head = self.at("handoff", **listed)
        handoff = self.full_packet(head)
        for entry in (UNVERIFIED_ENTRY, UNVERIFIED_EARLY):
            for field in self.FIELDS:
                self.assertIn(entry[field], handoff)
        # The check is what the owner does and reports to settle the outcome; it is not a person who reports.
        self.assertIn(" | owner: the user | to settle: open the exported file in the reader and report what shows"
                      " | due: handoff", handoff)
        # The handoff duty (list each open item as unverified, with who reports what) is stated once in the packet,
        # by the stage's duties; the lines that print the list state facts, not a second instruction.
        self.assertEqual(" ".join(handoff.split()).count("each with who does what and what they report back"), 1)

    def test_the_handoff_tells_none_listed_from_no_list_recorded_and_scopes_both_to_product_acceptance(self) -> None:
        _, head = self.at("handoff", **{"product-acceptance": {"unverified": []}})
        none_listed = self.full_packet(head)
        self.assertIn("No request outcome stays unverified (product-acceptance's accepted result, field unverified): "
                      "restate it as [].", none_listed)
        _, head = self.at("handoff")  # product-acceptance accepted without the field, as a run saved before it was
        not_recorded = self.full_packet(head)
        self.assertIn("No unverified list is recorded for product-acceptance (unmeasured, not zero)", not_recorded)
        self.assertNotIn("No request outcome stays unverified", not_recorded)
        for packet in (none_listed, not_recorded):
            # An empty or absent list says nothing about the open items another stage recorded in its own result.
            self.assertIn("another stage recorded", packet)

    def test_a_due_stage_restates_the_list_and_each_refusal_names_its_way_out(self) -> None:
        listed = {"product-acceptance": {"unverified": [UNVERIFIED_ENTRY, UNVERIFIED_EARLY]}}
        moved = dict(UNVERIFIED_EARLY, due_stage="release-verify")
        for route, restated in (("settled here", [UNVERIFIED_ENTRY]), ("moved later", [UNVERIFIED_ENTRY, moved])):
            with self.subTest(route):
                run, head = self.new_run("release-check", results=listed)
                command, path, action = printed_callback(head)
                good = self.fill_done(head)
                for label, block, fragment in (
                        ("left out", {k: v for k, v in good.items() if k != "unverified"},
                         "a done release-check result restates unverified alongside settled, the list product-acceptance left"),
                        ("an entry due later dropped", dict(good, unverified=[UNVERIFIED_EARLY]),
                         "settled keys must exactly equal"),
                        ("the due entry kept as it was", dict(good, unverified=[UNVERIFIED_ENTRY, UNVERIFIED_EARLY]),
                         "due at release-check, the stage now ending"),
                        ("the due entry moved earlier", dict(good, unverified=[UNVERIFIED_ENTRY, dict(
                            UNVERIFIED_EARLY, due_stage="release-plan")]), "is not a later stage; use one of release,")):
                    write_block(path, block)
                    self.assertIn(fragment, self.refused(command, run), label)
                settlements = ([{"requirement": UNVERIFIED_EARLY["requirement"],
                                 "outcome": UNVERIFIED_EARLY["outcome"], "basis": "observed",
                                 "evidence_refs": [str(self.evidence)]}] if route == "settled here" else [])
                write_block(path, dict(good, unverified=restated, settled=settlements))
                RefusalRouteTests.accept_after_the_knowledge_files(self, command, run)
                self.assertEqual(self.recorded(run, action)["unverified"], restated)
                self.assertEqual(nav.unverified.current_list(self.state(run))[1:], ("release-check", restated))

    def test_a_restatement_reaches_the_handoff_and_the_report_names_what_it_settled(self) -> None:
        restated = {"product-acceptance": {"unverified": [UNVERIFIED_ENTRY, UNVERIFIED_EARLY]},
                    "release-check": {"unverified": [UNVERIFIED_ENTRY]}}
        run, head = self.new_run("handoff", results=restated)
        handoff = self.full_packet(head)
        self.assertIn("The request outcomes still unverified, as release-check left the list", handoff)
        self.assertIn("Restate `unverified` from release-check", handoff)
        self.assertIn(UNVERIFIED_ENTRY["outcome"], handoff)
        self.assertNotIn(UNVERIFIED_EARLY["outcome"], handoff)
        report = self.cli("report", "--run-dir", str(run)).stdout
        self.assertIn("Historical omission without a recorded settlement: R-1 "
                      + UNVERIFIED_EARLY["outcome"], report)
        self.assertIn("Currently pending, as of release-check recorded the list", report)
        # A later stage that restates on its own is held to the same carry rule: it cannot drop a later entry.
        run, head = self.new_run("release-plan", results={"product-acceptance": {"unverified": [UNVERIFIED_ENTRY]}})
        command, path, _ = printed_callback(head)
        self.assertNotIn("Restate the list", self.full_packet(head))  # nothing is due at release-plan
        self.assertNotIn("Restate `unverified`", self.full_packet(head))
        write_block(path, dict(self.fill_done(head), unverified=[]))
        self.assertIn("settled keys must exactly equal", self.refused(command, run))

    def test_an_entry_due_at_a_stage_that_never_ran_is_carried_to_the_handoff(self) -> None:
        # A stage the item left out never restates, so its entry reaches the handoff overdue; the handoff carries it.
        overdue = dict(UNVERIFIED_EARLY, due_stage="operations")
        state = {"history": [{"stage": "product-acceptance", "outcome": "done", "action": "a1"}],
                 "accepted": {"a1": {"unverified": [overdue]}}}
        self.assertTrue(nav.unverified.must_restate(state, "handoff"))
        nav.unverified.check_restated(state, "handoff", {"outcome": "done", "unverified": [overdue]})
        with self.assertRaisesRegex(nav.unverified.UnverifiedError, "settled keys must exactly equal"):
            nav.unverified.check_restated(state, "handoff", {"outcome": "done", "unverified": []})

    def test_the_report_lists_the_outcomes_and_tells_none_listed_from_not_recorded(self) -> None:
        import html
        marked = dict(UNVERIFIED_ENTRY, outcome="the <b>export</b> opens")
        for label, accepted, expected in (
                ("entries", {"unverified": [marked]}, [html.escape(marked[field]) for field in self.FIELDS]),
                ("none listed", {"unverified": []}, ["none listed"]),
                ("not recorded", {}, ["not recorded"])):
            with self.subTest(label):
                run, _ = self.at("handoff", **{"product-acceptance": accepted})
                report = self.cli("report", "--run-dir", str(run)).stdout
                self.assertIn("<h2>Unverified request outcomes</h2>", report)
                for text in expected:
                    self.assertIn(text, report)
                self.assertNotIn("<b>export</b>", report)  # model-written text is escaped

    def test_a_saved_result_whose_entries_are_any_text_loads_while_the_gate_refuses_it(self) -> None:
        # validate() re-canonicalises every accepted result on load, so the stored shape must be loose enough that
        # a later edit of the field set never refuses a saved run; the CLI gate holds the exact shape.
        run, head = self.new_run("product-acceptance")
        state = self.state(run)
        earlier_shape = [{"outcome": "o", "reason": "r"}]
        accepted = nav.apply(state, nav.current_action(state)["id"], {**DONE, "unverified": earlier_shape})
        nav.validate(accepted)
        command, path, _ = printed_callback(head)
        write_block(path, dict(self.fill_done(head), unverified=earlier_shape))
        self.assertIn("needs exactly outcome, requirement, reason, lower_layer_check, settle, owner, due_stage",
                      self.refused(command, run))
        # And a packet that prints a loaded entry of an earlier shape must not depend on fields it lacks.
        _, handoff = self.at("handoff", **{"product-acceptance": {"unverified": earlier_shape}})
        self.assertIn("- o | reason: r | owner: ", self.full_packet(handoff))

    def test_text_that_only_contains_angle_brackets_is_not_a_placeholder(self) -> None:
        run, head = self.new_run("product-acceptance")
        command, path, action = printed_callback(head)
        entry = dict(UNVERIFIED_ENTRY, outcome="the <canvas> element draws the board", reason="the <canvas> is not "
                     "reachable from this host")
        write_block(path, dict(self.fill_done(head), unverified=[entry]))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["unverified"], [entry])

    def test_unverified_is_refused_off_its_stage_and_on_a_result_that_is_not_done(self) -> None:
        state = nav.new_state(str(self.repo), "Off-stage fixture.")
        with self.assertRaisesRegex(nav.NavigatorError, "allowed only on a done result of product-acceptance or a "
                                                         "later stage"):
            nav.apply(state, nav.current_action(state)["id"], {**DONE, "unverified": []})
        run, _ = self.new_run("product-acceptance")
        state = self.state(run)
        blocked = {"outcome": "blocked",
                   "awaiting": {"kind": "service", "service": "The export service.",
                                "check": "curl -fsS https://export.example.test/health",
                                "no_default": "Only the service coming back can unblock this."},
                   "summary": "A service is down.", "unverified": []}
        with self.assertRaisesRegex(nav.NavigatorError, "a blocked result does not carry unverified"):
            nav.apply(state, nav.current_action(state)["id"], blocked)


class R07ContinuityTests(RealCliCase):
    """CLI continuity controls. Earlier unrelated stages and Improve reviews are synthetic.

    Acceptance, unverified, primary and delivery gates are never patched. Summary/evidence truth remains a host
    responsibility: a passing positive control is not independent verification of what a person actually saw.
    """

    def r07_entries(self, due: str = "handoff") -> list[dict]:
        return [dict(UNVERIFIED_ENTRY, outcome=outcome, lower_layer_check="TC-1", due_stage=due)
                for outcome in ("the reader opens the exported report", "the reader displays the expected totals")]

    def r07_submit(self, run: Path, head: str, block: dict) -> tuple[subprocess.CompletedProcess, str]:
        command, path, _ = printed_callback(head)
        write_block(path, block)
        before = (run / "state.md").read_bytes()
        checked = self.run_printed(check_command(command))
        self.assertEqual((run / "state.md").read_bytes(), before)
        completed = self.run_printed(command)
        self.assertIn(checked.returncode, (0, 2), checked.stdout + checked.stderr)
        self.assertEqual(completed.returncode, checked.returncode, completed.stdout + completed.stderr)
        if completed.returncode:
            self.assertEqual((run / "state.md").read_bytes(), before)
            print("R07 earlier gate:", completed.stdout + completed.stderr, flush=True)
            return completed, head
        state = self.state(run)
        if state.get("active_improve"):
            # The review mechanics are isolated: this is explicitly a synthetic receipt, not a model review.
            state = nav.finish_improve(state, state["active_improve"]["action_id"],
                                       {"summary": "Synthetic R07 fixture review; no real model review."})
            nav.save(run, state)
        for relative, text in loops.contract_writes(run, state).items():
            (run / relative).parent.mkdir(parents=True, exist_ok=True)
            (run / relative).write_text(text, encoding="utf-8")
        print("R07 accepted:", json.dumps({"stage": state["stage"], "status": state["status"],
                                           "current_list": nav.unverified.current_list(state)}), flush=True)
        return completed, self.cli("next", "--run-dir", str(run)).stdout

    def r07_initial(self) -> tuple[Path, str, list[dict]]:
        run, head = self.new_run("product-acceptance", results={"spec": {"primary": ["R-1"]}})
        knowledge_support.write(self.state(run))
        state = self.state(run)
        action = next(r["action"] for r in state["history"] if r["stage"] == "test")
        writes, refusal = test_loop.verify(run, state, "W1", action, "test")
        self.assertEqual(refusal, "")
        for relative, text in writes.items():
            (run / relative).parent.mkdir(parents=True, exist_ok=True)
            (run / relative).write_text(text, encoding="utf-8")
        entries = self.r07_entries()
        result, head = self.r07_submit(run, head, dict(self.fill_done(head), unverified=entries))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(nav.unverified.current_list(self.state(run))[2], entries)
        return run, head, entries

    def r07_terminal(self, run: Path, head: str, *, summary: str =
                     "Person reply unchanged: the exported report opens; totals were not tried.") -> bool:
        """Try actual callbacks all the way to done, retaining the real earlier gate on refusal."""
        while self.state(run)["status"] != "done":
            stage = nav.current_stage(self.state(run))
            block = self.fill_done(head)
            entries = nav.unverified.current_list(self.state(run))[2]
            if nav.unverified.must_restate(self.state(run), stage):
                # Only the first outcome has a current observation in these negative fixtures.
                block["unverified"] = [r for r in entries if not (
                    stage == r["due_stage"] and r["outcome"] == "the reader opens the exported report")]
                block["settled"] = [self.r07_settlement(r) for r in entries if r not in block["unverified"]]
            block["summary"] = summary
            result, head = self.r07_submit(run, head, block)
            if result.returncode:
                return False
        return True

    def r07_settlement(self, row: dict, basis: str = "observed", **extra: object) -> dict:
        return {"requirement": row["requirement"], "outcome": row["outcome"], "basis": basis,
                "evidence_refs": [str(self.evidence)], **extra}

    def r07_refusal(self, run: Path, head: str, block: dict, reason: str) -> None:
        command, path, _ = printed_callback(head)
        write_block(path, block)
        before = self.state(run)
        for attempted in (check_command(command), command):
            reply = self.refused(attempted, run)
            self.assertIn(reason, reply)
            self.assertEqual(self.state(run), before)
            print("R07 targeted refusal:", reply, flush=True)

    def r07_revisit_head(self, run: Path, head: str) -> str:
        result, head = self.r07_submit(run, head, dict(self.done_fields(), outcome="add-work",
            summary="Make the unanswered totals check possible.",
            work_items=[{"id": "W2", "title": "Enable the remaining reader check", "follows": ["R-1"]}]))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # Seed only the unrelated corrective inner cycle; do not edit accepted records to manufacture a revision.
        state = self.state(run)
        self.assertEqual(state["completed_work_items"], ["W1"])
        while nav.current_stage(state) != "product-acceptance":
            stage, action = nav.current_stage(state), nav.current_action(state)["id"]
            state = nav.apply(state, action, {**DONE, **RESULTS.get(stage, {})})
            if state.get("active_improve"):
                state = nav.finish_improve(state, action, {"summary": "Synthetic R07 review; no model review."})
        nav.save(run, state)
        return self.cli("next", "--run-dir", str(run)).stdout

    def r07_revisit(self, keep_one: bool) -> None:
        run, head, entries = self.r07_initial()
        head = self.r07_revisit_head(run, head)
        self.r07_refusal(run, head, dict(self.fill_done(head),
            summary="Person reply unchanged: report opens; totals were not tried.",
            unverified=entries[:1] if keep_one else []), "settled keys must exactly equal")
        self.assertEqual(nav.unverified.current_list(self.state(run))[2], entries)

    def test_r07_revisited_acceptance_cannot_erase_both_unanswered_outcomes(self) -> None:
        self.r07_revisit(False)

    def test_r07_revisited_acceptance_cannot_erase_one_unanswered_outcome(self) -> None:
        self.r07_revisit(True)

    def r07_due_deletion(self, observed: bool) -> None:
        entries = self.r07_entries()
        entries[1] = dict(entries[1], due_stage="release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": entries}})
        knowledge_support.write(self.state(run))
        summary = ("Current person observation: report opens and the reader displays the expected totals."
                   if observed else "Person reply unchanged: report opens; totals were not tried and remain unanswered.")
        self.evidence.write_text(summary + "\n", encoding="utf-8")
        block = dict(self.fill_done(head), summary=summary, unverified=entries[:1])
        if not observed:
            self.r07_refusal(run, head, block, "settled keys must exactly equal")
            self.assertEqual(nav.unverified.current_list(self.state(run))[2], entries)
            return
        block["settled"] = [self.r07_settlement(entries[1])]
        result, head = self.r07_submit(run, head, block)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(nav.unverified.current_list(self.state(run))[2], entries[:1])
        self.assertTrue(self.r07_terminal(run, head, summary=summary))

    def test_r07_due_deletion_without_new_observation_cannot_complete(self) -> None:
        self.r07_due_deletion(False)

    def test_r07_due_observation_settles_only_current_row_and_completes(self) -> None:
        self.r07_due_deletion(True)

    def r07_seed_passing_answer(self, run: Path, head: str, block: dict) -> str:
        command, path, _ = printed_callback(head)
        write_block(path, block)
        state = self.state(run)
        stage, _, item = nav._active_cursor(state)
        action = nav.current_action(state)["id"]
        key = nav._answer_key(run, state, action, stage, item, path)
        self.assertTrue(test_loop.reuse_eligible(
            state, stage, item, test_loop.stage_commands(state, stage, item)[0]))
        nav.shiploop_check.record_answer(run, action, stage, key, yes=True,
            gate_lines=["Synthetic same-version pre-continuity yes; not a current gate evaluation."])
        self.assertIsNotNone(nav.shiploop_check.matching_yes(
            run, action, nav._answer_key(run, state, action, stage, item, path)))
        return command

    def test_r07_cached_yes_cannot_bypass_missing_settlement(self) -> None:
        rows = self.r07_entries("release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        command = self.r07_seed_passing_answer(run, head, dict(self.fill_done(head), unverified=[]))
        before = self.state(run)
        # Complete directly: check would replace the historical yes with a current refusal.
        reply = self.run_printed(command)
        print("R07 cached yes completion:", reply.stdout + reply.stderr, flush=True)
        self.assertIn("settled keys must exactly equal", reply.stdout + reply.stderr)
        self.assertEqual(reply.returncode, 2)
        self.assertEqual(self.state(run), before)
        _, path, action = printed_callback(head)
        stage, _, item = nav._active_cursor(before)
        key = nav._answer_key(run, before, action, stage, item, path)
        answer = store.read_record(run / nav.shiploop_check.answer_path(action))
        self.assertEqual(answer["answer"], "no")
        self.assertEqual(answer["key"], key)
        self.assertIn("settled keys must exactly equal", answer["reason"])
        self.assertIsNone(nav.shiploop_check.matching_yes(run, action, key))

    def r07_real_checked_settlement(self, *, remove_evidence: bool) -> None:
        rows = self.r07_entries("release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        evidence = run / "observation.txt"
        self.assertFalse(evidence.is_relative_to(self.repo))
        evidence.write_text("Synthetic declared observation: the reader opens the exported report and displays "
                            "the expected totals. No authenticated person action is established.\n", encoding="utf-8")
        command, path, action = printed_callback(head)
        write_block(path, dict(self.fill_done(head), unverified=[],
            settled=[self.r07_settlement(row, evidence_refs=["RUN/observation.txt"]) for row in rows]))
        before = self.state(run)
        checked = self.run_printed(check_command(command))
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertEqual(self.state(run), before)
        stage, _, item = nav._active_cursor(before)
        self.assertTrue(test_loop.reuse_eligible(
            before, stage, item, test_loop.stage_commands(before, stage, item)[0]))
        key = nav._answer_key(run, before, action, stage, item, path)
        self.assertIsNotNone(nav.shiploop_check.matching_yes(run, action, key))
        if remove_evidence:
            evidence.unlink()  # Change only the nested reference, outside the checkout fingerprint.
        self.assertEqual(nav._answer_key(run, before, action, stage, item, path), key)
        self.assertIsNotNone(nav.shiploop_check.matching_yes(run, action, key))
        reply = self.run_printed(command)  # No intervening check can replace the cached yes.
        print("R07 real cached settlement completion:", reply.stdout + reply.stderr, flush=True)
        if remove_evidence:
            self.assertIn("evidence_refs cite files that do not exist: " + str(evidence), reply.stdout + reply.stderr)
            self.assertEqual(reply.returncode, 2)
            self.assertEqual(self.state(run), before)
            answer = store.read_record(run / nav.shiploop_check.answer_path(action))
            self.assertEqual(answer["answer"], "no")
            self.assertEqual(answer["key"], key)
            self.assertIn("evidence_refs cite files that do not exist", answer["reason"])
            self.assertIsNone(nav.shiploop_check.matching_yes(run, action, key))
        else:
            self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
            self.assertIn("Gates: taken from the check", reply.stdout)
            self.assertTrue(evidence.is_file())
            self.assertEqual(nav.unverified.current_list(self.state(run))[2], [])

    def test_r07_real_cached_yes_refuses_deleted_nested_settlement_evidence(self) -> None:
        self.r07_real_checked_settlement(remove_evidence=True)

    def test_r07_real_cached_yes_reuses_existing_nested_settlement_evidence(self) -> None:
        self.r07_real_checked_settlement(remove_evidence=False)

    def test_r07_cached_yes_with_valid_settlements_still_reuses(self) -> None:
        rows = self.r07_entries("release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        self.evidence.write_text("Synthetic declared observation: the reader opens the exported report and displays "
                                 "the expected totals. No authenticated person action is established.\n", encoding="utf-8")
        command = self.r07_seed_passing_answer(run, head, dict(self.fill_done(head), unverified=[],
            settled=[self.r07_settlement(row) for row in rows]))
        reply = self.run_printed(command)
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        self.assertIn("Gates: taken from the check", reply.stdout)
        self.assertEqual(nav.unverified.current_list(self.state(run))[2], [])

    def test_r07_settlement_rejection_table(self) -> None:
        rows = self.r07_entries("release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        self.evidence.write_text("Synthetic declared observation: the reader opens the exported report and displays "
                                 "the expected totals. No authenticated person action is established.\n", encoding="utf-8")
        good = dict(self.fill_done(head), unverified=[], settled=[self.r07_settlement(r) for r in rows])
        for label, patch, reason in (
            ("missing", {"settled": []}, "settled keys must exactly equal"),
            ("extra", {"settled": [*good["settled"], self.r07_settlement(dict(rows[0], outcome="unknown"))]},
             "settled keys must exactly equal"),
            ("duplicate", {"settled": [*good["settled"], good["settled"][0]]}, "duplicates a settled"),
            ("overlap", {"unverified": [dict(rows[0], due_stage="handoff")]}, "overlaps a pending"),
            ("duplicate pending", {"unverified": [dict(rows[0], due_stage="handoff"),
                dict(rows[0], outcome="  the reader   opens the exported report  ", due_stage="handoff")]},
             "duplicates a pending"),
            ("renamed outcome", {"unverified": [dict(rows[0], outcome="reader opens differently", due_stage="handoff")],
                                 "settled": [self.r07_settlement(rows[1])]}, "settled keys must exactly equal"),
            ("shape", {"settled": [dict(good["settled"][0], extra="no")]}, "needs exactly"),
            ("basis", {"settled": [dict(good["settled"][0], basis="declined")]}, "basis must be"),
            ("no refs", {"settled": [self.r07_settlement(rows[0], evidence_refs=[])]}, "evidence_refs must be"),
            ("missing refs", {"settled": [{k: v for k, v in good["settled"][0].items() if k != "evidence_refs"}]},
             "needs exactly"),
            ("blank refs", {"settled": [self.r07_settlement(rows[0], evidence_refs=[" "])]}, "evidence_refs must be"),
            ("placeholder", {"settled": [self.r07_settlement(rows[0], evidence_refs=["<absolute path>"])]},
             "template placeholders"),
            ("missing file", {"settled": [self.r07_settlement(rows[0], evidence_refs=[str(self.base / "absent")])]},
             "evidence_refs cite files that do not exist"),
            ("unknown root", {"settled": [self.r07_settlement(rows[0], evidence_refs=["UNKNOWN_ROOT/a"])]},
             "not a root ShipLoop defines"),
        ):
            with self.subTest(label):
                self.r07_refusal(run, head, {**good, **patch}, reason)
        self.r07_refusal(run, head, {k: v for k, v in good.items() if k != "unverified"},
                         "restates unverified alongside settled")
        reply, _ = self.r07_submit(run, head, good)
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)

    def test_r07_early_observed_and_user_correction_mixed_carry(self) -> None:
        for basis in ("observed", "user-correction"):
            with self.subTest(basis):
                run, head, rows = self.r07_initial()
                head = self.r07_revisit_head(run, head)
                template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
                self.assertEqual(template["unverified"], rows)
                self.assertEqual(template["settled"], [])
                self.assertNotIn("drop an entry due: product-acceptance", full_packet_text(head))
                self.assertIn(nav.unverified.SETTLEMENT_RULE, " ".join(full_packet_text(head).split()))
                self.evidence.write_text("Synthetic declared observation: the reader opens the exported report.\n"
                                         if basis == "observed" else
                                         "Synthetic declared user correction: withdraw the outcome that the reader "
                                         "opens the exported report.\n", encoding="utf-8")
                reply, _ = self.r07_submit(run, head, dict(self.fill_done(head), unverified=rows[1:],
                    settled=[self.r07_settlement(rows[0], basis)]))
                self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
                state = self.state(run)
                self.assertEqual(nav.unverified.current_list(state)[2], rows[1:])
                report = "".join(nav.unverified.html_section(state))
                action = nav.unverified.current_list(state)[0]
                self.assertIn(action + " / product-acceptance", report)
                self.assertIn("basis: " + basis, report)
                self.assertIn(str(self.evidence), report)
                self.assertNotIn("Settled after product-acceptance", report)

    def test_r07_latest_list_revisit_does_not_resurrect_and_can_reopen(self) -> None:
        rows = self.r07_entries()
        rows[0] = dict(rows[0], due_stage="release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        self.evidence.write_text("Synthetic declared user correction: withdraw the outcome that the reader opens "
                                 "the exported report.\n", encoding="utf-8")
        reply, head = self.r07_submit(run, head, dict(self.fill_done(head), unverified=rows[1:],
            settled=[self.r07_settlement(rows[0], "user-correction")]))
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        head = self.r07_revisit_head(run, head)
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        self.assertEqual(template["unverified"], rows[1:])
        self.r07_refusal(run, head, dict(self.fill_done(head), unverified=rows[1:],
            settled=[self.r07_settlement(rows[0])]), "settled keys must exactly equal")
        # Reopening is an addition, with no historical settlement to reverse.
        reopened = dict(rows[0], due_stage="handoff")
        reply, _ = self.r07_submit(run, head, dict(self.fill_done(head), unverified=[*rows[1:], reopened]))
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        state = self.state(run)
        self.assertEqual(nav.unverified.current_list(state)[2], [*rows[1:], reopened])
        report = "".join(nav.unverified.html_section(state))
        self.assertIn("Currently pending", report)
        self.assertIn("basis: user-correction", report)
        self.assertIn("reopened outcomes remain pending", report)

    def test_r07_voluntary_off_stage_removal_is_refused_even_with_settlement(self) -> None:
        rows = self.r07_entries()
        run, head = self.new_run("release-plan", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        self.r07_refusal(run, head, dict(self.fill_done(head), unverified=rows[1:],
            settled=[self.r07_settlement(rows[0])]), "only an entry whose previous due_stage equals release-plan")
        reply, _ = self.r07_submit(run, head, dict(self.fill_done(head), unverified=rows))
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)

    def test_r07_first_empty_unchanged_deferral_and_pending_handoff(self) -> None:
        run, head = self.new_run("product-acceptance")
        self.assertNotIn("settled", store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0]))
        reply, _ = self.r07_submit(run, head, dict(self.fill_done(head), unverified=[]))
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        rows = self.r07_entries("release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        moved = [dict(row, due_stage="handoff") for row in rows]
        reply, head = self.r07_submit(run, head, dict(self.fill_done(head), unverified=moved))
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        while self.state(run)["status"] != "done":
            block = self.fill_done(head)
            if "unverified" in block:
                block["unverified"] = moved
            reply, head = self.r07_submit(run, head, block)
            self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        self.assertEqual(nav.unverified.current_list(self.state(run))[2], moved)

    def test_r07_nested_reference_expansion_and_locator_semantics(self) -> None:
        rows = self.r07_entries("release-check")
        run, head = self.new_run("release-check", results={"product-acceptance": {"unverified": rows}})
        knowledge_support.write(self.state(run))
        path = run / "observation.txt"
        path.write_text("Synthetic declared observation: the reader opens the exported report and displays "
                        "the expected totals. No authenticated person action is established.\n", encoding="utf-8")
        refs = ["RUN/observation.txt:1", "https://example.test/current#observation", "user-reply:explicit-correction"]
        reply, _ = self.r07_submit(run, head, dict(self.fill_done(head), unverified=[],
            settled=[self.r07_settlement(row, evidence_refs=refs) for row in rows]))
        self.assertEqual(reply.returncode, 0, reply.stdout + reply.stderr)
        state = self.state(run)
        accepted = state["accepted"][nav.unverified.current_list(state)[0]]
        self.assertEqual(accepted["settled"][0]["evidence_refs"], [str(path) + ":1", *refs[1:]])
        nav.validate(state)

    def test_r07_settled_is_done_only_and_admitted_only_at_acceptance_or_later(self) -> None:
        run, head = self.new_run("intake")
        self.r07_refusal(run, head, dict(self.fill_done(head), settled=[]), "settled is allowed only")
        run, head = self.new_run("product-acceptance")
        block = dict(self.done_fields(), outcome="add-work", work_items=[{"id": "W2", "title": "Correct export"}], settled=[])
        self.r07_refusal(run, head, block, "a add-work result does not carry settled")



class PrimaryRequirementRouteTests(RealCliCase):
    """Run-5 batch F6: a live run (2026-10-24) accepted the request's main outcome for a person on source words and
    deferred assumptions, and nothing executed showed it.  The spec now lists the primary requirements; product-acceptance
    accepts an unverified outcome of one only when its lower_layer_check is a test ShipLoop ran and saw pass in a case for
    that requirement.  Each refusal's way out is followed as the refusal states it and accepted by the same command."""

    PRIMARY_ROW = dict(UNVERIFIED_ENTRY, outcome="a person sees the built file's text in the product",
                       lower_layer_check="TC-1")

    def at_acceptance(self, *, record: bool) -> tuple[Path, str]:
        """A run at product-acceptance whose spec lists R-1 as primary.  With ``record``, the test stage's ShipLoop run
        of W1's recorded commands (``test_loop.verify``, the run the stage's done makes) is in the run's records."""
        run, head = self.new_run("product-acceptance", results={"spec": {"primary": ["R-1"]}})
        if record:
            state = self.state(run)
            action = next(row["action"] for row in state["history"]
                          if row["stage"] == "test" and row.get("workitem") == "W1")
            writes, refusal = test_loop.verify(run, state, "W1", action, "test")
            self.assertEqual(refusal, "")
            for relative, text in writes.items():
                (run / relative).parent.mkdir(parents=True, exist_ok=True)
                (run / relative).write_text(text, encoding="utf-8")
            head = self.cli("next", "--run-dir", str(run)).stdout
        return run, head

    def test_an_unverified_primary_outcome_with_no_passed_test_is_refused_and_the_add_work_it_names_is_accepted(self) -> None:
        run, head = self.at_acceptance(record=False)
        packet = full_packet_text(head)
        self.assertIn("Primary requirements (spec primary): an unverified row for one is accepted only when", packet)
        self.assertIn("\n- R-1: none passed\n", packet)
        checked = next(line for line in packet.splitlines() if line.startswith("Checked by: "))
        self.assertIn("a primary requirement's lower_layer_check that names no test ShipLoop's test runs passed", checked)
        command, path, action = printed_callback(head)
        write_block(path, dict(self.fill_done(head), unverified=[self.PRIMARY_ROW]))
        reply = self.refused(command, run)
        self.assertIn("is an outcome of R-1, a primary requirement (spec primary)", reply)
        self.assertIn("(none has passed)", reply)
        # The way out the refusal names: add-work in the shape it prints, one corrective item that adds the test.
        shape = json.loads(reply[reply.index("report add-work with one corrective work item that adds it: ")
                                 + len("report add-work with one corrective work item that adds it: "):].splitlines()[0])
        self.assertEqual(sorted(shape), ["outcome", "summary", "work_items"])
        corrective = dict(shape, summary="Add the unit test that shows R-1's logic works.",
                          work_items=[{"id": "W2", "title": "Add a unit test of R-1's logic",
                                       "context": "R-1 is primary and no unit or component test of it passed."}],
                          headline="R-1 needs a lower-layer test.", evidence_refs=[str(self.evidence)])
        write_block(path, corrective)
        self.accepted(command)
        state = self.state(run)
        self.assertEqual(self.recorded(run, action)["outcome"], "add-work")
        self.assertIn("W2", [row["id"] for row in state["work_items"]])
        self.assertEqual(nav.current_stage(state), "step-plan")

    def test_an_unverified_primary_outcome_naming_a_passed_test_of_its_requirement_is_accepted(self) -> None:
        run, head = self.at_acceptance(record=True)
        self.assertIn("\n- R-1: TC-1\n", full_packet_text(head))
        command, path, action = printed_callback(head)
        write_block(path, dict(self.fill_done(head), unverified=[dict(self.PRIMARY_ROW, lower_layer_check="TC-9")]))
        reply = self.refused(command, run)
        # The other way out the refusal names: one of the IDs it lists as passed for R-1.
        named = re.search(r"\(passed: ([^ )]+)\)", reply)
        self.assertIsNotNone(named, reply)
        write_block(path, dict(self.fill_done(head), unverified=[dict(self.PRIMARY_ROW, lower_layer_check=named.group(1))]))
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["unverified"][0]["lower_layer_check"], "TC-1")
        # The handoff and the report quote the requirement and the check by value.
        _, handoff = self.at("handoff", **{"product-acceptance": {"unverified": [dict(self.PRIMARY_ROW)]}})
        self.assertIn("- a person sees the built file's text in the product (R-1) | reason: this host has no copy of "
                      "that reader | lower-layer check: TC-1 | owner: the user", full_packet_text(handoff))

    def at(self, stage: str, **accepted: dict) -> tuple[Path, str]:
        with mock.patch.dict(RESULTS, accepted):
            return self.new_run(stage)

    def living_spec(self, run: Path) -> None:
        """R-1's entry in the run's living spec, which a follows ID needs (F3)."""
        living = Path(self.state(run)["repo"]) / knowledge.HOME / "spec.md"
        living.parent.mkdir(parents=True, exist_ok=True)
        living.write_text(LIVING_SPEC, encoding="utf-8")

    def test_a_plan_leaving_a_primary_requirement_out_of_every_follows_is_refused_and_each_named_exit_is_accepted(self) -> None:
        # F3 of docs/shiploop-planning-speed-and-caps-plan-2026-10-28.md: coverage of the primary requirements is a
        # property of the plan, checked where the work items are set, not at the last item's test-spec.
        for way in ("widen the work item", "add a work item"):
            with self.subTest(way):
                run, head = self.new_run("plan", results={"spec": {"primary": ["R-1"]}})
                self.living_spec(run)
                packet = full_packet_text(head)
                self.assertIn("Primary requirements (spec primary), each in a work item's follows: R-1.", packet)
                checked = next(line for line in packet.splitlines() if line.startswith("Checked by: "))
                self.assertIn("a primary requirement in no item's follows", checked)
                command, path, action = printed_callback(head)
                good = self.fill_done(head)
                good = dict(good, work_items=[{key: value for key, value in good["work_items"][0].items()
                                               if key != "follows"}])                # its one work item names no follows
                write_block(path, good)
                reply = self.refused(command, run)
                self.assertIn("no work item of this plan names R-1.", reply)
                self.assertIn("Widen the work item that serves it (its follows and context) or add a work item", reply)
                # The fix is read from the reply: the follows of the row it prints.
                follows = json.loads(re.search(r'"follows": (\[[^\]]*\])', reply).group(1))
                if way == "widen the work item":
                    fixed = dict(good, work_items=[dict(good["work_items"][0], follows=follows)])
                else:
                    added = {"id": "W2", "title": "Serve R-1", "follows": follows, "context": "R-1's change."}
                    fixed = dict(good, work_items=[*good["work_items"], added],
                                 concerns=inner_fixture.no_concerns_map(["W1", "W2"]))
                write_block(path, fixed)
                RefusalRouteTests.accept_after_the_knowledge_files(self, command, run)
                self.assertEqual(self.recorded(run, action)["work_items"], fixed["work_items"])

    def test_a_reflect_and_revise_whose_queue_drops_the_work_item_serving_a_primary_requirement_is_refused(self) -> None:
        queue = [{"id": "W1", "title": "Build it", "context": "All of it."},
                 {"id": "W2", "title": "Serve R-1", "follows": ["R-1"], "context": "R-1's change."}]
        run, head = self.new_run("reflect-and-revise", results={"spec": {"primary": ["R-1"]}, "plan": {"work_items": queue}})
        self.living_spec(run)
        self.assertIn("work items following each now: R-1 W2.", full_packet_text(head))
        command, path, action = printed_callback(head)
        replaced = dict(self.fill_done(head), work_items=[{"id": "W3", "title": "Serve R-1 another way",
                                                           "context": "Replaces W2."}])
        write_block(path, replaced)
        reply = self.refused(command, run)
        self.assertIn("no work item of the queue this result leaves (the completed and current items, then the "
                      "work_items given) names R-1.", reply)
        follows = json.loads(re.search(r'"follows": (\[[^\]]*\])', reply).group(1))
        fixed = dict(replaced, work_items=[dict(replaced["work_items"][0], follows=follows)])
        write_block(path, fixed)
        RefusalRouteTests.accept_after_the_knowledge_files(self, command, run)
        state = self.state(run)
        if state.get("active_improve") is not None:
            nav.save(run, nav.finish_improve(state, state["active_improve"]["action_id"],
                                             {"summary": "Synthetic receipt; no review claim."}))
        self.assertEqual([row["id"] for row in self.state(run)["work_items"]], ["W1", "W3"])
        self.assertEqual(self.state(run)["work_items"][1]["follows"], ["R-1"])


class MessageDesignRouteTests(RealCliCase):
    """The message-design gate through the real CLI (docs/message-design-journal.md 5.4): a plan whose messaging and
    observability rows apply while KNOWLEDGE/architecture.md holds neither the message table nor the decision is refused
    by `check` and by `complete` alike, one refusal naming both, and the result the refusal asks for is accepted."""

    def test_a_plan_whose_rows_apply_without_the_table_or_the_decision_is_refused_by_check_and_complete(self) -> None:
        run, head = self.new_run("plan")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        anchors = {"messaging": "KNOWLEDGE/architecture.md ### Messages",
                   "observability": "KNOWLEDGE/architecture.md AD-1"}
        rows = [{"id": row["id"], "applies": "yes", "decision": "d", "anchor": anchors[row["id"]],
                 "owner_stage": "step-plan"} if row["id"] in anchors else row
                for row in inner_fixture.no_concerns_map(["W1"])["W1"]]
        write_block(path, dict(good, concerns={"W1": rows}))
        architecture = Path(self.state(run)["repo"]) / knowledge.HOME / knowledge.ARCHITECTURE
        checked = self.refused(check_command(command), run)
        self.assertIn("ShipLoop check: the check says no. Write a `### Messages` table in " + str(architecture), checked)
        self.assertIn("\n\nRecord the observability decision as an AD-<n> under ## Decisions in " + str(architecture),
                      checked)
        completed = self.refused(command, run)
        self.assertIn("ShipLoop navigator: Write a `### Messages` table in " + str(architecture), completed)
        self.assertIn("names AD-1, which has no entry there.", completed)
        architecture.parent.mkdir(parents=True, exist_ok=True)
        architecture.write_text(
            "# Architecture\n\n## Interfaces and boundaries\n\n### Messages\n"
            "| Message | Kind | From -> To | Channel | Causes (R-<n>) | Reply or acknowledgment means | "
            "If repeated, late or lost |\n|---|---|---|---|---|---|---|\n"
            "| build | command | person -> CLI | in-process call | R-1 | exit 0: built | repeat rebuilds |\n\n"
            "## Decisions\n- AD-1: errors printed to the terminal, one line each. Accepted.\n", encoding="utf-8")
        RefusalRouteTests.accept_after_the_knowledge_files(self, command, run)
        self.assertEqual(self.recorded(run, action)["concerns"]["W1"][2]["anchor"],
                         "KNOWLEDGE/architecture.md ### Messages")


class OutcomeShapeTests(RealCliCase):
    """The head prints the exact fields of every outcome the stage allows, and each printed shape is accepted."""

    @staticmethod
    def reference_text() -> str:
        return reference.render(nav.new_state("/simulation-only/repo", "Synthetic."), Path("/simulation-only/run"))

    # repeat is retired everywhere (its Until Loop repeats the work instead, not the graph).
    STAGES = {"intake": ("blocked",), "test": ("blocked", "send-back"),
              "system-test-author": ("blocked", "add-work")}

    def fill(self, outcome: str, shape: dict) -> dict:
        """The minimum real content for a printed shape: its own fields, plus the evidence every result cites."""
        block = {**shape, "summary": "What happened in this stage.", "headline": "A step finished.",
                 "evidence_refs": [str(self.evidence)]}
        if outcome == "blocked":
            block["awaiting"] = {"kind": "answer", "question": "Which way?",
                                 "no_default": "Nothing else can proceed."}
        if outcome == "add-work":
            block["work_items"] = [{"id": "W9", "title": "Corrective item", "context": "What it fixes."}]
        return block

    def test_the_head_prints_a_shape_for_every_allowed_outcome_and_how_to_nest_the_result(self) -> None:
        for stage, others in self.STAGES.items():
            with self.subTest(stage=stage):
                _, head = self.new_run(stage)
                self.assertEqual(allowed_outcomes(head), ["done", *others])
                self.assertEqual(sorted(printed_shapes(head)), sorted(others))
                # The packet says "outcome" and "summary" are top-level; the no-wrap rule and the awaiting shapes are
                # reference.md's (re-cut round 2), which the packet points at as reference#blocked.
                self.assertIn('"outcome" and "summary" top-level', self.full_packet(head))
                self.assertIn("reference#blocked", full_packet_text(head))
                self.assertIn("not wrap it in action or result keys", " ".join(self.reference_text().split()))
                self.assertIn('"kind": "present"', self.reference_text())

    def test_each_printed_outcome_shape_is_accepted_through_the_printed_command(self) -> None:
        for stage, others in self.STAGES.items():
            for outcome in others:
                with self.subTest(stage=stage, outcome=outcome):
                    run, head = self.new_run(stage)
                    command, path, action = printed_callback(head)
                    if outcome == "blocked":
                        # blocked's printed line names no concrete awaiting (it varies by kind; reference#blocked
                        # gives it, as test_the_printed_wait_shape_is_accepted_for_a_blocked_result checks), so this
                        # does not parse printed_shapes(head)["blocked"] as JSON.
                        block = self.fill("blocked", {"outcome": "blocked"})
                    else:
                        shape = first_object(printed_shapes(head)[outcome])
                        self.assertEqual(shape["outcome"], outcome)
                        block = self.fill(outcome, shape)
                    write_block(path, block)
                    self.accepted(command)
                    self.assertEqual(self.recorded(run, action)["outcome"], outcome)

    def test_the_printed_wait_shape_is_accepted_for_a_blocked_result(self) -> None:
        for kind in ("present", "answer"):
            with self.subTest(kind=kind):
                run, head = self.new_run()
                command, path, _ = printed_callback(head)
                line = printed_shapes(head)["blocked"]
                # The awaiting shapes are no longer printed in the packet (reference#blocked): take them from the source.
                self.assertIn("reference#blocked", line)
                # "(optional)" is a prose annotation on the options field, not part of the JSON value.
                forms = [first_object(text.replace(" (optional)", ""))
                        for text in re.findall(r'\{"kind": [^}]*\}', nav.AWAITING_SHAPE)]
                wait = next(form for form in forms if form["kind"] == kind)
                wait = {key: ("Why nothing else can proceed." if key == "no_default" else
                              ["The person does the step."] if key == "steps" else
                              "What they report." if key == "report" else
                              ["First choice.", "Second choice."] if key == "options" else "Which one?")
                        for key in wait}
                wait["kind"] = kind
                write_block(path, {**self.fill("blocked", {"outcome": "blocked"}), "awaiting": wait})
                self.accepted(command)
                self.assertEqual(self.state(run)["status"], "blocked")

    def test_a_blocked_result_built_from_the_done_template_is_still_refused(self) -> None:
        """The failure the shapes prevent: change the outcome of the done template and keep its other fields."""
        run, head = self.new_run("plan")
        command, path, _ = printed_callback(head)
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        template.update(outcome="blocked", summary="Stopped.", headline="Stopped.",
                        evidence_refs=[str(self.evidence)])
        write_block(path, template)
        self.assertIn("a blocked result does not carry work_items, assumptions", self.refused(command, run))

    def test_the_release_plan_template_carries_the_entry_its_gate_requires(self) -> None:
        _, head = self.new_run("release-plan")
        template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
        self.assertEqual(sorted(template["consumer_entry"]), ["how", "sources"])

    def test_the_opening_shiploop_writes_names_the_four_opening_headings(self) -> None:
        run, head = self.new_run("spec")
        command, path, _ = printed_callback(head)
        write_block(path, dict(self.done_fields(), primary=self.fill_done(head)["primary"], defaults=[]))  # F6: and R-1's entry
        handoff = self.handoff_of(self.accepted(command))
        opening, _receipt = self.started_child(run)
        for name in nav.OPENING_SECTIONS:
            self.assertIn(f"## {name}\n", opening.read_text(encoding="utf-8"))  # the opening ShipLoop froze into start.json
            self.assertNotIn(f"## {name}\n", handoff)  # the handoff no longer prints an opening template to fill


class LoopRefusalRouteTests(RealCliCase):
    """A loop stage refused because its loop never ran is told the command that runs it, and that command works."""

    def follow_start(self, reply: str) -> Path:
        """Do what the refusal says: run its start command, follow each instruction to complete, return the receipt."""
        start = re.search(r"Start it with: (.*?)  and follow", reply, re.S).group(1)
        words = shlex.split(start)
        self.assertEqual(words[-2], "<")
        packet = json.loads(subprocess.run(words[:-2], input=Path(words[-1]).read_text(), text=True,
                                           capture_output=True, check=True, timeout=60).stdout)
        while packet["status"] == "active":
            packet = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(TRIVIAL), text=True,
                                               capture_output=True, check=True, timeout=60).stdout)
        self.assertEqual(packet["status"], "complete")
        return Path(re.search(r"no receipt exists at (\S+)\.", reply).group(1))

    def test_done_before_the_loop_ran_is_told_the_start_command_and_following_it_is_accepted(self) -> None:
        # test-green is folded into test (8-stage loop, 2026-10-10), and verify, which took static-checks, is retired
        # (design T §9.1 2b-4c): document, the step's last model stage, is the other loop this route covers.
        for stage, following in (("test", ("document",)), ("document", ("document", "reflect-and-revise"))):
            with self.subTest(stage=stage):
                run, head = self.new_run(stage, entered=True)
                command, path, action = printed_callback(head)
                block = {**self.done_fields(), **RESULTS.get(stage, {})}
                write_block(path, block, loop=False)
                reply = self.refused(command, run)
                self.assertIn(f"the {stage} loop has not run: no receipt exists at", reply)
                # The packet prints the one start command (owner, 2026-10-16), and the refusal reply carries the same one.
                printed = LoopBlock(full_packet_text(head)).command
                self.assertTrue(printed)
                self.assertIn("Start it with: " + printed + "  and follow", reply)
                self.assertNotIn("in evidence_refs", reply)  # ShipLoop lists the receipt itself (U10, X-15)
                receipt = self.follow_start(reply)
                write_block(path, block, loop=False)  # the same result: the receipt is not in its evidence_refs
                self.accepted(command)
                self.assertIn(nav.current_stage(self.state(run)), following)
                recorded = self.state(run)
                kept = (recorded["accepted"].get(action) or recorded["active_improve"]["seed_result"])["evidence_refs"]
                self.assertEqual(kept, [*block["evidence_refs"], str(receipt)])

    def test_send_back_before_the_loop_stopped_is_told_to_run_it_until_it_stops_blocked(self) -> None:
        run, head = self.new_run("test", entered=True)
        command, path, _ = printed_callback(head)
        block = {**self.done_fields(), "outcome": "send-back", "summary": "The step plan cannot be met as written."}
        write_block(path, block, loop=False)
        reply = self.refused(command, run)
        self.assertIn("the test loop has not run", reply)
        self.assertIn("until its status is stopped: report continuation_assessment blocked", reply)
        start = re.search(r"Start it with: (.*?)  and follow", reply, re.S).group(1)
        words = shlex.split(start)
        packet = json.loads(subprocess.run(words[:-2], input=Path(words[-1]).read_text(), text=True,
                                           capture_output=True, check=True, timeout=60).stdout)
        packet = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(BLOCKED_REPORT), text=True,
                                           capture_output=True, check=True, timeout=60).stdout)
        self.assertEqual(packet["status"], "stopped")
        self.assertIn("Then submit send-back again", reply)
        write_block(path, block, loop=False)
        self.accepted(command)
        self.assertEqual(nav.current_stage(self.state(run)), "step-plan")

    def test_citing_a_receipt_nobody_wrote_is_still_refused(self) -> None:
        for stage in ("test", "document"):
            with self.subTest(stage=stage):
                run, head = self.new_run(stage, entered=True)
                command, path, _ = printed_callback(head)
                write_block(path, self.done_fields(), loop=False)
                named = Path(re.search(r"no receipt exists at (\S+)\.", self.refused(command, run)).group(1))
                write_block(path, {**self.done_fields(), "evidence_refs": [str(self.evidence), str(named)]},
                            loop=False)
                self.assertFalse(named.exists())
                reply = self.refused(command, run)
                self.assertTrue("evidence_refs cite files that do not exist" in reply
                                or f"the {stage} loop has not run" in reply, reply)


class PathHandlingRouteTests(RealCliCase):
    """Script-owned path handling (efficiency plan U10, rev 4 Step 3.2): the printed callback has no ``--result`` flag and
    ``complete`` reads the one path it would have named, a symbol-led evidence path is expanded and checked by one reader
    before any gate, and the loop receipt is listed by ShipLoop when the result leaves it out."""

    def test_the_printed_callback_has_no_result_flag_and_complete_reads_the_inbox_path(self) -> None:
        run, head = self.new_run()
        command, path, action = printed_callback(head)
        self.assertNotIn("--result", command)
        self.assertEqual(path, run / "inbox" / (action + ".md"))  # the label names the one path to write
        import shiploop_status_hook as status_hook
        self.assertEqual(status_hook._verb(command), ("complete", None))                 # the hook still reads the verb
        self.assertIsNone(status_hook._verb(check_command(command)))   # a check prints no packet
        write_block(path, self.done_fields())
        self.assertIn("| discovery |", self.accepted(command))
        self.assertIn(action, self.state(run)["accepted"])

    def test_complete_given_another_result_path_is_refused_naming_the_path_and_the_named_path_is_accepted(self) -> None:
        run, head = self.new_run()
        command, path, _ = printed_callback(head)
        other = path.with_name("elsewhere.md")
        write_block(other, self.done_fields())
        reply = self.refused(command + " --result=" + shlex.quote(str(other)), run)
        self.assertIn("navigator result path must be the current generated path: " + str(path), reply)
        write_block(path, self.done_fields())
        self.accepted(command + " --result=" + shlex.quote(str(path)))  # the flag is still read when given

    def test_a_leading_symbol_in_evidence_refs_is_expanded_checked_and_stored_absolute(self) -> None:
        run, head = self.new_run()
        command, path, action = printed_callback(head)
        repo, home = self.repo_of(run), self.repo_of(run) / knowledge.HOME
        (run / "notes").mkdir(exist_ok=True)
        (run / "notes" / "x.md").write_text("a note\n")
        home.mkdir(parents=True, exist_ok=True)
        (home / "spec.md").write_text("# Spec\n")
        guide = nav._reference_dir(None) / "navigator.md"
        symbols = {"RUN/notes/x.md": run / "notes" / "x.md", "RUN/notes/x.md#top": str(run / "notes" / "x.md") + "#top",
                   "WORKTREE/a.txt": repo / "a.txt", "KNOWLEDGE/spec.md": home / "spec.md", "GUIDES/navigator.md": guide}
        write_block(path, {**self.done_fields(), "evidence_refs": [str(self.evidence), *symbols]})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["evidence_refs"],
                         [str(self.evidence), *(str(value) for value in symbols.values())])

    def test_a_missing_symbol_led_path_and_an_unknown_root_are_refused_and_the_absolute_path_is_accepted(self) -> None:
        run, head = self.new_run()
        command, path, action = printed_callback(head)
        write_block(path, {**self.done_fields(), "evidence_refs": ["RUN/notes/missing.md"]})
        self.assertIn("evidence_refs cite files that do not exist: " + str(run / "notes" / "missing.md"),
                      self.refused(command, run))
        write_block(path, {**self.done_fields(), "evidence_refs": [str(self.evidence), "SCRATCH/x.md"]})
        reply = self.refused(command, run)
        self.assertIn("evidence_refs[1] starts with SCRATCH/, which is not a root ShipLoop defines "
                      "(GUIDES, KNOWLEDGE, RUN, WORKTREE); write the absolute path", reply)
        # HOME was the knowledge home's symbol until decision 19 (2026-10-18): one supported version, so it is refused
        # like any other unknown root, and the refusal names KNOWLEDGE among the roots.
        write_block(path, {**self.done_fields(), "evidence_refs": [str(self.evidence), "HOME/spec.md"]})
        self.assertIn("evidence_refs[1] starts with HOME/, which is not a root ShipLoop defines "
                      "(GUIDES, KNOWLEDGE, RUN, WORKTREE)", self.refused(command, run))
        write_block(path, self.done_fields())  # the correction the refusal names
        self.accepted(command)
        self.assertIn(action, self.state(run)["accepted"])

    def test_assumption_evidence_is_expanded_before_its_gate_and_stored_absolute(self) -> None:
        run, head = self.new_run("plan")
        command, path, action = printed_callback(head)
        (run / "notes").mkdir(exist_ok=True)
        (run / "notes" / "probe.txt").write_text("the probe's captured output\n")
        block = self.fill_done(head)
        block["assumptions"] = [{"id": "A1", "assumption": "x holds", "disposition": "evidenced",
                                 "evidence": ["RUN/notes/probe.txt"]}]
        write_block(path, block)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["assumptions"][0]["evidence"], [str(run / "notes" / "probe.txt")])

    def test_a_result_without_the_loop_receipt_is_accepted_once_the_receipt_is_complete_and_lists_it(self) -> None:
        for stage in ("test", "document"):
            with self.subTest(stage=stage):
                run, head = self.new_run(stage, entered=True)
                command, path, action = printed_callback(head)
                receipt = finish_loop(run, outcome="done")
                block = {**self.done_fields(), **RESULTS.get(stage, {})}
                self.assertNotIn(str(receipt), block["evidence_refs"])
                write_block(path, block, loop=False)
                self.accepted(command)
                recorded = self.state(run)
                kept = (recorded["accepted"].get(action) or recorded["active_improve"]["seed_result"])["evidence_refs"]
                self.assertEqual(kept, [*block["evidence_refs"], str(receipt)])

    def test_a_replay_of_a_result_that_left_the_receipt_out_is_idempotent_and_a_changed_one_is_refused(self) -> None:
        """The run records the result with the receipt ShipLoop listed; the same file submitted again is the same result."""
        for stage in ("test", "document"):
            with self.subTest(stage=stage):
                run, head = self.new_run(stage, entered=True)
                command, path, action = printed_callback(head)
                finish_loop(run, outcome="done")
                block = {**self.done_fields(), **RESULTS.get(stage, {})}
                write_block(path, block, loop=False)
                self.accepted(command)
                recorded = self.state(run)
                again = self.run_printed(command)
                self.assertEqual(again.returncode, 0, again.stdout + again.stderr)          # the replay is accepted ...
                self.assertEqual(self.state(run), recorded)                                  # ... and changes nothing
                write_block(path, {**block, "summary": "A different summary."}, loop=False)
                # A changed result is not a replay.  Document's accepted result waits for its step review (design T §8),
                # so the refusal there names that stage before any replay comparison.
                self.assertIn("conflicting producer replay" if stage == "test" else "step awaits its Improve stage",
                              self.refused(command, run))
                self.assertEqual(self.state(run), recorded)

    def test_a_result_that_lists_the_receipt_keeps_one_entry_of_it(self) -> None:
        run, head = self.new_run("test", entered=True)
        command, path, action = printed_callback(head)
        receipt = finish_loop(run, outcome="done")
        write_block(path, with_receipt(self.done_fields(), receipt), loop=False)
        self.accepted(command)
        recorded = self.state(run)
        kept = (recorded["accepted"].get(action) or recorded["active_improve"]["seed_result"])["evidence_refs"]
        self.assertEqual(kept.count(str(receipt)), 1)

    def test_an_active_receipt_is_still_refused_and_is_not_listed(self) -> None:
        run, head = self.new_run("test", entered=True)
        command, path, _ = printed_callback(head)
        state = self.state(run)
        action = nav.current_action(state)["id"]
        contract_file = run / loops.contract_path(action)
        started = subprocess.run(shlex.split(LoopBlock(full_packet_text(head)).command)[:-2], text=True, capture_output=True,
                                 input=contract_file.read_text(encoding="utf-8"), timeout=60)
        self.assertEqual(started.returncode, 0, started.stderr)
        write_block(path, self.done_fields(), loop=False)
        self.assertIn("is still active", self.refused(command, run))


# A command that is not a test runner: it exits 0 and prints no test count, so as suite focused it cannot be counted.
PIPELINE = "[ \"$(echo Hello | wc -c | tr -d ' ')\" = 6 ] && echo Hello | grep -qx Hello"
COUNTED = "printf '=== 1 passed in 0.01s ===\\n'"
COUNTED_FAILURE = "printf '=== 1 failed in 0.01s ===\\n'; exit 1"


class UncountedCommandRouteTests(RealCliCase):
    """A recorded command ShipLoop cannot count is refused where it runs, and the refusal names the exit that works.

    system-test runs commands that system-test-author recorded and cannot edit them, so "give the command ids" is
    no way out there: the exit is add-work, and the command is recorded again as suite check.
    """

    def at_system_test(self, command: str, suite: str = "focused") -> tuple[Path, str, str, Path]:
        """A run at system-test whose recorded system command is ``command``; its directory, head, callback, result."""
        recorded = {"system-test-author": {"system_commands": [{"command": command, "suite": suite}]}}
        with mock.patch.dict(RESULTS, recorded):
            run, head = self.new_run("system-test")
        callback, path, _ = printed_callback(head)
        write_block(path, {**self.done_fields(), "assumptions": []})
        return run, head, callback, path

    @staticmethod
    def named_exit(reply: str) -> tuple[str, str]:
        """The outcome the refusal says to report and the result field it says to record the command in."""
        outcome = re.search(r"Report outcome ([\w-]+) now", reply).group(1)
        field = re.search(r"as suite check in (\w+)\.", reply).group(1)
        return outcome, field

    def test_an_uncounted_system_command_is_refused_naming_add_work_and_check(self) -> None:
        run, _, callback, _ = self.at_system_test(PIPELINE)
        reply = self.refused(callback, run)
        self.assertIn("could not read how many tests it ran", reply)
        self.assertIn("system-test-author recorded this command and system-test cannot edit it", reply)
        self.assertIn("belongs in suite `check`, judged by its exit code", reply)
        self.assertEqual(self.named_exit(reply), ("send-back", "system_commands"))
        # The two lines that sent the model the wrong way: edit the command, or fix the code.
        self.assertNotIn("Give the command ids", reply)
        self.assertNotIn("Fix the code so every command passes", reply)
        self.assertIn("Refused runs for this action so far: 1 (base, candidate and mutation runs together); send-back "
                      "does not wait for them.", reply)

    def test_the_add_work_the_refusal_names_is_accepted_with_one_corrective_item(self) -> None:
        run, head, callback, path = self.at_system_test(PIPELINE)
        outcome, field = self.named_exit(self.refused(callback, run))
        # What to submit is read from the reply (outcome, the field to record in) and the packet's printed shape.
        shape = first_object(printed_shapes(head)[outcome])
        write_block(path, {**shape, "summary": f"Record `{PIPELINE}` as suite check in {field}.",
                           "evidence_refs": [str(self.evidence)]})
        self.accepted(callback)
        state = self.state(run)
        self.assertEqual(nav.current_stage(state), "system-test-author")

    def test_the_same_pipeline_as_done_is_still_refused_and_only_add_work_re_records_it(self) -> None:
        run, _, callback, path = self.at_system_test(PIPELINE)
        self.named_exit(self.refused(callback, run))  # the refusal names its exit before the gate is tried again
        again = self.refused(callback, run)
        self.assertIn("could not read how many tests it ran", again)
        self.assertIn("Refused runs for this action so far: 2 (base, candidate and mutation runs together)", again)
        # Recording it as a check here is not an exit: system-test reruns what was recorded, so the gate holds.
        write_block(path, {**self.done_fields(), "assumptions": [],
                           "system_commands": [{"command": PIPELINE, "suite": "check"}]})
        self.assertIn("could not read how many tests it ran", self.refused(callback, run))

    def test_a_pipeline_recorded_as_a_check_and_a_counted_focused_command_pass(self) -> None:
        for command, suite in ((PIPELINE, "check"), (COUNTED, "focused")):
            with self.subTest(suite=suite):
                run, _, callback, _ = self.at_system_test(command, suite)
                self.accepted(callback)
                self.assertEqual(nav.current_stage(self.state(run)), "product-acceptance")

    def test_a_counted_failure_keeps_its_own_reply(self) -> None:
        run, _, callback, _ = self.at_system_test(COUNTED_FAILURE)
        reply = self.refused(callback, run)
        self.assertIn("-> exit 1", reply)
        self.assertIn("Report add-work for a product defect or send-back to system-test-author", reply)
        self.assertNotIn("Fix the code so every command passes", reply)
        self.assertNotIn("Report outcome send-back now", reply)

    def test_at_a_stage_whose_commands_the_step_plan_recorded_the_reply_keeps_ids_and_a_flag_and_adds_check(self) -> None:
        recorded = {"step-plan": {**RESULTS["step-plan"], "test_commands": [
            {"command": "echo hi | grep -q hi", "suite": "focused", "criteria": ["C1"]},  # passes, prints no count
            RESULTS["step-plan"]["test_commands"][1]]}}
        with mock.patch.dict(RESULTS, recorded):
            run, head = self.new_run("test")  # test-red is folded into test
        callback, path, _ = printed_callback(head)
        write_block(path, self.done_fields())
        reply = self.refused(callback, run)
        self.assertIn("Give the command ids and a runner flag that prints test names", reply)
        self.assertIn("for a command that is not a test runner, record it as suite `check`", reply)
        self.assertNotIn("Report outcome add-work now", reply)
        self.assertNotIn("Report outcome send-back now", reply)


class InnerGateRouteTests(RealCliCase):
    """The 8-stage inner gates (2026-10-10): each refusal names its fault, and the exit it names is accepted.

    Every case submits through the real CLI with the stage's Until Loop run first (write_block), so the refusal is the
    gate's own, not the loop check's.
    """

    def submit_until_gate(self, command: str, run: Path) -> str:
        """The refusal for ``command``, after writing any knowledge files a close names first (another gate)."""
        reply = self.refused(command, run)
        if "keeps this run's planning knowledge in the repository" in reply:
            for named in re.findall(r"^- (/\S+)$", reply, re.M):
                Path(named).parent.mkdir(parents=True, exist_ok=True)
                Path(named).write_text("What this file records.\n", encoding="utf-8")
            reply = self.refused(command, run)
        return reply

    def step_plan(self) -> tuple[Path, str, Path, str, dict]:
        run, head = self.new_run("step-plan")
        command, path, action = printed_callback(head)
        return run, command, path, action, self.fill_done(head)

    def test_a_step_plan_with_test_commands_and_no_check_row_takes_check_na(self) -> None:
        run, command, path, action, good = self.step_plan()
        no_check = {**good, "test_commands": [row for row in good["test_commands"] if row["suite"] != "check"]}
        write_block(path, no_check)
        reply = self.refused(command, run)
        self.assertIn("test_commands has no check row", reply)
        self.assertIn("give check_na with the reason there is none", reply)
        write_block(path, {**no_check, "check_na": ""})
        self.assertIn("check_na must be nonblank text", self.refused(command, run))
        write_block(path, {**good, "check_na": "No lint for a text file."})
        self.assertIn("test_commands has a check row, so drop check_na", self.refused(command, run))
        write_block(path, {**no_check, "check_na": "No lint, type or build command applies to a text file."})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["check_na"],
                         "No lint, type or build command applies to a text file.")

    @staticmethod
    def two_steps(good: dict) -> dict:
        """``good`` split into two steps that both serve its criterion, so a minimum regression has a step to run at."""
        first = dict(good["steps"][0], id="S1")
        return {**good, "steps": [first, dict(first, id="S2", task="Finish built.txt", deps=["S1"])]}

    def test_a_plan_of_two_steps_marks_a_minimum_regression_or_gives_minimum_na(self) -> None:
        """Design T §9.1 2d (owner 2026-10-28: "gradations of test suites to be run"): a step before the last runs only a
        regression command marked minimum, so a plan of two or more steps marks one or says why it has none; the
        refusal names both routes, and each is accepted."""
        run, command, path, action, good = self.step_plan()
        two = self.two_steps(good)
        write_block(path, two)
        reply = self.refused(command, run)
        self.assertIn('marks no regression command "minimum": true', reply)
        self.assertIn('Mark the fast regression command that shows nothing basic broke "minimum": true', reply)
        self.assertIn("or give minimum_na with the reason there is none", reply)
        write_block(path, {**two, "minimum_na": " "})
        self.assertIn("minimum_na must be nonblank text", self.refused(command, run))
        marked = [dict(row, minimum=True) if row["suite"] == "regression" else row for row in two["test_commands"]]
        write_block(path, {**two, "test_commands": marked, "minimum_na": "No fast suite."})
        self.assertIn('a regression command is marked "minimum": true, so drop minimum_na', self.refused(command, run))
        write_block(path, {**two, "minimum_na": "The only retained suite is the whole one; it is fast."})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["minimum_na"], "The only retained suite is the whole one; it is fast.")
        run, command, path, action, good = self.step_plan()
        write_block(path, {**two, "test_commands": marked})
        self.accepted(command)
        self.assertEqual([row.get("minimum") for row in self.recorded(run, action)["test_commands"]],
                         [None, True, None])

    def test_an_expectation_without_a_check_is_refused_and_the_one_with_its_check_is_accepted(self) -> None:
        run, command, path, action, good = self.step_plan()
        unchecked = [{key: value for key, value in good["expectations"][0].items() if key != "check"}]
        write_block(path, {**good, "expectations": unchecked})
        self.assertIn("expectations[0] has id, state, statement, steps and check", self.refused(command, run))
        write_block(path, {**good, "expectations": [{**unchecked[0], "check": "test ! -e built.txt"}]})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["expectations"][0]["check"], "test ! -e built.txt")

    def test_an_existing_step_path_without_a_works_expectation_is_refused_until_one_lists_it(self) -> None:
        run, command, path, action, good = self.step_plan()
        existing = "a.txt"  # every fixture repository commits it
        self.assertTrue((self.repo_of(run) / existing).is_file())
        touching = {**good, "paths": ["built.txt", existing],
                    "steps": [dict(good["steps"][0], paths=["built.txt", existing])]}
        write_block(path, touching)
        reply = self.refused(command, run)
        self.assertIn("these step paths have no expectation listing them in paths: a.txt (step S1, needs works or "
                      "broken)", reply)
        works = {"id": "E2", "state": "works", "statement": "a.txt holds its line.", "steps": ["S1"],
                 "paths": [existing], "check": "grep -q x a.txt"}
        write_block(path, {**touching, "expectations": [*good["expectations"], works]})
        self.accepted(command)
        self.assertEqual([row["id"] for row in self.recorded(run, action)["expectations"]], ["E1", "E2"])

    def test_a_new_step_path_without_an_absent_expectation_is_refused_until_one_lists_it(self) -> None:
        run, command, path, action, good = self.step_plan()
        good = {**good, "steps": [dict(good["steps"][0], paths=["built.txt"])]}   # the step names its path (optional)
        write_block(path, {**good, "expectations": []})
        reply = self.refused(command, run)
        self.assertIn("built.txt (step S1, needs absent)", reply)
        # A works expectation does not cover a path that is not there: the gate names the state a new path needs.
        wrong = dict(good["expectations"][0], state="works", check="test -f built.txt")
        write_block(path, {**good, "expectations": [wrong]})
        self.assertIn("A new path needs an absent expectation", self.refused(command, run))
        write_block(path, good)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["expectations"][0]["state"], "absent")

    def test_a_skill_locator_that_does_not_exist_is_refused_and_dropping_the_locator_is_accepted(self) -> None:
        run, command, path, action, good = self.step_plan()
        missing = str(self.base / "no-such-skill" / "SKILL.md")
        skill = {"name": "review", "why": "Review the new file's wording.", "locator": missing}
        write_block(path, {**good, "steps": [dict(good["steps"][0], skills=[skill])]})
        reply = self.refused(command, run)
        self.assertIn("step S1 skill review: locator " + missing + " does not exist", reply)
        self.assertIn("drop the locator", reply)
        kept = {key: value for key, value in skill.items() if key != "locator"}
        write_block(path, {**good, "steps": [dict(good["steps"][0], skills=[kept])]})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["steps"][0]["skills"], [kept])

    def test_test_spec_cases_and_focused_ids_must_match_both_ways(self) -> None:
        """The consumer contract's test_cases gate (3.3; it replaced the feature test-spec.md check): each fault's line 1
        names the fix, the result file and the same command, and the corrected result is accepted through it."""
        run, head = self.new_run("test-spec")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        case = TEST_CASES[0]
        faults = [({**good, "test_cases": TEST_CASES + [dict(case, id="TC-2")]}, "Fix the case IDs in ",
                   "Not listed by a focused command of W1: TC-2."),
                  ({key: value for key, value in good.items() if key != "test_cases"}, "Add test_cases to ",
                   "Focused IDs: TC-1."),
                  ({**good, "test_cases": [dict(case, criterion="C9")]}, "Fix the case criteria in ",
                   "TC-1 names C9; the criteria are C1."),
                  ({**good, "test_cases": [dict(case, requirement="R-12")]}, "Fix case requirements in ",
                   "TC-1 names R-12.")]
        for block, fix, detail in faults:
            with self.subTest(fix):
                write_block(path, block)
                reply = self.submit_until_gate(command, run)
                self.assertIn("ShipLoop navigator: " + fix + str(path) + ", then run the same callback again.\n",
                              reply)
                self.assertIn(detail, reply)
        write_block(path, good)
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["test_cases"], TEST_CASES)

    def test_reflect_and_revise_needs_a_skill_decision_and_an_update_names_an_existing_skill(self) -> None:
        run, head = self.new_run("reflect-and-revise")
        command, path, action = printed_callback(head)
        good = self.fill_done(head)
        write_block(path, {key: value for key, value in good.items() if key != "skill"})
        reply = self.submit_until_gate(command, run)
        self.assertIn('reflect-and-revise needs skill: {"decision": "none" | "reuse" | "update" | "create"', reply)
        missing = str(self.repo_of(run) / ".claude" / "skills" / "hello" / "SKILL.md")
        write_block(path, {**good, "skill": {"decision": "update", "reason": "The step repeated.", "path": missing,
                                             "evidence": ["W1 S1"]}})
        self.assertIn("the skill decision names a SKILL.md that does not exist: " + missing,
                      self.submit_until_gate(command, run))
        outside = Path(self.repo_of(run)).parent / "outside-skill" / "SKILL.md"
        outside.parent.mkdir(parents=True, exist_ok=True)
        outside.write_text("---\nname: outside\ndescription: Outside repo\n---\nBody\n", encoding="utf-8")
        write_block(path, {**good, "skill": {"decision": "create", "reason": "Outside repo.",
                                             "path": str(outside), "evidence": ["W1 S1"]}})
        self.assertIn("the skill decision path must be inside the repository",
                      self.submit_until_gate(command, run))
        write_block(path, {**good, "skill": SKILL_NONE})
        self.accepted(command)
        self.assertEqual(self.recorded(run, action)["skill"], SKILL_NONE)


# Stages whose accepted result starts an Improve child (the planning reviews, the item's last implement step and the
# last item's reflect-and-revise), declared here and not read from the navigator.  test-spec starts none (2026-10-26).
CHECKPOINTS = ("spec", "test-strategy", "plan", "step-plan", "document", "reflect-and-revise",
               "system-test-author", "release-plan")
# Stages ShipLoop records by script when its own checks leave nothing to do (every expectation matches; the item's diff
# touches no code or test path); a walk sees their history row, not a packet.
SCRIPT_RECORDED = ("validate-existing", "document")
# The stages whose minimal done result is refused for work the model has not done yet, and the exits the
# refusals name: the knowledge files the run keeps in the repository, and the loop that was never started.
EXPECTED_ROUTES = {
    # Only prepare asks for files: since consumer contract 4c the later closes need environment.md alone, which the walk's
    # earlier stages already wrote (no feature file, no outcome sections).
    "prepare": ["knowledge files"],
}


class EveryStageRouteTests(RealCliCase):
    """Walk the whole graph through the real CLI by following only what each packet and refusal prints."""

    def follow(self, stage: str, reply: str, block: dict) -> str:
        """Do what a refusal names, edit ``block`` if it says to, and name the route taken."""
        if "keeps this run's planning knowledge in the repository" in reply:
            for path in re.findall(r"^- (/\S+)$", reply, re.M):
                Path(path).parent.mkdir(parents=True, exist_ok=True)
                Path(path).write_text("What this file records.\n", encoding="utf-8")
            return "knowledge files"
        if "Write these sections in " in reply:
            path = Path(re.search(r"Write these sections in (\S+), in detail", reply).group(1))
            headings = re.findall(r"'(## [^']+)'", reply)
            path.write_text("".join(f"{heading}\nWhat the run learned.\n\n" for heading in headings), encoding="utf-8")
            return "outcome sections"
        if "has not run: no receipt exists at" in reply:
            start = re.search(r"Start it with: (.*?)  and follow", reply, re.S).group(1)
            words = shlex.split(start)
            packet = json.loads(subprocess.run(words[:-2], input=Path(words[-1]).read_text(), text=True,
                                               capture_output=True, check=True, timeout=60).stdout)
            while packet["status"] == "active":
                packet = json.loads(subprocess.run(packet["done_argv"], input=json.dumps(TRIVIAL), text=True,
                                                   capture_output=True, check=True, timeout=60).stdout)
            return "start the loop"  # the receipt is listed by ShipLoop (U10): the same result is submitted again
        if "give the reason in red_na" in reply:
            block["red_na"] = "The tests already pass: they characterise existing behaviour."
            return "red_na"
        self.fail(f"{stage}: the refusal names no exit this test can follow:\n{reply}")

    def test_every_stage_accepts_its_printed_template_filled_minimally(self) -> None:
        run, head = self.new_run()
        taken: dict[str, list[str]] = {}
        for stage in EXPECTED_STAGES:
            header = next(row for row in head.splitlines() if row.startswith("ShipLoop navigator | "))
            if stage in SCRIPT_RECORDED and not header.startswith(f"ShipLoop navigator | {stage} | "):
                state = self.state(run)
                self.assertIn(stage, [row["stage"] for row in state["history"]])
                if stage in CHECKPOINTS:
                    # A left-out document still owns its step's review (design T section 9 row 2): the recorded result
                    # started it, and the previous stage's callback printed its packet.
                    self.assertIn("       " + nav.IMPROVE_ARGUMENT_PREFIX, head)
                    state = nav.finish_improve(state, state["active_improve"]["action_id"],
                                               {"summary": "Synthetic receipt; no review claim."})
                    nav.save(run, state)
                    result = self.cli("next", "--run-dir", str(run))
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    head = result.stdout
                continue
            self.assertTrue(header.startswith(f"ShipLoop navigator | {stage} | "), header)
            command, path, action = printed_callback(head)
            self.assertNotIn("<", command, stage)  # a complete command: only the result's content is left to write
            if stage == "implement":
                (self.repo_of(run) / "built.txt").write_text("hello\n")  # the work the step plan's step did
            block = self.fill_done(head)
            write_block(path, block)
            routes, result = [], self.run_printed(command)
            while result.returncode != 0:
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                routes.append(self.follow(stage, result.stdout + result.stderr, block))
                self.assertLess(len(routes), 4, f"{stage}: still refused after {routes}")
                write_block(path, block)
                result = self.run_printed(command)
            if routes:
                taken[stage] = routes
            if stage in CHECKPOINTS:
                # The accepted result starts an Improve child: ShipLoop binds its recorded card at the transition, so
                # the first packet is the two instructions with no bind command (re-cut 2026-10-11).
                self.assertIn("       " + nav.IMPROVE_ARGUMENT_PREFIX, result.stdout)
                self.assertNotIn("improve-bind", result.stdout)
                state = self.state(run)
                state = nav.finish_improve(state, action, {"summary": "Synthetic receipt; no review claim."})
                nav.save(run, state)
                result = self.cli("next", "--run-dir", str(run))
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            head = result.stdout
        self.assertEqual(taken, EXPECTED_ROUTES)
        self.assertEqual(self.state(run)["status"], "done")
        self.assertIn("It's all complete.", head)

    def test_each_inner_template_prints_every_field_its_gate_requires(self) -> None:
        """A model fills the printed template; a field the gate refuses without must be in it (S-3).

        Fails on the 2026-10-10 engine: the step-plan template prints no expectations and no step skills, and the
        reflect-and-revise template prints no skill decision, while each gate refuses a done result without them.
        """
        required = {"step-plan": ("expectations",), "reflect-and-revise": ("skill",)}
        for stage, fields in required.items():
            with self.subTest(stage=stage):
                _run, head = self.new_run(stage)
                template = store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])
                for field in fields:
                    self.assertIn(field, template)
                if stage == "step-plan":
                    for step in template["steps"]:
                        self.assertIn("skills", step)

    def one_outcome(self, stage: str, outcome: str) -> str | None:
        """Submit one stage's printed shape for ``outcome`` through its printed command; the problem, or None."""
        try:
            run, head = self.new_run(stage)
            command, path, action = printed_callback(head)
            if outcome == "blocked":
                # blocked's printed line names no concrete awaiting (it varies by kind; reference#blocked gives
                # it), so this builds a valid wait directly instead of parsing the printed line as JSON.
                block = {"outcome": "blocked", "summary": "What happened in this stage.",
                         "headline": "A step finished.", "evidence_refs": [str(self.evidence)],
                         "awaiting": {"kind": "answer", "question": "Which way?",
                                      "no_default": "Nothing else can proceed."}}
            else:
                shape = first_object(printed_shapes(head)[outcome])
                block = {**shape, "summary": "What happened in this stage.", "headline": "A step finished.",
                         "evidence_refs": [str(self.evidence)]}
                if outcome == "add-work":
                    block["work_items"] = [{"id": "W9", "title": "Corrective item", "context": "What it fixes."}]
            write_block(path, block)
            result = self.run_printed(command)
            if result.returncode != 0:
                return f"{stage} {outcome}: refused:\n{result.stdout}{result.stderr}"
            if self.recorded(run, action)["outcome"] != outcome:
                return f"{stage} {outcome}: recorded as {self.recorded(run, action)['outcome']}"
        except Exception as error:  # noqa: BLE001 - reported with its stage and outcome below
            return f"{stage} {outcome}: {type(error).__name__}: {error}"
        return None

    def test_every_printed_outcome_shape_is_accepted_at_every_stage(self) -> None:
        pairs = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            heads = list(pool.map(lambda stage: self.new_run(stage)[1], EXPECTED_STAGES))
        for stage, head in zip(EXPECTED_STAGES, heads):
            # Every allowed outcome other than done has its printed shape (so the pairs cannot be empty), and the
            # callback line is a complete command: no placeholder left for the model to invent.
            self.assertEqual(sorted(printed_shapes(head)), sorted(o for o in allowed_outcomes(head) if o != "done"),
                             stage)
            self.assertNotIn("<", printed_callback(head)[0], stage)
            pairs += [(stage, outcome) for outcome in sorted(printed_shapes(head))]
        # 23 stages * blocked, + send-back on the 5 INNER stages from test-spec to document and on system-test and
        # release-verify (S1.5), + add-work on the 9 OUTER stages = 39 (41 before verify retired, design T §9.1 2b-4c;
        # repeat is retired everywhere, which dropped it from every stage's default outcomes; was 55 over the 8-stage
        # inner loop with repeat still counted, 70 over 34 stages before that).
        self.assertEqual(len(pairs), 39)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            problems = [p for p in pool.map(lambda pair: self.one_outcome(*pair), pairs) if p]
        self.assertEqual(problems, [])


# A delivery contract as intake declares it before the release decision: the authority writes no target or operation of its
# own (the contract's are its), and necessity stays unresolved until release-plan settles it.
DELIVERY_FIELDS = {"consumer": "the person using the page", "target": "the staging site", "behavior": "the page opens",
                   "candidate": "the built tree", "operation": "deploy the built tree to the staging site",
                   "basis": "the request names the staging site"}
DELIVERY_AUTHORITY = {"status": "approved", "kind": "request", "reference": "the request names the staging site"}
UNRESOLVED_CONTRACT = {"kind": "contract", "contract": {**DELIVERY_FIELDS, "necessity": "unresolved", "exclusions": [],
                                                       "obligations": [], "authority": DELIVERY_AUTHORITY}}


def printed_template(head: str) -> dict:
    """The done template a producer head prints."""
    return store.loads(full_packet_text(head).split("Result template:\n", 1)[1].split("\nAllowed outcomes:", 1)[0])


class PacketReviewRefusalRouteTests(RealCliCase):
    """The five refusals of the 2026-10-17 run (docs/experiments/packet-review-2026-10-17/refusals.txt) and the gate the
    model met only by reading ShipLoop's scripts (release-plan's delivery necessity, reviewer E G33-1).

    Each test submits the refused input through the real gate, asserts the packet line that states the rule before the gate
    does, and submits what that line says through the same command.  The Improve notes refusal is in
    test/shiploop-actual-improve-cli.test.py (it needs a finished Improve child).
    """

    def test_the_intake_authority_takes_the_contracts_target_and_operation_and_a_differing_copy_is_refused(self) -> None:
        # Refusals 3 and 4: the model wrote the authority's target and operation in other words than the contract's.
        run, head = self.new_run(flags=("--delivery-contract",))
        command, path, action = printed_callback(head)
        template = printed_template(head)["delivery_assessment"]["contract"]
        # The packet line that prevents both: the template writes the target and the operation once, in the contract.
        self.assertNotIn("target", template["authority"])
        self.assertNotIn("operation", template["authority"])
        contract = {**template, **DELIVERY_FIELDS, "authority": {**template["authority"], **DELIVERY_AUTHORITY}}
        block = {**self.done_fields(), "delivery_assessment": {"kind": "contract", "contract": contract}}
        for field, other in (("operation", "deploy the project's files"), ("target", "the staging site's account")):
            with self.subTest(field=field):
                restated = {**contract, "authority": {**contract["authority"], "target": contract["target"],
                                                      "operation": contract["operation"], field: other}}
                write_block(path, {**block, "delivery_assessment": {"kind": "contract", "contract": restated}})
                reply = self.refused(command, run)
                self.assertIn("delivery authority " + field + " does not match contract", reply)
                self.assertIn("leave the authority's " + field + " out and ShipLoop takes the contract's", reply)
        write_block(path, block)
        self.accepted(command)
        authority = self.recorded(run, action)["delivery_assessment"]["contract"]["authority"]
        self.assertEqual((authority["target"], authority["operation"]),
                         (DELIVERY_FIELDS["target"], DELIVERY_FIELDS["operation"]))

    def test_check_without_a_result_names_the_file_and_the_template(self) -> None:
        # Refusal 5: after a compaction the model ran verify's check-only before writing any result, met "navigator result
        # is unavailable" and read ShipLoop's scripts for 55 s to learn why (reviewer D, D-8/D-9).  Verify, whose duty
        # item 1 said to write the result first, is retired (design T §9.1 2b-4c); the refusal stays at every stage.
        run, head = self.new_run("document", entered=True)
        command, path, _ = printed_callback(head)
        self.assertFalse(path.exists())
        reply = self.refused(check_command(command), run)
        self.assertIn("no result file at " + str(path), reply)
        self.assertIn("the packet's Result template, filled in", reply)
        write_block(path, self.fill_done(head))
        self.assertIn("ShipLoop check: the check says yes for document: every script gate accepts this result",
                      self.accepted(check_command(command)))

    def test_a_failing_recorded_command_refuses_document_after_its_code_edit_and_check_reports_it_first(self) -> None:
        # Refusal 2 was a real defect: a recorded command failed.  Verify's rerun is retired (design T §9.1 2b-4c);
        # document's done reruns what its own edits could affect, and its Checked-by line names that rerun, so a code
        # edit at document that breaks a command is refused at the check before done is claimed.
        run, head = self.new_run("document", entered=True)
        command, path, _ = printed_callback(head)
        checked = next(row for row in full_packet_text(head).splitlines() if row.startswith("Checked by: "))
        self.assertIn("reruns what this stage's edits could affect", checked)
        self.assertIn("refuses done unless each passes", checked)
        self.assertIn("in place of `complete`", checked)
        built = self.repo_of(run) / "built.txt"
        built.unlink()                                   # a code path edited after document began: every command reruns
        write_block(path, self.fill_done(head))
        for submitted in (check_command(command), command):
            with self.subTest(submitted=submitted[-12:]):
                reply = self.refused(submitted, run)
                self.assertIn("ShipLoop test run: document is not done", reply)
                self.assertIn("did not pass", reply)
        built.write_text("hello\n")
        self.assertIn("accepts this result", self.accepted(check_command(command)))
        self.accepted(command)

    def write_knowledge(self, run: Path) -> None:
        """The living knowledge files an outer close requires, as the earlier stages of a real run leave them."""
        for name in ("spec.md", "environment.md", "architecture.md"):
            path = self.repo_of(run) / knowledge.HOME / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("What this file records.\n", encoding="utf-8")

    def test_release_plan_names_the_necessity_gate_and_its_printed_template_settles_it(self) -> None:
        # Not a refusal of the run: its model read the delivery script 7 times (34 reads of ShipLoop's source, 8.2 min)
        # to learn this gate, because Checked-by did not name it and the template had no field for it (reviewer E, G33-1).
        run, head = self.new_run("release-plan", flags=("--delivery-contract",),
                                 results={"intake": {"delivery_assessment": UNRESOLVED_CONTRACT}})
        self.write_knowledge(run)
        command, path, action = printed_callback(head)
        checked = next(row for row in full_packet_text(head).splitlines() if row.startswith("Checked by: "))
        self.assertIn("a delivery contract whose necessity is still unresolved, or required with its authority not "
                      "approved: settle both in the template's delivery_assessment", checked)
        settle = printed_template(head)["delivery_assessment"]
        intake = next(row["action"] for row in self.state(run)["history"] if row["stage"] == "intake")
        self.assertEqual((settle["kind"], settle["supersedes"]), ("contract", intake))
        self.assertEqual(sorted(row["kind"] for row in settle["contract"]["obligations"]),
                         ["behavior", "effect", "identity"])
        base = {**self.done_fields(), **RESULTS["release-plan"]}
        write_block(path, base)
        self.assertIn("delivery necessity is unresolved; submit blocked with the needed decision",
                      self.refused(command, run))
        write_block(path, {**base, "delivery_assessment": settle})  # copied without deciding
        self.assertIn("delivery necessity is invalid: write not-required, required, unresolved",
                      self.refused(command, run))
        decided = json.loads(json.dumps(settle).replace('"..."', '"the page opens for its user"'))
        decided["contract"]["necessity"] = "required"
        decided["correction"]["reference"] = "the request asks for the deploy to the staging site"
        write_block(path, {**base, "delivery_assessment": decided})
        self.accepted(command)
        recorded = self.recorded(run, action)["delivery_assessment"]["contract"]
        self.assertEqual((recorded["necessity"], recorded["authority"]["target"]), ("required", DELIVERY_FIELDS["target"]))
        # The Improve import runs the whole release gate on the same result, and it accepts it too.
        imported = nav.finish_improve(self.state(run), action, {"summary": "Synthetic receipt; no review claim."})
        self.assertEqual(nav.current_stage(imported), "release-check")

    def test_the_outer_reruns_name_the_list_they_rerun_and_how_many_and_an_empty_list_runs_nothing(self) -> None:
        # Reviewer F's worst inaccuracy (F-14): release-verify's Checked-by said "every recorded test command" while its
        # rerun ran release-plan's consumer_checks, empty in that run.
        cases = (
            ("release-verify", None,
             "reruns the 1 command in release-plan's consumer_checks and refuses done unless each passes"),
            ("system-test", {"system-test-author": {"system_commands": [{"command": "true", "suite": "check"},
                                                                        {"command": "test -f built.txt", "suite": "check"}]}},
             "reruns the 2 commands in system-test-author's system_commands and refuses done unless each passes"),
            ("release-verify", {"release-plan": {"consumer_checks": [], "consumer_checks_na": "Nothing to run after it."}},
             "reruns the commands in release-plan's consumer_checks: none recorded, so none runs"),
        )
        for stage, results, expected in cases:
            with self.subTest(stage=stage, expected=expected[:40]):
                run, head = self.new_run(stage, results=results)
                checked = next(row for row in full_packet_text(head).splitlines() if row.startswith("Checked by: "))
                self.assertIn(expected, checked)
                self.assertNotIn("every recorded test command", checked)
        command, path, action = printed_callback(head)  # the empty list: done is accepted with no command run
        write_block(path, self.fill_done(head))
        self.accept_after_the_knowledge_files(command, run)
        self.assertEqual(self.recorded(run, action)["outcome"], "done")

    def accept_after_the_knowledge_files(self, command: str, run: Path) -> None:
        RefusalRouteTests.accept_after_the_knowledge_files(self, command, run)


class CallbackChainingContractTests(PacketReviewRefusalRouteTests):
    """D-CALLBACK-AND-UNTIL-LOOP-TRUNCATION (S-4, S-7): forbid '&&', '||' and newline chaining explicitly."""

    def test_callback_reason_and_packets_forbid_and_or_and_newline_chaining(self) -> None:
        self.assertIn("standalone", prompts.CALLBACK_REASON)
        self.assertIn('"&&"', prompts.CALLBACK_REASON)
        self.assertIn('"||"', prompts.CALLBACK_REASON)
        self.assertIn("newline", prompts.CALLBACK_REASON)
        for stage in ("prepare", "implement"):
            with self.subTest(stage=stage):
                _run, head = self.new_run(stage)
                line = callback_line(head)
                self.assertIn(prompts.CALLBACK_REASON, line)
                self.assertIn('"&&"', line)
                self.assertIn('"||"', line)
                self.assertIn("newline", line)

    def test_status_hook_accepts_standalone_callback_and_rejects_and_or_and_newline_chains(self) -> None:
        run, head = self.new_run("prepare")
        command, _path, _action = printed_callback(head)
        self.assertEqual(status_hook._verb(command), ("complete", None))
        self.assertEqual(status_hook._verb(command + "\n"), ("complete", None))
        for variant in (
            "and",
            "or",
            "newline-after",
            "newline-before",
            "crlf-after",
            "semicolon",
            "pipe",
        ):
            chained = {
                "and": command + " && echo ok",
                "or": command + " || echo ok",
                "newline-after": command + "\necho ok",
                "newline-before": "echo ok\n" + command,
                "crlf-after": command + "\r\necho ok",
                "semicolon": command + " ; echo ok",
                "pipe": command + " | cat",
            }[variant]
            with self.subTest(variant=variant, run=run.name):
                self.assertIsNone(status_hook._verb(chained))


if __name__ == "__main__":
    unittest.main()
